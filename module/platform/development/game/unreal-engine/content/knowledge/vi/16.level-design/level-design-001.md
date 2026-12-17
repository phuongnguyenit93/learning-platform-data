# Xác định mục tiêu, quy tắc và luồng trải nghiệm của một màn chơi

> **Trọng tâm:** Một căn phòng đẹp chưa phải là một màn chơi có thể hiểu được. Trước khi thêm chi tiết, hãy chỉ rõ người chơi muốn đạt điều gì, được làm gì, bằng cách nào biết hành động có hiệu lực và khi nào một lượt thực sự kết thúc.
>
> **Nguyên tắc cốt lõi:** Thiết kế không chỉ mô tả đường đi mong muốn. Nó phải giải thích cả đường đi khác, hành động sai, yêu cầu lặp, thông tin bị bỏ qua và cách quay lại mà không làm mất niềm tin của người chơi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Viết mục tiêu màn chơi bằng hành động và điều kiện hoàn thành quan sát được, thay vì chỉ nêu chủ đề hoặc cảm xúc.
- Chuyển ý tưởng thành một hợp đồng luật có đầu vào, trạng thái, thay đổi hợp lệ và phản hồi tương ứng.
- Phân biệt bố cục không gian, tiến trình nhiệm vụ và thứ tự truyền đạt thông tin.
- Dựng một blockout bảo tàng ảo cùng Blueprint và HUD tối thiểu để kiểm tra một vòng trải nghiệm hoàn chỉnh.
- Thiết kế phản hồi, trợ giúp, xác nhận đặt lại và cách biểu đạt không phụ thuộc riêng màu sắc hoặc âm thanh.
- Lập kế hoạch kiểm tra kỹ thuật và quan sát người chơi, tách giả thuyết thiết kế khỏi kết quả đã có bằng chứng.

Bài thuộc chương Thiết kế màn chơi của module Unreal Engine với Blueprint và C++. Ví dụ dùng Blueprint để tập trung vào quyết định thiết kế. Không có project, build, playtest hay số liệu chạy thực tế đi kèm: toàn bộ kết quả thực nghiệm khởi đầu **NOT RUN**. Tọa độ, ngưỡng và nội dung trong bài là fixture do bài học quy định, không phải mặc định hoặc khuyến nghị chung của Epic.

## 1. Bối cảnh: người chơi cần làm gì trong căn phòng này?

Bạn thiết kế một phòng bảo tàng ảo nhỏ mang tên **Từ ý tưởng đến trưng bày**. Người chơi tự đi lại, đọc ba trạm và ghi nhận các giai đoạn theo thứ tự hợp lý: phác thảo → thử mẫu → trưng bày. Sau ba ghi nhận, họ đến bảng kết thúc để hoàn tất lượt.

Không có chiến đấu, giới hạn thời gian, mất mạng, thao tác phản xạ hay tài nguyên tiêu hao. Việc đến nhầm trạm không xóa tiến trình. Mục tiêu của màn là đọc được quy tắc, lựa chọn và nhận ra quan hệ giữa hành động với kết quả.

### 1.1. Ba câu mô tả cần tách riêng

| Lớp mô tả | Câu dùng cho ví dụ | Chưa đủ để thay thế |
|---|---|---|
| Chủ đề | Một hiện vật đi từ ý tưởng tới trưng bày | Điều kiện thắng |
| Ý định trải nghiệm | Tò mò, thử đọc, hiểu quy tắc rồi tự hoàn thành | Luật xử lý cụ thể |
| Mục tiêu người chơi | Ghi nhận đủ ba giai đoạn đúng thứ tự rồi xác nhận tại bảng kết thúc | Cách dựng không gian và phản hồi |

“Khám phá phòng tranh” là một hướng, nhưng không chỉ ra ai hoặc logic nào quyết định hoàn tất. “Đi tới cửa” có điều kiện hơn, nhưng không diễn đạt ý định đọc hiểu. Trong màn mẫu, cả tiến trình nội dung và hành động kết thúc đều có tiêu chí riêng.

### 1.2. Phiếu thiết kế một trang

Trước khi mở level, viết phiếu sau bằng ngôn ngữ thông thường:

| Mục | Quyết định của màn mẫu |
|---|---|
| Đối tượng thử | Người đã biết di chuyển cơ bản bằng bàn phím, chưa biết luật màn |
| Điểm bắt đầu | Sảnh nhìn thấy tiêu đề, chỉ dẫn và nhánh tới trạm A |
| Động từ | Đi, quan sát, đọc, ghi nhận, xem trợ giúp, xác nhận hoàn tất, đặt lại |
| Mục tiêu | Ghi nhận A rồi B rồi C, sau đó xác nhận ở EXIT |
| Sai có thể xảy ra | Ghi trước khi đọc, chọn sai thứ tự, ghi lại trạm cũ, kết thúc quá sớm |
| Phản hồi | Chữ giải thích kết quả, tiến trình 0/3–3/3, nhãn trạm và gợi ý bước tiếp |
| Hỗ trợ | Không cần âm thanh, không chỉ dùng màu, chữ lớn, trợ giúp luôn gọi lại được |
| Đặt lại | Hai lần bấm R riêng biệt; xóa dữ liệu lượt nhưng giữ vị trí nhân vật |
| Phạm vi | Một local player, một map, trạng thái trong bộ nhớ; không lưu game hoặc mạng |
| Câu hỏi kiểm tra | Người mới có biết đang làm gì và vì sao một ghi nhận bị từ chối không? |

## 2. Mục tiêu, luật và phản hồi là ba hợp đồng khác nhau

### 2.1. Mục tiêu cần có động từ và bằng chứng

Viết mục tiêu theo mẫu: **người chơi thực hiện hành động nào, với đối tượng nào, trong điều kiện nào, để tạo dấu hiệu hoàn tất nào**.

Ví dụ: “Ghi nhận ba trạm theo thứ tự A–B–C; sau đó đọc bảng kết thúc và nhận màn hình tổng kết.” Câu này cho phép kiểm tra NextIndex, trạng thái ReadyToLeave và hành động xác nhận cuối, thay vì đoán từ vị trí nhân vật.

Tách mục tiêu cốt lõi khỏi mục tiêu quan sát của người thiết kế:

- Mục tiêu người chơi: hoàn thành chuỗi và kết thúc.
- Giả thuyết thiết kế: nhãn, bố cục và phản hồi giúp người mới tự giải thích thứ tự.
- Câu hỏi quan sát: sau lần từ chối, họ có biết cần đọc hoặc tìm trạm nào không?
- Kết quả thực nghiệm: chỉ có sau khi triển khai và quan sát; hiện chưa có.

### 2.2. Luật phải nói cả điều không thay đổi

Luật của màn mẫu:

1. Đi lại không tự tạo tiến trình.
2. E trong vùng một trạm nội dung chỉ mở bản đọc mới của trạm đó.
3. F chỉ ghi nhận khi đang đứng đúng vùng đã đọc trong lượt hiện tại.
4. Thứ tự hợp lệ duy nhất là A, B, C.
5. Ghi nhầm thứ tự, ghi lặp và ghi trước khi đọc không xóa tiến trình.
6. Sau C, trạng thái chỉ là sẵn sàng kết thúc; chưa phải đã hoàn tất.
7. E trong vùng EXIT khi đã đủ ba ghi nhận mới tạo Succeeded.
8. Đặt lại tăng mã lượt, xóa tiến trình và bản đọc, không tự di chuyển nhân vật.
9. Lỗi cấu hình không được diễn giải thành một lần người chơi làm sai.
10. HUD trình bày kết quả nhưng không được tự sửa tiến trình.

### 2.3. Phản hồi cần trả lời câu hỏi của thời điểm hiện tại

| Tình huống | Phản hồi cần biết | Phản hồi không đủ |
|---|---|---|
| Đứng gần A | Tên trạm, E đọc, F ghi sau khi đọc | Chỉ đổi màu bệ |
| F trước E | Cần đọc trạm hiện tại trước | “Không hợp lệ” |
| Đang cần A nhưng ghi B | Thứ tự bắt đầu từ bản phác thảo; tiến trình giữ nguyên | Âm báo không có chữ |
| Ghi A thành công | Đã ghi A, 1/3, tìm giai đoạn thử mẫu | Chỉ cộng số ở góc xa |
| E tại EXIT quá sớm | Còn thiếu bao nhiêu và chưa kết thúc | Nhân vật bị chặn không giải thích |
| R lần đầu | R lần nữa để đặt lại; thao tác khác hủy yêu cầu | Xóa ngay hoặc xác nhận tự hết hạn rất nhanh |

## 3. Luồng trải nghiệm không chỉ là đường đi trên mặt bằng

### 3.1. Ba sơ đồ cần kiểm tra song song

**Luồng không gian** cho biết người chơi có thể tới đâu. **Luồng thông tin** cho biết họ biết gì ở từng điểm. **Luồng trạng thái** cho biết luật chấp nhận hành động nào. Ba luồng có thể khác nhau mà vẫn nhất quán.

