# Công bố UFUNCTION và lựa chọn cách mở rộng hành vi trong Blueprint

> **Trọng tâm:** một hàm được Blueprint gọi chưa chắc là một hàm được Blueprint thay thế. Hãy tách ba quyết định: ai sở hữu trạng thái, ai được yêu cầu thay đổi trạng thái và phần nào thật sự được phép tùy biến. Trong bài này, C++ giữ quy tắc của quầy triển lãm; Blueprint chỉ yêu cầu thêm đơn vị và tùy biến cách trình bày kết quả.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chọn `BlueprintCallable` hoặc `BlueprintPure` theo hợp đồng của hàm, không chọn chỉ vì muốn node gọn.
2. Phân biệt điểm gọi native, điểm mở rộng `BlueprintImplementableEvent` và điểm mở rộng `BlueprintNativeEvent` có hành vi mặc định.
3. Giải thích vì sao C++ gọi tên event gốc, còn thân mặc định được viết ở hàm có hậu tố `_Implementation`.
4. Xây dựng một Actor mà trạng thái hợp lệ không phụ thuộc việc Blueprint có override hay có gọi parent hay không.
5. Lập ca kiểm tra cho native fallback, Blueprint override, parent call, lời gọi không hợp lệ và lời gọi lồng trong callback.

## 1. Bối cảnh và phạm vi

**Bối cảnh:** dự án Unreal Engine 5.6, gameplay cục bộ một người chơi, phối hợp C++ với Blueprint. Nội dung tập trung vào API gameplay của Actor, không triển khai inventory hoàn chỉnh, UI framework, lưu game, RPC, replication, authority hay tác vụ đa luồng.

**Kiến thức cần có:** biết tạo C++ Actor, tạo Blueprint con, đặt Actor vào level, nối execution pin và data pin, đọc struct/enum cơ bản. Không cần chuẩn bị tài nguyên ngoài: phần nhìn có thể dùng một Text Render Component.

Các đoạn mã là thiết kế học tập tự chứa cho một module giả định tên `FunctionGallery`. Bảng kết quả trong bài là **kỳ vọng suy ra từ mã**, không phải log đã thu từ Unreal Editor. Bài này không khẳng định mã đã được build hoặc chạy.

## 2. Hai câu hỏi khác nhau: gọi hàm và thay thế hành vi

Xét một quầy triển lãm ảo có sức chứa năm đơn vị:

- Người dùng yêu cầu thêm hai đơn vị.
- C++ kiểm tra dữ liệu và quyết định có chấp nhận không.
- C++ cập nhật số lượng nếu yêu cầu hợp lệ.
- Blueprint có thể trình bày “Đã nhận 2/5” bằng chữ, màu hoặc hiệu ứng.

Nếu chỉ hỏi “làm sao cho Blueprint thấy hàm này?”, bạn dễ công bố quá nhiều quyền. Câu hỏi tốt hơn là:

- Blueprint cần **đọc** dữ liệu?
- Blueprint cần **gửi lệnh**?
- C++ muốn **thông báo** cho Blueprint?
- Blueprint có được **thay thế một thuật toán** không?
- Nếu không có Blueprint xử lý, hệ thống phải làm gì?

Một `UFUNCTION` là hàm tham gia hệ thống reflection của Unreal; specifier bổ sung hợp đồng để engine và Blueprint sử dụng hàm. Nó không biến mọi hàm thành điểm override. Xem phần khai báo và danh sách specifier trong [UFunctions, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/ufunctions-in-unreal-engine?application_version=5.6).

Bảng dưới là **quyết định thiết kế của ví dụ**, không phải các cặp lựa chọn loại trừ nhau trong mọi API:

| Nhu cầu ở quầy triển lãm | Cơ chế được chọn | Bên chịu trách nhiệm |
|---|---|---|
| Yêu cầu thêm một số đơn vị | `BlueprintCallable` | Blueprint gọi; C++ quyết định và cập nhật |
| Đọc số lượng hiện tại | `BlueprintPure`, `const` | C++ trả snapshot, không thay trạng thái |
| Tạo câu chữ có mặc định | `BlueprintNativeEvent` | C++ có fallback; Blueprint có thể override |
| Đưa câu chữ ra bảng hiển thị | `BlueprintImplementableEvent` | Blueprint tùy chọn nhận và trình bày |
| Kiểm tra sức chứa | Hàm native không mở thành event | C++ giữ quy tắc bắt buộc |
| Giữ số lượng và phiên bản trạng thái | Thành viên private | Chính instance Actor sở hữu |

`BlueprintCallable` và `BlueprintNativeEvent` có thể cùng xuất hiện khi một API thật sự cần vừa được Blueprint gọi vừa được Blueprint override. Trong bài này, hai hook trình bày chỉ được native gọi; không thêm `BlueprintCallable` vào chúng vì chưa có nhu cầu gọi trực tiếp từ graph khác.

### 2.1. Callable không đồng nghĩa với overridable

Một hàm native được công bố bằng `BlueprintCallable` cho phép graph gọi nó. Nếu muốn cho Blueprint thay thân hàm, cần thiết kế điểm mở rộng riêng.

Lệnh `TryAddUnits` trong ví dụ không được khai báo thành Blueprint event. Blueprint không thay thế phần kiểm tra sức chứa bằng một graph khác. Nó chỉ gửi tham số và nhận biên nhận.

Ngược lại, `DescribeSnapshot` chủ ý là hook tùy biến câu chữ. Cho phép thay câu chữ không có nghĩa là giao cho graph quyền thay quy tắc nhận đơn vị.

### 2.2. “Sự kiện” không tự xảy ra và không tự phát cho mọi nơi

Tên chứa chữ `Event` không tạo một hệ thống quan sát toàn cục. Trong ví dụ:

- C++ phải chủ động gọi hook.
- Lời gọi hướng vào một instance cụ thể.
- Hook không phải multicast delegate.
- Nó không tự tìm các widget đang quan tâm.
- Nó không tự phát lại cho đối tượng xuất hiện muộn.
- Nó không tự biến thành RPC.

Nếu cần nhiều người nghe, đồng bộ mạng hoặc lưu lịch sử, phải thiết kế các cơ chế đó riêng. Hai Blueprint event của bài chỉ là hai điểm dispatch trong cùng đường gọi cục bộ.

## 3. Pure là một cam kết, không phải mẹo giấu execution pin

Trong graph, lệnh cần thứ tự rõ ràng; truy vấn cần kết quả. Một getter nhẹ thường phù hợp với pure, còn thao tác làm thay đổi gameplay hoặc gây tác động nhìn thấy cần đường execution rõ ràng.

Tài liệu [Functions, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6) mô tả pure theo cam kết không sửa trạng thái, còn impure chạy theo execution pin.

Ví dụ đúng:

```cpp
UFUNCTION(BlueprintPure, Category = "Exhibit|Query")
FExhibitSnapshot GetSnapshot() const;
```

Ví dụ sai về hợp đồng:

```cpp
// Phản ví dụ: không sử dụng trong sản phẩm.
UFUNCTION(BlueprintPure, Category = "Exhibit|Query")
int32 ReadAndConsumeOne();
```

`ReadAndConsumeOne` vừa đọc vừa tiêu thụ một đơn vị. Giấu mutation trong getter khiến kết quả phụ thuộc cách graph lấy dữ liệu. Chỉ nối thêm một node hiển thị cũng có thể làm lộ lỗi thiết kế.

Trong fixture của bài:

- `GetSnapshot` chỉ sao chép bốn giá trị nhỏ.
- Nó không tăng bộ đếm số lượt đọc.
- Nó không phát event.
- Nó không ghi log, tải asset, spawn Actor hay sửa giao diện.
- Nó không lấy số ngẫu nhiên mới cho mỗi lần đọc.
- Không giả định kết quả pure tự được lưu lại cho các lần dùng sau.

