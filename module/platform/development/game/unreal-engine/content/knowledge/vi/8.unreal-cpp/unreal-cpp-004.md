# Khai báo UCLASS, USTRUCT và UENUM để tham gia hệ thống reflection

> **Trọng tâm:** C++ biết một kiểu không có nghĩa là Editor hay Blueprint cũng biết kiểu đó. Trong bài này, bạn tạo một bảng trưng bày đếm vật phẩm để thấy rõ ba hợp đồng: kiểu nào có mô tả reflection, thành viên nào được đưa vào mô tả ấy, và người dùng Editor/Blueprint được phép làm gì với chúng. **Nguyên tắc cốt lõi:** đăng ký kiểu, chọn quyền truy cập và giữ bất biến runtime là ba việc cần kiểm chứng riêng; thêm macro không thay thế validation hay bằng chứng chạy thử.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn `UENUM`, `USTRUCT` hoặc `UCLASS` theo ý nghĩa của dữ liệu, thay vì thêm macro cho đến khi hết lỗi.
- Viết header có generated include, `GENERATED_BODY()`, kiểu số và export macro đúng bối cảnh module.
- Tách quyền sửa trong Details, quyền đọc/ghi trong Blueprint và phạm vi truy cập C++.
- Tạo một Actor có cấu hình dạng struct, trạng thái runtime được bảo vệ và hàm phản ánh qua `UFUNCTION`.
- Kiểm tra sự xuất hiện của kiểu trong Editor, chạy ca thử hai instance và giải thích giới hạn của reflection đối với GC, lưu dữ liệu và replication.

## 1. Tình huống: một bảng trưng bày, ba loại thông tin

Một màn chơi bảo tàng có hai bảng trưng bày. Mỗi bảng đếm số vật phẩm người chơi đã ghi nhận. Người thiết kế cần đặt mã bảng, tiêu đề, số lượng mục tiêu và tông trình bày mà không sửa C++. Blueprint cần đọc tiến độ, gửi yêu cầu cộng và nhận biết yêu cầu có hợp lệ không.

Ta không cần mesh, tương tác vật lý hay giao diện đẹp để kiểm chứng hợp đồng dữ liệu. Sản phẩm tối thiểu là một Actor có Scene Component làm gốc, một Blueprint con và các dòng thông tin kiểm thử. Hệ thống sẽ từ chối cộng quá mục tiêu, số âm, số không hoặc cộng khi cấu hình không hợp lệ.

Ba lựa chọn kiểu phục vụ ba vai trò khác nhau:

| Thông tin | Kiểu trong bài | Vì sao chọn |
| --- | --- | --- |
| Tông trung tính, ấm, lạnh | `EExhibitTone`, enum có reflection | Tập lựa chọn hữu hạn, có tên, xuất hiện thành pin/dropdown thay vì số tùy ý |
| Cấu hình một bảng | `FExhibitCard`, struct có reflection | Một gói giá trị có thể tạo, sao chép, hiển thị và truyền qua Blueprint |
| Bảng đang tồn tại trong level | `AReflectionDisplay`, Actor có reflection | Có instance, vòng đời Actor và vị trí trong world |
| Ảnh chụp tiến độ | `FExhibitSnapshot`, struct có reflection | Trả về dữ liệu quan sát mà không cho bên gọi sửa trực tiếp trạng thái bên trong |

Không tạo một UObject riêng chỉ để chứa bốn giá trị cấu hình. Ngược lại, không dùng struct thay cho Actor khi đối tượng phải tham gia vòng đời world. Đây là quyết định thiết kế của bài, không phải quy tắc mọi dữ liệu trong game đều phải theo cùng một mô hình.

## 2. Reflection bổ sung điều gì cho C++?

Reflection là khả năng để những phần khác của engine tra cứu mô tả kiểu, thuộc tính và hàm đã đăng ký. Với UObject-derived class, `UCLASS` đánh dấu lớp; `UPROPERTY` và `UFUNCTION` chọn các thành viên tương ứng. Một thành viên C++ bình thường vẫn hoạt động dù không xuất hiện trong hệ thống này. [Epic: Objects, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/objects-in-unreal-engine?application_version=5.6).

Hãy phân biệt bốn câu hỏi:

1. **C++ có hiểu kiểu không?** Header, khai báo và compiler xử lý câu hỏi này.
2. **UHT có mô tả kiểu/thành viên không?** Các macro reflection và tập kiểu được hỗ trợ quyết định phần này.
3. **Editor có cho chỉnh ở vị trí này không?** Nhóm specifier như `EditAnywhere`, `VisibleInstanceOnly` quyết định.
4. **Blueprint có được đọc, ghi hoặc gọi không?** `BlueprintType`, `BlueprintReadOnly`, `BlueprintCallable` giải quyết những quyền khác nhau.

Vì vậy, “đã thêm `UCLASS` nhưng không thấy biến” chưa phải một chẩn đoán. Bạn cần chỉ ra đang thiếu mô tả thuộc tính, quyền Blueprint hay đang nhìn nhầm Class Defaults với instance trong level.

### 2.1 Hai bước của quá trình build

UnrealBuildTool điều phối việc UHT phân tích phần khai báo cần reflection và sinh mã hỗ trợ, rồi compiler C++ xử lý mã dự án cùng mã sinh. Macro không thay thế compiler; một khai báo hợp lệ với C++ thuần vẫn có thể không thuộc tập cú pháp reflection mà UHT chấp nhận. [Epic: Unreal Header Tool, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-header-tool-for-unreal-engine?application_version=5.6).

```mermaid
flowchart TD
    A["Xác định dữ liệu cần cho Editor hoặc Blueprint"] --> B{"Có identity và vòng đời Actor?"}
    B -- Có --> C["UCLASS kế thừa AActor"]
    B -- Không --> D{"Tập lựa chọn hữu hạn?"}
    D -- Có --> E["UENUM với enum class và uint8"]
    D -- Không --> F["USTRUCT cho gói giá trị"]
    C --> G["Chọn UPROPERTY và UFUNCTION cần công khai"]
    E --> H["Khai báo trước nơi sử dụng"]
    F --> H
    H --> G
    G --> I["generated.h là include cuối trong header"]
    I --> J["UHT phân tích và sinh mã"]
    J --> K["Compiler C++ và linker"]
    K --> L["Kiểm tra kiểu, Details và pin Blueprint"]
    L --> M["Chạy ca thử instance và ghi bằng chứng"]
```

Một lỗi ở dòng đầu của header có thể kéo theo nhiều lỗi trong mã sinh. Sửa khai báo nguồn đầu tiên có liên quan; không chỉnh `*.generated.h`, không tự viết thay nội dung mã sinh và không xem việc xóa toàn bộ dự án là bước chẩn đoán mặc định.

## 3. Hợp đồng trước khi viết macro

### 3.1 Giả định môi trường

Mẫu hướng tới dự án **Unreal Engine 5.6**, C++ runtime module tên **ReflectionGallery**. Trong module đó, export macro là `REFLECTIONGALLERY_API`. Nếu tích hợp vào module có tên khác, thay macro bằng macro export thực tế của module, không đặt lại tên module chỉ để khớp bài.

Tạo class C++ kế thừa Actor bằng công cụ của Unreal Editor để dự án có nền tảng build phù hợp. Với mẫu này, các module runtime cơ bản `Core`, `CoreUObject`, `Engine` phải có trong dependencies liên quan của `ReflectionGallery.Build.cs`. Không cần thêm `UnrealEd` chỉ để dùng `UCLASS` trong runtime. Cách khai báo dependencies và tổ chức Public/Private tuân theo module của dự án. [Epic: Unreal Engine Modules, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-modules?application_version=5.6).

Hai file dưới đây đặt trong `Source/ReflectionGallery/` ở ví dụ module nhỏ. Nếu dự án dùng thư mục Public/Private, đặt header và source theo quy ước đó, rồi giữ include path phù hợp. Không tạo hai định nghĩa cùng tên khi class do wizard sinh đã tồn tại: thay nội dung đúng cặp file được chỉ định.

### 3.2 Bất biến dữ liệu

Cấu hình hợp lệ khi đồng thời thỏa:

- `CardId` khác `None`.
- `Caption` không rỗng.
- `GoalItems` nằm trong khoảng đóng 1–20.
- `Tone` thuộc ba giá trị mà bài định nghĩa.

Khi bắt đầu chơi, Actor chụp những giá trị cần thiết vào trạng thái runtime. Giao dịch `TryAddItems` tuân theo quy tắc **nhận toàn bộ hoặc không nhận**:

- Chỉ nhận số dương khi Actor đã sẵn sàng và chưa hoàn thành.
- Nếu số lượng yêu cầu lớn hơn phần còn thiếu, từ chối, không âm thầm cắt bớt.
- Mỗi lần nhận thành công tăng bộ đếm số lần nhận đúng một đơn vị.
- Mọi nhánh đều trả ra snapshot sau khi xử lý; từ chối không thay đổi tiến độ.
- Đạt đúng mục tiêu thì hoàn thành; những yêu cầu tiếp theo bị từ chối.

Nhờ mục tiêu tối đa 20 và mỗi lần nhận ít nhất 1, số lần nhận thành công trong một phiên của một bảng không vượt quá 20. Phạm vi nhỏ này giúp ta kiểm tra mọi chuyển trạng thái mà chưa phải giải bài toán kinh tế, mạng hoặc số lớn.

## 4. Header hoàn chỉnh: enum, hai struct và Actor

File `ReflectionDisplay.h`:

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ReflectionDisplay.generated.h"

class USceneComponent;

UENUM(BlueprintType)
enum class EExhibitTone : uint8
{
    Neutral = 0 UMETA(DisplayName = "Neutral"),
    Warm = 1 UMETA(DisplayName = "Warm"),
    Cool = 2 UMETA(DisplayName = "Cool")
};

USTRUCT(BlueprintType)
struct REFLECTIONGALLERY_API FExhibitCard
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Exhibit")
    FName CardId = NAME_None;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Exhibit")
    FText Caption = FText::GetEmpty();

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Exhibit",
        meta = (ClampMin = "1", ClampMax = "20", UIMin = "1", UIMax = "20"))
    int32 GoalItems = 3;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Exhibit")
    EExhibitTone Tone = EExhibitTone::Neutral;
};

USTRUCT(BlueprintType)
struct REFLECTIONGALLERY_API FExhibitSnapshot
{
    GENERATED_BODY()

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Exhibit")
    FName CardId = NAME_None;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Exhibit")
    int32 CurrentItems = 0;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Exhibit")
    int32 TargetItems = 0;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Exhibit")
    EExhibitTone Tone = EExhibitTone::Neutral;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Exhibit")
    bool bReady = false;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Exhibit")
    bool bComplete = false;
};

UCLASS(BlueprintType, Blueprintable)
class REFLECTIONGALLERY_API AReflectionDisplay : public AActor
{
    GENERATED_BODY()

public:
    AReflectionDisplay();

    UFUNCTION(BlueprintCallable, Category = "Exhibit")
    bool TryAddItems(int32 Amount, FExhibitSnapshot& OutSnapshot);

    UFUNCTION(BlueprintPure, Category = "Exhibit")
    FExhibitSnapshot GetSnapshot() const;

    UFUNCTION(BlueprintPure, Category = "Exhibit")
    FExhibitCard GetConfiguredCard() const;

    UFUNCTION(BlueprintPure, Category = "Exhibit")
    int32 GetAcceptedCalls() const;

protected:
    virtual void BeginPlay() override;

private:
    static bool IsKnownTone(EExhibitTone Value);

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Exhibit",
        meta = (AllowPrivateAccess = "true"))
    TObjectPtr<USceneComponent> SceneRoot;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Exhibit",
        meta = (AllowPrivateAccess = "true"))
    FExhibitCard Config;

    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Transient,
        Category = "Exhibit", meta = (AllowPrivateAccess = "true"))
    FExhibitSnapshot State;

    int32 NativeAcceptedCalls = 0;
};
```

### 4.1 Đọc header theo thứ tự phụ thuộc

`ReflectionDisplay.generated.h` tương ứng với chính tên file header. Nó là **include cuối**, không nhất thiết là dòng cuối của file. Forward declaration, enum, struct và class vẫn nằm sau nó. Đặt một include khác phía dưới generated include là lỗi cần sửa ở header nguồn. `GENERATED_BODY()` có trong struct và class ở mẫu; enum không dùng macro này.

`USTRUCT(BlueprintType)` đưa kiểu giá trị vào phạm vi dùng được làm kiểu biến Blueprint. Các trường muốn tham gia reflection được đánh dấu riêng bằng `UPROPERTY`. Không phải cứ một struct được đánh dấu là mọi thành viên C++ bên trong tự xuất hiện. [Epic: Structs, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/structs-in-unreal-engine?application_version=5.6).

`EExhibitTone` được khai báo trước `FExhibitCard`; cả hai struct được khai báo trước Actor sử dụng chúng. Enum dùng `enum class` để tên lựa chọn có phạm vi, ví dụ `EExhibitTone::Warm`; nền `uint8` là lựa chọn cụ thể cho enum Blueprint của bài. Đừng suy luận rằng một enum C++ nền bất kỳ sẽ tự được Blueprint hỗ trợ.

Ba enumerator có giá trị tường minh để ý nghĩa của ví dụ dễ đọc. Đây chưa phải hợp đồng tương thích dữ liệu lâu dài. Khi game đã lưu enum vào dữ liệu bên ngoài hoặc asset đã dùng rộng rãi, đổi tên, xóa hay đổi giá trị cần một kế hoạch chuyển đổi riêng.

### 4.2 Vì sao có cả BlueprintType và Blueprintable?

`BlueprintType` liên quan đến việc dùng class làm kiểu dữ liệu trong Blueprint; `Blueprintable` liên quan đến khả năng tạo Blueprint kế thừa class. Chúng không đồng nghĩa. Với Actor của bài, hai ý định được viết rõ dù một số khả năng có thể đã được thừa hưởng từ lớp cha. [Epic: Class Specifiers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/class-specifiers?application_version=5.6).

Export macro cũng không phải specifier reflection. Nó phục vụ ranh giới biên dịch/liên kết giữa module. Việc sửa `Blueprintable` không chữa được một macro export bị gõ sai tên.

## 5. Source hoàn chỉnh: reflection không thay thế logic nghiệp vụ

File `ReflectionDisplay.cpp`:

```cpp
#include "ReflectionDisplay.h"
#include "Components/SceneComponent.h"

AReflectionDisplay::AReflectionDisplay()
{
    PrimaryActorTick.bCanEverTick = false;

    SceneRoot = CreateDefaultSubobject<USceneComponent>(TEXT("SceneRoot"));
    SetRootComponent(SceneRoot);
}

bool AReflectionDisplay::IsKnownTone(EExhibitTone Value)
{
    switch (Value)
    {
    case EExhibitTone::Neutral:
    case EExhibitTone::Warm:
    case EExhibitTone::Cool:
        return true;

    default:
        return false;
    }
}

void AReflectionDisplay::BeginPlay()
{
    Super::BeginPlay();

    State = FExhibitSnapshot{};
    NativeAcceptedCalls = 0;

    State.CardId = Config.CardId;
    State.TargetItems = Config.GoalItems;
    State.Tone = Config.Tone;
    State.bReady =
        !Config.CardId.IsNone() &&
        !Config.Caption.IsEmpty() &&
        Config.GoalItems >= 1 &&
        Config.GoalItems <= 20 &&
        IsKnownTone(Config.Tone);
}

bool AReflectionDisplay::TryAddItems(
    int32 Amount,
    FExhibitSnapshot& OutSnapshot)
{
    bool bAccepted = false;

    if (State.bReady && !State.bComplete && Amount > 0)
    {
        const int32 Remaining =
            State.TargetItems - State.CurrentItems;

        if (Amount <= Remaining)
        {
            State.CurrentItems += Amount;
            State.bComplete =
                State.CurrentItems == State.TargetItems;

            ++NativeAcceptedCalls;
            bAccepted = true;
        }
    }

    OutSnapshot = State;
    return bAccepted;
}

FExhibitSnapshot AReflectionDisplay::GetSnapshot() const
{
    return State;
}

FExhibitCard AReflectionDisplay::GetConfiguredCard() const
{
    return Config;
}

