# Thiết kế câu đố có phản hồi, gợi ý và đường khôi phục khi thao tác sai

> **Trọng tâm:** Một câu đố dễ thử không đồng nghĩa một câu đố không có thử thách. Người chơi cần biết hành động đã được nhận chưa, thay đổi nào vừa xảy ra, vì sao chưa hoàn tất và có thể quay lại bằng cách nào. Bài này dựng một bảng ghép bốn thẻ trong bảo tàng ảo, nơi thử sai không làm mất vật phẩm hay bắt đầu lại toàn bộ màn chơi.
>
> **Nguyên tắc cốt lõi:** Tách ý định, thay đổi dữ liệu, đánh giá lời giải và phản hồi. Thao tác sai về luật phải có lời giải thích; dữ liệu hoặc phiên không hợp lệ phải bị từ chối; cả hai đều không được âm thầm sửa trạng thái để giao diện trông đúng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Chuyển một ý tưởng ghép thẻ thành hợp đồng luật với điều kiện hoàn tất rõ ràng.
- Phân biệt lỗi thao tác, đáp án chưa đúng, lỗi kỹ thuật và trường hợp chưa đủ bằng chứng.
- Thiết kế phản hồi có nội dung, thời điểm và phạm vi phù hợp thay vì chỉ phát màu đỏ hoặc âm thanh.
- Xây gợi ý nhiều mức, giúp người chơi tiến từng bước mà không tự thực hiện lời giải.
- Dựng Blueprint có Undo, xác nhận Reset và vòng đời giao diện không để lệnh cũ tác động lượt mới.
- Kiểm tra đường thử sai, đường phục hồi và giới hạn khả năng tiếp cận bằng các ca độc lập.

Bài thuộc chương Thiết kế màn chơi của module phát triển trò chơi bằng Unreal Engine với Blueprint và C++. Phần sản phẩm chọn Blueprint/UMG để tập trung vào luật và giao tiếp với người chơi. Các tên như `SubmitAction`, `BuildSnapshot` hay `ValidatePermutation` dưới đây là hàm **do người học tạo theo đặc tả**, không phải node engine có sẵn.

**Giới hạn xác nhận:** Chưa biên dịch Blueprint, chạy Unreal Editor/PIE, đóng gói hoặc playtest sản phẩm này. Tất cả ô kết quả thực nghiệm bắt đầu bằng **NOT RUN**. Dãy thẻ và kết quả tính tay là oracle từ dữ kiện, không phải log đã thu từ engine. Tài liệu Editor được đối chiếu ở UE 5.6; API tham chiếu ở UE 5.5. Phiên bản project thực tế chưa được biết.

## 1. Câu đố cần thử thách điều gì?

### 1.1. Đừng vô tình biến thao tác thành phần khó nhất

Ý định học của câu đố mẫu là nhận ra trình tự của một vòng phát triển cây qua bốn biểu tượng. Người chơi không cần thao tác nhanh, nhớ một phím tắt khó tìm hoặc phân biệt màu gần nhau. Vì vậy sản phẩm không có đồng hồ đếm ngược, không trừ điểm vì xin gợi ý, không yêu cầu kéo chuột chính xác và không dùng một âm thanh ngắn làm bằng chứng duy nhất.



### 1.2. Ba lớp phản hồi

| Lớp | Câu hỏi của người chơi | Ví dụ trong bảng mẫu |
|---|---|---|
| Nhận thao tác | Nút mình bấm có được nhận không? | “Đã chọn ô 2: Quả” |
| Thay đổi | Dữ liệu nào vừa đổi? | “Đã đổi ô 2 với ô 3; có thể hoàn tác” |
| Đánh giá | Thứ tự này đã đạt luật chưa? | “Chưa hoàn tất; có 2 trong 4 ô đúng vị trí” |

Không suy lớp cuối từ lớp đầu. OnClicked đã chạy không chứng minh Manager nhận lệnh; lệnh đổi thẻ thành công cũng không có nghĩa đã giải xong. Ngược lại, khi thứ tự tình cờ đúng sau một phép đổi, giao diện chưa công bố hoàn thành cho tới khi người chơi bấm Kiểm tra. Đó là một lựa chọn thiết kế có chủ ý, được nói ngay trong hướng dẫn.


### 1.3. Hoàn tác và bắt đầu lại phục vụ hai ý định khác nhau

Undo trả về **một thay đổi sắp xếp đã chấp nhận gần nhất**. Chọn ô, xin gợi ý và bấm Kiểm tra không tạo bản ghi Undo vì chúng không đổi dãy. Reset tạo lượt mới từ bố trí ban đầu và xóa lịch sử. Hai nút không được cùng gọi một hàm rồi chỉ khác chữ.

Một đường phục hồi tốt phải nêu điều được giữ và điều bị bỏ:

- Undo giữ cùng lượt, phục hồi dãy trước phép đổi và bỏ thông báo/gợi ý gắn với dãy cũ.
- Reset giữ asset và luật, nhưng tạo mã lượt mới, xóa dãy hiện tại, lịch sử, lựa chọn và gợi ý.
- Đóng bảng kết thúc phiên UI, không ghi SaveGame và không tự thoát ứng dụng.
- Lỗi schema không được “chữa” bằng Reset; sửa nguồn và dựng lại phiên kiểm tra.

## 2. Gợi ý là một sản phẩm nhỏ, không phải nút tiết lộ tất cả

Gợi ý nên trả lời câu hỏi đang cản tiến trình. Trong một câu đố có tài liệu tham chiếu ngay trên màn hình, mức đầu có thể nhắc cách đọc luật. Mức sau thu hẹp vị trí cần xét. Mức cuối chỉ một hành động hợp lệ, nhưng không tự sửa bảng.

Sản phẩm có ba mức, áp dụng trên **cùng một bố trí thẻ**:

| Mức | Nội dung | Phạm vi tiết lộ |
|---|---|---|
| 1 | Nhắc đọc vòng đời từ hạt tới quả, rồi chọn ô trái để đổi với ô bên phải | Nhắc quan hệ và cơ chế |
| 2 | Chỉ ô sai đầu tiên từ trái và tên thẻ cần ở đó | Thu hẹp một vị trí |
| 3 | Nêu một cặp ô kề nhau nên đổi để đưa đúng thẻ tiến về vị trí ấy | Một bước, không tự làm |

Sau đổi thẻ, Undo hoặc Reset, gợi ý trở về mức 0 vì dữ liệu nó mô tả đã thay đổi. Chọn ô hoặc Kiểm tra không đổi bố trí nên có thể giữ mức và nội dung hiện tại. Bấm thêm khi đã mức 3 vẫn xuất gợi ý mức 3 của cùng bố trí; không mở một tầng bí mật.

Nếu dãy đã đúng nhưng chưa Kiểm tra, cả ba mức đều nhắc “Thứ tự hiện tại đã khớp; hãy bấm Kiểm tra để xác nhận.” Không cố tìm chỉ số sai rồi truy cập -1. Nếu đã Completed, nút Gợi ý không được nhận; người chơi còn Undo, Reset hoặc Đóng.


### Ràng buộc khả năng tiếp cận

Mỗi thẻ có tên bằng chữ, ký hiệu đường nét và số ô độc lập với màu. Chữ “đã chọn”, “đúng vị trí” và “chưa kiểm tra” không chỉ được mã hóa bằng màu viền. Nút có focus hiển thị, mô tả ngắn và đường bàn phím; các thông báo không tự biến mất theo đồng hồ.

Các lựa chọn ấy làm giảm một số rào cản nhưng **không chứng nhận khả năng tiếp cận toàn bộ**. Cần kiểm font tiếng Việt, tỷ lệ UI, focus, hệ điều hành, thiết bị và công nghệ hỗ trợ trên build thật. Hỗ trợ screen reader của Epic được tài liệu UE 5.6 ghi là Experimental; không hứa mọi thay đổi TextBlock sẽ được tự đọc hoặc mọi nền tảng có cùng hành vi.

## 3. Luồng đầu-cuối và nguồn sự thật

Manager giữ dãy và quyết định. Widget chỉ hiển thị một snapshot và phát ý định. PlayerController là cầu nối có quyền sở hữu được xác minh. Một lần bấm không được sửa array trong Widget rồi chờ Manager “đuổi theo”.

```mermaid
flowchart TD
    A[Người chơi kích hoạt Button] --> B[Widget gửi action và mã snapshot]
    B --> C[PC kiểm Widget đang sở hữu]
    C --> D{Manager và phiên hợp lệ?}
    D -->|Không| E[Thông báo kỹ thuật không đổi dãy]
    D -->|Có| F{Epoch và Revision khớp?}
    F -->|Không| G[Từ chối lệnh cũ và làm mới view]
    F -->|Có| H[Kiểm invariant và điều kiện action]
    H --> I{Được nhận?}
    I -->|Không| J[Giữ dữ liệu và nói lý do]
    I -->|Có| K[Thực hiện một thay đổi xác định]
    K --> L[Kiểm invariant sau thay đổi]
    L --> M{Dữ liệu hợp lệ?}
    M -->|Không| N[Đóng quyền chơi và báo Error]
    M -->|Có| O[Tạo snapshot mới]
    O --> P[PC áp toàn bộ snapshot lên Widget]
    P --> Q[Người chơi quan sát và chọn tiếp]
    Q --> A
    K --> R[Undo hoặc Reset theo hợp đồng riêng]
    R --> L
```