Nếu cần giữ một kết quả để đối chiếu sau một lệnh, lưu nó vào biến local hoặc biến test tại điểm execution tương ứng. Đừng dùng hai dây từ getter đang đọc “hiện tại” để đại diện cho “trước” và “sau”.

`const` cũng không thay thế việc xem xét side effect: nó không chứng minh mọi đối tượng được tham chiếu đều bất biến. Với API exposed có `const`, hãy kiểm tra node thực tế và hợp đồng pure/impure; trường hợp cần execution pin dù là `const` có thể công bố `BlueprintPure=false` theo tài liệu UFunctions.

## 4. Bài toán xuyên suốt: quầy triển lãm chỉ nhận đủ hoặc từ chối

Ta tạo `AExhibitCounter` với các quy tắc sau:

1. Mỗi instance có `Capacity`, mặc định bằng `5`.
2. Cấu hình hợp lệ nằm trong khoảng `1..100`.
3. Trạng thái runtime ban đầu là `Used=0` và `Revision=0`.
4. Chỉ nhận số nguyên dương.
5. Nếu yêu cầu vượt phần còn trống, từ chối toàn bộ, không nhận một phần.
6. Mỗi lần nhận thành công tăng `Revision` đúng một.
7. Mọi từ chối giữ nguyên `Used` và `Revision`.
8. Hiển thị chỉ chạy sau khi trạng thái đã hợp lệ hoặc khi yêu cầu refresh.
9. Trong khi đang dispatch trình bày, lệnh gọi lồng vào sẽ trả `Busy`.
10. Không override nào được trực tiếp ghi vào state private của Actor.

`Revision` là phiên bản thay đổi thành công của **instance này**, không phải thời gian, sequence trên mạng hay ID bền vững. Vì không có reset và tối đa nhận được 100 lần mỗi lần ít nhất một đơn vị, revision của fixture cũng bị chặn ở 100.

### 4.1. Phân biệt state thật, snapshot và biên nhận

| Dữ liệu | Ý nghĩa | Có sở hữu trạng thái thật không? |
|---|---|---|
| `Used`, `Revision` private trong Actor | Giá trị gameplay hiện hành | Có |
| `FExhibitSnapshot` | Bản sao giá trị tại lúc đọc | Không |
| `FExhibitReceipt` | Yêu cầu, quyết định, ảnh trước và sau | Không |
| Chuỗi `FText` từ formatter | Cách diễn đạt một snapshot | Không |
| Text Render Component | Hình ảnh người dùng nhìn thấy | Không |

Ngay cả khi Blueprint thay một bản sao dữ liệu đang giữ, nó không sửa ngược vào `Used` private. Vì vậy không dùng chữ đang hiển thị làm nguồn chân lý để quyết định còn sức chứa hay không.

### 4.2. Luồng xử lý tổng quát

```mermaid
flowchart TD
    A["Blueprint gọi TryAddUnits"] --> B["Chụp Before và khởi tạo Receipt"]
    B --> C{"Đang dispatch trình bày?"}
    C -- Có --> D["Busy; không đổi state"]
    C -- Không --> E{"Cấu hình đã sẵn sàng?"}
    E -- Không --> F["NotReady; không đổi state"]
    E -- Có --> G{"Units lớn hơn 0?"}
    G -- Không --> H["InvalidUnits; không đổi state"]
    G -- Có --> I{"Units còn nằm trong sức chứa?"}
    I -- Không --> J["CapacityExceeded; không nhận một phần"]
    I -- Có --> K["C++ cập nhật Used và Revision"]
    K --> L["Chụp After; Decision là Applied"]
    L --> M["RefreshPresentation bật guard"]
    M --> N["Gọi DescribeSnapshot qua wrapper"]
    N --> O["BP override hoặc native Implementation"]
    O --> P["ApplyPresentation nhận snapshot và FText"]
    P --> Q["Tắt guard; trả Receipt"]
    D --> R["Trả Receipt có Before bằng After"]
    F --> R
    H --> R
    J --> R
```

Bốn nhánh từ chối không gọi hook trình bày trong thiết kế này. Nếu muốn hiện lý do từ chối, phía gọi đọc `Decision` trong receipt để hiển thị riêng; không sửa quy tắc lõi chỉ để đổi màu thông báo.

## 5. Sản phẩm mẫu: fixture quầy triển lãm

Sản phẩm đầu-cuối gồm cặp `ExhibitCounter.h` / `ExhibitCounter.cpp` đầy đủ dưới đây, các graph Blueprint ở mục 7 và hồ sơ nghiệm thu ở mục 8. Đầu vào là một instance có `Capacity=5`; đầu ra cần đối chiếu là receipt sau từng command, snapshot độc lập với phần nhìn và text do hook chọn. Không cần receiver để lõi gameplay vẫn giữ đúng quy tắc.

Giả định tạo một C++ game module tên `FunctionGallery` trong dự án UE 5.6:

- File header: `Source/FunctionGallery/ExhibitCounter.h`.
- File source: `Source/FunctionGallery/ExhibitCounter.cpp`.
- API macro: `FUNCTIONGALLERY_API`.
- Các dependency nền tảng của game module: `Core`, `CoreUObject`, `Engine`.

Nếu áp dụng vào module tên khác, dùng đúng API macro của module đó; không sao chép `FUNCTIONGALLERY_API` một cách máy móc. Đây không phải một plugin độc lập hoặc một dự án hoàn chỉnh có sẵn file build.

Chỉ cần Actor và Scene Component. Phần C++ không yêu cầu Text Render Component, widget, mesh, Niagara hoặc asset bên ngoài. Blueprint con sẽ thêm Text Render để quan sát kết quả.

Khi bổ sung kiểu reflected hoặc đổi chữ ký hàm, hãy build cấu hình Editor của dự án bằng quy trình thông thường, kiểm tra thông báo UnrealHeaderTool và C++, rồi compile Blueprint phụ thuộc. Nếu Editor đang giữ node theo chữ ký cũ, đóng/mở lại asset hoặc làm mới node sau khi bản native đúng đã được nạp; không coi Live Coding là bằng chứng mọi thay đổi reflection đã được cập nhật.

### 5.1. Header đầy đủ

```cpp
// ExhibitCounter.h
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ExhibitCounter.generated.h"

class USceneComponent;

UENUM(BlueprintType)
enum class EExhibitDecision : uint8
{
    NotReady,
    Busy,
    InvalidUnits,
    CapacityExceeded,
    Applied
};

USTRUCT(BlueprintType)
struct FUNCTIONGALLERY_API FExhibitSnapshot
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Exhibit")
    int32 Used = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Exhibit")
    int32 Capacity = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Exhibit")
    int32 Revision = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Exhibit")
    bool bReady = false;
};

USTRUCT(BlueprintType)
struct FUNCTIONGALLERY_API FExhibitReceipt
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Exhibit")
    int32 RequestedUnits = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Exhibit")
    EExhibitDecision Decision = EExhibitDecision::NotReady;

    UPROPERTY(BlueprintReadOnly, Category = "Exhibit")
    FExhibitSnapshot Before;

    UPROPERTY(BlueprintReadOnly, Category = "Exhibit")
    FExhibitSnapshot After;
};

UCLASS(Blueprintable)
class FUNCTIONGALLERY_API AExhibitCounter : public AActor
{
    GENERATED_BODY()

public:
    AExhibitCounter();

    UFUNCTION(BlueprintCallable, Category = "Exhibit|Command")
    FExhibitReceipt TryAddUnits(int32 Units);

    UFUNCTION(BlueprintPure, Category = "Exhibit|Query")
    FExhibitSnapshot GetSnapshot() const;

    UFUNCTION(BlueprintCallable, Category = "Exhibit|Presentation")
    void RefreshPresentation();

protected:
    virtual void BeginPlay() override;

    // Presentation customization; not the admission rule.
    UFUNCTION(BlueprintNativeEvent, Category = "Exhibit|Presentation")
    FText DescribeSnapshot(const FExhibitSnapshot& Snapshot);

    virtual FText DescribeSnapshot_Implementation(
        const FExhibitSnapshot& Snapshot);

    // Optional presentation receiver; no native body.
    UFUNCTION(BlueprintImplementableEvent, Category = "Exhibit|Presentation")
    void ApplyPresentation(
        const FExhibitSnapshot& Snapshot,
        const FText& StatusText);

private:
    UPROPERTY(VisibleAnywhere, Category = "Exhibit")
    TObjectPtr<USceneComponent> SceneRoot;

    UPROPERTY(EditDefaultsOnly, Category = "Exhibit|Config",
        meta = (ClampMin = "1", ClampMax = "100"))
    int32 Capacity = 5;

    int32 Used = 0;
    int32 Revision = 0;
    bool bReady = false;
    bool bDispatchingPresentation = false;
};
```

