# Chọn TWeakObjectPtr khi cần quan sát đối tượng mà không giữ nó sống

> **Trọng tâm bài học:** Một bảng thông tin trong bảo tàng ảo cần đọc thẻ hiện vật đang được chọn, nhưng bảng thông tin không được trở thành lý do khiến thẻ cũ tồn tại. **Nguyên tắc cốt lõi:** Tách quyết định “ai giữ đối tượng” khỏi quyết định “ai được quan sát”, rồi kiểm tra cả khả năng truy cập đối tượng lẫn tính phù hợp của lượt xem trước khi hiển thị dữ liệu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn `TWeakObjectPtr<T>` cho một tham chiếu quan sát `UObject`, thay vì vô tình biến bộ quan sát thành bên giữ vòng đời.
2. Đặt tham chiếu mạnh có phản chiếu ở phía quản lý phiên, đồng thời dùng kiểu đích cụ thể cho tham chiếu yếu ở phía đọc.
3. Lấy con trỏ bằng `Get()` tại điểm sử dụng, xử lý kết quả rỗng và chỉ đọc trong một đoạn đồng bộ trên game thread.
4. Phân biệt “không truy cập được đối tượng” với “đối tượng còn truy cập được nhưng dữ liệu thuộc lượt xem cũ”.
5. Thiết kế một fixture C++ có nhánh thành công, bỏ đăng ký, đích không sẵn có và ngữ cảnh lỗi thời mà không cần dự đoán thời điểm GC.
6. Tự đối chiếu dấu vết kỳ vọng, nhận diện giới hạn của thử nghiệm và không coi validity là bằng chứng an toàn đa luồng.

## 1. Bối cảnh và phạm vi

Bài thuộc chương **UObject và bộ nhớ** của module phát triển, phát hành trò chơi Unreal Engine bằng Blueprint và C++. Bối cảnh thực hành là bảng thông tin hiện vật trong một triển lãm ảo, không phải hệ thống mạng, lưu game hay quản lý tài nguyên đĩa.

**Giả định kỹ thuật:** ví dụ dùng Unreal Engine 5.x, một game module C++ có các dependency `Core`, `CoreUObject` và `Engine`. Tên lớp và dữ liệu trong fixture được thiết kế riêng cho bài. Khi tích hợp, đối chiếu header của phiên bản UE đang dùng; trang API trực tuyến có thể hiển thị phiên bản khác với project.

**Trạng thái xác minh:** `NOT_RUN`. Mã dưới đây là fixture để người học tự biên dịch và chạy trong project thử nghiệm. Không có tuyên bố đã build bằng UHT, đã chạy PIE, đã đo bộ nhớ, đã quan sát GC hay đã xác nhận log thực tế.

## 2. Bài toán: bảng thông tin không phải kho lưu hiện vật

Triển lãm có hai loại thành phần:

- **Bên quản lý:** quyết định thẻ thông tin hiện vật nào cần còn tồn tại.
- **Bộ quét bảng thông tin:** thử đọc thẻ đã được giao để tạo nội dung hiển thị.

Giả sử người xem mở hiện vật `GLASS` rồi chuyển sang `CERAMIC`. Một yêu cầu cập nhật cũ vẫn có thể đang mang ý nghĩa “hiển thị GLASS”. Có hai câu hỏi khác nhau:

1. Thẻ `GLASS` còn truy cập được không?
2. GLASS còn là thẻ phù hợp với lượt xem hiện tại không?

Nếu bên quản lý vẫn giữ GLASS để đối chiếu, câu trả lời lần lượt có thể là **có** và **không**. Một phép kiểm tra con trỏ hợp lệ không thể tự biết ý định giao diện đã đổi.

Ngược lại, nếu bên quản lý đã bỏ các tham chiếu giữ thẻ, bộ quét không được tự làm cho thẻ tiếp tục sống chỉ vì từng quan sát nó. Khi lần đọc sau không lấy được đích, hành vi đúng là không đọc, không hiển thị dữ liệu cũ và trả về một kết quả có nghĩa.

### Hợp đồng sản phẩm nhỏ

Bảng thông tin của bài phải đáp ứng các điều kiện sau:

| Điều kiện | Hành vi bắt buộc |
|---|---|
| Chưa đăng ký thẻ | Trả `NotBound`, không dùng lại snapshot cũ |
| Có đăng ký nhưng không lấy được đích | Trả `TargetUnavailable` |
| Đích còn truy cập được, lượt xem đã đổi | Trả `ObsoleteContext` |
| Đích và lượt xem đều phù hợp | Sao chép snapshot giá trị rồi trả `Ready` |
| Bỏ đăng ký bảng thông tin | Không ảnh hưởng đến tham chiếu mạnh của bên quản lý |
| Bên quản lý bỏ quyền giữ | Không hứa GC xảy ra ngay, nhưng bộ quét không bổ sung quyền giữ |
| Kết thúc phiên chơi | Xóa đăng ký và thả các tham chiếu do fixture quản lý |

Đây là hợp đồng của ứng dụng ví dụ, không phải các trạng thái dựng sẵn của `TWeakObjectPtr`.

## 3. Tham chiếu yếu nói điều gì và không nói điều gì?

`TWeakObjectPtr<UExhibitObservedCard>` diễn đạt ý định “có thể hỏi về một thẻ hiện vật nếu nó còn truy cập được”, không phải “giữ thẻ này sống cho đến khi tôi đọc xong ở bất kỳ đâu”.

Epic phân loại `TWeakObjectPtr` là lựa chọn cho tham chiếu không sở hữu hoặc cache tới `UObject`; `TObjectPtr` có `UPROPERTY` là lựa chọn điển hình cho trường tham chiếu mạnh được GC theo dõi. Tham chiếu yếu không trở thành tham chiếu mạnh chỉ vì được đánh dấu `UPROPERTY`. [Object Pointers](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6)

### 3.1. Dùng kiểu đích cụ thể

Fixture dùng:

```cpp
TWeakObjectPtr<UExhibitObservedCard> Target;
```

Không dùng `TWeakObjectPtr<UObject>` rồi ép kiểu ở mọi lần đọc. Bộ quét chỉ làm việc với thẻ hiện vật; thể hiện ràng buộc đó trong kiểu giúp chữ ký hàm dễ đọc và giảm nhánh xử lý sai loại.

Tham chiếu yếu này là một thành viên của lớp C++ thông thường `FExhibitWeakScanner`. Lớp không cần biến thành `UObject` chỉ để sử dụng weak pointer.

### 3.2. Resolve tại điểm dùng

Mẫu đọc chính của bài là:

```cpp
UExhibitObservedCard* Resolved = Target.Get();
if (Resolved == nullptr)
{
    return EExhibitReadResult::TargetUnavailable;
}
```

`Get()` không phải thao tác tải asset, tạo đối tượng mới hoặc bảo đảm vòng đời cho một công việc bất đồng bộ. Sau phép lấy đích, fixture chỉ gọi một hàm đọc thuần đồng bộ, sao chép dữ liệu rồi kết thúc. Danh mục API của Epic mô tả `Get()` mặc định không lấy đối tượng theo chế độ “kể cả pending kill”, và có `Reset()` để đưa weak pointer về trạng thái rỗng. [TWeakObjectPtr API](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Core/UObject/TWeakObjectPtr?application_version=5.5)

Không lấy `Resolved` để giữ qua frame, đưa vào timer, capture vào tác vụ nền hay lưu thành thành viên raw pointer. Mọi lần sử dụng về sau phải quay lại hợp đồng quan sát và kiểm tra phù hợp cho lần đó.

### 3.3. IsValid dùng cho câu hỏi nào?

Trong bài, `IsValid()` chỉ được dùng cho cột chẩn đoán `weak=0/1`. Đường đọc dữ liệu dùng `Get()` một lần rồi kiểm tra rỗng, tránh viết một chuỗi resolve lặp lại để lấy từng trường.

