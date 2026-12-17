# Phân biệt Play In Editor, Simulate và chạy trò chơi trong cửa sổ riêng

> **Trọng tâm bài học:** chọn SIE, PIE trong viewport, PIE ở cửa sổ mới hoặc Standalone Game theo bằng chứng cần thu, không theo số cửa sổ đang thấy. **Nguyên tắc cốt lõi:** giữ cùng một mốc đầu vào, phân biệt thế giới đang đọc với nơi nhận input, rồi kết thúc và kiểm tra mốc trước khi so sánh lượt tiếp theo.

Chạy được cảnh chưa đủ để biết mình đang kiểm tra điều gì. Cùng một Level có thể đang được sửa trong Editor, được mô phỏng để quan sát chuyển động, hoặc được chơi qua một Pawn với camera và input của người chơi. Hai cửa sổ xuất hiện cạnh nhau cũng chưa chứng minh chúng thuộc hai tiến trình.

Bài này xây dựng một bàn thử nhỏ để trả lời ba câu hỏi: thế giới có đang chạy không, ai đang điều khiển góc nhìn, và dữ liệu nào còn lại sau khi kết thúc phiên? Các bước và kết quả dưới đây là thiết kế bài thực hành, không phải báo cáo đã chạy Unreal. Hãy ghi kết quả thực tế trên phiên bản engine của bạn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn chế độ chạy theo câu hỏi cần kiểm tra thay vì chỉ nhấn lại nút Play.
2. Phân biệt SIE, PIE trong Selected Viewport, New Editor Window (PIE) và Standalone Game.
3. Tách trạng thái chạy, focus bàn phím/chuột và quyền điều khiển Pawn.
4. Giữ nguyên một mốc Level để so sánh các lượt, không vô tình đưa kết quả mô phỏng vào bản thiết kế.
5. Ghi một báo cáo đủ bối cảnh và chỉ ra phần chưa được kiểm tra bằng bản đóng gói.

## 1. Mô hình tư duy: thế giới, người điều khiển và nơi hiển thị

### 1.1. Level được sửa không phải mọi thế giới đang chạy

Gọi bản Level bạn đang thiết kế là **mốc Editor**. Đây là nơi bạn đặt Actor, lưu bố cục và chuẩn bị đầu vào của bài thử.

