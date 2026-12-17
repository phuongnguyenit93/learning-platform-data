# Tái hiện lỗi tham chiếu hết hiệu lực và theo dấu đối tượng bị giữ ngoài dự kiến

> **Trọng tâm bài học:** Chẩn đoán vòng đời không cần làm chương trình crash: hãy tái hiện một lần đọc không còn đích bằng weak pointer có nhánh từ chối rõ ràng. **Nguyên tắc cốt lõi:** Với chiều ngược lại, đừng kết luận “GC hỏng” chỉ vì một đối tượng còn tồn tại; hãy chỉ ra đường giữ cụ thể, sửa đúng đường đó và đối chiếu lại bằng cùng một kịch bản.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Tách ba tình huống: không còn đích để đọc, đối tượng còn tồn tại nhưng phiên đã đóng, và phiên hiện hành còn cho phép đọc.
2. Tạo một fixture C++ nhỏ có hai ca độc lập, chỉ khác việc danh sách lịch sử có giữ tham chiếu mạnh hay không.
3. Dùng weak pointer để quan sát, trả snapshot giá trị và không dereference địa chỉ đã hết nguồn bảo đảm.
4. Theo một đường giữ từ chủ thể có vòng đời xác định qua property và container tới đúng instance đang điều tra.
5. Ghi giả thuyết, thao tác, kết quả kỳ vọng và quan sát thực tế thành các trường riêng.
6. Sửa chính sách giữ lịch sử mà không vô tình làm mất chức năng lịch sử hoặc chuyển lỗi thành quyền giữ vĩnh viễn.

## 1. Hai lỗi đối xứng nhưng không có cùng cách sửa

Trong một triển lãm ảo, quầy hướng dẫn mở một phiếu tham quan cho khách. Một bảng chẩn đoán đọc trạng thái phiếu. Khi khách rời đi, quầy đóng phiếu và bỏ lựa chọn hiện tại.

Hai báo cáo có thể xuất hiện:

- **Báo cáo A:** Bảng chẩn đoán được gọi muộn, khi phiếu không còn là một đối tượng hợp lệ để đọc.
- **Báo cáo B:** Phiếu vẫn còn sau khi quầy đóng lượt; người viết quầy tin rằng mọi tham chiếu mạnh đã được bỏ.

Đặt thêm một property mạnh vào bảng quan sát có thể che báo cáo A nhưng làm B nặng hơn. Xóa mọi property có thể làm phiếu biến mất nhưng phá luôn danh sách lịch sử mà sản phẩm thật sự cần.

Câu hỏi đầu tiên vì thế không phải “đổi sang con trỏ nào?” mà là:

> Ai được phép giữ phiếu, giữ tới mốc nào, và khi không đọc được thì caller phải nhận kết quả gì?

Bài này thuộc chương **UObject và bộ nhớ** của module Unreal Engine với Blueprint và C++. Sản phẩm là một fixture bảo vệ vòng đời cho trò chơi, không phải công cụ khảo sát bộ nhớ của một tiến trình ngoài, không là bài gây lỗi truy cập bộ nhớ, và không triển khai save game, mạng hay tác vụ nền.

### 1.1. Ý nghĩa của “tái hiện lỗi” trong bài

Ta tái hiện **điều kiện của lỗi**: một consumer vẫn được gọi khi đích cũ đã không còn, hoặc khi một danh sách giữ lại đối tượng đã kết thúc nghiệp vụ. Consumer đã có nhánh xử lý an toàn, nên kết quả là trạng thái có thể kiểm tra, không phải crash.

### 1.2. Phạm vi bằng chứng

Các đoạn mã dưới là artifact để người học tích hợp và kiểm tra. **Chưa có build Unreal, UHT, Automation Test, PIE hoặc bản đóng gói nào được chạy trong quá trình biên soạn bài.** Mọi bảng số đều là kỳ vọng theo hợp đồng, không phải kết quả đã đo.

Mã nhắm đến mô hình API Unreal Engine 5.6. Một số trang API Epic được tra ở phiên bản 5.5 hoặc trang hiện hành; các chỗ ấy được ghi riêng ở cuối bài. Trước khi chạy, đối chiếu chữ ký trong header của đúng engine đang cài. Đọc tài liệu không thay thế bằng chứng biên dịch.

## 2. Mô hình chẩn đoán: đối tượng, quyền dùng và đường giữ

### 2.1. Một đối tượng tồn tại chưa chắc còn được dùng

Ta dùng ba trạng thái trả về:

| Trạng thái | Ý nghĩa trong fixture | Caller được làm gì? |
| --- | --- | --- |
| `Missing` | Weak handle không resolve được đích hợp lệ tại lần đọc | Hiển thị không có dữ liệu; không gọi thêm vào đích |
| `Closed` | Đọc được phiếu nhưng phiếu đã đóng | Hiển thị snapshot chẩn đoán; không coi là phiên đang hoạt động |
| `Ready` | Đọc được phiếu đang mở | Dùng snapshot của đúng lần đọc ấy |

`Closed` là trạng thái nghiệp vụ do ta định nghĩa. Nó không tương đương “đang chờ GC”, không có nghĩa vùng nhớ đã được giải phóng, và không mang quyền tự mở lại phiên.

Trong ví dụ sản phẩm, UI có thể hiển thị “Lượt tham quan đã kết thúc” cho `Closed`. Với `Missing`, UI có thể hiển thị “Không còn phiếu để đọc”. Cả hai đều là kết quả bình thường mà API phải chấp nhận.

### 2.2. Cạnh giữ và cạnh quan sát

Epic phân biệt `TObjectPtr` dùng cùng `UPROPERTY` cho tham chiếu được GC theo dõi và `TWeakObjectPtr` cho quan sát không giữ đích sống. Bài chỉ dùng các lựa chọn cơ bản này; không dựa vào một biến local kiểu `TObjectPtr` để giữ đối tượng qua một mốc GC. [Object Pointers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6)

Đồ thị của ca giữ lịch sử:

```text
Root set
  -> Shelf được fixture giữ root
       -> ActiveTicket                 -> Ticket
       -> History[0]                    -> cùng Ticket
Observer -- weak, không giữ sống ------> Ticket
```

Sau đóng lượt, `ActiveTicket` bằng null nhưng cạnh qua `History[0]` vẫn còn. Không cần giả thuyết về một lỗi GC để giải thích việc ticket còn đọc được.

Sau khi bỏ cả lịch sử, đồ thị do fixture chủ động tạo không còn cạnh mạnh tới ticket. Đây là cơ sở dự đoán ca thu gom trong sandbox; không phải khẳng định rằng mọi project thật cũng chỉ có hai cạnh đó.

### 2.3. Một mô hình điều tra có thể lặp lại

```mermaid
flowchart TD
    A["Nhận báo cáo vòng đời"] --> B["Chốt instance và mốc đóng phiên"]
    B --> C["Đọc qua observer có kiểm tra"]
    C --> D{"Có đích hợp lệ?"}
    D -->|Không| E["Trả Missing, không dereference"]
    D -->|Có| F{"Phiếu còn mở?"}
    F -->|Có| G["Trả Ready và snapshot"]
    F -->|Không| H["Trả Closed và snapshot"]
    H --> I["Kiểm kê property giữ mạnh"]
    I --> J["Xác định History còn giữ ticket"]
    J --> K["Đổi chính sách giữ theo yêu cầu"]
    K --> L["Chạy lại cùng đầu vào và mốc kiểm tra"]
    E --> M["Ghi quan sát thực và giới hạn kết luận"]
    G --> M
    L --> M
```

Mỗi nhánh phải kết thúc bằng kết quả caller có thể hiểu. Không có nhánh “pointer có vẻ không null nên thử đọc thêm”.

## 3. Hợp đồng thí nghiệm trước khi viết mã

### 3.1. Dữ kiện cố định

Một lần chạy của test gồm hai phạm vi độc lập, mỗi phạm vi có một shelf mới:

| Ca | Visit ID | Lưu ticket vào History? | Sau đóng Active | Sau GC sandbox |
| --- | --- | --- | --- | --- |
| A | `visit-no-history` | Không | Active rỗng, History 0 | Observer trả Missing |
| B | `visit-retained` | Có | Active rỗng, History 1 | Observer trả Closed, đúng Visit ID |
| B sau sửa | Vẫn instance B | Xóa History | Active rỗng, History 0 | Observer trả Missing |