Epoch nhận diện lượt; Revision nhận diện bản công bố trong lượt. Chúng chặn request từ view cũ, không thay hệ thống authority mạng. Fixture một người local, không replication hay action bất đồng bộ.


## 4. Sản phẩm mẫu: Museum Growth Tile Lab

### 4.1. Dữ kiện không được thay trong cùng revision

Khung trưng bày kể một vòng phát triển **đã giản lược cho câu đố**, không phải bài sinh học mô tả mọi loài. Bốn ID là `Seed`, `Leaf`, `Flower` và `Fruit`, có nhãn tương ứng Hạt, Lá, Hoa, Quả. ID dùng Enum, không so sánh chuỗi tiếng Việt hiển thị.

```text
RuleRevision = GrowthTiles_R01
Target = [Seed, Leaf, Flower, Fruit]
Initial = [Flower, Fruit, Seed, Leaf]
Số ô = 4
Chỉ số trong dữ liệu = 0, 1, 2, 3
Số ô hiển thị cho người chơi = 1, 2, 3, 4
Phép thay đổi = SwapRight tại chỉ số i, với 0 <= i < 3
HistoryCapacity = 32
Không có giới hạn thời gian, điểm phạt, random hoặc lưu qua phiên
```

Lời kể đặt trên bảng: “Hạt bắt đầu câu chuyện. Lá xuất hiện trước hoa. Quả đứng sau hoa.” Với bốn ID xuất hiện đúng một lần, luật này xác định thứ tự mẫu. Đưa cả dòng “Sắp xếp từ trái sang phải” cạnh dãy; không giả định người chơi suy được hướng đọc chỉ từ mũi tên trang trí.


### 4.2. Level tối thiểu và asset

Dựng level `L_GrowthTiles` từ Blank. Không cần nhân vật di chuyển; một Pawn tĩnh cung cấp camera nhìn vào khu trưng bày, còn bảng tương tác là UMG trong viewport. Đồ nền chỉ tạo bối cảnh, không tham gia luật.

| Asset | Parent / loại | Trách nhiệm |
|---|---|---|
| `BP_GrowthPawn` | Pawn | SceneRoot, Camera; không input hay Tick |
| `BP_GrowthPC` | PlayerController | Mở một phiên, sở hữu Widget, gửi action, cleanup |
| `BP_GrowthMode` | GameModeBase | Chọn hai class trên cho level local |
| `BP_GrowthManager` | Actor | Luật, dãy, lịch sử, phiên và snapshot |
| `WBP_GrowthBoard` | UserWidget | Bốn Button thẻ, các nút lệnh và TextBlock |
| `E_GrowthToken` | Enum | Seed, Leaf, Flower, Fruit |
| `E_GrowthAction` | Enum | Select, SwapRight, Check, Hint, Undo, Reset, CancelReset |
| `E_GrowthState` | Enum | Uninitialized, Playing, Completed, Error, Closed |
| `ST_GrowthHistory` | Struct | Bản sao dãy trước một phép đổi |
| `ST_GrowthView` | Struct | Toàn bộ dữ liệu được phép hiển thị |
| `ST_GrowthResult` | Struct | Accepted, Reason và snapshot hiện tại |

View/result là struct dữ liệu, không chứa ManagerRef. Widget có đúng một OwnerPC typed reference từ InitializeView, không tự tìm Manager mỗi click.

Vị trí minh họa: camera (0,-450,180) nhìn bảng (0,0,150). Mesh chỉ trang trí; chọn thẻ qua UMG, không qua trace/collision. Dữ liệu thẻ không nằm trong mesh.

Tại World Settings, gán GameMode Override = BP_GrowthMode. Trong class Mode chọn Default Pawn = BP_GrowthPawn và PlayerController = BP_GrowthPC. Đặt **đúng một** BP_GrowthManager trong level. Tắt Tick của Manager/Pawn/PC nếu không dùng; phần logic bài không cần Tick, timer, animation callback hoặc latent node.

### 4.3. Widget được dựng lại được

Dùng root Border chứa VerticalBox, ngoài cùng có SafeZone/SizeBox hoặc layout tương đương phù hợp màn hình đích. Tạo các hàng sau:

1. TextBlock `TXT_Title`: “Vòng phát triển — ghép bốn thẻ”.
2. TextBlock `TXT_Rule` chứa lời kể và hướng trái → phải bằng chữ.
3. HorizontalBox với bốn Button `BTN_Slot0..3`, mỗi Button có số ô và tên thẻ; đánh dấu Is Variable.
4. TextBlock `TXT_Selection`, mô tả lựa chọn và tác dụng SwapRight.
5. Hàng Button `BTN_Swap`, `BTN_Check`, `BTN_Hint`.
6. Hàng Button `BTN_Undo`, `BTN_Reset`, `BTN_CancelReset`.
7. TextBlock `TXT_Feedback`, `TXT_Hint`, `TXT_History` và `TXT_Confirm` riêng.
8. TextBlock `TXT_Transport` dành cho lỗi gửi/phiên, không đóng giả phản hồi về lời giải.
9. Button `BTN_Close` chỉ đóng trải nghiệm bảng, không Quit Game.

Đặt nhãn đủ nghĩa: “Đổi ô đã chọn với ô bên phải”, “Kiểm tra thứ tự”, “Gợi ý tiếp”, “Hoàn tác một lần đổi”, “Bắt đầu lại”. Bản giao diện chật có thể xuống dòng, không cắt mất phần phân biệt giữa Undo và Reset.

Bốn Button thẻ giữ nguyên instance; khi dãy đổi, chỉ thay TextBlock và style. Không Remove/Create cả bốn nút sau mỗi lệnh vì làm focus bị mất không cần thiết. Thông tin debug Epoch/Revision có thể ở một TextBlock riêng được đánh dấu không dành cho người chơi; không trộn số kỹ thuật vào lời gợi ý.

### 4.4. Bất biến để tránh sửa lỗi bằng giao diện

- `Current`, `Target` và `Initial` đều có bốn phần tử, chứa chính xác bốn Enum khác nhau.
- `Initial` và `Target` không bị thay trong khi chơi; Current luôn là một hoán vị hợp lệ.
- `SelectedIndex` là -1 hoặc một chỉ số 0..3; ô hiển thị bằng Index+1.
- Chỉ SwapRight đẩy một bản ghi lịch sử; Undo lấy đúng bản ghi cuối.
- HistoryLength không vượt 32; bản ghi nào cũng là hoán vị hợp lệ, không giữ tham chiếu Actor.
- HintLevel nằm trong 0..3; HintText chỉ mô tả ArrangementVersion hiện hành.
- Completed chỉ xuất hiện sau Check thành công; không suy từ màu thẻ hoặc số lượng click.
- ResetArmed không có nghĩa đã xóa dữ liệu; thay đổi destructive chỉ xảy ra lần Reset xác nhận.
- Chỉ một OwnerPC đã đăng ký được gọi SubmitAction; Widget không có quyền sửa biến Manager.
- Sau Closed hoặc Error, không nhận các action chơi tiếp trên phiên đó.

Hàm kiểm bất biến không cần đoán từ hình: dùng Length, Contains và số lần xuất hiện. Với Enum bốn giá trị, có thể tạo array `Required` cố định và kiểm mỗi ID xuất hiện đúng một lần. Blueprint không cần Set riêng: một loop đếm trong array bốn phần tử là đủ dễ đọc. Đừng chỉ kiểm “Length = 4”, vì [Seed,Seed,Flower,Fruit] vẫn đủ dài.

### 4.5. Các lựa chọn thiết kế và đánh đổi

| Lựa chọn | Vì sao dùng | Đánh đổi / dấu vết phải kiểm |
|---|---|---|
| Đổi hai ô kề thay vì kéo thả | Ý định đơn giản, có Button và đường bàn phím tương đương | Có nhiều bước hơn; hướng dẫn phải chỉ rõ chọn ô trái |
| Check tách khỏi Swap | Người chơi chủ động cam kết một giả thuyết | Dãy đúng có thể chưa Completed; view phải nhắc Kiểm tra |
| Undo chỉ lưu dãy | Hoàn tác quyết định sắp xếp, không tua lại lịch UI | Lựa chọn/gợi ý cũ bị xóa; nói rõ trong phản hồi |
| Ba mức gợi ý không phạt | Cho quyền trợ giúp vừa đủ và một bước tiếp | Có thể tiết lộ đáp án nhanh; mục tiêu học không phải giấu dữ kiện |
| History hữu hạn, chặn khi đầy | Không âm thầm xóa đường quay lại | Người chơi cần Undo hoặc Reset khi hết 32 lượt lưu |
| View snapshot một chiều | Mọi phần chữ/enable cùng một Revision | Phải áp đủ field ở đường lỗi, không chỉ đường thành công |
| Reset xác nhận không timer | Không đòi xác nhận nhanh, không cần callback trễ | Một lớp ý định nữa; phải có Hủy rõ ràng |


