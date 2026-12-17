# Phân biệt thay đổi có thể thử bằng Live Coding với thay đổi cần build lại

> **Trọng tâm:** Đừng chọn cách biên dịch chỉ vì file có đuôi `.cpp` hay `.h`. Hãy xét thứ thay đổi: thân hàm, dữ liệu mặc định, cấu trúc lớp, reflection hay cấu hình module. Live Coding giúp rút ngắn vòng thử, nhưng một thông báo patch thành công chưa chứng minh trò chơi đang dùng đúng mã và đúng dữ liệu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân loại một thay đổi theo tác động thay vì theo phần mở rộng của file.
2. Chọn Live Coding cho một phép thử thân hàm có phạm vi nhỏ và chọn build khi Editor đã đóng cho một thay đổi cấu trúc.
3. Phân biệt mã mới với instance cũ, class default và giá trị đã được chỉnh trong level hoặc Blueprint.
4. Thu bằng chứng riêng cho kết quả build, phiên PIE, phiên bản logic và giá trị runtime.
5. Dừng thí nghiệm, hoàn tác đúng thay đổi và tái lập một baseline đáng tin mà không xóa dữ liệu bừa bãi.

Bài học dùng **Unreal Engine 5.6 trên Windows**, dự án C++ chạy bằng Unreal Editor và Play In Editor (PIE). Tình huống là một phòng triển lãm giả lập, không có mạng hay dữ liệu người dùng. Ta viết một Actor phát nhịp log để quan sát phiên bản công thức tính điểm. Kỹ năng này phục vụ vòng lặp phát triển gameplay C++ và Blueprint trước khi kiểm thử, đo hiệu năng và đóng gói trò chơi.

**Trạng thái minh họa:** Mã và quy trình dưới đây là bài thực hành được thiết kế để người học tự chạy. Không có phiên Unreal Editor, lần build hay kết quả PIE nào được thực thi để tạo bài này. Mọi log có nhãn “dự kiến” đều không phải bằng chứng đã chạy thành công.

## 1. Bối cảnh và điều kiện bắt đầu

Bạn cần một dự án C++ dùng UE 5.6 có thể build Editor target bằng bộ công cụ đã cấu hình cho phiên bản này. Biết tạo lớp Actor, đặt Actor vào level và mở Output Log. Bài không hướng dẫn cài compiler, nâng phiên bản engine hoặc sửa lỗi toolchain.

### Tạo vùng thực hành độc lập

Không thực hiện lần thử đầu trong dự án đang sản xuất hoặc level duy nhất chưa sao lưu.

- Dùng một dự án C++ thử nghiệm riêng tên `GalleryLab`, hoặc tạo bản sao độc lập của dự án mẫu đã có quyền sử dụng.
- Nếu sao chép, đóng Editor và các tiến trình đang ghi dự án trước; sao lưu ít nhất source, cấu hình, asset và descriptor dự án cần thiết để khôi phục.
- Xác nhận bản thử nằm ở đường dẫn khác bản gốc và IDE lẫn Editor đều trỏ tới bản thử.
- Tạo checkpoint `B0` sau khi baseline build và PIE thành công. Có thể dùng commit trong kho thử nghiệm hoặc bản sao có tên rõ ràng.
- Mỗi ca A, B, C bên dưới bắt đầu lại từ `B0`. Không cộng dồn thay đổi của ba ca rồi suy nguyên nhân.
- Nếu dùng version control, xem diff trước khi hoàn tác. Không hoàn tác chỉnh sửa của người khác, không dùng lệnh reset toàn kho.

**Baseline sạch trong bài này** nghĩa là nguồn đã biết, target/configuration đã biết, Editor đã đóng khi build và phiên chạy mới được mở từ kết quả đó. Nó **không** đồng nghĩa với xóa `Binaries`, `Intermediate`, `Saved` hay cache.

## 2. Những ranh giới cần hiểu đúng

### 2.1. Live Coding có làm gì và không chứng minh điều gì?

Theo Epic, Live Coding biên dịch rồi vá binary khi ứng dụng đang chạy; có thể dùng trong Editor và PIE. `Ctrl+Alt+F11` khởi động lần biên dịch Live Coding. Console của nó và Output Log gameplay là hai nguồn bằng chứng khác nhau. [Epic: Live Coding, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-live-coding-to-recompile-unreal-engine-applications-at-runtime?application_version=5.6)

Một patch thành công trả lời câu hỏi “lần vá có hoàn thành không?”. Trong bài thực hành, ta còn phải trả lời:

- Đã sửa và lưu đúng bản source chưa?
- Hàm vừa sửa có được gọi lại sau patch không?
- Actor đang quan sát là Actor nào, thuộc phiên PIE nào?
- Giá trị thấy được đến từ phép tính hay từ dữ liệu đã lưu?
- Khi đóng rồi mở lại dự án, kết quả có tái lập không?

Ví dụ, sửa log trong `BeginPlay` sau khi Actor đã bắt đầu chơi không tạo ra một lần `BeginPlay` mới chỉ vì người học muốn thấy log. Không thấy dòng mới chưa đủ kết luận patch hỏng; phép đo có thể chưa gọi lại đường mã đó.

### 2.2. Không được biến quy tắc an toàn thành giới hạn giả

Epic mô tả Object Reinstancing có thể thay instance để tiếp nhận thay đổi cấu trúc và reflection. Tắt nó khiến thay đổi lớn khó đoán. Epic cũng lưu ý constructor trong `.cpp` không cập nhật mặc định trên instance đã tồn tại như thay đổi mặc định trong `.h`. [Epic: cơ chế và lưu ý Live Coding](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-live-coding-to-recompile-unreal-engine-applications-at-runtime?application_version=5.6)

Vì vậy, các câu “Live Coding không bao giờ xử lý được header” hoặc “thêm `UPROPERTY` chắc chắn không thể vá” đều quá tuyệt đối.

**Quy ước thực hành bảo thủ của bài:** dùng Live Coding cho thân hàm nhỏ; dùng đường đóng Editor, build rồi mở lại cho cấu trúc lớp, reflection và cấu hình module. Đây là lựa chọn giảm biến số khi học và tạo mốc kiểm chứng, không phải tuyên bố engine cấm mọi thử nghiệm cấu trúc bằng Live Coding.

### 2.3. Ba lớp trạng thái dễ bị nhầm lẫn