Ta không so hai ticket bằng tên đối tượng do engine sinh. Ticket có `FGuid` riêng để đối chiếu danh tính trong snapshot. Visit ID là nhãn nghiệp vụ; nó có thể được dùng lại trong một lần thử mới nhưng không thay thế instance key.

### 3.2. Cổng an toàn của sandbox

Fixture có gọi GC toàn cục đồng bộ để tạo mốc kiểm tra rõ ràng. Vì vậy:

- Chỉ tích hợp vào **project C++ trống dành cho bài thử**, không phải phiên editor đang giữ nội dung quan trọng chưa lưu.
- Không chạy trong PIE, giữa tick gameplay, trong callback GC, constructor UObject, async task hoặc trong lúc sửa asset.
- Không chạy cùng công việc async khác do người học thêm vào.
- Chỉ chạy test này khi editor ổn định và trên game thread.
- Không đưa `CollectGarbage` của fixture vào vòng lặp gameplay hoặc dùng làm cách sửa sự cố.
- Dừng nếu điều kiện môi trường không đáp ứng; không đổi flag GC toàn project để ép test xanh.

Theo API Epic, `CollectGarbage` nhận các cờ cần giữ và tùy chọn full purge. Ta chọn `RF_NoFlags, true` riêng cho sandbox không có dữ liệu làm việc; đó không phải lựa chọn cờ mặc định nên dùng cho công cụ Editor bất kỳ. [CollectGarbage API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/CollectGarbage?lang=en-US)

### 3.3. Tiêu chí chấp nhận

1. Bảng quan sát không có property hay smart pointer mạnh nào tới ticket.
2. Trước đóng, ca A và B đều trả `Ready`.
3. Đóng lượt làm `ActiveTicket` rỗng ngay trong cùng luồng thực thi.
4. Ca A không có đường qua History; sau mốc GC sandbox, reader trả `Missing`.
5. Ca B có đúng một hàng giữ lịch sử tới đúng key; sau cùng kiểu mốc GC, reader trả `Closed`.
6. Sau xóa History của B và mốc GC tiếp theo, reader trả `Missing`.
7. Hàm đọc luôn reset output trước khi xét nhánh thiếu đích.
8. Không có lệnh `delete` cho UObject, không đánh dấu hủy thủ công và không đọc raw pointer đã cũ.
9. Root của shelf chỉ tồn tại trong guard có phạm vi; kết thúc test không để lại root do fixture giữ.
10. Báo cáo phân biệt NOT RUN, FAIL do môi trường và quan sát thành công thực sự.

## 4. Chuẩn bị module và cấu trúc artifact

Tạo một project Blank C++ riêng tên minh họa `LifetimeAuditLab`. Giữ các file module mà Unreal đã sinh. Đặt ba tệp sau vào module hiện có:

```text
Source/LifetimeAuditLab/
    LifetimeAuditLab.Build.cs
    Public/
        LifetimeAuditFixture.h
    Private/
        LifetimeAuditFixture.cpp
        Tests/
            LifetimeAuditFixtureTest.cpp
```

Module dùng macro export `LIFETIMEAUDITLAB_API`. Nếu project có tên khác, thay macro bằng macro đúng của module. Không tạo module thứ hai chỉ để giữ nguyên tên trong bài. Generated header phải khớp chính xác tên header.

Phần dependency sau là ví dụ cho module game Blank đã tồn tại; không ghi đè các cấu hình riêng của project khác:

```csharp
using UnrealBuildTool;

public class LifetimeAuditLab : ModuleRules
{
    public LifetimeAuditLab(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(
            new string[] { "Core", "CoreUObject", "Engine" });
    }
}
```

Không cần mesh, Blueprint, subsystem, texture hay asset tham quan thật. Ta cố ý giảm các bên có thể giữ ticket. Nếu thêm giao diện UI vào test ngay từ đầu, chính widget hoặc công cụ debug có thể trở thành một đường giữ mới.

Epic mô tả Simple Automation Test bằng `IMPLEMENT_SIMPLE_AUTOMATION_TEST` và thông lệ đặt tệp test trong `Private/Tests`. Test không phải một UObject có property phản chiếu; đó là lý do fixture không mong một member raw của test tự giữ shelf. [Write C++ Tests — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/write-cplusplus-tests-in-unreal-engine?application_version=5.6)

## 5. Sản phẩm mẫu: fixture chẩn đoán vòng đời phiếu tham quan

### 5.1. Header: ticket, shelf và observer

Tệp `Public/LifetimeAuditFixture.h`:

```cpp
#pragma once

#include "CoreMinimal.h"
#include "UObject/Object.h"
#include "UObject/ObjectPtr.h"
#include "UObject/WeakObjectPtrTemplates.h"
#include "LifetimeAuditFixture.generated.h"

enum class EAuditTicketRead : uint8
{
    Missing,
    Closed,
    Ready
};

struct LIFETIMEAUDITLAB_API FAuditTicketSnapshot
{
    FGuid InstanceKey;
    FName VisitId = NAME_None;
    bool bOpen = false;
};

UCLASS(Transient)
class LIFETIMEAUDITLAB_API UAuditVisitTicket final : public UObject
{
    GENERATED_BODY()

public:
    bool Initialize(FName InVisitId);
    void Close();
    FAuditTicketSnapshot ReadSnapshot() const;

private:
    UPROPERTY(Transient)
    FGuid InstanceKey;

    UPROPERTY(Transient)
    FName VisitId = NAME_None;

    UPROPERTY(Transient)
    bool bInitialized = false;

    UPROPERTY(Transient)
    bool bOpen = false;
};

UCLASS(Transient)
class LIFETIMEAUDITLAB_API UAuditVisitShelf final : public UObject
{
    GENERATED_BODY()

public:
    bool StartVisit(FName InVisitId, bool bKeepObjectInHistory);
    void CloseActiveVisit();
    void ClearHistory();
    void ResetAll();

    UAuditVisitTicket* GetActiveTicketForImmediateUse() const;
    bool HasActiveTicket() const;
    int32 GetHistoryCount() const;

    // Chỉ là kiểm kê những cạnh mà shelf này trực tiếp giữ.
    TArray<FString> DescribeKnownStrongEdges() const;

private:
    UPROPERTY(Transient)
    TObjectPtr<UAuditVisitTicket> ActiveTicket = nullptr;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UAuditVisitTicket>> History;
};

class LIFETIMEAUDITLAB_API FAuditTicketObserver
{
public:
    void Observe(UAuditVisitTicket* InTicket);
    void Reset();

    EAuditTicketRead TryRead(FAuditTicketSnapshot& OutSnapshot) const;

private:
    TWeakObjectPtr<UAuditVisitTicket> ObservedTicket;
};
```

Snapshot là struct C++ thuần chỉ chứa giá trị. Nó không mang con trỏ tới ticket và không được dùng làm một đường giữ GC. Observer cũng là C++ thuần; weak handle của nó không cần trở thành property trên một UObject để thực hiện mục đích quan sát của bài.

`GetActiveTicketForImmediateUse` là lối đưa instance đang được shelf giữ vào observer. Hợp đồng “immediate use” rất quan trọng: caller không được cất con trỏ trả về để dùng sau một mốc chờ hoặc GC.

### 5.2. Implementation: đóng nghiệp vụ khác với bỏ mọi cạnh

Tệp `Private/LifetimeAuditFixture.cpp`:

```cpp
#include "LifetimeAuditFixture.h"

#include "UObject/Package.h"
#include "UObject/UObjectGlobals.h"

bool UAuditVisitTicket::Initialize(FName InVisitId)
{
    check(IsInGameThread());

    if (bInitialized || InVisitId.IsNone())
    {
        return false;
    }

    InstanceKey = FGuid::NewGuid();
    VisitId = InVisitId;
    bInitialized = true;
    bOpen = true;
    return true;
}

void UAuditVisitTicket::Close()
{
    check(IsInGameThread());
    bOpen = false;
}

FAuditTicketSnapshot UAuditVisitTicket::ReadSnapshot() const
{
    check(IsInGameThread());

    FAuditTicketSnapshot Result;
    Result.InstanceKey = InstanceKey;
    Result.VisitId = VisitId;
    Result.bOpen = bInitialized && bOpen;
    return Result;
}

bool UAuditVisitShelf::StartVisit(
    FName InVisitId,
    bool bKeepObjectInHistory)
{
    check(IsInGameThread());

    if (InVisitId.IsNone() || ActiveTicket != nullptr)
    {
        return false;
    }

    UAuditVisitTicket* Candidate = NewObject<UAuditVisitTicket>(
        GetTransientPackage(),
        NAME_None,
        RF_Transient);

    if (!Candidate->Initialize(InVisitId))
    {
        return false;
    }

    ActiveTicket = Candidate;

    if (bKeepObjectInHistory)
    {
        History.Add(Candidate);
    }

    return true;
}

void UAuditVisitShelf::CloseActiveVisit()
{
    check(IsInGameThread());

    if (UAuditVisitTicket* Ticket = ActiveTicket.Get())
    {
        Ticket->Close();
    }

    ActiveTicket = nullptr;
}

void UAuditVisitShelf::ClearHistory()
{
    check(IsInGameThread());
    History.Reset();
}

void UAuditVisitShelf::ResetAll()
{
    check(IsInGameThread());

    CloseActiveVisit();
    ClearHistory();
}

UAuditVisitTicket*
UAuditVisitShelf::GetActiveTicketForImmediateUse() const
{
    check(IsInGameThread());
    return ActiveTicket.Get();
}

bool UAuditVisitShelf::HasActiveTicket() const
{
    check(IsInGameThread());
    return ActiveTicket != nullptr;
}

int32 UAuditVisitShelf::GetHistoryCount() const
{
    check(IsInGameThread());
    return History.Num();
}

TArray<FString> UAuditVisitShelf::DescribeKnownStrongEdges() const
{
    check(IsInGameThread());

    TArray<FString> Result;

    if (const UAuditVisitTicket* Ticket = ActiveTicket.Get())
    {
        const FAuditTicketSnapshot Snapshot = Ticket->ReadSnapshot();
        Result.Add(FString::Printf(
            TEXT("ActiveTicket -> %s; visit=%s; open=%d"),
            *Snapshot.InstanceKey.ToString(),
            *Snapshot.VisitId.ToString(),
            Snapshot.bOpen ? 1 : 0));
    }

    for (int32 Index = 0; Index < History.Num(); ++Index)
    {
        const UAuditVisitTicket* Ticket = History[Index].Get();
        if (!Ticket)
        {
            continue;
        }

        const FAuditTicketSnapshot Snapshot = Ticket->ReadSnapshot();
        Result.Add(FString::Printf(
            TEXT("History[%d] -> %s; visit=%s; open=%d"),
            Index,
            *Snapshot.InstanceKey.ToString(),
            *Snapshot.VisitId.ToString(),
            Snapshot.bOpen ? 1 : 0));
    }

    return Result;
}

void FAuditTicketObserver::Observe(UAuditVisitTicket* InTicket)
{
    check(IsInGameThread());
    ObservedTicket = InTicket;
}

void FAuditTicketObserver::Reset()
{
    check(IsInGameThread());
    ObservedTicket.Reset();
}

EAuditTicketRead FAuditTicketObserver::TryRead(
    FAuditTicketSnapshot& OutSnapshot) const
{
    check(IsInGameThread());

    OutSnapshot = FAuditTicketSnapshot{};

    const UAuditVisitTicket* Ticket = ObservedTicket.Get();
    if (!Ticket)
    {
        return EAuditTicketRead::Missing;
    }

    OutSnapshot = Ticket->ReadSnapshot();

    return OutSnapshot.bOpen
        ? EAuditTicketRead::Ready
        : EAuditTicketRead::Closed;
}
```

Các điểm cố ý trong mã:

- `CloseActiveVisit` đóng phiếu rồi bỏ **chỉ cạnh Active**. Nó không nhận trách nhiệm xóa lịch sử; chính sự tách này làm ca giữ ngoài dự kiến nhìn thấy được.
- `ClearHistory` bỏ tham chiếu trong container nhưng không tự đóng một lượt đang active. Hai API có hợp đồng riêng.
- `ResetAll` kết hợp hai việc theo thứ tự đóng trước, bỏ cạnh sau.
- `TryRead` resolve weak một lần, đọc đồng bộ, sao chép kết quả rồi trả về; không giữ raw pointer để dùng muộn.
- `DescribeKnownStrongEdges` trả chuỗi giá trị chứ không trả một danh sách ticket để công cụ chẩn đoán lại trở thành holder.
- Outer của ticket là transient package, không phải shelf. Bài không dùng quan hệ Outer để diễn đạt chính sách giữ của shelf; các property là đường được kiểm kê.

Không gọi `Initialize` hai lần để tái dùng cùng một instance cho lượt mới. Key không đổi trong cả đời phiếu. Nếu muốn pooling, cần một hợp đồng thế hệ khác; không thêm pooling vào fixture đang điều tra vòng đời.

### 5.3. Automation Test có guard root theo phạm vi

Tệp `Private/Tests/LifetimeAuditFixtureTest.cpp`:

```cpp
#include "LifetimeAuditFixture.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Misc/AutomationTest.h"
#include "UObject/Package.h"
#include "UObject/UObjectGlobals.h"

namespace LifetimeAuditPrivate
{
    class FScopedShelfRoot final
    {
    public:
        FScopedShelfRoot()
        {
            Shelf = NewObject<UAuditVisitShelf>(
                GetTransientPackage(),
                NAME_None,
                RF_Transient);
            Shelf->AddToRoot();
        }

        ~FScopedShelfRoot()
        {
            if (Shelf)
            {
                Shelf->ResetAll();
                Shelf->RemoveFromRoot();
                Shelf = nullptr;
            }
        }

        FScopedShelfRoot(const FScopedShelfRoot&) = delete;
        FScopedShelfRoot& operator=(const FScopedShelfRoot&) = delete;

        UAuditVisitShelf* Get() const
        {
            return Shelf;
        }

    private:
        UAuditVisitShelf* Shelf = nullptr;
    };

    static void CollectAtSandboxBoundary()
    {
        // Chỉ gọi trong test sandbox đồng bộ, không trong gameplay.
        CollectGarbage(RF_NoFlags, true);
    }

    static const TCHAR* ReadName(EAuditTicketRead Read)
    {
        switch (Read)
        {
        case EAuditTicketRead::Ready:
            return TEXT("Ready");
        case EAuditTicketRead::Closed:
            return TEXT("Closed");
        default:
            return TEXT("Missing");
        }
    }
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FLifetimeAuditFixtureTest,
    "LifetimeAudit.SafeReferenceLifecycle",
    EAutomationTestFlags::EditorContext |
        EAutomationTestFlags::EngineFilter)

bool FLifetimeAuditFixtureTest::RunTest(const FString& Parameters)
{
    using namespace LifetimeAuditPrivate;
    (void)Parameters;

    if (!IsInGameThread())
    {
        AddError(TEXT("This sandbox test requires the game thread."));
        return false;
    }

    // CASE A: Không giữ ticket trong lịch sử.
    {
        FScopedShelfRoot Root;
        UAuditVisitShelf* Shelf = Root.Get();
        FAuditTicketObserver Observer;

        if (!TestTrue(
            TEXT("A: StartVisit accepted"),
            Shelf->StartVisit(FName(TEXT("visit-no-history")), false)))
        {
            return false;
        }

        Observer.Observe(Shelf->GetActiveTicketForImmediateUse());

        FAuditTicketSnapshot Before;
        TestTrue(
            TEXT("A: initial read is Ready"),
            Observer.TryRead(Before) == EAuditTicketRead::Ready);
        TestTrue(TEXT("A: key assigned"), Before.InstanceKey.IsValid());

        Shelf->CloseActiveVisit();

        TestFalse(TEXT("A: Active cleared"), Shelf->HasActiveTicket());
        TestEqual(TEXT("A: no History edge"), Shelf->GetHistoryCount(), 0);

        CollectAtSandboxBoundary();

        FAuditTicketSnapshot After;
        const EAuditTicketRead Read = Observer.TryRead(After);

        TestTrue(
            TEXT("A: no target after sandbox GC"),
            Read == EAuditTicketRead::Missing);
        TestFalse(TEXT("A: empty output key"), After.InstanceKey.IsValid());
        TestTrue(TEXT("A: empty output VisitId"), After.VisitId.IsNone());

        AddInfo(FString::Printf(
            TEXT("A observed: read=%s, history=%d"),
            ReadName(Read),
            Shelf->GetHistoryCount()));
    }

    // CASE B: History là đường giữ không bị CloseActiveVisit dọn.
    {
        FScopedShelfRoot Root;
        UAuditVisitShelf* Shelf = Root.Get();
        FAuditTicketObserver Observer;

        if (!TestTrue(
            TEXT("B: StartVisit accepted"),
            Shelf->StartVisit(FName(TEXT("visit-retained")), true)))
        {
            return false;
        }

        Observer.Observe(Shelf->GetActiveTicketForImmediateUse());

        FAuditTicketSnapshot Before;
        TestTrue(
            TEXT("B: initial read is Ready"),
            Observer.TryRead(Before) == EAuditTicketRead::Ready);

        Shelf->CloseActiveVisit();

        TestFalse(TEXT("B: Active cleared"), Shelf->HasActiveTicket());
        TestEqual(TEXT("B: one History edge"), Shelf->GetHistoryCount(), 1);

        CollectAtSandboxBoundary();

        FAuditTicketSnapshot Retained;
        const EAuditTicketRead RetainedRead = Observer.TryRead(Retained);

        TestTrue(
            TEXT("B: target remains but visit is Closed"),
            RetainedRead == EAuditTicketRead::Closed);
        TestTrue(
            TEXT("B: same instance key"),
            Retained.InstanceKey == Before.InstanceKey);
        TestTrue(
            TEXT("B: correct visit"),
            Retained.VisitId == FName(TEXT("visit-retained")));

        const TArray<FString> KnownEdges =
            Shelf->DescribeKnownStrongEdges();
        TestEqual(TEXT("B: one known strong row"), KnownEdges.Num(), 1);

        for (const FString& Edge : KnownEdges)
        {
            AddInfo(FString::Printf(TEXT("B known edge: %s"), *Edge));
        }

        // BREAKPOINT B1: Ticket còn được History giữ ở mốc này.
        // Không cất thêm strong pointer trong công cụ debug.
        Shelf->ClearHistory();

        TestEqual(TEXT("B fixed: History cleared"), Shelf->GetHistoryCount(), 0);

        CollectAtSandboxBoundary();

        FAuditTicketSnapshot Released;
        const EAuditTicketRead ReleasedRead = Observer.TryRead(Released);

        TestTrue(
            TEXT("B fixed: no target after sandbox GC"),
            ReleasedRead == EAuditTicketRead::Missing);
        TestFalse(
            TEXT("B fixed: empty output key"),
            Released.InstanceKey.IsValid());

        AddInfo(FString::Printf(
            TEXT("B fixed observed: read=%s, history=%d"),
            ReadName(ReleasedRead),
            Shelf->GetHistoryCount()));
    }

    return true;
}

#endif
```