Trang API `IsValid` cảnh báo về phép kiểm tra trên luồng khác trong giai đoạn đánh dấu GC; tùy chọn kiểm tra threadsafe không phải lời cho phép gọi tùy ý vào đối tượng. Fixture không dùng các overload nâng cao và giới hạn toàn bộ thao tác quan sát ở game thread. [TWeakObjectPtr::IsValid](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Core/TWeakObjectPtr/IsValid)

Hai kiểm tra `IsValid()` ở hai thời điểm khác nhau không tạo thành một giao dịch. Cũng không được kiểm tra một lần ở game thread rồi suy ra raw pointer an toàn trong một tác vụ nền chạy sau đó.

### 3.4. Bảng quyết định loại tham chiếu

| Nhu cầu trong triển lãm | Lựa chọn thiết kế |
|---|---|
| Bên quản lý phải giữ thẻ đang mở | Trường `UPROPERTY(Transient) TObjectPtr<UExhibitObservedCard>` |
| Bộ quét chỉ quan sát thẻ được giao | `TWeakObjectPtr<UExhibitObservedCard>` |
| Đọc trường trong một đoạn đồng bộ ngắn | Raw pointer cục bộ lấy từ `Get()` sau khi kiểm tra |
| Kết quả gửi sang lớp trình bày | Snapshot chứa giá trị, không chứa `UObject*` |
| Tham chiếu asset để nạp theo đường dẫn | Xem xét `TSoftObjectPtr`, không thay bằng weak pointer runtime của bài |
| Tác vụ bắt buộc giữ một `UObject` sống | Thiết kế quyền giữ rõ ràng, không giả vờ weak pointer đã đáp ứng yêu cầu đó |

Dòng cuối là ngoại lệ quan trọng: dùng weak pointer ở mọi nơi cũng sai nếu không còn thành phần nào nhận trách nhiệm giữ dữ liệu cần thiết. Việc chọn con trỏ là kết quả của hợp đồng vòng đời, không phải quy tắc “yếu luôn tốt hơn mạnh”.

## 4. Hai trục: trạng thái đối tượng và trạng thái lượt xem

Fixture dùng một số `Context` tăng khi người xem chuyển nội dung. Bộ quét nhớ `CapturedContext` tại lúc đăng ký.

- **Object validity:** `Target.Get()` có trả về đối tượng để đọc theo hợp đồng hiện tại không?
- **Logical context:** `CapturedContext` có bằng `CurrentContext` mà bên quản lý đang công nhận không?

Đặt “ngữ cảnh lỗi thời” và trạng thái stale của weak pointer vào hai khái niệm riêng. `ObsoleteContext` trong bài là nhãn ứng dụng tự đặt; không phải kết quả của API `IsStale()` và không có nghĩa bộ nhớ của đối tượng đã bị thu hồi.

### Ma trận đọc

| Đã đăng ký? | Resolve được đích? | Context khớp? | Kết quả |
|---|---|---|---|
| Không | Không cần resolve | Không cần xét | `NotBound` |
| Có | Không | Không cần xét | `TargetUnavailable` |
| Có | Có | Không | `ObsoleteContext` |
| Có | Có | Có | `Ready` |

Thứ tự trên là lựa chọn phân loại của fixture. Nếu cả đích không còn lấy được và context đã đổi, nó ưu tiên trả `TargetUnavailable`. Đừng suy ra rằng ngữ cảnh vẫn đúng chỉ vì hàm chưa đi tới nhánh so sánh context.

### Luồng xử lý

```mermaid
flowchart TD
    A["Yêu cầu đọc trên game thread"] --> B["Xóa snapshot đầu ra"]
    B --> C{"Đã đăng ký?"}
    C -- "Không" --> D["NotBound"]
    C -- "Có" --> E["Resolve Target.Get một lần"]
    E --> F{"Đích khác null?"}
    F -- "Không" --> G["TargetUnavailable"]
    F -- "Có" --> H{"CapturedContext bằng CurrentContext?"}
    H -- "Không" --> I["ObsoleteContext"]
    H -- "Có" --> J["Đọc các trường giá trị ngay"]
    J --> K["Sao chép snapshot"]
    K --> L["Ready"]
    D --> M["Không dùng nội dung đầu ra cũ"]
    G --> M
    I --> M
    L --> N["Hiển thị snapshot giá trị"]
```

Luồng cố ý không có “đợi GC xong” hoặc “tự tạo lại thẻ nếu null”. Bộ quét không được lén thay vai trò của bên quản lý.

## 5. Sản phẩm mẫu: bộ quét nhãn trong triển lãm ảo

### 5.1. Phân chia trách nhiệm

Ca đầu-cuối nhận dữ liệu `GLASS`/`CERAMIC`, thao tác đăng ký và thay context; đầu ra là enum phân loại cùng snapshot chỉ được tiêu thụ khi `Ready`. Bộ sản phẩm gồm cặp source đầy đủ ở mục 5.3–5.4, quy trình tích hợp ở mục 5.2 và phiếu bằng chứng ở mục 6.4. Đây là bộ mã và đặc tả để người học tự chạy, không phải bản build hay log đã được xác nhận. Năm lý do thiết kế và ngoại lệ phải đổi hợp đồng được phân tích riêng ở mục 7.

Sản phẩm thử gồm ba thành phần:

1. `UExhibitObservedCard` lưu mã, chú thích và revision nội dung.
2. `FExhibitWeakScanner` lưu một weak pointer cùng context được chụp lúc đăng ký.
3. `AExhibitWeakObserverDemo` giữ thẻ bằng các trường mạnh có phản chiếu, phát sinh các bước thử và in kết quả.

`RetainedCard` là quyền giữ có chủ đích dành riêng cho nhánh thử: sau khi chuyển sang CERAMIC, thẻ GLASS vẫn tồn tại để chứng minh **đối tượng hợp lệ không đồng nghĩa ngữ cảnh hợp lệ**. Đây không phải một cache sản xuất tăng vô hạn.

Quan hệ cần thấy:

```text
Level / World đang giữ Actor thử nghiệm
    |
    +-- Actor.ActiveCard       -- tham chiếu mạnh có phản chiếu --> thẻ hiện tại
    |
    +-- Actor.RetainedCard     -- tham chiếu mạnh có phản chiếu --> thẻ cũ được giữ có chủ đích
    |
    +-- Actor.Scanner.Target  -- tham chiếu yếu ----------------> thẻ đang được quan sát

Scanner không tạo đường giữ thẻ.
Snapshot chỉ chứa FName, FString và int32.
```

`Outer=this` ở `NewObject` không thay thế cho các trường giữ thẻ được trình bày trong sơ đồ. Bài chỉ dựa vào `ActiveCard` và `RetainedCard` để thể hiện quyền giữ. Theo mô tả GC của Epic, đồ thị tham chiếu được theo dõi mới là cơ sở xác định khả năng tiếp cận; việc bỏ một liên kết không phải cam kết đối tượng biến mất ngay tại dòng lệnh đó. [Unreal Object Handling](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-object-handling-in-unreal-engine?application_version=5.6)

### 5.2. Chuẩn bị project thử nghiệm

Trong một **project thử**, không phải nhánh phát hành:

1. Dùng game module C++ đã có dependency `Core`, `CoreUObject`, `Engine`.
2. Tạo hai file `ExhibitWeakObserverDemo.h` và `ExhibitWeakObserverDemo.cpp` trong cùng module.
3. Giữ `ExhibitWeakObserverDemo.generated.h` là include cuối cùng của header.
4. Các lớp ví dụ không có export macro vì toàn bộ khai báo và sử dụng nằm trong cùng module. Nếu tách sang module khác, thêm API macro đúng tên module và rà soát dependency tương ứng.
5. Sau khi tự build thành công, thêm một instance Actor `ExhibitWeakObserverDemo` vào map thử. Actor chỉ phát log, không cần mesh, widget hoặc Tick.
6. Chạy PIE để gọi kịch bản từ `BeginPlay`. Hai hàm BlueprintCallable còn lại dành cho thao tác giải phóng và quan sát sau đó.