`ExhibitCounter.generated.h` nằm sau các include khác trong header. `UENUM` và `USTRUCT` mô tả những kiểu được đưa qua ranh giới reflection; nếu hàm reflected dùng kiểu không được hỗ trợ, thêm `UFUNCTION` không tự giải quyết lỗi đó.

Hai hook nằm ở phần protected của thiết kế C++. Điểm quan trọng trong bài không phải dùng access specifier để bảo vệ trước mọi graph tùy ý, mà là **không có setter phản chiếu cho state lõi** và không biến quyết định nhận đơn vị thành event có thể override.

`Capacity` được chỉnh ở Class Defaults của Blueprint con, không phải là một lệnh sửa cấu hình runtime. `ClampMin` và `ClampMax` hỗ trợ thao tác Editor; mã vẫn kiểm tra miền cấu hình ở runtime trước khi sẵn sàng.

### 5.2. Source đầy đủ

```cpp
// ExhibitCounter.cpp
#include "ExhibitCounter.h"
#include "Components/SceneComponent.h"

#define LOCTEXT_NAMESPACE "ExhibitCounter"

AExhibitCounter::AExhibitCounter()
{
    PrimaryActorTick.bCanEverTick = false;

    SceneRoot = CreateDefaultSubobject<USceneComponent>(TEXT("SceneRoot"));
    SetRootComponent(SceneRoot);
}

void AExhibitCounter::BeginPlay()
{
    Super::BeginPlay();

    Used = 0;
    Revision = 0;
    bDispatchingPresentation = false;
    bReady = Capacity >= 1 && Capacity <= 100;

    if (!bReady)
    {
        UE_LOG(
            LogTemp,
            Warning,
            TEXT("ExhibitCounter %s: invalid Capacity=%d"),
            *GetName(),
            Capacity);
        return;
    }

    RefreshPresentation();
}

FExhibitSnapshot AExhibitCounter::GetSnapshot() const
{
    FExhibitSnapshot Snapshot;
    Snapshot.Used = Used;
    Snapshot.Capacity = Capacity;
    Snapshot.Revision = Revision;
    Snapshot.bReady = bReady;
    return Snapshot;
}

FExhibitReceipt AExhibitCounter::TryAddUnits(int32 Units)
{
    FExhibitReceipt Receipt;
    Receipt.RequestedUnits = Units;
    Receipt.Before = GetSnapshot();
    Receipt.After = Receipt.Before;

    if (bDispatchingPresentation)
    {
        Receipt.Decision = EExhibitDecision::Busy;
        return Receipt;
    }

    if (!bReady)
    {
        Receipt.Decision = EExhibitDecision::NotReady;
        return Receipt;
    }

    if (Units <= 0)
    {
        Receipt.Decision = EExhibitDecision::InvalidUnits;
        return Receipt;
    }

    const int32 Remaining = Capacity - Used;
    if (Units > Remaining)
    {
        Receipt.Decision = EExhibitDecision::CapacityExceeded;
        return Receipt;
    }

    Used += Units;
    ++Revision;

    Receipt.Decision = EExhibitDecision::Applied;
    Receipt.After = GetSnapshot();

    UE_LOG(
        LogTemp,
        Display,
        TEXT("ExhibitCounter %s: accepted +%d; Used=%d/%d; Revision=%d"),
        *GetName(),
        Units,
        Used,
        Capacity,
        Revision);

    RefreshPresentation();
    return Receipt;
}

void AExhibitCounter::RefreshPresentation()
{
    if (!bReady || bDispatchingPresentation)
    {
        return;
    }

    bDispatchingPresentation = true;

    const FExhibitSnapshot Snapshot = GetSnapshot();
    const FText StatusText = DescribeSnapshot(Snapshot);
    ApplyPresentation(Snapshot, StatusText);

    bDispatchingPresentation = false;
}

FText AExhibitCounter::DescribeSnapshot_Implementation(
    const FExhibitSnapshot& Snapshot)
{
    return FText::Format(
        LOCTEXT("DefaultCounterText", "Exhibit {0}/{1} | r{2}"),
        FText::AsNumber(Snapshot.Used),
        FText::AsNumber(Snapshot.Capacity),
        FText::AsNumber(Snapshot.Revision));
}

#undef LOCTEXT_NAMESPACE
```

### 5.3. Những chi tiết làm nên hợp đồng

**Thứ nhất, lệnh không cộng trước rồi mới sửa sai.** Nó kiểm tra `Units > Remaining` trước khi cộng. Với invariant `0 <= Used <= Capacity <= 100`, phép trừ và phép cộng thành công đều nằm trong miền nhỏ. Không cần clamp để “che” một yêu cầu vượt sức chứa.

**Thứ hai, biên nhận được chụp trước khi dispatch.** Khi `Decision=Applied`, `After` đã chứa state được chấp nhận. Hook chỉ nhận dữ liệu để trình bày; nó không là bước phê duyệt cuối cùng.

**Thứ ba, log chấp nhận nằm ở lõi native.** Blueprint bỏ parent của formatter không xóa được bước cập nhật và log này. Nếu native fallback chứa một thao tác bắt buộc khác, thiết kế sẽ mong manh hơn vì override có thể bỏ qua fallback.

**Thứ tư, `RefreshPresentation` không tăng revision.** Chạy lại cách trình bày không phải một lần nhận đơn vị mới. Đây là lý do không tăng state trong formatter hoặc event hiển thị.

**Thứ năm, guard chỉ chống gọi lồng đồng bộ trong fixture.** `bDispatchingPresentation` không phải khóa đa luồng, cơ chế chống gian lận, replication hoặc hàng đợi giao dịch. Nó chặn `TryAddUnits` gọi trở lại ngay trong formatter/receiver, và chặn refresh gọi lồng. Một yêu cầu mới ở thời điểm sau vẫn là yêu cầu mới bình thường.

**Thứ sáu, guard được giữ trên toàn bộ hai hook.** Không có early return giữa lúc bật và tắt guard trong đoạn này. Không thêm latent action vào hợp đồng để mong guard còn giữ đến một callback ở frame sau. Bài giả định các hook kết thúc đồng bộ, không phá hủy Actor, không sửa lifecycle và không có tác vụ bất đồng bộ.

**Thứ bảy, lifecycle phải được tôn trọng.** Trước khi phần khởi tạo native hoàn tất, `bReady` còn false. Không dựa vào việc đặt lệnh trong Blueprint Event BeginPlay của chính Actor để khẳng định nó chạy sau toàn bộ phần native phía sau `Super::BeginPlay()`. Bộ thử sẽ đợi snapshot sẵn sàng rồi mới gửi chuỗi lệnh.

## 6. Đọc đúng đường dispatch của BlueprintNativeEvent

Trong header có hai chữ ký:

```cpp
UFUNCTION(BlueprintNativeEvent, Category = "Exhibit|Presentation")
FText DescribeSnapshot(const FExhibitSnapshot& Snapshot);

virtual FText DescribeSnapshot_Implementation(
    const FExhibitSnapshot& Snapshot);
```