### 4.6. Cổng bàn giao của sản phẩm đầu-cuối

Các mục 5–11 triển khai cùng một Museum Growth Tile Lab, không phải những snippet ghép tùy ý. Đầu vào bàn giao là RuleRevision, hai dãy Enum và bộ asset mục 4.2; đầu ra là graph hoàn chỉnh, bảng có thể vận hành và hồ sơ từng ca mục 13. Người nhận phải lần theo được **khởi tạo → ý định → transaction → snapshot → phục hồi → đóng**, chứ không chỉ nhìn thấy bốn thẻ đúng thứ tự.

| Cổng | Bằng chứng cần nối với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn | Initial/Target, bốn ID, capacity và asset đúng RuleRevision | Dừng trước mở quyền chơi; sửa nguồn và tạo phiên mới, không tự vá dãy để tiếp tục |
| Khởi tạo | Một Manager, OwnerPC đúng instance, một Widget và snapshot READY cùng Epoch | Giữ SetupFailure/CONFIG_ERROR cùng phần đã tạo; chưa gọi trải nghiệm hoạt động |
| Nhận ý định | Action/Index, caller và ExpectedEpoch/Revision từ đúng view | REJECT giữ lý do riêng; không đếm click bị từ chối thành một lần đổi |
| Thay đổi | Current/History trước–sau và invariant, Accepted/Reason cùng request | Fault phải khóa phiên; không dùng TextBlock sửa tay che mất ID hoặc Before sai |
| Công bố và phục hồi | Mọi field của snapshot cùng Revision; Undo/Reset và focus theo chính sách | Giữ hàng thiếu; ảnh dãy đúng không thay được bằng chứng lịch sử, mã lượt hay bàn phím |
| Đóng và chuyển giao | Closed, quyền gửi action đã thu hồi, Widget/binding do PC sở hữu được dọn | Chưa chạy giữ NOT RUN; không dùng nút biến mất để suy mọi tham chiếu đã hết hiệu lực |

Bảy lựa chọn ở mục 4.5 có dấu vết cụ thể: phép đổi kề được kiểm bằng cặp chỉ số; quyền Check bằng State; Before bằng P02→Undo; gợi ý bằng ba field không đổi; capacity bằng P14; snapshot bằng Epoch/Revision; Reset bằng nhánh mở, hủy và xác nhận. Lựa chọn ít code hơn không được làm mất lời hứa phục hồi hoặc khiến người dùng không biết thao tác đã được nhận.

**Ngoại lệ điển hình:** Reset đang armed nhưng request tiếp theo mang Revision cũ. Manager phải trả STALE_VIEW và snapshot mới, không hủy xác nhận, không tăng History hoặc tự phát lại ý định. Sau khi đọc view mới, người chơi mới quyết định xác nhận hay Hủy. Khi bàn giao cần Reason và các field trước–sau của cùng phiên; chỉ đếm hai lần bấm Reset không xác định được nhánh nào đã thực hiện.

Rà graph chỉ xác nhận đặc tả và cách nối đã được xem; các cổng input, focus và cleanup cần bằng chứng của build đích. Hoàn tất kỹ thuật cũng chưa trả lời người chơi có hiểu Undo khác Reset không: đó là câu hỏi quan sát riêng ở mục 14.

## 5. Khai báo dữ liệu Blueprint

### 5.1. Biến của Manager

```text
OwnerPC: BP_GrowthPC reference, mặc định None
State: E_GrowthState = Uninitialized
bInitializedOnce: bool = false
bBusy: bool = false
Epoch: int = 0
Revision: int = 0
ArrangementVersion: int = 0
Initial: E_GrowthToken array
Target: E_GrowthToken array
Current: E_GrowthToken array
History: ST_GrowthHistory array
SelectedIndex: int = -1
HintLevel: int = 0
HintText: Text = rỗng
FeedbackCode: Name = None
FeedbackText: Text = rỗng
bResetArmed: bool = false
RuleRevision: Name = GrowthTiles_R01
HistoryCapacity: int = 32
AcceptedCommandCount: int = 0
```

`Initial` và `Target` khai báo default theo mục 4.1; không Expose on Spawn cho Widget. Thông tin array hiển thị truyền bằng bản sao trong struct. Trong graph sửa phần tử array, kéo biến Current ra dưới dạng Get rồi dùng Set Array Elem tại index đã kiểm; không nhầm bản copy local trong một struct với biến gốc.

`ST_GrowthHistory` có một field `Before` kiểu array Enum. Khi Push, tạo local `BeforeCopy = Current`, Make Struct(BeforeCopy), Add vào History. Không lưu SelectedIndex hoặc HintLevel vì hợp đồng Undo đã nói chúng được clear. Nếu mở rộng sau này, cần sửa RuleRevision và bài test của Undo, không chỉ thêm field tùy ý.

### 5.2. View và result

`ST_GrowthView` gồm Epoch, Revision, ArrangementVersion, RuleRevision, State, CurrentCopy, SelectedIndex, HintLevel, HintText, FeedbackText, ResetArmed, HistoryCount cùng các bool `CanSelect`, `CanSwap`, `CanCheck`, `CanHint`, `CanUndo`, `CanReset`, `CanCancelReset`. Nội dung ConfirmText được BuildSnapshot tính từ ResetArmed, không để Widget tự đoán sau hai lần click.

`ST_GrowthResult` gồm `Accepted: bool`, `Reason: Name` và `View: ST_GrowthView`. Accepted chỉ nói Manager đã thực hiện một action hợp lệ, không nói lời giải đúng. Check sai vẫn Accepted=true với Reason=CHECK_NOT_YET; lệnh từ Widget cũ là Accepted=false với Reason=STALE_VIEW.


### 5.3. Chữ hiển thị và danh tính

Tạo hàm thuần `GetTokenLabel(Token)` bằng Switch Enum trả Text Hạt/Lá/Hoa/Quả; hàm `GetTokenShapeLabel` trả mô tả hình đơn giản, chẳng hạn chấm hạt, nét lá, cánh hoa, đường viền quả. Dùng FText/Text cho chữ người dùng, Enum cho luật, Name cho Reason.


## 6. Khởi tạo có thứ tự, không phụ thuộc BeginPlay của Actor khác

### 6.1. PC mở trải nghiệm đúng một lần

Manager không tự khởi tạo luật trong BeginPlay. Nó chỉ có default và chờ `InitializeSession`. Cách này tránh giả định Actor đặt trong level đã chạy BeginPlay trước PlayerController. PC có `bOpening`, `bOpen` và `bClosing`, đều false ban đầu, cùng ManagerRef/ViewRef.

Recipe BeginPlay của BP_GrowthPC:

1. Nếu không phải Local Controller, không mở UI; fixture chỉ nghiệm thu một người local.
2. Nếu bOpening hoặc bOpen hoặc bClosing, return. Set bOpening=true.
3. Lưu `SavedShowMouseCursor`; không giả sử giá trị ban đầu luôn false.
4. Get All Actors Of Class BP_GrowthManager **một lần tại setup**; Length phải đúng 1. Nếu sai, đi đường SetupFailure, không chọn Get(0) tùy tiện.
5. Lưu ManagerRef. Create Widget WBP_GrowthBoard, Owning Player=self; nếu invalid, đi SetupFailure.
6. Gọi InitializeView(self) trên ViewRef. Hàm này chỉ nhận OwnerPC đúng một lần; không phát action.
7. Gọi InitializeSession(self) trên Manager, lấy Result. Kết quả không thành công thì hiển thị view lỗi và không bOpen cho chơi.
8. Bind một custom event `OnOwnedManagerDestroyed` vào OnDestroyed của đúng ManagerRef; lưu rằng binding đã tạo.
9. Add to Viewport cho ViewRef. Set Show Mouse Cursor=true; Set Input Mode UI Only với PlayerController=self, Widget to Focus=BTN_Slot0, Mouse Lock=Do Not Lock và lựa chọn Flush Input phù hợp phiên bản.
10. Áp Result.View đầy đủ rồi đặt focus ban đầu vào BTN_Slot0 khi nút đã tồn tại trong viewport.
11. Set bOpening=false, bOpen=true. Không tạo Widget thứ hai để thay một thông báo lỗi.

Theo tài liệu Set Input Mode UI Only ở cuối bài, mode này chỉ cho UI xử lý input và có lưu ý về Input Events bind thông thường. Sản phẩm dùng Button OnClicked/focus UMG, không dựa vào InputAction của PC khi UI Only.