Khi bắt đầu preview trong Editor, Unreal có thể tạo thế giới chạy từ Level đó. Vị trí của một vật đang rơi thuộc phiên chạy; không nên xem nó là vị trí đặt ban đầu đã lưu. Epic mô tả cơ chế nhân bản Level để preview và chức năng chủ động giữ một số thay đổi từ mô phỏng trong [In-Editor Testing](https://dev.epicgames.com/documentation/en-us/unreal-engine/ineditor-testing-play-and-simulate-in-unreal-engine?application_version=5.6).

Để đọc đúng một con số trong Details, luôn hỏi:

- Actor này thuộc mốc thiết kế hay phiên chạy?
- Tôi đang chọn đúng bản của Actor đó không?
- Giá trị đang thay đổi vì mô phỏng hay vì tôi nhập bằng Editor?
- Sau khi Stop, có bằng chứng nào cho thấy thay đổi đã đi vào Level gốc?

Đây là cách kiểm soát dữ liệu, không chỉ là cách sử dụng toolbar.

### 1.2. Camera di chuyển chưa chứng minh người chơi điều khiển được Pawn

Có thể bạn đang bay bằng camera Editor trong khi vật thể vẫn mô phỏng. Cũng có thể game đã chạy nhưng bàn phím đang thuộc ô tìm kiếm.

Tách ba trạng thái:

| Trạng thái | Câu hỏi cần trả lời | Dấu hiệu thích hợp |
|---|---|---|
| Phiên có chạy không? | Thời gian và hành vi đã bắt đầu chưa? | Vật thử đổi trạng thái theo thiết kế |
| Focus thuộc đâu? | Phím và chuột đang đi tới cửa sổ/panel nào? | Phản ứng sau khi chủ động chọn đúng vùng |
| Có điều khiển người chơi không? | Input có được đưa tới Pawn dự kiến không? | Nhân vật và camera gameplay phản ứng đúng |

Đừng sửa input mapping chỉ vì nhấn W mà ô search nhận chữ.

### 1.3. Nơi hiển thị và mô hình tiến trình là hai trục khác nhau

Một **cửa sổ** là vùng giao diện hệ điều hành. Một **tiến trình** là phiên chương trình có định danh và không gian chạy riêng. Một tiến trình có thể có nhiều cửa sổ; Unreal cũng có thể dựng nhiều thế giới preview để thử nhiều người chơi.

Trong cấu hình nhiều người chơi, tùy chọn Run Under One Process ảnh hưởng cách chạy các phiên. Một ảnh chụp hai cửa sổ không đủ để khẳng định đã thử hai tiến trình độc lập. Epic giải thích các thế giới PIE và lựa chọn này trong [Play In Editor Multiplayer Options](https://dev.epicgames.com/documentation/en-us/unreal-engine/play-in-editor-multiplayer-options-in-unreal-engine?application_version=5.6).

Bài này giữ một người chơi, không mạng và không bật server riêng. Mục đích là cô lập khác biệt giữa các kiểu preview, chưa thử multiplayer.

## 2. Bốn cách chạy cần phân biệt

### 2.1. Simulate In Editor: quan sát thế giới đang thực thi

**SIE** phù hợp khi bạn cần quan sát một quá trình mà chưa cần thao tác bằng nhân vật: một hộp rơi, một bộ phận chuyển động hoặc một hành vi tự động trong cảnh.

Khác biệt quan trọng không phải “SIE chỉ xem hình”. Mô phỏng vẫn thực thi công việc của thế giới; bạn đang dùng công cụ quan sát của Editor thay vì bắt đầu lượt điều khiển nhân vật theo cách chơi thông thường.

Đối với bàn thử của bài này:

- Hộp động phải bắt đầu rơi nếu điều kiện physics hợp lệ.
- Góc nhìn ban đầu được chọn trước khi SIE, để quan sát cả hộp và sàn.
- Không lấy việc camera Editor bay được làm kết quả kiểm tra input nhân vật.
- Khi cần đổi sang điều khiển trong viewport tương thích, tìm thao tác Possess và kiểm tra trạng thái thực tế.

Không suy từ ví dụ một người chơi rằng mọi Pawn do gameplay tạo ra đều vắng mặt trong SIE. Một dự án có thể tự spawn Actor bằng logic riêng. Ta chỉ không dùng lượt SIE ban đầu làm bằng chứng rằng đường chơi của người dùng đã hoạt động.

### 2.2. PIE trong Selected Viewport: thử đường chơi nhanh

**PIE** là Play In Editor. Với Selected Viewport, vùng nhìn Level đang chọn được dùng để chơi.

Bàn thử sẽ yêu cầu bắt đầu từ PlayerStart đã đặt, điều khiển nhân vật và quan sát hộp. Cách này giúp phát hiện vấn đề ở đường đi thực của người chơi, thay vì chỉ kiểm tra cảnh bằng camera tự do.

Hai thao tác dễ nhầm:

- **Thả chuột khỏi vùng game** để dùng panel không có nghĩa là đã thoát phiên.
- **Eject** khỏi điều khiển người chơi không có nghĩa là Stop; thế giới có thể tiếp tục chạy.

Trong viewport tương thích, việc đổi giữa Eject và Possess phục vụ quan sát rồi quay lại chơi. Đừng chờ nút này có cùng tác dụng ở mọi kiểu cửa sổ.

### 2.3. New Editor Window (PIE): một cửa sổ chơi riêng

Lựa chọn này giúp so sánh game với mốc Editor mà không dùng chính Level Viewport làm bề mặt chơi.

Một trường hợp rất có ích: hộp trong cửa sổ game đã nằm trên sàn, nhưng hộp trong Level Viewport phía sau vẫn đang ở độ cao ban đầu. Hai hình không tự mâu thuẫn; trước hết phải xác định chúng đang hiển thị hai thế giới nào.

Trong cấu hình một người chơi thông thường của bài, đây vẫn là PIE. Đừng đổi tên nó thành “bản xuất” chỉ vì có khung cửa sổ Windows. Cũng đừng mặc định dùng được Eject/Possess như Selected Viewport.

Danh sách các lựa chọn và phạm vi của chúng được mô tả trong [Playing and Simulating](https://dev.epicgames.com/documentation/en-us/unreal-engine/playing-and-simulating-in-unreal-engine?application_version=5.6). Tên và vị trí nút có thể thay đổi theo phiên bản hoặc bố cục, nên hãy đọc nhãn lựa chọn đang dùng.

### 2.4. Standalone Game: preview game độc lập hơn với giao diện Editor

Với chế độ Standalone Game được mô tả trong tài liệu UE 5.6, game chạy trong cửa sổ của tiến trình riêng. Đây là một bước thử hữu ích trước khi chuyển sang bản đóng gói, nhưng hai việc không tương đương.

Cần ghi rõ:

- Bạn đã chọn đúng **kiểu chạy Standalone Game**, không chỉ chọn Play Standalone trong **net mode**.
- Cửa sổ/process quan sát thực tế có khớp kiểu chạy dự định không.
- Map và nội dung cần thử đã được lưu trước khi khởi chạy.
- Cách dừng là đóng/thoát cửa sổ game theo phiên đó; không dựa vào nút Stop của PIE để điều khiển mọi tiến trình ngoài.

Nếu cấu hình hoặc phiên bản làm hành vi khác tài liệu tham chiếu, ghi hiện tượng và thiết lập. Không sửa báo cáo để ép nó trông giống bảng lý thuyết.

### 2.5. Bảng lựa chọn theo câu hỏi

| Câu hỏi | Lượt ưu tiên trong bài | Bằng chứng cần thu |
|---|---|---|
| Hộp có thực sự mô phỏng khi không điều khiển nhân vật? | SIE | Trạng thái hộp theo thời gian, góc nhìn quan sát |
| Người chơi có bắt đầu đúng vị trí và đi được không? | PIE Selected Viewport | Vị trí bắt đầu, nhân vật, thao tác thực |
| Game trong cửa sổ có đúng kích thước và nhận input không? | New Editor Window (PIE) | Kích thước vùng chơi, focus, phản hồi |
| Có nhầm hai cửa sổ với hai tiến trình? | So cấu hình và bằng chứng process | Tên kiểu chạy và định danh tiến trình nếu cần |
| Game có hoạt động với bộ nội dung đã đóng gói không? | Ngoài phạm vi bốn preview này | Bản build, map mặc định, thiết bị và dữ liệu build |

### 2.6. Sơ đồ chọn và khép kín một lượt kiểm tra

```mermaid
flowchart TD
    A["Ghi câu hỏi và mốc Level đã lưu"] --> B{"Mốc và bàn thử hợp lệ?"}
    B -- "Chưa" --> C["Sửa điều kiện tiên quyết, chưa chấm mode"]
    C --> A
    B -- "Đúng" --> D{"Chỉ cần quan sát hành vi tự chạy?"}
    D -- "Có" --> E["SIE: quan sát hộp, không chấm input Pawn"]
    D -- "Không" --> F{"Cần kiểm chứng game ở process riêng?"}
    F -- "Có" --> G["Standalone Game: ghi mode và kiểm chứng process"]
    F -- "Không" --> H{"Cần giữ Level Viewport ở cạnh cửa sổ game?"}
    H -- "Có" --> I["New Editor Window PIE: kiểm tra focus cửa sổ"]
    H -- "Không" --> J["Selected Viewport PIE: PlayerStart và điều khiển Pawn"]
    E --> K["Thu bằng chứng, ghi đúng thế giới và phần chưa thử"]
    G --> K
    I --> K
    J --> K
    K --> L["Kết thúc đúng phiên và đọc lại mốc Editor"]
    L --> M{"Mốc còn khớp?"}
    M -- "Không" --> N["Phục hồi mốc, đánh dấu lượt bị ảnh hưởng cần chạy lại"]
    N --> A
    M -- "Có" --> O["Đối chiếu tiêu chí của lượt, không suy sang bản đóng gói"]
```

Sơ đồ chọn **lượt kiểm tra**, không mô tả chi tiết vòng đời engine. Một bài toán cần cả physics lẫn input sẽ đi qua nhiều lượt từ cùng mốc; không ghép quan sát ở hai đầu vào khác nhau thành một kết luận. Nhánh phục hồi là điều kiện bảo đảm so sánh có ý nghĩa, không phải cách che một lỗi đã xảy ra.

## 3. Đặt điều kiện trước khi so sánh

### 3.1. Chốt phiên bản và một mốc có thể phục hồi

Bài dùng thuật ngữ của Unreal Engine 5.6 trên Windows, với Third Person template tiêu chuẩn. Nếu phiên bản khác có nhãn hoặc vị trí menu khác, ghi phiên bản và dùng chức năng tương ứng, không đoán bằng hình dạng icon.

Chuẩn bị một dự án thực hành riêng hoặc bản sao được phép sửa. Không thử giữ thay đổi mô phỏng trên Level sản phẩm đang làm cùng người khác.

Dùng Third Person template giúp có sẵn nhân vật và đường input cơ bản, thay vì vừa học chế độ chạy vừa dựng Character từ đầu. Đây là khả năng nền của [Third Person Template](https://dev.epicgames.com/documentation/en-us/unreal-engine/third-person-template-in-unreal-engine?application_version=5.6); bài không yêu cầu biến thể gameplay bổ sung.

Trước mỗi lượt, ghi:

1. Map đang mở và map đã lưu.
2. Kiểu chạy được chọn bằng menu.
3. Điểm bắt đầu.
4. Số người chơi, net mode và server riêng.
5. Giá trị mốc của hai hộp.
6. Những thiết lập tạm đã đổi và cần phục hồi.

### 3.2. Đừng để vị trí camera thay thế đường bắt đầu

Để so các lượt điều khiển, chọn bắt đầu ở **Default Player Start** hoặc lựa chọn tương đương trong bản engine đang dùng.

Play From Here và bắt đầu từ camera hữu ích khi khoanh vùng lỗi, nhưng chúng có thể bỏ qua phần bắt đầu cần thử. Nếu lượt A ở PlayerStart còn lượt B ở giữa cảnh, bạn đã đổi thêm một biến.

Trong báo cáo, ghi cả **điểm bắt đầu đã chọn** và **điểm bắt đầu đã quan sát**. Dự án có logic spawn riêng có thể làm hai điều khác nhau.

### 3.3. GameMode không đúng có thể giả dạng lỗi chế độ chạy

Một map mới không tự bảo đảm sử dụng đúng nhân vật của template.

Ở bài thử, mở World Settings, xác nhận GameMode hiệu lực cho map. Dùng GameMode Third Person của dự án thực hành và kiểm tra Default Pawn Class của nó. Nếu tên asset khác, đọc tham chiếu thật, không tạo thêm Blueprint trùng tên chỉ để khớp hướng dẫn.

GameMode mặc định có thể được đặt ở cấp dự án và bị thay cho một Level. Cơ chế đó được mô tả trong [Setting Up a Game Mode](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-a-game-mode-in-unreal-engine?application_version=5.6).

Bài chỉ đọc/thiết lập phạm vi map thực hành. Không đổi GameMode toàn dự án đang dùng chung để giải quyết một lỗi spawn chưa được xác định.

### 3.4. Chuột, kích thước cửa sổ và thiết lập cá nhân

Có thể mở cấu hình Play qua Advanced Settings của menu Play hoặc phần Play trong Editor Preferences. Các lựa chọn về chuột, kích thước cửa sổ và launch parameters không nằm chung một ý nghĩa.

Đặt cửa sổ thử là 960 × 540 pixel nếu phù hợp màn hình. Đây là kích thước mục tiêu của bài, không phải độ phân giải chuẩn cho mọi game. Ghi kích thước vùng render thực tế nếu hệ điều hành hoặc cấu hình cửa sổ điều chỉnh nó.

Không thêm launch parameter, đổi mô phỏng chuột thành touch, hay bật thêm người chơi trong lượt so sánh đầu tiên. Các nhóm thiết lập được giải thích tại [Play In Editor Settings](https://dev.epicgames.com/documentation/en-us/unreal-engine/play-in-editor-settings-in-unreal-engine?application_version=5.6).

## 4. Sản phẩm mẫu: bàn thử “Hộp rơi và hộp mốc”

### 4.1. Yêu cầu đầu ra

Tạo một Level riêng `L_PlayModes` trong vùng nội dung thực hành, ví dụ:

```text
/Game/Labs/PlayModes/L_PlayModes
```

Không cần cài plugin, viết C++ hoặc tạo logic nhận thưởng. Bài dùng:

- Một sàn có va chạm.
- Một hộp đứng yên để làm đối chứng.
- Một hộp động bắt đầu trên cao.
- Một PlayerStart.
- Ánh sáng đủ nhìn rõ và GameMode có nhân vật điều khiển.

Mục tiêu không phải làm cảnh đẹp. Hai hộp phân biệt **trạng thái ban đầu**, **kết quả mô phỏng** và **thế giới đang được nhìn**.

### 4.2. Tạo sàn và hai hộp

Trong dự án Third Person thực hành:

1. Tạo Level Basic hoặc Level có ánh sáng tương đương rồi lưu ngay thành `L_PlayModes`.
2. Loại bỏ sàn thử trùng trong Level mới nếu có, chỉ giữ một sàn đúng bảng dưới; không xóa asset nguồn.
3. Đặt ba Actor dùng Basic Shape Cube. Kiểm tra mesh Cube nguồn có kích thước 100 cm và pivot ở tâm; nếu không, chọn mesh phù hợp hoặc tính lại theo kích thước thật.
4. Đặt nhãn và Transform bằng số, không dựa vào kéo gần đúng.
5. Không attach các Actor này vào nhau. Tất cả Rotation ban đầu bằng 0.
6. Giữ sàn và hộp mốc không mô phỏng vật lý.
7. Với hộp rơi, đặt Mobility là Movable, bật Simulate Physics và Enable Gravity, kiểm tra hình va chạm đơn giản phù hợp.

| Actor | Location, cm | Scale | Vai trò |
|---|---|---|---|
| `Floor_ModeLab` | (0, 0, -10) | (20, 20, 0.2) | Sàn 2000 × 2000 × 20 cm, mặt trên ở Z = 0 |
| `Box_Reference` | (-300, 0, 50) | (1, 1, 1) | Hộp 100 cm đặt trên sàn, không simulate |
| `Box_Falling` | (300, 0, 300) | (1, 1, 1) | Hộp động, đáy ban đầu cách sàn 250 cm |

Phép tính mốc:

```text
Mặt trên sàn = -10 + 20 / 2 = 0 cm
Đáy hộp mốc = 50 - 100 / 2 = 0 cm
Đáy hộp rơi ban đầu = 300 - 100 / 2 = 250 cm
```

Va chạm vật lý cần được xác nhận, không chỉ nhìn thấy một mesh. Hình va chạm và khả năng bật Simulate Physics được trình bày trong [Setting Up Collisions With Static Meshes](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-collisions-with-static-meshes-in-unreal-engine?application_version=5.6). Với bài này, dùng hình hộp đơn giản và cấu hình để hộp/sàn chặn nhau. Không chỉnh collision asset Engine dùng chung để chữa một bản đặt sai.

Nếu hộp rơi xuyên sàn, dừng ở lỗi bàn thử; chưa so sánh chế độ chạy.

### 4.3. Đặt PlayerStart và góc nhìn quan sát

Đặt PlayerStart tại khoảng `(0, -600, 150)`, hướng nhìn ban đầu về phía hai hộp. Đây là vị trí mẫu cho nền sàn ở Z = 0, không phải giá trị bắt buộc cho mọi capsule.

Kiểm tra:

- PlayerStart không chồng hình va chạm của sàn hoặc hộp.
- Nhân vật mẫu có chỗ xuất hiện.
- Đường đi từ điểm bắt đầu đến vùng hai hộp thông thoáng.
- Không có Character đặt sẵn với Auto Possess khác làm sai điều kiện.
- GameMode hiệu lực có Default Pawn Class đúng template.

Đưa camera Editor sang góc thấy cả sàn, hộp mốc và hộp rơi. Góc này dùng cho SIE; không lấy tọa độ camera Editor làm điều kiện bắt đầu của PIE.

### 4.4. Khóa mốc và chọn tiêu chí quan sát

Lưu Level khi chưa chạy. Ghi `Box_Falling.Z = 300` và `Box_Reference.Z = 50`.

Mỗi lượt chỉ cần trả lời:

- Hộp rơi có rời vị trí cao ban đầu không?
- Hộp mốc có giữ vị trí không?
- Người thử đang quan sát tự do hay điều khiển nhân vật?
- Cửa sổ/vùng nhìn đang hiển thị thế giới nào?
- Sau khi kết thúc, mốc Editor có trở về hai giá trị trên không?

Không dùng yêu cầu “tâm hộp đúng tuyệt đối Z = 50.000” làm tiêu chí physics. Tiếp xúc, sai số số học, va chạm và trạng thái nghỉ có thể ảnh hưởng số đọc. Bài chỉ cần quan sát có kiểm chứng rằng hộp đi xuống và được sàn giữ lại, không thử tính tất định của physics.

### 4.5. Vì sao thiết kế bàn thử theo cách này?

1. **Một hộp động, một hộp mốc:** hộp động cung cấp dấu hiệu thời gian đang tiến, hộp không mô phỏng giúp nhận ra đang đọc sai instance hoặc đã đổi bố cục. Chỉ một hộp nằm trên đất không phân biệt được “đã rơi” với “đã được đặt sẵn ở đó”.
2. **Khởi đầu cao nhưng không ép một tọa độ nghỉ tuyệt đối:** khoảng hở hình học ban đầu là 250 cm, đủ để có diễn biến quan sát. Tiêu chí là đi xuống rồi được sàn giữ, không phải cùng một chữ số thập phân sau physics; như vậy bài đo đúng hành vi thay vì nhầm sai số tiếp xúc thành lỗi mode.
3. **Giữ Third Person, PlayerStart và một người chơi:** cố định đường input đã có giúp cô lập câu hỏi về preview. Tự viết lại Character hoặc thêm server giữa bốn lượt sẽ đưa thêm nguyên nhân vào phép so, làm kết luận khó kiểm chứng.
4. **Kết thúc mỗi lượt thay vì chuyển mode liên tục:** khả năng Eject/Possess cũng là nội dung cần học, nhưng không dùng nó để thay thế lượt mới trong bảng A–D. Khởi động lại từ mốc giúp tránh dùng vị trí hộp đã rơi làm đầu vào cho hàng kế tiếp.

**Nhánh ngoại lệ của ca mẫu:** nếu hộp rơi xuyên sàn, không chấm “SIE sai” hay tiếp tục điền PASS cho physics ở các mode khác. Ghi hàng đó là `BLOCKED: bàn thử collision chưa hợp lệ`, lưu bằng chứng và kết thúc phiên. Kiểm tra mesh, hình collision, cấu hình chặn và Transform trên bản thực hành; sửa một điều kiện rồi xác nhận lại mốc. Khi bàn thử đạt, chạy lại những hàng phụ thuộc điều kiện vừa sửa. Nếu lỡ giữ thay đổi mô phỏng làm mốc rơi từ Z = 300 xuống gần sàn, cũng phục hồi và chạy lại, không coi hàng đó tương đương với các lượt mốc cũ.

## 5. Chạy bốn lượt từ cùng một mốc

### 5.1. Lượt A: SIE để nhìn quá trình

1. Xác nhận không còn phiên nào đang chạy.
2. Kiểm tra hai hộp ở mốc ban đầu, Level đã lưu.
3. Đưa camera Editor tới góc quan sát đã chuẩn bị.
4. Mở menu Play và chủ động chọn Simulate.
5. Không chạm vào hộp trong lúc lấy quan sát đầu tiên.
6. Theo dõi hộp rơi và hộp mốc.
7. Dùng Pause nếu cần chụp trạng thái, ghi rõ đã pause.
8. Stop bằng điều khiển của phiên SIE.
9. Đọc lại Transform hai Actor ở mốc Editor.

Kết quả mong đợi của **bàn thử hợp lệ**: một hộp thay đổi vị trí do physics, hộp đối chứng không đổi. Việc này giúp bác bỏ nhận định “không điều khiển nhân vật thì game chưa thực thi”.

Nếu nhấn phím mà không có nhân vật chạy, không ghi lỗi input ngay. Lượt này không được thiết kế để chứng minh đường input nhân vật.

### 5.2. Lượt B: PIE trong Selected Viewport

1. Bắt đầu lại từ mốc đã lưu, không tiếp tục phiên A.
2. Chọn Selected Viewport và Default Player Start.
3. Bắt đầu Play, xác nhận nhân vật/camera xuất hiện đúng dự kiến.
4. Đưa focus vào vùng game, thử đi một đoạn ngắn.
5. Quan sát hộp rơi, giữ nhân vật không chạm hộp ở lần đầu.
6. Khi cần dùng Editor, thả chuột khỏi vùng game bằng thao tác tương ứng; trên cấu hình Windows mặc định thường là Shift + F1.
7. Nếu cần khảo sát runtime trong viewport, dùng Eject, xác nhận phiên vẫn đang chạy trước khi đọc dữ liệu.
8. Quay lại Possess khi chức năng khả dụng, thử tiếp điều khiển.
9. Kết thúc bằng Stop, rồi kiểm tra lại mốc.

Tách hai ghi nhận: “chuột đã tự do” và “đã Eject”. Chúng không phải hai cách viết của cùng một sự kiện.

Ở lượt này, không dùng Play From Here. Nếu thay đổi điểm bắt đầu có chủ đích ở lượt bổ sung, lập hàng thử riêng thay vì ghi đè kết quả B.

### 5.3. Lượt C: New Editor Window (PIE)

1. Dừng hoàn toàn phiên B.
2. Kiểm tra mốc, lưu mọi thay đổi chủ ý ngoài phiên chạy.
3. Chọn New Editor Window (PIE), giữ cùng điểm bắt đầu và cấu hình một người chơi.
4. Bắt đầu lượt, đưa focus tới cửa sổ game.
5. Thử cùng một đoạn đi và quan sát hộp.
6. So sánh cửa sổ game với Level Viewport phía sau, nhưng không sửa Actor ở viewport sau để “làm cho hai bên giống nhau”.
7. Kết thúc lượt bằng chức năng phù hợp của PIE hoặc đóng cửa sổ preview, xác nhận phiên đã kết thúc.

Ghi cả hai nơi quan sát:

| Nơi nhìn | Câu cần ghi |
|---|---|
| Cửa sổ game | Hộp trong thế giới chơi đã ở đâu? |
| Level Viewport phía sau | Đang hiện mốc Editor hay một thế giới khác? |
| Sau Stop | Mốc đã lưu còn đúng không? |

Không cần buộc hai hình giống nhau trong lúc chạy. Nếu không xác định được thế giới, ghi chưa đủ bằng chứng thay vì đoán Unreal không cập nhật.

### 5.4. Lượt D: Standalone Game

1. Xác nhận không có phiên preview hay cửa sổ game cũ còn mở.
2. Lưu Level và nội dung liên quan một cách có chủ ý.
3. Chọn **Standalone Game** ở menu kiểu chạy.
4. Giữ một người chơi và không server riêng như các lượt trước.
5. Chạy lại đúng đường quan sát: vị trí bắt đầu, đoạn đi ngắn, hộp rơi.
6. Ghi cửa sổ game, kiểu chạy và cách thoát thực tế.
7. Khi cần kiểm chứng tách tiến trình trên Windows, mở Task Manager, nhận diện tiến trình game tương ứng và PID khác Editor; không đoán chỉ từ số cửa sổ.
8. Thoát game bình thường và đọc lại mốc Editor.

Nếu thông tin process không đủ rõ, chỉ ghi “Standalone được chọn; chưa xác minh PID”, không ghi “đã xác minh chạy độc lập”.

Không đưa PID cụ thể vào tiêu chí để người khác phải có cùng số. PID là bằng chứng của lượt đó, không phải tên cố định của chế độ.

### 5.5. Phiếu ghi nhận dùng cho cả bốn lượt

Mẫu sau chưa có kết quả chạy; thay `NOT_RUN` bằng kết quả thực tế và đính kèm bằng chứng:

```csv
run,mode,map_saved,start_requested,world_observed,input_result,falling_box,editor_reset,result
A,SIE,yes,observer_camera,NOT_RUN,not_the_goal,NOT_RUN,NOT_RUN,NOT_RUN
B,PIE_SelectedViewport,yes,PlayerStart,NOT_RUN,NOT_RUN,NOT_RUN,NOT_RUN,NOT_RUN
C,PIE_NewEditorWindow,yes,PlayerStart,NOT_RUN,NOT_RUN,NOT_RUN,NOT_RUN,NOT_RUN
D,StandaloneGame,yes,PlayerStart,NOT_RUN,NOT_RUN,NOT_RUN,NOT_RUN,NOT_RUN
```

Bổ sung phiên bản engine, thời điểm chạy, người thực hiện, đường dẫn ảnh và thay đổi cấu hình vào phần ghi chú.

Các trạng thái nên dùng:

- **PASS:** có bằng chứng đạt tiêu chí cụ thể.
- **FAIL:** đã chạy và có bằng chứng lệch tiêu chí.
- **BLOCKED:** điều kiện tiên quyết chưa đạt, chẳng hạn thiếu nhân vật mẫu.
- **NOT RUN:** chưa thực hiện.

Một bảng điền toàn PASS mà không phân biệt các trạng thái này không giúp tìm lỗi.

### 5.6. Bộ bàn giao hoàn chỉnh và tiêu chí chấp nhận

Sản phẩm của bài là **Level bàn thử cùng đặc tả kiểm tra và phiếu kết quả có bằng chứng**, không chỉ bốn ảnh. Bộ bàn giao có đủ:

| Thành phần | Nội dung cần có |
|---|---|
| Level | `/Game/Labs/PlayModes/L_PlayModes`, ba Actor đúng nhãn/bảng 4.2, PlayerStart hợp lệ, GameMode/Pawn đã ghi rõ |
| Mốc trước lượt | Hai hộp ở Z = 300 và Z = 50; Rotation, Scale, physics và collision khớp điều kiện đã chốt; map đã lưu |
| Phiếu lượt | Bốn hàng A–D theo CSV 5.5, thêm phiên bản, cấu hình thực tế, người thử và liên kết ảnh/ghi hình; chưa chạy thì giữ NOT RUN |
| Bằng chứng | Mốc trước, diễn biến hộp, phản ứng input khi có mục tiêu, nơi/thế giới đang đọc và mốc sau kết thúc; PID chỉ ghi khi đã xác minh |
| Kết luận | Mỗi hàng đạt/chưa đạt vì tiêu chí nào; các giới hạn về build, hiệu năng và multiplayer vẫn được nêu riêng |

Bảng dưới là **đầu ra mong đợi để nghiệm thu**, không phải kết quả đã chạy:

| Điều kiện Given | Thao tác When | Tiêu chí Then và giới hạn |
|---|---|---|
| Bàn thử hợp lệ, hai hộp đúng mốc | Chạy A bằng SIE, chưa Possess | Hộp động rời mốc và được sàn giữ; hộp đối chứng không đổi; không dùng lượt này chấm input Pawn |
| Cùng mốc, GameMode/Pawn đúng, Default Player Start | Chạy B và đưa focus vào game | Nhân vật bắt đầu ở điểm thiết kế, phản ứng với đoạn đi; thả chuột/Eject được ghi tách với Stop |
| Cùng mốc và đường đi như B | Chạy C bằng New Editor Window PIE | Game có cửa sổ nhận input; ghi riêng quan sát game và Level Viewport, không sửa một bên để ép khớp bên kia |
| Cùng mốc đã lưu, một người chơi, không server riêng | Chạy D bằng Standalone Game | Kiểu chạy được ghi đúng, có đường đi và quan sát hộp; tách process chỉ chấm đạt khi có bằng chứng, không chỉ ảnh cửa sổ |
| Bất kỳ lượt nào vừa kết thúc, không Keep Simulation Changes | Đọc lại hai Actor ở mốc Editor | Hai Z lần lượt 300 và 50, cấu hình không đổi; nếu lệch thì dừng phép so và phục hồi trước lượt mới |
| Chưa có bản build đóng gói và chưa đo frame time | Tổng hợp bốn hàng preview | Chỉ kết luận về preview đã có bằng chứng; build và hiệu năng vẫn là NOT RUN, không được nâng lên PASS bằng suy luận |

Đường đầu-cuối là chuẩn bị mốc → chạy A → kết thúc/đọc mốc → chạy B → kết thúc/đọc mốc → chạy C → kết thúc/đọc mốc → chạy D → thoát/đọc mốc → bàn giao phiếu và giới hạn. Nếu một hàng lỗi focus, giữ nguyên lỗi trong lịch sử, thêm lượt chạy lại sau khi sửa focus và tham chiếu cả hai bằng chứng; không thay bằng ảnh của một hàng khác.

## 6. Dừng phiên khác với lưu thay đổi

### 6.1. Đừng coi Stop là nút Save

Trong bàn thử, vị trí thấp của hộp là kết quả chạy, không phải vị trí khởi đầu mới của Level. Sau mỗi lượt, cần mốc `Z = 300` để lượt tiếp theo có đầu vào tương đương.

Có ba loại thay đổi phải tách:

| Loại thay đổi | Ví dụ trong bài | Cách xử lý chủ ý |
|---|---|---|
| Dữ liệu runtime của Actor | Hộp bị gravity kéo xuống | Kết thúc lượt và xác minh mốc |
| Thay đổi được đưa về Level bằng công cụ giữ mô phỏng | Cố tình giữ vị trí mới của hộp | Chỉ làm trong bản sao riêng, đọc lại trước khi Save |
| Sửa tài nguyên hoặc cấu hình thật khi đang preview | Chỉnh một material asset, Blueprint mặc định hoặc setting | Không mặc định chúng được hoàn tác khi Stop |

Ranh giới runtime không phải lá chắn cho mọi thao tác trong Editor. Vì vậy, lượt so sánh chỉ quan sát; không chỉnh asset nguồn giữa phiên.

### 6.2. Nếu muốn học Keep Simulation Changes

Chức năng này phục vụ nhu cầu có thật, nhưng không nằm trên đường chạy bắt buộc của bốn lượt.

Muốn thử riêng:

1. Sao chép Level thực hành thành một map khác, không ghi đè mốc.
2. Ghi giá trị ban đầu và thuộc tính định giữ.
3. Mô phỏng, dừng thời gian ở trạng thái cần khảo sát.
4. Chọn đúng runtime Actor, dùng chức năng Keep Simulation Changes nếu phù hợp.
5. Kết thúc phiên, đọc lại Actor ở map thiết kế.
6. Xác nhận thuộc tính nào thực sự được đưa về, rồi mới quyết định Save map sao.

Không giả định công cụ này lưu toàn bộ thế giới runtime, mọi Actor mới sinh, mọi trạng thái gameplay hay mọi thay đổi asset. Nếu một thuộc tính không được giữ, tìm giới hạn cụ thể thay vì ép Save nhiều lần.

Đối với bốn lượt bắt buộc, **không dùng** công cụ giữ thay đổi. Nếu lỡ làm, phục hồi số liệu mốc và chạy lại các hàng bị ảnh hưởng; không so sánh chúng với hàng chưa thay đầu vào.

### 6.3. Nhận biết phiên chưa kết thúc

Một cửa sổ không còn ở phía trước chưa chắc đã đóng. Trước khi chạy lượt mới, kiểm tra:

- Có game preview cũ vẫn đang mở hoặc thu nhỏ không?
- Toolbar có đang ở trạng thái chạy/pause không?
- Bảng ghi nhận có chứa hai phiên cùng tên mà không phân biệt?
- Có bước thay đổi cấu hình được áp dụng khi phiên cũ còn hoạt động không?

Không dừng cả nhóm tiến trình chỉ vì thấy nhiều cửa sổ. Với bài này, thoát đúng phiên thực hành và giữ nguyên chương trình khác.

## 7. Đọc sự khác biệt mà không kết luận quá mức

### 7.1. Ba kết luận có cơ sở

Ví dụ cách viết báo cáo tốt, nếu đã có dữ liệu tương ứng:

- “Ở A, hộp thay đổi vị trí trong khi góc nhìn là camera Editor; bài đã quan sát mô phỏng mà không thử input nhân vật.”
- “Ở C, cửa sổ game nhận phím sau khi được focus; Level Viewport phía sau hiển thị mốc hộp cao, nên đã ghi riêng hai thế giới.”
- “Ở D, đã chọn Standalone Game và đối chiếu PID riêng trong lượt này; chưa tạo bản đóng gói.”

Đây là mẫu câu kết luận có điều kiện, không phải kết quả thực tế của tài liệu.

### 7.2. Ba kết luận chưa được phép

- “SIE không chạy logic” chỉ vì không có điều khiển nhân vật.
- “Game đã xuất thành công” chỉ vì xuất hiện cửa sổ mới.
- “Standalone nhanh hơn nên đã tối ưu” sau hai lượt có viewport, kích thước, chế độ pause hoặc ứng dụng nền khác nhau.

Bài không đo hiệu năng. Không biến cảm giác mượt hơn thành số liệu hay kết luận về bản phát hành.

### 7.3. Standalone không thay bản đóng gói

Build/cook/package tạo bộ chương trình và nội dung phục vụ nền tảng đích; đây là đường kiểm tra khác preview từ dự án. Standalone preview chưa chứng minh map mặc định, nội dung cooked và bộ file giao cho người dùng đều đúng.

Các khái niệm đó được tách trong [Packaging Unreal Engine Projects](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project?application_version=5.6).

Báo cáo bài này phải ghi phần giới hạn:

```text
Đã thiết kế kiểm tra: bốn kiểu preview trong dự án thực hành.
Chưa được suy ra: bản đóng gói chạy trên máy không có Editor.
Chưa được suy ra: hiệu năng thiết bị đích, multiplayer hoặc dữ liệu nâng cấp.
```

Nếu muốn kiểm tra các mục sau, tạo nhiệm vụ kiểm thử riêng với build cụ thể. Không lặng lẽ thêm phạm vi rồi gọi bốn lượt hiện tại đã đủ.

## 8. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân cần kiểm tra | Hệ quả nếu tiếp tục | Cách sửa cụ thể |
|---|---|---|---|
| Nhấn Play nhưng vào kiểu chạy khác hôm trước | Nút nhớ lựa chọn gần nhất | Ghi sai mode khiến hai hàng không còn kiểm tra điều đã định | Mở menu, chọn tên kiểu chạy, ghi vào phiếu trước lượt; so nhãn đang chạy với hàng dự định |
| Không thấy nhân vật ở lượt B | GameMode/Pawn/spawn chưa đúng, hoặc chưa phải lượt B | Sửa input có thể không tác động tới Pawn đang tồn tại | Xác nhận mode và GameMode hiệu lực, kiểm tra Pawn thật trước khi sửa input |
| W làm ô tìm kiếm nhận chữ | Focus không thuộc game | Kết luận mapping hỏng dù chưa gửi phím tới game | Kết thúc nhập, chọn đúng cửa sổ/vùng chơi, thử một thao tác ngắn khi phiên đang chạy |
| Chuột tự do nhưng vật vẫn chạy | Chỉ thả chuột, chưa Stop | Dữ liệu tiếp tục đổi trong lúc tưởng đã kết thúc | Đọc trạng thái toolbar và dùng đúng thao tác kết thúc, rồi kiểm tra mốc |
| Không có Eject ở cửa sổ mới | Áp dụng thao tác của Selected Viewport sang display type khác | Tìm nút không được hỗ trợ thay vì chọn đúng lượt khảo sát | Kết thúc phiên, chạy Selected Viewport nếu mục tiêu cần Eject/Possess; không ghi phiên mới thành phiên cũ |
| Hộp không rơi | Physics, gravity, collision hoặc pause chưa đúng | Gán lỗi bàn thử cho SIE hay PIE, làm sai phép so | Kiểm tra một biến mỗi lần: phiên chạy/pause, Mobility, Simulate Physics, Enable Gravity và collision; giữ mốc trước khi chạy lại |
| Hộp xuyên sàn | Va chạm bàn thử không hợp lệ | Không thể dùng kết quả đó đánh giá mode có giữ hộp không | Đánh dấu BLOCKED cho tiêu chí phụ thuộc; kiểm tra simple collision, cấu hình chặn và vị trí sàn trên bản thử rồi chạy lại |
| Game và viewport sau khác vị trí hộp | Đang nhìn hai thế giới khác nhau | Kéo Actor để “sửa đồng bộ” có thể phá mốc Editor | Xác định ngữ cảnh từng nơi, ghi tên/giá trị riêng, không chỉnh Actor giữa lượt để ép hai hình giống nhau |
| Lượt sau bắt đầu với hộp đã nằm đất | Mốc bị đổi hoặc phiên cũ vẫn tiếp tục | Không còn quãng rơi tương đương với hàng trước | Kết thúc phiên, đọc Transform, phục hồi Z = 300 và Z = 50 trước lượt mới; đánh dấu hàng cũ cần chạy lại nếu bị ảnh hưởng |
| Chọn Play Standalone nhưng vẫn trong viewport | Đổi net mode chứ chưa đổi kiểu hiển thị | Gọi một phiên viewport là bằng chứng process riêng | Ghi hai trường riêng; chọn Standalone Game ở menu kiểu chạy và kiểm chứng process nếu tiêu chí yêu cầu |
| Không biết game riêng đã thoát chưa | Cửa sổ mất focus hoặc thu nhỏ | Có thể chồng phiên cũ lên lượt mới và nhầm log/quan sát | Kiểm tra đúng cửa sổ/phiên thực hành và thoát bình thường; không dừng cả nhóm chương trình khác |
| Preview đạt nhưng chưa có dữ liệu build | Nhầm mục tiêu preview với kiểm tra phát hành | Báo sẵn phát hành dù chưa thử bộ nội dung người dùng sẽ nhận | Giữ kết quả preview, ghi build là NOT RUN và lập tuyến thử cho build cụ thể thay vì dùng ảnh preview thay thế |

Quy tắc khoanh vùng: thay một điều kiện, chạy lại cùng một hàng, giữ bằng chứng cũ. Không đồng thời đổi GameMode, camera, input và physics rồi không biết điều gì đã sửa lỗi.

## 9. Bài thực hành

Các bài dưới đây độc lập. Mỗi bài có dữ kiện riêng; không dùng kết quả tưởng tượng của bài trước làm bằng chứng.

### Bài 1. Chọn lượt kiểm tra tối thiểu

Một người cần kiểm tra hai điều:

- Hộp tự rơi khi không điều khiển nhân vật.
- Nhân vật xuất hiện từ điểm bắt đầu được thiết kế và đi được đến khu trưng bày.

Hãy đề xuất hai lượt, mỗi lượt có đầu vào, thao tác, bằng chứng và giới hạn. Giải thích vì sao một ảnh hộp ở dưới đất chưa đáp ứng cả hai yêu cầu.

### Bài 2. Chẩn đoán focus mà không sửa input

Trong một lượt New Editor Window (PIE), nhân vật hiện đúng. Người thử đưa chuột về Editor, nhấp ô tìm kiếm trong Outliner rồi nhấn W. Ô tìm kiếm nhận chữ và người thử kết luận mapping bị hỏng.

Viết trình tự kiểm tra ít thay đổi nhất. Nêu kết quả nào sẽ khiến bạn mới chuyển sang điều tra input/gameplay.

### Bài 3. So sánh có đầu vào bị đổi

Bạn nhận bảng sau:

| Lượt | Hộp ở mốc trước chạy | Kiểu chạy | Kết quả |
|---|---:|---|---|
| X | Z = 300 cm | SIE | Hộp đi xuống rồi được sàn giữ |
| Y | Z = 50 cm | PIE Selected Viewport | Hộp gần như không dịch chuyển |

Người viết báo cáo nói “physics chỉ hoạt động trong SIE”.

Chỉ ra vấn đề của suy luận. Lập lại một thiết kế so sánh hợp lệ, gồm cả điều kiện không được dùng Keep Simulation Changes.

### Bài 4. Phân biệt cửa sổ, net mode và tiến trình

Có ba ghi chú:

1. “Tôi chọn Play Standalone trong net mode.”
2. “Tôi nhìn thấy hai cửa sổ.”
3. “Tôi chọn Standalone Game, chạy một người chơi và đối chiếu PID của game khác PID Editor.”

Với mỗi ghi chú, nêu nó xác minh được gì, chưa xác minh được gì. Có ghi chú nào đủ để kết luận bản đóng gói đã đạt không?

### Bài 5. Viết kết luận trung thực

Một nhóm chỉ có kết quả: bốn hàng preview đã có bằng chứng PASS; chưa tạo build để gửi cho máy khác, chưa đo frame time.

Viết ba câu bàn giao: điều đã kiểm tra, điều chưa kiểm tra và bước kiểm tra tiếp theo. Không dùng các cụm “đã sẵn sàng phát hành” hoặc “đã tối ưu” nếu chưa có bằng chứng tương ứng.

## 10. Câu hỏi tự kiểm tra

1. Khi hộp đang rơi, camera Editor vẫn di chuyển được có đủ chứng minh nhân vật nhận input không?
2. Thả chuột khỏi vùng chơi khác Stop ở điểm nào?
3. Vì sao cần ghi mốc Editor và thế giới runtime riêng?
4. Khi so các lượt điều khiển, bắt đầu từ camera thay vì PlayerStart đã đổi biến nào?
5. Vì sao New Editor Window (PIE) không tự đồng nghĩa một bản đóng gói?
6. Khi một thay đổi không còn sau Stop, có thể kết luận mọi thay đổi asset đều được hoàn tác không?
7. “Play Standalone” ở net mode và “Standalone Game” ở kiểu chạy trả lời hai câu hỏi nào?
8. Khi chưa mở Task Manager hoặc có bằng chứng process khác, nên ghi kết quả kiểm chứng PID thế nào?

## 11. Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–5</summary>

### Bài 1

Lượt đầu dùng SIE với mốc hộp cao, quan sát chuyển động và sàn giữ hộp, không lấy camera Editor làm input nhân vật. Lượt sau dùng PIE Selected Viewport từ PlayerStart, chủ động đưa focus vào vùng game và ghi đường đi thực.

Ảnh hộp nằm đất không cho biết hộp khởi đầu ở đâu, có phải do người thử kéo không, hay đường spawn/input của nhân vật đã chạy. Vì vậy cần chuỗi quan sát và điều kiện đầu vào.

### Bài 2

Trước hết giữ nguyên mapping. Bỏ focus khỏi ô search, chọn cửa sổ game, xác nhận phiên còn chạy và không pause, thử một thao tác ngắn. Nếu nhân vật phản ứng, nguyên nhân quan sát ban đầu là focus chứ chưa có bằng chứng mapping hỏng.

Nếu đúng cửa sổ, đúng Pawn, phiên đang chạy và input vẫn không hoạt động, mới thu tiếp bằng chứng ở đường input/Pawn. Không đổi nhiều cấu hình để “thử may”.

### Bài 3

Hai lượt khác nhau ngay ở vị trí đầu. Một hộp đã nằm trên sàn không có quãng rơi như hộp bắt đầu cao 300 cm. Kết quả không chứng minh sự khác biệt do mode.

Phục hồi mốc Z = 300 trước cả X và Y, cùng sàn/collision/gravity, kết thúc hẳn mỗi phiên, không giữ thay đổi mô phỏng giữa hai lượt. Chỉ kết luận sau khi đã kiểm tra lại đầu vào và có quan sát tương ứng.

### Bài 4

Ghi chú 1 xác nhận ý định cấu hình mạng của phiên, chưa xác nhận kiểu hiển thị hoặc process. Ghi chú 2 chỉ xác nhận số vùng giao diện đang thấy; chưa xác định số process hay thế giới. Ghi chú 3 có bằng chứng về kiểu chạy và tách process trong chính lượt đó, nhưng vẫn chưa xác nhận bản đóng gói.

Không ghi chú nào đủ để tuyên bố một bộ file phát hành đã đạt, vì chưa có build cụ thể và tuyến thử cho build đó.

### Bài 5

Một câu trả lời phù hợp:

“Đã kiểm tra bốn lượt preview với mốc, đường input và bằng chứng tương ứng. Chưa kiểm tra bộ file đóng gói trên máy khác và chưa đo hiệu năng. Bước tiếp theo là tạo build có mã nhận diện rồi chạy tuyến bắt đầu/cửa sổ/input trên môi trường đích, ghi kết quả riêng.”

Điểm quan trọng là giữ thành quả preview mà không mở rộng kết luận sang phần chưa làm.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–8</summary>

1. Không. Di chuyển camera Editor là một loại điều khiển khác; cần kiểm tra Pawn và đường input thực.
2. Thả chuột đổi nơi tương tác, còn Stop kết thúc phiên. Thế giới có thể vẫn chạy khi chuột đã tự do.
3. Vì cùng tên Actor có thể được nhìn trong ngữ cảnh khác; nếu không phân biệt sẽ nhầm kết quả chạy với dữ liệu khởi đầu.
4. Đã đổi vị trí và có thể đổi đường spawn/đi lại cần kiểm tra. Lượt đó phải được ghi riêng.
5. Nó mô tả một preview trong cửa sổ; chưa có bằng chứng về cook/package và bộ nội dung giao cho người dùng.
6. Không. Sửa asset hoặc setting thật là loại thao tác khác dữ liệu runtime; cần biết phạm vi của chính thay đổi đã thực hiện.
7. Net mode mô tả vai trò/kết nối mạng của phiên; kiểu chạy mô tả cách khởi chạy/hiển thị preview. Chúng không thay thế nhau.
8. Ghi “chưa xác minh” hoặc NOT RUN cho tiêu chí đó. Không biến một lựa chọn trong menu thành bằng chứng đã quan sát process.

</details>

## 12. Checklist nghiệm thu

- [ ] Tôi ghi phiên bản engine và map thực hành cụ thể.
- [ ] Tôi xác nhận GameMode/Pawn hiệu lực thay vì suy từ tên template.
- [ ] Hai hộp có nhãn, Transform và điều kiện physics đúng bàn thử.
- [ ] Tôi đọc lại mốc hộp cao Z = 300 trước từng lượt.
- [ ] Tôi chọn tên mode từ menu và ghi riêng điểm bắt đầu, không dựa vào nút Play nhớ lần trước.
- [ ] Tôi phân biệt camera Editor, focus của cửa sổ và điều khiển Pawn trong phiếu quan sát.
- [ ] Tôi kiểm tra thế giới đang hiển thị trước khi đọc Actor trong Details.
- [ ] Tôi không giữ thay đổi mô phỏng vào mốc của bốn lượt so sánh.
- [ ] Tôi xác nhận phiên trước đã kết thúc trước khi chạy lượt sau.
- [ ] Tôi không dùng số cửa sổ làm bằng chứng duy nhất của số process.
- [ ] Mỗi PASS có bằng chứng; phần chưa thử giữ nguyên NOT RUN hoặc BLOCKED.
- [ ] Tôi ghi rõ preview chưa thay cho thử bản đóng gói hay đo hiệu năng.

## 13. Tổng kết

Chọn kiểu chạy là chọn một phương pháp quan sát. Cùng một hiện tượng chỉ có ý nghĩa khi biết đầu vào, thế giới, cách điều khiển và đường kết thúc của phiên. Bốn lượt nhỏ từ cùng một mốc giúp làm rõ điều đó trước khi dự án có thêm nhiều hệ thống.

## Tài liệu tham khảo

Tài liệu Epic dùng để đối chiếu thuật ngữ và cơ chế; bàn thử, số liệu bố trí, phiếu ghi nhận và bài tập trong bài là thiết kế học tập riêng. Các trang dưới đây được tham chiếu ở phiên bản UE 5.6:

- [In-Editor Testing (Play and Simulate)](https://dev.epicgames.com/documentation/en-us/unreal-engine/ineditor-testing-play-and-simulate-in-unreal-engine?application_version=5.6): thế giới preview, các kiểu chạy và chuyển quyền điều khiển.
- [Playing and Simulating](https://dev.epicgames.com/documentation/en-us/unreal-engine/playing-and-simulating-in-unreal-engine?application_version=5.6): thao tác thực hành và giữ thay đổi mô phỏng.
- [Play In Editor Settings](https://dev.epicgames.com/documentation/en-us/unreal-engine/play-in-editor-settings-in-unreal-engine?application_version=5.6): cửa sổ, chuột và launch settings.
- [Play In Editor Multiplayer Options](https://dev.epicgames.com/documentation/en-us/unreal-engine/play-in-editor-multiplayer-options-in-unreal-engine?application_version=5.6): nhiều thế giới và lựa chọn chạy chung tiến trình.
- [Third Person Template](https://dev.epicgames.com/documentation/en-us/unreal-engine/third-person-template-in-unreal-engine?application_version=5.6): nhân vật và nội dung mẫu.
- [Setting Up a Game Mode](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-a-game-mode-in-unreal-engine?application_version=5.6): GameMode mặc định và override theo Level.
- [Setting Up Collisions With Static Meshes](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-collisions-with-static-meshes-in-unreal-engine?application_version=5.6): va chạm cần cho bàn thử physics.
- [Packaging Unreal Engine Projects](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project?application_version=5.6): giới hạn của preview so với tuyến build/cook/package.