Ở bảo tàng mẫu, người chơi được đi đến B trước A. Họ có thể đọc B, nhưng không thể ghi B làm bước đầu. Đây là lựa chọn tự do khám phá có giới hạn tiến trình, không phải lỗi đường dẫn.

```mermaid
flowchart TD
    S[Khởi tạo và kiểm cấu hình] --> C{Cấu hình hợp lệ?}
    C -->|Không| E[Lỗi thiết lập; không tạo tiến trình]
    C -->|Có| I[Giới thiệu mục tiêu và điều khiển]
    I --> B[Enter bắt đầu lượt]
    B --> X[Đi lại và tìm một trạm]
    X --> O[E đọc trạm hiện tại]
    O --> F[F yêu cầu ghi nhận]
    F --> V{Đúng bản đọc và đúng thứ tự?}
    V -->|Không| R[Giải thích; giữ tiến trình]
    R --> X
    V -->|Có| P[Tăng tiến trình; xóa bản đọc]
    P --> A{Đủ ba bước?}
    A -->|Chưa| X
    A -->|Đủ| Q[Sẵn sàng tới bảng kết thúc]
    Q --> Z[E tại EXIT]
    Z --> D[Tổng kết Succeeded]
    X --> H[H mở trợ giúp; không cộng tiến trình]
    H --> X
    D --> N[R hai lần: lượt mới; giữ vị trí]
    N --> I
```

### 3.2. Nhịp thông tin của màn

| Nhịp | Người chơi nên biết | Quyết định cần thực hiện | Dấu hiệu để người thiết kế quan sát |
|---|---|---|---|
| Định hướng | Mình cần liên kết ba giai đoạn | Bắt đầu rồi tìm trạm | Có đọc mục tiêu hay đi ngay |
| Thử thao tác | E đọc, F ghi; hai hành động khác nhau | Đọc một nhãn | Có nhầm đứng gần với đã đọc không |
| Nhận ra quy tắc | Các trạm có thứ tự nội dung | Chọn trạm cần tiếp theo | Có giải thích thứ tự được không |
| Áp dụng | Sai không mất tiến trình | Sửa lựa chọn | Có bỏ cuộc vì thông báo mơ hồ không |
| Khép lại | 3/3 còn cần xác nhận tại EXIT | Tới bảng và kết thúc | Có hiểu khác biệt đủ dữ kiện/hoàn tất không |

### 3.3. Nhánh sai phải dẫn về một lựa chọn rõ

Từ chối không phải ngõ cụt. Sau F ở B khi đang cần A, HUD giữ 0/3 và nói “Giai đoạn đầu là bản phác thảo; tiến trình chưa thay đổi.” Người chơi có thể đi A, mở trợ giúp hoặc tiếp tục đọc. Không khóa di chuyển, không bắt tải lại map.


## 4. Sản phẩm mẫu: Museum Route Contract Lab

Sản phẩm bàn giao không chỉ là bản vẽ. Nó gồm một map blockout, một bộ dữ liệu trạm, một Manager nắm luật, một PlayerController nhận thao tác và một HUD chỉ trình bày snapshot. Một người khác phải có thể lần theo một lần ghi nhận từ phím bấm tới biến tiến trình và thông báo.

Đầu vào cố định là bốn trạm A, B, C, EXIT cùng ba bước RequiredIds. Đầu ra là một lượt có mã RunEpoch, tiến trình rõ, kết quả có Reason và hồ sơ nghiệm thu. Không cần mỹ thuật hoàn chỉnh để kiểm điều này.

### 4.1. Nền dự án và phạm vi tích hợp

Dùng dự án Blueprint Third Person chuẩn, không chọn biến thể chuyên biệt, lấy khả năng di chuyển và camera đang hoạt động làm nền. Tài liệu [Third Person Template, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/third-person-template-in-unreal-engine?application_version=5.6) mô tả nền nhân vật và điều khiển này. Không cần sửa animation hoặc thêm hệ di chuyển mới.

Tạo bản sao hoặc lớp con riêng của GameMode và PlayerController đang dùng. Đặt tên GM_MuseumRoute và PC_MuseumRoute. Giữ Default Pawn Class, logic input di chuyển và các thành phần phụ thuộc của template. Nếu controller gốc có graph thiết lập Enhanced Input, phải giữ nguyên đường ấy.

Các phím hành động của prototype dùng sự kiện bàn phím Pressed trong PC_MuseumRoute: Enter, E, F, H, R, T. Không đặt thêm cùng phím trong Actor trạm, Level Blueprint hoặc widget. Đây là cách dựng giới hạn cho một bài học desktop, chưa phải hệ đổi phím hoặc hỗ trợ mọi thiết bị đầu vào.

Trước khi thêm luật, mở map mới với GameMode này và kiểm khả năng đi lại/camera. Nếu nền không hoạt động thì sửa tích hợp trước; chưa có bằng chứng để quy lỗi cho bố cục hoặc nhiệm vụ.

### 4.2. Danh sách asset cần tạo

| Asset | Loại | Trách nhiệm |
|---|---|---|
| L_MuseumRouteContract | Level | Hình học, PlayerStart, bốn trạm và Manager |
| GM_MuseumRoute | GameMode Blueprint | Chọn Pawn và PC đúng; không giữ biến tiến trình của ví dụ |
| PC_MuseumRoute | PlayerController Blueprint | Chuyển ý định người chơi tới đúng Manager |
| BP_RouteStation | Actor Blueprint | Nhãn, điểm tiếp cận và metadata tĩnh của một trạm |
| BP_RouteManager | Actor Blueprint | Kiểm cấu hình, luật lượt, dữ liệu tiến trình, snapshot HUD |
| WBP_RouteHUD | User Widget | Hiển thị mục tiêu, vùng tương tác, bản đọc, kết quả và trợ giúp |
| E_RouteState | Enum | Boot, Intro, Exploring, ReadyToLeave, Succeeded, SetupError, Ended |
| ST_RouteView | Blueprint Struct | Dữ liệu chữ và cờ trình bày không có tham chiếu trạm |

### 4.3. Mặt bằng và kích thước có thể dựng lại

Đơn vị fixture là uu với quy ước thông thường 1 uu tương ứng 1 cm trong scale đang dùng. Trục X đi từ sảnh tới cuối phòng; Y phân biệt hai phía; Z hướng lên. Bề mặt đi bộ ở Z=0. Tất cả geometry tĩnh có scale dương, không mô phỏng vật lý.

Dùng basic cube đã biết kích thước nguồn 100 × 100 × 100 uu. Từ kích thước đích trong bảng, tính scale theo mỗi trục bằng kích thước đích chia 100. Nếu mesh nguồn khác, tính lại từ kích thước nguồn, không chép scale của bảng sang mesh khác.

| Thành phần | Tâm world XYZ | Kích thước đầy đủ XYZ |
|---|---|---|
| Sàn | (1500, 0, -20) | (3600, 2800, 40) |
| Tường đầu sảnh | (-325, 0, 150) | (50, 2850, 300) |
| Tường cuối | (3325, 0, 150) | (50, 2850, 300) |
| Tường phía +Y | (1500, 1425, 150) | (3700, 50, 300) |
| Tường phía -Y | (1500, -1425, 150) | (3700, 50, 300) |
| PlayerStart | (0, 0, 100) | Yaw=0, hướng về +X |
| Trạm A | (800, -750, 0) | Theo BP_RouteStation |
| Trạm B | (1700, 750, 0) | Theo BP_RouteStation |
| Trạm C | (2600, -750, 0) | Theo BP_RouteStation |
| Trạm EXIT | (3050, 600, 0) | Theo BP_RouteStation |

Tường ngoài chỉ giới hạn không gian; không có cửa vật lý cần mở. EXIT là bảng hoàn tất, không phải một khe mà nhân vật phải chen qua. Giữ giữa phòng đủ thoáng cho camera và đi bộ. Không dựng vật cản trang trí trong đường cần kiểm ở revision đầu.

PlayerStart cần được kiểm với kích thước capsule thực của Pawn để không chồng sàn. Z=100 là giá trị fixture dự kiến, không bảo đảm mọi Pawn đều spawn đúng. Hồ sơ setup phải ghi Pawn/capsule; nếu đổi Pawn thì xác nhận lại.

Có thể gắn biển lớn “Bắt đầu ở bản phác thảo” nhìn từ sảnh và nhãn “Bảng kết thúc” ở cuối. Chữ, biểu tượng và vị trí hỗ trợ nhau; không biến ánh sáng màu thành kênh thông tin duy nhất.

### 4.4. BP_RouteStation và dữ liệu nội dung

Component tree:

```text
BP_RouteStation
  DefaultSceneRoot
    PedestalMesh       relative location (0,0,50)
    LabelText          relative location (-80,0,180)
    ApproachPoint      relative location (-220,0,96)
    ZoneMarker         relative location (-220,0,2)
```

PedestalMesh là cube kích thước đầy đủ 150 × 150 × 100, BlockAll, không simulate. LabelText là TextRender chỉ trình bày, không collision. Căn hướng chữ để đọc từ phía -X; dùng các mặt nhìn và gizmo để xác nhận, không suy từ tên Actor.