SetupFailure dọn phần setup chưa được nhận; nếu ViewRef hợp lệ thì Add to Viewport nếu chưa có, áp view lỗi, vô hiệu hóa lệnh chơi và chỉ cho Đóng; đặt cursor/UI Only và focus vào Đóng cho nhánh có view. Nếu Create Widget cũng thất bại, dùng Print String để ghi lỗi setup phục vụ người dựng, không đánh dấu trải nghiệm đã hoạt động. Khi bàn giao phải nêu rõ người chơi không nhận được bảng lỗi trong nhánh không thể tạo UI.

### 6.2. InitializeSession của Manager

Input là RequestPC typed reference; output ST_GrowthResult. Kiểm IsValid(RequestPC) và RequestPC là Local Controller. Nếu bInitializedOnce=true, trả ALREADY_INITIALIZED, không reset dãy. Không gọi InitializeSession để bắt đầu lại; Reset có đường riêng.

Khi nhận lần đầu, gán bInitializedOnce=true, OwnerPC=RequestPC, Epoch=1, Revision=1, ArrangementVersion=0, AcceptedCommandCount=0. ValidateConfiguration phải PASS trước khi copy Initial sang Current và cho State=Playing.

`ValidateConfiguration` kiểm:

- RuleRevision đúng revision fixture và HistoryCapacity=32.
- Target/Initial đều là hoán vị đúng bốn ID; không có ID lặp hoặc thiếu.
- Target bằng thứ tự mục 4.1 và Initial bằng bố trí nền đã công bố.
- Initial không bằng Target, để fixture thực sự có việc để thử.
- OwnerPC hợp lệ; Manager chưa Closed; các trường index/hint có default đúng.


PASS: Current=Initial bằng copy; Clear History; Selected=-1; HintLevel=0; HintText rỗng; ResetArmed=false; FeedbackCode=READY; FeedbackText nêu thao tác đầu. State=Playing. BuildSnapshot rồi return Accepted=true, Reason=READY.

FAIL: State=Error, FeedbackCode=CONFIG_ERROR, chữ “Bảng chưa sẵn sàng; cần sửa cấu hình.” Current có thể để rỗng; BuildSnapshot dành cho Error trả CurrentCopy rỗng để Widget vẽ bốn placeholder, không truy cập phần tử chưa có. Không thay Target bằng thứ tự mong muốn để che dữ liệu sai. Result này Accepted=false, nhưng là **fault setup đã công bố**, khác với lệnh bị từ chối không thay đổi dữ liệu khi đang chơi.

### 6.3. ValidatePermutation và ValidateLive

```text
ValidatePermutation(A) -> bValid
  nếu Length(A) != 4: false
  Required = [Seed, Leaf, Flower, Fruit]
  ForEach Token trong Required:
    Count = 0
    ForEach Item trong A:
      nếu Item == Token: Count += 1
    nếu Count != 1: false
  true
```

Trong Blueprint, dùng hai ForEachLoop, local Count được set 0 ở đầu **mỗi** vòng ngoài, rồi dùng ForEachLoopWithBreak hoặc một cờ bValid tích lũy. Đừng đặt Return true từ vòng trong đầu tiên. Sau kiểm đủ bốn Token mới cho true.

ValidateLive kiểm Current và từng Before trong History, HistoryLength≤Capacity, index, HintLevel, OwnerPC, trạng thái thuộc Playing/Completed. Nếu Completed thì Current phải bằng Target, Selected=-1, HintLevel=0 và HintText rỗng. Một current đúng trong Playing là hợp lệ vì chưa Check.

Nếu ValidateLive phát hiện nguồn đã bị sửa ngoài hợp đồng, gọi EnterError(LIVE_INVARIANT_FAILED), lưu mã và bản ghi chẩn đoán trước khi khóa. Không cố Undo để “sửa may” rồi tiếp tục như chưa có lỗi. Undo chỉ được phục hồi từ lịch sử hợp lệ khi các invariant nền vẫn đúng.

## 7. SubmitAction: một cửa nhận lệnh

### 7.1. Giao diện hàm và thứ tự guard

```text
SubmitAction(
  RequestPC,
  Action,
  Index,
  ExpectedEpoch,
  ExpectedRevision
) -> ST_GrowthResult

Guard theo thứ tự:
  OwnerPC hợp lệ và RequestPC == OwnerPC
  đã Initialize, State không Error/Closed/Uninitialized
  bBusy == false
  ExpectedEpoch == Epoch và ExpectedRevision == Revision
  ValidateLive PASS
  action thuộc Enum và điều kiện riêng PASS
Sau đó mới bắt đầu thay đổi
```

Reason lần lượt có thể là WRONG_OWNER, SESSION_NOT_READY, BUSY, STALE_VIEW, LIVE_INVARIANT_FAILED hoặc lý do action. Guard ownership không được thay bằng Cast thành công: caller đúng class chưa chứng minh đúng instance sở hữu phiên.

Rejection bình thường trả Accepted=false và BuildSnapshot hiện hành; **không** tăng Revision, không đẩy History, không hủy xác nhận Reset và không đổi FeedbackText về câu đố. PC đặt mô tả ở TXT_Transport, chẳng hạn “Yêu cầu dùng bản hiển thị cũ; bảng đã được làm mới.” Không tự gửi lại cùng ý định trên revision mới: người chơi quyết định bấm lại.

Riêng LIVE_INVARIANT_FAILED dẫn tới EnterError đã nói ở mục 6, vì dữ liệu nền không còn tin cậy. Tách cột Rejected và Faulted trong báo cáo để không suy rằng mọi Accepted=false đều bảo đảm không có thay đổi trạng thái phiên.

### 7.2. Điều kiện riêng của action

| Action | Điều kiện ngoài guard chung | Khi không đạt |
|---|---|---|
| Select | Playing, Index trong 0..3 | ACTION_NOT_ALLOWED / INDEX_OUT_OF_RANGE |
| SwapRight | Playing, SelectedIndex trong 0..2, HistoryLength<32 | NO_SELECTION / NO_RIGHT_SLOT / HISTORY_FULL |
| Check | Playing | ACTION_NOT_ALLOWED |
| Hint | Playing | ACTION_NOT_ALLOWED |
| Undo | Playing hoặc Completed, HistoryLength>0 | NOTHING_TO_UNDO / ACTION_NOT_ALLOWED |
| Reset | Playing hoặc Completed | ACTION_NOT_ALLOWED |
| CancelReset | Playing hoặc Completed và ResetArmed=true | RESET_NOT_ARMED |

Select dùng Index của request; các action còn lại yêu cầu Index=-1 để tránh hai nguồn chỉ số. Nếu caller gửi Index khác -1 cho SwapRight, trả UNEXPECTED_INDEX. SwapRight luôn dùng SelectedIndex đang nằm trong Manager tại revision đã khớp, không dùng index do Widget cũ đoán.

Kiểm đầy đủ điều kiện **trước** khi xóa ResetArmed. Ví dụ người chơi đang được hỏi xác nhận Reset nhưng thử đổi ở ô 4 không có ô phải: lệnh bị từ chối, dữ liệu và xác nhận giữ nguyên. Giao diện thường disable nút đó, song guard vẫn phải đúng khi gọi trực tiếp từ ca kiểm thử.

### 7.3. Ranh giới transaction

Sau guard, Set bBusy=true. Mọi action được nhận trừ Reset đều đặt ResetArmed=false; CancelReset cũng chỉ làm việc này và đổi feedback phù hợp. Các action Select/Check/Hint không sửa dãy; chỉ đường Swap/Undo/Reset có quyền đổi Current.

Trong phần bBusy=true **không** gọi Widget, dispatcher, Delay, animation, save, load level hoặc node latent. Chỉ tính trên dữ liệu local và gán biến. Điều này giữ cửa nhận lệnh không bị re-enter từ một listener bất ngờ. Một Blueprint Function thường không cho latent, nhưng đừng vì vậy đưa thao tác ngoài sang Custom Event rồi vẫn gọi giữa transaction.

Cuối đường được nhận:

1. Kiểm lại invariant sau thay đổi, bao gồm đúng tương quan Completed và Current.
2. Nếu sai, EnterError, ghi diagnostic, bBusy=false, trả fault; không xuất một snapshot thành công.
3. Nếu đúng, Revision+=1, AcceptedCommandCount+=1; với Reset, Epoch đã tăng và Revision được đặt 0 trước bước này.
4. BuildSnapshot vào biến local, Set bBusy=false.
5. Return Accepted=true, Reason đã chọn và view.
6. PC nhận return rồi mới ApplyView; không để Manager trực tiếp gọi UI ở giữa bước 1–4.

Ví dụ Select cùng ô đang chọn vẫn là một action được nhận: nó xác nhận lựa chọn, hủy pending Reset nếu có và tạo Revision mới, nhưng không tạo History. Đây là policy của bài; không gọi nó “idempotent không đổi revision”.


## 8. Đổi thẻ và hoàn tác có giới hạn rõ

### 8.1. Select và SwapRight

Select: SelectedIndex=Index, FeedbackCode=SELECTED. FeedbackText dùng số Index+1 và tên Current[Index]. Không đảo màu trên Widget trước khi lệnh được nhận. Hint được giữ vì dãy chưa đổi.

