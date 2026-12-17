# Phân biệt ownership của UObject với quản lý tài nguyên bằng RAII trong C++

> **Trọng tâm bài học:** “Ai chịu trách nhiệm kết thúc công việc?” không phải cùng câu hỏi với “Ai giữ vùng nhớ còn tồn tại?”. **Nguyên tắc cốt lõi:** Phân biệt trách nhiệm đóng nghiệp vụ, đường giữ UObject và quyền dọn tài nguyên native. Bài này dùng một bàn đón khách trong triển lãm ảo: phiên tham quan là `UObject`, còn bộ đệm xử lý tạm là đối tượng C++ thông thường; hai loại cần hai hợp đồng vòng đời khác nhau.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Tách trách nhiệm nghiệp vụ, quan hệ tham chiếu và quyền giải phóng tài nguyên trong một thiết kế Unreal.
2. Dùng property phản chiếu để giữ phiên `UObject`, nhưng dùng `TUniquePtr` để sở hữu bộ đệm C++ thông thường.
3. Chứng minh nhánh `return` sớm vẫn dọn tài nguyên cục bộ mà không gọi `delete` bằng tay.
4. Giải thích vì sao bỏ tham chiếu đến phiên không đồng nghĩa phiên đã được GC thu hồi.
5. Viết đường đóng phiên có thể gọi lặp, và đặt nó ở ranh giới nghiệp vụ thích hợp.
6. Đọc được một bảng đối chiếu acquire/release mà không biến bảng ấy thành bằng chứng đo bộ nhớ toàn engine.

## 1. Bối cảnh và phạm vi

Bài thuộc chương **UObject và bộ nhớ**, trong module phát triển trò chơi bằng Unreal Engine với Blueprint và C++. Kiến thức nền gồm khai báo lớp C++, `UCLASS`, `UPROPERTY`, `BeginPlay` và cách đặt Actor vào level.

Ca mẫu không tải asset, không mở tệp thật, không giữ socket, không truy cập GPU, không chạy tác vụ nền và không dùng replication. “Tài nguyên” cụ thể ở đây là vùng lưu trữ của một `TArray<uint8>` trong một lớp native. Bộ đếm audit chỉ ghi nhận những bộ đệm do ví dụ tạo, không phải trình phân tích heap.

**Mức xác minh:** Toàn bộ mã bên dưới là bộ mã học tập để người đọc tích hợp và kiểm tra trong project của mình. Bài không khẳng định đã biên dịch, qua UHT, chạy PIE, đóng gói hoặc đo hiệu năng trên bất kỳ bản engine nào. Các con số ở bảng nghiệm thu là kết quả kỳ vọng được suy ra từ luồng mã, không phải log đã quan sát.

## 2. Ba nghĩa của ownership cần đặt tên riêng

| Câu hỏi | Ví dụ trong bài | Hợp đồng phải viết |
|---|---|---|
| Ai quyết định công việc kết thúc? | Bàn mở và đóng phiên | Sau đóng không nhận thêm thẻ |
| Đường nào cần giữ đối tượng? | Property bàn trỏ tới phiên | Biểu diễn rõ đường mạnh |
| Ai trả tài nguyên native? | Unique pointer giữ scratch | Reset hoặc ra scope thì dọn |

Bàn là chủ thể nghiệp vụ nhưng không được vì thế delete phiên. Observer nhìn thấy phiên cũng không có quyền kéo dài thời hạn nhận thẻ.

### 2.1. Nhánh UObject

Theo Object Pointers của Epic, property `TObjectPtr` là lựa chọn phổ biến cho đường giữ lâu hơn một lời gọi; `TWeakObjectPtr` là quan sát không giữ đích sống. Một `TObjectPtr` đặt tùy ý trong lớp native không tự thành property được engine theo dõi. [Object Pointers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6)

```cpp
UPROPERTY(Transient)
TObjectPtr<UGalleryVisitSession> ActiveVisit = nullptr;
```

`Transient` thể hiện dữ liệu phiên không định lưu như cấu hình asset; nó không phải lệnh đóng hay lệnh thu hồi ngay.

### 2.2. Nhánh native

Thư viện smart pointer C++ của Unreal có hợp đồng riêng: unique pointer không cho copy quyền sở hữu; shared pointer phục vụ đối tượng C++ phù hợp. Không dùng chúng làm bộ xóa UObject. [Unreal Smart Pointer Library, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/smart-pointers-in-unreal-engine?application_version=5.6)

```text
Desk --unique--> Scratch --shared--> Audit
Desk -------------------shared----> Audit
Scratch preview --------shared----> Audit
```

Audit không trỏ ngược tới Desk hoặc Scratch. Nó được chia sẻ để scratch local còn nơi ghi release lúc destructor chạy; đây không phải quy tắc phải đưa mọi dữ liệu lên heap.

### 2.3. RAII không phải lịch GC

RAII gắn thao tác dọn với vòng đời đối tượng C++. Trong mẫu, return bình thường làm unique pointer local ra scope, destructor scratch gọi Close nội bộ.

Điều đó không bảo đảm cleanup khi tiến trình bị chấm dứt cưỡng bức, không buộc allocator trả byte về hệ điều hành ngay, cũng không chứng minh flush tệp hay hoàn tất một giao dịch ngoài. Ví dụ chỉ dọn bộ đệm native; không mô phỏng I/O rồi coi như đã xử lý mọi lỗi ngoại vi.

## 3. Hai đồng hồ vòng đời

Có hai đồng hồ cần đọc riêng:

```text
Đồng hồ nghiệp vụ:
mở phiên -> nhận thẻ -> đóng phiên -> từ chối yêu cầu mới

Đồng hồ bộ nhớ:
tạo instance -> còn được tham chiếu/quan sát -> đủ điều kiện thu hồi -> engine thu hồi
```

Phiên có thể đã đóng nhưng instance còn hợp lệ để đọc lại thông tin. Ngược lại, một yêu cầu đến trễ không được phép chỉ vì con trỏ vẫn khác null. Trong ca này phải kiểm tra cả tình trạng sẵn sàng nhận lệnh của bàn và trạng thái mở của phiên.

Một phép kiểm tra đúng là:

```cpp
if (!bAcceptingCommands || !IsValid(ActiveVisit.Get()))
{
    return false;
}

if (!ActiveVisit->IsOpen())
{
    return false;
}
```

Không thay bằng `if (LastObservedVisit.IsValid())` rồi cho ghi. Observer được cố ý tách khỏi API ghi để không vô tình mở lại một hợp đồng đã kết thúc.

### 3.1. Ranh giới EndPlay

Epic phân biệt lúc Actor rời gameplay với các bước hủy và thu hồi về sau; `EndPlay` còn bao phủ các trường hợp như kết thúc PIE và chuyển level. Phần việc gắn với gameplay nên được xử lý ở ranh giới đó, không trì hoãn chờ destructor. [Actor Lifecycle, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6)

Trong bàn mẫu:

1. Ngừng nhận lệnh mới.
2. Đóng phiên nếu còn hợp lệ.
3. Reset chủ sở hữu scratch.
4. Bỏ property giữ phiên.
5. Chuyển tiếp `Super::EndPlay`.

Destructor native của scratch không gọi lại bàn, không đụng `UObject` khác và không cần World. Bởi vậy nó vẫn có trách nhiệm dọn hẹp, rõ ràng. Không cần override `BeginDestroy` để đóng một ca tham quan bình thường.

### 3.2. Outer không thay thế hợp đồng trên

Phiên được tạo với bàn làm `Outer` để ghi ngữ cảnh bao chứa. Bài vẫn khai báo `ActiveVisit` làm đường giữ được thiết kế; không lấy riêng việc truyền Outer làm bằng chứng về thời hạn sống hoặc thứ tự hủy.

Tương tự, Actor Owner là quan hệ khác với quyền sở hữu bộ đệm native. Tên `Owner` trong một API không phải giấy phép dùng `delete`. Nếu một sơ đồ có ba mũi tên khác nhau, hãy ghi ba nhãn khác nhau thay vì gọi tất cả là “sở hữu”.

## 4. Sản phẩm mẫu: bàn đón khách có bộ đệm tạm