Nếu project chưa nhận lớp mới hoặc báo lỗi UHT, dừng ở bước build và sửa tích hợp theo phiên bản project. Không dùng các dòng log kỳ vọng phía dưới làm bằng chứng rằng build đã thành công.

### 5.3. Header đầy đủ

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "UObject/Object.h"
#include "UObject/ObjectPtr.h"
#include "UObject/WeakObjectPtrTemplates.h"
#include "ExhibitWeakObserverDemo.generated.h"

struct FExhibitCardSnapshot
{
    FName ExhibitCode = NAME_None;
    FString Caption;
    int32 ContentRevision = 0;
};

UCLASS()
class UExhibitObservedCard final : public UObject
{
    GENERATED_BODY()

public:
    void Initialize(FName InCode, const FString& InCaption);
    void ReviseCaption(const FString& InCaption);
    FExhibitCardSnapshot ReadSnapshot() const;

private:
    UPROPERTY(Transient)
    FName ExhibitCode = NAME_None;

    UPROPERTY(Transient)
    FString Caption;

    UPROPERTY(Transient)
    int32 ContentRevision = 0;
};

enum class EExhibitReadResult : uint8
{
    NotBound,
    TargetUnavailable,
    ObsoleteContext,
    Ready
};

class FExhibitWeakScanner final
{
public:
    void Bind(UExhibitObservedCard* InTarget, uint64 InContext);
    void Reset();

    EExhibitReadResult TryRead(
        uint64 CurrentContext,
        FExhibitCardSnapshot& OutSnapshot) const;

    bool IsTargetValidNow() const;

private:
    TWeakObjectPtr<UExhibitObservedCard> Target;
    uint64 CapturedContext = 0;
    bool bHasBinding = false;
};

UCLASS()
class AExhibitWeakObserverDemo final : public AActor
{
    GENERATED_BODY()

public:
    AExhibitWeakObserverDemo();

    UFUNCTION(BlueprintCallable, Category = "Weak Observer Lab")
    void RunDeterministicScenario();

    UFUNCTION(BlueprintCallable, Category = "Weak Observer Lab")
    void ReleaseOwnedCards();

    UFUNCTION(BlueprintCallable, Category = "Weak Observer Lab")
    void ProbeReleasedCards();

protected:
    virtual void BeginPlay() override;

    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    void ClearScenario();
    void EmitProbe(const TCHAR* Stage) const;

    UPROPERTY(Transient)
    TObjectPtr<UExhibitObservedCard> ActiveCard = nullptr;

    UPROPERTY(Transient)
    TObjectPtr<UExhibitObservedCard> RetainedCard = nullptr;

    FExhibitWeakScanner Scanner;
    uint64 Context = 0;
    bool bMayRelease = false;
    bool bReleaseProbeArmed = false;
};
```

Các struct, enum và lớp quét không dùng `USTRUCT` hoặc `UENUM` vì không truyền qua API phản chiếu. Những hàm BlueprintCallable của Actor đều không nhận hoặc trả các kiểu C++ thuần đó.

### 5.4. Implementation đầy đủ

```cpp
#include "ExhibitWeakObserverDemo.h"

#include "UObject/UObjectGlobals.h"

namespace
{
    const TCHAR* ResultText(EExhibitReadResult Result)
    {
        switch (Result)
        {
        case EExhibitReadResult::NotBound:
            return TEXT("NotBound");
        case EExhibitReadResult::TargetUnavailable:
            return TEXT("TargetUnavailable");
        case EExhibitReadResult::ObsoleteContext:
            return TEXT("ObsoleteContext");
        case EExhibitReadResult::Ready:
            return TEXT("Ready");
        default:
            return TEXT("Unknown");
        }
    }
}

void UExhibitObservedCard::Initialize(
    FName InCode,
    const FString& InCaption)
{
    check(IsInGameThread());

    ExhibitCode = InCode;
    Caption = InCaption;
    ContentRevision = 1;
}

void UExhibitObservedCard::ReviseCaption(const FString& InCaption)
{
    check(IsInGameThread());

    Caption = InCaption;
    ++ContentRevision;
}

FExhibitCardSnapshot UExhibitObservedCard::ReadSnapshot() const
{
    check(IsInGameThread());

    FExhibitCardSnapshot Snapshot;
    Snapshot.ExhibitCode = ExhibitCode;
    Snapshot.Caption = Caption;
    Snapshot.ContentRevision = ContentRevision;
    return Snapshot;
}

void FExhibitWeakScanner::Bind(
    UExhibitObservedCard* InTarget,
    uint64 InContext)
{
    check(IsInGameThread());

    Target = InTarget;
    CapturedContext = InContext;
    bHasBinding = true;
}

void FExhibitWeakScanner::Reset()
{
    check(IsInGameThread());

    Target.Reset();
    CapturedContext = 0;
    bHasBinding = false;
}

EExhibitReadResult FExhibitWeakScanner::TryRead(
    uint64 CurrentContext,
    FExhibitCardSnapshot& OutSnapshot) const
{
    check(IsInGameThread());

    OutSnapshot = FExhibitCardSnapshot{};

    if (!bHasBinding)
    {
        return EExhibitReadResult::NotBound;
    }

    UExhibitObservedCard* Resolved = Target.Get();
    if (Resolved == nullptr)
    {
        return EExhibitReadResult::TargetUnavailable;
    }

    if (CapturedContext != CurrentContext)
    {
        return EExhibitReadResult::ObsoleteContext;
    }

    OutSnapshot = Resolved->ReadSnapshot();
    return EExhibitReadResult::Ready;
}

bool FExhibitWeakScanner::IsTargetValidNow() const
{
    check(IsInGameThread());

    return Target.IsValid();
}

AExhibitWeakObserverDemo::AExhibitWeakObserverDemo()
{
    PrimaryActorTick.bCanEverTick = false;
}

void AExhibitWeakObserverDemo::BeginPlay()
{
    Super::BeginPlay();

    RunDeterministicScenario();
}

void AExhibitWeakObserverDemo::ClearScenario()
{
    check(IsInGameThread());

    Scanner.Reset();
    ActiveCard = nullptr;
    RetainedCard = nullptr;
    Context = 0;
    bMayRelease = false;
    bReleaseProbeArmed = false;
}

void AExhibitWeakObserverDemo::EmitProbe(const TCHAR* Stage) const
{
    check(IsInGameThread());

    FExhibitCardSnapshot Snapshot;
    const EExhibitReadResult Result =
        Scanner.TryRead(Context, Snapshot);

    const bool bWeakValid = Scanner.IsTargetValidNow();

    const FString CodeText =
        Result == EExhibitReadResult::Ready
            ? Snapshot.ExhibitCode.ToString()
            : FString(TEXT("<none>"));

    const FString CaptionText =
        Result == EExhibitReadResult::Ready
            ? Snapshot.Caption
            : FString(TEXT("<none>"));

    UE_LOG(
        LogTemp,
        Display,
        TEXT("[WeakExhibit] stage=%s ctx=%llu weak=%d result=%s code=%s rev=%d caption=%s"),
        Stage,
        static_cast<unsigned long long>(Context),
        bWeakValid ? 1 : 0,
        ResultText(Result),
        *CodeText,
        Snapshot.ContentRevision,
        *CaptionText);
}