ApproachPoint là SceneComponent. Luật khoảng cách đọc vị trí world của component này, không đọc pivot của mesh. ZoneMarker có thể là một decal hoặc hình phẳng không collision ghi “Đứng gần để đọc”; nó chỉ giúp nhận biết vùng, không phát overlap.

Các biến Instance Editable:

| Biến | Kiểu | Quy ước |
|---|---|---|
| StationId | Name | A, B, C hoặc EXIT; không rỗng |
| bExit | Boolean | Chỉ EXIT=true |
| DisplayTitle | Text | Tên hiển thị trong bảng dưới |
| ReadText | Text | Nội dung đọc có độ dài hữu hạn |
| bAvailable | Boolean | true ở baseline; false chỉ cho ca cấu hình âm |
| ApproachRadius | Float | 180 |
| MaxVerticalDifference | Float | 140 |

Dữ liệu bốn instance:

| Id | Tiêu đề | Nội dung đọc |
|---|---|---|
| A | Bản phác thảo | “Ý tưởng được ghi thành bản phác thảo. Đây là giai đoạn bắt đầu.” |
| B | Bản thử | “Sau bản phác thảo, người làm tạo mẫu thử để xem điều gì cần điều chỉnh.” |
| C | Trưng bày | “Sau khi thử và điều chỉnh, hiện vật được đưa ra trưng bày.” |
| EXIT | Bảng kết thúc | “Khi đủ ba ghi nhận, đọc bảng này để khép lại chuyến tham quan.” |

Tại baseline, các ApproachPoint lần lượt ở (580,-750,96), (1480,750,96), (2380,-750,96), (2830,600,96). Khoảng cách cặp nhỏ nhất vẫn lớn hơn tổng hai bán kính 360. Đây là dữ kiện kiểm toán vùng, không phải bảo đảm camera luôn nhìn thấy bảng.

### 4.5. Vì sao chọn các quyết định này?

| Quyết định | Lý do | Đánh đổi và cách kiểm |
|---|---|---|
| Mở cả ba nhánh không gian | Kiểm hiểu thứ tự thay vì chỉ kiểm đi theo hành lang | Phải giải thích sai thứ tự; quan sát lượt vào B trước A |
| Tách E đọc với F ghi | Phân biệt tiếp nhận thông tin và hành động cam kết | Tăng một thao tác; phải kiểm người mới có hiểu hai động từ không |
| Không xóa tiến trình khi sai | Khuyến khích thử và tự sửa trong màn đọc hiểu | Có thể giảm căng thẳng, nhưng đúng ý định màn; kiểm thông báo giữ tiến trình |
| Khoảng cách tới ApproachPoint | Không phụ thuộc mesh/pivot và không cần quản lý overlap | Phải audit vùng; action luôn tính lại thay vì tin prompt cũ |
| 3/3 chưa tự kết thúc | Cho người chơi một hành động khép lại rõ | Cần nhắc tới EXIT, tránh để họ tưởng màn bị treo |
| Đặt lại dữ liệu, giữ vị trí | Không phá kiểm tra bằng thao tác dịch chuyển ngầm | Phải nói rõ sau reset có thể đang đứng cạnh C chứ không ở sảnh |

### 4.6. Cổng bàn giao của một vòng trải nghiệm đầy đủ

Các mục 5–9 triển khai cùng một sản phẩm, không phải các snippet để ghép vào bất kỳ level nào. Người nhận đi từ phiếu thiết kế và bốn trạm cố định tới một lượt có danh tính, hành động có lý do và hồ sơ từng tiêu chí. Bàn giao cả đường từ ý định tới phản hồi:

| Cổng | Bằng chứng phải đối chiếu | Khi thiếu hoặc sai |
|---|---|---|
| Nguồn và bố cục | Phiếu mục tiêu/luật, map revision, registry và vùng tiếp cận đúng mục 4 | Sửa nguồn trước lượt mới; không dùng ảnh render thay kiểm cấu hình |
| Khởi tạo | Một Manager, đúng cặp PC–Pawn, HUD và Intro với epoch mới | Giữ SetupError cùng lý do; chưa bắt đầu quan sát trải nghiệm |
| Đọc và cam kết | Action có trạm tính mới, bản đọc cùng lượt, guard thứ tự và NextIndex trước/sau | Từ chối có thông báo; không suy quyền từ CandidateId hoặc màu trạm |
| Hoàn tất và phục hồi | ReadyToLeave khác Succeeded; reset hai lần chỉ xóa dữ liệu đã công bố | Ghi nhánh sai và trạng thái còn giữ; không đổi luật ngầm để làm ca đạt |
| Chuyển giao | Graph/asset cùng revision, hồ sơ ca, giới hạn hỗ trợ và câu hỏi còn mở | Để NOT RUN cho phần chưa thực hiện; tách kết quả kỹ thuật khỏi hiểu biết người chơi |

Sáu quyết định ở mục 4.5 có đánh đổi cần kiểm, không phải sáu lời khuyên áp dụng mọi màn. Chẳng hạn, tách E và F làm quyền cam kết rõ hơn nhưng có thể tăng nhầm lẫn thao tác; bố cục mở cho phép khám phá nhưng không tự truyền đạt thứ tự. Vì vậy mỗi quyết định cần nối tới ca kỹ thuật và câu hỏi quan sát tương ứng.

Ngoại lệ điển hình: người chơi đã đọc B, đi sang C rồi bấm F trước khi prompt đổi. Dữ kiện mới từ action phải thắng hình cũ trên HUD: không ghi B, không tăng tiến trình, xóa bản đọc không còn khớp và giải thích cách đọc trạm hiện tại. Ngược lại, registry thiếu C là lỗi nguồn dẫn tới SetupError, không được ghi thành một lần người chơi “không hiểu luật”. Hai nhánh đều không tăng tiến trình nhưng có chủ thể sửa lỗi khác nhau.

## 5. Hợp đồng dữ liệu và quyền sửa trạng thái

### 5.1. Biến trong BP_RouteManager

| Biến | Kiểu / giá trị đầu | Ý nghĩa |
|---|---|---|
| State | E_RouteState=Boot | Trạng thái ứng dụng, không suy từ widget |
| StationRefs | Array BP_RouteStation, gán đúng 4 | Registry do người dựng chỉ định |
| RequiredIds | Array Name=[A,B,C] | Thứ tự nội dung, cố định trong lượt |
| PCRef | PC_MuseumRoute=None | Controller đã gắn đúng Manager |
| PawnRef | Pawn=None | Pawn của PCRef khi khởi tạo |
| HUDRef | WBP_RouteHUD=None | Widget do Manager sở hữu |
| RunEpoch | Integer=0 | Mã lượt; tăng khi khởi tạo hoặc reset hợp lệ |
| NextIndex | Integer=0 | Số ghi nhận hợp lệ, trong [0,3] |
| ReadId | Name=None | Bản đọc hiện tại; không phải danh sách đã hoàn tất |
| ReadEpoch | Integer=0 | Lượt tạo bản đọc |
| CandidateId | Name=None | Gợi ý hiện tại cho HUD, không là quyền cam kết |
| LastReason | Name=BOOT | Kết quả hành động gần nhất |
| LastMessage | Text | Câu giải thích cho người chơi |
| HelpVisible | Boolean=false | Chỉ trình bày |
| LargeText | Boolean=false | Chỉ trình bày |
| ResetArmed | Boolean=false | Đã hỏi xác nhận đặt lại |
| AcceptedCount | Integer=0 | Số action ghi nhận thành công; phải bằng NextIndex trong lượt |
| RejectedActionCount | Integer=0 | Bộ đếm sự kiện bị từ chối, không phải đánh giá năng lực |
| InitAttempt | Integer=0 | Số lần chờ PC/Pawn |
| InitHandle, PromptHandle | TimerHandle | Lịch khởi tạo hữu hạn và cập nhật prompt |
| bReady | Boolean=false | Chỉ true khi đã có cấu hình, PC, Pawn và HUD hợp lệ |

Không cần thêm array Collected để giữ cùng một dữ kiện bằng hai cách dễ lệch nhau. Với NextIndex=2, prefix hợp lệ đã là A,B. Hàm WasRecorded(Id) lấy RequiredIds, tìm index và kiểm 0 ≤ index < NextIndex. Đừng dùng ReadId cho câu hỏi ấy.

Bất biến của dữ liệu:

```text
I1: RequiredIds == [A,B,C]
I2: 0 <= NextIndex <= 3
I3: AcceptedCount == NextIndex
I4: ReadId == None OR ReadEpoch == RunEpoch
I5: ReadyToLeave iff tiến trình đủ và chưa hoàn tất
I6: Succeeded chỉ xuất hiện sau RequestFinish hợp lệ
I7: SetupError/Ended không nhận hành động tăng tiến trình
I8: HUD không được ghi State, NextIndex hoặc RunEpoch
```

“Iff” ở I5 dùng trong phạm vi trạng thái lượt đang chạy: Intro có NextIndex=0, Succeeded có NextIndex=3 nhưng không còn ReadyToLeave. Không viết một binding “NextIndex==3 → ReadyToLeave” chạy mọi lúc rồi vô tình hạ Succeeded về trạng thái trước.