SwapRight thực hiện theo recipe sau; các guard đã bảo đảm index và capacity:

```text
i = SelectedIndex
BeforeCopy = Current
Record.Before = BeforeCopy
History.Add(Record)
LeftValue = Current[i]
RightValue = Current[i + 1]
Set Array Elem Current tại i = RightValue, Size to Fit = false
Set Array Elem Current tại i + 1 = LeftValue, Size to Fit = false
ArrangementVersion += 1
SelectedIndex = -1
HintLevel = 0
HintText = ""
FeedbackCode = SWAPPED
FeedbackText = "Đã đổi ô {i+1} với ô {i+2}; có thể hoàn tác."
State giữ Playing
```

Phải đọc cả LeftValue và RightValue vào local **trước** setter đầu. Nếu gán Current[i]=Current[i+1], rồi lấy Current[i] cho vị trí phải, ta nhân đôi một thẻ. Invariant sau transaction bắt được lỗi nhưng không thay việc nối graph đúng.

Push lịch sử trước đổi giúp Before đúng với bố trí người chơi vừa thấy. Không push Current sau khi swap vì Undo khi ấy sẽ khôi phục chính dãy đang có. Không tăng ArrangementVersion khi chỉ Select; version này mô tả bố trí, khác Revision công bố.

SwapRight không tự Check. Khi Current sau swap bằng Target, BuildSnapshot vẫn State=Playing, CanCheck=true và có thể thêm dòng gợi dẫn “Bạn có thể bấm Kiểm tra”; đừng dùng chữ “Đã hoàn tất” trước quyền xác nhận.

### 8.2. Undo

Undo lấy index cuối `HistoryLength-1` đã được guard. Copy History[Last].Before vào local Restored; kiểm nó hợp lệ trước khi gán. Vì ValidateLive đã kiểm mọi record, một record không hợp lệ ở đây phải dẫn Error thay vì tiếp tục pop.

```text
Current = Restored
History.RemoveIndex(Last)
ArrangementVersion += 1
SelectedIndex = -1
HintLevel = 0
HintText = ""
State = Playing
FeedbackCode = UNDONE
FeedbackText = "Đã hoàn tác một lần đổi; lựa chọn và gợi ý cũ đã xóa."
```

Nếu Undo từ Completed, trạng thái trở lại Playing. Không tự giữ huy hiệu hoàn thành chỉ vì nó từng xuất hiện. Trường hợp Undo tạo ra một dãy đúng cũng vẫn cần Check như mọi bố trí đúng trong Playing.

History không có Redo trong bài. Một Undo rồi một Swap tạo nhánh mới tự nhiên vì record cuối đã bị lấy khỏi stack. Không hứa “có thể tiến lại” khi không có stack Redo. Khi History rỗng, nút Undo bị disable, kèm dòng “Chưa có lần đổi để hoàn tác”; caller trực tiếp nhận NOTHING_TO_UNDO.

### 8.3. Khi lịch sử đầy

Sau 32 Swap đã nhận mà chưa Undo, lệnh Swap tiếp bị HISTORY_FULL trước thay đổi. Không xóa record cũ nhất để tiếp tục mà vẫn nói “mọi lần đổi có thể hoàn tác”. Thông báo transport cần chỉ hai đường: hoàn tác một bước để trống chỗ hoặc dùng Reset xác nhận để bắt đầu lượt mới.


## 9. Kiểm tra lời giải và tạo gợi ý không tự sửa dãy

### 9.1. Check

Tạo hàm thuần `CountMatches(Current,Target)`: local Count=0, loop i=0..3, nếu Current[i]==Target[i] thì Count+=1. Hai array đã qua invariant nên không truy cập ngoài miền. Chỉ Count=4 mới đúng; không so tổng Enum vì tổng mọi hoán vị đều giống nhau.

Nếu Count<4: giữ Playing và Current; FeedbackCode=CHECK_NOT_YET, FeedbackText=“Chưa hoàn tất: {Count}/4 ô đúng vị trí. Bạn có thể đổi tiếp, hoàn tác hoặc xin gợi ý.” Lần Check này Accepted=true, tăng Revision nhưng không History hay ArrangementVersion. Không tự thay thẻ sai, không giảm số lượt Undo.

Nếu Count=4: State=Completed, Selected=-1, HintLevel=0, HintText rỗng. FeedbackCode=COMPLETED; chữ “Đã xác nhận thứ tự. Bạn có thể hoàn tác hoặc bắt đầu lại để thử tiếp.” Tắt Select/Swap/Check/Hint theo snapshot. Không mở level khác, không trao vật phẩm, không ghi dữ liệu lâu dài: đó là ngoài phạm vi mẫu.

Đếm đúng vị trí là policy feedback của câu đố này, không phải phép đánh giá mức hiểu. Người chơi có thể tìm bằng thử tổ hợp; ảnh Completed chưa chứng minh họ đọc lời kể. Muốn biết cách họ hiểu, cần quan sát có phương pháp và câu hỏi ở mục 14.

### 9.2. Hint và FirstMismatch

Hint chỉ được nhận khi Playing. Set HintLevel=Min(HintLevel+1,3); tạo text từ **Current trong transaction hiện tại**. Hàm tạo hint không đổi Current, Selected hoặc History.

```text
FindFirstMismatch(A,T) -> Found, FirstIndex
  Found = false
  FirstIndex = -1
  For i = 0..3:
    nếu chưa Found và A[i] != T[i]:
      Found = true
      FirstIndex = i
  return
```

Không lấy “lần sai cuối” bằng cách liên tục ghi đè. Có thể dùng ForLoopWithBreak sau lần đầu. Nếu Found=false, HintText nhắc Kiểm tra, không tìm j. Nếu Found=true và HintLevel=1, nhắc luật chung; chưa cần tiết lộ tên thẻ ở vị trí sai.

Mức 2: i=FirstIndex; Need=Target[i]; HintText=“Từ trái sang phải, ô {i+1} là ô đầu chưa khớp. Theo lời kể, ô này cần thẻ {NeedLabel}.” Không chỉ nói “cần thẻ xanh”, cũng không gọi ô i bằng số zero-based.

Mức 3 cần chỉ một phép đổi hợp lệ:

```text
i = FirstMismatch
Need = Target[i]
j = chỉ số duy nhất trong Current có Current[j] == Need
yêu cầu j > i
Left = j - 1
HintText =
  "Chọn ô {Left+1}, rồi Đổi với bên phải để đưa {NeedLabel}
   tiến một ô về vị trí {i+1}. Đây là một bước, chưa tự hoàn tất."
```

Vì mọi vị trí trước i đã đúng và các ID duy nhất, Need không thể ở bên trái i. Nếu tìm không thấy hoặc j≤i, đó là vi phạm dữ liệu/thuật toán, không phải tình huống để bịa một gợi ý khác. EnterError(HINT_CONTRACT_FAILED) và giữ diagnostic.

Lập luận này chỉ đúng cho fixture hoán vị. Nếu sau này cho thẻ lặp, thẻ thừa hoặc slot trống, cần thiết kế lại cách tìm Need và tiêu chí hòa; không giữ nguyên giả thiết “j duy nhất”. Tên hàm FirstMismatch không bảo đảm dữ kiện luôn hợp lệ.

### 9.3. Không để gợi ý thành hành động ngầm

Hint mức 3 không gọi Select, Swap hay Check, không đổi selected border, không kéo thẻ bằng animation. Người chơi có thể chọn làm theo hoặc thử khác. Nếu thêm minh họa chuyển động, nó phải là lớp preview tách biệt và có nhãn, không sửa Current.


Để kiểm, chụp trước/sau Hint: Current, HistoryLength và ArrangementVersion phải không đổi; Revision tăng đúng một; HintLevel tăng hoặc giữ 3; ResetArmed=false. So sánh nhiều field sẽ bắt được “gợi ý vô tình đổi luôn thẻ” mà chỉ nhìn màn hình có thể bỏ qua.

## 10. Reset xác nhận và kết thúc phiên

### 10.1. Reset lần đầu chỉ mở một quyết định

Nếu action Reset được nhận và bResetArmed=false:

- Set bResetArmed=true.
- Giữ nguyên Current, History, Selected, HintLevel, HintText, State và ArrangementVersion.
- FeedbackCode=RESET_CONFIRM; FeedbackText nêu chưa xóa dữ liệu.
- BuildSnapshot tạo ConfirmText: “Bấm Bắt đầu lại thêm lần nữa để xóa bố trí và lịch sử của lượt này. Hủy để giữ nguyên.”
- Nút Reset đổi nhãn thành “Xác nhận bắt đầu lại”; CancelReset enabled.
- Revision tăng như một action UI hợp lệ.

Không đặt timer 3 giây để buộc người chơi đọc nhanh. ConfirmText giữ cho tới Reset xác nhận hoặc một action khác được nhận. Nút Hủy không được đặt ở vị trí thẻ vừa chọn hoặc chồng lên Reset khiến một lần bấm xuyên hai widget.