Guard chỉ sở hữu trách nhiệm **cân bằng root** của shelf. Nó không `delete` UObject và không chạy GC trong destructor. Scope test vẫn thoát đúng khi một cổng setup trả sớm; những ticket còn được shelf giữ sẽ được bỏ cạnh trong `ResetAll`.

`return true` ở cuối không xóa các lỗi do `TestTrue`, `TestFalse` hoặc `TestEqual` đã ghi. Khi lập báo cáo, phải đọc trạng thái và chi tiết của Automation Test, không chỉ nhìn dòng return trong source.

Theo Epic, `AddToRoot` thêm đối tượng vào root set, còn `RemoveFromRoot` bỏ nó khỏi root set. Trong fixture ta giới hạn thao tác đó vào một guard để điểm bắt đầu đường giữ có thể kiểm toán. Không dùng root cho ticket như cách “sửa nhanh” báo cáo A. [UObjectBaseUtility API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/UObjectBaseUtility)

### 5.4. Phân tích thiết kế và nhánh từ chối

Bộ sản phẩm đầu-cuối gồm cấu hình module và ba tệp ở mục 4–5, tên test `LifetimeAudit.SafeReferenceLifecycle`, oracle A0–B3 và biên bản ở mục 6. Đầu vào hai ca chỉ khác chính sách giữ History; đầu ra cần phân biệt Missing với Closed của **đúng instance**, không phải chỉ in một con số object còn sống.

| Quyết định | Lý do trong fixture | Đánh đổi và điểm cần đối chiếu |
| --- | --- | --- |
| Tách Active khỏi History | Đóng lượt có thể bỏ lựa chọn nhưng vẫn còn một nguồn giữ độc lập; ca B chỉ ra chính cạnh ấy | Caller phải chọn CloseActiveVisit, ClearHistory hay ResetAll theo trách nhiệm; tên hàm không hứa xóa mọi nơi |
| Observer yếu, snapshot chỉ chứa giá trị | Đường quan sát không trở thành lý do ticket sống; Missing có đầu ra rỗng xác định | Snapshot không tự đổi khi lượt thay đổi; caller luôn xét enum của lần đọc hiện hành |
| Key instance khác Visit ID | Hai lượt dùng lại nhãn không bị nhận nhầm là một object bị giữ | Key là dữ liệu đối chiếu, không là handle để tìm lại một object đã mất |
| Guard chỉ root shelf | Có một điểm bắt đầu rõ ràng cho các property của ca A/B, cân bằng theo scope | Cơ chế test không phải mẫu root mọi ticket trong sản phẩm; không lấy destructor làm chứng cứ đã GC |
| Trả chuỗi từ kiểm kê KnownEdges | Công cụ ghi nhận không xuất thêm holder tới ticket | Chỉ kết luận trong phạm vi field đã biết, không thay khảo sát reference-chain toàn engine |

**Nhánh ngoại lệ:** Visit ID rỗng hoặc shelf đang có Active làm `StartVisit` trả false trước khi tạo ticket. Test kiểm tra kết quả setup rồi trả sớm nếu bị từ chối; guard vẫn ResetAll/gỡ root khi scope thoát bình thường, nhưng các mốc GC và assertion phía sau chưa chạy. Các ca từ chối bổ sung phải dùng shelf riêng, ghi trạng thái trước/sau; không đổi input của A/B rồi vẫn so với oracle cũ. Nhánh `Initialize` từ chối cũng không công bố Candidate vào Active/History; điều này không là cơ chế phục hồi lỗi cấp phát.

Nếu process kết thúc bất thường, không khẳng định destructor guard đã chạy. Nếu một assertion lệch, giữ bằng chứng FAIL thay vì root ticket, thêm delay hoặc sửa expected để che lệch. Ca này không dùng stale raw pointer để kích hoạt crash hay chứng minh một lỗi truy cập bộ nhớ.

## 6. Thực hiện và ghi nhận mà không biến kỳ vọng thành kết quả

### 6.1. Trình tự tích hợp

1. Đóng các project công việc không liên quan; mở bản Blank C++ dành riêng cho fixture.
2. Đặt các file theo cấu trúc đã nêu; sửa macro export và tên lớp Build.cs cho đúng module thực.
3. Giữ generated include ở cuối nhóm include của header. Không tự tạo nội dung file generated.
4. Build target Editor phù hợp bằng quy trình C++ của project. Nếu UHT/build lỗi, lưu lỗi đầu tiên và dừng tại đây.
5. Mở Session Frontend hoặc giao diện Automation tương ứng của editor đang dùng; tìm tên test `LifetimeAudit.SafeReferenceLifecycle`.
6. Không mở PIE; không bắt đầu tải asset hoặc chạy test có trạng thái dùng chung khác.
7. Chạy riêng test này, đọc từng assertion và các dòng thông tin của ca A/B.
8. Lưu engine version đầy đủ, target/configuration, thời điểm và kết quả thực. Chạy lại một lần sạch để kiểm tra việc thu dọn của lần trước.

Nếu không tìm thấy test, kiểm tra build target, macro `WITH_DEV_AUTOMATION_TESTS`, tệp test có thuộc module đã được load hay không và log build. Không bỏ phần bảo vệ build để đưa test GC vào sản phẩm phát hành.

### 6.2. Ma trận kỳ vọng

Đây là bảng **expected**, không phải output thật:

| Mốc | Ca | Active | History | Reader | Ý nghĩa có thể kết luận |
| --- | --- | --- | --- | --- | --- |
| A0 sau mở | A | Có | 0 | Ready | Có quyền đọc phiếu đang mở |
| A1 sau đóng, trước GC | A | Không | 0 | Không dùng làm assertion thu hồi | Cạnh do shelf giữ đã được bỏ |
| A2 sau GC sandbox | A | Không | 0 | Missing | Nhánh thiếu đích được xử lý an toàn trong fixture |
| B0 sau mở | B | Có | 1 | Ready | Hai cạnh trỏ cùng một ticket |
| B1 sau đóng và GC | B | Không | 1 | Closed | History vẫn là đường giữ hợp lệ |
| B2 sau ClearHistory | B | Không | 0 | Không dùng làm assertion thu hồi | Cạnh lịch sử đã bị bỏ |
| B3 sau GC sandbox | B | Không | 0 | Missing | Không còn đích qua observer của ca B |

Tại A1/B2, việc bỏ cạnh là thao tác đồng bộ; đó là điều có thể kiểm tra ngay. Không yêu cầu weak phải mất hiệu lực ngay tại hai mốc ấy. Test cố ý chỉ so `Missing` sau cổng GC sandbox.

Nếu chạy trong game thật và để GC tự nhiên, không thay A2 bằng “đợi 100 ms”. Khoảng chờ đoán không tạo bảo đảm về thời điểm thu gom. Với chế độ quan sát tự nhiên, kết quả có thể là “chưa quan sát được thu gom trong cửa sổ đo”, không phải tự động FAIL hay leak.

### 6.3. Mẫu biên bản chưa chạy

```json
{
  "fixture": "LifetimeAudit.SafeReferenceLifecycle",
  "enginePatchBuild": null,
  "targetConfiguration": null,
  "isolatedBlankProject": null,
  "cases": {
    "A": {
      "expectedAfterBoundary": "Missing",
      "observedAfterBoundary": null,
      "status": "NOT RUN"
    },
    "B": {
      "expectedAfterBoundary": "Closed",
      "observedAfterBoundary": null,
      "knownRetainingProperty": "History[0]",
      "status": "NOT RUN"
    },
    "B_after_clear_history": {
      "expectedAfterBoundary": "Missing",
      "observedAfterBoundary": null,
      "status": "NOT RUN"
    }
  },
  "sourceChangedDuringObservation": false,
  "notes": []
}
```

`null` trong observed nghĩa là chưa có quan sát, không có nghĩa observer đã trả null. `knownRetainingProperty` là dữ kiện của thiết kế ca B, chưa phải kết quả một công cụ tìm reference chain đã được chạy.

Khi build thất bại, ghi `BUILD FAILED` cùng lỗi đầu tiên; cả ba ca runtime vẫn là NOT RUN. Khi test có lỗi, giữ cả output đã thấy lẫn expected để người khác biết chỗ lệch. Không sửa expected theo output chỉ để báo cáo nhìn xanh.

### 6.4. Cổng nghiệm thu và giới hạn của báo cáo

Phiếu dưới đây bổ sung biên bản JSON, không thay số liệu thực tế. Mỗi hàng hiện là **NOT RUN** vì chưa có phiên engine thực thi fixture.

| Cổng | Chứng cứ phải giữ | Tiêu chí kỳ vọng | Hiện có |
| --- | --- | --- | --- |
| Môi trường | Engine patch/build, target/configuration, project Blank riêng, game thread và không PIE | Đủ điều kiện mục 3.2 trước khi gọi test | NOT RUN |
| Build/đăng ký | Log UHT/compiler; tên test được phát hiện trong module đã load | Đúng ba tệp và dependency, không lỗi tích hợp | NOT RUN |
| Ca A | Snapshot key trước đóng, Active/History và reader tại A1/A2 | Bỏ cạnh ngay; Missing sau đúng boundary của sandbox, output rỗng | NOT RUN |
| Ca B | Key trước/sau đóng; hàng History và reader B1 | Closed cùng key, đúng Visit ID và một hàng giữ đã biết | NOT RUN |
| B sau sửa | Cùng instance B, History sau ClearHistory, reader B3 | Bỏ cạnh lịch sử rồi Missing sau boundary tiếp theo | NOT RUN |
| Nhánh setup | Input bị từ chối và trạng thái shelf trước/sau của ca riêng | Không dựng nửa ca rồi diễn giải các cổng chưa chạy | NOT RUN |
| Chạy lại/thu dọn | Trạng thái từng assertion, guard và log của lượt mới | Không lẫn snapshot hai lượt; không để root do fixture quản lý tồn tại quá scope | NOT RUN |

Build chưa đạt thì dừng ở cổng tích hợp, giữ runtime NOT RUN. Sai môi trường thì không chạy helper GC; một `check` trong code không thay cho việc chuẩn bị sandbox. Việc đọc source cho thấy ý định guard, nhưng chưa chứng minh cleanup trong một lần chạy thực. Muốn báo PASS, gắn nó với assertion và điều kiện quan sát tương ứng; không chép oracle sang observed hoặc suy từ `return true` rằng mọi cổng đều đạt.

## 7. Theo dấu một đối tượng còn bị giữ: từ bằng chứng nhỏ đến phạm vi lớn

### 7.1. Chốt đúng instance trước khi xem đường giữ

Một tên nghiệp vụ có thể xuất hiện ở nhiều lượt; một lớp có thể có nhiều instance. Vì vậy báo cáo cần ít nhất:

| Trường | Lấy ở đâu? | Dùng để tránh nhầm gì? |
| --- | --- | --- |
| Test và case | Quy trình gọi | So output A với expected B |
| Visit ID | Snapshot giá trị | Không biết ticket thuộc lượt nào |
| Instance key | Snapshot lấy khi còn đọc được | Hai lượt dùng cùng nhãn nghiệp vụ |
| Mốc thao tác | Biên bản từng bước | So trước đóng với sau đóng |
| Số History | Shelf còn được guard giữ | Nhầm Active rỗng với không còn holder |
| Hàng giữ đã biết | DescribeKnownStrongEdges | Chỉ báo “vẫn còn” mà không có cạnh cụ thể |

Không lấy `GetName` qua một raw pointer cũ để bổ sung báo cáo sau khi đối tượng đã không còn. Nếu cần tên/path cho chẩn đoán lớn hơn, hãy chụp thành `FString` khi đích đã được resolve hợp lệ trong một đoạn đồng bộ, rồi giữ chuỗi đó.

Instance key trong fixture không là khóa tra cứu toàn engine. Nó là dữ liệu do lớp ticket tạo để đối chiếu hai snapshot của cùng thí nghiệm. Không dựa vào nó để resurrect một ticket đã mất.

### 7.2. Đi theo chiều từ nơi giữ tới đích

Ở B1, chuỗi suy luận cần viết đủ:

1. Guard vẫn trong scope, shelf vẫn được root.
2. `ActiveTicket` đã rỗng nên đường Active không giải thích việc giữ.
3. `History` có một phần tử, với key bằng snapshot trước đóng.
4. `History` là property container của shelf, mỗi phần tử là `TObjectPtr`.
5. Do đó fixture có một đường giữ cụ thể từ shelf tới đúng ticket.
6. Sau xóa History, đường do shelf quản lý này không còn.
7. Mốc GC tiếp theo và kết quả Missing là phép đối chiếu tiếp theo của giả thuyết.

Đây là kết luận **có đường giữ**, không phải “History là đường duy nhất trên toàn engine” từ một ảnh chụp local. Trong sandbox của bài, ta chủ động giới hạn nguồn tạo thêm tham chiếu; trong project thực, cần kiểm tra phạm vi rộng hơn.

Epic mô tả GC của UObject dựa trên đồ thị các tham chiếu được biết đến từ root set. Ta áp dụng mô hình đó cho đường riêng của fixture, không coi số biến C++ là một bộ đếm sở hữu. [Unreal Object Handling — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-object-handling-in-unreal-engine?application_version=5.6)

### 7.3. Dùng debugger nhưng không sửa điều đang đo

Mốc `BREAKPOINT B1` nằm sau khi đã chứng minh B còn đọc được và trước xóa History. Tại mốc này, người học có thể:

- Xem shelf đang sống và hai trường Active/History.
- Đối chiếu snapshot `Before` với `Retained`.
- Xem các chuỗi trong `KnownEdges` đã tạo ra từ việc đọc đồng bộ.
- Kiểm tra stack xem đang ở đúng case, đúng test.
- Ghi lại bằng chứng rồi tiếp tục.

Không cần đánh giá một biểu thức tạo `TStrongObjectPtr` để “giữ cho dễ xem”. Không đưa ticket vào một property tạm của công cụ debug. Các thao tác ấy làm thay đổi đồ thị mà ta đang cố đo.