void AExhibitWeakObserverDemo::RunDeterministicScenario()
{
    check(IsInGameThread());

    ClearScenario();
    EmitProbe(TEXT("S0_unbound"));

    ActiveCard = NewObject<UExhibitObservedCard>(this);
    ActiveCard->Initialize(
        FName(TEXT("GLASS")),
        TEXT("Glass study"));
    Context = 1;
    Scanner.Bind(ActiveCard.Get(), Context);
    EmitProbe(TEXT("S1_glass"));

    ActiveCard->ReviseCaption(TEXT("Glass study revised"));
    EmitProbe(TEXT("S2_revision"));

    RetainedCard = ActiveCard;
    ActiveCard = NewObject<UExhibitObservedCard>(this);
    ActiveCard->Initialize(
        FName(TEXT("CERAMIC")),
        TEXT("Ceramic study"));
    ++Context;

    EmitProbe(TEXT("S3_old_binding"));

    Scanner.Bind(ActiveCard.Get(), Context);
    EmitProbe(TEXT("S4_new_binding"));

    Scanner.Reset();
    EmitProbe(TEXT("S5_reset"));

    Scanner.Bind(nullptr, Context);
    EmitProbe(TEXT("S6_null_binding"));

    Scanner.Bind(ActiveCard.Get(), Context);
    EmitProbe(TEXT("S7_rebound"));

    bMayRelease = true;
}

void AExhibitWeakObserverDemo::ReleaseOwnedCards()
{
    check(IsInGameThread());

    if (!bMayRelease)
    {
        UE_LOG(
            LogTemp,
            Warning,
            TEXT("[WeakExhibit] release skipped: run scenario first"));
        return;
    }

    ++Context;
    ActiveCard = nullptr;
    RetainedCard = nullptr;
    bMayRelease = false;
    bReleaseProbeArmed = true;

    EmitProbe(TEXT("R0_after_release"));
}

void AExhibitWeakObserverDemo::ProbeReleasedCards()
{
    check(IsInGameThread());

    if (!bReleaseProbeArmed)
    {
        UE_LOG(
            LogTemp,
            Warning,
            TEXT("[WeakExhibit] probe skipped: release owned cards first"));
        return;
    }

    EmitProbe(TEXT("R1_later_probe"));
}

