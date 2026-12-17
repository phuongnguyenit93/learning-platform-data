# Cấu hình UPROPERTY cho chỉnh sửa, lưu dữ liệu và truy cập từ Blueprint

> **Trọng tâm bài học:** cấu hình `UPROPERTY` theo bốn hợp đồng riêng: quyền biên tập, quyền Blueprint, tham chiếu được GC theo dõi và dữ liệu thực sự lưu lại. **Nguyên tắc cốt lõi:** specifier mô tả một cổng truy cập hoặc chính sách phản chiếu, không thay thế kiểm tra runtime, khởi tạo đối tượng hay quy trình Save/Load tường minh.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn specifier `Edit*` hoặc `Visible*` và kiểm chứng đúng phạm vi class default/Actor instance.
2. Phân biệt quyền truy cập C++, quyền sửa trong Details và quyền Get/Set property của Blueprint bằng ma trận quan sát.
3. Phân tích một tham chiếu Component để tách quyền thay con trỏ, trạng thái đối tượng đích và khả năng GC theo dõi.
4. Thiết kế payload SaveGame nhỏ, kiểm tra phiên bản, receiver và miền giá trị trước khi commit vào Actor.
5. Lập và ghi lại ca thử độc lập chứng minh cấu hình, trạng thái runtime và dữ liệu slot không tự đồng nhất.

## 1. Bối cảnh và phạm vi

Bài học dùng **Unreal Engine 5.6**, C++ và Blueprint để xây dựng một bảng ghi nhận tại khu trưng bày. Designer cấu hình bảng trong Editor; gameplay chỉ tăng bộ đếm qua một hàm có kiểm tra; người chơi có thể lưu và nạp lại một phần trạng thái. Đây là ví dụ nhỏ phục vụ học phản chiếu dữ liệu, không phải hệ thống lưu toàn bộ thế giới.

**Điều kiện trước khi thực hành:** biết tạo một dự án C++ UE 5.6, tạo Blueprint con của Actor, đặt Actor vào level và nối các node gọi hàm. Không cần asset tải ngoài, plugin lưu game hay subsystem riêng.

**Mức xác minh của ví dụ:** các khai báo và luồng xử lý dưới đây được thiết kế theo tài liệu Epic cho UE 5.6. Bài viết không báo cáo một lần biên dịch hay chạy Editor đã thực hiện. Các bảng “kỳ vọng” là đặc tả để bạn tự đối chiếu sau khi build và chạy trên dự án của mình.

## 2. Bốn câu hỏi độc lập cho một biến

Xét một bảng có ba dữ liệu:

- `Capacity`: sức chứa do designer chọn cho loại bảng, mặc định 5.
- `StationId`: định danh của bảng đặt trong level, chẳng hạn `A01`.
- `AcceptedCount`: số vật phẩm đã tiếp nhận trong lần chơi, ban đầu 0.

Nếu công khai cả ba bằng `EditAnywhere, BlueprintReadWrite`, Blueprint có thể đặt thẳng bộ đếm thành 999. Màn hình có thể vẫn hiện một số hợp lệ nhưng quy tắc gameplay đã bị phá. Ngược lại, nếu không phản chiếu gì, designer không chỉnh được cấu hình và Blueprint khó quan sát trạng thái.

Một cách thiết kế rõ ràng hơn:

| Câu hỏi thiết kế | Quyết định trong ví dụ |
|---|---|
| C++ bên ngoài lớp có được gán trực tiếp không? | Không đối với cấu hình nhạy cảm và bộ đếm; dùng `private` |
| Designer chỉnh ở đâu? | Sức chứa ở class defaults; định danh ở Actor instance |
| Blueprint được làm gì? | Đọc trạng thái; gọi `TryAccept` để đề nghị thay đổi |
| Lần lưu chứa gì? | Phiên bản payload, định danh bảng, bộ đếm đã chấp nhận |

Bốn câu trả lời không tự kéo theo nhau. Một field `private` trong C++ vẫn có thể được chủ động cho Blueprint đọc. Một field chỉnh được ở Editor không nhất thiết có node Set trong graph. Một field runtime chỉ đọc từ Blueprint vẫn có thể được chính hàm C++ của lớp cập nhật.

Phần liên kết C++ với Blueprint dựa trên các specifier phản chiếu: `BlueprintReadOnly` mở đường đọc, `BlueprintReadWrite` mở cả đọc và ghi. Chúng không thay thế access specifier của ngôn ngữ C++. [Epic: Exposing Gameplay Elements to Blueprints, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/exposing-gameplay-elements-to-blueprints-visual-scripting-in-unreal-engine?application_version=5.6).

### 2.1. Cách đọc một khai báo

```cpp
UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Exhibit|Config",
    meta=(AllowPrivateAccess="true", ClampMin="1", ClampMax="20"))
int32 Capacity = 5;
```

Đọc theo từng lớp nghĩa, không đọc thành một cụm “biến public của Unreal”:

- `int32 Capacity = 5` là biến C++ với giá trị khởi tạo.
- `UPROPERTY(...)` bổ sung mô tả để công cụ và hệ thống phản chiếu của Unreal nhận biết field.
- `EditDefaultsOnly` phục vụ nơi designer biên tập cấu hình.
- `BlueprintReadOnly` phục vụ nơi graph quan sát dữ liệu.
- `Category` tổ chức tên nhóm.
- `AllowPrivateAccess` là quyết định phơi bày có chủ ý cho field private; nó không biến field thành public đối với C++.
- `ClampMin/ClampMax` hướng dẫn thao tác nhập trong Editor; code vẫn phải tự bảo vệ quy tắc miền dữ liệu.

Tổ hợp trên cho designer quyền chọn sức chứa khi tạo một loại bảng, nhưng không phát node Set Capacity như một API gameplay thông thường.

## 3. Chọn Edit hay Visible theo nơi sử dụng

“Anywhere” trong nhóm này nói về các cửa sổ property thích hợp, không có nghĩa “mọi nơi trong chương trình đều được ghi”.

| Specifier | Class defaults/archetype | Actor instance |
|---|---|---|
| `EditDefaultsOnly` | Sửa | Không sửa |
| `EditInstanceOnly` | Không sửa | Sửa |
| `EditAnywhere` | Sửa | Sửa |
| `VisibleDefaultsOnly` | Xem | Không hiện theo phạm vi này |
| `VisibleInstanceOnly` | Không hiện theo phạm vi này | Xem |
| `VisibleAnywhere` | Xem | Xem |

Không ghép một `Edit*` với một `Visible*` để “lấy cả hai”. Nhóm `Visible*` không phải phần bổ sung cho nhóm `Edit*`. [Epic: Properties, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties?application_version=5.6).

### 3.1. Áp dụng vào bảng trưng bày

Trong bài thực hành:

- `Capacity` dùng `EditDefaultsOnly`. Hai Actor cùng Blueprint class bắt đầu từ sức chứa của loại bảng đó.
- `StationId` dùng `EditInstanceOnly`. Mỗi Actor đã đặt cần định danh riêng.
- `DisplayTitle` dùng `EditAnywhere`. Một tiêu đề mặc định dùng lại được, nhưng từng bảng có thể ghi đè cho phù hợp phòng trưng bày.
- `AcceptedCount` dùng `VisibleInstanceOnly`. Đây là dữ liệu để quan sát ở instance khi chạy, không phải thông số designer phải điền.
- `StatusText` dùng `VisibleAnywhere`. Component được tạo bởi constructor, không yêu cầu người dùng gán lại con trỏ.

Sự lựa chọn này là hợp đồng của ví dụ, không phải quy tắc bắt buộc cho mọi dự án. Nếu sức chứa thực sự khác ở từng bảng, có thể chọn `EditInstanceOnly` hoặc `EditAnywhere`; khi đó cần cập nhật phép thử và chính sách nạp dữ liệu tương ứng.

### 3.2. Class default không phải instance runtime

Cần phân biệt ba đối tượng khi nhìn vào Details:

1. Blueprint asset đang mở phần Class Defaults.
2. Actor đã đặt trong level trước khi Play.
3. Bản Actor runtime trong thế giới PIE.

Đổi class default ảnh hưởng dữ liệu mặc định được kế thừa; instance đã có override không nhất thiết đổi theo. Đổi trên bản runtime không đồng nghĩa ghi ngược vào Blueprint asset hoặc level đã lưu.

Khi quan sát bộ đếm, hãy chọn đúng Actor runtime trong PIE. Nếu chỉ chọn Blueprint asset hoặc Actor của editor world, bạn có thể đang xem giá trị khác đối tượng đang nhận lệnh.

## 4. BlueprintReadOnly là cổng truy cập, không phải cơ chế bất biến