Nếu công cụ xem đối tượng có thể giữ selection hoặc tạo holder riêng, ghi nhận việc đó rồi thực hiện lại trong phiên sạch, không mở công cụ ấy. Một kết quả thay đổi khi bật công cụ là manh mối về hiệu ứng quan sát, chưa phải bằng chứng riêng rằng GC sai.

### 7.4. Khi cần khảo sát ngoài các cạnh đã biết

`DescribeKnownStrongEdges` chỉ biết các field của `UAuditVisitShelf`. Nó không quét subsystem, widget, asset editor, một `FGCObject` tùy biến hay các chủ thể native khác. Tên hàm cố ý có chữ **Known** để không quảng cáo quá khả năng.

Epic công bố `FReferenceChainSearch` trong header `UObject/ReferenceChainSearch.h`; API có cơ chế tìm chuỗi tham chiếu tới đối tượng và in kết quả. Tên overload, mode và mức thông tin thay đổi theo phiên bản, nên cần đối chiếu header của bản engine đang dùng trước khi thêm mã công cụ. [FReferenceChainSearch API — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/UObject/FReferenceChainSearch?application_version=5.5)

Quy trình mở rộng nên là:

1. Dừng tại mốc mà target còn được xác nhận hợp lệ, như B1; không tìm bằng raw pointer đã hết hiệu lực.
2. Ghi định danh target và loại phiên editor/game đang chạy.
3. Chọn cơ chế reference-chain phù hợp đúng engine/build; ghi lại mode và phạm vi tìm.
4. Thu kết quả trước khi sửa; không vừa xóa holder vừa chụp graph rồi trộn hai thời điểm.
5. Với mỗi chain đáng chú ý, đọc từng nút/cạnh từ nơi sống lâu tới target.
6. Xác định cạnh nào trái với chính sách nghiệp vụ, không xóa theo mức độ “có vẻ dư”.
7. Sửa một loại cạnh rồi chạy lại ca tái hiện ban đầu.
8. Chỉ báo “không còn đường này trong phạm vi đã khảo sát”, không suy ra mọi kiểu giữ đều đã được loại bỏ.

Bài không cung cấp một lời gọi API reference-chain cố định giả vờ hoạt động trên mọi UE. Artifact bắt buộc đã đủ tái hiện hai ca bằng kiểm kê cục bộ; công cụ toàn engine là bước mở rộng có kiểm soát khi project thật cần nó.

## 8. Sửa chính sách, không chỉ làm weak trở thành invalid

### 8.1. Ba lựa chọn khác nhau

| Mục tiêu sản phẩm | Chính sách hợp lý để cân nhắc | Đổi lại điều gì? |
| --- | --- | --- |
| Không cần lịch sử sau đóng | Không thêm ticket vào History; dọn đúng cạnh khi đóng | Không thể xem lại object cũ |
| Cần báo cáo của thời điểm đóng | Chụp dữ liệu giá trị, sau đó bỏ object | Báo cáo không tự phản ánh thay đổi về sau |
| Cần truy cập chính object còn sống | Giữ mạnh có giới hạn, mô tả rõ chủ sở hữu và eviction | Phải chấp nhận chi phí và quản lý vòng đời dài hơn |

Không có đáp án “weak luôn đúng”. Đổi History thành `TArray<TWeakObjectPtr<...>>` làm nó không còn đảm bảo giữ dữ liệu; nếu giao diện cam kết lịch sử luôn đọc được thì thay đổi ấy phá hợp đồng.

### 8.2. Phương án snapshot tại lúc đóng

Trong triển lãm, yêu cầu thường là “đọc lại mã lượt và trạng thái đã đóng”, không phải gọi hành vi trên object cũ. Khi ấy có thể giữ một struct dữ liệu:

```cpp
struct FClosedVisitRecord
{
    FGuid InstanceKey;
    FName VisitId = NAME_None;
    bool bWasClosedAtCapture = false;
};
```

Quy trình thiết kế cho bản sản phẩm, **không phải phần thay đổi ngầm trong test ở mục 5**:

1. Đóng ticket đang active.
2. Chụp snapshot khi vẫn đang giữ mạnh ticket và còn trong đoạn đồng bộ.
3. Tạo `FClosedVisitRecord` từ snapshot, thêm vào collection bản ghi.
4. Bỏ các property mạnh tới ticket theo hợp đồng.
5. Reader lịch sử đọc bản ghi, không resolve object.
6. Áp dụng giới hạn số bản ghi riêng; snapshot giá trị cũng có thể tăng bộ nhớ nếu không giới hạn.

Để nghiệm thu bản sửa này, không chỉ kiểm tra ticket có mất sau GC. Còn phải kiểm tra báo cáo giữ đúng Visit ID/key và phản ánh trạng thái đóng của mốc đã chụp, kể cả khi một lượt mới mở.

Đây là quyết định thiết kế của ca triển lãm, không là một cơ chế serialization hay save game do engine tự làm. Muốn lưu qua lần chạy khác cần thiết kế dữ liệu bền vững riêng.

### 8.3. Phương án giữ mạnh có giới hạn

Nếu yêu cầu thực sự cần object lịch sử, ta nên mô tả:

- Chủ thể nào giữ collection.
- Số lượng tối đa và lý do chọn giới hạn.
- Mốc thêm, mốc loại và cách xử lý một ticket vẫn được nơi khác dùng.
- Cách reader nhận biết phiếu đóng.
- Tác động khi chuyển map hoặc đóng game.
- Ca thử xác nhận phần tử bị eviction không còn do **collection này** giữ.

Ví dụ “giữ tối đa 3 ticket đã đóng gần nhất” cần test ít nhất bốn lượt. Sau lượt thứ tư, collection còn đúng ba key mới nhất theo thứ tự đã công bố. Ticket bị loại có thể còn sống do nơi khác giữ; không suy ra eviction thất bại chỉ từ weak valid.

## 9. Lỗi thường gặp và cách sửa

| Triệu chứng / cách làm | Nguyên nhân cần kiểm tra | Hệ quả nếu sửa sai | Hướng xử lý cụ thể |
| --- | --- | --- | --- |
| Active rỗng nhưng B vẫn đọc được | History còn giữ đúng ticket | Kết luận nhầm GC không chạy | In các cạnh đã biết, đối chiếu key, xóa đúng collection nếu yêu cầu cho phép |
| UI vẫn coi B là lượt đang mở | Chỉ xét object valid, bỏ qua bOpen | Cho phép hành vi của phiên đã đóng | Trả Closed riêng, UI không dùng nó như Ready |
| A chưa Missing ngay sau Close | Chưa có mốc thu gom | Chèn delay tùy ý, test dễ chập chờn | Kiểm tra bỏ cạnh ngay; kiểm tra thu gom ở boundary phù hợp chế độ thử |
| Observer tự giữ thêm property mạnh | Công cụ quan sát làm thay đổi quyền giữ | Che được missing nhưng tăng retention | Chỉ giữ weak hoặc dữ liệu giá trị ở observer |
| Dùng raw pointer cũ để ghi tên | Không giữ snapshot tên khi còn hợp lệ | Biến chẩn đoán thành truy cập không an toàn | Ghi chuỗi/key trước, không đọc địa chỉ cũ |
| Gọi IsValid trên địa chỉ bất kỳ | Nhầm kiểm tra UObject hợp lệ với phép dò bộ nhớ | Tin vào một kiểm tra ngoài hợp đồng | Bắt đầu từ weak handle hoặc nguồn tham chiếu có vòng đời được đảm bảo |
| Thay History mạnh thành weak rồi báo đã sửa | Bỏ qua yêu cầu lịch sử luôn sẵn sàng | Mất dữ liệu giao diện cần | Chọn snapshot hoặc retention có giới hạn theo yêu cầu |
| Bỏ Active mà quên thao tác Close | Nhầm giải phóng quyền giữ với kết thúc nghiệp vụ | Holder khác vẫn thấy Ready | Đóng trạng thái trước khi bỏ cạnh do shelf quản lý |
| ClearHistory bị coi như đóng mọi lượt | Hai trách nhiệm bị trộn | Phiếu active vẫn mở nhưng UI báo đã kết thúc | Tài liệu hóa API; dùng ResetAll khi cần cả hai |
| Test chạy trong project bận hoặc PIE | GC sandbox áp lên môi trường khác dự kiến | Kết quả khó giải thích, ảnh hưởng công việc | Dùng project Blank riêng, dừng khi không đạt cổng môi trường |
| Một ca lỗi setup nhưng vẫn đọc tiếp | Không chặn tại cổng tạo fixture | Assertion sau không còn ý nghĩa | Return sớm có guard cleanup, runtime còn lại NOT RUN |
| Weak Missing bị hiểu là chưa từng bind | Trạng thái trả về quá ít cho nhu cầu chẩn đoán | Mất lịch sử nguyên nhân | Ghi sự kiện bind/key lúc hợp lệ; thêm trạng thái ứng dụng nếu cần, không đoán từ Get rỗng |
| Tạo lại phiếu rồi so chỉ Visit ID | Nhãn nghiệp vụ được tái sử dụng | Gán retention của phiếu mới cho phiếu cũ | So instance key và mốc tạo |
| Hết test nhưng shelf còn root | Thiếu đường RemoveFromRoot | Fixture gây ra retention mới | Guard theo phạm vi, không copy guard, rà mọi đường return |
| Bộ nhớ tiến trình không giảm ngay | Khác biệt giữa lifetime object, allocator và số đo | Tuning GC trước khi có bằng chứng | Đo đúng đại lượng, thu graph/reference và số đo theo chu kỳ riêng |
| Công cụ chỉ quét shelf nhưng báo “không ai giữ” | Mở rộng kết luận ngoài phạm vi | Bỏ sót widget/subsystem/holder native | Nêu phạm vi KnownEdges; dùng khảo sát rộng hơn đúng thời điểm |