| Lớp cần quan sát | Ví dụ trong bài | Điều không nên suy diễn |
| --- | --- | --- |
| Mã đang được thực thi | `ComputeScore` trả `Count * 10` hay `Count * 20` | Source đã đổi không đồng nghĩa binary đang chạy đã đổi |
| Mô tả kiểu và cấu trúc object | Có property `BonusPerVisitor` hay chưa | Một log mới không chứng minh layout, metadata và mọi Blueprint đã đồng bộ |
| Dữ liệu object/asset | `VisitorLimit` của Actor đã được chỉnh thành `12` | Đổi mặc định C++ không có nghĩa mọi override phải bị ghi đè |

CDO là **Class Default Object**, object chứa bộ giá trị mặc định của một lớp. Theo mô hình cập nhật property của Epic, khi nạp lại, giá trị còn khớp mặc định cũ có thể được cập nhật theo CDO mới; giá trị khác được xem là chỉnh sửa có chủ ý và được giữ lại. [Epic: Unreal Object Handling](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-object-handling-in-unreal-engine?application_version=5.6)

Điều này giải thích vì sao “mọi Actor cũ luôn giữ mặc định cũ” cũng không đúng. Hãy ghi rõ bạn đang xét object còn sống trong phiên hiện tại, object vừa tạo, hay object được nạp lại từ level đã lưu.

## 3. Ma trận quyết định cho vòng lặp phát triển

Bảng sau là **chính sách cho bài thực hành**, không phải bảng giới hạn tuyệt đối của Live Coding.

| Thay đổi dự định | Lựa chọn trong bài | Lý do và bằng chứng cần thêm |
| --- | --- | --- |
| Đổi phép tính, điều kiện hoặc nội dung log trong thân hàm đã có | Có thể thử Live Coding | Giữ nguyên khai báo; phải gọi lại hàm và nhận biết revision mới |
| Chỉ sửa comment | Không dùng như phép thử runtime | Không có thay đổi hành vi để kiểm chứng |
| Đổi gán mặc định trong constructor | Tách thành ca dữ liệu mặc định | Quan sát instance cũ, rồi xác nhận object mới sau build đóng Editor |
| Đổi initializer trong header | Build đóng Editor để lập mốc | Không kết luận kết quả chỉ từ instance hoặc asset có override |
| Thêm/xóa/đổi kiểu member; đổi kế thừa hoặc chữ ký hàm | Build đóng Editor | Có tác động cấu trúc hoặc hợp đồng gọi hàm |
| Thêm, đổi tên hoặc thay specifier của `UCLASS`, `UPROPERTY`, `UFUNCTION` | Build đóng Editor và kiểm tra nơi dùng | Cần xét generated code, Details, Blueprint và dữ liệu |
| Đổi tên/kiểu của default subobject hay tổ chức component trong constructor | Build đóng Editor; kiểm tra cây component và asset con | Đây không chỉ là đổi một con số mặc định |
| Đổi dependency `Build.cs`, target, module/plugin descriptor | Build theo cấu hình mới khi Editor đã đóng | Phạm vi gồm build graph hoặc tải module, không chỉ thân hàm |
| Thay đổi không phân loại được hoặc patch có kết quả mâu thuẫn | Dừng chuỗi patch, quay về baseline | Giữ log, đọc diff, kiểm tra nguồn và cấu hình trước khi thử tiếp |

Reflection không chỉ là vài nhãn trong Editor: UHT phân tích header liên quan và sinh mã cho hệ thống UObject; UBT điều phối UHT rồi compiler C++. Không sửa trực tiếp file `.generated.h` để “sửa nhanh” lỗi reflection. [Epic: Unreal Header Tool](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-header-tool-for-unreal-engine?application_version=5.6)

Với module, `Build.cs` và `Target.cs` mới là đầu vào build có ý nghĩa; chỉnh solution IDE không thay cho khai báo dependency. Khi đổi `Build.cs` hoặc di chuyển source, thực hiện bước tạo/cập nhật project files phù hợp. [Epic: Unreal Engine Modules](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-modules?application_version=5.6)

### Sơ đồ ra quyết định

```mermaid
flowchart TD
    A["Đọc diff của đúng bản thử"] --> B{"Chỉ comment?"}
    B -- Có --> C["Không suy ra thay đổi runtime"]
    B -- Không --> D{"Đụng module hoặc target?"}
    D -- Có --> E["Đóng Editor và build cấu hình đúng"]
    D -- Không --> F{"Đụng layout hoặc reflection?"}
    F -- Có --> E
    F -- Không --> G{"Đổi constructor hoặc default?"}
    G -- Có --> H["Tách instance và nguồn giá trị"]
    H --> E
    G -- Không --> I["Thử Live Coding cho thân hàm"]
    I --> J{"Patch hoàn tất?"}
    J -- Không --> K["Giữ log và sửa lỗi đầu tiên"]
    J -- Có --> L["Gọi lại hàm và đo revision"]
    L --> M{"Hành vi đúng và giải thích được?"}
    M -- Không --> N["Dừng patch và kiểm chứng baseline"]
    M -- Có --> O["Ghi bằng chứng rồi xác nhận phiên mới"]
    N --> E
    E --> P["Mở đúng dự án và chạy PIE mới"]
    P --> Q["So sánh kỳ vọng với quan sát"]
```

## 4. Sản phẩm mẫu: Actor phát nhịp PatchProbe

### 4.1. Thiết kế phép đo

`APatchProbe` không cần mesh hay input. Nó phát log khoảng mỗi giây:

- `rev`: dấu nhận biết phiên bản logic.
- `object`: đường dẫn object giúp lọc Actor đang quan sát.
- `pulse`: số nhịp của phiên chạy.
- `score`: kết quả hàm đang thử.
- `limit`: property dùng để so sánh default và override.

Giữ bộ đếm ngắn, chỉ chạy vài chục nhịp. Đây là thiết bị quan sát cho bài học, không phải hệ thống tính điểm hay lập lịch chính xác cho game. Khi frame chậm, bộ tích lũy bên dưới bỏ phần thời gian dư; số nhịp không đại diện chính xác cho số giây.

### 4.2. Header baseline

Trong dự án thử `GalleryLab`, tạo lớp Actor tên `PatchProbe` trong primary game module. Dùng file `PatchProbe.h`:

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "PatchProbe.generated.h"

