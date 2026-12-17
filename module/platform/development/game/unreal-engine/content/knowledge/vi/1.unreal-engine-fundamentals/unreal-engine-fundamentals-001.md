# Vai trò của Unreal Engine và quy trình từ ý tưởng đến bản chơi độc lập

> **Trọng tâm bài học:** nối ý tưởng có giới hạn với một vòng chơi quan sát được, rồi kiểm chứng chính đầu ra đóng gói được bàn giao. **Nguyên tắc cốt lõi:** mỗi mốc phải có bằng chứng riêng; chạy trong Editor, packaging thành công và chơi được trên máy đích không phải cùng một kết luận.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt engine, công cụ biên tập, project nguồn và bản game đã đóng gói.
- Giải thích vai trò của Blueprint, C++, Actor, Component và Gameplay Framework trong một sản phẩm.
- Chia một ý tưởng thành các mốc có đầu ra và điều kiện kiểm tra rõ ràng.
- Tạo kế hoạch thực hiện một vòng chơi nhỏ, rồi kiểm tra nó trong Editor và trong bản đóng gói.
- Nhận diện những việc packaging không thể thay thế, như kiểm thử trải nghiệm và kiểm tra trên máy đích.

## 1. Bối cảnh và phạm vi

Unreal Engine không biến một ý tưởng thành trò chơi chỉ bằng thao tác xuất file. Nó cung cấp môi trường để nhóm phát triển **xây dựng, chạy, kiểm tra và đóng gói một trải nghiệm tương tác**. Người làm game vẫn phải quyết định người chơi làm gì, luật nào có hiệu lực, dữ liệu nằm ở đâu và bằng chứng nào cho thấy sản phẩm hoạt động.

Bài học này dùng một trò chơi khám phá rất nhỏ: người chơi điều khiển nhân vật đi từ điểm xuất phát đến vùng đích trong một sân tập. Ví dụ cố ý đơn giản để làm rõ toàn bộ đường đi từ ý tưởng đến bản chơi chạy ngoài Unreal Editor, thay vì dành phần lớn thời gian cho đồ họa.

Ví dụ hướng đến **Unreal Engine 5, một người chơi, bàn phím và chuột, Windows desktop**. Dùng một phiên bản engine đã cài đặt ổn định và ghi lại số phiên bản thực tế. Tên template, vị trí nút và tên asset có thể khác giữa các phiên bản; không suy rằng mọi giao diện đều giống ảnh của một hướng dẫn khác phiên bản. Bài này không yêu cầu mạng nhiều người chơi, cửa hàng phát hành hoặc một hệ thống C++ mới.

## 2. Unreal Engine nằm ở đâu trong sản phẩm?

### 2.1. Bốn khái niệm dễ nhầm

| Khái niệm | Trả lời câu hỏi nào? | Trong ví dụ sân tập |
|---|---|---|
| Engine | Những hệ thống nền nào làm cho game có thể chạy? | Hiển thị khung hình, xử lý đầu vào, va chạm và thực thi logic |
| Unreal Editor | Nhóm dùng công cụ nào để tạo và chỉnh nội dung? | Đặt mặt sàn, chỉnh Blueprint, tạo giao diện và chọn cấu hình đóng gói |
| Project nguồn | Cần những đầu vào nào để tiếp tục phát triển? | Màn chơi, Blueprint, material, cấu hình và mã nguồn nếu có |
| Bản game đóng gói | Người kiểm thử hoặc người chơi nhận gì để chạy? | Chương trình và các tệp dữ liệu runtime dành cho nền tảng đích |

Đừng gửi riêng file mô tả project và cho rằng người nhận đã có một game độc lập. Ngược lại, cũng đừng coi một thư mục build là bản sao đầy đủ của công việc biên tập để tiếp tục sửa sản phẩm.

Một project có thể mở thành công trong Editor nhưng chưa có vòng chơi rõ ràng. Một build có thể khởi động thành công nhưng vẫn mở sai màn. Vì vậy, “engine chạy được”, “project mở được” và “người chơi hoàn thành được nhiệm vụ” là ba bằng chứng khác nhau.

### 2.2. Engine cung cấp nền, nhóm phát triển tạo trải nghiệm

Với sân tập, có thể phân công như sau:

- **Thiết kế trò chơi:** xác định người chơi phải đến đâu, họ hiểu mục tiêu bằng cách nào và khi nào được coi là hoàn thành.
- **Thiết kế màn:** bố trí đường đi, điểm xuất phát, khoảng trống và vùng đích dễ nhận biết.
- **Lập trình gameplay:** xử lý điều kiện vào đích và không phát tín hiệu hoàn thành nhiều lần.
- **Mỹ thuật và âm thanh:** làm mục tiêu dễ phân biệt, bổ sung phản hồi phù hợp sau khi luật chơi đã hoạt động.
- **Kiểm thử:** kiểm tra cả trường hợp đi đúng và các trường hợp có thể làm luật hoạt động sai.
- **Quản lý bản build:** ghi nhận phiên bản, cấu hình, nền tảng, nội dung được giao và lỗi còn biết.

Một người có thể đảm nhiệm tất cả vai trò trên. Điều quan trọng là không bỏ qua trách nhiệm chỉ vì dự án chưa có một nhóm lớn.

### 2.3. Blueprint và C++ là hai cách phối hợp, không phải hai phe