### 5.2. View struct không chứa quyền ra quyết định

ST_RouteView có các field Text: Objective, Progress, ContextPrompt, ReadBody, ResultMessage, HelpBody; Boolean: bShowHelp, bResetConfirmation, bLargeText, bError. Có thể thêm Text RunLabel cho debug trong fixture, không bắt buộc hiện với người chơi.

Manager tạo view từ state rồi gọi HUDRef.ApplyView(View). Widget chỉ Set Text, Set Visibility và áp kiểu chữ. Không truyền BP_RouteStation vào widget để nó tự đọc dữ liệu mỗi frame. Một snapshot chữ cũ cần được Manager thay bằng placeholder khi bản đọc mất hiệu lực.

### 5.3. Các hàm tự tạo và kết quả

Tên dưới đây là hàm bạn cần dựng bằng Blueprint, không phải node engine đã có:

| Hàm | Vai trò |
|---|---|
| ValidateStations | Kiểm registry, role, dữ kiện và vùng |
| ValidateSession | Kiểm PC/Pawn/HUD và bất biến trước action |
| FindStationAtPawn | Tính mới vùng hiện tại, trả 0 hoặc 1 trạm |
| ClearRead | Xóa ReadId/ReadEpoch, không sửa tiến trình |
| SetResult | Ghi Reason/message, log và PublishView |
| PublishView | Tạo snapshot rồi gọi widget |
| StartRun | Từ Intro sang Exploring |
| RequestInspect | Đọc trạm hoặc chuyển yêu cầu kết thúc |
| RequestRecord | Kiểm bản đọc và thứ tự rồi tăng tiến trình |
| RequestFinish | Chỉ hoàn tất tại EXIT khi đủ điều kiện |
| RequestReset | Hỏi hoặc thực hiện reset dữ liệu |
| ToggleHelp, ToggleLargeText | Thay cờ trình bày |
| EnterSetupError | Dừng tiếp nhận action, giữ thông báo lỗi |
| Shutdown | Dọn timer, widget và binding PC |

Để dễ kiểm, mỗi action có đường return tường minh. Nếu một guard thất bại, SetResult rồi Return, không để execution pin đi tiếp tới phần tăng NextIndex.

## 6. Dựng khởi tạo và vùng tương tác

### 6.1. ValidateStations: registry tường minh

Gán bốn instance vào StationRefs trong Details của Manager. Không dùng Get All Actors Of Class mỗi Tick rồi chọn “Actor đầu tiên”. Nếu scene có thêm một bản sao trạm, registry phải vẫn cho thấy nó không thuộc hợp đồng hoặc audit phải phát hiện và sửa trước chạy.

Recipe:

```text
ValidateStations -> (bValid, ErrorCode)
  yêu cầu Array Length(StationRefs) == 4
  tạo SeenIds và SeenRefs cục bộ rỗng
  với từng Ref:
    Is Valid(Ref), không lặp reference
    StationId thuộc {A,B,C,EXIT}, không lặp Id
    bAvailable == true
    DisplayTitle không rỗng, ReadText không rỗng
    ApproachPoint hợp lệ
    ApproachRadius == 180; MaxVerticalDifference == 140
    Actor scale == (1,1,1) theo dung sai audit 0.001
    bExit == (StationId == EXIT)
    ghi vào SeenIds, SeenRefs
  yêu cầu đủ A,B,C,EXIT
  với từng cặp ApproachPoint i<j:
    lấy vị trí world; kiểm giá trị hữu hạn
    tính khoảng cách XY
    nếu XYDistance <= Radius_i + Radius_j: lỗi ZONES_OVERLAP
  yêu cầu RequiredIds bằng [A,B,C]
  nếu mọi guard đạt: true, NONE
```

Tạo hàm IsCoordinateAllowed(Value): NOT Is NaN(Value) AND Abs(Value) <= 1000000. Vector hợp lệ khi cả ba thành phần qua hàm này. Ngưỡng hữu hạn này là biên dữ liệu riêng của phòng nhỏ, cũng loại vô cực; zero vẫn hợp lệ. Đây không phải hàm finite tổng quát chấp nhận mọi tọa độ world. Áp cùng biên cho vị trí Pawn và ApproachPoint trước khi tính khoảng cách.

### 6.2. BeginPlay và chờ Pawn có giới hạn

BeginPlay của Manager đặt State=Boot, bReady=false, InitAttempt=0, rồi gọi TryInitialize ngay. Nếu thiếu PC/Pawn do thứ tự khởi tạo, thử lại bằng Timer 0.1 giây, tối đa 20 lần. Không dùng Delay vô hạn hoặc tự tạo Pawn thứ hai.

```text
TryInitialize
  nếu State != Boot: return
  InitAttempt += 1
  Get Player Controller(0) -> cast PC_MuseumRoute
  nếu chưa có PC/Pawn:
    nếu InitAttempt >= 20: EnterSetupError(INIT_TIMEOUT)
    ngược lại bảo đảm chỉ một InitHandle đang chạy 0.1s
    return
  nếu PC có Pawn không đúng class nền đã chọn: lỗi WRONG_PAWN
  ValidateStations; fail -> EnterSetupError(ErrorCode), return
  yêu cầu PCRef chưa sở hữu Manager khác
  lưu PCRef và PawnRef
  Create Widget(WBP_RouteHUD, OwningPlayer=PCRef) -> HUDRef
  nếu widget không hợp lệ: lỗi HUD_CREATE_FAILED, return
  Add To Viewport(HUDRef)
  PCRef.AttachManager(this); nếu fail -> lỗi MANAGER_CONFLICT
  Set Input Mode Game Only trên PCRef; Show Mouse Cursor=false
  Clear And Invalidate Timer by Handle(InitHandle)
  RunEpoch=1; NextIndex=0; AcceptedCount=0
  ClearRead; HelpVisible=false; ResetArmed=false
  State=Intro; bReady=true
  tạo một PromptHandle lặp 0.2s gọi RefreshPrompt
  SetResult(INTRO_READY, lời giới thiệu)
```

Khi một lỗi phát sinh sau Create Widget, EnterSetupError có thể giữ HUD hiện lỗi nếu widget còn hợp lệ; không tạo lại widget nhiều lần. Khi không tạo được HUD, Print String lỗi setup để người dựng biết, nhưng không bắt đầu lượt chỉ có dữ kiện ẩn.

### 6.3. FindStationAtPawn: prompt và quyền action phải tách

Luật dùng vị trí Actor của Pawn đã xác nhận, so với ApproachPoint world của từng trạm. Không dùng vị trí camera để quyết định ở trong vùng; camera third-person có độ lệch so với capsule.

```text
FindStationAtPawn -> (ResultCode, FoundRef)
  nếu PawnRef không hợp lệ: SESSION_INVALID, None
  P = PawnRef.GetActorLocation
  Matches = array cục bộ rỗng
  với StationRefs:
    nếu Ref/ApproachPoint không hợp lệ: REGISTRY_INVALID, None
    nếu bAvailable == false: REGISTRY_INVALID, None
    C = ApproachPoint.GetWorldLocation
    Dxy = Vector2DLength(P.X-C.X, P.Y-C.Y)
    Dz = Abs(P.Z-C.Z)
    nếu Dxy <= ApproachRadius AND Dz <= MaxVerticalDifference:
      thêm Ref vào Matches
  nếu Length==0: NO_STATION, None
  nếu Length>1: AMBIGUOUS_ZONE, None
  ngược lại: FOUND, Matches[0]
```

RefreshPrompt gọi hàm này để đặt CandidateId và chữ gợi ý. Nếu không còn đứng ở trạm đã đọc, ClearRead rồi PublishView. Nhờ vậy, nội dung không tiếp tục hiện như bản đọc hợp lệ khi người chơi đã rời đi.

Timer 0.2 giây chỉ làm presentation. RequestInspect và RequestRecord phải gọi FindStationAtPawn lần nữa, ngay tại thao tác. Một prompt còn hiện trong tối đa một khoảng cập nhật không phải quyền ghi nhận.

Trường hợp AMBIGUOUS_ZONE không được chọn trạm gần hơn một cách ngầm. Báo lỗi cấu hình, dừng tiến trình và giữ dữ kiện cho người dựng. Nếu sau này muốn vùng chồng có thứ tự ưu tiên, đó là luật mới cần được công bố và kiểm riêng.

### 6.4. ValidateSession trước mỗi thay đổi

Yêu cầu bReady, State không thuộc Boot/SetupError/Ended, PCRef và PawnRef/HUDRef hợp lệ, PCRef.GetPawn đúng PawnRef, PCRef.ManagerRef đúng this và bất biến I1–I4 còn đúng. Sai quan hệ phiên dẫn tới EnterSetupError(SESSION_CHANGED).

Prototype không tự tiếp nhận Pawn mới sau respawn. Điều này có chủ ý: không có respawn trong màn. Thêm respawn sẽ cần một hợp đồng rebind, vị trí phục hồi, bản đọc và focus mới; không chỉ thay PawnRef trong một nhánh guard.