int32 AReflectionDisplay::GetAcceptedCalls() const
{
    return NativeAcceptedCalls;
}
```

### 5.1 Constructor và BeginPlay không làm cùng một việc

Constructor đặt mặc định và tạo Scene Component. Nó không đi tìm bảng khác trong level hay đọc trạng thái gameplay đang chạy. Bước khởi tạo theo cấu hình instance diễn ra ở `BeginPlay`.

Sau `BeginPlay`, giao dịch đọc `State.TargetItems`, không đọc lại `Config.GoalItems` mỗi lần cộng. Điều đó làm hợp đồng rõ ràng: cấu hình là đầu vào cho phiên, còn State là trạng thái phiên. Thay cấu hình đang chơi bằng công cụ debug không phải API cập nhật được bài hỗ trợ.

Nếu bạn cần thay mục tiêu giữa phiên, phải thiết kế một hàm riêng: cho phép thay khi nào, có giảm mục tiêu xuống dưới tiến độ không, và tính lại hoàn thành ra sao. Thêm `BlueprintReadWrite` cho State không giải quyết các câu hỏi này.

### 5.2 Tại sao không đánh dấu NativeAcceptedCalls?

Biến này cố ý là thành viên C++ bình thường. Nó vẫn được tăng trong C++, nhưng không trở thành một property node chỉ vì class có `UCLASS`. Blueprint quan sát nó qua hàm `GetAcceptedCalls` đã đánh dấu `UFUNCTION`.

Đây là phép phân biệt quan trọng: **đưa một kết quả tính toán ra API** không đòi hỏi công khai toàn bộ bộ nhớ lưu kết quả. Trường hợp này không dùng con trỏ UObject nên việc bỏ `UPROPERTY` khỏi một số nguyên không tạo ra vấn đề GC cần giải quyết.

### 5.3 Hàm thuần không có nghĩa là chỉ chạy một lần

`TryAddItems` thay đổi trạng thái nên là `BlueprintCallable`, có luồng thực thi trong graph. Các getter chỉ trả giá trị, không sửa Actor nên dùng `BlueprintPure`. Không đặt tác dụng phụ vào getter thuần rồi dựa vào số lần một node được đánh giá. Pure không phải lời hứa cache kết quả. [Epic: UFunctions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/ufunctions-in-unreal-engine?application_version=5.6).

`OutSnapshot` là tham chiếu không const để hàm điền kết quả; trong node Blueprint, nó phục vụ output dữ liệu. Code gán output sau nhánh điều kiện để ngay cả yêu cầu bị từ chối cũng có snapshot xác định. Đừng chỉ gán output ở nhánh thành công rồi để bên gọi đoán dữ liệu còn lại có mới không.

## 6. Chọn specifier theo người sử dụng, không theo cảm giác

Với các property trong mẫu, hai trục quyền cần được đọc tách rời:

| Khai báo | Trong Details | Trong graph Blueprint |
| --- | --- | --- |
| `Config: EditAnywhere, BlueprintReadOnly` | Chỉnh được ở mặc định và instance | Có thể đọc; không có quyền gán property thông thường |
| `State: VisibleInstanceOnly, BlueprintReadOnly` | Quan sát trên instance, không chỉnh | Đọc để chẩn đoán |
| Trường của `FExhibitCard: EditAnywhere, BlueprintReadWrite` | Có thể cấu hình giá trị | Dùng khi tạo/sửa một biến struct cấu hình |
| `SceneRoot: VisibleAnywhere, BlueprintReadOnly` | Thấy component | Không cung cấp setter property cho tham chiếu gốc |

`EditDefaultsOnly` và `EditInstanceOnly` là lựa chọn khi hợp đồng chỉ cho chỉnh ở một trong hai nơi. Không ghép nhóm `Edit...` với `Visible...` như thể đó là hai mức quyền cộng dồn. [Epic: Properties, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties?application_version=5.6).

Trong bài, hai instance cố ý có mục tiêu khác nhau nên Config dùng `EditAnywhere`. Nếu sản phẩm quy định mọi bảng của một Blueprint phải cùng mục tiêu, bạn có lý do đổi sang `EditDefaultsOnly`; khi đó phải sửa cả cách tạo fixture và tiêu chí nghiệm thu. Không đổi macro riêng lẻ rồi giữ nguyên kỳ vọng cũ.

### 6.1 private không phải BlueprintReadOnly

`private:` thuộc luật truy cập C++. `BlueprintReadOnly` là quyền truy cập của graph. Ở các property private trong mẫu, `AllowPrivateAccess` thể hiện chủ ý cho graph đọc property mặc dù nó không phải API public C++.

Đừng xem những nhãn này là cơ chế phân quyền bảo mật. Đặc biệt, ReadOnly không phải lời hứa bất biến sâu của mọi đối tượng hoặc mọi trường dữ liệu mà một property có thể dẫn tới. Trong bài, bảo vệ chuyển trạng thái dựa vào API giao dịch, kiểu snapshot chỉ đọc và việc không cấp setter State, không dựa vào một nhãn đơn lẻ.

### 6.2 Metadata giúp tác giả, không thay thế kiểm tra runtime

`Category` giúp gom nhóm công cụ. `DisplayName` đổi nhãn trình bày của lựa chọn enum, không đổi tên `EExhibitTone::Warm` trong C++. `ClampMin`, `ClampMax`, `UIMin`, `UIMax` hỗ trợ nhập số trong Editor; `BeginPlay` vẫn kiểm tra khoảng hợp lệ.

Không dùng nhãn hiển thị để quyết định gameplay. Không giả định metadata luôn có để đọc ở runtime trong bản đóng gói. [Epic: Metadata Specifiers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/metadata-specifiers-in-unreal-engine?application_version=5.6).

Ví dụ, logic “nếu chuỗi dropdown bằng Warm thì cho cộng” là sai tầng. Code kiểm tra enum bằng `switch`, còn giao diện có thể dịch nhãn mà không thay chính sách giao dịch. Các nhãn tiếng Anh ngắn ở header chỉ để việc đối chiếu pin dễ dàng, không phải một hệ thống bản địa hóa hoàn chỉnh.

### 6.3 FName, FText và số đếm có vai trò khác nhau

Bài dùng `FName` cho mã nhận diện, `FText` cho tiêu đề người chơi đọc và `int32` cho số đếm. Đây là quy ước dữ liệu của fixture: mã dùng để đối chiếu A/B, tiêu đề không làm khóa, số đếm không dùng chuỗi.

`CardId` khác None chưa có nghĩa là duy nhất trên toàn level. Hai Actor vô tình có cùng mã vẫn có hai State riêng. Nếu muốn tìm Actor bằng mã, bạn cần thêm yêu cầu duy nhất và cách phát hiện trùng; bài hiện tại dùng reference instance trực tiếp để tránh nhập nhằng.

## 7. Tích hợp và kiểm tra dấu hiệu reflection trong Editor

**Phạm vi bằng chứng:** phần dưới là quy trình để người học thực hiện cùng kết quả kỳ vọng. Nội dung bài không kèm build log hay phiên chạy Unreal thực tế; không được ghi “đã build thành công” chỉ vì đã đọc mã.

### Bước 1: kiểm tra mã nguồn trước khi mở graph

Đối chiếu:

1. Tên header thực sự là `ReflectionDisplay.h`.
2. Generated include có đúng tên và là include cuối.
3. Export macro đúng module đang chứa file.
4. Hai struct có `GENERATED_BODY()`; Actor cũng có; enum không có.
5. Các tên khai báo và định nghĩa hàm giữa header/source khớp nhau.
6. Source include header của chính class và include Scene Component.
7. Không còn một class wizard sinh khác trùng định nghĩa.

Khi thêm hoặc thay đổi cấu trúc kiểu reflected, dùng quy trình build C++ phù hợp dự án. Nếu lớp/pin trong Editor không khớp header mới, dừng PIE, đóng Editor và build target Editor từ IDE/toolchain đã cấu hình, sau đó mở lại trước khi kết luận macro không hoạt động. Không xem Live Coding là bằng chứng chắc chắn rằng mọi thay đổi schema reflected đã được nạp đúng.

Nếu build lỗi, giữ lại lỗi đầu tiên liên quan header của bài, phiên bản engine, tên target và đoạn khai báo gây lỗi. Không chụp riêng một trang lỗi cuối dài nhưng bỏ mất dòng đầu.

### Bước 2: tạo Blueprint con

Sau khi người học build được class:

1. Tạo Blueprint dựa trên `ReflectionDisplay`, đặt tên `BP_ReflectionDisplay`.
2. Mở Class Defaults, tìm nhóm Exhibit và mở `Config`.
3. Đặt mặc định `CardId = COMMON`, `Caption = Bảng mẫu`, `GoalItems = 3`, `Tone = Warm`.
4. Compile Blueprint và lưu asset.
5. Kiểm tra SceneRoot trong cây Components; không thấy mesh là đúng vì mẫu chưa tạo mesh.

Việc class xuất hiện làm parent là một dấu hiệu cho hợp đồng class. Việc trường struct hiện trong Details và Tone có các lựa chọn là dấu hiệu khác. Không lấy một dấu hiệu thay cho cả ba.

### Bước 3: tạo hai instance độc lập

Trong một level kiểm thử, đặt hai instance của cùng `BP_ReflectionDisplay`:

| Nhãn Actor trong Outliner | CardId | Caption | GoalItems | Tone |
| --- | --- | --- | ---: | --- |
| `Display_A` | `R_A` | Góc cây | 3 | Warm |
| `Display_B` | `R_B` | Góc gốm | 5 | Cool |

Chỉnh các giá trị ở Config của **instance**, không quay lại Class Defaults để cố làm hai bảng khác nhau. Vị trí của chúng có thể khác nhau để tiện chọn, nhưng bài không kiểm tra hình học. Lưu level sau khi chỉnh cấu hình.

Trước khi Play, State có thể chỉ chứa các mặc định bằng không vì logic `BeginPlay` chưa chạy. Điều đó không chứng minh Config bị mất. Khi quan sát trạng thái đang chơi, hãy chọn đúng instance thuộc world PIE thay vì một bản Editor hoặc Class Defaults.

### Bước 4: kiểm tra các kiểu trong Blueprint

Trong một graph thử nghiệm phù hợp:

- Tạo biến kiểu `Exhibit Card`; tìm thao tác Make/Break cho struct này và quan sát các trường.
- Tạo biến kiểu `Exhibit Tone`; kiểm tra tập lựa chọn Neutral, Warm, Cool.
- Từ reference `Display_A`, tìm `Try Add Items`, `Get Snapshot`, `Get Configured Card`, `Get Accepted Calls`.
- Từ snapshot, dùng Break để đọc Card Id, Current Items, Target Items, Tone, Ready, Complete.
- Không kỳ vọng `NativeAcceptedCalls` xuất hiện như một property độc lập.

Make/Break hoặc việc tách pin struct là công cụ thao tác dữ liệu; nó không biến mọi bản sao thành một reference sống về Actor. Với mẫu này, hãy luôn biết node nào lấy dữ liệu và node nào thực sự gửi lệnh thay đổi Actor. [Epic: Struct Variables in Blueprints, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-struct-variables-in-unreal-engine?application_version=5.6).

## 8. Dựng graph kiểm thử có đầu vào và đầu ra rõ ràng

Ta dùng Level Blueprint làm bộ gọi tạm thời để không cần viết thêm một class gameplay chỉ phục vụ bài học. Không biến nó thành kiến trúc điều phối chính cho game lớn.

### 8.1 Chuẩn bị reference

Trong level kiểm thử:

1. Chọn Display_A trong Outliner, mở Level Blueprint và tạo reference tới đúng Actor đã chọn.
2. Làm tương tự với Display_B.
3. Đặt tên/comment cho hai reference để không nhầm với một class reference.
4. Dành một phím thử chưa được dự án sử dụng, ví dụ R, làm điểm bắt đầu chuỗi kiểm tra.
5. Đảm bảo viewport nhận focus khi Play; nếu phím bị hệ thống input khác xử lý, sửa đường kích hoạt thử trước, không sửa logic cộng.

Dùng sự kiện nhấn phím sau khi level đã bắt đầu thay vì cho một Actor tùy ý gọi Actor khác ngay trong BeginPlay. Như vậy, bài không dựa vào một thứ tự BeginPlay giữa hai Actor mà nó không thiết kế.

Thêm `DoOnce` sau sự kiện R nếu muốn một lần chạy ca trong mỗi phiên PIE. Bắt đầu phiên PIE mới cho mỗi ca ở phần sau. Đừng lặp lại chuỗi trên cùng State rồi so với kỳ vọng dành cho State ban đầu.

### 8.2 Chuỗi ghi nhận của một lần gọi

Với một lần gọi A nhận 1 vật phẩm, nối theo ý nghĩa sau:

```text
R Pressed
  -> DoOnce
  -> Display_A.TryAddItems(Amount = 1)
  -> ghi Return Value và OutSnapshot vào biến cục bộ/biến graph
  -> Break OutSnapshot
  -> Format Text
  -> Text To String
  -> Print String