Ta xây dựng `AGalleryOwnershipDesk` cho một triển lãm ảo. Người tham quan quét các mã thẻ tượng trưng `Card.A`, `Card.B`, ... Không có thông tin cá nhân, thanh toán hay lưu trữ lâu dài.

Một phiên gồm:

- `UGalleryVisitSession`: generation, danh sách mã đã nhận, trạng thái mở/đóng.
- `FGalleryScratch`: số byte marker có giới hạn, tồn tại cùng phiên của bàn.
- Scratch preview: bộ đệm native cục bộ được tạo trong một lần làm preview.
- `FGalleryNativeAudit`: đếm lần acquire/release và số scratch đang mở.
- `LastObservedVisit`: đọc generation/trạng thái nếu instance còn hợp lệ; không nhận lệnh ghi.

### 4.1. Quy tắc cố định

1. Bàn chỉ nhận lệnh sau `BeginPlay` và trước `EndPlay`.
2. Một bàn giữ tối đa một phiên đang mở.
3. Budget scratch là số nguyên từ 1 đến 64 byte marker.
4. Phiên cho tối đa 8 mã thẻ khác nhau; mã `None` và mã trùng bị từ chối.
5. Mỗi mã nhận thành công thêm đúng một marker vào scratch chính.
6. Preview không sửa danh sách thẻ của phiên.
7. Preview có nhánh từ chối chủ đích **sau khi** scratch cục bộ đã được acquire.
8. Đóng phiên dọn scratch chính và bỏ đường giữ phiên của bàn.
9. Đóng lặp không tăng release thêm lần nữa.
10. Không đặt điều kiện “weak pointer phải mất hiệu lực trong N frame”.

Budget chỉ là giới hạn học tập để thấy nhánh từ chối. Nó không phải memory budget của một game, không quy đổi thành số byte heap thật của `TArray` hoặc instance `UObject`.

### 4.2. Tiêu chí chấp nhận

Với budget 4, nhận A/B/C thành công, từ chối B lần nữa, chạy một preview từ chối rồi một preview thành công, nhận D và từ chối E:

| Mốc | Thẻ của phiên | Byte scratch chính | Acquire | Release | Scratch đang mở |
|---|---:|---:|---:|---:|---:|
| Sau mở | 0 | 0 | 1 | 0 | 1 |
| Sau A/B/C | 3 | 3 | 1 | 0 | 1 |
| Sau B trùng | 3 | 3 | 1 | 0 | 1 |
| Sau preview bị từ chối | 3 | 3 | 2 | 1 | 1 |
| Sau preview thành công | 3 | 3 | 3 | 2 | 1 |
| Sau D và E bị từ chối | 4 | 4 | 3 | 2 | 1 |
| Sau đóng | không có phiên active | 0 | 3 | 3 | 0 |
| Sau đóng lần hai | không có phiên active | 0 | 3 | 3 | 0 |

Đây là bảng **kỳ vọng**. Nếu gọi lại toàn bộ scenario, mã tạo audit mới khi không còn scratch active; vì vậy một lần scenario mới không cộng lẫn số đếm của lần trước. Generation không bắt buộc quay về 1.

### 4.3. Luồng quyết định

```mermaid
flowchart TD
    A["Bàn đang nhận lệnh?"] -->|Không| B["Từ chối không tạo tài nguyên"]
    A -->|Có| C["Mở phiên và scratch chính"]
    C --> D["Nhận thẻ hợp lệ"]
    D --> E["Yêu cầu preview"]
    E --> F["Acquire scratch cục bộ"]
    F --> G{"Nhánh từ chối sau acquire?"}
    G -->|Có| H["return false"]
    G -->|Không| I["Tạo kết quả dạng giá trị"]
    I --> J["return true"]
    H --> K["Unique pointer ra scope: dọn scratch preview"]
    J --> K
    K --> L["Phiên chính vẫn mở"]
    L --> M["CloseVisit hoặc EndPlay"]
    M --> N["Đóng nghiệp vụ, reset scratch chính"]
    N --> O["Bỏ ActiveVisit; không yêu cầu GC ngay"]
```

Mũi tên ra scope mô tả nhánh trả về bình thường của C++. Nó không hứa điều gì về một tiến trình bị crash hay một lệnh hủy cưỡng bức từ hệ điều hành.

## 5. Chuẩn bị project và danh mục tệp

Ví dụ dùng module C++ tên `OwnershipLab`, macro export `OWNERSHIPLAB_API`. Nếu project dùng tên khác, thay macro bằng macro thực của module; không sửa tên lớp và tên `.generated.h` thiếu nhất quán.

Các dependency thông dụng cho bộ mã này là `Core`, `CoreUObject`, `Engine`. Không cần module UI, Niagara hoặc plugin bên thứ ba. Tạo lớp native bằng quy trình project C++ thông thường rồi đối chiếu cấu hình module thực tế.

| Tệp | Vai trò |
|---|---|
| `GalleryNativeScratch.h` | Audit C++ thuần và lớp tài nguyên native |
| `GalleryVisitSession.h` | Kiểu phiên phản chiếu |
| `GalleryVisitSession.cpp` | Quy tắc mở/đóng/nhận mã |
| `GalleryOwnershipDesk.h` | Actor và snapshot quan sát |
| `GalleryOwnershipDesk.cpp` | Điều phối, preview, teardown và scenario |

Phần header của bàn forward-declare các kiểu native. Destructor của bàn được định nghĩa trong `.cpp`, nơi đã có kiểu scratch hoàn chỉnh. Đây là chủ đích để không buộc mọi tệp include header bàn phải biết chi tiết bộ đệm.

Mã không sử dụng exception như cơ chế lỗi nghiệp vụ. Các lỗi dự kiến được trả bằng `bool` và thông điệp. Không cần bật exception để nhánh trả về sớm làm dọn biến cục bộ.

## 6. Mã nguồn: tài nguyên native và dữ liệu phiên

### 6.1. GalleryNativeScratch.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "Templates/SharedPointer.h"

struct FGalleryNativeAudit
{
    int32 Acquired = 0;
    int32 Released = 0;
    int32 Live = 0;
    int32 PeakLive = 0;
    TArray<FString> Events;

    void Note(const FString& Message)
    {
        // Evidence is bounded; this is not a production telemetry service.
        if (Events.Num() < 64)
        {
            Events.Add(Message);
        }
    }
};

class FGalleryScratch final
{
public:
    FGalleryScratch(
        int32 InCapacity,
        TSharedRef<FGalleryNativeAudit> InAudit,
        FName InLabel)
        : Audit(MoveTemp(InAudit))
        , Label(InLabel)
        , Capacity(InCapacity)
    {
        if (!IsSupportedCapacity(Capacity))
        {
            Audit->Note(TEXT("Scratch capacity rejected"));
            return;
        }

        Bytes.Reserve(Capacity);
        bOpen = true;
        ++Audit->Acquired;
        ++Audit->Live;
        Audit->PeakLive = FMath::Max(Audit->PeakLive, Audit->Live);
        Audit->Note(FString::Printf(
            TEXT("Acquire %s"), *Label.ToString()));
    }

    ~FGalleryScratch()
    {
        Close();
    }

    FGalleryScratch(const FGalleryScratch&) = delete;
    FGalleryScratch& operator=(const FGalleryScratch&) = delete;
    FGalleryScratch(FGalleryScratch&&) = delete;
    FGalleryScratch& operator=(FGalleryScratch&&) = delete;

    static bool IsSupportedCapacity(int32 Value)
    {
        return Value >= 1 && Value <= 64;
    }

    bool IsOpen() const
    {
        return bOpen;
    }

    int32 Num() const
    {
        return Bytes.Num();
    }

    int32 GetCapacity() const
    {
        return Capacity;
    }

    bool TryAppendMarker(uint8 Marker)
    {
        if (!bOpen || Bytes.Num() >= Capacity)
        {
            return false;
        }

        Bytes.Add(Marker);
        return true;
    }