## 7. Các action: từ ý định tới thay đổi có giải thích

### 7.1. Chuẩn hóa đường vào

PC_MuseumRoute có biến ManagerRef kiểu BP_RouteManager, ban đầu None. AttachManager(NewRef) chỉ nhận reference hợp lệ khi ManagerRef trống hoặc đã là chính NewRef; reference khác đang sống trả false.

Ở mỗi sự kiện bàn phím Pressed, kiểm Is Valid(ManagerRef) rồi gọi đúng một hàm. Nếu chưa có Manager, in một thông báo setup cho người dựng, không tìm một Actor bất kỳ để thay thế.

| Phím | Action |
|---|---|
| Enter | StartRun |
| E | RequestInspect |
| F | RequestRecord |
| H | ToggleHelp |
| R | RequestReset |
| T | ToggleLargeText |

Ở đầu mọi action trừ RequestReset, sau ValidateSession, đặt ResetArmed=false nếu đang true. Điều này hủy xác nhận đang chờ. H hoặc T vẫn thực hiện việc riêng sau khi hủy; không phải bấm hai lần để có tác dụng. Không dùng Pressed cộng Released cùng gọi action.

Phím di chuyển/camera của template giữ nguyên. HUD không nhận phím action và không chặn input. Trong prototype này, người chơi có thể dừng lại để đọc mà không phải giữ một nút; không có thời hạn đóng bảng.

### 7.2. StartRun

```text
StartRun
  ValidateSession; fail -> return
  ResetArmed=false
  nếu State != Intro:
    SetResult(RUN_ALREADY_STARTED, "Lượt hiện tại đã bắt đầu.")
    return
  yêu cầu NextIndex==0 và AcceptedCount==0
  ClearRead
  State=Exploring
  SetResult(RUN_STARTED,
    "Hãy tìm bản phác thảo. E để đọc; F để ghi nhận.")
```

### 7.3. RequestInspect và bản đọc có nguồn

```text
RequestInspect
  ValidateSession; fail -> return
  ResetArmed=false
  nếu State không là Exploring/ReadyToLeave:
    SetResult(ACTION_NOT_ACTIVE, lời nhắc theo State); return
  FindStationAtPawn -> code, Ref
  nếu code là lỗi registry/session/ambiguous:
    EnterSetupError(code); return
  nếu code==NO_STATION:
    ClearRead
    SetResult(NO_STATION, "Đến gần vòng nhãn của một trạm để đọc.")
    return
  nếu Ref.bExit:
    ClearRead
    RequestFinish với Ref vừa tìm; return
  ReadId=Ref.StationId; ReadEpoch=RunEpoch
  SetResult(READ_OPENED, "Đã mở nhãn. F để ghi nhận nếu đúng giai đoạn.")
```

ReadBody được PublishView lấy từ trạm đúng ReadId sau khi kiểm reference còn hợp lệ. Không lấy LastMessage làm nội dung đọc; thông báo kết quả và nội dung hiện vật có tuổi thọ khác nhau.

E ở B khi đang cần A vẫn đọc được B. Cấm đọc B sẽ biến bài từ khám phá thành hành lang thứ tự. Chỉ RequestRecord kiểm thứ tự cam kết.

### 7.4. RequestRecord: đúng thứ tự guard

```text
RequestRecord
  ValidateSession; fail -> return
  ResetArmed=false
  nếu State không là Exploring/ReadyToLeave:
    Reject(ACTION_NOT_ACTIVE); return
  FindStationAtPawn -> code, Ref
  nếu code là lỗi kỹ thuật: EnterSetupError(code); return
  nếu code!=FOUND: ClearRead; Reject(NO_STATION); return
  nếu Ref.bExit: Reject(NOT_AN_EXHIBIT); return
  nếu ReadId!=Ref.StationId OR ReadEpoch!=RunEpoch:
    ClearRead; Reject(READ_REQUIRED); return
  nếu WasRecorded(Ref.StationId):
    Reject(ALREADY_RECORDED); return
  nếu NextIndex>=3:
    Reject(ALL_RECORDED); return
  ExpectedId=RequiredIds[NextIndex]
  nếu Ref.StationId!=ExpectedId:
    Reject(ORDER_MISMATCH); return
  NextIndex += 1
  AcceptedCount += 1
  ClearRead
  nếu NextIndex==3: State=ReadyToLeave
  ngược lại: State=Exploring
  SetResult(RECORD_ACCEPTED, lời xác nhận theo NextIndex)
```

Reject là hàm tự tạo: tăng RejectedActionCount, đặt Reason và câu giải thích, rồi PublishView; không sửa NextIndex, AcceptedCount hoặc State. Không dùng nó cho SetupError vì lỗi setup không phải lựa chọn của người chơi.

Sau khi ghi A, ReadId đã xóa. F ngay lần nữa trả READ_REQUIRED, không phải ALREADY_RECORDED. Muốn kiểm nhánh ALREADY_RECORDED, phải E đọc lại A rồi F. Thứ tự guard là một phần hợp đồng, không chỉ chi tiết graph.

### 7.5. RequestFinish không tin việc đứng ở cuối phòng

Hàm nhận Ref từ RequestInspect nhưng vẫn kiểm Is Valid, Id=EXIT, bExit=true, membership trong StationRefs và FindStationAtPawn hiện tại vẫn trả chính Ref. Việc kiểm lại giúp hàm giữ hợp đồng nếu sau này có caller khác; không giả định mọi caller đều đi qua E.

Nếu State không là ReadyToLeave hoặc NextIndex không bằng 3, trả EXIT_LOCKED cùng chữ “Bạn đã ghi X/3; hãy hoàn tất ba giai đoạn trước.” Không Clear tiến trình. Nếu đủ điều kiện, đặt State=Succeeded, ClearRead, đặt Result “Đã hoàn tất chuyến tham quan”; PublishView hiển thị tổng kết và cách đặt lại.

Succeeded không tăng mỗi lần đứng gần bảng. Trong trạng thái này E/F/Enter trả nhắc đã hoàn tất hoặc bị từ chối có giải thích, không sinh một hoàn tất mới. Chỉ R hai lần tạo lượt mới.

### 7.6. RequestReset có xác nhận không chạy đua thời gian

```text
RequestReset
  ValidateSession; fail -> return
  nếu ResetArmed==false:
    ResetArmed=true
    SetResult(RESET_CONFIRM,
      "R lần nữa để xóa tiến trình lượt này; phím hành động khác để hủy.")
    return
  ResetArmed=false
  RunEpoch += 1
  NextIndex=0; AcceptedCount=0; RejectedActionCount=0
  ClearRead
  State=Intro
  SetResult(RESET_DONE,
    "Lượt mới đã sẵn sàng. Vị trí được giữ nguyên; Enter để bắt đầu.")
```

HelpVisible và LargeText được giữ qua reset vì chúng là lựa chọn trình bày, không phải thành tích. CandidateId được RefreshPrompt tính lại, không sao chép từ lượt cũ. Không teleport, không reload level, không tự đóng ứng dụng.

Hai lần R phải là hai lần Pressed riêng; giữ phím không được thực hiện hai action. Người triển khai cần kiểm điều này trên input thực. Nếu hệ input đã sửa tạo repeat action, thêm guard bỏ auto-repeat hoặc dùng trigger một lần; không nhận kết quả bằng cách “bấm thật khéo”.

Giới hạn integer không phải câu đố của người chơi. Nếu RunEpoch chạm giới hạn lưu trữ trong một phiên bất thường, EnterSetupError(EPOCH_LIMIT) trước khi cộng; không wrap về mã có thể trùng. Trong fixture, không cần chơi đủ số lượt để test tràn: kiểm nhánh bằng một ca dữ liệu dựng và ghi rõ đó không là runtime stress test.

### 7.7. Trợ giúp và chữ lớn không có quyền sửa luật

ToggleHelp đảo HelpVisible; không sửa NextIndex, ReadId hoặc State. Nội dung gợi ý có hai lớp trong cùng bảng:

- Nhắc điều khiển và mục tiêu: “E đọc, F ghi. Đi theo hành trình từ phác thảo, qua thử mẫu, tới trưng bày.”
- Giải thích phục hồi: “Sai thứ tự không mất tiến trình. Đủ 3/3 thì tới bảng kết thúc.”

Trong màn dạy đọc hiểu này, trợ giúp công khai thứ tự là lựa chọn được phép. Nếu người thiết kế muốn đánh giá tự suy luận, ghi việc mở trợ giúp trong biên bản; không âm thầm trừ điểm hoặc giấu rằng trợ giúp đã cung cấp lời giải.

ToggleLargeText đảo LargeText rồi PublishView. Việc đổi kiểu chữ không nên phát lại âm, mở trạm hoặc xóa bản đọc. Các hiệu ứng không liên quan làm người chơi khó phân biệt “đổi cách đọc” với “đổi trò chơi”.

## 8. HUD, thông tin trong cảnh và khả năng tiếp cận

### 8.1. WBP_RouteHUD chỉ là màn hình của dữ liệu đã quyết định

Tạo User Widget với SafeZone, Canvas Panel và các vùng chữ:

| Nhóm | Nội dung | Vị trí gợi ý |
|---|---|---|
| ObjectiveText + ProgressText | Mục tiêu hiện tại và 0/3–3/3 | Góc trên trái |
| ContextText | Đang gần trạm nào, E/F làm gì | Gần cạnh dưới, không che nhân vật |
| ReadTextBlock | Nhãn vừa đọc hoặc placeholder | Bảng dưới trái |
| ResultText | Kết quả action và cách sửa | Cạnh bảng đọc |
| HelpPanel | Điều khiển, luật phục hồi | Khu riêng khi HelpVisible |
| ResetText | Câu xác nhận đặt lại | Trên vùng kết quả khi ResetArmed |

Mọi vùng là TextBlock hoặc Border không tương tác; root dùng chế độ không nhận hit test cho cả cây trong fixture. Không thêm Button chưa có tuyến input và focus tương ứng. Set Input Mode Game Only và các phím PC giữ cùng quyền nhận input trong toàn lượt.

Các label ngắn đã được kiểm soát nội dung. Trong chế độ chuẩn, dùng mục tiêu cỡ 26, nội dung cỡ 22; chế độ lớn dùng 32 và 28. Đây là cỡ khởi điểm để kiểm trên viewport 1280×720 và 1920×1080, không phải tuyên bố đạt chuẩn ở mọi độ phân giải hoặc mức DPI.

Cho wrap chữ, chừa khoảng giữa nhóm, không dùng một TextBlock chung ghi đè qua lại. Nếu layout lớn bị tràn, sửa bố cục/nội dung theo đúng điều kiện kiểm; không giảm chữ ngầm khiến T “chữ lớn” không còn tác dụng.

[UMG UI Designer Quick Start, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/umg-ui-designer-quick-start-guide-in-unreal-engine?application_version=5.6) trình bày Widget Blueprint và cách đưa UI lên viewport. Bài này chỉ dùng cơ chế UI đó; nội dung, state và luật bảo tàng là thiết kế riêng.

### 8.2. ApplyView và PublishView

ApplyView nhận struct, Set Text từng field, Set Visibility cho HelpPanel/ResetText, đổi màu kèm chữ trạng thái và áp font tương ứng. Có thể tạo hai struct SlateFontInfo cho từng cấp chữ để Set Font; không nhân kích thước hiện tại mỗi lần nhận view, tránh chữ lớn dần vô hạn.

PublishView của Manager đọc State trước:

- Intro: mục tiêu và Enter bắt đầu; tiến trình 0/3; bản đọc trống.
- Exploring: bước tiếp theo từ RequiredIds[NextIndex]; chữ tiến trình đúng NextIndex.
- ReadyToLeave: “Đủ ba ghi nhận. Tới bảng kết thúc và E xác nhận.”
- Succeeded: tiêu đề hoàn tất; giữ 3/3; nhắc R hai lần nếu muốn làm lại.
- SetupError: thông báo lỗi thiết lập; không ghi “bạn làm sai”; không trình bày như màn đang chờ hoàn thành.
- Ended: không gọi widget đã bị gỡ.

Trước khi truy cập RequiredIds[NextIndex], kiểm NextIndex<3. Đừng chỉ ẩn TextBlock rồi để binding vẫn truy cập phần tử ngoài mảng.

### 8.3. Không đồng nhất một số hỗ trợ với “đã tiếp cận được cho mọi người”

Fixture không buộc nghe âm, phân biệt đỏ/xanh hoặc thực hiện thao tác trong thời gian ngắn. Chữ lớn, nhãn động từ và xác nhận reset là những quyết định giảm rào cản. Chúng chưa chứng minh toàn bộ màn có thể sử dụng với mọi công nghệ hỗ trợ.

Tài liệu [Supporting Screen Readers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/supporting-screen-readers-in-unreal-engine?application_version=5.6) mô tả hỗ trợ và tùy chọn accessibility của UMG, đồng thời đánh dấu tính năng experimental. Muốn công bố hỗ trợ screen reader cần cấu hình đúng phiên bản, kiểm đọc và thứ tự nội dung trên nền tảng đích; bài chưa thực hiện việc đó.

Bàn phím hard-code của prototype cũng chưa là rebinding. Trong sản phẩm thật, ánh xạ thao tác, hỗ trợ controller, hiển thị tên phím và focus phải được thiết kế cùng nhau. Không thêm một dòng “có thể đổi phím” vào bản mô tả nếu chưa có luồng để đổi và kiểm.

## 9. Hoàn thiện vòng đời và tích hợp map

### 9.1. Một đường dữ liệu đầu-cuối

Giả sử người chơi đã Enter và đến vùng A. Chuỗi cần dựng là:

```text
PC: E Pressed
 -> Manager.RequestInspect
 -> ValidateSession
 -> FindStationAtPawn trả đúng A
 -> ReadId=A, ReadEpoch=RunEpoch
 -> PublishView cho thấy nội dung A

PC: F Pressed
 -> Manager.RequestRecord
 -> ValidateSession
 -> FindStationAtPawn trả mới đúng A
 -> kiểm bản đọc, chưa ghi, ExpectedId=A
 -> NextIndex: 0 -> 1; AcceptedCount: 0 -> 1
 -> ClearRead
 -> Result=RECORD_ACCEPTED
 -> HUD: 1/3, cần bản thử, không giữ nội dung A như bản đọc hiện tại
```

Nếu người chơi đi khỏi A giữa E và F, lần kiểm mới phải từ chối. Không cần tạo lỗi thời gian cực nhỏ để giải thích điều này: một ca đi rõ ra ngoài 180 uu đã đủ kiểm hợp đồng. Giá trị ở đúng biên được kiểm bằng dữ liệu dựng riêng.

### 9.2. EnterSetupError và Shutdown

EnterSetupError(Code) đặt State=SetupError, bReady=false, ClearRead, ResetArmed=false; dừng cả hai timer. Nếu HUDRef còn hợp lệ, ApplyView một view lỗi trực tiếp. Không gọi lại ValidateSession từ hàm lỗi rồi rơi vào vòng đệ quy. Ghi Code, RunEpoch và đầu vào cần thiết cho người dựng, không tăng RejectedActionCount.

Shutdown được gọi từ EndPlay của Manager, có tính lặp an toàn:

1. Đặt State=Ended, bReady=false trước mọi lời gọi ra ngoài.
2. Clear And Invalidate cả InitHandle và PromptHandle.
3. Nếu PCRef còn hợp lệ, gọi ClearManagerIfSame(this); hàm ấy chỉ xóa reference nếu còn trỏ đúng this.
4. Nếu HUDRef hợp lệ, Remove From Parent rồi đặt None.
5. Xóa PawnRef, PCRef và bản đọc; không gọi PublishView sau khi widget đã gỡ.

EndPlay của PC báo ClientDetached(this) cho Manager còn hợp lệ. Manager chỉ xử lý khi caller đúng PCRef và State chưa Ended; sau đó Shutdown. ClearManagerIfSame không gọi ClientDetached ngược lại. Hai đường có điều kiện này tránh vòng thông báo qua lại.

### 9.3. Trình tự lắp ráp

- Tạo Enum/Struct trước, sau đó Station, HUD, Manager, PC và GameMode.
- Giữ nền di chuyển của template, chọn PC_MuseumRoute trong GM_MuseumRoute.
- Tạo map và hình học theo bảng, đặt một PlayerStart và đúng bốn Station.
- Gán StationId, role, nội dung và vị trí; kiểm bốn ApproachPoint.
- Đặt đúng một Manager, gán StationRefs theo danh sách tường minh.
- World Settings của map dùng GM_MuseumRoute; kiểm không có Pawn đặt sẵn Auto Possess gây thêm người chơi.
- Dựng các hàm theo thứ tự khởi tạo → view → đọc → ghi → kết thúc → reset → dọn dẹp.
- Compile từng Blueprint và xử lý lỗi cụ thể; chưa có chạy engine thì hồ sơ vẫn NOT RUN.
- Khi thử, xác nhận class PC/Pawn và map hiệu lực trước khi kết luận về luật.

## 10. Nghiệm thu: luật đúng chưa có nghĩa trải nghiệm đã rõ

### 10.1. Bộ ca kỹ thuật độc lập

Mỗi ca phục hồi đúng điều kiện đầu đã ghi. Không cộng dồn ca reset vào ca sai thứ tự rồi coi sai khác là lỗi ngẫu nhiên. Mọi hàng dưới đây là Expected; cột Observed hiện **NOT RUN**.