Mỗi hàng là một hướng điều tra, không phải chẩn đoán tự động. Nếu quan sát thực không khớp fixture, lưu dữ kiện rồi kiểm tra tiền đề trước khi sửa code. Không nhét nhiều “fix” cùng lúc; khi hành vi đổi, bạn sẽ không biết thay đổi nào giải thích kết quả.

## 10. Phân biệt retention, leak và số đo bộ nhớ

### 10.1. Retention ngoài dự kiến là gì?

Trong ca B, yêu cầu thí nghiệm là đóng lượt và không cần giữ object nữa. History tiếp tục giữ ticket trái với mong muốn đó. Ta gọi đây là **retention ngoài dự kiến trong hợp đồng của fixture**.

Chỉ từ một ticket còn sống chưa thể kết luận bộ nhớ tăng vô hạn. Nếu chương trình chỉ giữ một object có giới hạn và đó là chủ ý, vấn đề có thể là yêu cầu hoặc tên API chưa rõ, không phải memory leak.

### 10.2. Không lấy resident memory làm phép đo thay thế

Sau khi ticket không còn resolve được, bộ nhớ tiến trình không nhất thiết giảm tức thì theo đúng kích thước ticket. Allocator, cache và các hệ thống khác có hành vi riêng. Fixture chỉ kiểm tra vòng đời của hai instance và các tham chiếu đã thiết kế; nó không là benchmark bộ nhớ hay công cụ đo giải phóng trang nhớ cho hệ điều hành.

Một báo cáo đúng nên viết:

> Sau khi bỏ History và đi qua boundary của sandbox, observer của instance B trả Missing. Trong phạm vi test, đường giữ của shelf đã được loại bỏ.

Không viết:

> Đã chứng minh toàn bộ game không còn leak và RAM sẽ giảm ngay.

## 11. Bài thực hành độc lập

Làm trên giấy trước; chỉ tích hợp phần mở rộng nếu đã hiểu hợp đồng và điều kiện sandbox. Mỗi bài là một tình huống riêng, không cộng dồn đầu vào với bài khác.

### Bài 1. Đếm cạnh, không đếm địa chỉ

Một shelf đang được giữ sống có ba field:

- ActiveTicket trỏ ticket K.
- History có hai phần tử, cả hai đều trỏ ticket K.
- Observer chỉ giữ weak tới K.

Sau khi bỏ Active và xóa một phần tử History, hãy cho biết còn bao nhiêu cạnh mạnh từ shelf tới K. Reader có bắt buộc Missing ngay không? Nêu thao tác tối thiểu còn phải xét trước khi dự đoán K không còn do shelf giữ.

### Bài 2. Closed không phải Missing

Một phiếu còn được lịch sử giữ, snapshot có key K1, Visit ID V1, bOpen false. UI chỉ kiểm tra reader khác Missing rồi bật nút “Tiếp tục chuyến tham quan”.

Hãy xác định lỗi hợp đồng và đề xuất điều kiện bật nút. Nếu sản phẩm muốn mở lượt mới từ lịch sử, có nên đổi bOpen của phiếu cũ ngay trong UI không? Nêu một API ở mức ý tưởng, không cần viết Blueprint.

### Bài 3. Báo cáo lịch sử không cần object

Yêu cầu mới: lịch sử chỉ cần Visit ID và trạng thái đã đóng; nó phải đọc được sau khi ticket runtime không còn. Chọn giữa collection weak, collection mạnh vô hạn và bản ghi giá trị có giới hạn.

Viết trình tự tối đa sáu bước tại lúc đóng lượt. Nêu một tiêu chí chứng minh chức năng lịch sử vẫn đúng, ngoài việc observer trở thành Missing.

### Bài 4. Một kết quả test lệch dự đoán

Ca A đã bỏ Active, History bằng 0, sau boundary observer vẫn trả Closed trong một project không còn Blank. Một công cụ debug mới được thêm có field giữ ticket.

Hãy viết giả thuyết và hai lần thử đối chiếu có kiểm soát. Bạn có được kết luận engine thu gom sai chỉ từ lần đầu không? Chỉ ra dữ liệu cần giữ trong báo cáo.

### Bài 5. Output lỗi có dữ liệu cũ

Một phiên bản reader không reset OutSnapshot. Lần đầu trả Ready của ticket K1. Lần hai trả Missing nhưng OutSnapshot vẫn chứa K1, V1, bOpen true.

Hãy nêu nguy cơ cho caller và sửa quy tắc output. Có cần giữ ticket K1 sống để giải quyết lỗi này không? Phân biệt lỗi dữ liệu output với lỗi quyền giữ.

### Bài 6. Lựa chọn một mốc kiểm tra

Bạn muốn đưa observer vào UI chạy bình thường, không dùng GC thủ công. Một người đề xuất “sau Close chờ 0,2 giây rồi assert weak invalid”.

Hãy giải thích vì sao tiêu chí này không ổn định. Viết lại hai tiêu chí: một cho kết thúc nghiệp vụ ngay, một cho quan sát vòng đời không hứa thời hạn. Nêu rõ bài kiểm tra nào cần thuộc sandbox thay vì gameplay.

## 12. Câu hỏi tự kiểm tra

1. Vì sao một phiếu có thể trả Closed sau GC mà không mâu thuẫn với việc Active đã rỗng?
2. Observer có cần UPROPERTY mạnh để đọc được ticket trong mọi lần gọi không? Mục tiêu của observer ở bài là gì?
3. Một snapshot còn key của phiếu đã mất có tự giữ UObject sống không?
4. Vì sao chỉ số History bằng 0 không chứng minh mọi nơi trong engine đã bỏ ticket?
5. Có thể dùng tên Visit ID thay instance key trong phép đối chiếu hai lần tạo khác nhau không?
6. Điều gì khiến việc giữ raw pointer qua GC rồi dùng để ghi log không phù hợp quy trình an toàn?
7. RemoveFromRoot của guard có đồng nghĩa object được delete ngay tại dòng đó không?
8. Cần làm gì khi build thất bại trước khi test được đăng ký?
9. Thay mọi holder mạnh thành weak có phải cách sửa retention mà không thay yêu cầu sản phẩm không?
10. Kết quả của fixture có chứng minh game không còn memory leak và CPU/RAM tối ưu chưa?

## 13. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án Bài thực hành 1–3</summary>

**Bài 1.** Còn một phần tử History, tức còn một cạnh mạnh từ container tới K; việc hai phần tử từng cùng trỏ một địa chỉ không biến chúng thành một ô cần xóa duy nhất. Reader không bắt buộc Missing: còn cạnh giữ, và ngay cả khi bỏ nốt cạnh ấy thì việc bỏ cạnh cũng khác mốc thu gom. Cần xét phần tử History còn lại, các holder khác ngoài shelf nếu có và boundary phù hợp trước khi so trạng thái weak.

