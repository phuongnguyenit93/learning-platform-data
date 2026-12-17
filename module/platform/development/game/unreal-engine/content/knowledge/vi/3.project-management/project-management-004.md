# Cấu hình map mặc định, GameMode và các thiết lập khởi động

> **Trọng tâm bài học:** Chọn đúng map theo lối khởi chạy, rồi xác minh GameMode thực tế của World đó bằng dữ kiện cùng một lượt. **Nguyên tắc cốt lõi:** tách map, luật, class nhân vật và đầu vào cook; giữ mốc cấu hình, thay một biến rồi đọc lại bằng chứng thay vì dùng một phiên PIE để kết luận bản đóng gói đã đúng.

Một dự án mở đúng màn làm việc chưa chắc đã đưa người chơi vào đúng màn khởi đầu. Tương tự, một map có hình ảnh đúng chưa chứng minh nó đang sử dụng đúng bộ luật, Pawn hay PlayerController. Bài học này tách hai quyết định: **World nào được mở** và **GameMode nào được tạo cho World đang chơi**, rồi nối chúng bằng một ca thực hành có đầu vào, kết quả dự kiến và bằng chứng riêng.

Ví dụ trong bài là dự án giả định **StartupLab**: người phát triển muốn Editor mở bàn thử, còn ứng dụng độc lập mở khu chào đón. Hai map dùng hai GameMode khác nhau để sai lệch cấu hình dễ được phát hiện. Đây là thiết kế học tập tự chứa, không phải dự án mẫu đã được chạy hoặc đóng gói sẵn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao Editor Startup Map, Game Default Map và map hiện hành trong PIE có thể khác nhau mà không phải lỗi.
2. Chọn Default GameMode ở cấp dự án và phát hiện một GameMode Override đang che lựa chọn đó ở cấp map.
3. Kiểm tra Default Pawn Class cùng các class nền của GameMode mà không nhầm chúng với Actor đặt sẵn trong Level.
4. Ghi được map, class GameMode, cách khởi chạy và phiên bản bản dựng trong một phiếu kiểm chứng.
5. Tách việc chọn map khởi đầu khỏi việc đưa map vào đầu vào cook/package.
6. Xác định khi nào phải thu thập URL, vai trò máy chủ hoặc luồng chuyển màn để giải thích kết quả ngoài giả định của fixture.

## 1. Bối cảnh và điều kiện thực hành

Chuẩn bị một dự án luyện tập riêng hoặc bản sao dự án được phép sửa. Không thay map khởi đầu của sản phẩm đang phát hành chỉ để thử ví dụ. Bài dùng Windows, UE 5.6 làm mốc tài liệu, một người chơi và Blueprint; không cần asset bên ngoài hay plugin mới. Nếu giao diện khác, tìm đúng tên thuộc tính trong Project Settings hoặc World Settings, ghi phiên bản đang dùng và đối chiếu tài liệu tương ứng.

Các thao tác dưới đây là hướng dẫn để người học thực hiện. Bảng “dự kiến” được suy ra từ cấu hình của fixture, không phải kết quả thực thi. Nếu chưa có Unreal Editor, SDK hoặc điều kiện đóng gói, vẫn có thể phân tích bảng cấu hình, nhưng phải đánh dấu phần chạy là **NOT RUN** hoặc **BLOCKED**, không tự đổi thành PASS.

## 2. Ba loại “map mặc định” dễ bị nhập làm một

### 2.1. Editor Startup Map phục vụ phiên làm việc

Editor Startup Map trả lời câu hỏi: khi mở Editor theo điều kiện khởi động bình thường của dự án, muốn bắt đầu làm việc với map nào?

Trong StartupLab, map làm việc là:

```text
/Game/StartupLab/Maps/L_Workbench
```

Đây là bàn thử có nhãn WORKBENCH. Nó thuận tiện cho người phát triển kiểm tra cấu hình, nhưng không phải cửa vào mà người chơi cần thấy. Map hiện hành còn có thể do bạn mở thủ công hoặc do lựa chọn khởi chạy cụ thể; vì vậy khi kiểm chứng, cần ghi map thực tế sau mở, không chỉ chụp ô settings.

Epic hướng dẫn chọn cả Editor Startup Map lẫn Game Default Map tại **Edit → Project Settings → Maps & Modes**. Hai ô độc lập phục vụ hai nhu cầu khác nhau. [Changing the Default Level, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/changing-the-default-level-of-an-unreal-engine-project?application_version=5.6).

### 2.2. Game Default Map là điểm bắt đầu của nhánh chơi mặc định

Game Default Map là lựa chọn map mặc định khi đường khởi chạy không chỉ định một map khác. Trong fixture, ứng dụng dành cho người chơi cần mở:

```text
/Game/StartupLab/Maps/L_Entry
```

Map này có nhãn ENTRY. Việc cấu hình nó không tự chuyển mọi phiên Editor sang ENTRY và không biến map nào đang mở thành L_Entry.

Một phép thử mặc định phải thực sự **không cung cấp map tường minh**. Nếu shortcut, công cụ chạy hoặc đối số đã chọn L_Workbench, kết quả mở L_Workbench không kiểm chứng được Game Default Map. Ngược lại, tự mở L_Entry rồi bấm Play cũng không chứng minh bản đóng gói sẽ mở L_Entry khi khởi động.

### 2.3. Map đang mở trong PIE là một ngữ cảnh khác

PIE thông thường chạy Level đang mở để bạn thử nội dung hiện hành. Vì vậy ở StartupLab, mở L_Workbench rồi Play có thể vào WORKBENCH, dù Game Default Map đang là L_Entry. Điều đó phù hợp với mục tiêu kiểm thử của Editor.

Một cửa sổ chơi mới không tự chứng minh bạn đã đi qua đường khởi động của sản phẩm. Trong bài, các lượt PIE đều ghi rõ map hiện hành, số người chơi và Net Mode. Nếu muốn kiểm tra bản phân phối, hãy chạy đúng bản đóng gói độc lập thay vì suy từ hình thức cửa sổ. [In-Editor Testing, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/ineditor-testing-play-and-simulate-in-unreal-engine?application_version=5.6).

Bảng phân biệt nhanh:

| Câu hỏi | Dữ liệu cần đọc trước | Điều chưa được chứng minh |
|---|---|---|
| Khi người phát triển mở Editor, bàn làm việc nào xuất hiện? | Editor Startup Map và cách thực sự mở Editor | Map khởi đầu của ứng dụng phát hành |
| Bấm Play trên L_Workbench thì chơi ở đâu? | Map hiện hành và tùy chọn Play | Game Default Map của bản đóng gói |
| Chạy bản đóng gói không truyền map thì vào đâu? | Game Default Map, bản dựng và đường khởi chạy | Mọi đường chuyển màn trong trò chơi |
| Chạy một lối vào có map tường minh thì vào đâu? | Map được chỉ định và nội dung bản dựng | Giá trị mặc định có được sử dụng hay không |
| Chạy dedicated server không truyền map thì dùng gì? | Thiết lập map máy chủ và cách khởi chạy server | Hành vi của ứng dụng một người chơi |

Điểm quan trọng là ghi **nguồn chọn map**, không chỉ ghi tên map. Hai lượt có thể cùng mở ENTRY nhưng một lượt dùng mặc định, lượt kia dùng map tường minh. Chúng trả lời hai câu hỏi khác nhau.

## 3. GameMode chọn luật, không chọn hình ảnh của map

### 3.1. GameMode là class luật của World đang chơi

GameMode quy định cách tổ chức lượt chơi và các class nền như Pawn, PlayerController, HUD hoặc GameState. Nó không phải một mesh trong cảnh, không phải map và không cần bạn kéo một instance GameMode vào Level để “bật” nó.