Ví dụ cố tình cho `DisplayTitle` là `BlueprintReadWrite` vì đó chỉ là nội dung trình bày. Ngược lại, `AcceptedCount` chỉ đọc. Blueprint vẫn có thể làm bộ đếm tăng bằng việc gọi `TryAccept`, nhưng hàm này phải chấp nhận yêu cầu trước.

```text
Blueprint đề nghị TryAccept(2)
    -> C++ kiểm tra cấu hình và sức chứa
    -> nếu hợp lệ: cập nhật AcceptedCount
    -> làm mới phần hiển thị
    -> trả true
```

Không có mâu thuẫn giữa “BlueprintReadOnly” và “giá trị thay đổi trong khi chơi”. Chỉ đọc nghĩa là không có phép gán trực tiếp qua property trong graph; phương thức của đối tượng vẫn có thể cập nhật trạng thái theo hợp đồng đã công bố.

Với pointer, giới hạn còn tinh tế hơn:

```cpp
UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Exhibit|Components",
    meta=(AllowPrivateAccess="true"))
TObjectPtr<UTextRenderComponent> StatusText;
```

Không thay trực tiếp `StatusText` không đồng nghĩa không thể gọi một hàm công khai trên Component đó. Tùy kiểu Component và UI, bạn cũng có thể chỉnh những property của subobject. Hãy xem riêng:

- quyền thay **tham chiếu**;
- quyền thao tác **đối tượng được tham chiếu**;
- API gameplay mà Actor định cho graph sử dụng.

Nếu yêu cầu thật sự là graph chỉ nhận một dòng chữ, đừng nhất thiết trả cả Component. Có thể giữ Component không phơi ra Blueprint và cung cấp getter trả `FText`. Ví dụ hiện tại cho đọc Component nhằm quan sát sự khác nhau giữa tham chiếu và trạng thái.

## 5. Metadata giúp biên tập, không giữ hộ invariant runtime

`Category` và metadata giúp người làm nội dung tìm đúng field, hiểu ý nghĩa và tránh nhập nhầm. Nhưng “UI không cho gõ giá trị này” không phải bằng chứng rằng mọi đường dữ liệu runtime đều an toàn.

Trong ví dụ, invariant là:

```text
1 <= Capacity <= 20
StationId != None
0 <= AcceptedCount <= Capacity
```

C++ kiểm tra chúng độc lập với metadata. Khi nhận dữ liệu nạp từ slot, Actor còn kiểm tra phiên bản payload và định danh.

Có thể bổ sung `EditCondition` để điều khiển khi nào một field được phép chỉnh trong Details. Đây là hỗ trợ biên tập, không tự tắt một nhánh gameplay. Nếu runtime có tùy chọn `bUseBanner`, logic trình bày vẫn cần kiểm tra tùy chọn đó trước khi dùng nội dung banner.

Ví dụ minh họa riêng, không thêm vào bộ source chính:

```cpp
UPROPERTY(EditAnywhere, Category="Presentation")
bool bUseBanner = false;

UPROPERTY(EditAnywhere, Category="Presentation",
    meta=(EditCondition="bUseBanner"))
FText BannerText;
```

Không viết logic gameplay bằng cách truy vấn chuỗi metadata trong bản đóng gói. Hãy lưu quyết định gameplay trong field/tham số thực và kiểm tra bằng C++. [Epic: Metadata Specifiers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/metadata-specifiers-in-unreal-engine?application_version=5.6).

## 6. UPROPERTY, tham chiếu UObject và garbage collection

`UPROPERTY` không tạo ra Component. Constructor vẫn cần `CreateDefaultSubobject`; đối tượng tạo lúc chạy cần API tạo thích hợp.

Một field `TObjectPtr<UTextRenderComponent>` có `UPROPERTY` giúp hệ thống GC theo dõi tham chiếu mạnh. Chỉ đổi kiểu raw pointer thành `TObjectPtr` mà bỏ phản chiếu không tự giải quyết việc theo dõi field đó. Cũng không dùng `TObjectPtr` thay cho pointer của một kiểu C++ bất kỳ không kế thừa `UObject`. [Epic: Object Pointers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6).

Trong thiết kế của bài:

- Scene root và TextRender là default subobject thuộc cấu trúc Actor.
- Chúng được tạo trong constructor rồi giữ bằng field phản chiếu.
- Code vẫn kiểm tra `IsValid` trước khi dùng Component.
- Không serialize Component vào payload lưu tiến độ.

Tham chiếu mạnh không phải lời hứa một Actor không bao giờ bị `Destroy`, không phải quyền truy cập thread tùy ý và không phải quyền sở hữu theo nghĩa `std::unique_ptr`. Khi đối tượng có vòng đời do world quản lý, bạn vẫn phải tôn trọng trạng thái hợp lệ và ngữ cảnh sử dụng.

`Transient` không xóa vai trò phản chiếu/GC của một property tham chiếu. Nó phục vụ chính sách serialization, không có nghĩa “biến này nằm ngoài Unreal”. Tương tự, `BlueprintReadOnly` không làm một pointer trở thành weak pointer.

## 7. Ba nghĩa khác nhau của “lưu dữ liệu”

### 7.1. Lưu cấu hình biên tập

Blueprint asset có default của nó; Actor đặt trong level có dữ liệu cấu hình của nó. Lưu asset/level phục vụ nội dung dự án. Đừng gọi mọi field cấu hình đó là tiến độ của người chơi.

Trong bài, `Capacity`, `StationId` và `DisplayTitle` thuộc phía cấu hình. Chúng không được lấy từ slot của bảng khác để thay đổi cấu trúc hiện tại của level.

### 7.2. Lưu tiến độ qua USaveGame

Luồng ví dụ là: Actor chọn các giá trị cần giữ, sao chép vào một đối tượng `USaveGame` nhỏ, gọi API lưu, rồi khi nạp thì đọc đối tượng và áp dụng có kiểm tra. Đây là sự chuyển dữ liệu chủ động, không phải Unreal tự tìm mọi Actor để lưu. [Epic: Saving and Loading Your Game, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/saving-and-loading-your-game-in-unreal-engine?application_version=5.6).

### 7.3. SaveGame là cờ, không phải lệnh ghi đĩa

Specifier `SaveGame` có thể được một archive của hệ thống checkpoint dùng để chọn field. Nó không tự tạo slot, không tự gọi Save/Load và không tự xác định Actor nào nhận dữ liệu.