UCLASS()
class GALLERYLAB_API APatchProbe : public AActor
{
    GENERATED_BODY()

public:
    APatchProbe();

    virtual void Tick(float DeltaSeconds) override;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Patch Lab")
    int32 VisitorLimit;

protected:
    virtual void BeginPlay() override;

private:
    float AccumulatedSeconds = 0.0f;
    int32 PulseCount = 0;

    int32 ComputeScore(int32 Count) const;
    const TCHAR* GetRevisionTag() const;
};
```

`GALLERYLAB_API` là macro export của module `GalleryLab`. Nếu tên module thực tế khác, dùng macro tương ứng do lớp C++ mẫu trong dự án cung cấp, không chép nguyên macro của dự án khác. `PatchProbe.generated.h` phải khớp tên header và ở cuối danh sách include của header; không tự tạo nội dung file sinh tự động.

### 4.3. Implementation baseline

Dùng file `PatchProbe.cpp`:

```cpp
#include "PatchProbe.h"
#include "Components/SceneComponent.h"

APatchProbe::APatchProbe()
{
    PrimaryActorTick.bCanEverTick = true;
    RootComponent =
        CreateDefaultSubobject<USceneComponent>(TEXT("LabRoot"));

    VisitorLimit = 6;
}

void APatchProbe::BeginPlay()
{
    Super::BeginPlay();

    UE_LOG(
        LogTemp, Display,
        TEXT("[PatchLab] begin rev=%s object=%s limit=%d"),
        GetRevisionTag(), *GetPathName(), VisitorLimit);
}

void APatchProbe::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);

    AccumulatedSeconds += DeltaSeconds;
    if (AccumulatedSeconds < 1.0f)
    {
        return;
    }

    AccumulatedSeconds = 0.0f;
    ++PulseCount;

    UE_LOG(
        LogTemp, Display,
        TEXT("[PatchLab] rev=%s object=%s pulse=%d score=%d limit=%d"),
        GetRevisionTag(), *GetPathName(),
        PulseCount, ComputeScore(PulseCount), VisitorLimit);
}

int32 APatchProbe::ComputeScore(int32 Count) const
{
    return Count * 10;
}

const TCHAR* APatchProbe::GetRevisionTag() const
{
    return TEXT("R1");
}
```

Đây là toàn bộ mã của fixture. Không thêm module, timer, async task, cache con trỏ hay Blueprint subclass cho baseline. Dự án C++ mẫu cần sẵn các dependency cơ bản cho Actor và SceneComponent; nếu build báo thiếu, sửa nguyên nhân ở cấu hình thực tế, không thêm ngẫu nhiên một danh sách module.

`UE_LOG` được dùng để ghi giá trị thay vì dựa vào màu sắc hoặc cảm giác hình ảnh. Mở Output Log và lọc `[PatchLab]`; giữ cả log build riêng cho lần biên dịch. [Epic: Logging](https://dev.epicgames.com/documentation/en-us/unreal-engine/logging-in-unreal-engine?application_version=5.6)

### 4.4. Lập baseline B0 khi Editor đã đóng

1. Lưu source, đóng Unreal Editor của dự án thử. Không build chồng khi một lần biên dịch khác vẫn đang chạy.
2. Trong IDE, chọn game project và cấu hình **Development Editor**, nền tảng **Win64** cho bối cảnh Windows của bài. Kiểm tra tên Editor target thực của dự án.
3. Build game project bằng quy trình thông thường, đọc thông báo kết thúc và lỗi đầu tiên nếu thất bại.
4. Chỉ sau build thành công mới mở đúng `GalleryLab.uproject` bằng UE 5.6.
5. Tạo level thử `L_PatchLab`, đặt hai native `PatchProbe`. Đặt label dễ phân biệt là `Probe_Default` và `Probe_Override`.
6. Giữ `VisitorLimit = 6` trên Actor thứ nhất; chỉnh Actor thứ hai thành `12` trong Details. Lưu level thử.
7. Chạy PIE. Thu log `begin` và ít nhất ba nhịp cho mỗi Actor; xác nhận `score = pulse × 10`.
8. Stop PIE và tạo checkpoint `B0` chứa source, level và ghi chú cấu hình baseline.

Editor target khác Game target. Build `Development` cho game không phải bằng chứng bạn vừa build đúng module cho phiên Editor; tên cấu hình và target phải cùng xuất hiện trong biên bản. [Epic: Compiling Game Projects](https://dev.epicgames.com/documentation/en-us/unreal-engine/compiling-game-projects-in-unreal-engine-using-cplusplus?application_version=5.6)

Không cần bấm Rebuild toàn solution sau mọi sửa một dòng. Khi nói “build lại” trong bài, ý là chạy quy trình biên dịch liên kết thông thường với Editor đã đóng; UBT quyết định phần cần xử lý. Chỉ chọn thao tác rebuild rộng hơn khi có lý do chẩn đoán cụ thể.

### 4.5. Các quyết định thiết kế của sản phẩm mẫu

Đầu vào của sản phẩm là fixture `PatchProbe.h/.cpp`, level thử hai native Actor và ba diff độc lập A/B/C; đầu ra là hồ sơ đối chiếu ở mục 8. Những lựa chọn sau phục vụ phép đo, không phải yêu cầu áp dụng nguyên mẫu cho game sản xuất:

| Lựa chọn | Vì sao chọn | Điều cần kiểm soát |
| --- | --- | --- |
| Dùng native Actor, không Blueprint subclass trong baseline | Giảm một lớp default và Construction Script có thể ghi đè dữ liệu, giúp ca B phân biệt nguyên nhân | Nếu chuyển sang Blueprint, bổ sung kiểm tra Class Defaults và logic gán property; không suy kết quả native sang mọi asset |
| Đo cả revision, pulse và score trên cùng dòng log | Revision nhận diện nhánh logic; pulse cho input thực tế để kiểm tra số học, tránh so hai nhịp khác nhau | Lọc đúng object và ghi phiên PIE; không ép nhịp đầu sau patch thành một số cố định |
| Khôi phục `B0` giữa A, B, C | Chỉ thay một nhóm yếu tố, tránh nhầm ảnh hưởng constructor với property vừa thêm | Dừng nếu diff còn sót ca khác; phục hồi đúng file/asset của bản thử khi Editor đã đóng |
| Xác nhận bằng build đóng Editor và phiên mới | Tách bằng chứng từ source hiện tại khỏi lịch sử vá của tiến trình đang mở | Giữ log lỗi; build thất bại thì không dùng binary cũ để chứng nhận source mới |

**Nhánh ngoại lệ của sản phẩm:** nếu patch báo hoàn tất nhưng revision hoặc công thức không khớp, hồ sơ phải đi vào nhánh `STOP`, không nhấn compile lặp lại để tìm một lần “xanh”. Giữ quan sát mâu thuẫn, kiểm tra đúng source/object/input theo mục 9, rồi chỉ nối lại ca sau khi giải thích được baseline.

## 5. Ca A: thay thân hàm, thử bằng Live Coding

**Giả thuyết:** một sửa đổi công thức trong thân hàm có thể được quan sát ở lần gọi kế tiếp, không cần thay dữ liệu level.

Bắt đầu từ `B0`. Không dùng kết quả hoặc source của ca B/C.

1. Mở dự án và level thử; xác nhận Live Coding đang bật trong Editor Preferences. Giữ thiết lập reinstancing ở trạng thái đã ghi nhận, không tắt để cố ép kết quả.
2. Chạy PIE, lọc một Actor theo `object` và lưu một đoạn log `R1`.
3. Chỉ sửa hai thân hàm sau trong `PatchProbe.cpp`. Không sửa header, member hoặc constructor:

```cpp
int32 APatchProbe::ComputeScore(int32 Count) const
{
    return Count * 20;
}