Trong source chỉ định nghĩa thân:

```cpp
FText AExhibitCounter::DescribeSnapshot_Implementation(
    const FExhibitSnapshot& Snapshot)
{
    // Native fallback.
    return FText::AsNumber(Snapshot.Used);
}
```

Đoạn rút gọn trên chỉ minh họa vị trí thân; khi triển khai fixture, giữ bản đầy đủ `FText::Format` ở mục 5, không thêm một định nghĩa thứ hai.

Luồng cần nhớ:

```text
C++ gọi DescribeSnapshot(Snapshot)
          |
          v
    Dispatch reflected
          |
          +-- Có Blueprint override -> graph override
          |
          +-- Không có override ----> DescribeSnapshot_Implementation
```

Không tự viết lại thân wrapper `AExhibitCounter::DescribeSnapshot` trong `.cpp`. Unreal sinh phần cần thiết để dispatch; thân mặc định của bạn nằm ở `_Implementation`.

Cũng không gọi thẳng `DescribeSnapshot_Implementation` ở đường gameplay nếu ý định là tôn trọng Blueprint override. Gọi thẳng thân native sẽ bỏ qua lựa chọn dispatch mà người dùng API trông đợi.

Hậu tố `_Implementation` ở đây phục vụ native event. Việc một cơ chế khác cũng sử dụng hậu tố tương tự không biến hàm này thành RPC. Không có specifier mạng nào được khai báo trong fixture.

### 6.1. Không override

Một instance native `AExhibitCounter`, hoặc Blueprint con không override formatter, dùng câu mặc định:

```text
Exhibit 0/5 | r0
Exhibit 2/5 | r1
Exhibit 5/5 | r2
```

Đây là mẫu chữ kỳ vọng với cách định dạng số thông thường; văn hóa ngôn ngữ và font của môi trường có thể ảnh hưởng cách hiển thị. Kết quả logic cần đối chiếu vẫn là các trường số trong snapshot.

Nếu không implement `ApplyPresentation`, câu chữ được tạo nhưng không tự xuất hiện trên thế giới. Không có receiver nhìn thấy không đồng nghĩa lệnh thất bại: đọc receipt và log lõi để phân biệt.

### 6.2. Override có parent call

Blueprint có thể lấy kết quả formatter cha rồi trang trí:

```text
Describe Snapshot override
    -> Parent: Describe Snapshot(Snapshot)
    -> Format Text: "VIP | {Base}"
    -> Return Value
```

Nếu parent trả `Exhibit 2/5 | r1`, phiên bản này kỳ vọng trả `VIP | Exhibit 2/5 | r1`.

Thao tác gọi parent là lựa chọn tường minh trong graph. Tutorial chính thức [Variables, Timers, and Events, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/quick-start-guide-to-variables-timers-and-events-in-unreal-engine-cpp?application_version=5.6) minh họa cách thêm parent call khi Blueprint override native event.

Với lớp kế thừa nhiều tầng, “parent” là triển khai cha trong chuỗi kế thừa, không phải lời hứa luôn nhảy thẳng về lớp C++ gốc. Muốn hiểu hiệu ứng tổng thể phải đọc chuỗi override đang dùng.

### 6.3. Override không gọi parent

Blueprint cũng có thể tạo câu riêng từ snapshot:

```text
Describe Snapshot override
    -> Break Exhibit Snapshot
    -> Format Text: "Style B: {Used}/{Capacity}"
    -> Return Value
```

Khi đó native fallback không được chạy cho lần dispatch này. Với thiết kế bài học, điều đó được phép vì fallback chỉ tạo câu chữ.

Không được chuyển kiểm tra sức chứa vào formatter rồi yêu cầu designer “nhớ gọi parent”. Một quy tắc bắt buộc mà có thể bỏ qua bằng cách không nối parent không còn là quy tắc được kiến trúc bảo đảm.

## 7. BlueprintImplementableEvent: có người nhận thì trình bày

`ApplyPresentation` có khai báo reflected nhưng không có thân native:

```cpp
UFUNCTION(BlueprintImplementableEvent, Category = "Exhibit|Presentation")
void ApplyPresentation(
    const FExhibitSnapshot& Snapshot,
    const FText& StatusText);
```

Không thêm `ApplyPresentation_Implementation`. Đó không phải native event có fallback.

Ở fixture:

- C++ không cần biết thành phần nhìn là Text Render hay widget.
- Blueprint không cần biết chi tiết phép kiểm tra sức chứa.
- Blueprint nhận một snapshot và câu chữ đã được chọn.
- Nếu chưa có receiver, thao tác lõi vẫn phải có nghĩa.

Tài liệu [Exposing Gameplay Elements to Blueprints, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/exposing-gameplay-elements-to-blueprints-visual-scripting-in-unreal-engine?application_version=5.6) phân biệt event chỉ có triển khai Blueprint với native event có mặc định. Hàm không có kết quả trả về hoặc out parameter thường được thực hiện dưới dạng event trong graph; hàm trả kết quả như formatter được override dưới dạng function.

Chữ “optional” trong bài là yêu cầu của thiết kế: phần nhìn có thể thiếu nhưng state phải đúng. Nếu sản phẩm thật bắt buộc có một asset trình bày, hãy kiểm tra asset/configuration ở khâu thích hợp; không chờ một hook không được implement rồi suy diễn rằng hệ thống tự báo lỗi.

### 7.1. Tạo Blueprint chỉ có receiver

1. Sau khi bản native đã được build và nạp đúng, tạo Blueprint con của `AExhibitCounter` tên `BP_ExhibitVisual`.
2. Trong Class Defaults, giữ `Capacity=5`.
3. Thêm một Text Render Component làm con của SceneRoot, đặt tên `CounterText`.
4. Chỉnh vị trí, hướng và kích thước chữ để camera của level nhìn thấy. Đây là cấu hình hiển thị, không ảnh hưởng sức chứa.
5. Trong Event Graph, thêm event `Apply Presentation` từ danh sách override/event được kế thừa.
6. Nối execution từ event sang `Set Text` của `CounterText`.
7. Nối `Status Text` vào giá trị text.
8. Compile và lưu Blueprint.

Không override `Describe Snapshot` trong biến thể này. Receiver hiển thị đúng câu mà native fallback tạo ra.

Không đặt `Try Add Units` trong event receiver của biến thể cơ bản. Receiver chỉ trình bày dữ liệu; ca cố tình gọi lồng sẽ được làm riêng để kiểm tra guard.

### 7.2. Tạo Blueprint tùy biến câu chữ, vẫn dùng receiver

Tạo Blueprint con của `BP_ExhibitVisual` tên `BP_ExhibitDecorated`:

1. Mở danh sách Overrides, chọn `Describe Snapshot`.
2. Trên node entry của override, dùng `Add Call to Parent Function`.
3. Đưa tham số `Snapshot` từ entry vào parent call.
4. Nối execution entry → parent call → return.
5. Dùng `Format Text` với mẫu `VIP | {Base}`.
6. Nối giá trị trả từ parent vào `Base`, kết quả Format Text vào Return Value.
7. Không thêm phép ghi state, lệnh nhận đơn vị hoặc latent action.

Giữ receiver từ lớp cha. Một thay đổi ở formatter giờ làm toàn bộ phần nhìn dùng câu mới, nhưng không sửa đường xác thực.

Tạo một Blueprint con riêng `BP_ExhibitReplacement` từ `BP_ExhibitVisual` để thử biến thể không parent. Đừng dùng một instance đã đầy rồi kết luận override khác làm mất state; mỗi biến thể cần lượt Play mới hoặc một Actor mới chưa nhận đơn vị.

### 7.3. Lấy đúng instance

Trong level có thể có hai quầy giống hệt nhau. Biến tham chiếu đến quầy A không đại diện cho quầy B.

Khi thử:

- Đặt một instance mỗi lần thử cơ bản.
- Chọn instance trong level và tạo reference ở Level Blueprint.
- Đặt tên reference dễ phân biệt, chẳng hạn `StationUnderTest`.
- Đọc snapshot và gửi lệnh qua cùng reference.
- Khi log tên Actor có hậu tố tự sinh, dùng tên đó để đối chiếu chứ không giả định mọi instance có cùng tên chính xác.

Không dùng `Get All Actors Of Class` rồi lấy phần tử đầu như một cam kết rằng đó là quầy đang nhìn. Fixture nhỏ vẫn cần identity rõ ràng.

## 8. Bộ thử end-to-end và bằng chứng cần thu

### 8.1. Chuẩn bị driver tạm trong Level Blueprint

Để không phụ thuộc thứ tự BeginPlay giữa các Actor, tạo driver thử nhỏ:

```text
Event Tick của Level Blueprint
    -> Is Valid(StationUnderTest)
    -> Get Snapshot
    -> Branch(bReady)
    -> Do Once
    -> Run Suite
```

`Run Suite` là custom event hoặc một nhóm node gọi tuần tự các lệnh trong bảng bên dưới. `Do Once` chỉ mở khi snapshot đã ready. Mỗi lần bắt đầu lượt PIE mới, driver bắt đầu lại theo lifecycle của lượt đó.

Đây là driver học tập, không phải đề xuất polling mỗi frame cho hệ thống sản phẩm. Actor C++ của bài không bật tick. Khi hoàn tất, bỏ driver hoặc thay bằng test harness của dự án.

Nếu `StationUnderTest` không hợp lệ hoặc mãi không ready, không ép bỏ guard để chạy thử. Ghi lại reference/configuration/lifecycle đang sai. Không có receipt thành công thì chưa có cơ sở đánh giá formatter.

Sau mỗi lệnh:

1. Lưu receipt ngay vào một biến riêng đúng kiểu, chẳng hạn `R1`, `R2` và `R3`.
2. Break receipt để đọc `Decision`, `Before` và `After`.
3. Ghi số lượng, revision và requested units vào một bảng ghi của bạn.
4. Với lệnh thành công, quan sát text và log lõi.
5. Không lấy snapshot ở cuối cả chuỗi để gán làm kết quả của mọi bước.

Có thể in thông tin bằng `Print String` trong môi trường thử hoặc theo dõi bằng debugger. Một ảnh text đúng không thay thế được dữ liệu receipt.

### 8.2. Chuỗi thử A: đủ, sai đầu vào và vượt giới hạn

**Điều kiện đầu:** một instance mới, `Capacity=5`, đã ready; `Used=0` và `Revision=0`. Các hàng dưới chạy **liên tiếp trên chính instance đó**.

| Mã ca | Lời gọi | Decision kỳ vọng | Used trước → sau | Revision trước → sau |
|---|---|---|---|---|
| A1 | `TryAddUnits(2)` | `Applied` | `0 → 2` | `0 → 1` |
| A2 | `TryAddUnits(0)` | `InvalidUnits` | `2 → 2` | `1 → 1` |
| A3 | `TryAddUnits(4)` | `CapacityExceeded` | `2 → 2` | `1 → 1` |
| A4 | `TryAddUnits(3)` | `Applied` | `2 → 5` | `1 → 2` |
| A5 | `TryAddUnits(1)` | `CapacityExceeded` | `5 → 5` | `2 → 2` |

Dữ kiện phải khớp:

- A3 không nhận thêm ba đơn vị cho vừa chỗ; nó từ chối cả yêu cầu bốn.
- A2 không tăng revision dù lệnh có được gọi.
- Chỉ A1 và A4 là lệnh được chấp nhận.
- Không cộng số lượng của A3/A5 vào state.
- `Before` và `After` đều chứa `Capacity=5`, `bReady=true`.
- `RequestedUnits` vẫn giữ số người gọi gửi vào, kể cả khi bị từ chối.

Sau A5, gọi `RefreshPresentation` hai lần. Snapshot sau mỗi lần vẫn là `Used=5`, `Revision=2`. Text có thể được áp dụng lại hai lần, nhưng không có lần nhận đơn vị mới.

Log lõi tương ứng A1 có nội dung số kỳ vọng:

```text
accepted +2; Used=2/5; Revision=1
```

Log A4 tương ứng:

```text
accepted +3; Used=5/5; Revision=2
```

Tên Actor và tiền tố logging phụ thuộc môi trường. Các dòng trên là **mẫu kỳ vọng**, không phải bản ghi một lần chạy thật.

### 8.3. Chuỗi thử B: ma trận fallback và override

Mỗi hàng là **một lượt độc lập**, bắt đầu từ `Used=0`, `Revision=0` rồi chạy A1.

| Biến thể | Formatter | Receiver | State sau A1 | Điều cần quan sát |
|---|---|---|---|---|
| B1: Actor native | Không BP override | Không có | `2/5, r1` | Receipt/log có kết quả; không tự có bảng chữ |
| B2: `BP_ExhibitVisual` | Native fallback | Text Render | `2/5, r1` | Text có dạng `Exhibit 2/5 \| r1` |
| B3: `BP_ExhibitDecorated` | Override có parent | Kế thừa receiver | `2/5, r1` | Text có tiền tố `VIP \|` |
| B4: `BP_ExhibitReplacement` | Override không parent | Kế thừa receiver | `2/5, r1` | Text theo mẫu Style B; state không đổi quy tắc |

B1 chứng minh gameplay không bắt buộc có receiver. B2 kiểm tra C++ → Blueprint. B3 kiểm tra parent call. B4 kiểm tra việc thay fallback không xóa mutation lõi.

Đừng chỉ kiểm tra B3. Nếu API chỉ đúng khi mọi designer đều nhớ gọi parent, bài thử B4 sẽ làm lộ ràng buộc bị đặt sai chỗ.

### 8.4. Chuỗi thử C: gọi lồng cố ý

Tạo biến thể riêng `BP_ExhibitReentryProbe` từ `BP_ExhibitVisual`. Trong event `Apply Presentation`:

1. Cố gọi `Try Add Units(1)` trên `Self`.
2. Lưu `Decision` nhận được.
3. Sau đó hiển thị `Status Text` bình thường.
4. Không đặt timer, delay, async callback hoặc vòng lặp.

Kỳ vọng từ mã:

- Khi native đang dispatch trình bày, lời gọi lồng nhận `Busy`.
- Lời gọi đó không đổi `Used` hoặc `Revision`.
- Trong refresh khởi tạo, probe cũng có thể ghi nhận `Busy` ở state `0/5, r0`.
- Sau A1 của lượt thử riêng, state ngoài vẫn chỉ là `2/5, r1`.
- Không hình thành chuỗi refresh → thêm một → refresh → thêm một vô hạn.

Đây là kiểm tra cơ chế phòng thủ, không phải cách viết receiver nên dùng trong sản phẩm.

Nếu lập lịch lệnh cho frame sau, nó không còn là lời gọi lồng đồng bộ trong cùng guard. Không suy diễn kết quả `Busy` của ca C sang mọi hành động được schedule về sau.

### 8.5. Chuỗi thử D: truy vấn, thời điểm và instance

Các ca dưới độc lập, không cộng dồn với chuỗi A:

| Ca | Chuẩn bị | Kỳ vọng |
|---|---|---|
| D1 | Instance ready mới, đọc snapshot nhiều lần trước lệnh nào | Mọi bản đọc đều `0/5, r0` |
| D2 | Instance mới, gửi `-1` khi ready | `InvalidUnits`; state giữ `0/5, r0` |
| D3 | Gọi quá sớm khi state chưa ready trong test có kiểm soát | `NotReady`; không nhận đơn vị |
| D4 | Hai instance A và B đều mới; chỉ A nhận `2` | A là `2/5, r1`; B vẫn `0/5, r0` |
| D5 | Native có cấu hình ngoài miền trong một fixture kiểm tra riêng | Không ready; có cảnh báo cấu hình; không nhận đơn vị |