    void Close()
    {
        if (!bOpen)
        {
            return;
        }

        bOpen = false;
        Bytes.Empty();
        ++Audit->Released;
        --Audit->Live;
        Audit->Note(FString::Printf(
            TEXT("Release %s"), *Label.ToString()));
    }

private:
    TSharedRef<FGalleryNativeAudit> Audit;
    FName Label = NAME_None;
    int32 Capacity = 0;
    TArray<uint8> Bytes;
    bool bOpen = false;
};
```

Lớp này không kế thừa `UObject`, không có `GENERATED_BODY`, không cần GC nhìn thấy. `Close` chỉ dọn dữ liệu do chính lớp giữ và cập nhật audit native. Không có chỗ nào gọi World, Actor hay UI.

Hai phép move của **đối tượng scratch** bị xóa có chủ đích: địa chỉ instance không cần thay đổi trong bài. Ta vẫn move được `TUniquePtr<FGalleryScratch>` vì thao tác ấy chuyển quyền giữ con trỏ, không move bản thân đối tượng scratch.

Audit đếm một scratch là “live” sau acquire thành công cho đến lần Close đầu tiên. Một instance constructor từ chối capacity không tăng acquire; destructor của instance ấy cũng không tăng release. Đừng cộng “số lần constructor được gọi” thay cho “số lần acquire thành công”.

### 6.2. GalleryVisitSession.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "UObject/Object.h"
#include "GalleryVisitSession.generated.h"

UCLASS(BlueprintType)
class OWNERSHIPLAB_API UGalleryVisitSession : public UObject
{
    GENERATED_BODY()

public:
    bool Initialize(int32 InGeneration);
    bool CanRecordCard(FName CardId) const;
    bool TryRecordCard(FName CardId);
    void Close();

    bool IsOpen() const
    {
        return bOpen;
    }

    int32 GetGeneration() const
    {
        return Generation;
    }

    int32 GetCardCount() const
    {
        return Cards.Num();
    }

private:
    UPROPERTY(Transient)
    int32 Generation = 0;

    UPROPERTY(Transient)
    TArray<FName> Cards;

    UPROPERTY(Transient)
    bool bInitialized = false;

    UPROPERTY(Transient)
    bool bOpen = false;
};
```

### 6.3. GalleryVisitSession.cpp

```cpp
#include "GalleryVisitSession.h"

bool UGalleryVisitSession::Initialize(int32 InGeneration)
{
    if (bInitialized || InGeneration < 1)
    {
        return false;
    }

    Generation = InGeneration;
    bInitialized = true;
    bOpen = true;
    return true;
}

bool UGalleryVisitSession::CanRecordCard(FName CardId) const
{
    return bInitialized
        && bOpen
        && !CardId.IsNone()
        && Cards.Num() < 8
        && !Cards.Contains(CardId);
}

bool UGalleryVisitSession::TryRecordCard(FName CardId)
{
    if (!CanRecordCard(CardId))
    {
        return false;
    }

    Cards.Add(CardId);
    return true;
}

void UGalleryVisitSession::Close()
{
    bOpen = false;
}
```

`Close` không xóa `Cards`. Đây là lựa chọn nghiệp vụ cho ví dụ: một instance đã đóng vẫn mô tả được các thẻ nó nhận khi còn mở, nếu còn hợp lệ để đọc. Không có API mở lại cùng instance; một lần mở mới tạo phiên mới và generation mới.

Không thêm destructor để in “visit finished” rồi dùng dòng đó làm thời điểm đóng. Mã đã có một phương thức đóng rõ ràng. Việc trả vùng nhớ của `Cards` là chuyện khác với việc không cho nhận thêm thẻ.

## 7. Mã nguồn: bàn điều phối và snapshot

### 7.1. GalleryOwnershipDesk.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Templates/SharedPointer.h"
#include "Templates/UniquePtr.h"
#include "UObject/ObjectPtr.h"
#include "UObject/WeakObjectPtrTemplates.h"
#include "GalleryOwnershipDesk.generated.h"

class UGalleryVisitSession;
class FGalleryScratch;
struct FGalleryNativeAudit;

USTRUCT(BlueprintType)
struct FGalleryOwnershipSnapshot
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "OwnershipLab")
    bool bAcceptingCommands = false;

    UPROPERTY(BlueprintReadOnly, Category = "OwnershipLab")
    bool bHasActiveVisit = false;

    UPROPERTY(BlueprintReadOnly, Category = "OwnershipLab")
    bool bHasNativeScratch = false;

    UPROPERTY(BlueprintReadOnly, Category = "OwnershipLab")
    int32 Generation = 0;

    UPROPERTY(BlueprintReadOnly, Category = "OwnershipLab")
    int32 CardCount = 0;

    UPROPERTY(BlueprintReadOnly, Category = "OwnershipLab")
    int32 NativeBytes = 0;

    UPROPERTY(BlueprintReadOnly, Category = "OwnershipLab")
    int32 Acquired = 0;

    UPROPERTY(BlueprintReadOnly, Category = "OwnershipLab")
    int32 Released = 0;

    UPROPERTY(BlueprintReadOnly, Category = "OwnershipLab")
    int32 LiveBuffers = 0;

    UPROPERTY(BlueprintReadOnly, Category = "OwnershipLab")
    int32 PeakBuffers = 0;

    UPROPERTY(BlueprintReadOnly, Category = "OwnershipLab")
    bool bObserverValid = false;

    UPROPERTY(BlueprintReadOnly, Category = "OwnershipLab")
    bool bObserverSessionOpen = false;
};

UCLASS()
class OWNERSHIPLAB_API AGalleryOwnershipDesk : public AActor
{
    GENERATED_BODY()

public:
    AGalleryOwnershipDesk();
    virtual ~AGalleryOwnershipDesk() override;

    UFUNCTION(BlueprintCallable, Category = "OwnershipLab")
    bool StartVisit(int32 ScratchCapacity, FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "OwnershipLab")
    bool TryRecordCard(FName CardId, FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "OwnershipLab")
    bool TryBuildPreview(
        bool bRejectAfterAcquire,
        FString& OutPreview,
        FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "OwnershipLab")
    void CloseVisit();

    UFUNCTION(BlueprintPure, Category = "OwnershipLab")
    FGalleryOwnershipSnapshot ReadOwnership() const;

    UFUNCTION(BlueprintCallable, Category = "OwnershipLab")
    bool RunOwnershipScenario(FString& OutReport);

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    UPROPERTY(EditAnywhere, Category = "OwnershipLab")
    bool bRunScenarioOnBeginPlay = true;

    UPROPERTY(Transient)
    TObjectPtr<UGalleryVisitSession> ActiveVisit = nullptr;

    TWeakObjectPtr<UGalleryVisitSession> LastObservedVisit;

    // These are native C++ types, deliberately not UPROPERTY.
    TSharedPtr<FGalleryNativeAudit> Audit;
    TUniquePtr<FGalleryScratch> Scratch;

    int32 NextGeneration = 1;
    bool bAcceptingCommands = false;
    bool bClosing = false;
};
```

Snapshot chứa các giá trị đã sao chụp để Blueprint đọc; không trả ra con trỏ vào scratch. Vì vậy một UI lưu snapshot sẽ không vô tình giữ bộ đệm hoặc sửa phiên qua dữ liệu báo cáo.

Property `ActiveVisit` không được public cho graph ghi trực tiếp. Nếu graph có thể tự gán nó, các bất biến “có phiên thì có scratch” và “đóng theo thứ tự” dễ bị phá mà không qua một phương thức kiểm tra nào.

### 7.2. GalleryOwnershipDesk.cpp — khởi tạo và mở phiên

```cpp
#include "GalleryOwnershipDesk.h"

#include "GalleryNativeScratch.h"
#include "GalleryVisitSession.h"
#include "UObject/UObjectGlobals.h"

DEFINE_LOG_CATEGORY_STATIC(LogGalleryOwnershipLab, Log, All);

AGalleryOwnershipDesk::AGalleryOwnershipDesk()
{
    PrimaryActorTick.bCanEverTick = false;
}

AGalleryOwnershipDesk::~AGalleryOwnershipDesk() = default;