Nếu State=Completed, lời xác nhận nói rõ sẽ bỏ trạng thái hoàn thành của lượt hiện tại. Reset lần đầu không xóa huy hiệu và không chuyển Playing sớm; dữ liệu chưa thay đổi.

### 10.2. Reset xác nhận tạo lượt mới

Reset lần kế được nhận từ view mới có Epoch/Revision khớp và bResetArmed=true:

```text
Epoch += 1
Revision = 0
ArrangementVersion = 0
Current = Initial bằng copy
History.Clear
SelectedIndex = -1
HintLevel = 0
HintText = ""
bResetArmed = false
State = Playing
FeedbackCode = RESET_DONE
FeedbackText = "Đã bắt đầu lượt mới; bố trí và lịch sử cũ đã xóa."
FinishAccepted tăng Revision từ 0 lên 1
AcceptedCommandCount vẫn tính liên tục trong đời Manager
```

Không reset Epoch về 1 ở mỗi Reset, nếu không một yêu cầu rất cũ có thể trùng mã. Epoch là counter của Manager trong phiên đang sống; không hứa toàn cục duy nhất giữa lần chạy PIE khác nhau. Báo cáo còn cần Session/World label do người dựng ghi.

Không giữ snapshot cũ trong Widget rồi chỉ thay text bốn thẻ. ApplyView phải nhận Epoch mới, clear Selection/Hint/Confirm/Transport và cập nhật HistoryCount. Một request dùng Epoch cũ sau reset nhận STALE_VIEW trước khi chạm Current.

Reset không SaveGame, reload level, spawn Manager hay sửa asset. Nó chỉ tạo lượt dữ liệu mới trên bảng UI; đóng ứng dụng không khôi phục tiến trình.

### 10.3. CancelReset và hành động xen vào

CancelReset khi đang armed: set false; FeedbackCode=RESET_CANCELLED; “Đã giữ nguyên bố trí và lịch sử.” Không xóa hint hay selection. Check/Select/Hint/Undo được nhận cũng hủy pending reset theo policy chung, rồi phản hồi của chính action thay thông báo xác nhận.

Ví dụ Reset lần đầu → Hint → Reset. Hint đã hủy xác nhận; Reset sau đó là lần mở xác nhận mới, không được tự xóa dãy. Đây là ca quan trọng để tránh một ý định cũ còn hiệu lực âm thầm.

Một request bị STALE_VIEW không được hủy pending reset; người chơi chưa có action mới được nhận. PC refresh view và yêu cầu họ đọc trạng thái hiện tại. Hủy pending bởi mọi click chuột, kể cả click nền hoặc click bị reject, sẽ tạo policy khác và khó quan sát hơn.

### 10.4. Đóng và EndPlay

BTN_Close gọi `OwnerPC.RequestClose(ViewInstance)`, không đi qua SubmitAction và không đổi dãy rồi lưu. PC kiểm ViewInstance==ViewRef, bClosing=false, đặt bClosing=true và bOpen=false **trước** khi gọi Manager.CloseSession(self).

CloseSession nếu đã Closed thì trả ALREADY_CLOSED không làm lại; nếu chưa, xác minh RequestPC==OwnerPC trước mọi thay đổi. Lần đầu: State=Closed, Epoch+=1, Revision=1, bResetArmed=false, bBusy=false; in diagnostic cuối có Current/HistoryCount nếu vẫn hợp lệ; clear OwnerPC sau log. Không cần hủy timer vì sản phẩm không tạo timer.

PC unbind đúng event OnOwnedManagerDestroyed của mình nếu binding còn sống; không Unbind All Events làm mất listener của hệ khác. Set ViewRef.OwnerPC=None hoặc gọi ShutdownView để từ chối action; Remove from Parent; clear ViewRef/ManagerRef. Khôi phục SavedShowMouseCursor và Set Input Mode Game Only cho fixture đứng riêng. Kết thúc bằng bClosing=true để phiên này không tự mở lại ngoài ý định.

Manager bị Destroy giữa phiên: OnOwnedManagerDestroyed trên PC đặt transport lỗi và gọi đường đóng có cờ ManagerUnavailable, không gọi CloseSession trên object invalid. PC EndPlay luôn chạy cleanup idempotent; nếu level teardown đã làm ref invalid thì bỏ qua lời gọi, không tự tìm Manager thay thế. Manager EndPlay cũng set Closed và clear OwnerPC, không cố gọi Widget khi world đang dỡ.

Đường Game Only là giả định của level kiểm thử độc lập. Khi nhúng bảng vào game có menu khác, phải dùng cơ chế quản lý input của game để trả lại đúng chủ trước đó, không mù quáng đặt Game Only. Không gọi đó là “khôi phục input hoàn chỉnh” khi mới lưu một bool cursor.

## 11. BuildSnapshot và nối UI không có hai nguồn dữ liệu

### 11.1. Tính snapshot từ cùng trạng thái

BuildSnapshot là hàm thuần về mặt trình bày: không Push/Pop, không tăng counter, không reset hint. Tạo local V; copy các số phiên và dữ liệu; tất cả Can* false ban đầu. Với State Error/Closed/Uninitialized, bốn nhãn slot là placeholder và các nút chơi false; View vẫn có mã trạng thái để giải thích.

Với Playing:

- CanSelect=true, CanCheck=true, CanHint=true, CanReset=true.
- CanSwap = SelectedIndex trong 0..2 và HistoryLength<Capacity.
- CanUndo = HistoryLength>0.
- CanCancelReset = bResetArmed.

Với Completed: chỉ CanUndo theo History, CanReset=true, CanCancelReset theo armed; các action còn lại false. Nút Đóng thuộc quyền PC, không phụ thuộc Can* để người dùng luôn rời bảng lỗi được.

Feedback về không có lựa chọn hoặc ô phải: khi Selected=-1, TXT_Selection nói “Chọn một ô trước khi đổi.” Khi Selected=3, nói “Ô 4 không có ô bên phải; hãy chọn ô 1–3.” Dù CanSwap=false, lý do vẫn nhìn thấy mà không phải hover.

HistoryText là “Có {N} lần đổi có thể hoàn tác, tối đa 32.” Không dùng AcceptedCommandCount làm N vì Select/Check/Hint cũng là command. Mức Hint hiển thị riêng, ví dụ “Gợi ý 2/3 — không tự đổi thẻ”, không ám chỉ người chơi đã dùng hai lượt đổi.

### 11.2. ApplyView không đọc ngược từ text

Trong WBP_GrowthBoard có biến `Displayed: ST_GrowthView` và `bViewReady`. Hàm ApplyView(V):

1. Set bViewReady=false trong lúc áp; không gọi OnClicked giả để cập nhật border.
2. Gán Displayed=V.
3. Nếu V.CurrentCopy có bốn ID hợp lệ, gán cả bốn label từ GetTokenLabel; nếu view terminal/invalid, gán bốn placeholder.
4. Gán SelectionText, FeedbackText, HintText, HistoryText, ConfirmText và các nhãn nút.
5. Set Is Enabled cho từng Button đúng Can*; CancelReset có thể giữ chỗ nhưng disabled khi không cần.
6. Cập nhật marker “đã chọn” bằng V.SelectedIndex; không dùng HasKeyboardFocus thay lựa chọn.
7. Gán accessible description theo dữ liệu đã công bố.
8. Set bViewReady=true nếu OwnerPC hợp lệ và view không đóng; lưu debug Epoch/Revision.

Không dùng binding mỗi frame để liên tục hỏi Current từ Manager trong khi vài TextBlock lại được set thủ công. Cách trộn hai đường tạo view chứa field từ revision khác nhau và khó ghi evidence.

Hàm gửi chung trong Widget `SendButtonAction(Action,Index)` kiểm bViewReady và IsValid(OwnerPC), rồi gọi `OwnerPC.RouteAction(self,Action,Index,Displayed.Epoch,Displayed.Revision)`. Các OnClicked của bốn thẻ chỉ truyền Select với hằng 0..3; Swap/Check/Hint/Undo/Reset/Cancel truyền -1.

PC RouteAction kiểm bOpen, !bClosing, CallerWidget==ViewRef và ManagerRef hợp lệ. Gọi SubmitAction rồi ApplyView(Result.View). Accepted=false thì set TXT_Transport theo Reason sau ApplyView; Accepted=true clear transport cũ. PC không viết lại FeedbackText của Manager để “dịch” lỗi lệnh thành lời giải sai.

### 11.3. Focus không phải lựa chọn thẻ

Thiết lập Button focusable và đường navigation có thể dự đoán. Ví dụ các nút thẻ thành hàng trái–phải; đi xuống tới hàng action; Tab/Shift+Tab đi qua một thứ tự được kiểm trên build đích. Không coi việc Preview Designer hiện khung focus là bằng chứng bàn phím runtime hoạt động.