D3 và D5 là kiểm tra ranh giới nếu bộ thử của bạn tạo được điều kiện tương ứng một cách kiểm soát. Đừng thay cấu hình dự án thật hoặc dựa vào race ngẫu nhiên chỉ để đánh dấu đã chạy. Nếu chưa tạo được điều kiện, ghi rõ **chưa thực hiện**, không tự điền PASS.

### 8.6. Hồ sơ bằng chứng tối thiểu

Mỗi biến thể cần hồ sơ riêng:

| Trường | Ghi gì |
|---|---|
| Phiên bản | UE 5.6.x thực tế bạn dùng, target build |
| Danh tính | Class Blueprint, tên instance, capacity |
| Đường graph | Ảnh receiver và formatter, có/không parent |
| Trạng thái đầu | Snapshot trước suite |
| Kết quả từng lệnh | RequestedUnits, Decision, Before, After |
| Kết quả hiển thị | Ảnh Text Render, nếu có receiver |
| Log | Các dòng nhận thành công; cảnh báo thực tế nếu có |
| Đánh giá | Đạt/không đạt/chưa thực hiện và lý do |

**Tiêu chí chấp nhận:** các giá trị trong A khớp; cả bốn biến thể B giữ cùng quy tắc; refresh không đổi revision; ca gọi lồng C không gây mutation; snapshot của hai instance độc lập. Cần bằng chứng build/PIE do người thực hiện thu, không dùng bảng kỳ vọng của tài liệu làm bằng chứng đã chạy.

Mẫu đối chiếu dưới đây phân biệt rõ **kỳ vọng** với **quan sát**. Đây là biểu mẫu chưa thực thi, không phải biên bản kiểm thử đã đạt:

| Ca và điều kiện Given–When | Then: kỳ vọng từ mã | Quan sát thực tế | Trạng thái / bằng chứng |
|---|---|---|---|
| A1: instance ready mới, capacity 5; gọi `TryAddUnits(2)` | `Applied`; `Used: 0 → 2`, `Revision: 0 → 1` | Chưa thu | `NOT_RUN`; chưa có receipt thực tế |
| A3: tiếp sau A2, state `2/5, r1`; gọi `TryAddUnits(4)` | `CapacityExceeded`; `Before=After`, vẫn `2/5, r1` | Chưa thu | `NOT_RUN`; chưa có receipt thực tế |
| B4: instance mới dùng override không parent; gọi A1 | State `2/5, r1`; text theo Style B, không cần native formatter chạy | Chưa thu | `NOT_RUN`; chưa có graph và ảnh text thực tế |
| C: receiver đồng bộ gọi lồng thêm 1 trong refresh của A1 | Lệnh trong nhận `Busy`; state ngoài vẫn `2/5, r1` | Chưa thu | `NOT_RUN`; chưa có receipt trong/ngoài |

Người thực hiện chỉ đổi thành `PASS` khi có giá trị quan sát khớp **mọi trường kỳ vọng của ca** và định danh lượt PIE/instance. Nếu lệch một trường, ghi `FAIL`, giữ nguyên giá trị lệch và truy ngược đường command–dispatch–receiver; không sửa cột kỳ vọng để hợp thức hóa kết quả. Nếu thiếu fixture cho D3/D5 hoặc chưa build/PIE, giữ `NOT_RUN` kèm lý do. Ca C chỉ kết luận cho lời gọi lồng đồng bộ; không suy ra kết quả cho timer, frame sau, đa luồng hay mạng.

## 9. Vì sao phân chia này hữu ích khi dự án lớn lên?

### 9.1. Tách command, query và hook

Trong fixture:

- **Command:** `TryAddUnits` có quyền yêu cầu một thay đổi có kiểm tra.
- **Query:** `GetSnapshot` đọc một ảnh nhỏ của state.
- **Customization hook:** `DescribeSnapshot` chọn cách diễn đạt.
- **Notification hook:** `ApplyPresentation` nhận kết quả để trình bày.

Bốn nhóm không được lẫn lộn chỉ vì tất cả đều có thể xuất hiện trong graph.

Nếu sau này thêm âm thanh chấp nhận, bạn có thể đặt nó ở receiver hoặc cơ chế presentation riêng. Nếu thêm quy tắc “không nhận khi triển lãm đóng cửa”, nó thuộc lõi xác thực, không nằm ở chữ màu đỏ trên bảng.

### 9.2. Parent call là cách kết hợp, không phải hàng rào bảo vệ

Một phần mở rộng có thể:

- Dùng hoàn toàn native fallback.
- Lấy giá trị parent rồi bổ sung.
- Thay toàn bộ formatter.

Cả ba đều hợp lệ vì hợp đồng cho phép. Quy tắc bắt buộc nằm ngoài điểm tùy biến, nên lựa chọn thứ ba không gây mất invariant.

Nếu một thao tác chỉ đúng khi gọi parent, hãy hỏi lại: đó có thật là phần tùy biến, hay là bước bắt buộc nên được native gọi trước/sau hook?

### 9.3. Chọn payload rõ ràng

Truyền snapshot vào formatter/receiver có hai lợi ích cho bài này:

1. Bên trình bày biết đang diễn đạt phiên bản state nào.
2. Bộ thử đối chiếu được cùng một nhóm giá trị, không cần đọc lại state ở nhiều thời điểm.

Không coi snapshot là handle sống tự cập nhật. Một bản snapshot lưu ở A1 vẫn là `Used=2` dù Actor đã đầy sau A4.

### 9.4. Đừng công bố toàn bộ lớp chỉ để dễ kéo node

Một API nhỏ thường dễ giữ đúng hơn:

- Không có `SetUsed`.
- Không có `SetRevision`.
- Không có event `CanAccept` mà graph có thể trả true tùy ý.
- Không có pure getter phát thêm một lệnh.
- Không cho formatter định nghĩa việc cộng số lượng.
- Không yêu cầu receiver sửa “nốt” state cho đủ hợp lệ.