void AGalleryOwnershipDesk::BeginPlay()
{
    Super::BeginPlay();

    bClosing = false;
    bAcceptingCommands = true;
    if (!Audit.IsValid())
    {
        Audit = MakeShared<FGalleryNativeAudit>();
    }

    if (bRunScenarioOnBeginPlay)
    {
        FString Report;
        const bool bScenarioPassed = RunOwnershipScenario(Report);
        UE_LOG(
            LogGalleryOwnershipLab,
            Display,
            TEXT("Scenario result=%s\n%s"),
            bScenarioPassed ? TEXT("PASS") : TEXT("FAIL"),
            *Report);
    }
}

bool AGalleryOwnershipDesk::StartVisit(
    int32 ScratchCapacity,
    FString& OutError)
{
    OutError.Reset();

    if (!bAcceptingCommands || bClosing)
    {
        OutError = TEXT("Desk is not accepting commands");
        return false;
    }

    if (ActiveVisit != nullptr || Scratch.IsValid())
    {
        OutError = TEXT("Close the current visit before starting another");
        return false;
    }

    if (!FGalleryScratch::IsSupportedCapacity(ScratchCapacity))
    {
        OutError = TEXT("Scratch capacity must be in [1, 64]");
        return false;
    }

    if (NextGeneration < 1 || NextGeneration == MAX_int32)
    {
        OutError = TEXT("Generation range exhausted");
        return false;
    }

    if (!Audit.IsValid())
    {
        Audit = MakeShared<FGalleryNativeAudit>();
    }

    ActiveVisit = NewObject<UGalleryVisitSession>(this);
    if (!IsValid(ActiveVisit.Get()))
    {
        ActiveVisit = nullptr;
        OutError = TEXT("Visit object is unavailable");
        return false;
    }

    if (!ActiveVisit->Initialize(NextGeneration))
    {
        ActiveVisit = nullptr;
        OutError = TEXT("Visit initialization rejected");
        return false;
    }

    Scratch = MakeUnique<FGalleryScratch>(
        ScratchCapacity,
        Audit.ToSharedRef(),
        FName(TEXT("Main")));

    if (!Scratch->IsOpen())
    {
        ActiveVisit->Close();
        ActiveVisit = nullptr;
        Scratch.Reset();
        OutError = TEXT("Native scratch rejected its configuration");
        return false;
    }

    LastObservedVisit = ActiveVisit.Get();
    ++NextGeneration;
    return true;
}
```

Mỗi đầu vào dự kiến sai bị từ chối trước khi tạo phiên. `NewObject` là thao tác tạo instance thuộc hệ đối tượng Unreal; nó không được thay bằng `MakeUnique`. [NewObject API](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/CoreUObject/NewObject)

Kiểm tra `IsOpen` sau tạo scratch bảo vệ ranh giới lớp. Nó không phải cách xử lý hết bộ nhớ: mã không hứa recover sau một lỗi cấp phát fatal. Hai loại lỗi phải được mô tả khác nhau khi bàn giao.

### 7.3. Nhận thẻ và giữ các bất biến

Nối phần sau vào cùng `GalleryOwnershipDesk.cpp`:

```cpp
bool AGalleryOwnershipDesk::TryRecordCard(
    FName CardId,
    FString& OutError)
{
    OutError.Reset();

    if (!bAcceptingCommands || bClosing
        || !IsValid(ActiveVisit.Get())
        || !Scratch.IsValid() || !Scratch->IsOpen())
    {
        OutError = TEXT("No writable visit");
        return false;
    }

    if (!ActiveVisit->CanRecordCard(CardId))
    {
        OutError = TEXT("Card is None, duplicate, over limit, or visit closed");
        return false;
    }

    if (Scratch->Num() >= Scratch->GetCapacity())
    {
        OutError = TEXT("Native scratch budget is full");
        return false;
    }

    const uint8 Marker =
        static_cast<uint8>(ActiveVisit->GetCardCount() + 1);

    if (!Scratch->TryAppendMarker(Marker))
    {
        OutError = TEXT("Scratch unexpectedly rejected the marker");
        return false;
    }

    if (!ActiveVisit->TryRecordCard(CardId))
    {
        // No partial result is published: terminate this inconsistent visit.
        CloseVisit();
        OutError = TEXT("Visit changed unexpectedly; it has been closed");
        return false;
    }

    return true;
}
```

Toàn bộ API của ca chạy đồng bộ trên game thread và không gọi callback người dùng giữa hai bước commit. Đây là giới hạn quan trọng, không phải một giao dịch tổng quát. Nếu bổ sung callback, network hoặc thao tác có thể tái nhập, cần thiết kế lại cách dự trữ/commit hoặc rollback; không chỉ chèn thêm `IsValid`.

Nhánh cuối là hàng rào khi bất biến bị phá: đóng ca thay vì xuất một kết quả nửa vời. Một hệ thống thật có yêu cầu giữ kết quả trước đó có thể cần cơ chế khác; đó là thay đổi hợp đồng, không phải lý do âm thầm bỏ kiểm tra.

### 7.4. Preview: nhánh return sớm và chuyển quyền unique

```cpp
bool AGalleryOwnershipDesk::TryBuildPreview(
    bool bRejectAfterAcquire,
    FString& OutPreview,
    FString& OutError)
{
    OutPreview.Reset();
    OutError.Reset();

    if (!bAcceptingCommands || bClosing
        || !IsValid(ActiveVisit.Get()) || !ActiveVisit->IsOpen()
        || !Scratch.IsValid() || !Scratch->IsOpen()
        || !Audit.IsValid())
    {
        OutError = TEXT("Preview requires an open visit");
        return false;
    }

    TUniquePtr<FGalleryScratch> Prepared =
        MakeUnique<FGalleryScratch>(
            2,
            Audit.ToSharedRef(),
            FName(TEXT("Preview")));

    if (!Prepared->IsOpen())
    {
        OutError = TEXT("Preview scratch is unavailable");
        return false;
    }

    TUniquePtr<FGalleryScratch> Work = MoveTemp(Prepared);
    if (Prepared.IsValid())
    {
        OutError = TEXT("Unexpected ownership transfer result");
        return false;
    }

    if (bRejectAfterAcquire)
    {
        OutError = TEXT("Preview deliberately rejected after acquire");
        return false;
    }

    if (!Work->TryAppendMarker(91)
        || !Work->TryAppendMarker(92))
    {
        OutError = TEXT("Preview markers rejected");
        return false;
    }

    OutPreview = FString::Printf(
        TEXT("Visit %d: cards=%d, previewMarkers=%d"),
        ActiveVisit->GetGeneration(),
        ActiveVisit->GetCardCount(),
        Work->Num());

    return true;
}
```

Khi trả về từ nhánh từ chối chủ đích, `Work` đang là chủ sở hữu scratch preview. Hủy biến `Work` gọi destructor của scratch; destructor gọi `Close`. `Prepared` rỗng sau move nên không có lần giải phóng thứ hai.

Ở nhánh thành công, `OutPreview` là một `FString` đã nhận giá trị. Nó không mượn bộ nhớ của `Work`. Vì vậy destructor của scratch có thể chạy trước khi bên gọi sử dụng chuỗi kết quả.

Hợp đồng move và reset của unique pointer được công bố trong API `TUniquePtr`; tên header là `Templates/UniquePtr.h`. [TUniquePtr API](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Core/TUniquePtr)

### 7.5. Đóng phiên, snapshot và EndPlay

```cpp
void AGalleryOwnershipDesk::CloseVisit()
{
    if (bClosing)
    {
        return;
    }

    bClosing = true;

    if (IsValid(ActiveVisit.Get()))
    {
        ActiveVisit->Close();
    }

    Scratch.Reset();
    ActiveVisit = nullptr;

    bClosing = false;
}

FGalleryOwnershipSnapshot
AGalleryOwnershipDesk::ReadOwnership() const
{
    FGalleryOwnershipSnapshot Result;
    Result.bAcceptingCommands = bAcceptingCommands;

    if (IsValid(ActiveVisit.Get()))
    {
        Result.bHasActiveVisit = true;
        Result.Generation = ActiveVisit->GetGeneration();
        Result.CardCount = ActiveVisit->GetCardCount();
    }

    Result.bHasNativeScratch =
        Scratch.IsValid() && Scratch->IsOpen();
    Result.NativeBytes =
        Scratch.IsValid() ? Scratch->Num() : 0;

    if (Audit.IsValid())
    {
        Result.Acquired = Audit->Acquired;
        Result.Released = Audit->Released;
        Result.LiveBuffers = Audit->Live;
        Result.PeakBuffers = Audit->PeakLive;
    }

    if (UGalleryVisitSession* Observed = LastObservedVisit.Get())
    {
        Result.bObserverValid = true;
        Result.bObserverSessionOpen = Observed->IsOpen();
    }

    return Result;
}