| Mã | Điều kiện và thao tác | Expected |
|---|---|---|
| L01 | Phiên mới, cấu hình đúng, chưa Enter | Intro, epoch=1, 0/3, không tự ghi trạm |
| L02 | Enter hai lần | Lần đầu Exploring; lần hai không tăng epoch hoặc tiến trình |
| L03 | Ở A, F trước E | READ_REQUIRED, 0/3 |
| L04 | Ở A, E rồi F | 1/3; bản đọc xóa; cần B |
| L05 | Sau L04, F ngay tại A | READ_REQUIRED; vẫn 1/3 |
| L06 | Sau L04, E rồi F tại A | ALREADY_RECORDED; vẫn 1/3 |
| L07 | Từ 0/3, E rồi F tại B | ORDER_MISMATCH; vẫn 0/3, không chuyển sang C |
| L08 | E tại A rồi rời vùng, F | Không ghi A; bản đọc hết hiệu lực |
| L09 | Từ 0/3, E tại EXIT | EXIT_LOCKED; giữ 0/3, giải thích còn thiếu |
| L10 | Đúng A–B–C, mỗi trạm E rồi F | ReadyToLeave, 3/3, chưa Succeeded |
| L11 | Từ L10, E tại EXIT | Một lần Succeeded, tổng kết đúng |
| L12 | Đã Succeeded, bấm E/F/Enter | Không sinh hoàn tất lần hai hoặc lượt mới |
| L13 | Có 1/3, R rồi H | Hủy xác nhận; mở trợ giúp, vẫn 1/3 |
| L14 | Có 1/3, R thả rồi R | Epoch+1, Intro, 0/3; vị trí giữ nguyên |
| L15 | E ở B sau reset khi chưa Enter | ACTION_NOT_ACTIVE; không dùng bản đọc lượt cũ |
| L16 | Bật T nhiều lần, mở H | Font chỉ đổi giữa hai bộ; luật và bản đọc không tự đổi |
| L17 | Registry thiếu C hoặc trùng Id | SetupError, không bắt đầu hoặc tự chọn bản sao |
| L18 | Hai vùng chồng do sửa tọa độ | Bị audit từ chối; không chọn tùy thứ tự array |
| L19 | Pawn bị thay ngoài hợp đồng | SESSION_CHANGED; không dùng Pawn cũ tiếp tục |
| L20 | Kết thúc map giữa một lượt | Không timer, HUD hoặc binding của map cũ còn tác dụng |

Ở L08, kết quả cụ thể có thể NO_STATION hoặc READ_REQUIRED nếu đã tới trạm khác. Mục tiêu bất biến là không ghi A từ bản đọc cũ; đừng biến hai nhánh hợp lệ thành một lỗi chỉ vì người thử đi theo hai hướng khác nhau.

Ca dữ liệu cho biên: tại cùng Z, khoảng cách XY=180 được nhận, 180.1 bị loại; tại cùng XY, Dz=140 được nhận, 140.1 bị loại. Các số này kiểm logic so sánh theo đặc tả. Việc nhập tọa độ dựng hoặc tính tay không phải bằng chứng nhân vật thực đứng được ở mọi vị trí ấy.

### 10.2. Hồ sơ bằng chứng tối thiểu

Mỗi lần thực hiện ghi:

```text
EngineVersion / BuildType / Map / FixtureRevision
PawnClass / ControllerClass / CapsuleDimensions
Viewport / DPI / TextMode / InputDevice
CaseId / RunEpoch / StateBefore / NextIndexBefore
Action / StationIdFresh / DistanceXY / DifferenceZ
ReadIdBefore / ReadEpochBefore
Reason / StateAfter / NextIndexAfter
Observed / PASS|FAIL|NOT RUN / EvidenceReference
```

Không điền Expected vào Observed. Print String chỉ là một kênh quan sát; không phải lưu log phân tích hoàn chỉnh hoặc bằng chứng người dùng đã hiểu. Không cần ghi tên người chơi, tài khoản hay nội dung ngoài nhiệm vụ. Biên bản thiết kế có thể dùng mã phiên vô danh cục bộ.

Tách lỗi triển khai và lỗi truyền đạt:

- NextIndex tăng khi F chưa đọc: lỗi luật/graph.
- NextIndex đúng nhưng người thử không biết F làm gì: vấn đề truyền đạt, input hoặc bố cục cần điều tra.
- Người thử đọc rõ và vẫn thích một thứ tự khác: cần hỏi họ hiểu nội dung ra sao, chưa đủ để gọi UI lỗi.
- Giao diện chưa xuất hiện do sai GameMode: chưa thể đánh giá nhịp trải nghiệm.

### 10.3. Kế hoạch quan sát người chơi

Một vòng quan sát nhỏ bắt đầu bằng câu trung tính: “Hãy thử hoàn thành phòng này; bạn có thể nói điều mình đang nghĩ.” Không đọc trước thứ tự A–B–C hoặc giải thích ngay mỗi lần họ dừng lại, nếu câu hỏi đang là họ tự hiểu được bao nhiêu.

Sau lượt, hỏi:

1. Bạn nghĩ mình cần làm gì để hoàn thành?
2. Khi một thao tác không được chấp nhận, bạn hiểu lý do nào?
3. Điều gì cho bạn biết tiến trình vẫn còn?
4. Khi có 3/3, bạn chờ điều gì xảy ra?
5. Hỗ trợ nào hữu ích, và chỗ nào vẫn khó đọc hoặc khó thao tác?

Một người thử không tìm A có thể do không nhìn thấy nhãn, nhầm động từ, hiểu sai “bắt đầu” hoặc không điều khiển camera tốt. Chọn thay đổi dựa trên bằng chứng, không sửa bốn thứ cùng lúc rồi gán thành công cho màu biển.

### 10.4. Vòng sửa nhỏ và tiêu chí dừng

Chọn một giả thuyết, một thay đổi, một nhóm ca hồi quy. Ví dụ: giả thuyết EXIT chưa đủ rõ sau 3/3; đổi ObjectiveText ở ReadyToLeave để nêu chính xác E tại bảng kết thúc; kiểm L10–L12 và quan sát khả năng tự kết thúc.

Gói bàn giao gồm map/Blueprint đúng revision, phiếu thiết kế, ma trận ca, hồ sơ quan sát, vấn đề chưa giải và lý do chọn quyết định. Người nhận phải biết phần nào đã dựng, phần nào đã chạy và phần nào chỉ là giả thuyết.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân và hệ quả có thể có | Cách sửa cụ thể |
|---|---|---|
| Người chơi tới cuối nhưng không biết làm gì | Đích không gian bị dùng thay mục tiêu; họ tưởng đứng gần là hoàn tất | Viết điều kiện ghi nhận và xác nhận; đối chiếu L09–L11 |
| Đi qua trạm đã tự tăng số | Gắn tiến trình vào overlap hoặc timer, làm mất động từ cam kết | Chỉ RequestRecord được tăng NextIndex; đi qua cả ba mà không F để kiểm |
| Ở ngoài vùng vẫn ghi được | Tin CandidateId cũ của prompt nên quyền cam kết lấy từ dữ kiện cũ, làm số tiến trình sai dù hình HUD có vẻ hợp lý | Tính FindStationAtPawn mới trong action; đối chiếu trạm, ReadId và epoch ở L08 trước/sau F |
| Sai thứ tự làm về 0/3 | Nhánh từ chối gọi chung hàm reset, làm mất dữ liệu hợp lệ và phá cam kết sai không mất tiến trình | Tách Reject khỏi RequestReset; kiểm NextIndex/AcceptedCount/State trước và sau L07 |
| Mọi lỗi đều hiện “không hợp lệ” | Chỉ có mã nội bộ nên người chơi không biết sửa gì, dễ lặp lại cùng thao tác mà không học được luật | Ánh xạ Reason sang câu chỉ bước tiếp và điều giữ nguyên; quan sát lần từ chối đầu, không đọc hộ đáp án |
| 3/3 nhưng chưa có tổng kết | Trộn đủ nội dung với Succeeded; UI không nói còn bước cuối | Giữ ReadyToLeave và hướng dẫn EXIT; không tự đổi luật để che chữ thiếu |
| Nhân vật không di chuyển khi HUD hiện | Widget/focus/input mode đổi quyền nhận phím, nên lỗi tích hợp bị hiểu nhầm thành bố cục hoặc tốc độ không tốt | Kiểm Game Only, cây không hit-test và controller thực; xác nhận lại nền di chuyển trước khi sửa tốc độ Pawn |
| Reset xong vẫn ghi từ nhãn cũ | ReadId hoặc ReadEpoch chưa xóa, gây tiến trình xuyên lượt | ClearRead và tăng epoch trước Intro; kiểm L14–L15 |
| T làm chữ to mãi hoặc tràn | Nhân font hiện tại mỗi refresh thay vì hai bộ cố định, khiến chữ lớn làm mất nội dung cần đọc và che điều khiển | Áp cỡ chuẩn/lớn trực tiếp; kiểm nhiều lần ở hai viewport, cả nội dung dài và bảng trợ giúp |
| Người dựng báo mọi ca PASS | Gán expected/log mẫu làm observed; chất lượng chưa được chứng minh | Giữ NOT RUN tới khi có bằng chứng từng ca, lưu cả sai khác |

## 12. Bài thực hành

Mỗi bài bắt đầu từ fixture nền; không cộng dồn các thay đổi. Trình bày quyết định, dữ kiện và lý do trước khi mở đáp án. Bài 1 xây hợp đồng, bài 2 lần theo biên trạng thái, bài 3 thiết kế phản hồi, bài 4 phân loại bằng chứng và bài 5 tổng hợp một vòng sửa. Lời giải phải chỉ rõ đầu ra được yêu cầu; không cần thực sự chạy Unreal để trả lời các tình huống trên giấy.