Quyền ít không có nghĩa Blueprint kém hữu dụng. Designer vẫn chủ động thay trình bày mà không cần sửa C++ mỗi lần đổi giao diện.

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Gọi được hàm nhưng không thấy chỗ override | Chỉ dùng Callable: graph có quyền gọi nhưng không có điểm thay thân, nên tìm override không ra | Giữ command native; công bố hook NativeEvent/ImplementableEvent riêng cho phần thật sự cần tùy biến |
| Blueprint override không bao giờ chạy | Native gọi thẳng `_Implementation`, bỏ dispatch nên graph override bị bỏ qua | Trong RefreshPresentation gọi `DescribeSnapshot(Snapshot)`, không gọi trực tiếp thân fallback |
| Link/UHT báo lỗi quanh formatter | Định nghĩa sai tên hoặc chữ ký không khớp khiến phần generated/native không liên kết đúng | Đối chiếu tên event, const reference và thân `DescribeSnapshot_Implementation` với header |
| Viết thân cho implementable event | Nhầm event chỉ có thân Blueprint với NativeEvent; tạo triển khai native không thuộc hợp đồng | Bỏ thân native của ApplyPresentation; chỉ đổi sang NativeEvent nếu đã thiết kế rõ fallback |
| Bỏ parent làm mất rule | Rule bắt buộc nằm trong fallback có thể bị override thay thế, nên invariant phụ thuộc graph | Chuyển rule về TryAddUnits ngoài hook; parent của formatter chỉ kết hợp câu chữ |
| Mỗi lần nối thêm dây lại thấy state đổi | Mutation nằm trong pure getter; nhu cầu đọc dữ liệu của graph làm phát sinh thay đổi không có thứ tự command rõ ràng | GetSnapshot chỉ sao chép state; đưa mutation hoặc audit sang hành động Callable tường minh |
| Text vẫn cũ dù receipt đúng | Receiver thiếu, reference component sai hoặc formatter trả sai; presentation lệch dù lõi đã Applied | Kiểm tra riêng giá trị formatter, event receiver và Set Text trên đúng CounterText |
| Không có chữ nên cho rằng lệnh thất bại | Đồng nhất phần nhìn tùy chọn với state; Actor native không receiver bị đánh giá nhầm | Đối chiếu Decision/After/log lõi; chỉ yêu cầu text ở biến thể có receiver |
| A3 nhận được ba đơn vị | Clamp yêu cầu thay vì từ chối toàn bộ làm sai hợp đồng nhận đủ hoặc không nhận | Kiểm tra Units so với Remaining trước khi cộng; trả CapacityExceeded và giữ nguyên state |
| Revision tăng khi refresh | Gắn revision vào hook hiển thị khiến số phiên bản đếm cả lần vẽ lại | Chỉ tăng trong nhánh Applied; hai lần refresh phải giữ snapshot `5/5, r2` sau A5 |
| Test một quầy nhưng quầy khác đổi | Reference trỏ sai instance nên dữ kiện đầu và kết quả không cùng owner | Dùng cùng StationUnderTest cho đọc/gọi; lưu tên Actor, lớp và lượt PIE trong bằng chứng |
| Lặp callback đến đầy hoặc treo | Receiver gọi lại mutation/refresh mà thiếu ranh giới đồng bộ, tạo vòng reentry | Giữ guard phủ cả hai hook; receiver cơ bản chỉ trình bày, ca probe phải nhận Busy |
| Gọi đầu BeginPlay nhận NotReady | Giả định Blueprint BeginPlay chạy sau toàn bộ phần native phía sau Super; lệnh đến trước khi ready | Driver đợi snapshot.bReady; nếu không ready thì kiểm tra lifecycle/config thay vì bỏ guard |
| Node cũ không khớp pin mới | Chữ ký reflected thay đổi nhưng asset giữ node cũ, nên graph chưa phản ánh API đã build | Build native đúng, làm mới node và compile Blueprint phụ thuộc; không chỉ dựa vào Live Coding |
| Sửa snapshot mà state thật không đổi | Snapshot là bản sao chứ không phải owner; thay bản đọc không commit vào Actor | Gửi command cho đúng Actor, rồi đọc receipt/snapshot mới; không dùng text hay bản sao làm state thật |
| Tưởng lời gọi chạy trên client khác | Blueprint event cục bộ bị nhầm với RPC; không có cấu hình mạng nên không có cam kết phát sang máy khác | Giữ thử nghiệm local như phạm vi bài; thiết kế networking riêng nếu sản phẩm cần |

Khi debug, đi theo thứ tự:

1. Reference có đúng và còn hợp lệ không?
2. Snapshot đầu có ready và đúng config không?
3. Receipt trả quyết định gì?
4. State có thay đổi đúng không?
5. Formatter dùng native hay BP override?
6. Nếu cần native fallback, graph đã nối parent chưa?
7. Receiver có được implement và đặt text lên đúng component không?
8. Kết quả bạn đang xem thuộc lượt thử và instance nào?

Thứ tự này ngăn việc sửa phần nhìn để che lỗi state, hoặc sửa command chỉ vì text chưa được gán.

## 11. Bài thực hành

Các bài dùng fixture trên nhưng là **lượt thử độc lập**, trừ khi đề nói rõ chạy liên tiếp. Hãy làm trước khi mở đáp án.

### Bài 1. Chọn hợp đồng cho năm API

Chọn Callable, Pure, ImplementableEvent, NativeEvent hoặc giữ private native; giải thích:

- Đọc số chỗ còn lại.
- Yêu cầu thêm một nhóm đơn vị.
- Báo cho Blueprint chạy hiệu ứng trang trí sau khi nhận thành công.
- Tạo câu mô tả có câu mặc định bằng C++ nhưng cho designer thay.
- Kiểm tra và cập nhật `Used` theo sức chứa.

Nêu trường hợp một native event cần thêm Callable, và vì sao fixture hiện tại không thêm.

### Bài 2. Tính receipt không nhìn phần thử mẫu

Instance mới có `Capacity=6`, ready, `Used=0`, `Revision=0`. Chạy liên tiếp:

```text
TryAddUnits(4)
TryAddUnits(3)
TryAddUnits(-2)
TryAddUnits(2)
RefreshPresentation()
```

Ghi Decision, Used và Revision sau từng lệnh. Với refresh, ghi rõ nó không trả receipt trong API hiện tại.

### Bài 3. Bắt lỗi đường dispatch

Một lập trình viên sửa `RefreshPresentation` thành:

```cpp
const FText StatusText = DescribeSnapshot_Implementation(Snapshot);
```

Họ nói “vẫn gọi hàm C++, nên BlueprintNativeEvent chắc chắn vẫn hoạt động”. Chỉ ra điều bị bỏ qua và đề xuất sửa đúng một dòng.

### Bài 4. Thiết kế parent call an toàn

Designer cần tiền tố `Gallery A |` nhưng muốn giữ cách định dạng số mặc định. Vẽ chuỗi node của formatter override.

Sau đó giả định designer bỏ parent và trả `Ready`. State có được phép mất kiểm tra sức chứa không? Giải thích bằng vị trí rule trong mã.

### Bài 5. Pure getter làm tăng audit counter

Một người muốn tăng `ReadCount` trong `GetSnapshot` để thống kê số lần UI đọc. Họ giữ `BlueprintPure` vì “chỉ tăng biến debug”.

- Hợp đồng nào bị phá?
- Vì sao số đếm này không đáng tin nếu dùng làm số lượt tương tác người dùng?
- Đề xuất một điểm ghi audit tường minh không sửa getter.

### Bài 6. Kế hoạch kiểm tra biến thể không receiver

Bạn được giao Actor native, không Blueprint con, không Text Render. Hãy nêu:

- Những bằng chứng vẫn có thể kiểm tra.
- Những bằng chứng không thể yêu cầu ở biến thể này.
- Điều kiện để kết luận lệnh thành công mà không dựa vào hình ảnh.
- Điều kiện để ghi “chưa xác minh”, thay vì “đã chạy đúng”.

## 12. Câu hỏi tự kiểm tra

1. Thêm `BlueprintCallable` có tự cho Blueprint override không?
2. Nếu không có override, native event dùng thân nào?
3. Khi muốn tôn trọng override, native gọi tên gốc hay tên `_Implementation`?
4. Vì sao `ApplyPresentation` không có định nghĩa native trong bài?
5. Vì sao pure getter không phải nơi thích hợp để spawn Actor hoặc ghi audit?
6. Bỏ parent của formatter có bỏ phần tăng `Used` không? Vì sao?
7. Một snapshot cũ có tự trở thành state hiện tại không?
8. `Busy` của guard có chứng minh hệ thống an toàn đa luồng hoặc có authority mạng không?

## 13. Đáp án và cách tự đối chiếu

<details>
<summary>Đáp án Bài 1: chọn theo quyền và trách nhiệm</summary>

- Số chỗ còn lại: Pure, chỉ tính `Capacity - Used` từ state đã sẵn sàng hoặc trả cùng trạng thái ready để caller diễn giải.
- Thêm đơn vị: Callable để graph gửi lệnh có execution rõ ràng và nhận quyết định.
- Hiệu ứng trang trí tùy chọn: ImplementableEvent phù hợp nếu không có fallback native bắt buộc.
- Mô tả có mặc định: NativeEvent, thân mặc định ở `_Implementation`.
- Kiểm tra/cập nhật: giữ ở lõi native của command, không đặt vào hook được thay thế.

Có thể thêm Callable cho NativeEvent nếu Blueprint ở nơi khác cũng cần chủ động gọi điểm mở rộng đó qua API được phép. Fixture không có nhu cầu này: RefreshPresentation điều phối và gọi formatter/receiver.