const TCHAR* APatchProbe::GetRevisionTag() const
{
    return TEXT("R2");
}
```

4. Lưu source, dùng Live Coding và chờ lần build/patch kết thúc. Không coi thông báo “đang biên dịch” là thành công.
5. Sau thông báo hoàn tất, chờ các nhịp tiếp theo. Kiểm tra đồng thời `rev=R2` và `score = pulse × 20`.
6. Ghi nhận `limit` của từng Actor. Ca này không có chủ đích đổi `6` hay `12`.
7. Stop PIE rồi chạy PIE mới. Xác nhận công thức và revision còn đúng, không chỉ một dòng tình cờ.
8. Đóng Editor, build thông thường từ source `R2`, mở lại rồi chạy PIE. Đây là kiểm chứng bền vững từ source hiện tại, độc lập với lịch sử patch của phiên trước.

Ví dụ sau **chỉ minh họa quan hệ số học dự kiến**, không phải chuỗi log đã chạy:

```text
Trước patch: rev=R1 object=<Actor đang lọc> pulse=6 score=60 limit=6
Sau patch:   rev=R2 object=<Actor đang lọc> pulse=7 score=140 limit=6
PIE mới:    rev=R2 object=<Actor của phiên mới> pulse=1 score=20 limit=6
```

Build có thể kéo dài nhiều nhịp; không yêu cầu nhịp đầu sau patch phải là `7`. Điều kiện là điểm khớp **pulse thực tế trên cùng dòng**. Path giống nhau cũng không chứng minh địa chỉ bộ nhớ hoặc danh tính object giữ nguyên qua reinstancing; ghi phiên PIE và không suy thêm điều phép đo chưa chứng minh.

### Vì sao thiết kế hai tín hiệu?

Chỉ đổi chuỗi `R2` có thể cho thấy một hàm đã đổi, nhưng chưa chứng minh công thức đúng. Chỉ quan sát điểm cũng dễ nhầm với input khác. Dấu revision và quan hệ số học kết hợp tạo hai kiểm tra cho cùng giả thuyết.

`BeginPlay` chỉ là mốc khởi đầu trong fixture; nhịp `Tick` mới cung cấp các lần gọi lặp lại sau patch. Việc chọn chỗ đo quan trọng không kém chọn nút biên dịch.

## 6. Ca B: thay mặc định constructor, không nhầm với dữ liệu cũ

**Giả thuyết:** một mặc định C++ mới không phải lệnh gán lại tất cả instance đang sống hoặc xóa override đã lưu.

Khôi phục bản thử về checkpoint `B0` khi Editor đã đóng, build lại baseline rồi mở level. Xác nhận source là `R1`, default `6` và override `12` trước khi tiếp tục.

1. Chạy PIE, ghi `limit` của hai Actor.
2. Chỉ đổi `VisitorLimit = 6;` trong constructor thành `VisitorLimit = 9;`. Giữ nguyên header và hai thân hàm baseline.
3. Lưu và thử Live Coding để quan sát ca mặc định. Mục đích ca này là nhận ra giới hạn của phép suy luận từ instance hiện có, không lấy nó làm quy trình xác nhận cuối.
4. Ghi cả kết quả patch và các giá trị quan sát. Không sửa Details trong khi đang đo để “làm cho đúng”.
5. Theo ranh giới constructor đã nêu, **không dùng yêu cầu instance hiện hữu lập tức thành 9 làm tiêu chí PASS**.
6. Stop PIE, đóng Editor, build thông thường từ source mới rồi mở lại.
7. Trong một level thử mới chưa có Actor, đặt native `PatchProbe` mới và kiểm tra `VisitorLimit` của nó là `9`.
8. Mở lại level có `Probe_Override` và xác nhận giá trị chỉnh có chủ ý `12`. Kiểm tra Actor không override riêng biệt, ghi kết quả thay vì suy rằng mọi giá trị đã lưu buộc phải giữ nguyên `6`.
9. Chạy PIE mới và đối chiếu Details với `limit` trong log.

**Tiêu chí của ca B:** giải thích được nguồn từng giá trị; object mới sau build từ nguồn `9` có default `9`; override `12` không bị cố tình xóa để che lấp khác biệt. Nếu quan sát khác kỳ vọng, đánh dấu chưa giải thích được và điều tra nguồn/asset thay vì tuyên bố Live Coding không hoạt động.

Không chuyển tiếp ví dụ này bằng cách vừa gán `VisitorLimit = 9` trong header vừa giữ `VisitorLimit = 6` trong constructor. Hai nơi gán làm phép thử không còn cô lập. Muốn nghiên cứu initializer header, tạo một nhánh ca riêng từ `B0`, chọn một nguồn mặc định và thiết kế lại tiêu chí cho object mới, object cũ và override.

### Nếu trong dự án thật có Blueprint subclass

Fixture cố tình dùng native Actor để giảm biến số. Khi áp dụng sang game dùng Blueprint, bổ sung:

- Class Defaults của Blueprint đang kế thừa lớp C++ nào?
- Level đặt native Actor hay Blueprint subclass?
- Construction Script hoặc logic khởi tạo có gán lại property không?
- Instance trong level có override riêng không?

Không reset hàng loạt property hoặc lưu lại mọi Blueprint chỉ để đạt con số mong muốn. Ghi rõ asset liên quan và chỉ sửa override khi chủ ý thiết kế yêu cầu điều đó.

## 7. Ca C: thay reflection và layout, chọn build đóng Editor

**Giả thuyết:** khi thay mô tả kiểu và dữ liệu của lớp, cần kiểm chứng cả cấu trúc lẫn hành vi, không chỉ tín hiệu patch.

Ca này **không thử vá cấu trúc trong một phiên Editor đang mở**. Bắt đầu từ `B0` ở bản thử độc lập:

1. Stop PIE nếu có, lưu phần baseline cần giữ và đóng Editor.
2. Trong `public` của `PatchProbe.h`, thêm property sau; không sửa `.generated.h`:

```cpp
UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Patch Lab")
int32 BonusPerVisitor = 2;
```

3. Đổi implementation hai hàm để tạo revision `R3`:

```cpp
int32 APatchProbe::ComputeScore(int32 Count) const
{
    return Count * (10 + BonusPerVisitor);
}