**Bài 2.** Điều kiện “khác Missing” gộp Closed với Ready. Nút tiếp tục chỉ bật khi hợp đồng cho phép thao tác trên phiên đang mở, ở đây là reader bằng Ready. UI không tự sửa phiếu cũ để mở lại; một API như RequestNewVisitFromRecord có thể tạo lượt mới với key mới sau validation, giữ bản ghi lịch sử cũ bất biến. Mở lượt mới và tiếp tục lượt cũ là hai ý nghĩa cần quyết định riêng.

**Bài 3.** Chọn bản ghi giá trị có giới hạn. Một trình tự hợp lý: xác nhận ticket active, đóng nó, chụp snapshot đồng bộ khi vẫn được giữ, thêm bản ghi cần thiết, áp dụng giới hạn bản ghi, bỏ các cạnh object theo chính sách. Cần kiểm tra lịch sử vẫn trả đúng Visit ID/trạng thái của thời điểm đóng sau khi runtime ticket không còn, và lượt mới không làm thay đổi bản ghi cũ. Collection weak không đảm bảo dữ liệu còn; mạnh vô hạn giữ nhiều hơn yêu cầu.

</details>

<details>
<summary>Đáp án Bài thực hành 4–6</summary>

**Bài 4.** Giả thuyết: công cụ mới tạo đường giữ ngoài các field của shelf. Lần đối chiếu thứ nhất dùng cùng đầu vào nhưng không mở/tạo holder của công cụ; lần thứ hai bật nó với cách giữ đã mô tả, trong môi trường thử riêng. Ghi key, boundary, trạng thái tool, hàng reference-chain hoặc field thực sự giữ và kết quả reader. Nếu chỉ thấy thay đổi hành vi thì đó là manh mối; cần chỉ ra cạnh trước khi khẳng định nguyên nhân. Không đủ cơ sở kết luận engine sai từ lần đầu.

**Bài 5.** Caller có thể tiếp tục hiển thị hoặc xử lý dữ liệu của lượt trước dù trạng thái mới báo Missing. Reset snapshot ngay đầu hàm, rồi chỉ điền dữ liệu khi resolve thành công; caller vẫn phải xét enum trả về. Không cần giữ K1 sống để sửa lỗi output. Quyền giữ quyết định object có thể tồn tại, còn quy tắc reset quyết định dữ liệu đầu ra của một lần gọi thất bại.

**Bài 6.** Thời gian chờ đoán không phải lịch GC và phụ thuộc môi trường. Tiêu chí đồng bộ: sau Close, shelf hết active và phiếu không còn được coi là Ready theo hợp đồng đóng. Tiêu chí quan sát: ghi trạng thái weak tại mốc quan sát, chấp nhận “chưa quan sát thu gom”, không gắn deadline 0,2 giây. Test có GC toàn cục để kiểm tra giả thuyết phải ở sandbox đủ điều kiện, không là logic UI hay một callback gameplay.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–10</summary>

1. History là đường mạnh độc lập; Active chỉ là một field. Closed diễn đạt trạng thái nghiệp vụ của instance vẫn được giữ.
2. Không. Mục tiêu là quan sát không thay quyền giữ; reader phải chấp nhận Missing thay vì giữ đích sống để tránh kết quả ấy.
3. Không, snapshot của fixture chỉ chứa FGuid, FName và bool. Không có tham chiếu UObject trong dữ liệu đó.
4. Nó chỉ nói về một container trên một shelf. Widget, subsystem, holder native hoặc công cụ khác có thể nằm ngoài phạm vi hàm kiểm kê.
5. Không nếu muốn chứng minh cùng instance. Nhãn nghiệp vụ có thể lặp lại; key và mốc tạo giúp phân biệt hai đời phiếu.
6. Raw pointer cũ không tự thành một handle an toàn cho chẩn đoán. Bài dùng weak resolve tại điểm đọc hoặc chuỗi/key đã chụp khi hợp lệ, không thử truy cập địa chỉ cũ.
7. Không. Nó bỏ một nguyên nhân giữ root; các đường khác và quy trình thu gom vẫn cần được xét. Guard không thực hiện delete.
8. Lưu lỗi đầu tiên, sửa cấu trúc/include/macro hoặc cấu hình phù hợp rồi build lại. Runtime vẫn NOT RUN; không viết output thành công giả.
9. Không. Thay loại holder có thể làm lịch sử hoặc công việc cần object mất bảo đảm. Phải chọn chính sách theo chức năng và kiểm tra cả đầu ra sản phẩm.
10. Chưa. Fixture chỉ kiểm tra các instance, đường giữ và nhánh reader trong phạm vi đã nêu; không thay Content QA, profiling, khảo sát leak toàn game hoặc thử nghiệm nền tảng.

</details>

## 14. Checklist nghiệm thu

- [ ] Nêu rõ yêu cầu nào cho phép giữ ticket và mốc nào chấm dứt quyền dùng.
- [ ] Phân biệt Missing, Closed và Ready trong API cùng caller.
- [ ] Xác nhận observer không tạo holder mạnh ngoài ý muốn.
- [ ] Đọc TryRead và chỉ ra reset output trước mọi nhánh trả về.
- [ ] Chỉ ra hai đường Active/History tới ticket B và đường root giữ shelf.
- [ ] Chạy ca A/B độc lập, đối chiếu đúng key và Visit ID.
- [ ] Ghi mốc trước/sau GC riêng; không assert thu hồi ngay sau gán null.
- [ ] Không giữ raw pointer qua mốc GC hoặc dereference địa chỉ cũ để ghi log.
- [ ] Dùng project sandbox riêng; không áp GC thủ công vào phiên công việc hoặc gameplay.
- [ ] Kiểm tra guard cân bằng root trên mọi đường thoát.
- [ ] Lưu observed, expected, phiên bản và trạng thái NOT RUN/FAIL/PASS riêng.
- [ ] Khi sửa History, kiểm tra cả tính đúng của lịch sử chứ không chỉ trạng thái weak.
- [ ] Mô tả rõ giới hạn của KnownEdges và không kết luận thay cho toàn bộ engine.
- [ ] Không lấy resident memory chưa giảm làm bằng chứng duy nhất về nguyên nhân retention.

## 15. Tài liệu tham khảo chính thức

1. [Object Pointers — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6): đối chiếu mục đích property TObjectPtr và observer TWeakObjectPtr; không dùng bảng con trỏ như một thay thế cho hợp đồng sản phẩm.
2. [Unreal Object Handling — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-object-handling-in-unreal-engine?application_version=5.6): mô hình root/reference graph; phân biệt tham chiếu được engine biết và raw pointer không được theo dõi.
3. [TWeakObjectPtr API — Unreal Engine 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Core/UObject/TWeakObjectPtr?application_version=5.5): tra Get, Reset và các phép kiểm tra trạng thái theo phiên bản. Bài không dựa vào việc so một weak rỗng với một weak từng có đích để suy ra nguyên nhân.
4. [CollectGarbage API — trang hiện hành](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/CollectGarbage?lang=en-US): tra KeepFlags và full purge. Kiểm tra header UObjectGlobals.h của engine thực trước khi tích hợp sandbox.
5. [UObjectBaseUtility API — trang hiện hành](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/UObjectBaseUtility): tra AddToRoot/RemoveFromRoot; guard của bài chỉ cân bằng đúng phạm vi test.
6. [Write C++ Tests — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/write-cplusplus-tests-in-unreal-engine?application_version=5.6): cấu trúc Simple Automation Test, tên đăng ký và vị trí tệp test; không lấy ví dụ tài liệu thay cho log build của fixture.
7. [FReferenceChainSearch API — Unreal Engine 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/UObject/FReferenceChainSearch?application_version=5.5): tra header, constructor, chuỗi tìm được và khả năng in kết quả. Đây là nhánh 5.5, không sao chép overload/mode sang engine khác mà bỏ qua header đang dùng.

Các trang CollectGarbage và UObjectBaseUtility không ghim phiên bản hiện hiển thị UE 5.9; chúng hỗ trợ tra hợp đồng API, không chứng nhận fixture nhắm 5.6 đã được build. Toàn bộ tình huống triển lãm, hợp đồng shelf/observer, bảng kỳ vọng và bài tập là thiết kế học tập của bài; chúng chưa trở thành kết quả runtime chỉ vì có liên kết tài liệu.