```

Dòng in gợi ý:

```text
case=normal; id={CardId}; accepted={Accepted};
current={CurrentItems}; target={TargetItems};
ready={Ready}; complete={Complete}; calls={AcceptedCalls}
```

`AcceptedCalls` lấy từ `GetAcceptedCalls` trên **cùng target** sau lần gọi. Khi chuẩn bị các lần gọi liên tiếp, bảo đảm đường execution đi qua việc lưu/in kết quả trước khi gọi tiếp. Getter pure nên được đọc tại điểm bạn muốn quan sát, không dùng như bộ nhớ lịch sử.

Có thể in thêm một dòng cho B sau mỗi bước. Mục đích là phát hiện nhầm reference hoặc state chia sẻ, không phải chỉ nhìn A đạt 3 rồi tuyên bố thành công.

### 8.3 Phân biệt ba loại dữ liệu trên graph

- **Reference Actor:** xác định đối tượng nhận lệnh. Reference A và reference B phải trỏ hai instance khác nhau.
- **Snapshot:** giá trị trạng thái được lấy tại một thời điểm. Lưu S0 trước khi gửi lệnh nếu muốn so sánh quá khứ.
- **Config copy:** giá trị do `GetConfiguredCard` trả về. Thay GoalItems trong một biến copy rồi in nó không phải lệnh đổi mục tiêu runtime của Actor.

Nếu bạn nối lại một node `GetSnapshot` sau khi giao dịch đã chạy, đó là lần đọc mới, không phải snapshot cũ tự thay đổi. Muốn kiểm chứng tính lịch sử, phải lưu kết quả vào biến S0 trước.

## 9. Ma trận kiểm thử: mỗi ca có thể chạy độc lập

Mỗi ca dưới đây bắt đầu bằng một phiên PIE mới, trừ khi ghi rõ các bước liên tiếp trong cùng ca. Với ca không yêu cầu cấu hình lỗi, giữ bảng A/B như mục 7. Đầu ra là **kỳ vọng theo mã**, cần người học tự ghi quan sát thực tế.

### Ca 1: đạt đúng mục tiêu mà không ảnh hưởng B

Gọi trên A lần lượt `1`, `2`, `1`.

| Bước | Amount | Accepted | A Current/Target | A Complete | A AcceptedCalls | B Current/Target |
| --- | ---: | --- | --- | --- | ---: | --- |
| Sau BeginPlay | Không gọi | Không áp dụng | 0/3 | false | 0 | 0/5 |
| 1 | 1 | true | 1/3 | false | 1 | 0/5 |
| 2 | 2 | true | 3/3 | true | 2 | 0/5 |
| 3 | 1 | false | 3/3 | true | 2 | 0/5 |

Cả A/B phải Ready = true. Nếu B tăng cùng A, kiểm tra bạn có thực sự đọc B hay đang in lại snapshot của A. Code mẫu không có biến static chứa State, nên không nên quy lỗi ngay cho “struct luôn dùng chung bộ nhớ”.

### Ca 2: yêu cầu bị từ chối không để lại nửa giao dịch

Gọi trên A lần lượt `0`, `-1`, `4`, rồi `1`.

Kỳ vọng ba lần đầu Accepted = false, Current = 0, Complete = false, AcceptedCalls = 0. Lần cuối Accepted = true, Current = 1, AcceptedCalls = 1.

Ca này phân biệt hợp đồng nhận toàn bộ với hợp đồng “cộng tới mức có thể”. Nếu A nhận 3 khi Amount = 4, hành vi đã khác thiết kế dù không vượt giới hạn cuối cùng.

### Ca 3: lỗi cấu hình không bị hiểu nhầm là hoàn thành

Dừng PIE. Chỉ trên instance A, đặt CardId thành None; giữ tiêu đề và mục tiêu như cũ. B không đổi. Lưu hoặc ghi nhận đây là cấu hình tạm để hoàn nguyên sau ca.

Bắt đầu PIE mới và gọi A nhận 1:

- A Ready = false, Complete = false, Current = 0, Target = 3.
- A Accepted = false, AcceptedCalls = 0.
- B vẫn Ready = true và 0/5.

Dùng mã None thay vì cố ép GoalItems = 0 qua ô Editor có clamp. Ta cần một đầu vào lỗi thực sự có thể nhập trong fixture, không dựa vào giả định rằng UI cho phép giữ mọi giá trị ngoài khoảng.

Sau ca, dừng PIE và khôi phục CardId = R_A. Nếu không hoàn nguyên, các ca bình thường phía sau sẽ có tiền đề khác.

### Ca 4: bản sao cấu hình không phải setter của Actor

Với A hợp lệ, trước lần cộng đầu tiên:

1. Lấy `GetConfiguredCard`, lưu vào biến struct `LocalCard`.
2. Dùng Set Members in Exhibit Card trên chính biến LocalCard để đặt GoalItems = 9.
3. In LocalCard.GoalItems: kỳ vọng 9.
4. Gọi lại GetConfiguredCard của A: kỳ vọng GoalItems vẫn 3.
5. Gọi GetSnapshot của A: kỳ vọng TargetItems vẫn 3.
6. Gọi TryAddItems(4): kỳ vọng false, Current vẫn 0.

Điểm cần chứng minh là đường API trả giá trị. Không kéo dây tới một property khác hoặc dùng công cụ chỉnh trực tiếp instance trong PIE rồi coi đó là cùng thí nghiệm. Nếu thiết kế tương lai trả về một UObject reference bên trong struct, phải đánh giá riêng đối tượng được tham chiếu; sao chép struct không đồng nghĩa nhân bản cả cây đối tượng.

### Ca 5: snapshot cũ và lần đọc mới

Với A hợp lệ:

1. Lấy GetSnapshot, gán vào S0.
2. Gọi TryAddItems(1), lưu OutSnapshot thành S1.
3. Lấy GetSnapshot lần nữa, lưu thành S2.
4. In ba biến đã lưu.

Kỳ vọng S0.CurrentItems = 0, S1.CurrentItems = 1, S2.CurrentItems = 1; S0.TargetItems = S1.TargetItems = S2.TargetItems = 3. S0 không tự nhận cập nhật từ Actor. Ngược lại, nếu bạn chỉ nối ba dây vào cùng một getter pure mà không lưu kết quả ở các thời điểm khác nhau, bạn chưa tạo ra thí nghiệm này.

### Ca 6: cấu hình level và state phiên chơi

Giữ A có CardId R_A, GoalItems 3. Cho A nhận 1 trong PIE, rồi dừng PIE và bắt đầu phiên mới.

Kỳ vọng phiên mới A bắt đầu 0/3, AcceptedCalls = 0. Cấu hình đã lưu ở level trước đó vẫn là đầu vào; State phiên cũ không trở thành tiến độ đã lưu chỉ vì có UPROPERTY.

Đây là kiểm tra reset theo code mẫu, không phải chứng nhận rằng game đã có SaveGame, đã kiểm thử đóng gói hoặc đã giữ dữ liệu qua mọi loại editor workflow.

## 10. Reflection không tự giải quyết GC, lưu game hay multiplayer

### 10.1 Thành viên giá trị và reference UObject là hai câu chuyện khác nhau

Hai struct trong bài là các giá trị được Actor sở hữu hoặc trả về theo giá trị. Bản thân chúng không trở thành UObject có vòng đời GC độc lập chỉ vì có USTRUCT. Không dùng `NewObject<FExhibitCard>`; việc tạo `FExhibitCard{}` như một giá trị C++ là phù hợp với thiết kế.

SceneRoot là reference tới Scene Component được tạo bằng `CreateDefaultSubobject`. Mẫu dùng `UPROPERTY` cùng `TObjectPtr` để biểu đạt reference UObject trong lớp reflected. Một raw pointer thành viên không được engine biết đến không thể được suy ra là reference đã được theo dõi chỉ vì lớp chứa nó có UCLASS. Reference được theo dõi cũng không bảo đảm đối tượng sẽ không bị Destroy hay luôn hợp lệ cho mọi thao tác gameplay. [Epic: Unreal Object Handling, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-object-handling-in-unreal-engine?application_version=5.6).

Bài không đưa vào một UObject tự tạo khác nên chưa cần minh họa NewObject, Outer hay quản lý reference động. Đó là chủ ý giữ phép thử tập trung, không phải bỏ qua một bước bắt buộc của Actor này.

### 10.2 Transient không phải một hệ thống reset toàn năng

Trong mẫu, State có `Transient`, còn việc reset giá trị và kiểm tra cấu hình được viết rõ ở BeginPlay. Không dựa vào từ khóa này để đoán mọi bản copy, mọi vòng đời Editor hay mọi tình huống mạng đều sẽ tự có đúng giá trị.

Tương tự, property có reflection là một đầu vào cho nhiều cơ chế engine nhưng không tự tạo nút Save. Muốn giữ tiến độ giữa các phiên, cần thiết kế dữ liệu lưu, thao tác ghi/đọc, xử lý không có bản lưu và phiên bản dữ liệu. [Epic: Saving and Loading Your Game, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/saving-and-loading-your-game-in-unreal-engine?application_version=5.6).

### 10.3 Chưa có hợp đồng mạng

Mẫu không có khai báo replication, RPC, quyền server hoặc đồng bộ snapshot giữa máy. Hai instance trong cùng một phiên PIE không thay thế bài kiểm thử client/server. Thấy biến trong Blueprint không phải bằng chứng nó tự đi qua mạng.

Không thêm nhãn “multiplayer-ready”, “tự lưu”, “GC-safe trong mọi tình huống” vào nghiệm thu. Kết quả hợp lệ của bài chỉ là những gì ca thử đơn máy và kiểm tra schema thực sự chứng minh.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân cần kiểm tra trước | Hệ quả hoặc kết luận sai cần tránh | Cách sửa hoặc bằng chứng cần lấy |
| --- | --- | --- | --- |
| Không thấy ReflectionDisplay trong danh sách parent | Build target/module, class kế thừa, lỗi UHT chưa xử lý | Có file trên đĩa không nghĩa class đã được nạp | Đọc lỗi build đầu tiên, xác nhận đúng module và quy trình mở Editor |
| Báo lỗi liên quan generated include | Tên file không khớp hoặc còn include phía sau | Lỗi lan sang mã sinh làm vị trí lỗi trông xa nguyên nhân | Sửa header nguồn, không chỉnh generated header |
| Enum có trong C++ nhưng không chọn làm biến Blueprint | Thiếu hợp đồng Blueprint cho enum hoặc dùng kiểu nền không phù hợp mẫu | Compiler C++ và Blueprint không có cùng điều kiện sử dụng kiểu | Đối chiếu UENUM(BlueprintType), enum class, uint8 và build lại schema |
| Struct có kiểu nhưng thiếu trường trên pin | Trường không có UPROPERTY hoặc không được phơi bày đúng mục đích | Nhìn thấy tên struct chưa chứng minh từng trường đã được đăng ký | Kiểm tra chính trường thiếu, rồi refresh/rebuild theo workflow dự án |
| Không sửa được Config ở instance | Đã đổi thành EditDefaultsOnly hoặc đang chọn sai đối tượng | Class Defaults và instance là hai ngữ cảnh khác nhau | Đối chiếu hợp đồng, chọn instance thật trong level |
| Không có node Set State | State được thiết kế chỉ đọc | Người học tưởng reflection bị hỏng | Dùng TryAddItems; không mở setter để né API |
| Tưởng NativeAcceptedCalls bằng 0 mãi | Đang tìm property không reflected hoặc đọc nhầm instance | Không có property node không có nghĩa số nguyên không tồn tại | Gọi GetAcceptedCalls sau giao dịch trên cùng Actor |
| Mọi yêu cầu đều bị từ chối | CardId None, Caption rỗng, gọi trước khi sẵn sàng | Chỉ nhìn Amount hợp lệ mà bỏ qua tiền điều kiện | In Ready và kiểm tra cấu hình, chạy sau BeginPlay |
| A đúng nhưng B cũng có cùng tiến độ trong log | Reference hoặc dây snapshot dùng lại sai | Log giống nhau bị hiểu thành state static | In CardId của từng snapshot và kiểm tra target A/B |
| Snapshot “cũ” luôn mới | Getter pure được đánh giá lại thay vì lưu kết quả | Một node không phải kho lưu lịch sử | Gán S0 trước giao dịch rồi chỉ in biến đã lưu |
| Sửa LocalCard nhưng Actor không đổi | Đang sửa một giá trị copy | Nhầm dữ liệu trả về với API thay đổi chủ sở hữu | Đây là kỳ vọng; muốn đổi runtime phải thiết kế lệnh riêng |
| Nhập ngoài giới hạn ở một đường khác làm cấu hình lỗi | Nhầm metadata với quy tắc runtime | UI thuận tiện không bao phủ mọi đầu vào | Giữ validation trong mã và ca thử cấu hình lỗi khả thi |
| Sau Play lại thấy Count bằng 0 | BeginPlay của phiên mới reset State | Reflection bị nhầm với lưu tiến độ | Phân biệt cấu hình level và SaveGame |
| Thay nhãn enum làm logic so chuỗi hỏng | Logic dựa DisplayName | Nhãn phục vụ người đọc có thể thay đổi | So sánh enum, không so nhãn hiển thị |

Khi ghi lỗi, dùng một câu có cả tiền đề và kết quả: “PIE mới, A có R_A/3/Warm, lần TryAddItems(4) trả true và Current = 3”. Câu đó chỉ ra việc nhận một phần trái hợp đồng. “Reflection lỗi” không đủ để người khác tái hiện.

## 12. Sản phẩm mẫu: hồ sơ ReflectionGallery đầu-cuối

### 12.1 Đầu vào, đầu ra và nhánh ngoại lệ

Sản phẩm mẫu là bộ bảng trưng bày đã định nghĩa trọn vẹn ở mục 3–9, không phải một đoạn macro đứng riêng. Đầu vào cố định là UE 5.6, module ReflectionGallery, cặp `ReflectionDisplay.h/.cpp` ở mục 4–5 và hai instance cùng Blueprint: A = R_A/3/Warm, B = R_B/5/Cool. Caption lần lượt là Góc cây và Góc gốm; các ca bình thường dùng cấu hình hợp lệ này.

Đầu ra bàn giao gồm cặp mã nguồn đầy đủ, asset `BP_ReflectionDisplay`, level chứa A/B với Config riêng và hồ sơ đối chiếu từng ca. Đường đi đầu-cuối là tích hợp đúng module → build target Editor → tạo Blueprint con → lưu cấu hình instance → nối bộ gọi ở mục 8 → chạy riêng sáu ca ở mục 9 → ghi quan sát và kết luận theo bảng dưới. Mỗi lần khởi động ca mới phải reset bằng phiên PIE mới như tiền đề đã nêu; không cộng kết quả từ các ca độc lập.

Nhánh ngoại lệ có hai mức: Amount 4 trên A còn 3 chỗ phải bị từ chối toàn bộ, còn CardId None làm Actor không Ready ngay từ đầu phiên. Cả hai vẫn trả snapshot xác định và không tăng AcceptedCalls. Sau ca cấu hình lỗi, khôi phục R_A trước khi đánh giá ca khác; nếu build hoặc graph chưa chạy thì dừng ở cổng tương ứng, không tự điền kết quả kỳ vọng vào cột quan sát.

### 12.2 Nghiệm thu: kỳ vọng đối chiếu quan sát thực tế

Các mục dưới đây là cổng kiểm tra dành cho người thực hành, không phải báo cáo rằng chúng đã được chạy. Cột **Quan sát thực tế** được khởi tạo trung thực là chưa kiểm tra; thay bằng giá trị/log thật sau khi tự thực hiện. Mỗi dòng cần ghi cả phiên bản engine, target hoặc ca thử để người khác tái hiện được.

| Mã | Điều cần chứng minh / thao tác | Kết quả kỳ vọng | Quan sát thực tế | Bằng chứng chấp nhận được |
| --- | --- | --- | --- | --- |
| R1 | Tích hợp header/source vào runtime module rồi build target Editor | UHT, compiler và linker không báo lỗi từ cặp mẫu; tên export macro khớp module thật | Chưa chạy build | Build log đúng target và engine của người học, gồm lỗi đầu tiên nếu thất bại |
| R2 | Tạo Blueprint con sau build | Parent là ReflectionDisplay; asset BP_ReflectionDisplay compile được trong Editor | Chưa mở Editor kiểm tra | Asset và parent được quan sát trong Editor, không chỉ ảnh header |
| R3 | Tạo biến enum/struct và kiểm tra Details/pin | Exhibit Tone có Neutral/Warm/Cool; Exhibit Card và Exhibit Snapshot có trường reflected tương ứng; NativeAcceptedCalls không có property node riêng | Chưa kiểm tra schema trong Editor | Kiểu biến, dropdown, Make/Break và pin/Details tương ứng |
| R4 | Quan sát Config trên hai instance cùng Blueprint | A = R_A/3/Warm, Caption Góc cây; B = R_B/5/Cool, Caption Góc gốm; sau BeginPlay cả hai Ready true | Chưa kiểm tra instance | Cấu hình từng instance và snapshot ban đầu, phân biệt với Class Defaults |
| R5a | Ca 1: A nhận 1, 2, 1 trong cùng phiên | Accepted lần lượt true/true/false; Current 1/3/3; Complete false/true/true; AcceptedCalls 1/2/2; Target luôn 3 | Chưa chạy ca 1 | Log từng bước có Accepted, OutSnapshot và GetAcceptedCalls cùng target |
| R5b | Ca 2: PIE mới, A nhận 0, -1, 4, 1 | Ba lần đầu false/Current 0/Complete false/Calls 0; lần cuối true/Current 1/Complete false/Calls 1; Target 3 | Chưa chạy ca 2 | Bốn kết quả độc lập theo bước; nhận 3 khi yêu cầu 4 là không đạt dù Current chưa vượt Target |
| R6 | Ca 3: A có CardId None, PIE mới, nhận 1 | Ready false, Complete false, Current 0, Target 3, Accepted false, AcceptedCalls 0; B Ready true, Current/Target 0/5 | Chưa chạy ca 3 | Log A/B và cấu hình lỗi; ghi đã khôi phục R_A sau ca |
| R7a | Ca 4: sửa LocalCard.GoalItems thành 9 rồi yêu cầu A nhận 4 | LocalCard là 9; GetConfiguredCard.GoalItems và State.TargetItems vẫn 3; Accepted false, Current 0, Calls 0, Ready true, Complete false | Chưa chạy ca 4 | Log biến copy, lần đọc mới từ Actor và snapshot sau lần gọi |
| R7b | Ca 5: lưu S0, A nhận 1 thành S1, đọc S2 | Current của S0/S1/S2 là 0/1/1; Target đều 3; Ready đều true, Complete đều false; Calls sau lệnh là 1 | Chưa chạy ca 5 | Ba biến được lưu đúng thứ tự execution; không thay bằng ba dây getter đọc sau lệnh |
| R8 | Đọc B sau từng bước thay đổi A ở ca 1 | B giữ CardId R_B, Ready true, Complete false, Current/Target 0/5 và AcceptedCalls 0 | Chưa đối chiếu log A/B | Log có CardId của cả A/B, xác nhận hai reference trỏ hai instance khác nhau |
| R9 | Ca 6: A nhận 1, dừng PIE, bắt đầu phiên mới | Trước dừng Current 1, Calls 1; phiên mới Current/Target 0/3, Calls 0, Ready true, Complete false; Config level vẫn R_A/3/Warm | Chưa chạy ca 6 | Log trước/sau phiên và cấu hình đã lưu; không ghi nhận SaveGame chưa xây |
| R10 | Rà giới hạn của báo cáo nghiệm thu | Chỉ kết luận schema và các ca đơn máy đã có bằng chứng; không gắn nhãn đã đóng gói, replication hay kiểm thử GC động | Chưa có bằng chứng UE thực nghiệm để kết luận các khả năng ngoài mẫu | Báo cáo tách rõ đọc mã, build, chạy Editor và những việc ngoài phạm vi |

Hồ sơ tối thiểu nên giữ: phiên bản engine, tên module/target, cặp mã nguồn, cấu hình A/B, bảng kết quả từng ca và lỗi nếu có. Nếu build chưa chạy, trạng thái R1 là **chưa kiểm tra**, không tự đổi thành đạt dựa trên việc các dấu ngoặc đã cân bằng. Một dòng chỉ đạt khi mọi giá trị quan sát khớp kỳ vọng và có bằng chứng của chính lần thử đó; chỉ một bước lệch cũng cần ghi không đạt cùng tiền đề tái hiện. Dòng chưa kiểm tra không được tính là đạt, và việc đủ cấu trúc tài liệu không thay thế nghiệm thu thực thi.

### 12.3 Lý do thiết kế đáng giữ lại

- Chọn một Actor không có Tick để tác dụng phụ chỉ xuất hiện khi gọi lệnh.
- Chọn cấu hình nhỏ và mục tiêu 1–20 để phép tính được kiểm chứng bằng bảng, không cần hệ thống số liệu khác.
- Trả snapshot kể cả khi từ chối để người gọi có thể hiển thị một kết quả nhất quán.
- Cố ý để một số nguyên không reflected nhằm tách “có trong bộ nhớ C++” và “có property trong engine”.
- Chọn hai instance cùng class thay vì hai class riêng để lộ lỗi nhầm Class Defaults hoặc reference.
- Không thêm UI, lưu game hoặc mạng vào fixture vì chúng tạo thêm điều kiện mà ca thử reflection chưa thể chứng minh.

## 13. Bài thực hành

Mỗi bài là một bài toán riêng. Không cần sửa bài trước mới làm được bài sau. Với câu cần Editor, chỉ ghi kết quả chạy sau khi bạn thực sự thực hiện.

### Bài 1: phân loại dữ liệu cho một kệ sách

Một kệ sách có nhãn “Đang sắp”, “Sẵn sàng”, “Tạm đóng”; một gói cấu hình gồm mã kệ và sức chứa; và một đối tượng có vị trí trong level.

Chọn enum, struct và class cho ba vai trò. Nêu macro reflection nào cần dùng để người thiết kế cấu hình trong Editor và Blueprint có biến kiểu tương ứng. Không được giải thích bằng câu “vì Unreal bắt buộc mọi thứ như vậy”.

### Bài 2: tìm lỗi theo tầng

Một bạn nói: “Header đã có UCLASS nên int32 PrivateCount ở private chắc chắn có node Get; nếu chưa có thì thêm Blueprintable sẽ chữa được”.

Chỉ ra ít nhất ba nhầm lẫn trong nhận định này. Đề xuất một cách công khai **kết quả đọc** mà không công khai property PrivateCount.

### Bài 3: chọn quyền cho preset

Một game quy định cấu hình mục tiêu chỉ chỉnh ở Blueprint Class Defaults; người đặt instance trong level không được chỉnh mục tiêu. Blueprint gameplay chỉ được đọc preset.

Hãy chọn specifier cho property cấu hình, giải thích điều gì thay đổi so với Config của bài và vì sao bạn không chỉ thay bằng VisibleAnywhere. Nêu một kiểm tra Editor chứng minh lựa chọn đúng.

### Bài 4: lập bảng giao dịch

Một bảng hợp lệ có CurrentItems = 2, TargetItems = 5, Complete = false, AcceptedCalls = 1. Trạng thái này đến từ một lần nhận 2 trước đó.

Theo đúng hợp đồng nhận toàn bộ, gọi tiếp các Amount `4`, `3`, `-1`. Lập bảng Accepted, CurrentItems, Complete, AcceptedCalls sau mỗi lần. Giải thích vì sao không có phép cộng vượt giới hạn xảy ra.

### Bài 5: phân biệt dữ liệu copy với dữ liệu sở hữu

Một graph lưu SnapshotOld = GetSnapshot trước khi gọi TryAddItems(1). Sau đó graph in SnapshotOld.CurrentItems và một lần GetSnapshot mới. Cả hai giá trị được người học báo là 1 dù Actor ban đầu ở 0.

Nêu hai khả năng về graph/bằng chứng cần kiểm tra trước khi kết luận struct copy bị hỏng. Không được trả lời rằng mọi struct Unreal đều deep copy mọi UObject.

### Bài 6: metadata và đầu vào xấu

Bạn thêm ClampMin = 1 cho sức chứa của một struct. Một đồng đội muốn xóa kiểm tra runtime vì “đã có clamp”.

Viết một phản biện ngắn. Sau đó đề xuất một ca lỗi có thể thực hiện bằng Editor bình thường trong fixture của bài, với kết quả kỳ vọng đầy đủ của Ready, Accepted và CurrentItems.

### Bài 7: thêm tông mới mà không làm rộng API tùy tiện

Bạn muốn thêm lựa chọn `Muted` cho EExhibitTone. Liệt kê những chỗ trong bài cần xem xét: khai báo, validation, graph xử lý lựa chọn và ca thử. Phân biệt thay một DisplayName với thêm một enumerator thực sự.

Không cần viết hệ thống chuyển đổi asset hoàn chỉnh; phải chỉ ra tại sao không được tự ý sắp xếp lại giá trị của enum đã dùng trong dữ liệu sản phẩm.

### Bài 8: đánh giá một tuyên bố nghiệm thu

Một báo cáo ghi: “Đã nhìn thấy BlueprintType trong code, vậy class đã build; UPROPERTY giúp dữ liệu sống mãi, tự lưu và tự đồng bộ nhiều máy”.

Viết lại báo cáo thành ba câu trung thực, phân biệt điều đã kiểm tra tĩnh, điều cần chạy Editor và các khả năng nằm ngoài sản phẩm hiện tại.

<details>
<summary>Đáp án gợi ý cho bài tập tự thực hành</summary>

**Bài 1.** Ba lựa chọn nhãn phù hợp một UENUM(BlueprintType) có enum class nền uint8. Gói cấu hình phù hợp USTRUCT(BlueprintType), các trường cần công cụ truy cập có UPROPERTY thích hợp. Đối tượng trong level phù hợp UCLASS kế thừa AActor. Nếu Blueprint cần kế thừa và giữ biến tham chiếu, làm rõ ý định Blueprintable/BlueprintType của class. Sự khác biệt nằm ở tập lựa chọn, gói giá trị và đối tượng có vòng đời world, không nằm ở độ dài khai báo.

**Bài 2.** UCLASS không tự biến mọi thành viên thành property; private là phạm vi C++, không phải quyền graph; Blueprintable nói về kế thừa Blueprint, không công khai một biến. Có thể giữ PrivateCount là số nguyên C++ riêng tư và thêm getter public có UFUNCTION(BlueprintPure). Getter phải thực sự không có tác dụng phụ. Khi muốn công khai một property private, phải thiết kế quyền property/metadata phù hợp, không đổi public chỉ để thử may rủi.

**Bài 3.** Một property cấu hình dùng EditDefaultsOnly cùng BlueprintReadOnly phù hợp yêu cầu. Nó khác EditAnywhere ở nơi cho phép chỉnh. VisibleAnywhere chỉ quan sát, không cung cấp đúng quyền chỉnh preset mà tác giả Blueprint cần. Trong Editor, kiểm tra có thể đổi ở Class Defaults nhưng không chỉnh property đó trên instance đặt trong level; graph chỉ đọc, không cấp setter property thông thường. Quyền với các cấu trúc lồng nhau vẫn cần xem riêng nếu sản phẩm mở thêm API.

**Bài 4.**

| Amount | Accepted | CurrentItems | Complete | AcceptedCalls |
| ---: | --- | ---: | --- | ---: |
| 4 | false | 2 | false | 1 |
| 3 | true | 5 | true | 2 |
| -1 | false | 5 | true | 2 |

Ban đầu còn thiếu 3 nên Amount 4 bị loại trước khi cộng. Amount 3 nhận đúng phần còn thiếu. Sau đó Complete đã true; số âm cũng không đáp ứng điều kiện số dương. Không có nhánh nào cộng 4 rồi mới chữa lại bằng clamp.

**Bài 5.** Kiểm tra SnapshotOld đã được gán vào biến trước lệnh hay chỉ là dây nối tới getter pure được đọc sau. Kiểm tra Actor đã thật sự bắt đầu ở 0 và chuỗi chỉ chạy một lần, không phải log của lần nhấn R thứ hai. Nếu biến S0 được lưu trước giao dịch đúng cách trong fixture, S0.CurrentItems phải còn 0. Với struct có UObject reference trong một thiết kế khác, copy reference không nhân bản đối tượng được trỏ tới; không suy rộng thí nghiệm này thành deep clone mọi dữ liệu.

**Bài 6.** Metadata hỗ trợ nhập liệu trong công cụ, còn logic phải giữ bất biến khi nhận dữ liệu qua các đường khác. Không xóa validation chỉ vì một ô UI có clamp. Trong fixture, để CardId None rồi bắt đầu PIE mới và gọi Amount 1: Ready false, Accepted false, CurrentItems 0, AcceptedCalls 0. Ca này không cần ép một ô số có clamp nhận giá trị ngoài khoảng.

**Bài 7.** Thêm một enumerator tường minh không đụng các giá trị cũ; cập nhật IsKnownTone nếu Muted là hợp lệ; tìm các Switch on Exhibit Tone cần nhánh mới; thêm fixture Muted và xác nhận Ready cùng xử lý trình bày đúng. DisplayName chỉ là nhãn của một lựa chọn đã có. Dữ liệu/asset đã tham chiếu enum cần được xem xét tương thích trước khi đổi tên, xóa hoặc đổi giá trị; bài không bảo đảm tự chuyển đổi mọi trường hợp.

**Bài 8.** “Đã đọc header/source và đối chiếu cấu trúc macro; chưa có build log của dự án tích hợp.” “Cần build đúng target và kiểm tra parent class, property/pin và các ca giao dịch trong Editor.” “Fixture chưa có SaveGame hay replication; reflection không chứng minh đối tượng bất tử hoặc tiến độ đã được lưu.” Một báo cáo tốt có thể rất ngắn nhưng không được đổi điều chưa kiểm tra thành thành công.

</details>

## 14. Câu hỏi tự kiểm tra

Tự trả lời trước khi mở đáp án:

1. Một USTRUCT có BlueprintType nhưng một trường không có UPROPERTY: điều gì không thể mặc nhiên kỳ vọng về trường đó?
2. Vì sao enum của bài có uint8 nhưng không có GENERATED_BODY?
3. Sự khác nhau thực dụng giữa BlueprintType và Blueprintable là gì?
4. Config có EditAnywhere nhưng BlueprintReadOnly có mâu thuẫn không?
5. Vì sao NativeAcceptedCalls không cần UPROPERTY để phép cộng C++ hoạt động?
6. Sau yêu cầu bị từ chối, OutSnapshot có được trả dữ liệu xác định không? Dòng mã nào bảo đảm?
7. Vì sao GetSnapshot không được tăng bộ đếm truy vấn bên trong nếu giữ hợp đồng pure?
8. Điều gì giúp hai Actor có State riêng, và log nào giúp phát hiện bạn đọc nhầm Actor?
9. Thêm UPROPERTY có đủ để giữ tiến độ sau khi thoát game không?
10. Một build chưa chạy nên được ghi thế nào trong bảng nghiệm thu?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Không thể kỳ vọng trường tự trở thành property reflected, xuất hiện trong công cụ hay truy cập qua graph chỉ nhờ macro ở cấp struct. Nó vẫn có thể là thành viên C++ bình thường.
2. uint8 là kiểu nền tường minh phù hợp mẫu enum Blueprint; GENERATED_BODY dùng ở struct/class trong mẫu, không phải phần cần thêm vào enum.
3. BlueprintType liên quan dùng class làm kiểu dữ liệu; Blueprintable liên quan tạo Blueprint kế thừa. Không dùng một từ để thay mọi ý nghĩa của từ kia.
4. Không. Trục chỉnh Details và trục đọc/ghi graph khác nhau. Mẫu cho tác giả chỉnh cấu hình nhưng không cung cấp quyền gán property Config thông thường trong gameplay graph.
5. Compiler C++ vẫn quản lý thành viên số nguyên đó và code tăng nó trực tiếp. Reflection là một cơ chế bổ sung; getter reflected có thể cung cấp kết quả đọc mà không biến storage thành property.
6. Có. Lệnh OutSnapshot = State nằm sau toàn bộ nhánh kiểm tra, trước return, nên cả nhánh nhận và nhánh từ chối đều ghi output.
7. Getter sẽ có tác dụng phụ và có thể bị đánh giá lại theo graph. Khi muốn đo số lần gọi, thiết kế một lệnh có execution hoặc cơ chế đo riêng, không giấu vào một truy vấn pure.
8. State là thành viên instance, không phải static. In CardId cùng CurrentItems cho A và B sau mỗi giao dịch; trước hết xác nhận hai reference khác nhau.
9. Không. Cần thiết kế và thực hiện luồng lưu/đọc riêng. Trong bài, BeginPlay reset State mỗi phiên.
10. Ghi “chưa kiểm tra” cùng bước còn thiếu. Có thể ghi “đã đối chiếu tĩnh”, nhưng không chuyển nó thành “build thành công” hoặc “đã chạy ca thử”.

</details>

## 15. Checklist nghiệm thu / rà soát

- [ ] Tôi giải thích được vì sao bài dùng enum, value struct và Actor cho ba vai trò khác nhau.
- [ ] Generated include khớp tên header và là include cuối.
- [ ] Export macro khớp module thật; tôi không sửa generated code.
- [ ] Tôi phân biệt được UPROPERTY với một thành viên C++ bình thường.
- [ ] Tôi đọc quyền Details và quyền Blueprint thành hai trục riêng.
- [ ] Tôi không dùng metadata hiển thị thay validation runtime.
- [ ] Tôi có bằng chứng parent BP_ReflectionDisplay, trường enum/struct và Config A = R_A/3/Warm, B = R_B/5/Cool, hoặc đánh dấu các cổng Editor chưa kiểm tra.
- [ ] Tôi đã ghi sáu ca trong mục 9 bằng quan sát so với kỳ vọng R5a–R9, có Accepted, snapshot và AcceptedCalls khi áp dụng, hoặc đánh dấu từng ca chưa chạy.
- [ ] Tôi đối chiếu LocalCard 9 với Config/Target 3 và S0/S1/S2 = 0/1/1; tôi không nhầm snapshot đã lưu với một lần gọi getter mới.
- [ ] Tôi không suy ra GC, SaveGame, replication hay packaged build từ việc nhìn thấy một property.
- [ ] Tôi biết điều gì đã kiểm tra tĩnh và điều gì còn cần bằng chứng từ engine.

## Tài liệu tham khảo

Các liên kết dưới đây là nguồn Epic, ưu tiên ngữ cảnh UE 5.6. Đọc cùng phiên bản engine bạn thực hành; nếu trang chuyển sang bản khác, kiểm tra bộ chọn phiên bản trước khi áp dụng khác biệt API.

1. [Objects in Unreal Engine](https://dev.epicgames.com/documentation/en-us/unreal-engine/objects-in-unreal-engine?application_version=5.6): mô hình UObject, khai báo class và vai trò của các macro thành viên.
2. [Structs in Unreal Engine](https://dev.epicgames.com/documentation/en-us/unreal-engine/structs-in-unreal-engine?application_version=5.6): khai báo struct phản ánh và cách đưa kiểu giá trị ra Blueprint.
3. [Properties](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties?application_version=5.6): tra chính xác nhóm Edit/Visible và quyền đọc/ghi property.
4. [Class Specifiers](https://dev.epicgames.com/documentation/en-us/unreal-engine/class-specifiers?application_version=5.6): phân biệt ý định của BlueprintType và Blueprintable.
5. [Metadata Specifiers](https://dev.epicgames.com/documentation/en-us/unreal-engine/metadata-specifiers-in-unreal-engine?application_version=5.6): tra metadata công cụ, nhãn và giới hạn nhập liệu.
6. [UFunctions](https://dev.epicgames.com/documentation/en-us/unreal-engine/ufunctions-in-unreal-engine?application_version=5.6): công khai hàm cho Blueprint và phân biệt callable/pure.
7. [Unreal Header Tool](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-header-tool-for-unreal-engine?application_version=5.6): hiểu vị trí bước sinh mã trong quá trình build.
8. [Struct Variables in Blueprints](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-struct-variables-in-unreal-engine?application_version=5.6): luyện thao tác Make/Break, pin và biến struct.
9. [Unreal Object Handling](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-object-handling-in-unreal-engine?application_version=5.6): đọc tiếp khi thiết kế có reference UObject động và cần hiểu giới hạn theo dõi reference.
10. [Saving and Loading Your Game](https://dev.epicgames.com/documentation/en-us/unreal-engine/saving-and-loading-your-game-in-unreal-engine?application_version=5.6): xem luồng lưu game riêng thay vì suy ra từ UPROPERTY.
11. [Unreal Engine Modules](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-modules?application_version=5.6): đối chiếu module, dependencies và vị trí cặp header/source trong dự án thật.

**Điểm kết thúc:** bạn có một mẫu dữ liệu reflected đủ nhỏ để giải thích đến từng macro, cùng kế hoạch kiểm chứng rằng Editor, Blueprint và logic runtime nhìn cùng một hợp đồng. Chỉ chuyển từ “mẫu đã viết” sang “đã chạy đúng” khi chính bằng chứng build và các ca thử của bạn cho phép kết luận đó.