**Điểm dễ nhầm:** API `SaveGameToSlot` mặc định ghi các property không `Transient` của SaveGame object; nó không dùng cờ `SaveGame` làm bộ lọc duy nhất. Vì vậy, trong bài này, việc “chỉ lưu dữ liệu đã chọn” được bảo đảm bằng **payload nhỏ và phép sao chép tường minh**, không bằng cách đánh dấu một vài field trên Actor rồi mong các field còn lại bị bỏ qua. [Epic: GameplayStatics.save_game_to_slot, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/GameplayStatics?application_version=5.6#unreal.GameplayStatics.save_game_to_slot).

Các field payload vẫn có `SaveGame` để biểu đạt ý định và phù hợp khi dùng archive chọn lọc trong một thiết kế khác. Bài này không triển khai archive đó. Không suy ra rằng đánh dấu `SaveGame` trên một container sẽ tự động thiết kế đầy đủ cách duyệt graph UObject hay khôi phục tham chiếu.

## 8. Sản phẩm mẫu: Property Desk

### 8.1. Yêu cầu chức năng

Một `APropertyDesk` đại diện cho một bảng ghi nhận:

- Sức chứa hợp lệ từ 1 đến 20.
- Mỗi instance phải có `StationId` khác `None`.
- Bộ đếm bắt đầu 0 ở `BeginPlay`.
- `TryAccept(Units)` nhận **toàn bộ hoặc không nhận gì**. Không tự nhận một phần còn trống.
- `Units <= 0` luôn bị từ chối.
- Blueprint đọc được bộ đếm nhưng không đặt trực tiếp giá trị.
- Save chứa `SchemaVersion=1`, `StationId` và `AcceptedCount`.
- Load chỉ áp dụng khi đúng kiểu SaveGame, đúng phiên bản, đúng bảng và số lượng còn phù hợp sức chứa hiện tại.
- Load lỗi không làm mất trạng thái đang có.
- Hiển thị không phải nguồn dữ liệu gốc.

Dùng hai bảng `A01` và `B01` để phát hiện lỗi nhầm instance. Không dùng “Actor đầu tiên tìm thấy trong level” làm định danh lâu dài.

### 8.2. Sơ đồ dữ liệu

```mermaid
flowchart TD
    A["Designer chọn Capacity ở class defaults"] --> C["Actor instance trong level"]
    B["Designer đặt StationId trên instance"] --> C
    C --> D["BeginPlay đặt bộ đếm 0"]
    D --> E{"Cấu hình hợp lệ?"}
    E -- Không --> F["Từ chối thao tác"]
    E -- Có --> G["Blueprint gọi TryAccept"]
    G --> H{"Units hợp lệ và còn chỗ?"}
    H -- Không --> I["Giữ nguyên bộ đếm"]
    H -- Có --> J["Cập nhật AcceptedCount"]
    J --> K["Làm mới TextRender"]
    J --> L["Sao chép payload khi Save"]
    L --> M["Slot thử nghiệm"]
    M --> N["Load vào đối tượng tạm"]
    N --> O{"Kiểm tra toàn bộ payload"}
    O -- Sai --> I
    O -- Đúng --> P["Commit bộ đếm một lần"]
    P --> K
```

Save không chạy sau mỗi lần tăng trong mẫu này. Chỉ người gọi `SaveProgress` mới yêu cầu ghi slot.

### 8.3. Đầu ra bàn giao và cổng nghiệm thu

Một lượt đầu-cuối của mẫu bắt đầu bằng hai instance A01/B01, sức chứa 5 và count 0. Người thử cho A nhận 2, lưu vào `UPROP_LAB_A` với user 0, cho A nhận thêm 1 rồi yêu cầu nạp lại. Chỉ khi Save thực sự trả `true` và Load đọc được payload hợp lệ mới kỳ vọng A trở lại 2; B không được đổi theo. Bộ bàn giao gồm ba file C++ ở mục 9, Blueprint con, level chứa hai instance, graph điều khiển ở mục 10 và bản ghi quan sát của các ca ở mục 11–12.

Ba quyết định cần giải thích khi bàn giao:

1. **Tách cấu hình khỏi trạng thái:** `Capacity` nằm ở class defaults và `StationId` nằm ở instance vì designer chọn loại bảng và receiver ở hai ngữ cảnh khác nhau; count chỉ thay đổi qua hành vi được kiểm tra.
2. **Lưu DTO giá trị thay vì graph UObject:** chỉ sao chép version, ID và count để payload không phụ thuộc Component trình bày hoặc tên Actor phát sinh. Cờ `SaveGame` vẫn không tự làm thay quy trình I/O.
3. **Validate rồi mới commit:** dữ liệu nạp phải qua kiểm tra kiểu, phiên bản, ID và sức chứa hiện tại để mọi nhánh từ chối giữ nguyên trạng thái tốt; không clamp âm thầm hay reset trước Load.

Bảng sau là **cổng nghiệm thu đề xuất**, không phải biên bản đã chạy. `NOT_RUN` nghĩa là chưa có quan sát; chỉ ghi PASS/FAIL sau khi có điều kiện chạy, target và kết quả cụ thể.

| Gate | Điều kiện/đầu vào và tiêu chí đạt | Bằng chứng phải thu | Trạng thái hiện tại |
|---|---|---|---|
| G1: source và phản chiếu | Ba file dùng đúng module macro, UHT/target Editor build không lỗi trên dự án UE 5.6 của người học | Phiên bản engine thực tế, tên target và log build | NOT_RUN |
| G2: quyền biên tập/graph | E1–E10 khớp ma trận, đặc biệt có Get nhưng không có Set AcceptedCount trực tiếp | Ảnh đúng class/instance và node tìm từ target pin | NOT_RUN |
| G3: invariant | R1–R8 và yêu cầu int32 lớn giữ chính sách toàn bộ-hoặc-không; A/B không lẫn trạng thái | Target, lời gọi, return và count trước/sau từng bước | NOT_RUN |
| G4: snapshot | S2 trả true trước khi diễn giải S4; S4 trả true và A từ 3 về 2; S7 không đổi B=1 | Chuỗi execution, return Save/Load và count của từng receiver | NOT_RUN |
| G5: nhánh ngoại lệ | F1–F5, V1–V5 và nhóm C đạt kỳ vọng; payload sai không reset/commit một phần | Trạng thái đầu riêng mỗi ca, payload được dựng và kết quả thực tế | NOT_RUN |
| G6: qua phiên chơi | PIE mới bắt đầu count=0; chỉ Load hợp lệ mới khôi phục count đã lưu | Bản ghi trước Load và sau Load ở phiên mới, không đọc lại object cũ | NOT_RUN |

Có thể dùng một record JSON cho **mỗi ca**, tách expected khỏi observed. Đây là record chuẩn bị cho S4 khi S2 đã được yêu cầu lưu count=2; các giá trị `null` chủ động thể hiện chưa quan sát, không phải kết quả thất bại:

```json
{
  "caseId": "S4",
  "engineVersionTarget": "5.6",
  "targetStationId": "A01",
  "slotName": "UPROP_LAB_A",
  "userIndex": 0,
  "preconditions": {
    "capacity": 5,
    "countBeforeLoad": 3,
    "requiredSavedCount": 2,
    "requiredPriorSaveReturn": true
  },
  "expected": {
    "loadReturn": true,
    "countAfterLoad": 2
  },
  "observed": {
    "priorSaveReturn": null,
    "loadReturn": null,
    "countBeforeLoad": null,
    "countAfterLoad": null
  },
  "runStatus": "NOT_RUN"
}
```

Nếu Save trước đó trả false, ghi lỗi tại S2 và đánh dấu S4 chưa đủ tiền điều kiện; không lấy một slot cũ tình cờ tồn tại làm bằng chứng vừa lưu thành công. Nếu Load đúng kiểu nhưng sai ID/version hoặc count vượt sức chứa, giữ nguyên counter hiện tại và đối chiếu nhóm V/C; không bỏ kiểm tra để ép gate xanh.

## 9. Bộ source C++ tối thiểu

### 9.1. Quy ước dự án và file

Giả định game module tên **PropertyGallery**, nên export macro là `PROPERTYGALLERY_API`. Nếu dự án của bạn có tên khác, đổi macro này theo module thực; không đổi tên các lớp giữa các file một cách rời rạc.

Ba file đặt trong source của cùng game module:

```text
Source/PropertyGallery/ExhibitProgressSave.h
Source/PropertyGallery/PropertyDesk.h
Source/PropertyGallery/PropertyDesk.cpp
```

Game module cần các dependency thông thường `Core`, `CoreUObject`, `Engine`. Dự án C++ game chuẩn thường đã có chúng. Đối chiếu `Build.cs` đang có thay vì chép đè toàn bộ cấu hình module. Ví dụ không yêu cầu dependency Editor hay một plugin ngoài.

Giữ `*.generated.h` là include cuối trong mỗi header có kiểu phản chiếu. Khi thay đổi khai báo phản chiếu, nếu Editor còn biểu hiện kiểu cũ, hãy lưu công việc, đóng Editor và build lại target Editor của dự án trước khi kết luận specifier không hoạt động.

### 9.2. ExhibitProgressSave.h

Đây là **data transfer object**: chỉ chứa dữ liệu giá trị cần trao đổi với slot, không chứa Actor pointer, Component hay ảnh chụp UI. Các field cho Blueprint ghi được nhằm hỗ trợ dựng payload trong bài thử âm; không vì thế mà bộ đếm trong Actor trở thành ghi trực tiếp được.

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/SaveGame.h"
#include "ExhibitProgressSave.generated.h"

USTRUCT(BlueprintType)
struct PROPERTYGALLERY_API FExhibitProgress
{
    GENERATED_BODY()

    UPROPERTY(SaveGame, EditAnywhere, BlueprintReadWrite, Category="Exhibit|Save")
    int32 SchemaVersion = 1;

    UPROPERTY(SaveGame, EditAnywhere, BlueprintReadWrite, Category="Exhibit|Save")
    FName StationId = NAME_None;

    UPROPERTY(SaveGame, EditAnywhere, BlueprintReadWrite, Category="Exhibit|Save")
    int32 AcceptedCount = 0;
};

UCLASS(BlueprintType)
class PROPERTYGALLERY_API UExhibitProgressSave : public USaveGame
{
    GENERATED_BODY()

public:
    UPROPERTY(SaveGame, BlueprintReadWrite, Category="Exhibit|Save")
    FExhibitProgress Payload;

    UPROPERTY(Transient, BlueprintReadWrite, Category="Exhibit|Save")
    FString SessionDebug;
};
```

`SessionDebug` cố tình là dữ liệu tạm. Khi bạn tạo một SaveGame object và gán trường này, đừng mong nó được khôi phục từ slot. Nó cũng không được `APropertyDesk` dùng để quyết định gameplay.

### 9.3. PropertyDesk.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "PropertyDesk.generated.h"

class USceneComponent;
class UTextRenderComponent;

UCLASS(Blueprintable)
class PROPERTYGALLERY_API APropertyDesk : public AActor
{
    GENERATED_BODY()

public:
    APropertyDesk();

    virtual void OnConstruction(const FTransform& Transform) override;

    UFUNCTION(BlueprintCallable, Category="Exhibit|Actions")
    bool TryAccept(int32 Units);

    UFUNCTION(BlueprintCallable, Category="Exhibit|Persistence")
    bool SaveProgress(const FString& SlotName, int32 UserIndex);

    UFUNCTION(BlueprintCallable, Category="Exhibit|Persistence")
    bool LoadProgress(const FString& SlotName, int32 UserIndex);

    UFUNCTION(BlueprintCallable, Category="Exhibit|Presentation")
    void RefreshPresentation();

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Exhibit|Presentation")
    FText DisplayTitle = NSLOCTEXT("PropertyDesk", "DefaultTitle", "Exhibit Desk");

protected:
    virtual void BeginPlay() override;

private:
    bool IsConfigurationValid() const;
    bool CanOperate() const;
    static bool IsLabSlotRequestValid(const FString& SlotName, int32 UserIndex);

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Exhibit|Components",
        meta=(AllowPrivateAccess="true"))
    TObjectPtr<USceneComponent> SceneRoot;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Exhibit|Components",
        meta=(AllowPrivateAccess="true"))
    TObjectPtr<UTextRenderComponent> StatusText;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Exhibit|Config",
        meta=(AllowPrivateAccess="true", ClampMin="1", ClampMax="20"))
    int32 Capacity = 5;

    UPROPERTY(EditInstanceOnly, BlueprintReadOnly, Category="Exhibit|Config",
        meta=(AllowPrivateAccess="true"))
    FName StationId = NAME_None;

    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Transient,
        Category="Exhibit|Runtime", meta=(AllowPrivateAccess="true"))
    int32 AcceptedCount = 0;

    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Transient,
        Category="Exhibit|Runtime", meta=(AllowPrivateAccess="true"))
    bool bReady = false;
};
```

Không có `Tick` vì việc hiển thị chỉ cần cập nhật khi dữ liệu thay đổi. Không có hàm “Set Accepted Count” công khai. Nếu một tính năng tương lai cần hoàn tác, hãy thêm hành vi có tên và điều kiện rõ ràng, không mở toàn bộ property chỉ để tiện nối graph.

### 9.4. PropertyDesk.cpp

```cpp
#include "PropertyDesk.h"

#include "Components/SceneComponent.h"
#include "Components/TextRenderComponent.h"
#include "ExhibitProgressSave.h"
#include "Kismet/GameplayStatics.h"

APropertyDesk::APropertyDesk()
{
    PrimaryActorTick.bCanEverTick = false;

    SceneRoot = CreateDefaultSubobject<USceneComponent>(TEXT("SceneRoot"));
    SetRootComponent(SceneRoot.Get());

    StatusText = CreateDefaultSubobject<UTextRenderComponent>(TEXT("StatusText"));
    StatusText->SetupAttachment(SceneRoot.Get());
    StatusText->SetRelativeLocation(FVector(0.0f, 0.0f, 100.0f));
    StatusText->SetWorldSize(24.0f);
    StatusText->SetHorizontalAlignment(EHTA_Center);
}

void APropertyDesk::OnConstruction(const FTransform& Transform)
{
    Super::OnConstruction(Transform);
    RefreshPresentation();
}

void APropertyDesk::BeginPlay()
{
    Super::BeginPlay();

    AcceptedCount = 0;
    bReady = IsConfigurationValid();
    RefreshPresentation();

    if (!bReady)
    {
        UE_LOG(LogTemp, Warning,
            TEXT("PropertyDesk '%s': invalid config. StationId=%s Capacity=%d"),
            *GetName(), *StationId.ToString(), Capacity);
    }
}

bool APropertyDesk::IsConfigurationValid() const
{
    return !StationId.IsNone() && Capacity >= 1 && Capacity <= 20;
}

bool APropertyDesk::CanOperate() const
{
    return bReady
        && IsConfigurationValid()
        && AcceptedCount >= 0
        && AcceptedCount <= Capacity;
}

bool APropertyDesk::TryAccept(const int32 Units)
{
    if (!CanOperate() || Units <= 0 || Units > Capacity - AcceptedCount)
    {
        return false;
    }

    AcceptedCount += Units;
    RefreshPresentation();
    return true;
}

bool APropertyDesk::IsLabSlotRequestValid(
    const FString& SlotName, const int32 UserIndex)
{
    if (UserIndex != 0
        || !SlotName.StartsWith(TEXT("UPROP_LAB_"), ESearchCase::CaseSensitive)
        || SlotName.Len() <= 10
        || SlotName.Len() > 64)
    {
        return false;
    }

    for (const TCHAR Character : SlotName)
    {
        const bool bLetter =
            (Character >= TEXT('A') && Character <= TEXT('Z'))
            || (Character >= TEXT('a') && Character <= TEXT('z'));
        const bool bDigit =
            Character >= TEXT('0') && Character <= TEXT('9');

        if (!bLetter && !bDigit && Character != TEXT('_'))
        {
            return false;
        }
    }

    return true;
}

bool APropertyDesk::SaveProgress(
    const FString& SlotName, const int32 UserIndex)
{
    if (!CanOperate() || !IsLabSlotRequestValid(SlotName, UserIndex))
    {
        return false;
    }

    UExhibitProgressSave* Save = Cast<UExhibitProgressSave>(
        UGameplayStatics::CreateSaveGameObject(
            UExhibitProgressSave::StaticClass()));

    if (!IsValid(Save))
    {
        return false;
    }

    Save->Payload.SchemaVersion = 1;
    Save->Payload.StationId = StationId;
    Save->Payload.AcceptedCount = AcceptedCount;
    Save->SessionDebug = TEXT("Runtime-only diagnostic");

    return UGameplayStatics::SaveGameToSlot(Save, SlotName, UserIndex);
}

bool APropertyDesk::LoadProgress(
    const FString& SlotName, const int32 UserIndex)
{
    if (!CanOperate() || !IsLabSlotRequestValid(SlotName, UserIndex))
    {
        return false;
    }

    UExhibitProgressSave* Save = Cast<UExhibitProgressSave>(
        UGameplayStatics::LoadGameFromSlot(SlotName, UserIndex));

    if (!IsValid(Save))
    {
        return false;
    }

    const FExhibitProgress Candidate = Save->Payload;

    if (Candidate.SchemaVersion != 1
        || Candidate.StationId != StationId
        || Candidate.AcceptedCount < 0
        || Candidate.AcceptedCount > Capacity)
    {
        return false;
    }

    AcceptedCount = Candidate.AcceptedCount;
    RefreshPresentation();
    return true;
}

void APropertyDesk::RefreshPresentation()
{
    if (!IsValid(StatusText.Get()))
    {
        return;
    }

    StatusText->SetText(FText::Format(
        NSLOCTEXT("PropertyDesk", "StatusFormat",
            "{0}\nId: {1}\nAccepted: {2}/{3}"),
        DisplayTitle,
        FText::FromName(StationId),
        FText::AsNumber(AcceptedCount),
        FText::AsNumber(Capacity)));
}
```

### 9.5. Vì sao các chi tiết này tồn tại?

**Đặt lại ở BeginPlay:** bộ đếm thuộc phiên chơi, nên ví dụ khởi tạo rõ ràng thay vì chỉ trông đợi một giá trị còn sót trong Editor. `Transient` không có nghĩa biến tự trở về 0 sau mỗi lần gọi hàm.

**Kiểm tra trước phép trừ:** `CanOperate` xác nhận `0 <= AcceptedCount <= Capacity`. Với `Capacity <= 20`, `Capacity - AcceptedCount` là lượng chỗ còn lại nhỏ, hợp lệ. `TryAccept` so sánh yêu cầu với phần còn lại trước khi cộng, tránh cộng một đầu vào rất lớn rồi mới kiểm tra.

**Không cắt bớt âm thầm:** bảng còn 2 chỗ nhưng nhận yêu cầu 3 thì trả `false` và không tăng. Người gọi không được giả định `false` nghĩa “đã nhận được một ít”.

**Không sửa config khi Load:** sức chứa do nội dung hiện tại quyết định. Slot chỉ khôi phục bộ đếm nếu phù hợp nội dung đó. Một bảng đổi sức chứa có thể không còn nhận được save cũ; đây là chính sách từ chối có chủ ý, chưa phải cơ chế migration.

**Commit cuối cùng:** `Candidate` được đọc và kiểm tra đầy đủ trước khi gán `AcceptedCount`. Không có bước “reset về 0 cho chắc” rồi mới thử Load.

**Slot dành riêng cho lab:** hàm Actor chỉ nhận tên bắt đầu bằng `UPROP_LAB_`, có hậu tố, tối đa 64 ký tự, dùng chữ ASCII/chữ số/gạch dưới và `UserIndex=0`. Đây là giới hạn tự đặt cho bài tập, không phải quy tắc chung của mọi nền tảng Unreal. Nó giúp không dùng nhầm tên save khác khi thử.

**Đồng bộ, lượng dữ liệu nhỏ:** code dùng API save/load đồng bộ để thấy rõ đường đi dữ liệu. Không mở rộng nguyên xi thành autosave lớn trong lúc gameplay nhạy hiệu năng. Nếu chuyển sang bất đồng bộ, cần thiết kế lifetime, callback và ảnh chụp dữ liệu riêng; pointer cục bộ trong luồng đồng bộ này không phải mẫu giữ object qua latent action.

**Không dùng text làm dữ liệu:** `StatusText` chỉ trình bày. Save lấy `AcceptedCount`, không parse chuỗi “Accepted: 2/5” để suy ngược gameplay.

## 10. Dựng cảnh và graph thử nghiệm

### 10.1. Dựng hai instance

Sau khi bạn tự build thành công:

1. Tạo Blueprint con của `APropertyDesk` tên `BP_PropertyDesk`.
2. Mở Class Defaults; đặt `Capacity=5`, `DisplayTitle="Exhibit Desk"`.
3. Đặt hai instance trong một level thử nghiệm; đổi Actor Label để dễ chọn thành `Desk_A` và `Desk_B`.
4. Trên Details của instance A, đặt `StationId=A01`; trên B đặt `StationId=B01`.
5. Đổi `DisplayTitle` riêng của A thành “Room A”. Không tạo override không cần thiết trên B.
6. Đặt hai bảng cách nhau để đọc được text; xoay Actor/camera cho mặt chữ hướng về góc nhìn.
7. Lưu level trước khi chạy thử.

Actor Label chỉ giúp người làm nội dung phân biệt trong Editor. Hợp đồng Load dùng `StationId`, không dùng label và không dùng tên UObject tự sinh.

Mẫu chỉ kiểm tra ID không rỗng, **không tự bảo đảm ID duy nhất trên toàn level**. Nếu bạn nhân bản A rồi quên đổi `StationId`, cả hai có thể nhận cùng payload. Quy trình nội dung hoặc validator riêng phải xử lý tính duy nhất khi dự án lớn hơn.

### 10.2. Tạo bộ điều khiển graph đơn giản

Dùng Level Blueprint của level lab:

1. Chọn từng Actor trong level rồi tạo reference tương ứng trong graph.
2. Đặt tên comment rõ `Desk_A` và `Desk_B`; không dùng `Get All Actors Of Class -> Get(0)`.
3. Dùng phím thử nghiệm hoặc Custom Event được gọi từ graph để thực hiện từng thao tác. Nếu dùng input bàn phím trong level, kiểm tra cửa sổ PIE đang có focus.
4. Trước mỗi thao tác trên reference, đi qua `Is Valid`.
5. Sau mỗi lời gọi, `Print String` ít nhất tên ca thử, return value và `AcceptedCount` đọc từ **chính target đó**.
6. Chạy các bước Save và Load sau khi `BeginPlay` của bảng đã hoàn tất; đừng dựa vào thứ tự `BeginPlay` giữa các Actor. Có thể dùng input do người thử bấm sau khi PIE bắt đầu.

Tên node có thể được Unreal tách khoảng trắng: `Try Accept`, `Save Progress`, `Load Progress`, `Refresh Presentation`. Tìm từ target pin kiểu `PropertyDesk` sẽ giảm nguy cơ chọn hàm khác tên gần giống.

Đối với thao tác Save → tăng thêm → Load, phải nối execution pin theo đúng thứ tự. Không chỉ xếp ba node gần nhau rồi coi như chúng đã chạy tuần tự.

## 11. Ma trận quan sát Editor và Blueprint

Trước khi thao tác runtime, tự điền cột “thực tế”. Nếu giao diện có bộ lọc làm ẩn inherited property, hãy kiểm tra category và tùy chọn hiển thị inherited members trước.

| Mã | Vị trí quan sát/thao tác | Kỳ vọng theo khai báo | Thực tế |
|---|---|---|---|
| E1 | Class Defaults, Capacity | Cho chỉnh trong khoảng biên tập | Chưa chạy |
| E2 | Details instance, Capacity | Không cho chỉnh trực tiếp tại instance | Chưa chạy |
| E3 | Class Defaults, StationId | Không cho cấu hình như default của class | Chưa chạy |
| E4 | Details instance, StationId | Cho đặt A01/B01 | Chưa chạy |
| E5 | Title ở defaults và instance | Có thể chỉnh ở hai ngữ cảnh | Chưa chạy |
| E6 | Graph đọc AcceptedCount | Có đường Get property | Chưa chạy |
| E7 | Graph đặt AcceptedCount trực tiếp | Không có Set property hợp lệ theo quyền này | Chưa chạy |
| E8 | Graph gọi TryAccept | Có node gọi hành vi | Chưa chạy |
| E9 | Details của runtime instance, AcceptedCount | Quan sát được, không phải ô nhập cấu hình | Chưa chạy |
| E10 | Property StatusText | Không thay trực tiếp tham chiếu theo Visible/ReadOnly | Chưa chạy |

Nếu E7 không đúng, kiểm tra bạn có tạo thêm một Blueprint variable trùng tên hay đang xem một class khác không. Đừng sửa C++ sang public rồi kết luận mọi thứ đã được giải quyết.

**Lưu ý về default cũ:** sau một lần thay constructor C++, Blueprint asset đã lưu có thể còn giữ override. Dùng nút reset-to-default có chủ đích trên field của lab hoặc tạo Blueprint lab mới để phân biệt giá trị constructor với dữ liệu đã lưu. Không reset hàng loạt asset của dự án chỉ để thử bài này.

## 12. Ca thử runtime có đầu vào và kết quả rõ ràng

Các nhóm dưới đây độc lập. Khi đề ghi “PIE mới”, dừng lần trước và bắt đầu lại, giữ `Capacity=5`, A là `A01`, B là `B01` trừ khi có ghi khác.

### 12.1. Nhóm R: quyền sửa và ranh giới sức chứa

PIE mới, cả hai bảng đã sẵn sàng:

| Bước | Target và lời gọi | Return kỳ vọng | A sau bước | B sau bước |
|---|---|---|---:|---:|
| R1 | Quan sát sau BeginPlay | Không có lời gọi | 0 | 0 |
| R2 | A.TryAccept(2) | true | 2 | 0 |
| R3 | A.TryAccept(-1) | false | 2 | 0 |
| R4 | A.TryAccept(0) | false | 2 | 0 |
| R5 | A.TryAccept(4) | false | 2 | 0 |
| R6 | A.TryAccept(3) | true | 5 | 0 |
| R7 | A.TryAccept(1) | false | 5 | 0 |
| R8 | B.TryAccept(1) | true | 5 | 1 |

R5 kiểm tra chính sách toàn bộ-hoặc-không. A còn 3 chỗ nên yêu cầu 4 bị từ chối, không biến A thành 5.

Có thể thử thêm `TryAccept(2147483647)` trên A ở trạng thái 2. Kỳ vọng là `false`, bộ đếm vẫn 2, vì hàm so sánh với phần còn lại trước khi cộng. Đây là giá trị `int32` hợp lệ, không yêu cầu tràn số ở đầu vào.

### 12.2. Nhóm S: lưu một ảnh chụp và nạp có chủ đích

PIE mới; dùng **slot lab riêng `UPROP_LAB_A`**, `UserIndex=0`. Ghi slot này sẽ thay nội dung thử nghiệm cũ cùng tên. Không dùng slot đang phục vụ gameplay thật.

| Bước | Thao tác | Điều kiện/kỳ vọng |
|---|---|---|
| S1 | A.TryAccept(2) | true, A=2 |
| S2 | A.SaveProgress("UPROP_LAB_A", 0) | Chỉ tiếp tục khẳng định save thành công nếu return true |
| S3 | A.TryAccept(1) | true, A=3 |
| S4 | A.LoadProgress("UPROP_LAB_A", 0) | Nếu S2 thành công và slot đọc được: true, A=2 |
| S5 | A.LoadProgress cùng slot lần nữa | true, A vẫn 2; không cộng thêm 2 |
| S6 | B.TryAccept(1) | true, B=1 |
| S7 | B.LoadProgress("UPROP_LAB_A", 0) | false do ID khác, B vẫn 1 |

Nếu S2 trả `false`, không ghi báo cáo “đã lưu được 2”. Hãy ghi thất bại của API, giữ số liệu runtime và kiểm tra môi trường lưu trước khi diễn giải S4. Return `false` của mẫu là kết quả chung; nó chưa phân loại hết lỗi I/O, sai kiểu và sai dữ liệu.

Sau S4 thành công:

1. Dừng PIE.
2. Bắt đầu PIE mới.
3. Quan sát A=0 trước khi bạn gọi Load.
4. Gọi Load trên A với slot lab đó.
5. Nếu slot hợp lệ và đọc được, A mới trở thành 2.

Điều này phân biệt “file còn trên thiết bị” với “Actor đã tự khôi phục”. Ví dụ không gọi Load trong `BeginPlay` nên không có tự khôi phục.

### 12.3. Nhóm F: cấu hình thiếu và slot không hợp lệ

Độc lập với nhóm trước:

| Ca | Dữ kiện ban đầu | Thao tác | Kỳ vọng |
|---|---|---|---|
| F1 | Instance C có StationId=None | Bắt đầu PIE rồi TryAccept(1) | bReady=false, count=0, trả false |
| F2 | A hợp lệ, count=2 | SaveProgress("", 0) | false, count vẫn 2 |
| F3 | A hợp lệ, count=2 | LoadProgress("UPROP_LAB_A", 1) | false theo giới hạn lab, count vẫn 2 |
| F4 | A hợp lệ, count=2 | LoadProgress("OtherGameSave", 0) | false trước thao tác đọc, count vẫn 2 |
| F5 | A hợp lệ, count=2 | LoadProgress("UPROP_LAB_BAD/NAME", 0) | false do tên slot lab không hợp lệ |

Đừng dùng F4 để suy ra slot có tồn tại hay không. Hàm đã từ chối yêu cầu từ bước kiểm tra tên.

### 12.4. Nhóm V: payload bị từ chối mà không phá trạng thái

Để tự thử validator mà không sửa trực tiếp bộ đếm:

1. Ở một graph lab, gọi `Create Save Game Object` với class `ExhibitProgressSave`.
2. Cast kết quả đúng kiểu, tạo `FExhibitProgress` bằng node Make Struct.
3. Điền ba field theo bảng bên dưới, gán vào `Payload`.
4. Dùng node `Save Game to Slot` của `GameplayStatics` để ghi **slot riêng `UPROP_LAB_BAD`**, user 0. Đây là API trực tiếp phục vụ dựng dữ liệu thử, không phải gọi `A.SaveProgress`.
5. Chỉ thử Load sau khi node Save báo thành công.
6. Đặt A ở trạng thái 2 trước mỗi ca bằng PIE mới và `TryAccept(2)`.

Các ca độc lập, không cộng dồn:

| Ca | SchemaVersion | StationId trong payload | AcceptedCount trong payload | A.LoadProgress kỳ vọng | A sau Load |
|---|---:|---|---:|---|---:|
| V1 | 2 | A01 | 1 | false | 2 |
| V2 | 1 | B01 | 1 | false | 2 |
| V3 | 1 | A01 | -1 | false | 2 |
| V4 | 1 | A01 | 6 | false | 2 |
| V5 | 1 | A01 | 4 | true | 4 |

Đừng gán `Candidate` từng field vào Actor trước khi kiểm tra. V1–V4 phải giữ nguyên cả trạng thái đang có, không chuyển sang 0 và không nhận một phần payload.

Nếu bạn còn muốn kiểm tra `Transient` của `SessionDebug`: gán chuỗi “Only this session” trước khi gọi API Save trong graph lab; sau đó Load vào **một SaveGame object mới**, cast đúng kiểu và quan sát `SessionDebug` không được khôi phục từ giá trị vừa ghi. Đọc lại object cũ còn trong bộ nhớ không phải phép thử serialization.

### 12.5. Nhóm C: cấu hình thay đổi sau khi có save

Độc lập: trước hết tạo thành công slot của A với `AcceptedCount=2` và `Capacity=5`.

1. Dừng PIE.
2. Đổi `Capacity` trong Class Defaults của BP lab thành 1.
3. Bắt đầu PIE mới; A khởi tạo count=0.
4. Gọi Load slot đã lưu count=2.

Kỳ vọng `false`, A vẫn 0 vì `2 > 1`. Không có clamp tự động về 1 trong hợp đồng hiện tại. Khôi phục `Capacity=5` cho các bài thử khác.

Nếu bạn chọn chính sách migration “giới hạn về sức chứa mới”, đó là một thay đổi thiết kế cần dữ liệu kiểm thử và thông báo cho người chơi, không chỉ sửa một specifier.

## 13. Đọc code như một hợp đồng bảo vệ trạng thái

Một review ngắn của `TryAccept` nên trả lời được:

- Giá trị nào là dữ liệu đầu vào không tin cậy? `Units`.
- Giá trị nào là cấu hình đã chọn trước? `Capacity`, `StationId`.
- Trạng thái nào được bảo vệ? `AcceptedCount`.
- Điều kiện từ chối có chạy trước phép cộng không? Có.
- Trạng thái có thay đổi khi trả `false` không? Không trong triển khai này.
- Có hai đường khác nhau cùng viết trạng thái không? Có: tiếp nhận hợp lệ và Load hợp lệ; cả hai đều có kiểm tra.

Còn review `LoadProgress` cần tách ba tầng:

1. **Yêu cầu**: tên slot và user index phù hợp phạm vi lab.
2. **Đọc/giải kiểu**: lấy được đối tượng đúng subclass `USaveGame`.
3. **Ngữ nghĩa**: phiên bản, định danh và phạm vi count hợp lệ.

Một file đọc được chưa chắc là trạng thái đúng của Actor hiện tại. Ngược lại, `BlueprintReadOnly` không thay thế bất kỳ tầng kiểm tra Load nào.

Dữ liệu save local không phải một nguồn đáng tin cậy để xác nhận quyền lợi trong game online. Ví dụ này là lab local; nó không giải quyết server authority, xác thực dữ liệu, chống sửa file, xung đột cloud save hay tiến trình ghi bị gián đoạn.

## 14. Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả | Cách kiểm tra hoặc sửa cụ thể |
|---|---|---|
| Chỉ gắn `EditAnywhere` rồi tìm node Get/Set trong Blueprint | Quyền sửa ở Editor không tự mở quyền graph; field có thể chưa xuất hiện theo cách mong muốn | Chọn quyền graph riêng: `BlueprintReadOnly` để đọc hoặc API hành vi để thay đổi |
| Gắn cả `VisibleAnywhere` và `EditAnywhere` | Hai nhóm specifier có ý định loại trừ nhau; khai báo phản chiếu không hợp lệ | Giữ một chính sách Editor: Component của mẫu dùng `VisibleAnywhere`, title dùng `EditAnywhere` |
| Mở `BlueprintReadWrite` cho counter để debug | Graph có thể gán 999, bỏ qua kiểm tra sức chứa | Giữ `BlueprintReadOnly`; đọc counter để debug và gọi `TryAccept` để đề nghị tăng |
| Kết luận private nên Blueprint chắc chắn không thấy | Bỏ qua specifier/metadata phơi bày có chủ đích; review sai API công khai cho graph | Đọc cả `BlueprintReadOnly` và `AllowPrivateAccess`; C++ bên ngoài vẫn không được gán field private |
| Cho rằng ReadOnly làm Component đích bất biến | Quyền thay tham chiếu khác quyền gọi method trên đối tượng; graph vẫn có thể thay trạng thái đích | Review method graph còn gọi được; nếu chỉ cần chữ, không phơi Component mà trả `FText` qua getter |
| Bỏ kiểm tra Load vì có `ClampMax` | Ràng buộc nhập trong Editor không bảo vệ dữ liệu slot; count sai có thể phá invariant | Kiểm tra version/ID/count trên `Candidate` trước phép gán vào Actor |
| Đánh dấu `SaveGame` trên Actor rồi chờ tự khôi phục | Tag không gọi I/O, không chọn receiver; PIE mới vẫn bắt đầu count=0 theo source | Tạo payload, sao chép dữ liệu, gọi Save/Load và kiểm tra return đúng thứ tự |
| Chỉ bỏ cờ `SaveGame` để loại field khỏi slot | Serializer mặc định dùng trong bài không lọc theo riêng cờ này; dữ liệu ngoài ý muốn vẫn có thể được ghi | Giữ DTO nhỏ, chỉ sao chép field cần lưu; dùng `Transient` cho `SessionDebug` đúng mục đích |
| Thấy TextRender đúng rồi kết luận trạng thái đúng | Text có thể cũ hoặc thuộc instance khác, che việc kiểm tra sai target | In tên ca, target, return và `AcceptedCount` của chính target; không parse text UI làm nguồn save |
| Reset counter trước khi thử Load | Nếu đọc/validate thất bại, trạng thái tốt ban đầu đã bị mất | Đọc vào biến tạm, kiểm tra hết rồi commit một lần; V1–V4 phải giữ A=2 |
| Dùng Actor Label làm khóa save | Label phục vụ biên tập và dễ đổi; payload có thể mất ánh xạ receiver | Dùng `StationId` ổn định theo hợp đồng riêng; không dùng tên UObject tự sinh thay ID |
| Duplicate Actor mà giữ nguyên StationId | Hai receiver có thể cùng nhận một payload; source không tự quét toàn level phát hiện trùng | Đổi ID khi duplicate và rà tính duy nhất A01/B01 trong level lab |
| Đọc lại SaveGame object cũ để chứng minh đã Load | Chỉ nhìn dữ liệu còn trong bộ nhớ nên chưa kiểm tra đọc slot | Dùng `LoadGameFromSlot` để lấy object mới rồi cast/đối chiếu; thử lại ở PIE mới |
| Set `DisplayTitle` nhưng TextRender vẫn cũ | Property không tự gọi `RefreshPresentation` ở mọi đường Set graph | Sau Set gọi Refresh; hoặc dùng setter cập nhật field và presentation cùng chỗ |
| Chỉ khai báo UPROPERTY rồi dùng Component ngay | Phản chiếu không tạo subobject; pointer chưa được khởi tạo có thể không hợp lệ | Tạo bằng `CreateDefaultSubobject` trong constructor như source và kiểm tra `IsValid` trước dùng |
| Đổi source nhưng UI vẫn thể hiện hợp đồng cũ | Reflection hoặc asset override cũ, chọn nhầm class/world làm quan sát sai | Kiểm tra target và class; lưu công việc, đóng Editor rồi build target Editor, reset riêng field lab khi có chủ đích |

Không “sửa lỗi” bằng cách mở tất cả field thành public và BlueprintReadWrite. Cách đó có thể làm biến xuất hiện nhưng khiến hợp đồng dữ liệu yếu hơn.

## 15. Bài thực hành

Mỗi bài dưới đây dùng dữ kiện riêng, không lấy trạng thái cuối bài trước. Viết kết quả trước khi mở phần đáp án.

### Bài 1: chọn specifier cho ba vai trò

Một quầy mới có:

- `DefaultMessage`: designer chỉnh được ở Blueprint class, không muốn override từng instance.
- `DeskCode`: chỉ chỉnh trên Actor đã đặt.
- `ProcessedCount`: runtime cập nhật qua hàm; Blueprint chỉ đọc và Details instance chỉ xem.

Hãy chọn nhóm `Edit/Visible` và quyền Blueprint cho từng field. Cả ba field đều để C++ `private`. Giải thích khi nào cần `AllowPrivateAccess`.

### Bài 2: tính chuỗi tiếp nhận

Một bảng độc lập có `Capacity=7`, ID hợp lệ, count=0. Chạy lần lượt:

```text
TryAccept(3)
TryAccept(5)
TryAccept(-2)
TryAccept(4)
TryAccept(1)
```

Ghi return và count sau từng bước theo chính sách toàn bộ-hoặc-không.

### Bài 3: nạp payload không phá trạng thái

Một bảng ID `R02` có sức chứa 4, count hiện tại 3. Giả sử API đọc slot thành công và trả đúng class. Với mỗi payload độc lập sau, kết quả Load là gì?

1. `{Version=1, Id=R02, Count=2}`.
2. `{Version=1, Id=R03, Count=2}`.
3. `{Version=2, Id=R02, Count=2}`.
4. `{Version=1, Id=R02, Count=5}`.
5. `{Version=1, Id=R02, Count=-1}`.

Mỗi ca đều bắt đầu count=3.

### Bài 4: sửa một thiết kế lưu sai

Một người viết:

```cpp
UPROPERTY(SaveGame, BlueprintReadWrite)
int32 AcceptedCount;
```

trên Actor rồi nói: “Chỉ cần dừng Play và Play lại, Unreal sẽ nạp counter; trường khác không có SaveGame sẽ không bao giờ bị ghi”.

Nêu ít nhất bốn bước còn thiếu hoặc kết luận sai. Không cần viết hệ thống save mới.

### Bài 5: thiết kế API cho tiêu đề

Với source chính, Blueprint Set `DisplayTitle` thành “Room Blue” sau BeginPlay nhưng chữ trên bảng vẫn cũ. Bộ đếm không đổi. Giải thích nguyên nhân và nêu hai thiết kế khắc phục; một thiết kế giữ property ghi trực tiếp, một thiết kế không cho graph gán trực tiếp.

### Bài 6: tham chiếu và GC

Bạn có một field lưu `UObject` trong một lớp `UCLASS`:

```cpp
TObjectPtr<UMyLabelData> CachedLabel;
```

Sau đó dùng object này qua nhiều frame. Vì sao chỉ đổi raw pointer thành `TObjectPtr` chưa đủ để kết luận lifetime an toàn? Đề xuất khai báo cho tham chiếu mạnh được phản chiếu, rồi nêu một điều khai báo đó vẫn không bảo đảm.

### Bài 7: phân biệt dữ liệu còn trên đĩa và dữ liệu đang áp dụng

Một slot lab của A đã lưu thành công count=4. Dừng PIE, chạy lại với cấu hình không đổi. Trong source chính không có đoạn tự Load.

1. Counter của A ngay sau BeginPlay là mấy?
2. Gọi Load hợp lệ thành công thì counter là mấy?
3. Xét một lần PIE mới khác, chưa nhận vật phẩm và chưa Load thành công: nếu lần đọc slot thất bại trước commit, counter là mấy?
4. Vì sao không được kết luận `Transient` đã xóa file save?

### Bài 8: thay đổi yêu cầu sức chứa

Designer muốn mỗi instance có sức chứa riêng, còn Blueprint vẫn không được Set Capacity trực tiếp. Cần đổi specifier nào? Các kiểm tra runtime và bài thử Save/Load nào vẫn phải giữ? Vì sao không chỉ đổi field thành BlueprintReadWrite?

## 16. Đáp án để tự đối chiếu

<details>
<summary>Đáp án bài 1: quyền theo vai trò</summary>

Một lựa chọn phù hợp:

- `DefaultMessage`: `EditDefaultsOnly, BlueprintReadOnly` nếu graph cần đọc; nếu không cần graph thì bỏ quyền Blueprint.
- `DeskCode`: `EditInstanceOnly, BlueprintReadOnly` nếu graph cần đọc.
- `ProcessedCount`: `VisibleInstanceOnly, BlueprintReadOnly, Transient` cho trường hợp trạng thái phiên chơi tương tự ví dụ.

Vì field private nhưng được chủ động phơi ra graph, dùng `meta=(AllowPrivateAccess="true")` cho những field có quyền Blueprint tương ứng. Private vẫn giữ hiệu lực với C++ bên ngoài lớp. Nếu không phơi field trực tiếp, có thể giữ private và cung cấp getter phù hợp.

</details>

<details>
<summary>Đáp án bài 2: không nhận một phần</summary>

| Lời gọi | Return | Count sau |
|---|---|---:|
| 3 | true | 3 |
| 5 | false | 3 |
| -2 | false | 3 |
| 4 | true | 7 |
| 1 | false | 7 |

Ở bước yêu cầu 5, chỉ còn 4 chỗ nên cả yêu cầu bị từ chối. Số âm không phải cách trừ count.

</details>

<details>
<summary>Đáp án bài 3: chỉ commit payload hợp lệ</summary>

1. true, count=2.
2. false, count=3 vì sai ID.
3. false, count=3 vì sai version.
4. false, count=3 vì vượt sức chứa.
5. false, count=3 vì âm.

Không ca thất bại nào đặt lại count về 0. Không lấy count=2 của ca 1 làm đầu vào ca 2.

</details>

<details>
<summary>Đáp án bài 4: tag không tự thực hiện quy trình lưu</summary>

Còn thiếu việc chọn và tạo SaveGame object/payload, sao chép dữ liệu, chọn slot/user, gọi API Save và kiểm tra kết quả; khi nạp cần gọi API Load, kiểm tra kiểu, phiên bản, receiver và giá trị rồi áp dụng.

Dừng Play không phải lệnh Save, và chạy PIE lại không tự gọi Load trong code đã cho. Cờ SaveGame không phải bộ lọc duy nhất của SaveGameToSlot mặc định. Cuối cùng, cho graph ghi trực tiếp AcceptedCount tạo đường bỏ qua invariant nên không phù hợp thiết kế counter của bài.

</details>

<details>
<summary>Đáp án bài 5: property không phải binding tự động</summary>

Set Title chỉ thay dữ liệu property; source không có setter hay binding tự chạy khi mọi phép gán graph xảy ra.

- Giữ ReadWrite: quy ước sau Set Title phải gọi RefreshPresentation; cần thử đường nào có thể quên lời gọi.
- Siết API: đổi property sang BlueprintReadOnly và cung cấp SetDisplayTitle(NewTitle) có kiểm tra cần thiết, gán field rồi gọi RefreshPresentation bên trong. Mọi graph dùng phương thức đó.

Không dùng Tick chỉ để che việc thiếu đường cập nhật. Thay title không được làm reset counter.

</details>

<details>
<summary>Đáp án bài 6: phản chiếu và lifetime vẫn là hai việc cần xem</summary>

Field đang không được đánh dấu UPROPERTY nên không thể chỉ dựa vào TObjectPtr để khẳng định nó là tham chiếu mạnh được GC theo dõi từ đối tượng chứa.

Một khai báo thường dùng nếu muốn giữ mạnh:

```cpp
UPROPERTY(Transient)
TObjectPtr<UMyLabelData> CachedLabel;
```

Đối tượng chứa cũng phải có lifetime hợp lệ; object đích phải được tạo đúng cách. Khai báo không tự tạo UMyLabelData, không làm thread bất kỳ truy cập an toàn và không biến dữ liệu tạm thành save qua nhiều phiên. Nếu thứ cần giữ chỉ là cache không sở hữu, hãy cân nhắc weak reference thay vì giữ mạnh mà không xét nhu cầu.

</details>

<details>
<summary>Đáp án bài 7: file tồn tại không đồng nghĩa trạng thái đã áp dụng</summary>

1. Count=0 do BeginPlay của source chính.
2. Count=4 nếu Load thành công và payload qua kiểm tra.
3. Count=0 nếu chưa có thao tác nào khác, vì thất bại trước commit giữ nguyên trạng thái hiện tại.
4. Transient của counter không phải thao tác xóa slot. Slot là kết quả của API lưu trước đó, còn counter runtime là một bản dữ liệu khác.

Nếu trước Load bạn đã tiếp nhận 1 vật phẩm, Load thất bại phải giữ 1, không phải luôn trở về 0.

</details>

<details>
<summary>Đáp án bài 8: đổi quyền Editor, không mở đường ghi gameplay</summary>

Có thể đổi Capacity thành EditInstanceOnly nếu chỉ muốn cấu hình trên instance; hoặc EditAnywhere nếu muốn cả default và override. Giữ BlueprintReadOnly và private nếu hợp đồng graph không thay đổi.

Vẫn phải giữ kiểm tra sức chứa 1..20, count trong khoảng, yêu cầu không vượt phần còn lại, kiểm tra payload theo sức chứa hiện tại và chính sách ID/version. Bổ sung thử A có capacity=3, B=7; payload count=5 của A phải bị từ chối dù 5 phù hợp sức chứa của B.

BlueprintReadWrite giải quyết một quyền khác và tạo đường ghi bỏ qua các quy tắc; nó không phải điều kiện cần cho designer chỉnh Details.

</details>

## 17. Câu hỏi tự kiểm tra

1. Vì sao `EditAnywhere` không bảo đảm Blueprint có node Set?
2. `VisibleInstanceOnly` có đồng nghĩa C++ không thể ghi field không?
3. `BlueprintReadOnly` có ngăn hàm `TryAccept` thay counter không?
4. Vì sao `StatusText` chỉ đọc vẫn không có nghĩa Component đích bất biến?
5. `Transient` có loại field khỏi phản chiếu và GC không?
6. Vì sao `SaveGame` trên Actor chưa đủ tạo khả năng tiếp tục trò chơi?
7. Trong source, bộ phận nào thực sự chọn dữ liệu đưa vào slot?
8. Khi Load đúng class nhưng sai `StationId`, trạng thái hiện tại phải thế nào?
9. Hai Actor trùng ID có được source tự phát hiện toàn level không?
10. Sự khác nhau giữa “có expectation” và “đã đo được kết quả” trong báo cáo thực hành là gì?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Specifier Editor và specifier graph giải quyết hai cổng truy cập khác nhau.
2. Không; đây là chính sách quan sát trong property window theo phạm vi instance.
3. Không; hàm C++ hợp lệ vẫn có thể cập nhật trạng thái theo quy tắc.
4. ReadOnly của tham chiếu không tự cấm mọi method hoặc property của đối tượng đích.
5. Không; field vẫn là property phản chiếu. Transient không đồng nghĩa weak reference.
6. Chưa có quy trình tạo payload, ghi/đọc slot, xác định receiver và áp dụng dữ liệu.
7. Đoạn sao chép ba field vào UExhibitProgressSave trong SaveProgress.
8. Load trả false và không sửa count hiện tại.
9. Không; ví dụ chỉ kiểm tra không phải None và khớp với receiver.
10. Expectation là đặc tả dự đoán từ code; kết quả thực tế chỉ được ghi sau lần chạy cụ thể và cần điều kiện, return value, đối tượng quan sát.

</details>

## 18. Checklist nghiệm thu bài thực hành

- [ ] Dự án và tài liệu tham chiếu đang đối chiếu UE 5.6, không ngầm đổi sang phiên bản mới hơn.
- [ ] Macro export khớp game module; mỗi generated header đặt cuối danh sách include của header đó.
- [ ] Component được tạo trong constructor, không chỉ có field con trỏ.
- [ ] Capacity chỉnh ở class defaults theo source gốc; StationId chỉnh tại instance.
- [ ] Hai Actor lab có ID khác nhau và graph giữ đúng reference.
- [ ] Bộ đếm không có đường Set trực tiếp từ graph.
- [ ] Cấu hình runtime được kiểm tra bằng code, không chỉ metadata.
- [ ] Các ca âm/0/vượt chỗ còn lại giữ nguyên count.
- [ ] Mỗi ca độc lập có trạng thái đầu được ghi rõ; không cộng dồn ngoài đề.
- [ ] Chỉ báo Save thành công sau return true của API.
- [ ] Load kiểm tra class, version, ID và miền giá trị trước commit.
- [ ] Load thất bại không reset hoặc ghi một phần trạng thái.
- [ ] Payload không chứa Actor/Component pointer và không dùng text UI làm nguồn dữ liệu.
- [ ] Đã phân biệt dữ liệu tạm, cấu hình asset/level và dữ liệu slot.
- [ ] Không coi SaveGame flag là bộ lọc tự động duy nhất của SaveGameToSlot.
- [ ] Slot thử nghiệm có tên riêng; không thử đè save phục vụ gameplay thật.
- [ ] Mỗi gate có kỳ vọng và bằng chứng riêng; giữ `NOT_RUN` cùng actual `null` khi chưa chạy, không suy ra PASS từ bảng đáp án.
- [ ] Không kết luận bài lab này đã giải quyết migration, multiplayer authority hay autosave production.

**Ghi nhớ:** Điểm cần giữ lại không phải một tổ hợp macro để chép cho mọi biến. Đó là khả năng viết ra hợp đồng dữ liệu trước: **cấu hình ở đâu, graph thấy gì, ai được thay trạng thái và lần lưu thực sự mang theo những giá trị nào**.

## 19. Tài liệu tham khảo

Các liên kết được ghim tham số UE 5.6. Nếu trang đích tự chuyển version trong trình duyệt, chọn lại 5.6 trước khi đối chiếu signature và hành vi.

1. [Epic: Properties](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties?application_version=5.6): tra ý nghĩa nhóm Edit/Visible và các property specifier; không chọn theo tên nghe có vẻ “mạnh nhất”.
2. [Epic: Exposing Gameplay Elements to Blueprints](https://dev.epicgames.com/documentation/en-us/unreal-engine/exposing-gameplay-elements-to-blueprints-visual-scripting-in-unreal-engine?application_version=5.6): đối chiếu quyền graph và API gọi hành vi.
3. [Epic: Metadata Specifiers](https://dev.epicgames.com/documentation/en-us/unreal-engine/metadata-specifiers-in-unreal-engine?application_version=5.6): phân biệt trợ giúp biên tập với điều kiện runtime.
4. [Epic: Object Pointers](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6): chọn tham chiếu UObject theo lifetime và nhu cầu nắm giữ.
5. [Epic: Saving and Loading Your Game](https://dev.epicgames.com/documentation/en-us/unreal-engine/saving-and-loading-your-game-in-unreal-engine?application_version=5.6): hiểu luồng SaveGame object và chuyển dữ liệu giữa gameplay với bộ nhớ lưu.
6. [Epic: GameplayStatics API, Save Game to Slot](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/GameplayStatics?application_version=5.6#unreal.GameplayStatics.save_game_to_slot): đối chiếu lưu ý serializer không dùng SaveGame flag làm bộ lọc. Trang API này trình bày binding Python của cùng thao tác; bài học không yêu cầu cài hoặc chạy Python.