Chọn đúng specifier nhưng giao nhầm quyền sở hữu state vẫn là thiết kế sai.

</details>

<details>
<summary>Đáp án Bài 2: không nhận một phần</summary>

| Thao tác | Kết quả | Used sau | Revision sau |
|---|---|---|---|
| `TryAddUnits(4)` | Applied | 4 | 1 |
| `TryAddUnits(3)` | CapacityExceeded | 4 | 1 |
| `TryAddUnits(-2)` | InvalidUnits | 4 | 1 |
| `TryAddUnits(2)` | Applied | 6 | 2 |
| `RefreshPresentation()` | Không có receipt; chỉ refresh | 6 | 2 |

Ở bước hai còn hai chỗ, nhưng yêu cầu ba bị từ chối toàn bộ. Bước âm không trừ số lượng. Revision đếm hai lần chấp nhận, không đếm năm lời gọi API.

</details>

<details>
<summary>Đáp án Bài 3: gọi wrapper của event</summary>

Dòng sai gọi trực tiếp thân native fallback, bỏ qua điểm dispatch Blueprint. Sửa thành:

```cpp
const FText StatusText = DescribeSnapshot(Snapshot);
```

Không sửa bằng cách tự gọi cả hai hàm, vì như vậy tạo hai đường chạy và làm thay đổi hợp đồng. Không tự định nghĩa lại wrapper mà Unreal sinh.

</details>

<details>
<summary>Đáp án Bài 4: kết hợp trình bày, giữ rule ở lõi</summary>

Chuỗi mong muốn:

```text
Entry Describe Snapshot
    -> Parent: Describe Snapshot(Snapshot)
    -> Format Text("Gallery A | {Base}", Base = ParentReturn)
    -> Return
```

Khi thay bằng `Ready` không parent, fallback định dạng không chạy. Tuy nhiên `TryAddUnits` vẫn kiểm tra, cộng `Used` và tăng `Revision` trước khi refresh. Không có rule bắt buộc nào được giao cho formatter.

Nếu trong phiên bản khác việc bỏ parent làm bỏ kiểm tra sức chứa, đó là lỗi phân bổ trách nhiệm cần sửa ở native, không phải chỉ lỗi designer quên nối dây.

</details>

<details>
<summary>Đáp án Bài 5: debug cũng là side effect</summary>

Tăng audit counter vẫn sửa state. Pure getter không còn đúng cam kết. Số lần graph cần một dữ liệu cũng không đồng nghĩa số lượt tương tác có ý nghĩa của người dùng.

Một điểm ghi audit rõ ràng là lúc xử lý command: ghi requested units, decision, before/after và identity của instance. Nếu cần đo lượt mở bảng thông tin, tạo hành động UI tường minh tương ứng. Không dùng getter bị đọc ở nhiều chỗ như bộ đếm nghiệp vụ.

Audit bền vững hoặc telemetry thật còn cần thiết kế lưu trữ, quyền riêng tư và lifecycle riêng; fixture không triển khai những phần đó.

</details>

<details>
<summary>Đáp án Bài 6: tách bằng chứng lõi khỏi hình ảnh</summary>

Actor native vẫn cho phép kiểm tra receipt, snapshot và log chấp nhận. Không thể đòi có chữ nổi trong level vì không có receiver dựng phần nhìn.

Một lệnh chỉ được kết luận thành công khi receipt thực tế có Applied và After khớp quy tắc, kèm bằng chứng lượt thử/instance. Nếu chỉ đọc mã và tính toán, ghi “kỳ vọng từ mã”. Nếu chưa build, chưa tạo test driver hoặc chưa thu kết quả thực tế, ghi “chưa xác minh trong Editor”.

Không suy luận “không có lỗi hiển thị” thành “đã build và chạy”.

</details>

<details>
<summary>Đáp án tám câu tự kiểm tra</summary>

1. Không. Callable cấp quyền gọi native từ graph; quyền thay thân phải được thiết kế bằng điểm mở rộng riêng, chẳng hạn NativeEvent.
2. Dispatch dùng `DescribeSnapshot_Implementation` khi không tìm thấy Blueprint override. Thân này cung cấp câu chữ mặc định, không nắm quy tắc nhận đơn vị.
3. Gọi `DescribeSnapshot` để đi qua dispatch và tôn trọng override; gọi thẳng `_Implementation` chỉ chạy thân native, bỏ lựa chọn Blueprint.
4. `ApplyPresentation` là ImplementableEvent: thân nằm ở Blueprint nếu có, không có fallback native để định nghĩa. Vì receiver tùy chọn, thiếu nó chỉ thiếu phần nhìn, không hủy lệnh đã Applied.
5. Spawn Actor và ghi audit đều tạo tác động quan sát được. Đặt chúng trong pure getter khiến một lần đọc dữ liệu có thể thay đổi hệ thống, trái cam kết truy vấn chỉ đọc và không tương đương một tương tác người dùng.
6. Không. TryAddUnits kiểm tra và mutation trước khi gọi formatter; override không parent chỉ thay câu chữ, không có quyền viết các field state private.
7. Không. Snapshot là bản sao giá trị tại thời điểm chụp, không có liên kết sống cập nhật ngược từ owner; muốn biết hiện tại phải lấy snapshot mới.
8. Không. Guard chỉ chặn reentry đồng bộ theo đường code fixture. Nó không khóa truy cập đa luồng và các event ở đây không khai báo RPC hay chính sách authority.

</details>

## 14. Checklist nghiệm thu

- [ ] Giải thích được “Blueprint gọi” khác “Blueprint override”.
- [ ] Header có đúng macro module và include generated ở vị trí cuối phần include.
- [ ] GetSnapshot chỉ đọc và trả dữ liệu nhỏ, không có side effect.
- [ ] TryAddUnits giữ toàn bộ quy tắc bắt buộc và không nhận một phần.
- [ ] Đường dispatch gọi DescribeSnapshot, không gọi thẳng _Implementation.
- [ ] Chỉ có thân native cho NativeEvent, không viết thân cho ImplementableEvent.
- [ ] Có hồ sơ riêng cho B1–B4: cùng state sau A1, khác formatter/receiver đúng bảng; chưa chạy thì ghi NOT_RUN.
- [ ] Receipt, snapshot và text được đối chiếu riêng, không dùng text làm state.
- [ ] Sau A5, hai lần refresh giữ Used=5 và Revision=2; ca gọi lồng C nhận Busy, không tăng state.
- [ ] Mỗi receipt lưu RequestedUnits, Decision, Before/After cùng lượt PIE và instance; không cộng dồn các ca độc lập.
- [ ] Bằng chứng thực tế được phân biệt với bảng kỳ vọng; chỗ chưa chạy được ghi rõ.
- [ ] Không suy diễn RPC, authority, replication hay an toàn đa luồng từ các specifier của bài.

## 15. Tài liệu tham khảo

1. [Epic Games: UFunctions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/ufunctions-in-unreal-engine?application_version=5.6). Tra declaration, specifier, native event, pure và các nhóm flag khác nhau.
2. [Epic Games: Exposing Gameplay Elements to Blueprints, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/exposing-gameplay-elements-to-blueprints-visual-scripting-in-unreal-engine?application_version=5.6). Tra ranh giới gọi native, triển khai Blueprint và kiểu API được công bố.
3. [Epic Games: Functions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6). Tra pure/impure, execution/data pin và thao tác function trong Blueprint.
4. [Epic Games: Variables, Timers, and Events, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/quick-start-guide-to-variables-timers-and-events-in-unreal-engine-cpp?application_version=5.6). Tham khảo ví dụ native event và cách gọi parent khi override.

Fixture quầy triển lãm, cấu trúc command/query/hook, dữ liệu kiểm thử và bài tập trong tài liệu này được thiết kế cho bài học. Chúng không phải hệ thống mẫu do Epic cung cấp và không thay cho bước build, chạy thử hoặc đánh giá tích hợp trong dự án của bạn.