Bài tạo hai Blueprint cùng kế thừa **GameModeBase**:

- `BP_GM_Default`: bộ luật mặc định của dự án, phát dấu nhận diện DEFAULT khi bắt đầu.
- `BP_GM_Workbench`: bộ luật của bàn thử, phát dấu nhận diện WORKBENCH_MODE khi bắt đầu.

Cả hai giữ cùng cấu hình Pawn để biến khác nhau chủ yếu là class GameMode. Dấu nhận diện là tín hiệu chẩn đoán của fixture, không phải cơ chế quyết định class.

Trong một World chơi, engine tạo GameMode dựa trên cấu hình khi khởi tạo map. Không nên đổi ô settings giữa phiên rồi coi instance đang chạy đã tự thay class. Dừng phiên và khởi chạy lại đúng lượt để có phép so sánh rõ ràng. [Game Mode and Game State, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/game-mode-and-game-state-in-unreal-engine?application_version=5.6).

### 3.2. Mặc định dự án và override cấp map

Default GameMode tại Project Settings là lựa chọn nền. Một map có thể chỉ định GameMode Override trong World Settings. Nếu map cần bộ luật riêng, override là cách biểu đạt chủ đích, không phải lỗi.

Trong giới hạn fixture:

```text
Project Default GameMode = BP_GM_Default
L_Entry.GameMode Override = None
L_Workbench.GameMode Override = BP_GM_Workbench
Không dùng map-prefix mapping, URL game= hoặc luồng tự chuyển map
```

Suy ra:

- L_Entry sử dụng bộ luật mặc định BP_GM_Default.
- L_Workbench dùng override BP_GM_Workbench.
- Đổi Default GameMode của dự án chưa chắc làm L_Workbench thay đổi, vì map này còn override.

Đây là kết luận trong điều kiện đã khóa của bài, không phải một bảng ưu tiên đầy đủ cho mọi dự án. Dự án thực có thể có URL option, prefix mapping, code khởi động hoặc hệ thống trải nghiệm riêng. Khi kết quả khác, thu thập đường khởi chạy và nguồn cấu hình trước khi sửa. Epic mô tả việc gán mặc định và override map trong [Setting Up a Game Mode, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-a-game-mode-in-unreal-engine?application_version=5.6).

### 3.3. Không đoán GameMode bằng Pawn đang thấy

Một Pawn đúng hình dạng chưa chứng minh GameMode đúng. Các GameMode có thể cùng dùng một Default Pawn Class. Ngược lại, Pawn đặt sẵn, Auto Possess hoặc logic spawn tùy chỉnh có thể khiến bạn điều khiển một đối tượng khác với điều bạn dự đoán từ Defaults.

Bài tránh thêm các cơ chế đó. Không đặt Pawn sẵn trong hai map. Dùng PlayerStart và cùng lớp DefaultPawn cho cả hai mode. Kiểm tra class GameMode độc lập bằng probe; coi việc Pawn xuất hiện là một kiểm tra bổ sung.

Nếu đầu vào có sẵn một Character template, không xóa nó khỏi sản phẩm thật để làm cho ví dụ “đúng”. Tạo map thử sạch hoặc ghi rõ cơ chế sở hữu Pawn đang áp dụng. Cần giữ bài toán chẩn đoán nhỏ hơn dự án đang điều tra.

## 4. Những thiết lập khởi động nào thuộc phạm vi bài?

Các thiết lập có tên gần nhau chưa chắc hoạt động ở cùng điều kiện.

| Thiết lập | Ý nghĩa cần giữ | Quyết định của StartupLab |
|---|---|---|
| Editor Startup Map | Map mở đầu cho phiên Editor phù hợp | L_Workbench |
| Game Default Map | Map mặc định của nhánh chơi khi không chọn map khác | L_Entry |
| Default GameMode | Class luật nền của dự án | BP_GM_Default |
| GameMode Override | Class luật riêng của map | Chỉ L_Workbench dùng BP_GM_Workbench |
| Default Pawn Class | Class Pawn mặc định trong GameMode đã chọn | DefaultPawn cho cả hai mode |
| Game Instance Class | Class quản lý instance trò chơi, khác GameMode | Giữ mặc định của dự án luyện tập |
| Server Default Map | Map mặc định dành cho dedicated server | Không thay đổi trong bài một người chơi |
| Global Default Server Game Mode | Lựa chọn nền cho dedicated server | Ngoài phạm vi kiểm chứng của fixture |
| Local Map Options | Tùy chọn gắn vào khi tải map | Không thêm tùy chọn cho fixture |
| Transition Map | Map phục vụ chuyển map theo thiết kế liên quan | Không dùng làm menu hoặc map khởi đầu của bài |

Các ô máy chủ không phải cách sửa một bản chơi offline mở sai map. Tương tự, Transition Map không thay cho Game Default Map. Nếu đang phát triển server riêng, phải có ca chạy đúng target/server và ghi cấu hình tương ứng, không lấy kết quả PIE một người chơi để kết luận.

Chi tiết phạm vi các trường, GameMode prefix/alias và trường hợp server có trong [Project Settings: Project, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/project-section-of-the-unreal-engine-project-settings?application_version=5.6). Bài chủ động không cấu hình mọi ô: bỏ một khả năng ngoài phạm vi tốt hơn thêm nhiều thay đổi mà không có phép kiểm chứng.

Một cách ghi rõ quyết định:

```text
Mục tiêu: Editor mở bàn thử; ứng dụng mặc định mở khu chào đón.
Không làm: custom GameInstance, menu chọn màn, seamless travel,
dedicated server, split screen, URL game=, map-prefix rule.
Dấu hiệu đạt: mỗi lượt chỉ ra đúng map và đúng GameMode dự kiến.
Giới hạn: chưa có bằng chứng runtime cho tới khi thực sự chạy.
```

## 5. Giữ cấu hình ở đúng nơi và lưu đúng thành phần

### 5.1. Ba loại thay đổi phải được bảo toàn riêng

Trong bài có ba nơi chứa công việc:

1. **Settings dự án**: các giá trị map và class mặc định.
2. **Map asset**: PlayerStart, probe, nhãn hình học và GameMode Override của World Settings.
3. **Blueprint asset**: Class Defaults và graph của hai GameMode/probe.

Lưu map không đồng nghĩa đã lưu Blueprint. Compile Blueprint không đồng nghĩa các settings dự án đã được ghi vào cấu hình dùng cho bản dựng. Đọc thông báo ghi/lưu và kiểm tra lại đúng nguồn sau khi đóng, mở lại.

Với dự án dùng quản lý phiên bản, kiểm tra danh sách thay đổi trong phạm vi fixture. Một lần sửa này không nên vô cớ sửa hàng loạt asset không liên quan. Nếu dự án có quyền ghi hạn chế, dừng tại lỗi ghi thay vì báo đã áp dụng.

### 5.2. Đọc mẫu cấu hình để hiểu, không ghi đè cả file

Trong một dự án Blueprint thông thường, các trường `UGameMapsSettings` thuộc cấu hình Engine. Dưới đây là **mẫu đối chiếu** cho đúng asset của StartupLab; nên chọn bằng UI rồi kiểm tra diff thực tế, không thay toàn bộ DefaultEngine.ini bằng đoạn này:

```ini
[/Script/EngineSettings.GameMapsSettings]
EditorStartupMap=/Game/StartupLab/Maps/L_Workbench.L_Workbench
GameDefaultMap=/Game/StartupLab/Maps/L_Entry.L_Entry
GlobalDefaultGameMode=/Game/StartupLab/Modes/BP_GM_Default.BP_GM_Default_C
```

Hai kiểu đường dẫn đáng phân biệt:

- `/Game/StartupLab/Maps/L_Entry` là package path thường dùng khi nói đến map.
- `/Game/StartupLab/Maps/L_Entry.L_Entry` chỉ World object trong package.
- `BP_GM_Default_C` chỉ class sinh từ Blueprint, không chỉ bản thân Blueprint asset.

Không tự thêm hậu tố hoặc rút gọn theo phỏng đoán khi asset thật có tên khác. Dùng asset picker, Copy Reference phù hợp rồi đối chiếu với kết quả engine ghi. Không chỉnh trực tiếp file nhị phân .umap để sửa override.

Hệ thống config có nhiều tầng; một dòng trong file không thay thế việc quan sát giá trị hiệu lực và cách chạy thực tế. [UGameMapsSettings, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/EngineSettings/UGameMapsSettings?application_version=5.6) liệt kê loại trường; [Configuration Files, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/configuration-files-in-unreal-engine?application_version=5.6) giải thích cấu trúc section và việc hợp nhất cấu hình.

### 5.3. Không xóa config để “làm mới” một cách mù quáng

Nếu Editor hiển thị một map nhưng bản dựng dùng map khác, việc xóa Saved hoặc Config hàng loạt dễ làm mất dấu vết mà chưa xác định được nguyên nhân.

Thay vào đó:

1. Ghi dự án, phiên bản engine và bản dựng đang điều tra.
2. Đọc các ô map/mode hiện hành.
3. Kiểm tra map override và lối vào khởi chạy.
4. Xem diff cấu hình và ngày tạo bản dựng.
5. Thử trên bản sao có phạm vi rõ ràng.
6. Chỉ thay một biến rồi chạy lại đúng ca.

“Xóa rồi thấy chạy” không cho biết cấu hình nào đã gây lệch và có thể không tái hiện trên máy khác.

## 6. Sản phẩm mẫu: StartupLab có hai map và hai bộ luật

### 6.1. Đặc tả đầu ra

Fixture cần trả lời bốn câu hỏi nhỏ:

- Mở Editor bình thường có đưa người phát triển vào WORKBENCH không?
- Play trên map hiện hành có dùng GameMode đúng của map đó không?
- Bản đóng gói không chỉ định map có mở ENTRY với mode DEFAULT không?
- Lượt chọn map tường minh có được ghi riêng, không làm sai kết luận về mặc định không?

Tạo các asset dưới một vùng nội dung riêng:

```text
/Game/StartupLab/
├── Maps/
│   ├── L_Entry
│   └── L_Workbench
├── Modes/
│   ├── BP_GM_Default
│   └── BP_GM_Workbench
└── Diagnostics/
    └── BP_StartupProbe
```

Tên và bố cục này là quy ước của bài. Không yêu cầu đổi tên asset sẵn có của template hay di chuyển tài nguyên ngoài vùng thử.

Bảng nhận diện:

| Map | RunLabel của probe | GameMode Override | GameMode mong muốn |
|---|---|---|---|
| L_Entry | ENTRY | None | BP_GM_Default |
| L_Workbench | WORKBENCH | BP_GM_Workbench | BP_GM_Workbench |

`RunLabel` là nhãn khai báo của người dựng, có thể bị nhập sai. Nó chỉ là một tín hiệu, phải được đối chiếu với tên Level thực và class GameMode thực. Đây là lý do không chỉ đặt hai tấm biển màu rồi gọi bài kiểm tra đã xong.

### 6.2. Dựng map hình học tối thiểu

Tạo một Level mới từ Basic hoặc map thử tương đương có ánh sáng; lưu ngay thành L_Entry trong Maps. Dùng cảnh nhỏ để không lẫn lỗi nội dung nặng với lỗi khởi động.

Nếu dùng Cube mặc định có cạnh 100 cm và pivot giữa:

| Actor | Location | Scale | Mục đích |
|---|---|---|---|
| Floor | (0, 0, -10) cm | (10, 10, 0.2) | Mặt trên tại Z = 0, kích thước 1000 × 1000 cm |
| PlayerStart | (0, 0, 150) cm | (1, 1, 1) | Điểm xuất hiện nằm cao hơn mặt sàn |
| StartupProbe | (0, 0, 100) cm | (1, 1, 1) | Chỉ ghi chẩn đoán ở BeginPlay |

Không đặt thêm Pawn/Character tự sở hữu người chơi. Giữ PlayerStart không có cảnh báo bị chắn. Nếu Cube nguồn khác 100 cm hoặc pivot khác, đo và điều chỉnh số trước; không dùng bảng Scale như chân lý cho mọi mesh.

Có thể thêm Text Render mang chữ ENTRY ở nơi dễ đọc. Nhãn này hỗ trợ quan sát, không tham gia chọn map hoặc mode. Tránh coi không thấy chữ là bằng chứng map không tải: camera có thể đang nhìn hướng khác.

Sau khi hoàn tất map ENTRY, dùng thao tác Save Current Level As phù hợp để tạo L_Workbench. Đổi nhãn thành WORKBENCH và sau đó đổi RunLabel của probe. Phải đọc lại đường dẫn map hiện hành mỗi lần lưu để không sửa nhầm hai tên cùng một package.

### 6.3. Tạo hai GameMode Blueprint

Trong Modes, tạo Blueprint Class với parent GameModeBase, đặt tên BP_GM_Default. Mở Class Defaults:

1. Đặt Default Pawn Class thành lớp DefaultPawn của engine.
2. Giữ PlayerController Class mặc định tương ứng của lớp nền; không thêm logic possession.
3. Giữ các class còn lại theo mặc định hợp lệ, ghi chúng vào phiếu nếu giao diện đã có lựa chọn khác.
4. Compile và Save.
5. Tạo BP_GM_Workbench độc lập cùng parent và cùng cấu hình nền.

Dùng hai class độc lập giúp bài đầu dễ đọc. Một dự án lớn có thể dùng kế thừa chung; khi đó phải đọc cả nguồn giá trị thừa kế. Bài không cần thêm tầng kế thừa để kiểm chứng hai lựa chọn.

Trong Event Graph của từng GameMode, thêm Event BeginPlay và một Print String:

```text
BP_GM_Default:
    Event BeginPlay
    → Print String "[StartupLab] MODE_MARKER=DEFAULT"

BP_GM_Workbench:
    Event BeginPlay
    → Print String "[StartupLab] MODE_MARKER=WORKBENCH_MODE"
```

Bật Print to Log; có thể bật Print to Screen với thời lượng 15 giây để dễ thấy trong phiên phát triển. Đây là pseudo-graph mô tả cách nối node, không phải văn bản có thể dán vào Blueprint thành graph tự động.

Dấu marker phải khác nhau. Nếu hai class in cùng dòng, phép thử vẫn có thể dùng class thực từ probe, nhưng tín hiệu phụ sẽ mất ích lợi.

### 6.4. Tạo probe đọc dữ liệu thực

Tạo BP_StartupProbe từ Actor trong Diagnostics. Nó không cần Tick, input hay mesh. Thêm biến String `RunLabel`, cho phép chỉnh trên instance để hai map tự khai báo nhãn.

Tại Event BeginPlay:

1. Lấy Get Current Level Name, bật Remove Prefix String để tên hiển thị không bị lẫn tiền tố do Editor thêm.
2. Lấy Get Game Mode.
3. Kiểm tra object trả về hợp lệ trước khi lấy class.
4. Nếu hợp lệ, Get Class rồi Get Object Name cho class đó.
5. Ghép chuỗi nhãn, Level name và mode class; Print String với Print to Log.
6. Nếu không lấy được GameMode, in riêng `MODE_UNAVAILABLE`, không cố truy cập object rỗng.

Pseudo-graph:

```text
Event BeginPlay
  LevelName ← Get Current Level Name(Remove Prefix String = true)
  Mode ← Get Game Mode

  Is Valid(Mode)?
    Yes:
      ModeClass ← Get Class(Mode)
      ModeName ← Get Object Name(ModeClass)
      Print String:
        "[StartupLab] LABEL=" + RunLabel
        + " LEVEL=" + LevelName
        + " MODE_CLASS=" + ModeName
    No:
      Print String:
        "[StartupLab] LABEL=" + RunLabel
        + " LEVEL=" + LevelName
        + " MODE_UNAVAILABLE"
```

Trong API, Get Game Mode có thể không trả instance, chẳng hạn trên client. Vì fixture chỉ kiểm tra một người chơi ở Net Mode Standalone, kết quả rỗng là tín hiệu cần ghi và điều tra, không phải bằng chứng mặc định rằng Blueprint bị hỏng. Hai API chính thức: [Get Game Mode](https://dev.epicgames.com/documentation/unreal-engine/BlueprintAPI/Game/GetGameMode), [Get Current Level Name](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Game/GetCurrentLevelName). Các trang API có thể hiển thị phiên bản mới hơn; kiểm tra tooltip/node trong bản UE đang dùng thay vì giả định bố cục pin không bao giờ đổi.

Đặt đúng một probe trong mỗi map. L_Entry có RunLabel ENTRY; L_Workbench có RunLabel WORKBENCH. Compile, Save Blueprint và Save cả hai map.

Các dòng log mẫu trong bài là **chuỗi do fixture tự xây**, không phải cam kết về nguyên văn category, timestamp hoặc thứ tự log nội bộ của Unreal. Không yêu cầu hai Event BeginPlay in theo một thứ tự cố định. Hai dấu nhận diện cần cùng mô tả đúng lượt chơi, không cần dòng nào xuất hiện trước.

### 6.5. Áp settings dự án và map override

Mở Project Settings → Maps & Modes:

- Editor Startup Map: chọn L_Workbench.
- Game Default Map: chọn L_Entry.
- Default GameMode: chọn BP_GM_Default.

Dùng asset picker và kiểm tra đường dẫn, không chọn chỉ vì tên gần giống. Không thêm Local Map Options, mode alias hay map-prefix mapping cho bài. Nếu dự án thử đã có các giá trị này, ghi lại và dùng một dự án/bản sao phù hợp thay vì âm thầm xóa của người khác.

Mở L_Workbench, mở World Settings và đặt GameMode Override thành BP_GM_Workbench. Lưu map. Sau đó mở L_Entry, xác nhận GameMode Override là None và lưu nếu có thay đổi.

Cuối cùng mở lại từng Blueprint, xem Class Defaults và xác nhận chúng đã lưu. Ghi điểm nền:

```text
BASELINE S0
Project DefaultGameMode: BP_GM_Default
EditorStartupMap: L_Workbench
GameDefaultMap: L_Entry

L_Entry override: None
L_Workbench override: BP_GM_Workbench
Both modes DefaultPawnClass: DefaultPawn

Players: 1
Play Net Mode: Standalone
PIE start: Default Player Start
No auto-travel, no game= option, no map-prefix mapping
```

Play Net Mode Standalone ở đây là cấu hình mạng một người chơi của lượt thử. Nó không phải lời khẳng định rằng nút Play đang chạy bản đóng gói độc lập. Luôn ghi riêng display mode của phiên.

## 7. Thực hiện từng phép thử từ cùng một mốc

### 7.1. T01: mở lại Editor

Lưu công việc, đóng dự án luyện tập an toàn rồi mở lại dự án bình thường, không chọn một map tường minh trong lối vào. Ghi:

- Cách mở dự án.
- Phiên bản engine.
- Map thực tế hiện hành.
- Đường dẫn map từ Content Browser hoặc thông tin asset.
- Giá trị Editor Startup Map đọc lại.

Dự kiến là L_Workbench. Nếu Editor mở một map khác do tùy chọn khôi phục phiên hoặc lối vào cụ thể, ghi trạng thái đó và làm rõ điều kiện thử. Không mở tay L_Workbench rồi ghi “T01 PASS” cho lượt mở lại.

T01 chưa chạy gameplay. Không cần thấy marker GameMode trong lúc chỉ mở map; marker được nối ở BeginPlay.

### 7.2. T02: PIE trên bàn thử

Đảm bảo đang mở L_Workbench. Chọn một người chơi, Net Mode Standalone và Default Player Start; chọn display mode PIE đã ghi. Dọn vùng quan sát log bằng cách ghi mốc hoặc lọc đúng nhãn, không xóa bằng chứng cũ đang cần.

Bấm Play. Dự kiến:

```text
LABEL=WORKBENCH
LEVEL=L_Workbench
MODE_CLASS=BP_GM_Workbench_C
MODE_MARKER=WORKBENCH_MODE
```

Dừng phiên trước khi chuyển sang ca khác. Xác nhận map nguồn vẫn là L_Workbench và override không bị đổi ngoài ý muốn.

Kết luận T02: map hiện hành của PIE dùng mode override dự kiến. Không kết luận T02 kiểm chứng Game Default Map.

### 7.3. T03: PIE trên map vào trò chơi

Mở L_Entry từ đúng package. Đọc World Settings, xác nhận override None, rồi Play với cùng điều kiện một người chơi.

Dự kiến:

```text
LABEL=ENTRY
LEVEL=L_Entry
MODE_CLASS=BP_GM_Default_C
MODE_MARKER=DEFAULT
```

Nếu Level đúng nhưng mode sai, tạm coi bài toán chọn map đã đạt trong lượt này và khoanh phần chọn mode. Đọc override của L_Entry, Default GameMode và tùy chọn Play/URL liên quan. Không đổi màu map hoặc đổi camera để “sửa” GameMode.

### 7.4. T04: chứng minh override bằng thay đổi nhỏ có phục hồi

Chỉ trên dự án/bản sao luyện tập:

1. Ghi S0 và chụp override hiện tại của L_Workbench.
2. Đổi riêng L_Workbench.GameMode Override từ BP_GM_Workbench về None.
3. Lưu map.
4. Play L_Workbench với điều kiện T02.
5. Dự kiến Level vẫn L_Workbench, nhưng mode chuyển thành BP_GM_Default.
6. Dừng, phục hồi override BP_GM_Workbench, lưu rồi chạy lại T02.

Nếu cả map lẫn mode đều thay, chưa phải phép thử một biến như đã thiết kế. Xem lại cách mở và map hiện hành. Không gộp kết quả lượt tạm vào baseline S0.

T04 có giá trị vì cùng một map, cùng probe và cùng cách chạy chỉ thay một nguồn chọn mode. Nó tránh cách “sửa thử nhiều chỗ rồi hết lỗi” mà không biết chỗ nào có tác dụng.

### 7.5. T05: đóng gói là một nhánh bằng chứng riêng

Epic mô tả packaging gồm các hoạt động build, cook, stage và package; nội dung phải được chuẩn bị cho nền tảng đích. Một lần PIE thành công chưa đi qua toàn bộ nhánh này. [Packaging Unreal Engine Projects, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project?application_version=5.6).

Trước khi đóng gói dự án thử:

1. Phục hồi S0, Save map và Blueprint, đọc lại settings.
2. Chọn đúng nền tảng và cấu hình Development cho phép quan sát chẩn đoán.
3. Ghi engine, target và thư mục đầu ra riêng, không trộn với bản cũ.
4. Kiểm tra lựa chọn map của cook/package. Với quy trình Editor tiêu chuẩn của fixture, thêm L_Entry và L_Workbench vào List of Maps to Include in a Packaged Build.
5. Xem quy trình có truyền danh sách map khác, có Cook All hoặc quy tắc loại trừ liên quan không; danh sách UI không tự chứng minh đầu vào hiệu lực của mọi pipeline.
6. Nếu thiếu thành phần đóng gói, ghi BLOCKED kèm thông báo cụ thể, không gọi bài toán runtime đã đạt.

Thêm cả hai map vì T05 cần lối vào mặc định còn T06 sẽ kiểm tra map chọn rõ. Không thêm toàn bộ Content để che một lỗi thiếu map; như vậy không còn biết phần nào thực sự cần cho fixture.

Sau packaging thành công, lưu log build/cook đủ để nhận diện hai package map cần có. Không suy “map có trong bản” chỉ vì nó tồn tại trong Content Browser. Với container dữ liệu, việc không thấy file .umap rời cũng không chứng minh map bị thiếu.

Chạy executable của **đúng thư mục đầu ra mới** mà không truyền map hoặc tùy chọn game mode. Ghi đường dẫn bản dựng sau khi lược thông tin cá nhân không cần thiết. Dự kiến mở L_Entry và mode DEFAULT.

Print String là công cụ chẩn đoán cho phiên phát triển, không phải giao diện sản phẩm hay bằng chứng đáng tin cho mọi cấu hình Shipping. Nếu không thu được log/marker trong môi trường đã chọn, ghi thiếu bằng chứng rồi bổ sung cách quan sát phù hợp; đừng giả định màn tối đã xác nhận mode sai.

### 7.6. T06: chọn map rõ ràng không phải kiểm tra mặc định

Đây là ca bổ sung sau T05, không thay T05. Dùng một lối khởi chạy của bản Development cho phép chỉ định map L_Workbench. Ghi đầy đủ map/URL/đối số thực tế; không sao chép đường dẫn executable của máy khác.

Nếu cách chạy trong môi trường của bạn sử dụng đối số map, dạng ý tưởng là:

```text
<đúng executable của bản Development> /Game/StartupLab/Maps/L_Workbench
```

Dòng trên là ký pháp mô tả, không phải lệnh để dán nguyên văn. Thay phần executable bằng đường dẫn thực, đặt dấu ngoặc kép theo shell đang dùng và xác minh cú pháp chạy phù hợp phiên bản/target. Bài không cần `?game=` hay đổi mode bằng URL.

Dự kiến L_Workbench và BP_GM_Workbench. T06 chứng minh một lối chọn map rõ ràng cùng nội dung của bản dựng, không chứng minh giá trị Game Default Map bị bỏ qua sai. Muốn kiểm chứng mặc định lại, thoát ứng dụng và chạy lại T05 không có map.

Nếu không có công cụ/điều kiện cho T06, giữ NOT RUN. Không âm thầm đổi Game Default Map sang L_Workbench để tạo kết quả T06 vì đó là một ca khác.

## 8. Bảng kết quả và phiếu bàn giao có thể kiểm tra

### 8.1. Ma trận dự kiến

| ID | Đầu vào chính | Map dự kiến | GameMode dự kiến | Điều được kiểm chứng |
|---|---|---|---|---|
| T01 | Mở Editor bình thường theo S0 | L_Workbench | Chưa kết luận vì chưa Play | Lối vào Editor trong điều kiện đã ghi |
| T02 | PIE trên L_Workbench | L_Workbench | BP_GM_Workbench | Override map được dùng trong ca đã khóa |
| T03 | PIE trên L_Entry | L_Entry | BP_GM_Default | Map không override dùng lựa chọn dự án trong fixture |
| T04A | L_Workbench tạm bỏ override | L_Workbench | BP_GM_Default | Tác dụng của thay đổi một nguồn mode |
| T04B | Phục hồi S0, lặp T02 | L_Workbench | BP_GM_Workbench | Phục hồi cấu hình thành công |
| T05 | Bản Development mới, không map tường minh | L_Entry | BP_GM_Default | Lối khởi động mặc định của bản đó |
| T06 | Cùng bản, map tường minh L_Workbench | L_Workbench | BP_GM_Workbench | Lối khởi chạy chỉ định map |

Ma trận trên là oracle của bài: kết quả mong muốn trong giả định đã nêu. Khi thực hiện, thêm cột **actual**, **status** và **evidence**, không thay chữ “dự kiến” bằng “đã đạt” chỉ vì bảng đủ đẹp.

### 8.2. Phiếu kết quả chưa thực thi

```json
{
  "fixture": "StartupLab",
  "baseline": "S0",
  "engine_expected": "UE 5.6",
  "editor_startup_map": "/Game/StartupLab/Maps/L_Workbench",
  "game_default_map": "/Game/StartupLab/Maps/L_Entry",
  "project_default_game_mode": "/Game/StartupLab/Modes/BP_GM_Default",
  "map_overrides": {
    "L_Entry": "None",
    "L_Workbench": "/Game/StartupLab/Modes/BP_GM_Workbench"
  },
  "packaged_maps_expected": [
    "/Game/StartupLab/Maps/L_Entry",
    "/Game/StartupLab/Maps/L_Workbench"
  ],
  "execution": {
    "T01": "NOT RUN",
    "T02": "NOT RUN",
    "T03": "NOT RUN",
    "T04A": "NOT RUN",
    "T04B": "NOT RUN",
    "T05": "NOT RUN",
    "T06": "NOT RUN"
  },
  "build_identity": "NOT CREATED",
  "evidence": []
}
```

Đây là phiếu mẫu trung thực trước khi thực hiện. Người học thay bằng engine thực, mã bản dựng thực và kết quả thực. Không sửa thông tin nguồn của bài thành tuyên bố tác giả đã kiểm chứng.

Một dòng kết quả thực tế tốt cần có dạng:

```text
ID: T03
Cách chạy: PIE / Selected Viewport / 1 player / Net Mode Standalone
Map nguồn đã lưu: /Game/StartupLab/Maps/L_Entry
Override đọc trước chạy: None
Actual LEVEL: giá trị thu được từ probe
Actual MODE_CLASS: giá trị thu được từ probe
Dấu marker: dòng thu được trong cùng lượt
Trạng thái: PASS, FAIL, BLOCKED hoặc NOT RUN theo bằng chứng
Bằng chứng: tên ảnh/log chứa mốc của lượt này
```

Không tự điền actual bằng expected. Nếu ảnh chỉ có bản đồ mà không có mode class, ghi rõ bằng chứng còn thiếu. Nếu log có nhiều lượt, thêm mốc thời gian hoặc tách file để không nhầm marker của phiên trước.

### 8.3. Vì sao thiết kế fixture theo cách này?

1. **Hai map nhận diện khác nhau:** phát hiện nhầm giữa bàn làm việc của Editor và cửa vào trò chơi, không cần nội dung nghệ thuật phức tạp.
2. **Hai mode có cùng Pawn mặc định:** tách bài toán chọn luật khỏi vấn đề input/nhân vật; mode class và marker là tín hiệu độc lập với hình dạng Pawn.
3. **Chỉ một map override:** tạo một đối chứng dùng mặc định và một đối chứng dùng cấu hình riêng. Nếu cả hai đều override, khó thấy tác dụng của Default GameMode.
4. **Một thay đổi tạm có phục hồi:** T04 chứng minh quan hệ nguyên nhân trong giới hạn bài, không chỉ chụp settings.
5. **Tách T05 và T06:** không dùng lối chạy có map tường minh để tuyên bố mặc định hoạt động.

Fixture không đủ để chứng minh hệ thống menu, lưu tiến trình, network travel hay streaming của một sản phẩm thật. Thêm những khả năng đó là bài kiểm thử khác với đầu vào và tiêu chí riêng.

### 8.4. Điều kiện nghiệm thu và nhánh bị chặn

Bộ bàn giao gồm đặc tả S0, hai map đã lưu, ba Blueprint ở đúng đường dẫn, diff cấu hình trong phạm vi và phiếu T01–T06. Đây là **đầu ra cần tạo**, không phải các asset đã đính kèm bài. Phiếu phải giữ được sự khác nhau giữa thiết kế tham chiếu và bằng chứng thực tế:

| Given: đầu vào đã xác nhận | When: thao tác cần thực hiện | Then: điều kiện đạt cần có bằng chứng |
|---|---|---|
| S0 và lối mở Editor không chọn map tường minh | Mở lại dự án theo T01 | Map thực tế là L_Workbench; không yêu cầu marker BeginPlay khi chưa Play |
| L_Workbench đã lưu, một người chơi, cùng lựa chọn Play | Chạy T02 | Probe ghi L_Workbench và BP_GM_Workbench_C cùng lượt; không suy ra T05 đã đạt |
| S0, chỉ bỏ riêng override của L_Workbench | Chạy T04A rồi phục hồi và chạy T04B | Map giữ nguyên; class mode lần lượt là BP_GM_Default_C rồi BP_GM_Workbench_C; cấu hình cuối khớp S0 |
| Output Development mới và đầu vào cook hai map được kiểm tra | Chạy T05 không map tường minh | Probe, build identity và lối vào cùng xác nhận L_Entry với BP_GM_Default_C |
| Cùng output của T05 và lối vào chỉ định L_Workbench | Chạy T06 | L_Workbench cùng BP_GM_Workbench_C; kết quả ghi riêng, không thay thế bằng chứng mặc định |

Với mỗi hàng, lưu actual và nơi tìm bằng chứng. **Expected khớp bảng nhưng chưa chạy vẫn là NOT RUN; đã chạy mà thiếu dữ kiện vẫn chưa được gọi PASS.** Có log lỗi thì giữ thông báo, ghi lượt liên quan và xử lý đúng nguồn được khoanh vùng.

Nhánh ngoại lệ quan trọng là T02/T03 đã đạt nhưng T05 bị chặn do chưa tạo được bản Development. Giữ kết quả Editor riêng; ghi T05 là BLOCKED kèm điều kiện thiếu, T06 chưa chạy là NOT RUN, và build identity vẫn là NOT CREATED nếu chưa có output. Không đổi Game Default Map hoặc bỏ hai ca khỏi phiếu để báo hoàn tất toàn bộ. Khi có điều kiện thực hiện tiếp, khôi phục S0, tạo output mới rồi thực hiện đúng T05 trước T06. Nếu có bản build nhưng không thu được class mode, ghi rõ phần chưa xác minh thay vì dùng nhãn màu thay cho phép đọc.

## 9. Chẩn đoán theo hai tầng: map trước, mode sau

Quy trình điều tra nên bắt đầu từ dữ kiện quan sát được:

```mermaid
flowchart TD
    A["Ghi cách mở và bản dựng"] --> B["Đọc map thực tế"]
    B --> C{"Map đúng kỳ vọng?"}
    C -- "Không" --> D["Kiểm tra map tường minh và map hiện hành"]
    D --> E["Đối chiếu default map và đầu vào cook"]
    E --> F["Thay một nguồn có bằng chứng rồi chạy lại"]
    C -- "Đúng" --> G["Đọc class GameMode thực tế"]
    G --> H{"Mode đúng kỳ vọng?"}
    H -- "Không" --> I["Kiểm tra World Settings override"]
    I --> J["Đối chiếu default mode và tùy chọn khác"]
    J --> F
    H -- "Đúng" --> K["Kiểm tra Pawn và điều kiện spawn"]
    K --> L["Ghi bằng chứng và giới hạn"]
    F --> A
```

Ví dụ đọc bảng:

| Hiện tượng | Kết luận có thể rút ra ngay | Kiểm tra tiếp |
|---|---|---|
| T02 mở WORKBENCH như dự kiến | Nhánh chọn map PIE của ca này phù hợp | Class mode và marker cùng lượt |
| T03 Level là Entry nhưng mode Workbench | Không phải lỗi chọn map trong lượt này | Override Entry, mode mặc định và options |
| T05 mở Workbench | Kết quả mặc định chưa đạt kỳ vọng | Có map tường minh không, đúng bản không, config/cook nào |
| T06 mở Workbench | Có thể là đúng vì đã chỉ định map | Đừng dùng kết quả này thay T05 |
| Probe báo MODE_UNAVAILABLE trên client trong ca mạng khác | Chưa có dữ kiện để quy cho hỏng Blueprint | Đọc vai trò mạng, lấy bằng chứng ở phía có GameMode |
| Map và mode đúng nhưng Pawn ở chỗ khác | Chưa chứng minh chọn mode sai | PlayerStart, Pawn đặt sẵn, possession/spawn và Play start option |

Không coi tên cửa sổ, màu sàn hay thứ tự log là bằng chứng duy nhất. Bằng chứng mạnh là tập dữ liệu đồng nhất: đúng build, đúng lối vào, đúng map, đúng mode và cùng một lượt.

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân/hệ quả cần xét | Hướng sửa và cách xác nhận |
|---|---|---|
| Đổi Game Default Map nhưng PIE vẫn vào map cũ | PIE đang thử Level hiện hành; đổi default không đổi đối tượng của phép thử, dẫn tới sửa settings không liên quan | Ghi map nguồn, mở map cần thử cho PIE; dùng T05 riêng để kiểm tra default runtime |
| Đổi Editor Startup Map để sửa bản đóng gói | Đã sửa lựa chọn cho workflow Editor; bản runtime vẫn có thể mở sai vì biến cần kiểm tra chưa được đổi | Đọc lại Game Default Map và chạy đúng bản mới không map tường minh |
| Đổi Default GameMode nhưng một map vẫn dùng mode cũ | Map có override hoặc nguồn chọn mode khác; mặc định mới bị che nên quan sát mode cũ không chứng minh settings chưa lưu | Đọc World Settings map đó; trong bản sao dùng T04 một biến rồi phục hồi |
| Đặt một GameMode Actor vào Level | Nhầm class được engine chọn với vật thể đặt trong cảnh; thêm một Actor không thay phép chọn mode và gây nhiễu ca thử | Gán mode qua Project Settings/World Settings; probe đọc class instance thật khi Play |
| Đọc mode theo Pawn đang thấy | Nhiều mode có thể cùng dùng Pawn hoặc Pawn đặt sẵn được possess; nhìn đúng nhân vật vẫn có thể bỏ sót mode sai | Đọc class GameMode độc lập; ghi Default Pawn Class và cơ chế sở hữu Pawn |
| Chỉnh Class Defaults khi phiên đang chạy rồi kết luận ngay | Instance hiện hành không phải phép thử khởi tạo mới; kết quả bị trộn giữa class đã sửa và World được tạo từ trước | Dừng, Compile/Save asset phù hợp, khởi chạy lại cùng ca |
| Chỉ lưu map mà quên mode Blueprint | Phần cấu hình class còn thay đổi chưa lưu; mở lại hoặc tạo build có thể dùng Defaults cũ | Đọc trạng thái asset, lưu hợp lệ, mở lại Defaults và lặp phép thử |
| Thấy map trong Content Browser nên chắc đã đóng gói | Dữ liệu Editor khác đầu vào cook/stage; map có thể không tải được trên artifact dù Editor tìm thấy | Ghi đầu vào cook thực, log đóng gói và chạy bản mới với map cần có |
| Thêm map vào list UI nhưng pipeline dùng danh sách khác | Đang đọc nguồn không hiệu lực; sửa UI không giải thích được bản build vẫn thiếu map khi profile ghi đè đầu vào | Lưu profile/lệnh build và đối chiếu map list hiệu lực; không đổi nhiều nguồn cùng lúc |
| Sửa config rồi chạy nhầm executable cũ | Bản dựng và source khác nhau; kết quả trên executable cũ không xác nhận hay bác bỏ sửa đổi hiện tại | Tạo đầu ra riêng, ghi build identity và lối chạy, lặp T05 trên đúng output |
| Thấy màn đen liền kết luận thiếu default map | Có thể do map, camera, render hoặc tải; đổi default ngay có thể che triệu chứng mà không sửa nguyên nhân | Kiểm tra log và Level/mode; đối chiếu đường dẫn map và nội dung bản trước khi đổi luật |
| Xóa Saved/Config hàng loạt để hết lỗi | Mất dấu vết hoặc thiết lập khác; khó giải thích vì sao đã thay đổi | Giữ bản gốc, chụp/diff settings, thử một biến trên bản sao |
| Lấy log client rỗng GameMode làm bằng chứng mọi thứ hỏng | Đọc sai vai trò mạng; đổi server settings có thể không làm phép đọc phía client trả instance | Tách ca mạng khỏi fixture một người chơi; kiểm tra ở ngữ cảnh có instance phù hợp |
| Dùng URL chọn mode trong phép thử “mặc định” | Phép thử không còn đo default; kết quả đúng theo URL vẫn bị báo nhầm thành mặc định đã đạt | Bỏ tùy chọn tường minh cho ca mặc định hoặc đặt tên ca theo đúng đầu vào |
| Marker của hai lượt chồng nhau | Không có mốc hoặc bộ lọc hiển thị lịch sử; dòng mode cũ có thể bị gán nhầm cho bản vừa chạy | Ghi Run ID/mốc phiên, thu lại tập bằng chứng cùng một lượt, không dựa vào dòng cũ |

Một sửa lỗi được coi là có cơ sở khi bạn nói được: **giá trị nào sai, nó nằm ở nguồn nào, thay đổi duy nhất là gì và phép chạy lại nào xác nhận kết quả**. “Em đổi nhiều ô rồi chạy được” là dấu hiệu cần thu nhỏ phép thử.

## 11. Bài thực hành

Các bài sau là ca độc lập. Không cộng dồn các thay đổi từ bài trước vào bài sau. Mỗi bài phải nêu giả định, expected, actual nếu có và bằng chứng còn thiếu.

### Bài 1. Thiết kế ba lối vào

Dự án GardenTour có:

- `L_DesignBench`: nơi người phát triển bố trí vật phẩm.
- `L_Welcome`: khu người chơi cần thấy đầu tiên.
- `BP_GM_Tour`: mode mặc định.
- `BP_GM_Bench`: mode dành cho bàn thử.

Không có URL override, map prefix hay auto-travel. Hãy điền Editor Startup Map, Game Default Map, Default GameMode và override của hai map. Viết expected cho: mở Editor bình thường; PIE trên DesignBench; chạy ứng dụng không truyền map. Nêu vì sao ba kết quả có thể khác nhau.

### Bài 2. Map đúng nhưng luật sai

Một lượt kiểm tra có dữ kiện:

```text
Expected Level: L_Welcome
Expected mode: BP_GM_Tour
Actual Level: L_Welcome
Actual mode: BP_GM_Bench

Project DefaultGameMode = BP_GM_Tour
L_Welcome.GameMode Override = BP_GM_Bench
Một người chơi; không URL/prefix; cùng build/source fixture
```

Hãy xác định nguồn gây lệch trong điều kiện trên. Đề xuất phép sửa nhỏ nhất và một đối chứng để không làm hỏng map bàn thử. Bạn có cần đổi Game Default Map không?

### Bài 3. Hai ảnh cùng mở Welcome nhưng giá trị chứng minh khác nhau

Có hai phiếu:

- A: tự mở L_Welcome trong Editor, chọn New Editor Window PIE, thấy nhãn WELCOME.
- B: mở executable Development mới, không truyền map; log cùng lượt cho biết L_Welcome và BP_GM_Tour, có mã bản dựng và log cook.

Phiếu nào kiểm chứng tốt hơn lối vào mặc định của bản đóng gói? Phiếu còn lại vẫn có giá trị gì? Để tránh kết luận quá mức, bạn sẽ thêm hai dữ kiện nào vào báo cáo?

### Bài 4. Danh sách map và bản dựng

Fixture có L_Entry và L_Workbench. Trong packaging UI đã thêm cả hai, nhưng log/profile của lượt build cho thấy pipeline truyền danh sách chỉ có L_Entry. Người thử chạy executable với map tường minh L_Workbench và gặp lỗi tải.

Hãy viết kế hoạch chẩn đoán không quá sáu bước. Phân biệt điều đã biết với điều phải xác minh. Vì sao đổi Editor Startup Map hoặc bật Cook All ngay chưa phải cách giải thích tốt?

### Bài 5. Phát hiện phép thử không còn một biến

Một người học thực hiện “T04” như sau:

1. Bỏ override của L_Workbench.
2. Đổi Game Default Map thành L_Workbench.
3. Đổi Pawn class của mode mặc định.
4. Chạy một shortcut cũ có map khác.

Sau đó người đó báo “override gây lỗi, em sửa đã xong”. Hãy chỉ ra ít nhất ba biến bị trộn và viết lại phép thử có phục hồi từ S0. Kết quả nào mới đủ chứng minh tác dụng của override trong fixture?

### Bài 6. Không lấy được GameMode

Trong một ca network riêng, log từ cửa sổ client ghi MODE_UNAVAILABLE. Không có log server. Người thử định đổi Global Default Server Game Mode để chữa lỗi.

Hãy giải thích vì sao chưa đủ dữ kiện để làm vậy. Nêu vai trò của GameMode trong ca nhiều người chơi và một bộ bằng chứng tối thiểu để phân biệt giới hạn truy cập phía client với lỗi thực sự ở phía chọn mode. Không triển khai hệ thống mạng mới để trả lời bài này.

## 12. Đáp án gợi ý Bài thực hành

<details>
<summary>Đáp án gợi ý cho sáu bài tập</summary>

**Bài 1.** Editor Startup Map = L_DesignBench; Game Default Map = L_Welcome; Default GameMode = BP_GM_Tour; L_Welcome override None; L_DesignBench override BP_GM_Bench. Editor mở DesignBench trong điều kiện khởi động đã ghi, chưa kết luận GameMode vì chưa chơi. PIE trên DesignBench dùng BP_GM_Bench; ứng dụng không map tường minh mở Welcome và dùng BP_GM_Tour khi các điều kiện nội dung/config của bản dựng phù hợp. Khác nhau vì chúng thuộc những lối vào khác nhau, không phải vì default tự hoạt động ngẫu nhiên.

**Bài 2.** Trong giả định đã khóa, override của Welcome giải thích mode Bench. Đổi riêng override Welcome về None hoặc về đúng mode theo thiết kế đã quyết định; lưu map và chạy lại cùng ca. Đối chứng là Bench vẫn giữ override Bench và vẫn đúng T02 tương đương. Không đổi Game Default Map vì Level thực tế đã đúng; đổi nó vừa không nhắm nguyên nhân vừa làm phép thử khó đọc.

**Bài 3.** B mạnh hơn cho câu hỏi khởi động mặc định của bản đóng gói, vì đi qua đúng artifact và không chọn map tường minh. A kiểm tra được nội dung/map hiện hành trong nhánh PIE nhưng không thay cho B. Báo cáo nên thêm cách xác định không có đối số map/mode và phiên bản engine/target/configuration; nếu chỉ có nhãn WELCOME, cần thêm Level/class thực thay vì tin biển chữ.

**Bài 4.** (1) Giữ log lỗi và đường khởi chạy. (2) Xác nhận đúng executable/bản dựng và đường dẫn package map. (3) Đọc map list hiệu lực của profile/lệnh, không chỉ UI. (4) Đối chiếu log cook/stage cho Workbench và quy tắc loại trừ liên quan. (5) Sửa nguồn đầu vào cook có bằng chứng trên bản thử, tạo output mới. (6) Chạy lại ca tường minh rồi lặp ca default không đối số. Biết có lệch giữa UI và profile; chưa được tự khẳng định mọi bước đóng gói đã loại Workbench nếu chưa đọc bằng chứng. Startup Map là lối Editor; Cook All có thể che nguồn lệch, tăng phạm vi mà không giải thích pipeline.

**Bài 5.** Đã trộn override map, Game Default Map, Pawn class và lối vào shortcut; còn có nguy cơ thử sai map. Trở về S0 có kiểm chứng: map, default, override, Pawn và đường chạy đúng. Chỉ thay override Workbench về None, lưu, PIE đúng Workbench cùng điều kiện. Level phải giữ nguyên, mode đổi từ Workbench sang Default. Phục hồi override, lưu và chạy lại mode Workbench. Ba lượt có cùng lối vào và chỉ một nguồn mode khác là bằng chứng phù hợp; vẫn không đại diện mọi cấu hình dự án khác.

**Bài 6.** Trong network, GameMode instance không phải dữ liệu được sao chép để client truy cập như server. MODE_UNAVAILABLE phía client tự nó chưa chứng minh server chọn sai class. Cần biết vai trò của từng cửa sổ/process, map/URL/lệnh chạy, mode class ở server cùng lượt và ngữ cảnh lệnh Get Game Mode. Chỉ xem server default mode khi thật sự kiểm tra dedicated server và sau khi đọc các nguồn override. Đổi một settings server để chữa một phép đọc phía client có thể không liên quan.

</details>

## 13. Câu hỏi tự kiểm tra

Tự trả lời trước khi mở phần gợi ý:

1. Một lần mở Editor đúng map có chứng minh Game Default Map đúng không? Vì sao?
2. Trong fixture không URL/prefix, L_Entry override None và project default BP_GM_Default. Nguồn nào quyết định mode của Entry?
3. Vì sao cùng một DefaultPawn không chứng minh hai World đang dùng cùng GameMode?
4. Khi đổi Class Defaults của GameMode, vì sao phải dừng rồi khởi chạy lại phép thử?
5. “Có map trong Content Browser” khác “có map trong bản đóng gói đang thử” thế nào?
6. Global Default Server Game Mode có phải cách sửa mọi phiên chơi một người không?
7. Một phiếu có expected đã điền nhưng actual trống nên ghi PASS hay NOT RUN?

<details>
<summary>Gợi ý cho bảy câu tự kiểm tra</summary>

1. Không. Lối mở Editor và lối khởi động ứng dụng dùng các lựa chọn khác nhau; phải thử đúng nhánh cần kiểm chứng.
2. Default GameMode dự án trong giả định đã khóa, vì map không override và không có nguồn chọn khác của fixture.
3. Nhiều mode có thể cùng tham chiếu một Pawn class; ngoài ra còn có cơ chế Pawn đặt sẵn/possession. Cần quan sát class mode độc lập.
4. Muốn kiểm tra một World được khởi tạo từ cấu hình đã lưu, không trộn instance cũ với giá trị mới trên asset.
5. Content Browser là dữ liệu phát triển; cook/stage và artifact cụ thể quyết định thứ runtime có thể tải trong phép thử đó.
6. Không. Trường máy chủ có phạm vi dedicated server; sửa nó khi ca offline lệch có thể hoàn toàn sai biến.
7. NOT RUN nếu chưa chạy. Nếu đã chạy nhưng thiếu bằng chứng thì ghi rõ chưa xác minh, không dùng expected làm actual.

</details>

## 14. Checklist nghiệm thu thiết lập khởi động

- [ ] Ghi dự án, phiên bản engine, target, cấu hình và build identity thực tế cho từng nhánh; chưa tạo output thì ghi NOT CREATED.
- [ ] Đọc lại hai asset path của Editor Startup Map và Game Default Map sau lưu; đối chiếu chúng với S0, không chỉ tên hiển thị.
- [ ] Mở lại hai package map riêng và xác nhận RunLabel ENTRY/WORKBENCH; khi chạy, ghép nhãn với Level thực từ probe.
- [ ] Đọc Default GameMode cùng override của từng map: Entry là None, Workbench là BP_GM_Workbench theo S0.
- [ ] Xác nhận hai mode Compile/Save không lỗi, cùng DefaultPawn; ghi không có Pawn đặt sẵn hoặc logic possession ngoài fixture.
- [ ] Ghi map hiện hành, display mode, một người chơi và Net Mode Standalone cho T02/T03/T04; không nhập display mode vào cột vai trò mạng.
- [ ] Giữ lối vào T05 không map/mode tường minh và T06 có map riêng; kiểm tra shortcut/đối số thực tế trước khi kết luận mặc định.
- [ ] Với T04, lưu ba mốc trước đổi, sau bỏ override và sau phục hồi; map không đổi, mode đổi đúng dự kiến rồi trở về S0.
- [ ] Nếu đóng gói, lưu profile/lệnh hoặc settings hiệu lực và log cook/stage liên quan đến Entry/Workbench; không dùng thumbnail làm bằng chứng.
- [ ] Liên kết lối chạy, output mới, mốc phiên, Level và MODE_CLASS cùng lượt; marker thiếu class không đủ thay thế phép đọc.
- [ ] Điền expected, actual, trạng thái và evidence cho mỗi ca; ca chưa chạy giữ NOT RUN, nhánh bị chặn ghi lý do và phần cần thực hiện tiếp.
- [ ] Rà diff chỉ gồm settings/Blueprint/map của fixture và xác nhận không xóa config, override hoặc asset ngoài phạm vi để làm ca thử “hết lỗi”.

Cách tổ chức này giúp một lỗi “mở sai màn” trở thành tập câu hỏi có thể kiểm chứng: đã chọn đúng bản chưa, map được chọn từ đâu, luật của map là class nào và điều gì thực sự đã chạy. Khi bốn câu đó rõ ràng, việc sửa cấu hình ít dựa vào thử may và dễ bàn giao cho người khác hơn.

## Tài liệu tham khảo

- [Changing the Default Level, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/changing-the-default-level-of-an-unreal-engine-project?application_version=5.6): hai lựa chọn map phục vụ Editor và nhánh game.
- [Setting Up a Game Mode, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-a-game-mode-in-unreal-engine?application_version=5.6): tạo Blueprint, Class Defaults và override trong World Settings.
- [Game Mode and Game State, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/game-mode-and-game-state-in-unreal-engine?application_version=5.6): vai trò, vòng đời và phạm vi mạng của GameMode.
- [Project Settings: Project, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/project-section-of-the-unreal-engine-project-settings?application_version=5.6): ý nghĩa trường maps/modes và điều kiện của map list đóng gói.
- [UGameMapsSettings, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/EngineSettings/UGameMapsSettings?application_version=5.6): kiểu dữ liệu và cấu hình các trường.
- [Configuration Files, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/configuration-files-in-unreal-engine?application_version=5.6): section, đường dẫn class và các tầng cấu hình.
- [In-Editor Testing, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/ineditor-testing-play-and-simulate-in-unreal-engine?application_version=5.6): ngữ cảnh map hiện hành và tùy chọn preview.
- [Packaging Unreal Engine Projects, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project?application_version=5.6): quan hệ build, cook, stage và chạy bản độc lập.
- [Get Game Mode](https://dev.epicgames.com/documentation/unreal-engine/BlueprintAPI/Game/GetGameMode): giá trị trả về và trường hợp không truy cập được instance.
- [Get Current Level Name](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Game/GetCurrentLevelName): tên Level và tùy chọn bỏ prefix của Editor/streaming.