void AGalleryOwnershipDesk::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bAcceptingCommands = false;
    CloseVisit();
    Super::EndPlay(EndPlayReason);
}
```

Sau `CloseVisit`, bàn không còn đường ghi qua `ActiveVisit`, và scratch chính đã được reset ở ngay lời gọi bình thường đó. `LastObservedVisit` có thể còn trả về một instance đã đóng hoặc không còn trả về instance; cả hai đều không làm ca thất bại.

Không cần reset observer để “giúp GC chạy”. Nếu không muốn giữ thông tin quan sát cũ, có thể reset nó vì lý do thiết kế API. Đó là quyết định về điều người đọc được nhìn thấy, không phải trả quyền sở hữu mạnh.

Biến `bClosing` là hàng rào tái nhập cục bộ của phương thức đóng, không phải mutex. Nó không làm bất kỳ trường dữ liệu nào của bài trở nên thread-safe. Không gọi các API này đồng thời từ worker thread.

### 7.6. Vì sao chọn thiết kế này và dừng ở đâu khi lỗi?

Bộ sản phẩm gồm năm tệp đã liệt kê, một instance bàn trong level trống, scenario ở mục 8 và phiếu chứng cứ của đúng lượt chạy. Đầu vào baseline là budget 4 và chuỗi thao tác A/B/C, B trùng, hai preview, D/E rồi đóng; đầu ra cần đối chiếu là chuỗi giá trị, kết quả từ chối và các snapshot theo bảng mục 4.2. Có đủ source không đồng nghĩa đã có một bản build được nghiệm thu.

| Quyết định | Lý do trong ca này | Đánh đổi cần giữ khi sửa |
|---|---|---|
| Phiên là UObject, scratch là lớp native | Phiên cần tham gia mô hình đối tượng Unreal, còn scratch chỉ cần bộ đệm với điểm dọn xác định | Không đổi cả hai sang một wrapper chỉ vì cùng được bàn gọi là owner |
| Bàn giữ scratch bằng unique pointer, preview giữ bằng biến local | Scratch chính theo thời hạn phiên; preview theo đúng một lời gọi, kể cả return sớm | Không chuyển preview thành static hoặc trả địa chỉ mượn xuyên lời gọi |
| Chỉ audit được chia sẻ | Destructor của từng scratch vẫn ghi được release, trong khi audit không giữ ngược về chủ | Một nơi giữ audit lâu hơn chỉ kéo dài bản ghi, không được hiểu là scratch còn live |
| Phiên chỉ được sửa qua API bàn | Hai miền giới hạn được kiểm tra trước commit và caller không tự thay property | Thêm callback giữa append marker và nhận thẻ sẽ phá giả định đồng bộ; phải thiết kế lại |
| Đóng nghiệp vụ tách khỏi quan sát weak | Kết quả đóng có thể xác nhận ngay bằng đường ghi và native live, không cần thời hạn GC | Weak còn hợp lệ không cho phép nhận lệnh mới và weak rỗng cũng không chứng minh mọi tài nguyên đã được đo |

**Nhánh ngoại lệ của sản phẩm:** `StartVisit(0)` bị từ chối trước acquire; trái lại, preview bị từ chối chủ đích sau acquire phải để owner local dọn khi trả về. Hai ca có cùng kết quả `false` nhưng counter khác nhau, nên không gộp thành một tiêu chí “lỗi thì live bằng 0”: khi phiên chính còn mở, live phải còn 1. Nếu scratch chính từ chối cấu hình sau tạo, đường mở đóng phiên vừa tạo, bỏ property và reset scratch trước khi báo lỗi; không công bố một phiên mở nửa vời.

Nếu bất biến bị phá sau append marker, mã đóng cả ca và trả lỗi thay vì báo nhận thẻ thành công. Đây không phải rollback giữ nguyên toàn bộ lịch sử trước yêu cầu; sản phẩm cần tiếp tục phiên sau lỗi phải có hợp đồng khác. Lỗi cấp phát fatal, crash và kết thúc tiến trình cưỡng bức không nằm trong các nhánh phục hồi được mẫu cam kết. Những nhánh trên mới là thiết kế cần kiểm tra, chưa có bằng chứng runtime rằng từng nhánh đã được thực hiện.

## 8. Scenario có thể chạy lại và đối chiếu từng cổng

Nối phương thức sau vào cùng `GalleryOwnershipDesk.cpp`. Nó chỉ chạy khi bàn đang nhận lệnh và không có phiên/scratch active. Mỗi lần chạy bắt đầu bằng audit mới; nếu chưa dọn ca trước thì từ chối, không reset counter để che tài nguyên còn mở.

```cpp
bool AGalleryOwnershipDesk::RunOwnershipScenario(FString& OutReport)
{
    OutReport.Reset();

    if (!bAcceptingCommands || bClosing
        || ActiveVisit != nullptr || Scratch.IsValid()
        || (Audit.IsValid() && Audit->Live != 0))
    {
        OutReport = TEXT("Scenario requires an idle, ready desk");
        return false;
    }

    Audit = MakeShared<FGalleryNativeAudit>();
    LastObservedVisit.Reset();

    bool bPassed = true;
    auto Expect = [&bPassed, &OutReport](
        bool bCondition, const TCHAR* Name)
    {
        bPassed = bCondition && bPassed;
        OutReport += FString::Printf(
            TEXT("%s: %s\n"),
            Name,
            bCondition ? TEXT("PASS") : TEXT("FAIL"));
    };

    FString Error;
    const bool bOpened = StartVisit(4, Error);
    Expect(bOpened, TEXT("Open with capacity 4"));
    if (!bOpened)
    {
        OutReport += Error;
        return false;
    }

    const int32 ThisGeneration = ReadOwnership().Generation;

    Expect(TryRecordCard(FName(TEXT("Card.A")), Error),
        TEXT("Accept A"));
    Expect(TryRecordCard(FName(TEXT("Card.B")), Error),
        TEXT("Accept B"));
    Expect(TryRecordCard(FName(TEXT("Card.C")), Error),
        TEXT("Accept C"));

    const bool bDuplicateAccepted =
        TryRecordCard(FName(TEXT("Card.B")), Error);
    FGalleryOwnershipSnapshot State = ReadOwnership();
    Expect(!bDuplicateAccepted
        && State.CardCount == 3 && State.NativeBytes == 3,
        TEXT("Reject duplicate without changing counts"));

    FString Preview;
    const bool bRejectedPreviewSucceeded =
        TryBuildPreview(true, Preview, Error);
    State = ReadOwnership();
    Expect(!bRejectedPreviewSucceeded && Preview.IsEmpty(),
        TEXT("Deliberate preview rejection returns no result"));
    Expect(State.Acquired == 2 && State.Released == 1
        && State.LiveBuffers == 1,
        TEXT("Early return releases only local preview scratch"));

    const bool bPreviewSucceeded =
        TryBuildPreview(false, Preview, Error);
    const FString ExpectedPreview = FString::Printf(
        TEXT("Visit %d: cards=3, previewMarkers=2"),
        ThisGeneration);
    State = ReadOwnership();
    Expect(bPreviewSucceeded && Preview == ExpectedPreview,
        TEXT("Preview returns an independent string value"));
    Expect(State.Acquired == 3 && State.Released == 2
        && State.LiveBuffers == 1
        && State.CardCount == 3 && State.NativeBytes == 3,
        TEXT("Successful preview also releases local scratch"));

    Expect(TryRecordCard(FName(TEXT("Card.D")), Error),
        TEXT("Accept D at final native slot"));

    const bool bExtraAccepted =
        TryRecordCard(FName(TEXT("Card.E")), Error);
    State = ReadOwnership();
    Expect(!bExtraAccepted
        && State.CardCount == 4 && State.NativeBytes == 4,
        TEXT("Reject E when native scratch is full"));
    Expect(State.PeakBuffers == 2,
        TEXT("Main plus one local scratch at peak"));

    CloseVisit();
    State = ReadOwnership();
    Expect(!State.bHasActiveVisit && !State.bHasNativeScratch
        && State.NativeBytes == 0
        && State.Acquired == 3 && State.Released == 3
        && State.LiveBuffers == 0,
        TEXT("Close drops active reference and native ownership"));

    CloseVisit();
    State = ReadOwnership();
    Expect(State.Acquired == 3 && State.Released == 3
        && State.LiveBuffers == 0,
        TEXT("Second close has no extra release"));

    const bool bLateCardAccepted =
        TryRecordCard(FName(TEXT("Card.Late")), Error);
    const bool bLatePreviewSucceeded =
        TryBuildPreview(false, Preview, Error);
    State = ReadOwnership();
    Expect(!bLateCardAccepted && !bLatePreviewSucceeded
        && State.Acquired == 3 && State.Released == 3,
        TEXT("Closed visit rejects late work before acquire"));

    OutReport += FString::Printf(
        TEXT("Weak observation after close: valid=%d, open=%d; ")
        TEXT("observation only, not a GC timing gate.\n"),
        State.bObserverValid ? 1 : 0,
        State.bObserverSessionOpen ? 1 : 0);

    return bPassed;
}
```

### 8.1. Tích hợp không cần asset phụ

1. Tạo các tệp tương ứng trong module, thay đúng export macro.
2. Build target editor của project bằng quy trình phù hợp với bản UE đã cài.
3. Nếu UHT hoặc compiler báo lỗi, sửa lỗi đầu tiên trước; chưa điền kết quả runtime.
4. Đặt một instance `GalleryOwnershipDesk` vào một level trống.
5. Giữ `bRunScenarioOnBeginPlay` bật để bàn tự chạy scenario sau phần khởi tạo của chính nó.
6. Mở PIE và đọc nhóm log `LogGalleryOwnershipLab`.
7. Ghi lại engine patch/build, target/configuration và những dòng thực sự quan sát.
8. Dừng PIE; kiểm tra không có công việc mới được thêm trong đường teardown.

Actor này không có mesh, collision hoặc Tick. Nếu không nhìn thấy vật thể trên màn hình là bình thường; mục tiêu của level là kiểm tra vòng đời, không phải hiển thị mô hình triển lãm.

Có thể tạo Blueprint con của bàn, tắt tự chạy và gọi các API qua graph sau khi instance đã BeginPlay. Không gọi `StartVisit` từ Construction Script để làm cho ví dụ “có dữ liệu sẵn”: đó là ranh giới khác với hợp đồng bài.

### 8.2. Phiếu chứng cứ chưa chạy

| Cổng | Điều cần đối chiếu | Trạng thái hiện tại |
|---|---|---|
| UHT/build | Header generated đúng, kiểu/macro và dependency hợp lệ | NOT RUN |
| Mở phiên | Phiên active và scratch native có cùng thời hạn sử dụng nghiệp vụ | NOT RUN |
| Trùng mã | Bị từ chối mà không tăng hai bộ đếm dữ liệu | NOT RUN |
| Preview từ chối | Acquire tăng rồi release tăng trước khi hàm trả xong | NOT RUN |
| Preview thành công | Chuỗi kết quả đúng, scratch preview không còn live | NOT RUN |
| Scratch đầy | E bị từ chối trước khi phiên nhận thêm thẻ | NOT RUN |
| Đóng lặp | Live về 0, release không tăng ở lần đóng thứ hai | NOT RUN |
| Gọi sau đóng | Không acquire mới, không ghi vào phiên đã đóng | NOT RUN |
| EndPlay | Ngừng nhận lệnh và dọn đường sở hữu native | NOT RUN |

Nếu chỉ đọc mã, bạn có thể ghi “đã đối chiếu luồng điều khiển”; không thay toàn bộ cột trên bằng PASS. Nếu compiler chưa thành công thì các cổng cần runtime vẫn là NOT RUN, không phải “PASS theo lý thuyết”.

**Cổng dừng và hồ sơ lượt chạy:** Ghi engine patch/build, target/configuration, module sau khi đổi macro, level và cách kích hoạt scenario. Build/UHT lỗi thì lưu lỗi đầu tiên và dừng trước PIE; không điền kết quả runtime từ bảng expected. Khi có lượt chạy thật, giữ report nguyên vẹn, giá trị snapshot tương ứng và lỗi của API bị từ chối cạnh từng cổng; một dòng tổng hợp “PASS” không thay cho việc đối chiếu nhánh return sớm.

Trong baseline, sau preview từ chối cần đối chiếu 2/1/1 và chuỗi kết quả rỗng; sau preview thành công là 3/2/1 với chuỗi chứa generation thực của lượt đó; sau đóng là 3/3/0. Các bộ số viết theo thứ tự acquire/release/live. Nếu chạy lại scenario, audit mới và generation có thể khác; không cộng log của hai lượt rồi so với một oracle. Nếu một cổng lệch, giữ FAIL cùng bước đầu tiên lệch, không reset counter hoặc ép GC để làm bằng chứng trông khớp.

### 8.3. Vì sao không kiểm tra weak phải invalid ngay?

Mục tiêu ở cổng đóng là kiểm tra hành vi do bàn kiểm soát: không còn phiên active, không còn scratch chính và yêu cầu trễ bị từ chối. Các điều kiện này không cần một lịch GC giả định.

Giả sử ngay sau đóng, `bObserverValid=true` và `bObserverSessionOpen=false`. Quan sát ấy phù hợp với hai đồng hồ: công việc đã kết thúc, instance còn có thể được quan sát. Nếu observer đã không còn trả về instance thì cũng không phải thất bại.

Không gọi cưỡng bức GC chỉ để bảng log giống một ảnh chụp mẫu. Cách đó làm đề bài đổi từ quản lý ranh giới công việc sang điều khiển bộ gom rác, rồi che đi câu hỏi đang học.

## 9. Đọc trách nhiệm dọn từ cấu trúc mã

Trong preview, Work chỉ sống trong hàm; OutPreview là giá trị trả về cho bên gọi. Đổi đầu ra thành con trỏ vào buffer local sẽ làm bên gọi mượn dữ liệu đã hết vòng đời. Muốn giữ dữ liệu, hãy trả giá trị hoặc chuyển một kiểu sở hữu rõ ràng.

Ba thao tác trông giống nhau nhưng khác hậu quả:

- `Scratch.Reset()`: hủy đối tượng native mà unique pointer giữ.
- `ActiveVisit = nullptr`: bỏ cạnh giữ ở bàn, không delete phiên.
- `LastObservedVisit.Reset()`: bỏ khả năng quan sát, không hủy đích.

Các bất biến cần review là CardCount bằng NativeBytes sau một lần nhận thành công; sau đóng không còn ActiveVisit/Scratch; audit live bằng 0 khi không có preview đang chạy. Không loại pointer nào tự chứng minh chúng.

Mẫu đồng bộ không cho một lời gọi đóng xen vào giữa hai bước commit. Nếu thêm callback hoặc nhiều thread, phải thiết kế trạng thái cancel/commit và đồng bộ hóa; thay wrapper không sửa được hợp đồng bị thay đổi.

## 10. Cầu nối nâng cao: RAII giữ tham chiếu mà không delete UObject

Nói “RAII không bao giờ áp dụng với UObject” là quá rộng. Điều không được làm là dùng unique/shared pointer native như bộ xóa đối tượng Unreal. Guard C++ có thể quản lý **một tham chiếu giữ sống**, thay vì quyền delete đích.

Epic có `TStrongObjectPtr` cho loại nhu cầu đó; kết thúc guard bỏ phần giữ của guard, không thay quy trình thu hồi. Header/API cần đối chiếu đúng nhánh engine. [TStrongObjectPtr API, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Core/UObject/TStrongObjectPtr?application_version=5.5)

```text
Unique owner --quyền delete native--> NativeScratch
Native guard --giữ tham chiếu-------> UObject
                                  không phải quyền delete