void AExhibitWeakObserverDemo::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    ClearScenario();

    Super::EndPlay(EndPlayReason);
}
```

Đường tạo `NewObject<T>(Outer)` và header `UObject/UObjectGlobals.h` tương ứng được mô tả trong API chính thức; đây là tạo đối tượng runtime, không phải tạo subobject trong constructor Actor. [NewObject](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/UObject/NewObject/1?application_version=5.5)

### 5.5. Đọc kỹ các ràng buộc của mã

- `check(IsInGameThread())` phát hiện vi phạm hợp đồng trong cấu hình có check; nó không chuyển tác vụ sang game thread và không phải khóa đồng bộ. Các caller vẫn phải được thiết kế chạy đúng luồng cả khi check bị tắt.
- `TryRead` không gọi delegate, Blueprint event, latent action, thao tác chờ hay công việc có thể tái nhập để thay ngữ cảnh giữa kiểm tra và đọc.
- `ReadSnapshot` chỉ sao chép ba trường giá trị. Sau khi trả về, lớp trình bày không giữ một con trỏ tới thẻ.
- `Bind(nullptr, Context)` là đầu vào có chủ ý cho fixture nhằm thử nhánh không có đích. Nó không mô phỏng đầy đủ quá trình GC.
- `bHasBinding` tách “chưa đăng ký” khỏi “đã đăng ký một mục tiêu không sẵn có”. Đây là metadata ứng dụng, không phải thêm quyền sở hữu.
- `Context` được reset trong lần chạy mới vì fixture xóa mọi đăng ký cũ và không có callback thật. Trong sản phẩm còn callback của phiên trước, không tái sử dụng token theo cách này; dùng định danh phiên kèm bộ đếm hoặc một token duy nhất có chính sách hết hạn.
- `RetainedCard` được giải phóng cùng `ActiveCard` khi thử nhánh bỏ quyền giữ. Nếu chỉ xóa một trường và trường kia vẫn trỏ cùng đối tượng, chưa thể kết luận thẻ không còn liên kết mạnh.
- Không có `delete`, `AddToRoot`, thao tác cưỡng bức vòng đời, đọc vùng nhớ hết hạn hoặc overload cho phép đọc đối tượng unreachable trong ví dụ.

## 6. Chạy kịch bản và đối chiếu bằng chứng

### 6.1. Phần xác định: S0 đến S7

Đây là **dấu vết kỳ vọng suy ra từ mã**, không phải log thu được từ một lần chạy đã được xác nhận.

Sau khi tự build và mở PIE, lọc Output Log bằng `[WeakExhibit]`. Bỏ qua tiền tố timestamp, category hoặc tên process của engine khi so sánh.

```text
[WeakExhibit] stage=S0_unbound ctx=0 weak=0 result=NotBound code=<none> rev=0 caption=<none>
[WeakExhibit] stage=S1_glass ctx=1 weak=1 result=Ready code=GLASS rev=1 caption=Glass study
[WeakExhibit] stage=S2_revision ctx=1 weak=1 result=Ready code=GLASS rev=2 caption=Glass study revised
[WeakExhibit] stage=S3_old_binding ctx=2 weak=1 result=ObsoleteContext code=<none> rev=0 caption=<none>
[WeakExhibit] stage=S4_new_binding ctx=2 weak=1 result=Ready code=CERAMIC rev=1 caption=Ceramic study
[WeakExhibit] stage=S5_reset ctx=2 weak=0 result=NotBound code=<none> rev=0 caption=<none>
[WeakExhibit] stage=S6_null_binding ctx=2 weak=0 result=TargetUnavailable code=<none> rev=0 caption=<none>
[WeakExhibit] stage=S7_rebound ctx=2 weak=1 result=Ready code=CERAMIC rev=1 caption=Ceramic study
```

Giải thích từng điểm cần kiểm:

| Bước | Điều vừa thay đổi | Ý nghĩa cần chứng minh |
|---|---|---|
| S0 | Bộ quét chưa nhận đích | Không đọc snapshot cũ khi chưa có đăng ký |
| S1 | Chủ giữ GLASS, bộ quét quan sát GLASS | Đường đọc thành công không yêu cầu bộ quét sở hữu thẻ |
| S2 | Cùng đối tượng, chú thích đổi | Weak pointer không phải bản sao đóng băng của dữ liệu |
| S3 | Chủ giữ thêm GLASS cũ, mở CERAMIC, context tăng | Weak còn hợp lệ nhưng kết quả phải bị loại vì ngữ cảnh |
| S4 | Bộ quét đăng ký CERAMIC với context mới | Bảng thông tin chuyển đúng nội dung |
| S5 | Chỉ reset bộ quét | Chủ vẫn có thể giữ thẻ; reset quan sát không có nghĩa xóa thẻ |
| S6 | Có đăng ký nhưng đích truyền vào rỗng | Nhánh không có đích được thử một cách xác định, không đợi GC |
| S7 | Đăng ký lại đích hiện tại | Đối tượng vẫn có thể được đọc khi chủ còn giữ và context khớp |

S3 là ca phân biệt quan trọng nhất. Nếu ở đây giao diện vẫn hiển thị GLASS, vấn đề là thiếu chính sách context, không phải GC chạy quá chậm.

S2 cũng là ca độc lập: scanner lưu nhận dạng đối tượng chứ không lưu bản caption cũ. Nếu công việc của bạn đòi đúng revision đã yêu cầu, cần thêm revision mong đợi và kiểm tra riêng, không sửa ý nghĩa của `IsValid`.

### 6.2. Phần quan sát: bỏ các tham chiếu mạnh

Để gọi hai hàm thử sau khi PIE đã chạy, có thể dùng Level Blueprint trong map thử:

1. Tạo reference tới instance `ExhibitWeakObserverDemo` trong level.
2. Gắn một phím thử vào lời gọi `ReleaseOwnedCards`.
3. Gắn một phím khác vào `ProbeReleasedCards`.
4. Đảm bảo input của Level Blueprint được cấu hình đúng trong project thử; nếu phím không gọi hàm, đó là lỗi kích hoạt fixture, chưa phải bằng chứng về weak pointer.
5. Gọi giải phóng một lần rồi chủ động gọi probe ở những thời điểm khác nhau.

Không cần thêm Tick chỉ để gọi probe liên tục. Không dùng một khoảng chờ cố định làm điều kiện nghiệm thu GC.

Sau `ReleaseOwnedCards`, context là 3; scanner vẫn lưu binding tới CERAMIC với context 2. Có hai nhóm kết quả hợp lệ cho mỗi lần probe:

```text
[WeakExhibit] stage=R0_after_release ctx=3 weak=1 result=ObsoleteContext code=<none> rev=0 caption=<none>
```

hoặc:

```text
[WeakExhibit] stage=R0_after_release ctx=3 weak=0 result=TargetUnavailable code=<none> rev=0 caption=<none>
```

Tương tự, `R1_later_probe` có thể thấy đích còn lấy được hoặc không còn lấy được. Không yêu cầu phải có dòng `weak=1` trước rồi mới có `weak=0`; lần quan sát đầu tiên của bạn có thể đã rơi vào nhánh không còn đích.

**Không có thời hạn thu hồi được cam kết.** Nếu probe vẫn trả `ObsoleteContext`, kết luận duy nhất ở lớp đọc là đối tượng còn resolve được nhưng binding đã lỗi thời. Nếu trả `TargetUnavailable`, kết luận là lần đọc này không có đích dùng được. Cả hai đều phải không xuất dữ liệu hiện vật.

Không kết luận “không có tham chiếu mạnh nào trong toàn engine” chỉ từ hai trường của fixture đã rỗng. Khi tích hợp vào project thật, code khác, editor, công cụ chẩn đoán hoặc cấu hình vòng đời có thể thay đổi đường giữ. Tách việc kiểm tra đồ thị tham chiếu khỏi việc kiểm tra logic bảng thông tin.

### 6.3. Bằng chứng nào chưa được tạo?

Mã này không tự tạo ra:

- Báo cáo thời gian hoặc tần suất GC.
- Chứng minh vắng mọi đường giữ bên ngoài fixture.
- Chứng minh không có leak trên một map lớn.
- Chứng minh an toàn khi truy cập UObject từ background thread.
- Chứng minh actor đang được gameplay cho phép sử dụng chỉ vì một weak pointer còn resolve.
- Chứng minh một bản build đóng gói có hành vi giống mọi môi trường PIE.

Muốn ghi nhận kết quả thực tế, lưu phiên bản engine, cấu hình build, bước kích hoạt, log thực nhận và khác biệt so với kỳ vọng. Chỉ sau khi tự chạy mới đổi nhãn `NOT_RUN` trong báo cáo thực hành của bạn; không sửa sự thật của bằng chứng bằng cách chép log kỳ vọng sang mục log thực tế.

### 6.4. Phiếu nghiệm thu tách kỳ vọng khỏi quan sát

Phiếu dưới đây là **mẫu chưa chạy**, gắn với đúng cặp source của mục 5. Điền phiên bản engine đầy đủ, target/configuration, tên map và instance Actor trước khi đối chiếu. Không đánh PASS cho một cổng chỉ vì cột kỳ vọng đã có dữ liệu.

| Cổng | Đầu vào / thao tác | Tiêu chí kỳ vọng | Bằng chứng hiện có |
|---|---|---|---|
| Tích hợp | Đặt đúng hai file, dependency và generated include; build project thử | UHT và compiler chấp nhận lớp trong môi trường đã ghi | NOT_RUN |
| Khởi tạo và cập nhật | Chạy S0–S2 từ một scenario mới | S0 rỗng; S1 GLASS revision 1; S2 cùng thẻ revision 2, caption mới | NOT_RUN |
| Tách validity khỏi context | Chuyển tới S3 khi RetainedCard còn giữ GLASS | weak=1 nhưng ObsoleteContext; không xuất code/caption cũ, revision đầu ra 0 | NOT_RUN |
| Đăng ký và nhánh đích rỗng | Đối chiếu S4–S7 theo đúng thứ tự | Ready CERAMIC; NotBound; TargetUnavailable; Ready CERAMIC | NOT_RUN |
| Bỏ quyền giữ | Gọi ReleaseOwnedCards rồi probe chủ động | Context 3; không xuất snapshot; chấp nhận một trong hai nhánh hợp lệ của mục 6.2 | NOT_RUN |
| Teardown và chạy lại | Kết thúc PIE; bắt đầu phiên mới với fixture mới | Không còn đăng ký do fixture cũ quản lý; trace mới không được trộn vào trace cũ | NOT_RUN |

**Cổng dừng:** nếu build/UHT chưa đạt, lưu lỗi đầu tiên và giữ mọi cổng runtime ở `NOT_RUN`. Nếu phím thử không gọi được hàm, sửa đường kích hoạt rồi mới phân tích log; không đổi kết quả kỳ vọng để khớp một probe chưa chạy. Nếu S3 vẫn xuất GLASS hoặc nhánh lỗi vẫn còn caption, dừng nghiệm thu logic và kiểm tra thứ tự context/reset output.

Nhánh R0/R1 không có tiêu chí “sau N giây phải null”. Trạng thái weak ở các probe đó chỉ là quan sát tại thời điểm ghi; tiêu chí quyết định của lớp trình bày vẫn là không dùng snapshot lỗi thời. Đặc biệt, S6 dùng đầu vào null có chủ đích: nó kiểm tra nhánh đọc thiếu đích nhưng không chứng minh đã tái hiện vòng đời GC. Khi báo cáo, lưu log thực nhận và chênh lệch cạnh phiếu này, không chép khối log kỳ vọng vào cột bằng chứng.

## 7. Vì sao chọn thiết kế này?

### Lựa chọn 1: chủ giữ mạnh, bộ quét giữ yếu

`ActiveCard` thể hiện trách nhiệm dữ liệu đang mở. `Scanner.Target` thể hiện một đăng ký có thể mất hiệu lực. Việc thay bảng thông tin không làm thay đổi nơi quyết định vòng đời thẻ.

Nếu scanner cũng giữ mạnh chỉ để tránh xử lý null, người viết đã chuyển một quyết định sản phẩm sang cơ chế giữ bộ nhớ. Thẻ cũ có thể tồn tại lâu hơn dự kiến và lỗi hiển thị context vẫn chưa được giải quyết.

### Lựa chọn 2: một Get cho một lần đọc

Fixture lấy đích một lần, xét nhánh lỗi rồi đọc dữ liệu ngay. Mã không dựa vào việc gọi `Get()` ở lúc đăng ký và giữ kết quả raw cho mọi lần cập nhật.

Không biến lựa chọn này thành lời hứa hiệu năng định lượng. Nó làm đường điều khiển và phạm vi sử dụng rõ hơn; số lần resolve hoặc chi phí thực tế phải được đo trong workload tương ứng nếu đó là nút thắt.

### Lựa chọn 3: context là dữ liệu ứng dụng

Weak pointer theo dõi đích; số context theo dõi ý nghĩa của công việc. Hai thông tin có vòng đời khác nhau nên được biểu diễn riêng.

Trong fixture, mỗi lần mở nội dung khác tăng context. Trong sản phẩm, có thể cần định danh người chơi, world, màn hình và request tùy phạm vi. Không lấy địa chỉ bộ nhớ, tên object tự sinh hoặc số frame làm token đúng cho mọi trường hợp.

### Lựa chọn 4: trả snapshot giá trị

Bảng trình bày nhận các giá trị cần hiển thị thay vì được trao con trỏ UObject. Điều này thu hẹp khoảng mà caller phải quan tâm tới khả năng truy cập đối tượng.

Snapshot là dữ liệu tại lúc đọc, không phải bằng chứng nó vẫn còn mới sau một công việc dài. Nếu xử lý lâu, giữ thêm context/revision theo yêu cầu rồi xác nhận lại trước khi áp dụng kết quả.

### Lựa chọn 5: thử lỗi logic riêng với quan sát GC

S3 luôn có đối tượng cũ được giữ rõ ràng; S6 luôn có đích rỗng do đầu vào. Hai ca cho tín hiệu chẩn đoán rõ mà không phụ thuộc vào thời điểm engine thu hồi một đối tượng.

Phần R0/R1 chỉ quan sát vòng đời. Tách phần xác định khỏi phần phụ thuộc thời điểm giúp tránh bài kiểm thử chập chờn, chẳng hạn “sau một giây chắc chắn phải null”.

### Ngoại lệ phải thảo luận

Nếu yêu cầu thực là “tạo bản xuất chú thích và phải hoàn tất dù người dùng chuyển hiện vật”, có hai hướng hợp lệ hơn việc bỏ kiểm tra:

- Sao chép dữ liệu đủ dùng khi bắt đầu, xử lý snapshot độc lập rồi ghi kết quả vào đích có hợp đồng riêng.
- Giao quyền giữ có giới hạn cho một thành phần phù hợp và xác định rõ khi nào giải phóng.

Không tự thêm một tham chiếu mạnh tạm ở mọi callback để che việc chưa quyết định lifetime. Và dù có quyền giữ, kết quả vẫn có thể không còn phù hợp với màn hình hiện tại.

## 8. Ranh giới game thread, callback và teardown

### 8.1. Get không phải chuyển quyền giữ

Sau `Get()`, `Resolved` chỉ là con trỏ cục bộ. Bài dựa vào đoạn xử lý game-thread ngắn, không nhường điều khiển, không tự kích hoạt GC và không gọi callback tùy biến giữa kiểm tra với đọc.

Nếu refactor `ReadSnapshot` thành hàm gọi Blueprint event hoặc phát delegate, phải đánh giá lại giả định tái nhập. Ví dụ, listener có thể chuyển màn hình ngay trong khi bạn đang xử lý. Giải pháp là giữ ranh giới đọc giá trị đơn giản hoặc xác nhận lại trạng thái sau điểm có thể thay đổi ngữ cảnh.

### 8.2. Tác vụ nền nên nhận dữ liệu, không nhận quyền suy đoán

Một hướng xử lý bất đồng bộ cho bài toán định dạng nhãn có thể chia như sau:

```text
Game thread:
    resolve thẻ
    kiểm tra context
    sao chép caption + code + content revision + request token