const TCHAR* APatchProbe::GetRevisionTag() const
{
    return TEXT("R3");
}
```

4. Build đúng Editor target, giữ log cho cả bước sinh mã/compile nếu chúng xuất hiện và kết quả cuối.
5. Nếu build thất bại, dừng ở lỗi đầu tiên. Không mở Editor từ một binary cũ rồi coi đó là bản `R3`.
6. Mở Editor sau build thành công. Trong level thử mới, đặt Actor mới; xác nhận property `BonusPerVisitor` xuất hiện trong Details và mặc định bằng `2`.
7. Chạy PIE. Với `pulse=3`, công thức dự kiến cho `score=36`; kiểm tra `rev=R3` và giá trị pulse thực tế.
8. Stop PIE, chỉnh property của Actor thử thành `5` trong Details, chạy PIE mới. Với `pulse=3`, điểm dự kiến là `45`. Lưu riêng trường hợp override nếu cần kiểm tra nạp lại.
9. Khởi động lại Editor thêm lần nữa và lặp phép đo từ source, level và cấu hình đã ghi. Kết luận chỉ khi cả property lẫn hành vi có bằng chứng.

Đây là ca thêm property đơn giản, không bao trùm đổi tên field đã lưu dữ liệu hoặc thay schema save game. Nếu đổi tên/xóa property dùng trong asset, cần kế hoạch chuyển đổi dữ liệu riêng; build thành công không tự chứng minh dữ liệu cũ còn nguyên nghĩa.

### Reinstancing còn trách nhiệm gì ngoài build?

Reinstancing liên quan vòng đời object, không chỉ biên dịch. Cache con trỏ có thể cần cập nhật hoặc vô hiệu hóa qua delegate reload phù hợp; lỗi dọn dẹp có thể lộ khi Editor thoát. [Epic: trách nhiệm khi reinstancing](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-live-coding-to-recompile-unreal-engine-applications-at-runtime?application_version=5.6)

Bài không cài hook reload hay cố tình tạo con trỏ treo. Nếu dự án thật có singleton, đăng ký delegate, cache object hoặc hệ thống async, đừng lấy fixture không có các yếu tố đó để bảo đảm an toàn cho toàn dự án. Chuyển sang build/restart tạo mốc chẩn đoán; vẫn phải sửa lỗi vòng đời trong code nếu nó tồn tại.

## 8. Hồ sơ bằng chứng và tiêu chí nghiệm thu

Một kết luận hữu ích phải giúp người khác lặp lại được, không chỉ nói “máy mình chạy”.

Sản phẩm tài liệu gồm hồ sơ kế hoạch chung dưới đây và **bản ghi riêng cho từng ca độc lập**. Mỗi bản ghi chỉ gắn với một diff A, B hoặc C từ `B0`; các ô chưa chạy giữ `NOT RUN`:

```text
Bộ hồ sơ: PatchLab-UE56; ba ca A/B/C độc lập, không nối tiếp diff
Trạng thái thực thi: NOT RUN
Engine yêu cầu: UE 5.6; bản cài/build cụ thể thực tế: NOT RUN
Dự án yêu cầu: bản thử GalleryLab độc lập; đường dẫn thực tế: NOT RUN
Checkpoint nguồn ban đầu: dự kiến B0 sau baseline đạt; chưa tạo/xác minh
Diff kế hoạch: A sửa hai thân hàm; B chỉ đổi constructor; C thêm property và sửa hai thân hàm
Target / configuration / platform dự kiến: GalleryLabEditor / Development / Win64
Tên target thực và log xác nhận cấu hình: NOT RUN
Editor đã đóng khi build thông thường: NOT RUN
Live Coding / reinstancing settings thực tế: NOT RUN
Kết quả build hoặc patch: NOT RUN
Phiên PIE và đường dẫn object của từng Actor: NOT RUN
Nguồn property cần phân biệt: native default / Blueprint default / instance override
Kỳ vọng: dùng từng dòng trong bảng đối chiếu bên dưới
Quan sát thực tế: NOT RUN
Đường dẫn log / ảnh liên quan: NOT RUN
Kiểm chứng sau đóng-mở Editor: NOT RUN
Kết luận: CHƯA NGHIỆM THU; không thay dữ liệu dự kiến vào cột quan sát
Hoàn tác và kết quả baseline: NOT RUN
```

### Biên bản đối chiếu và cổng dừng của sản phẩm

Đây là **hồ sơ kế hoạch đã điền kỳ vọng**, không phải bản ghi thực thi. Khi người học chạy, tách bản ghi theo ca, ghi source checkpoint, cấu hình, phiên PIE và vị trí bằng chứng thực cho từng dòng. Tên `GalleryLabEditor` là đích dự kiến của dự án mẫu; xác nhận lại tên target thực tế trước build.

| Mốc trong ca độc lập | Kỳ vọng cần đối chiếu | Quan sát thực tế | Cổng dừng nếu lệch hoặc thiếu bằng chứng |
| --- | --- | --- | --- |
| B0 trước mọi ca | Đúng Editor target; R1, `score = pulse × 10`; hai Actor có limit 6/12 | NOT RUN | Chưa có baseline thì chưa bắt đầu A/B/C |
| A sau patch thân hàm | Patch hoàn tất; lần gọi mới có R2 và `score = pulse × 20`; limit không bị chủ ý đổi | NOT RUN | Giữ log patch và dòng mâu thuẫn; kiểm tra source, object, input, không gọi patch là PASS hành vi |
| A sau build đóng Editor | Từ source R2, phiên PIE mới vẫn có R2 và công thức nhân 20 | NOT RUN | Nếu build lỗi, dừng ở lỗi đầu tiên; không mở binary cũ để xác nhận R2 |
| B trong phiên đang sống | Ghi limit thật và kết quả patch; không bắt buộc instance cũ lập tức thành 9 | NOT RUN | Nếu chưa biết nguồn giá trị, dừng kết luận về default; không sửa Details khi đo |
| B sau build đóng Editor | Actor native mới ở level mới có default 9; override có chủ ý vẫn 12; ghi riêng Actor cũ không override | NOT RUN | Nếu lệch, giữ asset và điều tra default/override; không reset hàng loạt |
| C sau build đóng Editor | Property xuất hiện; Actor mới có BonusPerVisitor 2; R3, pulse 3 cho score 36 | NOT RUN | Nếu cấu trúc hoặc số học sai, giữ log và dừng; không nối thêm ca B vào source |
| C với override trong PIE mới | BonusPerVisitor 5; R3, pulse 3 cho score 45; không sửa source công thức | NOT RUN | Nếu sai, kiểm tra object và nguồn property trước khi đổi công thức |
| Hoàn tác từng ca | Chỉ phục hồi phạm vi của ca; build khi Editor đóng; phiên mới khớp B0: R1, nhân 10, limit 6/12 | NOT RUN | Nếu baseline chưa khớp, chưa được bắt đầu ca kế tiếp |

Trạng thái `STOP` dùng cho **lượt đã chạy nhưng gặp cổng dừng**, khác `NOT RUN` là chưa thực thi. Khi STOP, ghi điều kiện kích hoạt, quan sát nguyên văn, vị trí log và bước điều tra kế tiếp; các bước chưa chạy vẫn là NOT RUN. Chỉ kết luận đạt một ca khi đủ toàn bộ bằng chứng bắt buộc của ca đó, không suy từ một dòng đúng.

Ví dụ nhánh lỗi **giả định**, không phải log đã thu: patch A báo xong nhưng dòng mới vẫn là R1. Nguyên nhân có thể là sai bản source hoặc đường hàm chưa được gọi lại; vì vậy hành động đầu tiên là giữ hai loại log, kiểm tra project/source và phép gọi, không đổi sang sửa header. Nếu xác minh được lỗi phạm vi, chạy lại từ mốc đã giải thích; nếu chưa giải thích được, thực hiện baseline đóng Editor theo mục 9, không ghi nhận ca A đã đạt.

### Điều kiện đạt cho từng ca

| Ca | Bằng chứng tối thiểu | Chưa đủ để kết luận |
| --- | --- | --- |
| Baseline B0 | Build đúng Editor target; log R1 và phép nhân 10; hai limit 6/12 | Chỉ mở được Editor |
| A: thân hàm | Patch hoàn tất; R2 cùng công thức nhân 20; PIE mới và build đóng Editor xác nhận | Chỉ ảnh thông báo patch |
| B: constructor | Phân biệt instance đang sống, Actor mới sau build, override 12; ghi nguồn giá trị | Đổi default rồi ép mọi Actor về 9 |
| C: property | Build đóng Editor; property hiện đúng; R3 tính với 2 và override 5; kiểm tra phiên mới | Chỉ property xuất hiện trong Details |
| Hoàn tác | Diff chỉ còn phần chủ ý giữ; baseline được build và đo lại | Xóa thư mục rồi dự án tình cờ mở được |

Không đánh dấu PASS thay cho người chạy. Với bài hiện tại, trạng thái thực thi của tất cả ca vẫn là **NOT RUN**. Các con số `36` và `45` là đáp án số học dự kiến, không phải kết quả đo.

## 9. Khi kết quả sai: chẩn đoán và quay lui có kiểm soát

### 9.1. Thứ tự điều tra

1. **Đóng băng phép thử:** không sửa thêm header, module và Blueprint cùng lúc.
2. **Giữ bằng chứng:** lưu lỗi đầu tiên và phần kết thúc log, ghi thời điểm/ca. Đừng xóa `Saved/Logs` trước khi đọc.
3. **Kiểm tra danh tính nguồn:** đường dẫn project, engine association, IDE solution, file đã lưu và diff thực tế.
4. **Kiểm tra đích biên dịch:** Editor target, configuration và platform có đúng không?
5. **Kiểm tra phép gọi:** Actor có trong level, Tick có chạy, Output Log có đang lọc nhầm không?
6. **Kiểm tra dữ liệu:** đang xem class default, Blueprint default hay instance override; code khác có gán lại không?
7. **Tái lập mốc:** Stop PIE, đóng Editor, build thông thường rồi mở lại; không nối tiếp một chuỗi patch không giải thích được.
8. Nếu baseline cũng thất bại, tách lỗi toolchain/build hoặc source khỏi câu chuyện Live Coding.

### 9.2. Quy trình hoàn tác

- Xem diff của riêng ca và liệt kê source/asset chính bạn đã đổi.
- Đóng Editor để tránh tiếp tục ghi asset hoặc dùng binary cũ trong lúc phục hồi.
- Phục hồi các file thuộc ca từ `B0` bằng công cụ version control ở phạm vi file, hoặc dùng bản sao baseline.
- Với level/asset thử, chỉ phục hồi đúng bản đã sao lưu; không chép đè asset mới của người khác.
- Build đúng Editor target, mở lại level baseline và đo R1, nhân 10, limit 6/12.
- Nếu build không khớp, đọc lỗi trước khi cân nhắc xử lý artifact được tạo. Không xóa hàng loạt `Binaries`, `Intermediate`, `Saved` hoặc cache như bước đầu mặc định.
- Ghi lại phần đã phục hồi và bằng chứng baseline; chỉ bắt đầu ca khác sau khi giải thích được mốc này.

Rollback source không phải “unpatch” đáng tin cho một tiến trình vẫn còn mở. Mốc phục hồi của bài luôn gồm **nguồn baseline + build khi Editor đóng + phiên chạy mới**.

## 10. Lỗi thường gặp và cách sửa

| Bẫy | Vì sao dẫn tới kết luận sai | Cách làm tốt hơn |
| --- | --- | --- |
| “File cpp thì luôn Live Coding được” | Constructor, cấu trúc subobject và code module cũng có thể ở cpp | Phân loại tác động, không đoán theo đuôi file |
| “Header thì tuyệt đối không thể vá” | Bỏ qua khả năng reinstancing | Nói rõ đây là lựa chọn bảo thủ của quy trình học |
| “Patch xanh nghĩa là tính năng đúng” | Build không kiểm tra yêu cầu nghiệp vụ hoặc đúng Actor | Đo revision, input, kết quả và nguồn dữ liệu |
| Sửa BeginPlay rồi chờ log xuất hiện lại | Đường mã có thể không được gọi sau patch | Dùng nhịp gọi lặp hoặc bắt đầu PIE mới |
| Đổi default rồi xóa mọi override | Làm mất dữ liệu có chủ ý và che nguyên nhân | So sánh native default, asset default, instance override riêng |
| Nhấn compile liên tục khi có lỗi | Nhiều lần thử chồng lên nhau làm mờ nguồn lỗi | Chờ kết thúc, giữ log và sửa lỗi đầu tiên |
| Tắt reinstancing để ép thay đổi cấu trúc chạy | Loại bỏ một cơ chế có liên quan mà chưa kiểm soát rủi ro | Không đổi setting để che kết quả; dùng baseline đóng Editor |
| Build Game target rồi kiểm chứng trong Editor | Đích được biên dịch không khớp phiên quan sát | Ghi đầy đủ target/configuration/platform |
| Chạy lại PIE và cho rằng đã có cold start hoàn toàn | Phiên PIE mới vẫn nằm trong Editor đang mở | Phân biệt PIE mới với đóng Editor, build và khởi động lại |
| Đóng Editor bị crash rồi bỏ qua | Có thể còn vấn đề vòng đời/cache sau thay đổi | Giữ crash/log, kiểm tra baseline và chủ sở hữu dữ liệu |
| Xóa cache trước khi xem log | Mất bằng chứng, tốn thời gian, có thể đụng dữ liệu cần giữ | Chẩn đoán trước, chỉ xử lý artifact có phạm vi rõ |
| Suy PIE đúng nghĩa là bản phát hành đúng | Editor và sản phẩm đóng gói là các ngữ cảnh khác nhau | Dành kiểm thử build đích cho giai đoạn đóng gói riêng |

Một phép đo `R2` trong PIE chỉ chứng minh ca đang đo ở mức độ đã ghi. Nó không thay thế kiểm thử Blueprint bị ảnh hưởng, automation test, performance profiling hay kiểm thử gói phát hành.

## 11. Bài thực hành

Tự làm trước rồi mới mở phần đáp án. Mỗi bài dùng một bản thử hoặc khôi phục `B0`, không tiếp tục từ ca trước.

### Bài 1. Phân loại sáu diff

Với từng mục, chọn “thử Live Coding có kiểm chứng” hoặc “build đóng Editor theo quy ước bài”, rồi giải thích:

1. Đổi `Count * 10` thành `Count * 15` trong thân `ComputeScore`.
2. Thêm `UPROPERTY` kiểu `int32` vào lớp.
3. Đổi constructor `VisitorLimit = 6` thành `8`.
4. Thêm dependency vào `GalleryLab.Build.cs`.
5. Đổi tham số hàm C++ từ `int32` sang `double`.
6. Chỉ sửa comment trên hàm.

<details>
<summary>Đáp án bài 1</summary>

1. Có thể thử Live Coding: vẫn là cùng hợp đồng hàm, đo revision và `score = pulse × 15` sau lần gọi mới.
2. Build đóng Editor: thay metadata và cấu trúc; kiểm tra property cùng nơi dùng.
3. Tách ca default và chọn build đóng Editor làm xác nhận; không yêu cầu instance đang sống tự thành `8`.
4. Build đóng Editor, cập nhật project files khi cần; kiểm tra build graph chứ không chỉ mã gameplay.
5. Build đóng Editor: hợp đồng gọi hàm đã đổi, không còn là thay thân hàm đơn thuần.
6. Không có phép kiểm runtime có ý nghĩa. Không gán kết luận hành vi cho thay đổi comment.

Các lựa chọn bảo thủ không đồng nghĩa Live Coding tuyệt đối không hỗ trợ thay đổi ở mục 2 hoặc 5.

</details>

### Bài 2. Log có đủ chứng minh không?

Người A đưa ảnh “patch thành công” nhưng log vẫn chỉ có `R1`. Người B đưa một dòng `rev=R2 pulse=9 score=180`, không ghi đường dẫn project hay phiên PIE.

Hãy nêu ít nhất ba điều còn thiếu ở mỗi báo cáo và thiết kế lần kiểm tra tiếp theo.

<details>
<summary>Đáp án bài 2</summary>

Với A: cần biết file đã lưu, hàm có được gọi sau patch, Actor/filter đúng, source và project đúng. Giữ log patch, quan sát nhịp mới, rồi dùng baseline build đóng Editor nếu vẫn mâu thuẫn.

Với B: số học phù hợp công thức nhân 20, nhưng chưa biết nguồn, target, phiên PIE, Actor hay khả năng tái lập. Bổ sung checkpoint/diff, danh tính môi trường, log trước-sau, rồi chạy PIE mới và xác nhận qua build khi Editor đã đóng.

Không kết luận A chắc chắn patch hỏng, cũng không kết luận B đã kiểm chứng toàn bộ tính năng.

</details>

### Bài 3. Mặc định 9 nhưng một Actor vẫn là 12

Sau build đóng Editor, Actor mới có limit `9`, còn `Probe_Override` đã lưu vẫn là `12`. Người khác đề nghị reset toàn bộ Actor cho đồng nhất. Bạn xử lý thế nào?

<details>
<summary>Đáp án bài 3</summary>

Trước tiên xác nhận `12` là override có chủ ý ở đúng instance/asset, không phải gán runtime ngoài dự kiến. Sự khác biệt đó có thể đúng với thiết kế và không chứng minh build sai. Giữ override, ghi nguồn giá trị, đối chiếu yêu cầu game. Chỉ reset đúng property trên đúng asset khi quyết định thiết kế yêu cầu, sau khi có checkpoint; không reset hàng loạt để làm đẹp báo cáo.

</details>

### Bài 4. Hoàn thành ca cấu trúc

Từ `B0`, thêm `BonusPerVisitor = 4` theo ca C và dùng `Count * (10 + BonusPerVisitor)`. Hãy ghi đường build, ít nhất hai phép kiểm, kết quả dự kiến tại pulse `5` và cách hoàn tác.

<details>
<summary>Đáp án bài 4</summary>

Đóng Editor, sửa header/source, build đúng Editor target rồi mở lại. Kiểm tra property xuất hiện với default `4` trên Actor mới; PIE phải có revision quy định và `score=70` tại `pulse=5`. Thử một override khác để chứng minh hàm đọc property chứ không dùng hằng số cứng. Ghi log thực tế, không dùng số dự kiến thay bằng chứng.

Hoàn tác chỉ file/asset của ca về `B0` khi Editor đã đóng, build lại và kiểm chứng R1, nhân 10, limit baseline.

</details>

### Bài 5. Viết quyết định cho nhóm

Một pull request đồng thời đổi công thức điểm, thêm UFUNCTION dùng bởi Blueprint và thêm dependency module. Viết ghi chú 4–6 câu nêu đường xác nhận, rủi ro dữ liệu và bằng chứng cần gửi. Không thực hiện thay đổi ngoài dự án thử.

<details>
<summary>Đáp án bài 5</summary>

Ví dụ: “Diff không chỉ sửa thân hàm, nên lần xác nhận này dùng build Editor target khi Editor đã đóng. Kiểm tra dependency/project files và kết quả build trước khi mở dự án. Sau đó kiểm tra Blueprint gọi hàm mới, compile asset liên quan và chạy PIE mới với input, revision, điểm dự kiến rõ ràng. Giữ override có chủ ý và sao lưu asset trước khi sửa dữ liệu. Báo cáo kèm cấu hình, checkpoint, log và kết quả quan sát; chưa coi đây là kiểm thử bản đóng gói.”

Câu trả lời khác vẫn đúng nếu không gọi mọi thay đổi là ‘cpp nhỏ’ và không hứa Live Coding bảo đảm toàn bộ PR.

</details>

## 12. Câu hỏi tự kiểm tra

1. Vì sao phần mở rộng `.cpp` chưa đủ để chọn Live Coding?
2. Reinstancing khiến câu “header không bao giờ vá được” sai ở điểm nào?
3. Patch thành công và hành vi đúng khác nhau thế nào?
4. Tại sao Actor mới và Actor có override phải được kiểm tra riêng khi đổi default?
5. PIE mới có tương đương khởi động lại Editor sau build không?
6. Vì sao rollback trong bài không bắt đầu bằng xóa thư mục sinh ra?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Phải xét tác động: thân hàm, constructor/default, cấu trúc subobject, hợp đồng gọi hay module.
2. Engine có cơ chế thay object để tiếp nhận cả thay đổi lớn; lựa chọn build đóng Editor trong bài là chính sách giảm rủi ro, không phải giới hạn tuyệt đối theo file.
3. Patch là bằng chứng biên dịch/vá; hành vi cần lần gọi mới, đúng object, đúng input và kết quả.
4. Default là nguồn giá trị ban đầu; override có thể giữ quyết định riêng. Quan sát một object không đại diện tất cả nguồn dữ liệu.
5. Không. Editor và lịch sử patch có thể vẫn còn; cần phân biệt mức khởi tạo của phép thử.
6. Cần giữ bằng chứng và phục hồi chính xác nguồn/asset trước. Xóa diện rộng không giải thích nguyên nhân và có thể làm mất log hoặc dữ liệu cần giữ.

</details>

## Checklist nghiệm thu

- [ ] Tôi đang dùng bản thử độc lập và biết cách quay về `B0`.
- [ ] Tôi đã đọc diff và phân loại tác động, không chỉ nhìn tên file.
- [ ] Tôi đã ghi engine, project, target, configuration và platform.
- [ ] Mỗi ca bắt đầu từ baseline, không cộng dồn thay đổi ngoài giả thuyết.
- [ ] Tôi phân biệt log build/patch với log runtime.
- [ ] Tôi kiểm tra revision và kết quả ở lần gọi thật sau thay đổi.
- [ ] Tôi biết property đến từ default hay override.
- [ ] Thay đổi cấu trúc được kiểm chứng qua build đóng Editor theo quy ước bài.
- [ ] Tôi đã kiểm tra phiên mới và không ghi PASS cho ca chưa chạy.
- [ ] Tôi giữ log, hoàn tác có phạm vi và không xóa artifact bừa bãi.
- [ ] Tôi không suy kết quả PIE thành chứng nhận cho bản phát hành.

**Điểm nhớ cuối:** Live Coding là công cụ tăng tốc vòng thử; build đóng Editor là một mốc kiểm chứng quan trọng. Chọn đường nào cũng phải chứng minh đúng mã, đúng object và đúng dữ liệu.

## Tài liệu tham khảo

Các liên kết dưới đây cố định bộ chọn tài liệu ở **UE 5.6**. Khi mở, kiểm tra bộ chọn phiên bản vẫn là 5.6 trước khi áp dụng vào dự án.

- [Epic: Live Coding](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-live-coding-to-recompile-unreal-engine-applications-at-runtime?application_version=5.6): cơ chế vá, default, reinstancing và các trách nhiệm liên quan.
- [Epic: Compiling Game Projects](https://dev.epicgames.com/documentation/en-us/unreal-engine/compiling-game-projects-in-unreal-engine-using-cplusplus?application_version=5.6): target và cấu hình biên dịch.
- [Epic: Unreal Header Tool](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-header-tool-for-unreal-engine?application_version=5.6): quan hệ UBT, header reflection và mã được sinh.
- [Epic: Unreal Engine Modules](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-modules?application_version=5.6): dependency, Build.cs và project files.
- [Epic: Unreal Object Handling](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-object-handling-in-unreal-engine?application_version=5.6): khởi tạo, serialization và cập nhật giá trị theo CDO.
- [Epic: Logging](https://dev.epicgames.com/documentation/en-us/unreal-engine/logging-in-unreal-engine?application_version=5.6): định dạng và quan sát log.