```

Bài không cần guard thêm vì đã có property và lời gọi đồng bộ. Trước khi thêm guard cho request nhiều frame hoặc cache qua World, phải xác định ai bỏ nó và khi nào kết quả hết quyền áp dụng. Giữ mạnh mãi không thay thế cancellation; weak còn hợp lệ cũng không chứng minh phiên còn mở.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng `MakeUnique<UGalleryVisitSession>` | Áp hợp đồng delete native lên lớp thuộc hệ UObject; đường tạo và hủy không phù hợp | Tạo phiên bằng `NewObject`, giữ bằng property thích hợp, không dùng native owner để xóa đích |
| Gọi `delete ActiveVisit.Get()` khi đóng | Nhầm trách nhiệm kết thúc công việc với quyền giải phóng instance Unreal; bỏ qua quản lý của engine | Gọi Close của phiên, reset scratch rồi bỏ property theo CloseVisit |
| Chỉ gán raw pointer member đến phiên | Member không cung cấp đường giữ được engine theo dõi trong thiết kế này; phiên có thể không còn lifetime mong muốn | Khai báo property ActiveVisit và rà toàn tuyến tham chiếu từ chủ đang được dùng |
| Chuyển scratch preview thành static | Quyền giữ không còn kết thúc ở lời gọi; dữ liệu và counter giữa các lượt có thể dính nhau | Giữ owner preview local, trả chuỗi giá trị độc lập và đối chiếu release sau return |
| Trả con trỏ vào buffer preview | Caller mượn vùng bên trong đối tượng sẽ bị dọn khi Work ra scope | Trả giá trị hoặc đổi API để chuyển một owner native rõ ràng; không lưu địa chỉ local |
| Copy `TUniquePtr` để hai nơi dùng | Kiểu không cho chia sẻ quyền sở hữu độc quyền bằng copy; thao tác không hợp lệ | Mượn trong scope có giới hạn hoặc dùng move để chuyển đúng một owner |
| Tạo owner mới từ `Scratch.Get()` | Get chỉ mượn địa chỉ nhưng caller nhận nhầm quyền xóa, tạo hai chủ độc lập cùng đích | Không nhận ownership từ Get; chuyển chính owner bằng move nếu hợp đồng cần |
| Dùng weak observer để cho phép ghi | Chỉ kiểm tra validity, bỏ qua trạng thái đóng nên công việc trễ vẫn được chấp nhận sai | Chỉ ghi qua API bàn, kiểm tra bAcceptingCommands, phiên mở và scratch sẵn sàng |
| Đợi destructor Actor mới đóng phiên | Gộp thời điểm rời gameplay với thu hồi bộ nhớ; tài nguyên phiên không được dọn ở ranh giới yêu cầu | Đặt CloseVisit ở API đóng và gọi từ EndPlay sau khi ngừng nhận lệnh |
| Reset audit khi scratch cũ còn sống | Bản ghi mới không nhận release của scratch giữ audit cũ; live 0 mới che mất phạm vi đang quan sát | Chỉ chạy scenario mới khi idle và audit cũ live 0, giữ bằng chứng ca cũ |
| Nhận thẻ trước khi kiểm tra budget | Hai miền cập nhật không cùng điều kiện; thẻ tăng trong khi marker không thêm được | Kiểm tra cả hai trước commit; nếu bất biến vỡ, dùng nhánh đóng ca và báo lỗi |
| Ép observer invalid trong N frame | Đặt deadline GC không có trong hợp đồng, làm test chập chờn dù CloseVisit đúng | Kiểm tra đường ghi và native live sau đóng; lưu weak như quan sát riêng |
| Gọi API đồng thời từ nhiều thread | Mẫu không có đồng bộ cho counter, mảng hoặc trạng thái; đổi wrapper không loại tranh chấp dữ liệu | Giữ fixture trên game thread đồng bộ; review lại hợp đồng trước khi thêm async |
| Xem acquire–release bằng 0 là “không còn leak toàn game” | Audit chỉ đếm scratch của nó, không đo mọi allocation hay mọi chủ giữ UObject | Chỉ kết luận trong phạm vi audit này; muốn kết luận rộng phải thu chứng cứ phù hợp khác |

Khi gặp lỗi, ghi cả triệu chứng và mốc xảy ra. “Leak” là nhãn kết luận quá sớm nếu dữ kiện mới chỉ là observer còn hợp lệ. Một báo cáo hữu ích hơn là “sau CloseVisit, scratch chính đã reset, live=0, observer vẫn đọc được phiên đóng ở thời điểm quan sát”.

## 12. Bài thực hành độc lập

Các bài dưới đây là các ca **độc lập**. Mỗi ca bắt đầu bằng bàn idle và audit mới, trừ khi đề nói rõ dùng tiếp trạng thái. Không cộng counter giữa các bài.

### Bài 1. Capacity không hợp lệ

Gọi `StartVisit(0)`, sau đó đọc snapshot. Xác định kết quả, số acquire/release/live và việc có phiên active hay không. Vì sao không cần “cleanup bù” cho scratch chưa được tạo?

### Bài 2. Return sớm trước và sau acquire

So sánh hai thao tác:

- A: gọi preview khi chưa mở phiên.
- B: mở phiên hợp lệ rồi gọi preview với `bRejectAfterAcquire=true`.

Lập bảng số acquire/release/live cuối lời gọi cho từng ca, và chỉ ra đối tượng nào có destructor chạy do ra khỏi scope.

### Bài 3. Capacity lớn hơn giới hạn nghiệp vụ

Mở phiên với capacity 64 rồi thử nhận chín mã khác nhau, không có mã None. Tính số lần nhận thành công, `CardCount`, `NativeBytes`, số native scratch live và lý do mã thứ chín bị từ chối. Không giả định “còn buffer thì phiên phải nhận”.

### Bài 4. Move một owner

Trong preview, thay dòng move bằng một phép copy unique pointer. Giải thích vì sao thiết kế không cho copy. Sau đó mô tả trạng thái hai biến sau phép move đúng, bao gồm có bao nhiêu instance scratch và ai dọn nó.

### Bài 5. Observer sau đóng

Mở phiên, nhận A, đóng, rồi đọc observer. Lần quan sát cho thấy valid=true và open=false. Một thành viên nhóm kết luận “CloseVisit bị leak”. Bạn cần bác bỏ phần nào và cần kiểm tra thêm dữ kiện nào để kết luận trong phạm vi ca?

### Bài 6. Tách kết quả khỏi bộ đệm

Một người đổi `OutPreview` thành một con trỏ mượn vào `Work`. Viết hợp đồng đầu ra thay thế để bên gọi dùng được dữ liệu sau khi hàm trả về. Chỉ ra vì sao thêm một property UObject không làm vùng native ấy tồn tại.

### Bài 7. Đóng lặp và lệnh đến trễ

Chạy mở phiên, một preview thành công, CloseVisit hai lần, rồi preview lần nữa. Tính acquire/release/live tại mỗi mốc. Chỉ ra lời gọi nào không được phép acquire mới.

### Bài 8. Nâng cấp bất đồng bộ trên giấy

Không viết mã chạy nền. Vẽ một bảng thiết kế cho việc preview trả kết quả sau nhiều frame: ai giữ request, cancellation nằm đâu, dữ liệu nào được sao chép, làm sao ngăn kết quả của generation cũ áp vào phiên mới. Nêu rõ điều gì của mẫu đồng bộ không thể giữ nguyên.

## 13. Câu hỏi tự kiểm tra

1. Vì sao “bàn là owner của phiên” chưa đủ để quyết định được gọi delete?
2. Property `ActiveVisit` và unique pointer `Scratch` làm hai việc gì khác nhau?
3. `Close` của phiên không xóa `Cards` có mâu thuẫn với việc phiên đã kết thúc không?
4. Vì sao phải phân biệt destructor của owner pointer với destructor của đối tượng đích?
5. Khi native audit được chia sẻ, điều gì trong sơ đồ giúp tránh vòng sở hữu?
6. Vì sao không thể dùng số byte marker làm mức dùng bộ nhớ thật của game?
7. RAII có buộc hệ điều hành nhận lại bộ nhớ ngay hoặc bảo đảm flush tệp không?
8. Khi nào cần xem xét một guard tham chiếu mạnh từ native tới UObject thay vì property?
9. Sau EndPlay, điều kiện nào ngăn mở phiên mới dù instance bàn còn tồn tại?
10. Nếu một bài kiểm thử chưa chạy, cột kết quả quan sát phải được ghi thế nào?

## 14. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài thực hành độc lập</summary>

**Bài 1.** Hàm trả false trước khi tạo phiên hoặc scratch. Snapshot không có active visit, acquire=0, release=0, live=0. Không có tài nguyên đã acquire nên không có release bù; tăng release ở đây sẽ làm số đếm sai.

**Bài 2.** Ca A kết thúc với 0/0/0 vì không có phiên và hàm từ chối trước tạo scratch. Ca B: scratch chính làm 1/0/1; scratch preview tăng lên 2/0/2, rồi destructor local làm thành 2/1/1 trước khi bên gọi tiếp tục. Đối tượng phiên không bị delete bởi nhánh return ấy; scratch chính vẫn thuộc bàn.

**Bài 3.** Tám mã đầu thành công; mã thứ chín bị `CanRecordCard` từ chối vì giới hạn tám. CardCount=8, NativeBytes=8, acquire=1, release=0, live=1. Capacity 64 không nới quy tắc nghiệp vụ. Khi đóng ca, release thành 1 và live 0; đó là mốc tiếp theo, không cộng vào snapshot trước đóng.

**Bài 4.** Copy tạo ý định có hai chủ sở hữu độc quyền cùng một đối tượng nên kiểu không hỗ trợ. Sau move, Prepared rỗng, Work giữ đúng instance đã tạo; không có instance thứ hai. Work ra scope dọn instance, còn hủy Prepared không dọn đối tượng nào.

**Bài 5.** Kết luận leak chỉ từ weak valid là thiếu dữ kiện. Phải kiểm tra bàn đã bỏ ActiveVisit, scratch đã được reset, audit live=0, lệnh mới bị từ chối và phiên quan sát đang đóng. Không suy ra thời điểm GC hoặc tình trạng toàn heap. Nếu còn một đường mạnh khác ngoài bàn, cần tìm nó thay vì buộc observer đổi trạng thái.

**Bài 6.** Một lựa chọn là trả mảng byte theo giá trị/move để bên gọi sở hữu dữ liệu; lựa chọn khác là một kiểu kết quả native có owner được chuyển rõ ràng. API phải nói ai giữ dữ liệu và tới khi nào. Property giữ đối tượng Unreal không biến một địa chỉ bên trong scratch cục bộ thành tài nguyên được giữ sống; scratch vẫn hết vòng đời theo owner native của nó.

**Bài 7.** Sau mở: 1/0/1. Sau preview thành công: 2/1/1. Sau đóng lần một: 2/2/0. Sau đóng lần hai: 2/2/0. Preview sau đóng bị từ chối trước acquire nên vẫn 2/2/0. Nhánh từ chối không được tạo scratch chỉ để rồi lập tức dọn nếu không có lý do thiết kế rõ ràng.

**Bài 8.** Bảng tối thiểu cần request ID/generation, owner request, dữ liệu đầu vào dạng giá trị, trạng thái cancel và điểm nhận kết quả trên game thread. EndPlay/CloseVisit phải làm kết quả cũ không còn quyền áp dụng; chỉ weak valid là chưa đủ vì phiên có thể đóng mà instance còn hợp lệ. Không được mang raw pointer scratch local hoặc OutPreview mượn xuyên frame. Mẫu hiện tại giả định không có lời gọi đóng xen vào giữa hai bước commit; bất đồng bộ làm giả định ấy không còn đúng.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Owner có thể chỉ trách nhiệm nghiệp vụ hoặc một quan hệ Unreal, không phải quyền xóa vùng nhớ native. Phải xác định loại đối tượng và hợp đồng hủy.
2. ActiveVisit biểu diễn đường giữ phiên trong hệ đối tượng; Scratch giữ quyền dọn độc quyền một tài nguyên C++ thông thường.
3. Không. Đóng nghĩa là ngừng nhận công việc; dữ liệu lịch sử có thể vẫn còn trong instance cho tới khi nó được thu hồi.
4. Owner có thể hết scope và chỉ bỏ một reference; đối tượng đích chưa chắc bị hủy. Unique owner native là một trường hợp có hợp đồng khác.
5. Audit không giữ Desk hoặc Scratch. Các mũi tên shared đều hướng vào audit, không tạo đường quay lại owner.
6. Bytes.Num chỉ là số marker được dùng trong fixture; nó không gồm capacity, overhead container, allocator, UObject hoặc phần còn lại của engine.
7. Không. RAII chạy hành vi dọn của lớp ở các ranh giới C++ bình thường; hợp đồng tài nguyên bên ngoài và cách allocator trả bộ nhớ vẫn là vấn đề riêng.
8. Khi chủ thể native thực sự cần giữ một UObject qua một thời hạn được định nghĩa mà không có field reflected phù hợp. Phải thiết kế cả điểm bỏ guard và tránh kéo dài World ngoài ý muốn.
9. bAcceptingCommands được đặt false trước CloseVisit; StartVisit và các API làm việc đều kiểm tra cổng này.
10. Ghi NOT RUN hoặc chưa có quan sát, giữ expected ở cột riêng. Không dùng suy luận từ mã thay cho log runtime.

</details>

## 15. Checklist nghiệm thu và bàn giao

- [ ] Phân loại đúng phiên là UObject, scratch/audit là native.
- [ ] Dùng đúng macro module và tên generated header.
- [ ] Không tạo unique/shared owner native từ con trỏ của phiên.
- [ ] Không tạo owner thứ hai từ Scratch.Get().
- [ ] Đường giữ phiên active nằm ở property có chủ đích.
- [ ] Preview trả dữ liệu kết quả, không trả địa chỉ vào buffer local.
- [ ] Nhánh return sớm sau acquire được đưa vào đề kiểm thử.
- [ ] CloseVisit gọi lặp không làm release vượt acquire.
- [ ] EndPlay ngừng nhận lệnh trước khi dọn.
- [ ] Weak validity chỉ là quan sát, không phải thước đo lịch GC.
- [ ] Mỗi ca độc lập có audit mới sau khi ca cũ idle.
- [ ] Bảng expected và observed tách riêng, không có runtime claim chưa chạy.
- [ ] Không suy rộng kết quả native buffer thành kết luận toàn heap.
- [ ] Ghi rõ mẫu chỉ chạy đồng bộ trên game thread.

## 16. Tài liệu tham khảo chính thức

Các nguồn dưới đây được dùng để đối chiếu hợp đồng con trỏ/vòng đời. Chúng không chứng minh bộ mã riêng của bài đã build hoặc chạy thành công. Ba bài hướng dẫn đầu được ghim UE 5.6; hai trang API NewObject/TUniquePtr không ghim phiên bản đang hiển thị UE 5.9 lúc đối chiếu, còn TStrongObjectPtr được ghim UE 5.5. Khi tích hợp, đối chiếu header của engine thực tế; không gọi đây là một lượt build đã xác nhận trên cả ba phiên bản.

1. [Object Pointers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6): phân biệt property giữ mạnh, observer và guard native; đọc cả các lưu ý thay vì suy từ tên kiểu.
2. [Unreal Smart Pointer Library — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/smart-pointers-in-unreal-engine?application_version=5.6): hợp đồng unique/shared của đối tượng C++ thông thường và giới hạn với UObject.
3. [Actor Lifecycle — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6): xác định ranh giới gameplay và các bước thu hồi về sau.
4. [NewObject API](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/CoreUObject/NewObject): đối chiếu overload, Outer và header tạo object cho phiên bản được trang hiển thị.
5. [TUniquePtr API](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Core/TUniquePtr): đối chiếu constructor, move, reset và include; kiểm tra lại header trên engine thực tế.
6. [TStrongObjectPtr — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Core/UObject/TStrongObjectPtr?application_version=5.5): ví dụ một guard quản lý việc giữ tham chiếu, không phải native delete của đích. Đây là trang 5.5 được chỉ định rõ, không phải bằng chứng về include của mọi bản engine.

Khi mở rộng, xác định tài nguyên phải dọn ở ranh giới nào trước rồi mới chọn con trỏ.