Tác vụ xử lý:
    chỉ định dạng các giá trị đã sao chép
    không đọc hoặc gọi phương thức UObject

Game thread khi áp dụng kết quả:
    kiểm tra token còn thuộc phiên và lượt xem hiện tại
    nếu cần đối tượng, resolve weak reference lại ngay tại đây
    nếu yêu cầu đúng phiên bản nội dung, so revision
    loại kết quả lỗi thời thay vì cập nhật bảng cũ
```

Đây là mô hình thiết kế, không phải mã đa luồng đã triển khai. Một weak pointer được capture không tự khiến các trường của UObject trở nên thread-safe. Một snapshot cũng không tự làm cho container dùng chung trở nên thread-safe; việc chuyển giao dữ liệu vẫn cần cơ chế phù hợp với hệ thống tác vụ của project.

### 8.3. Weak pointer không hủy đăng ký bên ngoài

Reset một weak pointer trong scanner không có nghĩa mọi timer, delegate hay yêu cầu nền trong hệ thống khác đã bị hủy. Nếu có các đăng ký đó, người tạo chúng phải giữ handle, gỡ đăng ký hoặc hủy công việc theo hợp đồng riêng.

Fixture không dùng timer hay delegate nên `ClearScenario` có thể dọn trạng thái nội bộ một cách ngắn gọn. Khi thêm hệ thống bên ngoài, bổ sung teardown trước khi coi mã cũ còn đủ.

### 8.4. Không trộn vòng đời Actor với tính hợp lệ nghiệp vụ

Đích của fixture là `UObject` dữ liệu, không phải Actor. Nếu đổi đích sang Actor trong game:

- Actor có thể đã rời một hoạt động hoặc bị hệ thống gameplay vô hiệu hóa trước khi tham chiếu yếu không còn lấy được.
- Điều kiện như đúng world, còn tham gia lượt chơi, chưa đóng giao diện là các điều kiện riêng của ứng dụng.
- Không dùng việc weak còn hợp lệ để bỏ qua giao thức `EndPlay` hoặc quy tắc hủy của hệ thống.

Bài không hướng dẫn đọc đối tượng đang kết thúc vòng đời bằng các đường truy cập đặc biệt. Nhánh không sẵn có phải dẫn đến ngừng đọc, không dẫn đến ép lấy đích.

## 9. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Thay scanner bằng trường mạnh để không gặp null | Bộ hiển thị nhận thêm trách nhiệm giữ thẻ dù yêu cầu chỉ là quan sát; thẻ cũ có thể tồn tại ngoài ý định | Giữ Target là weak; resolve ở mỗi lần đọc và trả TargetUnavailable khi không có đích |
| Thấy weak=1 ở S3 rồi vẫn hiển thị GLASS | Chỉ kiểm tra khả năng lấy đích, bỏ qua context; giao diện hiển thị nội dung của lượt xem cũ | So CapturedContext với CurrentContext trước ReadSnapshot; không hiển thị khi ObsoleteContext |
| Lưu raw pointer lấy ở S1 để dùng ở frame sau | Con trỏ đã rời phạm vi đồng bộ của lần resolve, không có hợp đồng lifetime cho lần sau | Lưu weak reference ở scanner; lấy lại bằng Get tại đúng điểm dùng và xử lý null |
| Đợi số frame cố định rồi assert weak phải null | Gán một thời hạn không có trong hợp đồng GC; kết quả kiểm tra chập chờn theo môi trường | Thử nhánh thiếu đích bằng null-bound riêng; chỉ ghi quan sát R0/R1, không đặt hạn thu hồi |
| Reset scanner rồi kết luận GLASS đã bị xóa | Nhầm xóa đăng ký quan sát với bỏ các cạnh mạnh; quyền giữ của Actor chưa thay đổi | Đối chiếu riêng ActiveCard và RetainedCard; chỉ mô tả Scanner.Reset là bỏ binding của scanner |
| Xóa ActiveCard nhưng quên RetainedCard | Còn một cạnh mạnh do fixture giữ, nhưng báo cáo lại quy cho weak ngăn GC | Vẽ đủ hai trường mạnh và ghi thao tác thả từng trường; không kết luận từ một property rỗng |
| TryRead thất bại nhưng caller dùng snapshot trước đó | Output không được reset hoặc caller bỏ qua enum; caption cũ tiếp tục lên bảng | Giữ reset đầu hàm; chỉ tiêu thụ snapshot của lần gọi hiện tại khi kết quả Ready |
| IsValid trước khi enqueue task đọc UObject | Dùng kết quả ở một thời điểm để bảo đảm truy cập về sau, có thể khác luồng và khác lifetime | Chụp dữ liệu trên game thread; task chỉ xử lý giá trị; bước áp dụng phải kiểm tra hợp đồng hiện tại |
| Reset Context khi callback phiên trước còn lưu hành | Token tái sử dụng có thể trùng lượt mới; kết quả cũ vượt qua so sánh đơn giản | Dùng định danh phiên kèm request token và vô hiệu phiên khi đóng; không copy chính sách reset của fixture sang hệ async |
| Cho rằng UPROPERTY biến weak thành bên giữ | Đồng nhất khả năng phản chiếu với loại tham chiếu; chức năng cần dữ liệu sống lại không có holder | Chọn kiểu theo quyền giữ: property TObjectPtr cho chủ, TWeakObjectPtr cho observer; macro không đổi bản chất weak |
| Dùng TWeakPtr cho thẻ kế thừa UObject | Trộn thư viện shared pointer native với vòng đời UObject do engine quản lý | Dùng TWeakObjectPtr cho thẻ; chỉ dùng TSharedPtr/TWeakPtr cho loại C++ phù hợp với mô hình của chúng |
| Thêm delegate vào ReadSnapshot mà không rà soát | Lời gọi lồng có thể thay context/đích, phá giả định đọc thuần đồng bộ | Giữ ReadSnapshot chỉ sao chép giá trị; nếu thêm điểm tái nhập, thiết kế và xác nhận lại trạng thái sau điểm ấy |

Để tránh nhầm dòng áp chót: thư viện `TSharedPtr/TWeakPtr` dành cho đối tượng C++ theo mô hình riêng, không phải thay thế trực tiếp cho quản lý `UObject`. [Unreal Smart Pointer Library](https://dev.epicgames.com/documentation/en-us/unreal-engine/smart-pointers-in-unreal-engine)

## 10. Bài thực hành độc lập

Mỗi bài dưới đây có dữ kiện riêng, không cần cộng dồn trạng thái của fixture hoặc của bài trước.

### Bài 1: phân loại một yêu cầu đọc

Trong một màn hình triển lãm khác, bảng sau mô tả trạng thái ngay khi gọi hàm đọc theo cùng thứ tự kiểm tra của `TryRead`:

| Ca | Có binding | Get trả đích | CapturedContext | CurrentContext |
|---|---|---|---|---|
| A | Không | Không xét | 0 | 41 |
| B | Có | Có | 41 | 42 |
| C | Có | Không | 41 | 42 |
| D | Có | Có | 42 | 42 |

Hãy ghi kết quả cho từng ca, giải thích vì sao B không được hiển thị, và vì sao C không trả `ObsoleteContext` dù hai context cũng khác nhau.

### Bài 2: chọn quyền giữ mà không đổi yêu cầu

Một phòng trưng bày ảnh có:

- `URoomSession` là UObject được một Actor sống trong level giữ.
- Phiên phòng cần giữ một `UCaptionCard` cho tới khi đóng phòng.
- Ba bảng phụ chỉ đọc thẻ khi còn sẵn có, không được kéo dài đời thẻ.
- Khi một bảng phụ đóng, phòng và hai bảng còn lại vẫn hoạt động.

Hãy chọn dạng tham chiếu ở phiên phòng và ở bảng phụ. Nêu ba thao tác teardown hoặc nhánh xử lý cần có. Không lấy giải pháp “mọi nơi giữ mạnh” hoặc “mọi nơi giữ yếu”.

### Bài 3: dữ liệu mới nhưng công việc cũ

Một tác vụ định dạng đã chụp snapshot của cùng đối tượng `TEXTILE` tại:

```text
Context = 77
ContentRevision = 3
Caption = "Pattern A"
```

Trước khi tác vụ trả về, người biên tập đổi caption thành `Pattern B`, revision thành 4, nhưng vẫn ở context 77 và vẫn giữ cùng đối tượng.

Yêu cầu sản phẩm là chỉ chấp nhận kết quả định dạng đúng phiên bản caption đang hiển thị. Weak pointer và context đều còn hợp lệ có đủ không? Nêu một hợp đồng tối thiểu cho bước áp dụng kết quả, bao gồm trường hợp không còn resolve được đối tượng.

### Bài 4: phản biện báo cáo GC

Một bạn viết báo cáo: “Tôi đã xóa trường mạnh đang thấy trong Details, đợi 60 frame và weak vẫn valid, nên TWeakObjectPtr là nguyên nhân giữ object sống.”

Hãy chỉ ra ít nhất bốn thiếu sót trong suy luận. Đề xuất một phép thử logic xác định và một nhóm bằng chứng bổ sung để điều tra quyền giữ, không dựa vào thời hạn GC tự đặt.

### Bài 5: hủy quan sát không phải hủy công việc

Một màn hình đã lên lịch một tác vụ định dạng caption. Khi màn hình đóng, code chỉ gọi `Reset()` cho weak pointer thành viên. Tác vụ đã giữ một bản copy weak pointer và một token của màn hình.

Nêu vì sao copy weak pointer không tự bị reset theo thành viên. Thiết kế chính sách khi nhận kết quả, để màn hình đã đóng không bị cập nhật, ngay cả khi đối tượng đích còn được nơi khác giữ. Không truy cập UObject từ tác vụ nền.

<details>
<summary>Đáp án gợi ý cho bài 1 và bài 2</summary>

**Bài 1**

- A: `NotBound`. Hàm dừng trước khi resolve.
- B: `ObsoleteContext`. Đối tượng tồn tại nhưng binding thuộc context 41, không được dùng cho context 42.
- C: `TargetUnavailable`. Theo chính sách ưu tiên của hàm, nhánh thiếu đích dừng trước khi so context.
- D: `Ready`. Cả hai điều kiện đọc trong hợp đồng đều đạt.

B không được hiển thị vì validity chỉ trả lời câu hỏi về đích, không xác nhận ý định của lượt xem. C có thể đồng thời có context lỗi thời, nhưng kết quả enum duy nhất phản ánh nhánh được ưu tiên. Nếu cần báo cáo cả hai trục, thiết kế một cấu trúc chẩn đoán riêng, không thay đổi ý nghĩa các enum một cách âm thầm.

**Bài 2**

Phiên phòng dùng một trường `UPROPERTY` với `TObjectPtr<UCaptionCard>` để thể hiện trách nhiệm giữ thẻ. Mỗi bảng phụ dùng `TWeakObjectPtr<UCaptionCard>` để quan sát.

Ba hành vi cần có:

1. Mỗi lần đọc trên game thread, resolve lại, xử lý không có đích và chỉ dùng trong phạm vi đồng bộ.
2. Khi bảng phụ đóng, bỏ binding của bảng đó, tăng hoặc vô hiệu token ngữ cảnh và gỡ các đăng ký bên ngoài nếu có.
3. Khi phòng đóng, phiên phòng thả trường mạnh theo hợp đồng; các bảng phụ còn tồn tại phải chấp nhận lần đọc sau không có đích hoặc context không còn phù hợp.

Đóng một bảng phụ không được xóa thẻ của cả phòng. Thả tham chiếu mạnh của phòng cũng không được mô tả là gọi hủy thẻ tức thì.

</details>

<details>
<summary>Đáp án gợi ý cho bài 3, bài 4 và bài 5</summary>

**Bài 3**

Chưa đủ. Cùng đối tượng và cùng lượt xem không đảm bảo cùng phiên bản nội dung. Kết quả cần mang token context 77 và revision nguồn 3.

Ở game thread khi áp dụng:

1. Kiểm tra phiên/màn hình vẫn nhận kết quả.
2. Kiểm tra context của kết quả còn khớp.
3. Resolve weak pointer lại nếu cần đọc trạng thái thẻ hiện tại; không có đích thì loại kết quả.
4. Đọc revision hiện tại trong cùng hợp đồng đồng bộ và chỉ chấp nhận khi bằng revision nguồn.
5. Trong ca đã cho, revision 4 khác 3 nên loại kết quả cũ hoặc lập yêu cầu mới theo chính sách sản phẩm.

Không cần giả vờ weak pointer hỏng để loại một kết quả cũ. Đó là kiểm tra chất lượng dữ liệu theo revision.

**Bài 4**

Các thiếu sót có thể gồm:

- Không chứng minh đã xóa mọi đường giữ, chỉ xóa một trường nhìn thấy.
- Không ghi rõ phiên bản engine, chế độ PIE hay bối cảnh khác có thể giữ đối tượng.
- Tự đặt thời hạn 60 frame mà không có hợp đồng nào bảo đảm thu hồi trong thời hạn đó.
- Suy từ “còn resolve được” sang “weak đã giữ sống”, trong khi hai điều không tương đương.
- Không tách kết quả logic của giao diện khỏi quan sát vòng đời.
- Có thể đang quan sát nhầm instance hoặc nhầm phiên chơi.

Phép thử xác định: chủ giữ đối tượng cũ ở một trường riêng, tăng context, rồi xác nhận `TryRead` trả `ObsoleteContext` mặc dù weak còn valid. Thử đầu vào null-bound riêng để xác nhận nhánh `TargetUnavailable`.

Nhóm bằng chứng bổ sung: xác định đúng instance; liệt kê những trường mạnh do test tạo; ghi thời điểm thả từng trường; kiểm tra nguồn đăng ký hoặc cache bên ngoài; ghi nhận kết quả probe và điều kiện môi trường. Nếu cần dùng công cụ phân tích tham chiếu, thực hiện như một đợt điều tra riêng, không suy diễn từ một dòng log validity.

**Bài 5**

Weak pointer được copy theo giá trị. Reset thành viên chỉ đổi giá trị thành viên đó, không đi sửa mọi bản copy đã nằm trong công việc khác.

Tác vụ nền chỉ nhận dữ liệu caption đã sao chép. Kết quả mang định danh phiên màn hình và token yêu cầu. Khi màn hình đóng, vô hiệu token/đánh dấu phiên đóng và hủy đăng ký hoặc công việc nếu hệ thống hỗ trợ. Khi nhận kết quả trên game thread, loại nếu phiên đã đóng hoặc token không còn đúng; chỉ sau đó mới xử lý đích theo hợp đồng hiện tại.

Việc đích vẫn được nơi khác giữ không cho phép màn hình cũ nhận cập nhật. Hủy token và weak validity giải quyết hai câu hỏi khác nhau.

</details>

## 11. Câu hỏi tự kiểm tra

1. Vì sao đổi mọi trường mạnh sang weak có thể khiến thiết kế mất chủ sở hữu cần thiết?
2. `UPROPERTY` đặt trên `TWeakObjectPtr` có biến nó thành cạnh giữ mạnh không?
3. S3 khác S6 ở hai trục trạng thái nào?
4. Tại sao `OutSnapshot` được xóa trước mọi nhánh return?
5. Tại sao không đưa con trỏ `Resolved` của `TryRead` vào một task chạy sau?
6. Vì sao S2 có revision mới dù bộ quét không đăng ký lại?
7. `check(IsInGameThread())` có tự chuyển lời gọi sang game thread không?
8. Khi thả `ActiveCard` và `RetainedCard`, điều gì có thể kết luận ngay và điều gì chưa thể kết luận?
9. Nếu `ReadSnapshot` bắt đầu gọi một delegate tùy biến, giả định nào của bài cần rà soát?
10. Vì sao một actor còn resolve được không nhất thiết còn phù hợp với hoạt động gameplay hiện tại?

<details>
<summary>Đối chiếu câu hỏi tự kiểm tra</summary>

1. Nếu mọi nơi chỉ quan sát thì không còn nơi thể hiện nghĩa vụ giữ đối tượng cho chức năng cần nó.
2. Không. Kiểu tham chiếu yếu vẫn mang ý định không giữ đối tượng sống.
3. S3 có đích hợp lệ nhưng context cũ; S6 có binding nhưng đích rỗng, không cần xét context.
4. Để caller không vô tình dùng snapshot của lần đọc thành công trước đó sau một lần đọc thất bại.
5. Raw pointer cục bộ không tạo hợp đồng lifetime cho tương lai; tác vụ sau phải làm việc với snapshot giá trị hoặc một thiết kế giữ/resolve riêng.
6. Scanner quan sát cùng đối tượng đang thay đổi, không lưu bản sao dữ liệu lúc bind.
7. Không. Check chỉ phát hiện vi phạm trong cấu hình hỗ trợ; caller vẫn phải tuân thủ hợp đồng.
8. Fixture đã thả hai cạnh giữ do nó quản lý. Chưa thể kết luận đối tượng bị thu hồi ngay hoặc toàn bộ engine không còn cạnh giữ khác.
9. Giả định đoạn đọc không nhường điều khiển và không có tái nhập thay context hoặc trạng thái đích.
10. Khả năng resolve không thể thay cho các quy tắc đúng world, đúng phiên, trạng thái hoạt động hoặc teardown của ứng dụng.

</details>

## 12. Checklist nghiệm thu

- [ ] Giải thích được ai giữ thẻ và ai chỉ quan sát thẻ.
- [ ] Dùng kiểu weak pointer là `UExhibitObservedCard`, không ép kiểu không cần thiết.
- [ ] Các trường giữ thẻ có `UPROPERTY(Transient)` và `TObjectPtr`.
- [ ] Hiểu rằng scanner thuần C++ không cần `UPROPERTY` để weak pointer hoạt động.
- [ ] Chỉ resolve và đọc UObject trên game thread trong fixture.
- [ ] Không lưu raw pointer đã resolve để dùng ở một frame hoặc task khác.
- [ ] Đầu ra được reset trước mọi nhánh đọc thất bại.
- [ ] Chỉ tiêu thụ snapshot khi kết quả là `Ready`.
- [ ] Đối chiếu riêng S3: weak hợp lệ nhưng context lỗi thời.
- [ ] Đối chiếu riêng S6: nhánh đích rỗng xác định, không phải bằng chứng GC.
- [ ] Không dùng số frame hoặc thời gian cố định làm bảo đảm thu hồi.
- [ ] Phân biệt reset một weak pointer với reset mọi bản copy hoặc hủy một callback.
- [ ] Có chính sách token cho phiên thật nếu callback có thể sống qua lần mở màn hình mới.
- [ ] Nếu cần đúng nội dung đã yêu cầu, kiểm tra revision riêng với context.
- [ ] Không suy ra an toàn đa luồng từ `IsValid` hay từ tên một tùy chọn API.
- [ ] Ghi rõ `NOT_RUN` nếu chưa tự build và chạy; không trình bày log kỳ vọng như log thực tế.

**Kết luận:** chọn `TWeakObjectPtr` khi một thành phần cần quan sát chứ không được giữ đích sống. Sau đó vẫn phải thiết kế đường đọc ngắn, xử lý đích không sẵn có và xác nhận ý nghĩa của dữ liệu đối với lượt xem hiện tại.

## 13. Tài liệu tham khảo

- [Object Pointers, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6): đối chiếu mục đích của các nhóm tham chiếu UObject.
- [TWeakObjectPtr API, Unreal Engine 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Core/UObject/TWeakObjectPtr?application_version=5.5): đối chiếu chữ ký `Get`, `Reset` và các thành viên theo phiên bản.
- [TWeakObjectPtr::IsValid](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Core/TWeakObjectPtr/IsValid): đọc giới hạn kiểm tra và lưu ý về luồng. Trang không khóa phiên bản và hiện hiển thị UE 5.9; dùng để hiểu cảnh báo, không coi đó là chứng nhận fixture đã build trên 5.9.
- [Unreal Object Handling, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-object-handling-in-unreal-engine?application_version=5.6): đối chiếu đồ thị tham chiếu và vòng đời đối tượng.
- [NewObject API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/UObject/NewObject/1?application_version=5.5): đối chiếu hàm tạo UObject runtime mà fixture dùng.
- [Unreal Smart Pointer Library](https://dev.epicgames.com/documentation/en-us/unreal-engine/smart-pointers-in-unreal-engine): phân biệt smart pointer C++ thông thường với nhóm con trỏ UObject.