Khi focus vào ô 2, chỉ có focus ring; Current và SelectedIndex chưa đổi. Kích hoạt Button bằng cơ chế Accept của UI mới gửi Select. Chuột có thể chọn ô khác trong khi focus còn ở một nút action; hai khái niệm được thể hiện bằng hai dấu hiệu khác nhau.

Không ép focus về ô 1 sau mọi snapshot vì người chơi đang dùng Undo/Hint sẽ bị kéo khỏi nút. Sau action thông thường, giữ focus nếu nút đó vẫn enabled. Nếu Check thành công làm nút đang focus bị disabled, PC yêu cầu View chuyển focus sang Undo nếu có, nếu không sang Reset. Sau Reset xác nhận, đưa về Slot0; sau CancelReset, đưa về Reset. Các chính sách ấy cần test bằng cả mouse lẫn keyboard.

API UWidget ở phần tham khảo liệt kê focus, enable và navigation. Dùng hàm trên Widget instance đúng owning user; không nhầm hàm focus trả EventReply của WidgetBlueprintLibrary với hàm trên UWidget.

Không bắt Enter trong OnKeyDown rồi gửi thêm khi Button đã OnClicked. Một ý định chỉ có một đường forward; kiểm bằng số command, không chỉ nhìn dãy.

## 12. Lần theo một lượt bằng dữ liệu

Bảng dưới là tính tay từ Initial, không phải kết quả chạy. “Chọn ô” dùng số hiển thị; mỗi lần chọn và mỗi lần đổi là hai action riêng.

| Bước đổi | Chọn ô rồi SwapRight | Dãy sau đổi | Số vị trí khớp |
|---|---|---|---|
| Nền | Chưa đổi | Hoa, Quả, Hạt, Lá | 0 |
| 1 | Ô 2 | Hoa, Hạt, Quả, Lá | 0 |
| 2 | Ô 1 | Hạt, Hoa, Quả, Lá | 1 |
| 3 | Ô 3 | Hạt, Hoa, Lá, Quả | 2 |
| 4 | Ô 2 | Hạt, Lá, Hoa, Quả | 4 |

Sau bước 4, HistoryCount=4 và State vẫn Playing. Check mới tạo Completed. Undo sau đó phục hồi dãy của bước 3, HistoryCount=3, State=Playing. Không đưa dãy bước 4 vào record Undo của chính bước 4.

Tại dãy sau bước 2, FirstMismatch là index 1, Need=Leaf ở index 3. Gợi ý mức 3 phải nói chọn **ô 3** rồi đổi với ô 4, không nói đổi ô 2 với ô 4 vì đó không phải phép đổi kề được hỗ trợ. Sau bước ấy hint bị xóa; muốn gợi ý tiếp cần yêu cầu lại cho bố trí mới.

## 13. Ma trận nghiệm thu kỹ thuật

Mỗi hàng độc lập từ phiên mới trừ khi ghi rõ chuỗi. Các request giả chỉ kiểm guard, không thay bằng chứng input/focus runtime. Ghi EngineVersion, build, map/RuleRevision, SessionLabel, Epoch/Revision, action, Current trước/sau, HistoryCount, Reason và view.

| Mã | Thiết lập / thao tác | Expected cần kiểm |
|---|---|---|
| P01 | Mở level nền | Một Manager, một view; Initial, Playing, History=0 |
| P02 | Chọn ô 2 rồi Swap | Dãy bước 1; một Before; selection/hint clear |
| P03 | Swap khi chưa chọn, gọi trực tiếp | NO_SELECTION, mọi dữ liệu giữ nguyên |
| P04 | Chọn ô 4 rồi yêu cầu Swap | NO_RIGHT_SLOT; không push History |
| P05 | Check từ Initial | Accepted, CHECK_NOT_YET, 0/4; không đổi dãy |
| P06 | Thực hiện bốn đổi mục 12 rồi Check | Completed chỉ sau Check, History=4 |
| P07 | Undo sau P06 | Trở về bước 3, Playing, History=3 |
| P08 | Hint ba lần từ cùng dãy | Mức 1→2→3; Current/History không đổi |
| P09 | Swap sau Hint | ArrangementVersion tăng, hint clear |
| P10 | Reset một lần rồi Cancel | Dãy/lịch sử giữ; chỉ xác nhận bị hủy |
| P11 | Reset một lần rồi Hint rồi Reset | Reset cuối chỉ mở xác nhận mới |
| P12 | Reset hai lần hợp lệ | Epoch mới, Revision=1, Initial, History=0 |
| P13 | Gửi request giữ mã trước P12 | STALE_VIEW; không tác động lượt mới |
| P14 | 32 Swap bằng lặp Select ô 1 rồi Swap | Record=32; Swap kế HISTORY_FULL; Undo còn dùng được |
| P15 | Source Initial có ID lặp, phiên riêng | CONFIG_ERROR; không mở quyền chơi |
| P16 | Giả caller Widget hoặc PC khác | Sai owner bị từ chối, không sửa bảng |
| P17 | Destroy Manager khi bảng mở | Đường ManagerUnavailable, đóng/khóa UI đúng owner |
| P18 | Dùng bàn phím từ mở tới Undo/Reset | Focus thấy được, không gửi đôi, không mắc nút disabled |

Tất cả hàng runtime là **NOT RUN** tới khi thực sự triển khai và thu bằng chứng. PASS của P02 không bù P13 thiếu. Ghi FAIL khi quan sát trái tiêu chí; INCONCLUSIVE khi dữ liệu không xác định được điều cần hỏi. Compile thành công chỉ xác nhận một cổng kỹ thuật, không xác nhận thông báo dễ hiểu.

Nếu P14 được tạo bằng gọi SubmitAction từ công cụ kiểm thử, ghi rõ phương thức. Nó không chứng minh người chơi đã làm được 32 lần bằng bàn phím. Khi thử đổi cấu hình P15, phục hồi asset/revision nền trước hàng kế tiếp.

## 14. Quan sát người chơi mà không tự suy mức hiểu

Kiểm kỹ thuật xong mới mời người thử cho phiên quan sát. Nói mục tiêu và xin phép trước khi ghi chú; bài không yêu cầu thu âm, quay màn hình hay thu dữ liệu cá nhân. Có thể chỉ dùng bảng quan sát thủ công ẩn danh.

Đặt ba câu hỏi: họ có biết mình đang chọn hay đang đổi không; có phân biệt chưa đúng với lệnh chưa nhận không; có tìm được Undo/Reset và hiểu điều gì sẽ mất không? Không hướng dẫn đáp án ngay khi họ dừng vài giây. Nếu cần trợ giúp để tiếp tục, ghi loại trợ giúp đã cung cấp, không tính lượt ấy như hoàn toàn tự thực hiện.

Giữ riêng lỗi graph, sự cố thiết bị và vấn đề thiết kế. “Không thấy focus vì nút bị vô hiệu sai” khác “không hiểu đổi kề”. Số Hint không tự chứng minh câu đố quá khó; hỏi họ dùng mức ấy để hiểu luật, tìm thao tác hay xác nhận suy luận. Không công bố kết quả playtest cho tới khi có phiên thật.

## 15. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân và hệ quả có thể có | Cách sửa |
|---|---|---|
| Hai ô thành cùng một thẻ | Đọc lại sau setter đầu làm mất ID, phá hoán vị và khiến Hint không còn có Need duy nhất | Lưu hai local trước setter; kiểm permutation trước công bố, giữ fault thay vì vẽ thẻ bù |
| Undo không đổi gì | Lưu After thay Before nên phục hồi chính hiện tại, làm mất lời hứa quay lại bước trước | Copy Current trước Swap; đối chiếu P02→Undo bằng dãy và HistoryCount, không chỉ thông báo UNDONE |
| Check nhiều lần làm hết Undo | Ghi mọi command vào History khiến thao tác đánh giá chiếm capacity dù không đổi dãy | Chỉ Swap push; giữ command count riêng và thử Check/Hint xen giữa hai lần đổi |
| Hint chỉ cặp không kề | Dùng i và j thay j-1 và j nên đề xuất thao tác UI không hỗ trợ | Tính từ FirstMismatch trên hoán vị hợp lệ; kiểm ví dụ mục 12 bằng cả index và số ô |
| Dãy đúng nhưng huy hiệu gây nhầm | Badge bị sửa ngoài State hoặc hướng dẫn thiếu quyền Check khiến người chơi hiểu sai điều đã xác nhận | Badge theo State; nhắc Kiểm tra ở Playing và kiểm P06 không Completed trước Check |
| Reset sau Hint xóa bất ngờ | Pending không bị hủy khi Hint được nhận, giữ một ý định xóa cũ qua thao tác khác | Hủy ở action được nhận; kiểm P11, giữ riêng trường hợp STALE_VIEW bị từ chối |
| Text đã reset nhưng lệnh cũ còn hiệu lực | Chỉ xóa label, không cập nhật Epoch/snapshot nên request của lượt trước có thể bị hiểu như hiện tại | Áp đủ snapshot rồi thử P13; không tự gửi lại ý định cũ khi đã refresh |
| Bàn phím gửi hai lệnh | OnKeyDown và OnClicked cùng forward, làm một kích hoạt tăng Revision hoặc HintLevel hai lần | Giữ một đường Button; log số command mỗi kích hoạt và đối chiếu mouse/keyboard riêng |
| Hoàn thành làm mất đường focus | Nút đang focus bị disable nhưng không chọn đích hợp lệ, chặn người dùng bàn phím khỏi đường phục hồi | Sau ApplyView chuyển tới Undo/Reset còn enabled; kiểm P18 sau Completed và Reset |
| Dấu tiếng Việt hoặc nhãn bị cắt | Font/layout không được kiểm ở scale đích, có thể che mất tên thẻ hoặc phần phân biệt Undo/Reset | Kiểm glyph, wrap, focus và scaling trên build đích; giữ ghi chú lỗi thay ảnh Designer làm bằng chứng |