Blueprint biểu diễn logic bằng đồ thị node; C++ cho phép viết hệ thống bằng mã nguồn. Có thể dùng từng cách hoặc kết hợp: chẳng hạn xây API nền bằng C++ rồi để Blueprint tùy biến hành vi. Epic không đặt ra một tỷ lệ phối hợp đúng cho mọi dự án; lựa chọn phụ thuộc yêu cầu và nhóm làm việc. [Coding in UE: Blueprint vs. C++](https://dev.epicgames.com/documentation/unreal-engine/coding-in-unreal-engine-blueprint-vs-cplusplus?lang=en-US)

Trong ví dụ này, Blueprint phù hợp vì luật chơi ngắn, cần quan sát luồng sự kiện và thay đổi nhanh. Đây là lựa chọn cho **bài toán cụ thể**, không phải kết luận rằng Blueprint luôn đủ cho mọi dự án. Cũng không cần chuyển sang C++ chỉ để làm dự án “chuyên nghiệp” hơn. Khi có vấn đề hiệu năng, cần số đo và vị trí gây tốn thời gian trước khi chọn cách sửa.

## 3. Từ đồ vật trong màn đến luật chơi

Để tránh coi game như một tập mô hình 3D, hãy tách ba tầng trách nhiệm:

1. **Không gian và đối tượng:** mặt sàn, vùng đích và nhân vật xuất hiện ở đâu.
2. **Hành vi:** chuyện gì xảy ra khi nhân vật bước vào vùng đích.
3. **Trạng thái và phản hồi:** vòng chơi đang diễn ra hay đã hoàn thành, người chơi biết điều đó bằng tín hiệu nào.

Trong Unreal, Actor là một đối tượng có thể hiện diện trong thế giới; Component giúp ghép các phần chức năng của đối tượng. Một Actor vùng đích có thể gồm hình khối nhìn thấy được và một thành phần va chạm chỉ dùng để phát hiện người bước vào. Nhân vật có hình dạng hiển thị, bộ phận va chạm và hành vi di chuyển; chúng không đồng nghĩa với một file mesh duy nhất.

Gameplay Framework giúp tổ chức vai trò thay vì dồn tất cả logic vào một chỗ:

| Thành phần | Cách hiểu ban đầu | Quyết định trong sân tập |
|---|---|---|
| Pawn/Character | Đại diện có thể được điều khiển trong thế giới; Character là một dạng Pawn phục vụ nhân vật có sẵn khả năng di chuyển | Dùng Character của template |
| PlayerController | Đại diện ý định điều khiển của người chơi, điều khiển Pawn | Giữ cấu hình điều khiển có sẵn để không mở rộng phạm vi |
| GameMode | Định nghĩa luật và cách thiết lập phiên chơi | Dùng GameMode phù hợp của template cho bản một người chơi |
| Actor vùng đích | Đối tượng riêng của bài toán | Nhận overlap, xác nhận đúng nhân vật, phát phản hồi hoàn thành |
| Widget | Phần giao diện hiển thị cho người chơi | Cho biết đã tới đích bằng thông báo rõ ràng |

Các vai trò Pawn, Controller và GameMode được giải thích trong [Gameplay Framework Quick Reference](https://dev.epicgames.com/documentation/unreal-engine/gameplay-framework-quick-reference-in-unreal-engine?lang=en-US). Ví dụ trên chỉ là cách chia việc tối thiểu cho một màn đơn; không phải kiến trúc để sao chép nguyên trạng sang game nhiều người chơi.

**Điểm cần nhớ:** có mô hình nhân vật không đồng nghĩa với có nhân vật điều khiển được; có hình ảnh đích không đồng nghĩa với có điều kiện hoàn thành.

## 4. Quy trình phát triển là một vòng lặp có cổng kiểm tra

Không nên hiểu quy trình như chuỗi “làm xong tất cả nội dung rồi mới chạy thử”. Một rủi ro kỹ thuật phát hiện muộn có thể buộc sửa lại nhiều nội dung đã làm đẹp.

| Mốc | Câu hỏi cần trả lời | Đầu ra cụ thể | Điều kiện chuyển tiếp |
|---|---|---|---|
| Ý tưởng có giới hạn | Người chơi làm việc gì trong phiên ngắn? | Một đoạn mô tả và danh sách việc chưa làm | Có thể diễn đạt mục tiêu bằng một câu |
| Prototype | Hành động cốt lõi có hoạt động không? | Sân tập bằng hình khối và luật tới đích | Người khác tự chơi được mà không cần mở graph |
| Vòng chơi hoàn chỉnh nhỏ | Người chơi bắt đầu, hành động và nhận kết quả thế nào? | Điểm xuất phát, đường đi, đích và phản hồi | Chơi từ đầu đến cuối được |
| Bản đóng gói sớm | Trải nghiệm có chạy ngoài Editor không? | Một build Development cho nền tảng đã chọn | Mở đúng màn và hoàn thành được |
| Hoàn thiện có chọn lọc | Điều gì làm trải nghiệm rõ ràng hơn? | Hình ảnh, âm thanh, hoạt ảnh phù hợp | Không phá điều kiện đã đạt |
| Kiểm thử và đo | Lỗi nào còn tồn tại, mục tiêu chạy trên máy nào? | Danh sách lỗi, kết quả thử và số đo | Các lỗi chặn vòng chơi được xử lý |
| Bàn giao có thông tin | Người nhận biết đang thử bản nào không? | Toàn bộ build và ghi chú sử dụng | Người nhận chạy được theo hướng dẫn |

Sơ đồ dưới mô tả **luồng ra quyết định của ví dụ**, không phải thứ tự bắt buộc của mọi studio. Nhánh quay lại chỉ rõ phải sửa điều gì trước khi nâng mức bằng chứng:

```mermaid
flowchart TD
    A["Chốt mục tiêu và phần không làm"] --> B["Tạo sân tập bằng hình khối"]
    B --> C["Nối di chuyển, vùng đích và phản hồi"]
    C --> D{"Vòng chơi trong Editor đạt chưa?"}
    D -->|Chưa| E["Sửa spawn, va chạm hoặc trạng thái"]
    E --> C
    D -->|Đạt| F["Lưu asset và chọn Game Default Map"]
    F --> G["Build, cook, stage và package"]
    G --> H{"Packaging thành công chưa?"}
    H -->|Chưa| I["Đọc lỗi pipeline và sửa đầu vào"]
    I --> F
    H -->|Rồi| J["Đóng Editor và chạy đúng build"]
    J --> K{"Kiểm thử vòng chơi đạt chưa?"}
    K -->|Chưa| E
    K -->|Đạt| L["Giao trọn build và bằng chứng thực tế"]
```

Chỉ nhánh cuối cho phép bàn giao **bản kiểm thử của phạm vi đã xác định**. Nếu chưa thử trên máy khác, ghi rõ giới hạn đó ở ghi chú đi kèm; sơ đồ không biến một lần chạy thành chứng nhận phát hành.

Một **prototype** ưu tiên trả lời một câu hỏi còn chưa chắc. Một **vertical slice** là lát cắt nhỏ nhưng đại diện hơn cho trải nghiệm dự kiến. Không nên gọi sân tập một màu là vertical slice hoàn chỉnh của một game có tham vọng cao về đồ họa, âm thanh và nhịp chơi. Nó vẫn là một prototype rất hữu ích nếu giúp phát hiện rủi ro sớm.

Ví dụ quyết định phạm vi:

> Trong bản đầu, người chơi chỉ cần điều khiển nhân vật có sẵn đi đến một khu vực đánh dấu và nhận thông báo hoàn thành. Chưa làm menu đầu game, lưu tiến trình, thu thập vật phẩm, mạng hoặc cảnh phim.

Giới hạn này giúp có sản phẩm kiểm thử được. Khi đã chứng minh đường đi từ project đến build, nhóm mới tăng độ phức tạp có kiểm soát.

## 5. Sản phẩm mẫu: sân tập “Đến đích”

### 5.1. Chốt yêu cầu trước khi đặt asset

Đây là tình huống minh họa tự xây dựng cho bài học, không phải dữ liệu đo của một dự án đã có.

**Yêu cầu chức năng:**

- Game khởi động vào màn sân tập.
- Nhân vật xuất hiện ngoài vùng đích, đứng trên mặt sàn và di chuyển được.
- Người chơi thấy hướng dẫn ngắn: đi tới khu vực được đánh dấu.
- Chỉ nhân vật do người chơi điều khiển mới làm xuất hiện thông báo hoàn thành.
- Vào lại cùng vùng đích không tạo thêm nhiều thông báo chồng nhau.
- Mở lại ứng dụng bắt đầu một phiên mới; không có yêu cầu lưu tiến trình.

**Yêu cầu bàn giao:**

- Nền tảng kiểm thử là Windows, cấu hình Development.
- Giao toàn bộ thư mục build, không chỉ một file thực thi.
- Có ghi chú số phiên bản engine thực tế, tên màn, cách điều khiển và lỗi còn biết.
- Có bằng chứng chạy file thực thi khi Editor đã đóng.

Không đặt mục tiêu hiệu năng giả như “luôn đạt 60 FPS trên mọi máy”. Nếu cần một ngưỡng, hãy ghi máy đích, độ phân giải, thiết lập đồ họa và cách đo trước.

### 5.2. Tạo project nhỏ và xác nhận đầu vào

1. Tạo project game từ **Third Person template**, dùng Blueprint. Chọn biến thể cơ bản có nhân vật di chuyển; không thêm một hệ thống gameplay ngoài yêu cầu.
2. Ghi lại engine version và tên project, ví dụ `GoalWalk`.
3. Chạy ngay bản template để xác nhận điều khiển và camera hoạt động trước khi sửa.
4. Lưu một bản màn riêng, ví dụ `L_GoalWalk`, làm nơi thực hành.
5. Đặt điểm bắt đầu trên phần sàn có va chạm, cách xa vùng đích. Khi kiểm tra, dùng vị trí Player Start thay vì một camera tùy ý trong Editor.
6. Chỉ giữ diện tích đi lại cần thiết và đặt dấu hiệu đích rõ ràng. Đảm bảo đường đi không bắt buộc nhảy qua một khoảng không chưa được kiểm thử.

Không đổi phiên bản engine giữa lúc thực hành chỉ vì gặp lỗi đầu tiên. Trước hết ghi lại lỗi, thay đổi gần nhất và điều kiện tái hiện để không trộn lỗi thiết kế với lỗi chuyển phiên bản.

### 5.3. Tạo vùng đích có trách nhiệm rõ ràng

Tạo Blueprint Actor `BP_GoalZone` với:

- Một Static Mesh đơn giản làm dấu hiệu nhìn thấy được, chẳng hạn khối hộp thấp.
- Một Box Collision bao quanh khu vực nhận người chơi.
- Biến Boolean `bCompleted`, mặc định `false`.

Đặt mesh hiển thị ở chế độ không chặn đường đi nếu nó chỉ là biển chỉ dẫn. Với Box Collision, dùng truy vấn va chạm, cho phép overlap kênh Pawn và bỏ qua những kênh không cần thiết. Bật `Generate Overlap Events`; thành phần va chạm phía nhân vật cũng phải cho phép phát sự kiện overlap. Tên preset không thay thế việc kiểm tra các phản hồi va chạm thực tế. [Collision Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-in-unreal-engine---overview)

Luồng sau là **mô tả cách nối Blueprint**, không phải mã để dán vào C++:

```text
OnComponentBeginOverlap của Box Collision
    → So sánh Other Actor với Get Player Character (Player Index = 0)
    → Branch: có đúng cùng đối tượng không?
        false → không làm gì
        true  → Branch: bCompleted đã true chưa?
                    true  → không làm gì
                    false → Set bCompleted = true
                          → Create Widget (WBP_Completed)
                          → Add to Viewport
```

Điều kiện so sánh kiểm tra **đúng instance của nhân vật đang chơi**, không chỉ kiểm tra một đối tượng bất kỳ có lớp Character. Đặt `bCompleted` thành true trước khi tạo phản hồi giúp tránh một lần overlap tiếp theo tạo thêm giao diện. Với một người chơi local, index 0 là giả định có chủ ý của bài tập; không khái quát nó thành quy tắc multiplayer.

Đặt một instance `BP_GoalZone` vào màn, điều chỉnh Box Collision phủ vùng mà nhân vật có thể bước tới. Không để Player Start nằm sẵn bên trong vùng này, nếu mục tiêu là kiểm tra một lần đi từ ngoài vào.

### 5.4. Phản hồi phải thuộc game, không chỉ thuộc công cụ debug

Tạo Widget Blueprint `WBP_Completed`:

1. Thêm một vùng bố cục phù hợp, chẳng hạn Canvas Panel.
2. Thêm Text hiển thị “Đã đến đích”.
3. Đặt anchor và vị trí để thông báo dễ nhìn trong cửa sổ game; kiểm tra ít nhất hai kích thước cửa sổ.
4. Compile và Save widget.
5. Trong graph vùng đích, chọn đúng lớp widget tại `Create Widget`, nối `Return Value` sang `Add to Viewport`. Có thể dùng `Get Player Controller(0)` làm Owning Player cho ví dụ local này.

Một Widget Blueprint phải được tạo và đưa vào viewport mới xuất hiện trong game; chỉ tạo asset trong Content Browser chưa đủ. [Creating Widgets](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-widgets-in-unreal-engine)

Để sản phẩm mẫu có hướng dẫn ban đầu, tạo `WBP_Instructions` chứa dòng “Di chuyển tới vùng đích” và hiển thị từ `BeginPlay` của nhân vật template bằng `Create Widget` → `Add to Viewport`. Giữ hướng dẫn ngắn, đặt ở vị trí không đè thông báo hoàn thành.

Có thể dùng `Print String` trong quá trình tìm lỗi, nhưng **không dùng nó làm bằng chứng duy nhất rằng người chơi sẽ nhận được phản hồi của sản phẩm**. UI trong ví dụ là một phần được thiết kế và kiểm thử riêng.

### 5.5. Kiểm tra vòng chơi trong Editor

Thử lần lượt:

| Thao tác | Kết quả mong đợi | Nếu sai thì kiểm tra trước |
|---|---|---|
| Bắt đầu phiên từ Player Start | Nhân vật đứng trên sàn, chưa hoàn thành | Vị trí spawn, va chạm sàn, vùng đích có phủ điểm bắt đầu không |
| Đi tới gần nhưng chưa vào vùng | Chưa có thông báo hoàn thành | Kích thước và vị trí Box Collision |
| Bước vào vùng | Có đúng một thông báo | Overlap, phép so sánh Other Actor, lớp widget |
| Đi ra rồi đi vào lại | Không thêm thông báo | Biến bCompleted có được giữ trong instance vùng đích không |
| Kết thúc phiên rồi chạy lại | Trạng thái ban đầu được tạo lại | Giá trị mặc định và logic khởi tạo |
| Đổi kích thước cửa sổ | Chữ vẫn đọc được | Anchor, kích thước, vị trí và cách bố cục |

Play In Editor phù hợp cho vòng sửa nhanh: thử, quan sát, dừng và chỉnh. Nó không đòi hỏi tạo bản đóng gói mỗi lần thay một chi tiết. [Playing and Simulating](https://dev.epicgames.com/documentation/unreal-engine/playing-and-simulating-in-unreal-engine)

Nếu chưa đạt bảng này, chưa cần thêm Niagara hoặc hoạt ảnh riêng. Hiệu ứng đẹp không sửa được điều kiện thắng phát sai.

### 5.6. Đầu ra hoàn chỉnh và quyết định thiết kế

Bộ đặc tả dưới đây chốt cấu hình của **một sân tập, một vùng đích, một người chơi local**. Kết hợp các bước 5.2–5.5, người học có đủ đối tượng, graph, trạng thái và tiêu chí để dựng sản phẩm; đây không phải tệp Blueprint nhị phân hay build đã được tác giả chạy sẵn.

| Thành phần đầu ra | Nội dung phải có để hoàn thành ca |
|---|---|
| Project `GoalWalk` | Third Person Blueprint template, ghi engine version thực tế; giữ Character và điều khiển đã xác nhận |
| Màn `L_GoalWalk` | Sàn có va chạm, một Player Start ngoài vùng đích, đúng một instance `BP_GoalZone`; đặt làm Game Default Map |
| `BP_GoalZone` | Mesh chỉ dẫn, Box Collision theo mục 5.3, Boolean `bCompleted=false`; graph overlap lọc đúng player rồi đặt cờ trước khi tạo UI |
| `WBP_Instructions` | Text “Di chuyển tới vùng đích”; tạo một lần ở BeginPlay của Character và đưa vào viewport |
| `WBP_Completed` | Text “Đã đến đích”; tạo bởi nhánh hoàn thành hợp lệ duy nhất và đưa vào viewport |
| Gói kiểm thử | Toàn bộ đầu ra Windows Development trong thư mục build riêng, kèm ghi chú mẫu ở mục 7 đã điền bằng dữ kiện thật |

Các node trong graph mục 5.3 là logic cần thực thi; bảng này không thay thế việc nối graph, Compile, Save và chạy thử. Đầu vào hợp lệ gồm nhân vật đã di chuyển được, hai widget đã lưu và vùng đích có thể bước vào. Không thêm menu, mạng, lưu game hoặc hiệu ứng để che một đầu vào chưa đạt.

**Tiêu chí nghiệm thu của sản phẩm:**

| Mã | Given — trạng thái đầu | When — thao tác | Then — kết quả phải quan sát |
|---|---|---|---|
| GW-01 | Build mới đã được tạo, Editor đóng | Mở chương trình trong đúng thư mục build | Vào `L_GoalWalk`, nhân vật ở ngoài đích và có hướng dẫn |
| GW-02 | Nhân vật đang ở ngoài đích, cờ false | Điều khiển nhân vật vào vùng | Một thông báo “Đã đến đích” xuất hiện |
| GW-03 | Phiên đã hoàn thành | Đi ra rồi vào lại cùng vùng | Không tạo thêm widget hoàn thành |
| GW-04 | Có một Actor thử nghiệm không phải player | Actor đó overlap vùng trước player | Cờ vẫn false và chưa có thông báo hoàn thành |
| GW-05 | Phiên trước đã hoàn thành | Đóng rồi mở lại đúng chương trình | Phiên mới bắt đầu ngoài đích; lần vào đích mới có thể hoàn thành |
| GW-06 | Toàn bộ đầu ra đã sao chép sang nơi kiểm thử khác | Chạy lại theo hướng dẫn đi kèm | Ghi kết quả thực tế cho khởi động và vòng chơi, hoặc ghi rõ bước lỗi |

**Vì sao chọn thiết kế này?**

1. **Giữ template cho điều khiển:** đã có đường cơ sở để phân biệt lỗi vừa thêm với lỗi đầu vào. Đổi cả nhân vật, input và camera ngay sẽ làm khó xác định nguyên nhân.
2. **Tách vùng đích khỏi Character:** vùng đích quyết định khi nào yêu cầu của nó được đạt; Character chỉ cần cung cấp hành vi di chuyển. Một cờ duy nhất trong instance vùng đích tránh nhiều nơi cùng quyết định hoàn thành.
3. **Đặt cờ trước phản hồi:** sự kiện vào lại không tạo thêm UI khi trạng thái đã được chốt. Widget trình bày kết quả, không được dùng số lượng widget làm nguồn sự thật về tiến trình.
4. **Đóng gói sớm và giữ Build ID riêng:** tách lỗi gameplay khỏi lỗi đưa nội dung vào runtime, đồng thời tránh lấy bằng chứng từ một build cũ. Development là lựa chọn kiểm thử, chưa phải tuyên bố sẵn sàng phát hành.

**Nhánh biên:** nếu GW-04 làm đổi cờ, dừng nghiệm thu và kiểm tra phép so sánh `Other Actor` với player instance; không khắc phục bằng cách tắt toàn bộ collision của nhân vật. Nếu hoàn thành ngay lúc bắt đầu, kiểm tra Player Start có nằm trong vùng đích hay không, đưa điểm bắt đầu ra ngoài rồi thử lại phiên mới. Nếu có hai instance vùng đích, mỗi instance có cờ riêng nên không thể suy rằng một cờ ngăn được thông báo từ cả hai; phạm vi ca này yêu cầu đúng một vùng. Các giới hạn này là quyết định thiết kế của ca một người chơi, không phải hướng dẫn đồng bộ multiplayer.

## 6. Từ chạy trong Editor đến bản chơi độc lập

### 6.1. “Standalone” cần được hiểu theo ngữ cảnh

Lựa chọn **Standalone Game** trong công cụ preview là một cách thử game ở tiến trình riêng. Nó không tự chứng minh rằng bạn đã tạo ra gói phân phối đủ dữ liệu cho một máy khác. [In-Editor Testing](https://dev.epicgames.com/documentation/unreal-engine/ineditor-testing-play-and-simulate-in-unreal-engine)

Trong bài này, “bản chơi độc lập” có nghĩa cụ thể hơn:

> Có thể đóng Unreal Editor rồi khởi động chương trình từ đầu ra packaging, vào đúng màn và hoàn thành vòng chơi đã mô tả.

Điều đó không có nghĩa ứng dụng không còn bất kỳ yêu cầu hệ thống hay thành phần runtime nào. Kiểm tra trên máy phát triển cũng chưa thay thế được kiểm tra trên máy đích.

### 6.2. Hiểu các công đoạn để đọc lỗi đúng chỗ

| Công đoạn | Vai trò chính | Câu hỏi khi gặp lỗi |
|---|---|---|
| Build | Biên dịch phần thực thi cần thiết cho đích | Có lỗi mã nguồn, plugin hoặc toolchain không? |
| Cook | Chuẩn bị nội dung để dùng ở runtime trên đích | Nội dung cần thiết có được xử lý và tham chiếu đúng không? |
| Stage | Gom chương trình và nội dung vào khu vực đầu ra | Có quyền truy cập và đủ chỗ cho đầu ra không? |
| Package | Tạo tập tệp phân phối theo nền tảng | Gói đầu ra có được tạo thành công không? |
| Deploy/Run | Chuyển lên thiết bị và khởi chạy khi dùng quy trình tương ứng | Đã thử đúng thiết bị và đúng bản chưa? |

Đây là các công việc phân biệt được trong pipeline, dù thao tác giao diện có thể chạy nhiều công việc liên tiếp. Unreal Automation Tool điều phối các công việc build với luồng `BuildCookRun`; ở bài đầu chưa cần tự viết lệnh tự động hóa. [Build Operations](https://dev.epicgames.com/documentation/unreal-engine/build-operations-cooking-packaging-deploying-and-running-projects-in-unreal-engine?lang=en-US)

Thông báo lỗi cuối cùng thường chỉ cho biết pipeline thất bại. Khi tìm nguyên nhân, đọc phần lỗi liên quan trong log và ghi lại thay đổi đã thực hiện; không xóa ngẫu nhiên nhiều thư mục rồi không biết điều gì thực sự khắc phục vấn đề.

### 6.3. Đóng gói sớm, không đợi có đủ mỹ thuật

Trước khi package:

1. Compile Blueprint đã sửa và lưu toàn bộ asset liên quan.
2. Đặt **Game Default Map** thành `L_GoalWalk`; đừng nhầm với màn mặc định mở trong Editor.
3. Giữ các tham chiếu tới Blueprint và widget trong project; kiểm tra màn cần dùng thuộc nội dung được cook theo cấu hình đang chọn.
4. Chọn Windows và Development trong cấu hình đóng gói. Xác nhận nền tảng/toolchain cần thiết phù hợp engine và plugin của project.
5. Chọn thư mục đầu ra riêng, chẳng hạn `Builds/GoalWalk_Development_Test01`, không lẫn với nội dung nguồn.
6. Thực hiện packaging, xem kết quả và giữ log khi thất bại.

Packaging tạo ứng dụng hoặc chương trình cùng dữ liệu để chạy trên đích. Bản đóng gói dùng Game Default Map khi khởi động; các cấu hình Development và Shipping phục vụ mục đích khác nhau. [Packaging Unreal Engine Projects](https://dev.epicgames.com/documentation/unreal-engine/packaging-your-project?lang=en-US)

Trong phạm vi thực hành, Development giúp kiểm thử sớm; **không gọi đó là bản phát hành thương mại**. Chọn Shipping về sau cũng không tự chứng nhận game đã đạt chất lượng hoặc đáp ứng yêu cầu của một cửa hàng.

### 6.4. Kiểm tra đúng sản phẩm vừa tạo

Sau khi packaging thành công:

- Đóng Editor để tách phép thử khỏi phiên làm việc biên tập.
- Mở chương trình trong thư mục build mới, không nhấp một shortcut trỏ tới build cũ.
- Xác nhận mở đúng màn, có hướng dẫn, điều khiển được và chỉ có một thông báo khi tới đích.
- Đóng rồi mở lại, kiểm tra trạng thái hoàn thành không còn từ phiên trước.
- Thử một đường thoát ứng dụng phù hợp. Với build Development trên desktop của bài tập, có thể đóng cửa sổ; sản phẩm hoàn chỉnh cần thiết kế và kiểm thử cách thoát rõ ràng.
- Sao chép **toàn bộ** đầu ra packaging sang một vị trí kiểm thử khác rồi chạy lại. Nếu có máy đích sạch phù hợp, thử thêm ở đó và ghi nhận các thành phần hệ thống còn thiếu.

Ghi kết quả thật. Nếu chưa có máy thứ hai, ghi “chưa kiểm thử máy thứ hai” thay vì đánh dấu đạt. Nếu chưa chạy trực tiếp build, chỉ ghi “packaging thành công”, không ghi “game đã được kiểm thử độc lập”.

## 7. Quản lý đầu vào và bằng chứng bàn giao

Tách hai gói công việc:

### Gói để tiếp tục phát triển

Cần giữ nguồn project, nội dung, cấu hình và phụ thuộc cần thiết để tái tạo sản phẩm. Nên dùng quản lý phiên bản, có quy tắc với tài sản nhị phân, ghi lại plugin và engine version. Xác nhận project mở được từ bản sao làm việc trước khi tin rằng quy trình lưu trữ đã đầy đủ.

Không tự xóa file chỉ vì tên nghe giống dữ liệu tạm. Chính sách theo dõi hoặc bỏ qua cần phù hợp project; thử khả năng tái tạo ở một nơi khác là bằng chứng tốt hơn phỏng đoán.

### Gói để người khác kiểm thử

Ví dụ nội dung ghi chú bàn giao:

```text
Tên: GoalWalk
Build ID: GoalWalk_Development_Test01
Nền tảng: Windows desktop
Cấu hình: Development
Engine: ghi số phiên bản thực tế đã sử dụng
Màn khởi động: L_GoalWalk

Mục tiêu: đi từ vị trí bắt đầu tới vùng đích.
Điều khiển: ghi đúng các phím đã thử trong template.
Kết quả: hiện thông báo "Đã đến đích" một lần.
Khởi động lại: đóng và mở lại ứng dụng để tạo phiên mới.
Phạm vi: một người chơi local; chưa có lưu tiến trình.
Kiểm thử: ghi máy, điều kiện thử và kết quả thực tế.
Lỗi còn biết: liệt kê rõ hoặc ghi chưa phát hiện trong phạm vi đã thử.
```

Đây là **mẫu điền thông tin**, không phải bản ghi kiểm thử đã thực hiện. Không thay số phiên bản engine hoặc kết quả máy bằng dữ liệu tưởng tượng.

## Lỗi thường gặp và cách sửa

### Làm cảnh đẹp trước khi có câu hỏi thiết kế

**Biểu hiện:** dành nhiều thời gian chỉnh ánh sáng nhưng chưa xác định cách hoàn thành.

**Hệ quả:** nhận được một cảnh trình diễn, chưa có bằng chứng về vòng chơi.

**Sửa:** dùng hình khối cơ bản, xác nhận spawn → di chuyển → tới đích → phản hồi trước; chỉ thêm chất lượng hình ảnh phục vụ mục tiêu đã rõ.

### Dồn toàn bộ hành vi vào một graph khó kiểm soát

**Biểu hiện:** màn, nhân vật và vùng đích cùng giữ những biến hoàn thành không thống nhất.

**Hệ quả:** không biết ai có quyền quyết định; sửa một nơi làm nơi khác sai.

**Sửa:** trong ví dụ nhỏ, vùng đích sở hữu cờ chống kích hoạt lặp. Khi phát triển thành nhiều màn hoặc nhiều mục tiêu, thiết kế lại nơi quản lý tiến trình một cách chủ động, không nhân bản biến rời rạc.

### Dùng Tick để kiểm tra một sự kiện có sẵn

**Biểu hiện:** mỗi khung hình đều tìm nhân vật và đo xem đã vào đích chưa.

**Hệ quả:** tăng logic liên tục và làm ví dụ khó giải thích hơn cần thiết.

**Sửa:** dùng overlap cho điều kiện đi vào vùng. Chỉ chọn kiểm tra liên tục nếu bài toán thực sự cần, rồi đo và giới hạn phạm vi xử lý.

### Xem chạy trong Editor là bằng chứng cuối cùng

**Biểu hiện:** chỉ nhấn Play rồi gửi thư mục build chưa từng mở.

**Hệ quả:** người nhận có thể gặp màn sai, thiếu nội dung hoặc cách điều khiển khác dự kiến.

**Sửa:** dành một bước riêng để chạy đúng file thực thi của đúng build, hoàn thành lại bảng kiểm vòng chơi.

### Chỉ gửi file thực thi

**Biểu hiện:** sao chép một file nhỏ và bỏ lại thư mục dữ liệu đi kèm.

**Hệ quả:** người nhận không có đủ đầu ra để chạy sản phẩm.

**Sửa:** giao trọn bộ đầu ra packaging theo cấu trúc được tạo ra. Không sửa đường dẫn hoặc bỏ tệp theo cảm tính để làm gói nhỏ hơn.

### Nâng phạm vi mỗi khi có ý tưởng mới

**Biểu hiện:** thêm thu thập vật phẩm, lưu game và mạng trước build đầu.

**Hệ quả:** không còn phân biệt lỗi thuộc tính năng nào, khó có mốc hoàn thành.

**Sửa:** đưa ý tưởng mới vào danh sách sau mốc thử. Kết thúc một vòng nhỏ chạy độc lập rồi mới chọn rủi ro tiếp theo.

## Bài thực hành

### Bài 1: Viết lại ý tưởng thành tiêu chí kiểm thử

Một người đề xuất: “Làm game khám phá đẹp, có nhân vật và hiệu ứng”.

Viết lại thành một mục tiêu có thể thử trong một màn. Nêu hành động người chơi, điều kiện hoàn thành, phản hồi, nền tảng kiểm thử và ít nhất ba việc không làm trong bản đầu.

**Đầu ra:** một câu mô tả vòng chơi, ba tiêu chí Given–When–Then kiểm tra bắt đầu / hoàn thành / vào lại vùng, cùng ba giới hạn phạm vi. Tự chọn tên project khác sản phẩm mẫu; không cần mở engine để giải bài này.

### Bài 2: Phân loại bằng chứng

Bạn có ba kết quả:

- Nhấn Play trong Editor và đi tới đích thành công.
- Packaging báo thành công nhưng chưa chạy đầu ra.
- Đã đóng Editor, chạy đúng build và hoàn thành; chưa thử trên máy khác.

Với từng kết quả, viết điều đã được chứng minh và một điều **chưa** được chứng minh. Không gộp ba mức thành câu “game chạy tốt”.

**Đầu ra:** bảng ba hàng, gồm kết quả quan sát, kết luận hợp lệ, giới hạn và phép thử tiếp theo. Dùng đúng dữ kiện đã cho, không thêm giả định rằng đã thử trên máy đích sạch.

### Bài 3: Tìm lỗi trạng thái

Thông báo hoàn thành xuất hiện thêm một lần mỗi khi nhân vật đi vào vùng đích. Mô tả cách kiểm tra biến trạng thái, thời điểm đặt giá trị và số instance của vùng đích. Không sửa bằng cách tắt mọi va chạm của nhân vật.

**Dữ kiện riêng:** project thử có Actor `BP_TestExit`, widget `WBP_TestDone` và một người chơi local; mục tiêu là một lần hoàn thành trong mỗi phiên. Chưa biết có bao nhiêu instance `BP_TestExit` trong màn. **Đầu ra:** luồng xử lý có điều kiện lọc đối tượng và cờ hoàn thành, kế hoạch xác minh số instance, bốn ca thử cho Actor không phải player / vào lại vùng / mở lại phiên / có hai vùng. Nêu rõ sửa cấu hình nào nếu phát hiện hai vùng ngoài yêu cầu.

### Bài 4: Chuẩn bị gói bàn giao nhỏ

**Đầu vào độc lập:** thiết kế project `RouteCheck` trên Third Person Blueprint template cho Windows Development. Dùng màn `L_RouteCheck`, một vùng kết thúc, hướng dẫn “Tìm lối ra” và thông báo “Đã hoàn tất tuyến thử”. Người chơi bắt đầu ngoài vùng, không lưu tiến trình; không thêm vật phẩm, menu hoặc mạng.

**Đầu ra:** sơ đồ trách nhiệm của các asset, graph hoàn thành có chống lặp, ba lý do thiết kế và năm tiêu chí nghiệm thu cho khởi động / di chuyển / tới đích / vào lại vùng / mở lại phiên. Tạo bản build, giao toàn bộ đầu ra và điền ghi chú bàn giao bằng thông tin thực tế. Đính kèm kết quả từng bước. Nếu chưa có điều kiện tạo hoặc chạy build, nộp thiết kế cùng các bước còn chưa kiểm chứng, không thay phần thiếu bằng dấu đạt.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

1. **Bài 1 — mục tiêu có giới hạn:** một phương án là “Trong `ExitTrial`, người chơi di chuyển từ điểm bắt đầu tới một vùng đánh dấu và nhận đúng một thông báo, kiểm thử trên Windows Development”. Ba tiêu chí: Given phiên mới, When khởi động, Then xuất hiện ngoài đích; Given chưa hoàn thành, When player vào đích, Then hiện thông báo; Given đã hoàn thành, When vào lại, Then không thêm thông báo. Không làm lưu tiến trình, multiplayer và cảnh phim. Đáp án khác hợp lệ nếu hành động, điều kiện và bằng chứng đều quan sát được; “đẹp” một mình chưa đủ thành tiêu chí.
2. **Bài 2 — ba mức bằng chứng:** PIE thành công chứng minh vòng chơi trong phiên Editor đã thử, chưa chứng minh gói runtime; bước kế tiếp là package rồi chạy đầu ra. Packaging thành công chứng minh pipeline đã tạo đầu ra trong điều kiện hiện tại, chưa chứng minh khởi động và chơi đúng; bước kế tiếp là đóng Editor rồi mở đúng build. Chạy build thành công sau khi đóng Editor chứng minh vòng chơi ở môi trường vừa thử, chưa chứng minh máy khác tương thích; bước kế tiếp là thử trên máy đích và ghi điều kiện. Phân tầng như vậy ngăn kết luận vượt quá dữ kiện.
3. **Bài 3 — chặn lặp đúng phạm vi:** luồng đề xuất là overlap → kiểm tra đúng player instance → nếu cờ false thì đặt true → tạo `WBP_TestDone` → đưa lên viewport; nhánh sai đối tượng hoặc cờ true không làm gì. Kiểm tra danh sách Actor trong màn và định danh instance phát sự kiện khi debug để biết có nhiều vùng hay không. Actor lạ không được đổi cờ; vào lại cùng vùng không thêm UI; mở phiên mới phải quay về cờ mặc định false; hai vùng độc lập có thể phát hai thông báo vì có hai cờ. Nếu đề chỉ cho một vùng, bỏ instance thừa khỏi màn và kiểm thử lại, không cố dùng một cờ instance để quản lý mọi vùng. Không đặt lại cờ khi rời vùng vì yêu cầu là một lần cho cả phiên.
4. **Bài 4 — gói tổng hợp:** một thiết kế hợp lệ tách Character di chuyển, Actor kết thúc giữ cờ và widget trình bày; màn `L_RouteCheck` là Game Default Map. Graph lọc player và chống lặp trước khi tạo UI. Ba lý do: giữ input template để giảm biến thay đổi, giữ một chủ sở hữu trạng thái để tránh xung đột, và dùng Build ID riêng để đối chiếu đúng đầu ra. Năm ca phải lần lượt cho thấy đúng màn và hướng dẫn, di chuyển được, hiện thông báo quy định ở lần tới đích đầu, không thêm UI khi vào lại, rồi reset khi mở phiên mới. Ghi chú bàn giao ghi engine version, nền tảng/cấu hình, cách điều khiển đã thử, Build ID, kết quả năm ca và lỗi còn biết. Không có một kết quả thực thi cố định cho mọi máy: thiết kế đúng chưa cho phép tự ghi các ca chưa chạy là PASS.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có file mesh nhân vật chưa đủ để có một nhân vật chơi được?
2. Blueprint và C++ có nhất thiết loại trừ nhau không?
3. Điều kiện nào tách prototype sân tập khỏi một cảnh 3D chỉ để xem?
4. Vì sao cần kiểm tra Other Actor trước khi đánh dấu hoàn thành?
5. Standalone Game trong preview có thay thế được thử bản packaging không?
6. Packaging thành công còn thiếu bằng chứng gì để kết luận người nhận có thể chơi?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. **Mesh là nội dung hiển thị, chưa phải toàn bộ nhân vật chơi được.** Còn cần đối tượng trong thế giới, cơ chế điều khiển, di chuyển, va chạm và luật tương tác; vì vậy nhìn thấy mô hình không chứng minh player điều khiển nó được.
2. **Không loại trừ nhau.** C++ có thể cung cấp nền/API và Blueprint tùy biến hành vi; cũng có thể chọn một cách cho phạm vi nhỏ. Cần quyết định theo yêu cầu, khả năng đội và số đo khi có vấn đề, không theo một tỷ lệ giả định đúng cho mọi project.
3. **Có vòng chơi kiểm chứng được.** Người chơi có điểm bắt đầu, hành động đi tới đích, điều kiện hoàn thành và phản hồi; một cảnh chỉ để xem không chứng minh các quan hệ đó. Prototype nhỏ vẫn có giá trị nếu trả lời được câu hỏi thiết kế đang thử.
4. **Vì overlap không tự xác nhận người chơi.** Actor khác cũng có thể đi vào vùng theo cấu hình va chạm; lọc `Other Actor` ngăn vật thể không liên quan chốt cờ và phát UI. Trong ví dụ local, so sánh đúng player instance là giới hạn có chủ ý.
5. **Không.** Standalone Game là một chế độ preview, chưa phải bằng chứng một tập tệp đóng gói đã chứa nội dung cần thiết và khởi động đúng. Cần chạy chính đầu ra packaging; vẫn phải ghi giới hạn môi trường và máy đã thử.
6. **Còn thiếu bằng chứng thực thi trên môi trường nhận.** Tối thiểu cần khởi động đúng màn, điều khiển và hoàn thành vòng chơi từ đúng gói đã giao, kèm điều kiện thử và các phụ thuộc/máy đích đã kiểm tra. Packaging thành công chỉ là một mốc kỹ thuật, không thay kiểm thử chất lượng hay tương thích.

Khi tự đối chiếu, phân biệt nội dung với hành vi, vai trò điều khiển với luật và đúng build với build cũ. Với sân tập, bằng chứng quan trọng nhất là thực hiện trọn vòng chơi trong chính đầu ra đã giao.

</details>

## Checklist nghiệm thu

- [ ] Viết được một câu mô tả hành động, điều kiện thắng và phản hồi; ghi ít nhất ba phần ngoài phạm vi.
- [ ] Phân biệt rõ project nguồn để phát triển với toàn bộ gói runtime để người khác kiểm thử.
- [ ] Xác nhận Player Start ở ngoài vùng đích, nhân vật đứng trên sàn và đi tới đích được.
- [ ] Kiểm tra chỉ có một vùng đích theo đặc tả; đúng player instance mới được đổi cờ hoàn thành.
- [ ] Thử vào lại vùng trong cùng phiên và xác nhận không tạo thêm widget hoàn thành.
- [ ] Đóng rồi mở phiên mới; xác nhận cờ mặc định và vị trí bắt đầu được khởi tạo lại.
- [ ] Kiểm tra cả hướng dẫn và thông báo hoàn thành ở hai kích thước cửa sổ đã ghi nhận.
- [ ] Compile, Save, chọn đúng Game Default Map và tạo đầu ra Windows Development trong thư mục có Build ID riêng.
- [ ] Đóng Editor, chạy chính chương trình từ đầu ra mới và ghi kết quả thật cho đủ các ca vòng chơi.
- [ ] Giao trọn gói, ghi engine version, cách điều khiển, môi trường đã thử, lỗi còn biết và mọi phép thử chưa thực hiện.

## 8. Kết luận

Vai trò của Unreal Engine là nối công việc thiết kế, nội dung, logic và triển khai bằng một môi trường kỹ thuật chung. Giá trị của quy trình không nằm ở số lượng tính năng đã thêm, mà ở khả năng đưa một ý tưởng có giới hạn thành **trải nghiệm có thể chạy, quan sát, kiểm thử và bàn giao**.

Với bài đầu tiên, một sân tập đơn giản nhưng có mục tiêu rõ ràng, phản hồi đúng và build kiểm thử được có ý nghĩa hơn một màn đẹp chưa từng rời Editor. Giữ vòng lặp ngắn: đặt câu hỏi, làm bằng chứng nhỏ, chạy thử, đóng gói sớm rồi quyết định bước tiếp theo.

## Tài liệu tham khảo

Các trang Epic dưới đây được dùng để tra cơ chế và thuật ngữ; chọn đúng phiên bản tài liệu tương ứng engine đã ghi trong project. Chúng không thay thế bằng chứng chạy thử của sản phẩm người học.

1. [Epic Games — Gameplay Framework Quick Reference](https://dev.epicgames.com/documentation/unreal-engine/gameplay-framework-quick-reference-in-unreal-engine?lang=en-US): tra vai trò Pawn, Character, PlayerController và GameMode khi phân chia trách nhiệm của vòng chơi.
2. [Epic Games — Coding in UE: Blueprint vs. C++](https://dev.epicgames.com/documentation/unreal-engine/coding-in-unreal-engine-blueprint-vs-cplusplus?lang=en-US): đối chiếu ưu điểm, giới hạn và cách kết hợp hai cách xây logic; không áp đặt một tỷ lệ cho mọi project.
3. [Epic Games — Collision Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-in-unreal-engine---overview): tra phản hồi collision và điều kiện phát overlap ở hai đối tượng trước khi sửa vùng đích.
4. [Epic Games — Creating Widgets](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-widgets-in-unreal-engine): tra quan hệ giữa asset Widget Blueprint, `Create Widget` và `Add to Viewport` để hiện phản hồi trong game.
5. [Epic Games — Packaging Unreal Engine Projects](https://dev.epicgames.com/documentation/unreal-engine/packaging-your-project?lang=en-US): tra các công đoạn build/cook/stage/package, cấu hình và nội dung đầu ra phục vụ kiểm thử ngoài Editor.