**Bài 1 — Từ mô tả tới hợp đồng.** Một bản brief chỉ ghi “khám phá phòng bảo tàng cho tới khi thấy đủ”. Viết lại một mục tiêu kiểm được, hai luật hành động và một điều kiện kết thúc, không thêm nội dung hay cơ chế mới.

**Bài 2 — Lần theo dữ liệu.** Epoch=4, NextIndex=1, ReadId=B, ReadEpoch=4. Người chơi rời B sang C rồi bấm F trước lần RefreshPrompt tiếp theo. Giả sử C là vùng duy nhất hiện tại. Nêu Reason và các biến phải giữ/xóa.

**Bài 3 — Phục hồi không trừng phạt.** Từ 0/3, người chơi đọc B rồi F và bị từ chối. Soạn câu phản hồi không chỉ dùng mã lỗi, nêu bước tiếp theo và nói rõ dữ liệu nào không đổi. Không tiết lộ thêm cơ chế ngoài luật đã công khai.

**Bài 4 — Phân loại bằng chứng.** Người dựng có ảnh 3/3, log RECORD_ACCEPTED ba lần không có epoch và một video người thử tự đi tới EXIT nhưng chưa bấm E. Có được báo L11 PASS hoặc người thử đã hiểu cách kết thúc không? Nêu dữ kiện còn thiếu.

**Bài 5 — Thử một thay đổi.** Hai người thử đều dừng sau 3/3. Thiết kế một thay đổi nhỏ và kế hoạch kiểm lại; chỉ ra kết luận nào chưa thể rút từ hai quan sát. Nộp một bảng gồm giả thuyết, một yếu tố thay đổi, các ca hồi quy, dấu hiệu cần quan sát và điều kiện giữ/hoãn quyết định. Không tự đặt số liệu playtest chưa có.

<details>
<summary>Đáp án và giải thích bài thực hành</summary>

1. Có thể viết “đọc và ghi ba giai đoạn theo A–B–C rồi E tại EXIT”. Luật: đứng gần không tự ghi; F cần bản đọc mới của đúng trạm. Kết thúc là ReadyToLeave cộng action EXIT hợp lệ. Chủ đề và cảm xúc không thay được các cổng này.
2. FindStationAtPawn trả mới C. ReadId=B không khớp C nên READ_REQUIRED; ClearRead đặt Id=None/Epoch=0. NextIndex=1, AcceptedCount=1 và State=Exploring giữ nguyên; không ghi B từ prompt cũ, cũng không xét thứ tự C trước guard bản đọc.
3. Ví dụ: “Hãy bắt đầu từ bản phác thảo. Bạn vẫn ở 0/3; không mất tiến trình.” NextIndex, State và epoch giữ nguyên. Reason=ORDER_MISMATCH cho log; RejectedActionCount có thể tăng. Câu cần giải thích cách phục hồi, không trách người chơi.
4. Chưa đủ. 3/3 mới chứng minh một hình ảnh tiến trình; log cần ghép đúng lượt và trạng thái, còn L11 cần E tại EXIT và Succeeded một lần. Video chỉ cho thấy họ đến nơi. Muốn biết họ hiểu cần quan sát/hỏi trung tính; không thay lời họ bằng suy đoán.
5. Có thể sửa duy nhất mục tiêu ReadyToLeave thành “Đến bảng kết thúc và bấm E”. Hồi quy L10–L12, rồi quan sát lượt độc lập với cùng revision khác biệt đã ghi. Bảng quyết định có thể đặt giả thuyết là thông tin bước cuối chưa rõ; yếu tố thay đổi chỉ là ObjectiveText; dấu hiệu cần quan sát là người thử tự mô tả và thực hiện E tại EXIT mà không được nhắc thêm. Nếu luật hồi quy sai thì sửa triển khai trước; nếu có bằng chứng mới nhưng chưa phân biệt được lý do dừng thì hoãn kết luận, không tiếp tục đổi bố cục cùng lúc. Hai người dừng gợi ý vấn đề đáng kiểm, chưa chứng minh nguyên nhân duy nhất hay tỷ lệ ảnh hưởng trong mọi đối tượng.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao đường A → B → C có thể được đi đúng mà người chơi chưa hiểu luật?
2. Tại sao timer prompt không được cấp quyền ghi nhận?
3. Sau ghi A, F ngay khác gì E rồi F tại A?
4. Vì sao SetupError không nên tăng bộ đếm người chơi làm sai?
5. Hỗ trợ chữ lớn có đủ để công bố hỗ trợ screen reader không?
6. Điều gì phân biệt đặt lại dữ liệu với khởi động lại toàn level?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Một hành lang bắt buộc có thể quyết định thứ tự thay người chơi; cần câu hỏi/quan sát hiểu biết, không chỉ vị trí cuối.
2. Prompt là snapshot có thể chậm; action phải kiểm vị trí, trạm và phiên ngay lúc được yêu cầu. Nếu timer được tăng tiến trình, cùng một ý định có thể tạo số lần ghi khác nhau theo nhịp cập nhật và việc đứng gần sẽ thay thế hành động cam kết F.
3. Ghi thành công đã ClearRead nên F ngay trả READ_REQUIRED; đọc lại tạo bản đọc hợp lệ rồi guard đã ghi trả ALREADY_RECORDED.
4. Thiếu trạm hoặc sai phiên là lỗi thiết lập/tích hợp, không phải lựa chọn của người chơi. Trộn hai loại làm sai phân tích thiết kế.
5. Không. Cần cấu hình accessibility đúng phiên bản, thứ tự đọc và kiểm công nghệ hỗ trợ trên nền tảng đích; bài chưa có bằng chứng ấy.
6. Reset mẫu chỉ đổi epoch, dữ liệu tiến trình và Intro, giữ vị trí cùng lựa chọn trình bày. Reload level tái tạo vòng đời và vị trí theo quy trình khác.

</details>

## 14. Checklist nghiệm thu / rà soát

- [ ] Mục tiêu có động từ, điều kiện hoàn tất và bằng chứng quan sát.
- [ ] Mỗi từ chối nói rõ điều không đổi và cách phục hồi.
- [ ] Bố cục, thông tin và state được kiểm như ba luồng khác nhau.
- [ ] Bốn trạm có Id/role duy nhất; vùng đã audit.
- [ ] Action tính vùng mới, không tin CandidateId của timer.
- [ ] Chỉ Manager sửa tiến trình; HUD chỉ nhận snapshot.
- [ ] Reset xóa bản đọc, tăng epoch và nói rõ giữ vị trí.
- [ ] Succeeded chỉ qua cổng EXIT, không chỉ từ số 3/3.
- [ ] H/T không tự đổi luật; input và chữ được kiểm ở điều kiện ghi rõ.
- [ ] Timer, widget và binding được dọn khi kết thúc.
- [ ] Mỗi ca có Expected/Observed riêng; chưa chạy giữ NOT RUN.
- [ ] Báo cáo tách graph đúng, người chơi hiểu và sở thích trải nghiệm.
- [ ] Mỗi cổng bàn giao có revision/dữ kiện tương ứng; không ghép log từ lượt hoặc phiên khác.
- [ ] Một vòng sửa nêu một giả thuyết, một thay đổi và tiêu chí giữ/hoãn quyết định, không bịa số liệu quan sát.

## 15. Tài liệu tham khảo

- [Project Setup and Level Blockout — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/designer-01-project-setup-and-level-blockout-in-unreal-engine?application_version=5.6): tra phác ý tưởng, nhịp không gian và dựng hình đơn giản trước hoàn thiện mỹ thuật; không thay hồ sơ kiểm luật của fixture.
- [Third Person Template — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/third-person-template-in-unreal-engine?application_version=5.6): đối chiếu nhân vật, camera và lựa chọn None cho template chuẩn trước khi thêm Manager; không tự nhận mọi biến thể có cùng input.
- [Gameplay Framework Quick Reference — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-framework-quick-reference-in-unreal-engine?application_version=5.6): phân biệt Pawn, PlayerController, HUD và lớp quy định luật trước khi giao quyền sửa tiến trình cho Manager của bài.
- [UMG UI Designer Quick Start — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/umg-ui-designer-quick-start-guide-in-unreal-engine?application_version=5.6): tra Widget Blueprint, Create Widget và việc đưa HUD lên viewport; chỉ dùng cơ chế UI, không nhập luật chơi từ ví dụ của nguồn.
- [Supporting Screen Readers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/supporting-screen-readers-in-unreal-engine?application_version=5.6): tra tùy chọn accessibility của UMG và cảnh báo experimental; chữ lớn không thay kiểm screen reader trên nền tảng đích.

Các liên kết đã đối chiếu ở nhánh tài liệu 5.6; engine của người học chưa được xác nhận. Tên hàm tự tạo, dữ kiện bảo tàng và ma trận nghiệm thu thuộc fixture này, không là API Epic. Nếu phiên bản project khác, ghi khác biệt và kiểm lại tích hợp; không biến đặc tả chưa chạy thành cam kết tương thích.