Mỗi hàng là hướng khoanh vùng, không phải chẩn đoán chắc chắn từ một ảnh. Giữ revision và chỉ sửa một biến trước khi chạy lại ca liên quan.

## 16. Bài thực hành

Mỗi đề dùng dữ kiện riêng, không cộng dồn thay đổi. Bài 1–2 đọc dữ liệu và quy tắc; bài 3–4 xét biên/bằng chứng; bài 5 thiết kế một thay đổi hợp đồng. Nộp bảng trước/sau và lý do; không cần sửa source để giải.

1. Từ Initial, chọn ô 2 rồi Swap, sau đó Undo. Viết Current và HistoryCount tại ba mốc. Chỉ rõ selection/hint sau Undo.
2. Current là Hạt, Hoa, Quả, Lá. Tính gợi ý mức 2 và 3; nêu chỉ số dữ liệu và số ô hiển thị. Hint có được sửa Current không?
3. Người chơi Reset lần đầu, bấm một request STALE_VIEW, rồi bấm Reset từ view đã refresh. Reset cuối xác nhận hay mở mới? So với trường hợp action xen vào là Hint được nhận.
4. Một video chỉ cho thấy dãy đúng và huy hiệu hoàn tất. Hãy liệt kê tối thiểu bốn bằng chứng còn thiếu để nghiệm thu phục hồi và đường bàn phím.
5. Nhóm muốn xóa record cũ nhất khi đủ 32 để người chơi đổi tiếp. Nêu hợp đồng nào đổi, thông báo nào phải sửa và ít nhất hai ca bổ sung; không coi đó là tối ưu không ảnh hưởng thiết kế. Nộp bảng “cam kết cũ → cam kết mới → bằng chứng nghiệm thu”, cùng một quyết định chấp nhận hoặc hoãn và lý do liên quan tới quyền phục hồi.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Nền Hoa, Quả, Hạt, Lá /0; sau đổi Hoa, Hạt, Quả, Lá /1; Undo về nền /0. Selected=-1, HintLevel=0, HintText rỗng. Chọn không tạo record nên Undo không trở về một trạng thái chọn.
2. FirstMismatch=1, Need=Leaf tại j=3. Mức 2 nói ô 2 cần Lá; mức 3 chọn ô 3 rồi đổi với ô 4. Current không đổi; chỉ Hint/Feedback/Revision của view thay theo action.
3. Request stale không được nhận nên không hủy ResetArmed; Reset cuối xác nhận. Hint được nhận thì hủy pending, vì vậy Reset sau Hint chỉ mở xác nhận. Cần xem Reason chứ không chỉ đếm click.
4. Cần lịch sử trước/sau Undo, Epoch và dữ liệu sau Reset, kết quả request cũ, focus/navigation và số command mỗi kích hoạt, cùng phiên bản/build/revision. Video dãy đúng không đủ cho các kết luận ấy.
5. Undo trở thành lịch sử cửa sổ gần nhất, không còn toàn bộ lượt. Cần nói rõ bước cũ đã không thể lấy lại, sửa HistoryText/hướng dẫn và định nghĩa count. Kiểm Swap thứ 33 rồi Undo hết cửa sổ; kiểm Reset/Completed sau khi đã cắt record. Ví dụ bảng quyết định: “không loại Before âm thầm → giữ tối đa 32 Before gần nhất → báo rõ khi mất bước cũ”; “Swap đầy bị từ chối → Swap đầy vẫn nhận sau khi bỏ record đầu → đối chiếu thứ tự 32 record còn lại”; “Reset xóa cả lượt → vẫn xóa lượt và cửa sổ → Epoch mới/History rỗng”. Có thể hoãn tới khi thông báo và ca kiểm được cập nhật, vì việc đổi container không tự làm người chơi hiểu giới hạn mới. Chấp nhận cũng phải có chính sách công khai và bằng chứng từng ca, không chỉ giảm được lỗi HISTORY_FULL.

</details>

## 17. Câu hỏi tự kiểm tra

1. Vì sao Accepted=true không đồng nghĩa lời giải đúng?
2. Revision khác ArrangementVersion ở điểm nào?
3. Vì sao gợi ý mức 3 luôn tìm được Need ở bên phải FirstMismatch trong fixture hợp lệ?
4. Widget disabled có thay được guard Manager không?
5. Undo từ Completed phải xử lý trạng thái và gợi ý thế nào?
6. Có thể gọi sản phẩm đã hỗ trợ screen reader chỉ vì đã đặt Accessible Text không?

<details>
<summary>Tự đối chiếu và giải thích</summary>

1. Accepted mô tả xử lý action. Check chưa đúng, Select hoặc Hint đều có thể được nhận mà chưa Completed.
2. Revision tăng với mọi action được nhận; ArrangementVersion chỉ tăng khi đổi/Undo bố trí, được đặt lại trong Epoch mới. Hint hoặc Select vẫn tạo view mới dù dãy giữ nguyên, nên dùng ArrangementVersion để nhận request sẽ bỏ lọt view đã cũ.
3. Các ô trước i đã khớp và mỗi ID chỉ có một bản. Need không thể nằm trước i hoặc tại i đang sai; vì vậy j>i. Bỏ tính duy nhất thì lập luận không còn đủ.
4. Không. Caller khác hoặc view cũ vẫn có thể gửi; Manager kiểm quyền, phiên, invariant và action trước sửa.
5. Phục hồi Before cuối, pop History, Playing, clear selection/hint; không giữ huy hiệu thành công cũ.
6. Không. Cần cấu hình và kiểm trên hệ đích với công nghệ hỗ trợ thật; tài liệu UE 5.6 còn ghi tính năng Experimental. Text metadata không chứng minh thứ tự đọc/focus hay thông báo động đã phù hợp.

</details>

## 18. Checklist nghiệm thu / rà soát

- [ ] Luật và hướng trái–phải được đọc mà không cần đoán màu.
- [ ] Bốn ID duy nhất, Initial/Target đúng revision.
- [ ] Manager là nguồn quyết định duy nhất.
- [ ] Current/History không bị sửa trong Widget.
- [ ] Swap lưu Before, Undo chỉ lấy lần đổi gần nhất.
- [ ] Check không tự sửa dãy; Completed chỉ sau xác nhận đúng.
- [ ] Ba mức Hint không thực hiện thao tác thay người chơi.
- [ ] Hint cũ bị xóa sau thay đổi bố trí.
- [ ] Reset lần đầu không xóa dữ liệu; hủy/xác nhận theo policy.
- [ ] Epoch cũ không tác động lượt mới.
- [ ] Đường focus, nhãn, font và scale được kiểm riêng.
- [ ] Mọi ca chưa chạy giữ NOT RUN, không dùng oracle làm log.
- [ ] Mỗi cổng bàn giao nối được RuleRevision, phiên, request và snapshot; thiếu bằng chứng không đổi thành số 0.
- [ ] Đối chiếu ResetArmed trước/sau request stale và action được nhận; không suy policy từ số click.

## 19. Tài liệu tham khảo

- [UMG UI Designer Quick Start, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/umg-ui-designer-quick-start-guide-in-unreal-engine?application_version=5.6): dựng Widget, tạo instance và đưa vào viewport; bài dùng nội dung bảo tàng riêng.
- [Blueprint Communication Usage, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-communication-usage-in-unreal-engine?application_version=5.6): đối chiếu reference trực tiếp, dispatcher và interface.
- [Gameplay Framework Quick Reference, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-framework-quick-reference-in-unreal-engine?application_version=5.6): phân biệt Pawn, PlayerController và các lớp luật.
- [Set Input Mode UI Only, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Input/SetInputModeUIOnly?application_version=5.6): mode UI và lưu ý về input events.
- [UWidget, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/UMG/Components/UWidget?application_version=5.5): focus, enable, navigation và metadata accessibility.
- [Supporting Screen Readers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/supporting-screen-readers-in-unreal-engine?application_version=5.6): cấu hình, phạm vi hỗ trợ và cảnh báo Experimental.

Đối chiếu tên node/pin với engine đang dùng trước khi dựng. Các tài liệu xác nhận API và khái niệm, không xác nhận graph, khả năng tiếp cận hay kết quả chạy của sản phẩm mẫu này.
