# Dọn timer, delegate và công việc đang chờ khi đối tượng kết thúc

> **Trọng tâm bài học:** Kết thúc một phiên sử dụng không đồng nghĩa object đã bị GC thu hồi, và yêu cầu hủy không đồng nghĩa callback đã biến mất. **Nguyên tắc cốt lõi:** Chặn quyền ghi trước, gỡ từng nguồn phát công việc sau, rồi chỉ chấp nhận kết quả còn thuộc đúng phiên và đúng yêu cầu hiện hành.

## Mục tiêu học tập

Sau bài học, bạn cần làm được các việc sau:

1. Phân biệt ngừng phiên nghiệp vụ, ngừng nguồn callback và thu hồi bộ nhớ.
2. Lưu đúng handle của timer và delegate để gỡ đúng đăng ký do mình sở hữu.
3. Dọn dẹp trong `EndPlay` mà không phụ thuộc destructor hoặc thời điểm GC.
4. Thiết kế công việc native có hủy hợp tác, không đọc `UObject` trên background thread.
5. Chặn kết quả cũ bằng weak target, trạng thái phiên, số thế hệ và định danh job.
6. Viết tiêu chí kiểm chứng phân biệt kết quả kỳ vọng với quan sát thực tế.

## 1. Bối cảnh và phạm vi

Trong chương **UObject và bộ nhớ** của module Unreal Engine với Blueprint và C++, bài này đặt việc dọn dẹp vào ranh giới gameplay cụ thể. Bạn sẽ thiết kế một bảng thông tin của triển lãm ảo: bảng có timer cập nhật nhịp, đăng ký sự kiện từ trung tâm triển lãm và gửi một phép tính native ngắn ra background task.

Ví dụ chỉ xử lý một World, một game thread và các tác vụ tính toán hữu hạn. Không có HTTP, đọc đĩa, tải asset, replication, plugin hot-unload hoặc UMG. Những hệ thống đó có thêm hợp đồng riêng; một lá cờ cancel trong bài không thay thế API đóng kết nối hay chính sách shutdown của chúng.

**Mức xác minh:** Bộ mã và kịch bản dưới đây là tài liệu để tích hợp và kiểm tra. Chưa có phiên Unreal Editor, UHT, compiler hay PIE nào được chạy trong quá trình soạn bài. Các bảng dùng từ “kỳ vọng” là yêu cầu kiểm chứng, không phải log đã đo.

## 2. Ba thời điểm phải tách riêng

### 2.1. Object không còn phục vụ phiên hiện tại

Người chơi đóng một bảng thông tin nhưng Actor của bảng vẫn ở level. Khi đó `IsValid(Panel)` có thể vẫn đúng, song bảng đã không được phép nhận thêm kết quả. Nếu callback chỉ kiểm tra pointer hợp lệ rồi sửa dữ liệu, nó có thể mở lại trạng thái vừa đóng.

Đây là ranh giới **nghiệp vụ**. Ta biểu diễn bằng `bAccepting` và một số thế hệ phiên. Một object còn tồn tại không đương nhiên còn quyền nhận mọi kết quả từ quá khứ.

### 2.2. Các nguồn phát công việc đã được ngắt

Timer không còn cần gọi bảng. Bảng không còn cần nghe sự kiện từ hub. Job cũ không còn cần tiếp tục tính nếu có thể dừng sớm. Đây là ranh giới **đăng ký và thực thi**.

Dọn nguồn giúp tránh chi phí vô ích và giảm số callback có thể xuất hiện. Tuy nhiên, nó không thay thế kiểm tra ở điểm nhận: một công việc đã hoàn thành và đã xếp callback về game thread có thể đi trước yêu cầu hủy.

### 2.3. Bộ nhớ được thu hồi

GC thu hồi `UObject` theo cơ chế của engine, không theo kỳ vọng “vừa đóng UI thì con trỏ phải null”. Epic mô tả `EndPlay` được gọi ở nhiều đường kết thúc gameplay, còn các bước hủy bộ nhớ diễn ra sau; tài liệu cũng lưu ý có tình huống Actor đã EndPlay nhưng chưa bị hủy hẳn. Vì vậy, dọn gameplay phải có ranh giới rõ ràng, không chờ destructor. [Actor Lifecycle — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6)

Ba câu hỏi khi review một callback:

| Câu hỏi | Ví dụ kiểm tra | Điều chưa chứng minh |
| --- | --- | --- |
| Target còn truy cập được không? | Resolve weak pointer trên game thread | Target còn mở phiên |
| Phiên còn nhận kết quả không? | `bAccepting` và epoch | Đây là yêu cầu mới nhất |
| Kết quả thuộc job hiện hành không? | Cùng shared job, epoch và request ID | Phép tính đã hoàn tất hợp lệ |
| Payload đạt hợp đồng không? | Không cancel, đủ số hạng, tổng đúng | Mọi hệ thống ngoài ví dụ cũng an toàn |

## 3. Kiểm kê tài nguyên trước khi viết cleanup

Một bảng teardown nhỏ thường hữu ích hơn một hàm tên `CleanupEverything` không có danh sách sở hữu.

| Tài nguyên | Ai tạo/đăng ký? | Dữ liệu để dọn | Cách dọn trong bài |
| --- | --- | --- | --- |
| Timer nhịp của bảng | Bảng | `PulseTimer` | `ClearTimer` rồi invalidate handle |
| Đăng ký native multicast tại hub | Bảng đăng ký, hub giữ danh sách | Weak hub + `RevisionHandle` | Remove đúng handle, reset handle |
| Công việc tính tổng | Bảng gửi task | `ActiveWork` | Đặt cancel token rồi bỏ quyền giữ của bảng |
| Completion đã xếp về game thread | Task | Weak panel + bản sao shared work | Không giả có thể rút; kiểm tra tại điểm commit |
| Dữ liệu gameplay đang hiển thị | Bảng | Counters, revision, sum | Chỉ ghi nếu qua cổng commit |

Có hai lưu ý về ownership:

- Sở hữu một đăng ký không có nghĩa sở hữu publisher. Bảng được gỡ đăng ký của chính nó, không được gọi `Clear()` lên toàn bộ delegate của hub để xóa luôn listener khác.
- Bỏ `ActiveWork` không có nghĩa token native đã bị xóa. Task và completion đang giữ những bản sao shared pointer; đó là chủ ý để token không chết khi task còn đọc.

## 4. Timer: hủy lịch gọi, không hoàn tác việc đã làm

Epic cung cấp timer handle để quản lý lịch gọi và `ClearTimer` để xóa timer đó; `ClearAllTimersForObject` áp dụng cho timer gắn với object tương ứng. Tài liệu Gameplay Timers cũng chỉ rõ giới hạn thread của timer manager. Trong bài, ta dùng World timer manager trên game thread và lưu một handle tường minh. [Gameplay Timers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-timers-in-unreal-engine?application_version=5.6)

Ví dụ tối thiểu:

```cpp
GetWorldTimerManager().SetTimer(
    PulseTimer,
    this,
    &AGalleryLifetimePanel::OnPulse,
    0.25f,
    true);

// Khi đóng phiên:
GetWorldTimerManager().ClearTimer(PulseTimer);
```

Hai dòng này không có nghĩa:

- Mọi loại công việc bất đồng bộ của bảng đều được hủy.
- Các thay đổi mà `OnPulse` đã thực hiện sẽ được hoàn tác.
- Mọi lambda ở đâu đó có capture `this` đều được timer manager nhận diện như một binding theo object.
- Pause tương đương teardown. Pause giữ một lịch có thể tiếp tục; đóng phiên là ngừng ý định sử dụng.

Nếu chọn lambda cho timer, vẫn phải lưu và clear handle tương ứng. Đừng suy luận rằng việc lambda có một biến `this` bên trong tạo ra cùng hợp đồng liên kết object như overload member-function. Kiểm kê callback theo **cách đăng ký thực tế**, không theo nội dung mà người đọc nhìn thấy trong thân lambda.

## 5. Delegate: gỡ đúng đăng ký, đúng publisher

Ví dụ dùng native multicast delegate, không dùng dynamic multicast. Epic nêu `AddUObject` tạo binding có tham chiếu yếu đến UObject; `Remove` gỡ một binding, và thứ tự multicast không phải hợp đồng thực thi. Vì vậy, ta lưu `FDelegateHandle`, gỡ trên đúng hub và không dựa vào thứ tự listener. [Multicast Delegates — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/multicast-delegates-in-unreal-engine?application_version=5.6)

Mô hình cần nhớ:

```text
Hub còn sống
  └─ danh sách RevisionChanged
      ├─ handle của Bảng A
      ├─ handle của Bảng B
      └─ listener khác

Bảng A đóng:
  Remove(handle của A)
  Không Clear() toàn bộ danh sách
```

Weak binding giúp xử lý một phần lifetime của target, nhưng không biết bảng đã bị đóng về mặt nghiệp vụ. Bảng A còn valid và đóng phiên vẫn cần unbind. Nếu nó đăng ký thêm mỗi lần mở mà không gỡ lần trước, một event có thể gây nhiều tác dụng.

Giữ weak pointer đến hub cho phép teardown thử tìm publisher mà không cố giữ nó sống. Nếu hub đã kết thúc và không còn truy cập được, bảng chỉ reset handle cục bộ. Nếu hub đã tự clear danh sách trong EndPlay, việc bảng không tìm thấy binding cũ không phải lỗi cần “sửa” bằng cách tạo lại publisher.

Không trộn cú pháp của hai họ delegate:

| Loại được chọn | Đăng ký minh họa | Gỡ minh họa |
| --- | --- | --- |
| Native multicast của bài | `AddUObject` trả handle | `Remove(Handle)` |
| Dynamic multicast ở thiết kế khác | Thường dùng các macro binding dynamic phù hợp | Dùng API dynamic tương ứng |
| Lambda/native raw trong thiết kế khác | Có hợp đồng capture/lifetime riêng | Lưu handle và tự chịu trách nhiệm lifetime |

## 6. Công việc đang chờ: cancellation có nhiều mức

Ta không dùng từ “hủy” cho mọi việc sau đây như thể chúng tương đương.

1. **Ngừng gửi mới:** Sau đóng phiên, `RequestPreview` phải trả false.
2. **Yêu cầu dừng sớm:** Job đang tính đọc token và có thể thoát vòng lặp.
3. **Bỏ kết quả:** Completion cũ tới nơi nhưng bị cổng commit từ chối.
4. **Chờ đã kết thúc thật:** Cần một cơ chế hoàn tất/drain/join phù hợp; ví dụ này không làm việc đó trong EndPlay.
5. **Hoàn tác side effect:** Nếu đã ghi dữ liệu ra hệ thống khác, cancel token không tự đảo ngược thao tác.

Bài chỉ thực hiện ba mức đầu. Một phép tính thuần dữ liệu, ngắn và hữu hạn được dùng để tránh che giấu các vấn đề HTTP, file handle hoặc engine resource trong một ví dụ nhỏ.

### 6.1. Hai hop có chủ ý

API `AsyncTask` nhận thread đích và callable để gửi công việc lên Task Graph. Trang API được đối chiếu ở đây hiển thị UE 5.5; header công bố là `Async/Async.h`. Khi dùng project phiên bản khác, cần đối chiếu chữ ký trong engine thực tế, không ghi rằng bài đã build trên phiên bản ấy. [AsyncTask API — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Core/Async/AsyncTask?application_version=5.5)

Thiết kế của bài:

```text
Game thread:
  snapshot số liệu + tạo token + tạo weak target
        ↓
Background task:
  chỉ tính số nguyên + đọc cancel atomic
        ↓
Game-thread completion:
  resolve weak target → kiểm tra phiên/job → commit hoặc bỏ
```

Background lambda không gọi `GetWorld`, không log qua Actor, không resolve weak pointer, không đọc `bAccepting` và không chạm component. Nó chỉ truyền một bản sao weak pointer tới lambda game thread.

### 6.2. Hai hệ quản lý bộ nhớ không thay nhau

`TWeakObjectPtr` là observer UObject, không giữ target sống; việc resolve/check hợp lệ phải đúng bối cảnh sử dụng. Bài chỉ resolve nó khi đã về game thread. [Object Pointers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6)

Token job là một struct C++ thường, nên dùng `TSharedPtr` ở chế độ `ESPMode::ThreadSafe`. Các bản sao shared pointer bảo vệ lifetime token, không bảo vệ tùy ý các field bên trong; field ghi qua thread dùng atomic. Không bọc Actor trong `TSharedPtr`. Đây là hai hệ lifetime khác nhau. [Smart Pointers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/smart-pointers-in-unreal-engine?application_version=5.6)

Trong mã, mỗi lambda capture **bản sao** của shared pointer. Không có background thread cùng reset chính biến member `ActiveWork` của Actor. Counter dùng để quản lý ownership an toàn không biến toàn bộ payload thành một object thread-safe.

## 7. Hợp đồng sản phẩm: bảng triển lãm tự đóng phiên

### 7.1. Yêu cầu

Tạo hai lớp:

- `AGalleryRevisionHub`: phát số revision tăng dần cho những bảng đang nghe.
- `AGalleryLifetimePanel`: mở/đóng phiên, tăng pulse theo timer và tính bản xem trước khi được yêu cầu.

Một bản xem trước là tổng từ 1 tới 200.000:

```text
ExpectedTerms = 200000
ExpectedSum   = 200000 × 200001 / 2
              = 20000100000
```

Dùng số nguyên 64-bit cho tổng. Job không có trạng thái UObject, không tạo asset và không cập nhật World.

### 7.2. Các bất biến

1. Khi `bAccepting=false`, không tăng pulse, không nhận revision mới và không tăng số lần áp dụng completion.
2. Mở lại cùng Actor tạo thế hệ phiên mới; kết quả phiên cũ không được ghi vào phiên mới.
3. Trong một phiên, yêu cầu mới thay thế yêu cầu cũ; kết quả job cũ không được thắng job mới.
4. StopSession gọi lặp không tạo thêm timer hoặc binding, không crash vì handle đã rỗng.
5. Mỗi phiên chỉ có tối đa một `ActiveWork` thuộc quyền giữ của bảng; một task cũ có thể còn chạy độc lập tới điểm dừng.
6. Có thể còn completion cũ, nhưng nó không có quyền commit.
7. Đóng bảng A không xóa timer hay listener thuộc bảng B.
8. Không chờ background task bằng cách block game thread trong EndPlay.

“Số lần áp dụng” không nhất thiết bằng số lần gửi: yêu cầu bị thay thế, bị cancel hoặc bị đóng phiên có thể không được áp dụng.

### 7.3. Thứ tự teardown

```mermaid
flowchart TD
    A["Đóng phiên hoặc EndPlay"] --> B["Chặn tiếp nhận kết quả"]
    B --> C["Đổi thế hệ phiên"]
    C --> D["Yêu cầu cancel job đang giữ"]
    D --> E["Bỏ ActiveWork của bảng"]
    E --> F["Clear timer bằng handle"]
    F --> G["Gỡ delegate trên hub nếu còn truy cập được"]
    G --> H["Reset các handle và weak hub"]
    H --> I["Bảng không còn quyền nhận kết quả cũ"]
    I -.->|"Completion có thể tới muộn"| K
    J["Task cũ hoàn tất"] --> K["Completion về game thread"]
    K --> L{"Weak target còn truy cập được?"}
    L -->|Không| M["Bỏ kết quả"]
    L -->|Có| N{"Đúng phiên và đúng job hiện tại?"}
    N -->|Không| M
    N -->|Có| O{"Payload đủ và không cancel?"}
    O -->|Không| M
    O -->|Có| P["Áp dụng kết quả"]
```

Điểm đầu không phải `ClearTimer` mà là chặn quyền nhận. Nếu một nguồn khác có thể gọi đồng bộ trong lúc gỡ đăng ký, trạng thái nghiệp vụ đã đóng từ trước. Fixture không tạo reentrant event trong cleanup, nhưng thứ tự này giữ ý định đọc được khi mở rộng.

## 8. Sản phẩm mẫu: bảng triển lãm tự đóng phiên

### 8.1. Chuẩn bị tích hợp

Ví dụ dùng module game tên `GalleryLifetime`, do đó macro export là `GALLERYLIFETIME_API`. Đổi macro theo module thực tế của project, không giữ nguyên chỉ vì đó là tên trong bài.

Các dependency thông dụng cần có là `Core`, `CoreUObject` và `Engine`. Hai Actor vô hình, không cần mesh, Widget hay asset bên ngoài. Mọi tên header, tên lớp và include generated phải khớp.

Đặt `.generated.h` cuối danh sách include trong header UCLASS. Không ghi các struct token/result thành UPROPERTY: chúng là dữ liệu native riêng của mã, không phải UObject.

```text
GalleryRevisionHub.h
GalleryRevisionHub.cpp
GalleryLifetimePanel.h
GalleryLifetimePanel.cpp
```

### 8.2. GalleryRevisionHub.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GalleryRevisionHub.generated.h"

DECLARE_MULTICAST_DELEGATE_OneParam(
    FGalleryRevisionChanged,
    int32);

UCLASS()
class GALLERYLIFETIME_API AGalleryRevisionHub : public AActor
{
    GENERATED_BODY()

public:
    AGalleryRevisionHub();

    UFUNCTION(BlueprintCallable, Category = "Gallery|Lifetime")
    bool PublishNextRevision();

    bool CanPublish() const
    {
        return bCanPublish;
    }

    FGalleryRevisionChanged& OnRevisionChanged()
    {
        return RevisionChanged;
    }

protected:
    virtual void BeginPlay() override;

    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    FGalleryRevisionChanged RevisionChanged;

    UPROPERTY(Transient, VisibleInstanceOnly, Category = "Gallery|Lifetime")
    int32 CurrentRevision = 0;

    bool bCanPublish = false;
};
```

### 8.3. GalleryRevisionHub.cpp

```cpp
#include "GalleryRevisionHub.h"

AGalleryRevisionHub::AGalleryRevisionHub()
{
    PrimaryActorTick.bCanEverTick = false;
}

void AGalleryRevisionHub::BeginPlay()
{
    Super::BeginPlay();

    CurrentRevision = 0;
    bCanPublish = true;
}

bool AGalleryRevisionHub::PublishNextRevision()
{
    check(IsInGameThread());

    if (!bCanPublish || CurrentRevision == MAX_int32)
    {
        return false;
    }

    ++CurrentRevision;
    RevisionChanged.Broadcast(CurrentRevision);
    return true;
}

void AGalleryRevisionHub::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    check(IsInGameThread());

    bCanPublish = false;

    // Hub owns the whole publisher list at its own lifecycle boundary.
    RevisionChanged.Clear();

    Super::EndPlay(EndPlayReason);
}
```

Hub chỉ clear toàn bộ danh sách khi **chính hub** kết thúc gameplay. Đó không phải quyền mà từng panel được dùng khi panel đóng một phiên.

API `OnRevisionChanged` trả delegate native để đăng ký trong C++. Nó không được expose trực tiếp thành event dispatcher Blueprint. Blueprint chỉ gọi `PublishNextRevision`; C++ panel nhận thông báo.

### 8.4. GalleryLifetimePanel.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TimerManager.h"
#include "Templates/SharedPointer.h"
#include "UObject/WeakObjectPtrTemplates.h"
#include "GalleryLifetimePanel.generated.h"

class AGalleryRevisionHub;
struct FGalleryPendingWork;
struct FGalleryWorkResult;

UCLASS()
class GALLERYLIFETIME_API AGalleryLifetimePanel : public AActor
{
    GENERATED_BODY()

public:
    AGalleryLifetimePanel();

    UFUNCTION(BlueprintCallable, Category = "Gallery|Lifetime")
    bool StartSession(AGalleryRevisionHub* InHub);

    UFUNCTION(BlueprintCallable, Category = "Gallery|Lifetime")
    void StopSession();

    UFUNCTION(BlueprintCallable, Category = "Gallery|Lifetime")
    bool RequestPreview();

    UFUNCTION(BlueprintPure, Category = "Gallery|Lifetime")
    FString DescribeSession() const;

protected:
    virtual void BeginPlay() override;

    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    void OnPulse();
    void OnHubRevision(int32 Revision);
    void CancelActiveWork();

    void AcceptCompletion(
        const TSharedPtr<FGalleryPendingWork, ESPMode::ThreadSafe>& Work,
        const FGalleryWorkResult& Result);

    FTimerHandle PulseTimer;
    FDelegateHandle RevisionHandle;
    TWeakObjectPtr<AGalleryRevisionHub> BoundHub;

    TSharedPtr<FGalleryPendingWork, ESPMode::ThreadSafe> ActiveWork;

    bool bAccepting = false;
    bool bEndPlayReached = false;

    uint64 SessionEpoch = 0;
    uint64 RequestSequence = 0;
    uint64 LastAppliedSum = 0;

    int32 PulseCount = 0;
    int32 AppliedCompletions = 0;
    int32 LastHubRevision = 0;
};
```

Blueprint gọi API thay vì sửa member lifetime. `DescribeSession` chỉ dành cho quan sát trên game thread, không phải giao thức save/replication.

### 8.5. GalleryLifetimePanel.cpp: dữ liệu native và cổng commit

```cpp
#include "GalleryLifetimePanel.h"

#include "Async/Async.h"
#include "Engine/World.h"
#include "GalleryRevisionHub.h"

#include <atomic>

struct FGalleryPendingWork
{
    FGalleryPendingWork(uint64 InEpoch, uint64 InRequest)
        : Epoch(InEpoch)
        , Request(InRequest)
    {
    }

    const uint64 Epoch;
    const uint64 Request;
    const uint32 Terms = 200000;

    std::atomic<bool> bCancel { false };
};

struct FGalleryWorkResult
{
    uint64 Sum = 0;
    uint32 CompletedTerms = 0;
    bool bCancelled = false;
};

namespace GalleryLifetime
{
    constexpr bool CanCommit(
        bool bAccepting,
        bool bSameWork,
        bool bCancelled,
        uint64 CurrentEpoch,
        uint64 ResultEpoch,
        uint64 CurrentRequest,
        uint64 ResultRequest)
    {
        return bAccepting
            && bSameWork
            && !bCancelled
            && CurrentEpoch == ResultEpoch
            && CurrentRequest == ResultRequest;
    }

    static_assert(
        CanCommit(true, true, false, 4, 4, 8, 8),
        "Current work should pass the identity gate.");

    static_assert(
        !CanCommit(false, true, false, 4, 4, 8, 8),
        "A closed session must reject the result.");

    static_assert(
        !CanCommit(true, true, false, 5, 4, 8, 8),
        "An old session must not commit into a new session.");

    static_assert(
        !CanCommit(true, false, false, 4, 4, 9, 8),
        "A superseded work item must not commit.");

    static_assert(
        !CanCommit(true, true, true, 4, 4, 8, 8),
        "Cancelled work must not commit.");
}

AGalleryLifetimePanel::AGalleryLifetimePanel()
{
    PrimaryActorTick.bCanEverTick = false;
}

void AGalleryLifetimePanel::BeginPlay()
{
    Super::BeginPlay();

    bEndPlayReached = false;
    StopSession();
}

bool AGalleryLifetimePanel::StartSession(
    AGalleryRevisionHub* InHub)
{
    check(IsInGameThread());

    UWorld* World = GetWorld();

    // Validate before disturbing an already-open session.
    if (bEndPlayReached
        || !HasActorBegunPlay()
        || World == nullptr
        || !IsValid(InHub)
        || InHub->GetWorld() != World
        || !InHub->CanPublish()
        || SessionEpoch >= MAX_uint64 - 1)
    {
        return false;
    }

    StopSession();
    ++SessionEpoch;

    RequestSequence = 0;
    LastAppliedSum = 0;
    PulseCount = 0;
    AppliedCompletions = 0;
    LastHubRevision = 0;

    BoundHub = InHub;
    bAccepting = true;

    RevisionHandle = InHub->OnRevisionChanged().AddUObject(
        this,
        &AGalleryLifetimePanel::OnHubRevision);

    World->GetTimerManager().SetTimer(
        PulseTimer,
        this,
        &AGalleryLifetimePanel::OnPulse,
        0.25f,
        true);

    return true;
}

void AGalleryLifetimePanel::CancelActiveWork()
{
    check(IsInGameThread());

    if (ActiveWork.IsValid())
    {
        ActiveWork->bCancel.store(true, std::memory_order_relaxed);
        ActiveWork.Reset();
    }
}

void AGalleryLifetimePanel::StopSession()
{
    check(IsInGameThread());

    // Invalidate business authority before unregistering any source.
    bAccepting = false;

    if (SessionEpoch < MAX_uint64)
    {
        ++SessionEpoch;
    }

    CancelActiveWork();

    if (UWorld* World = GetWorld())
    {
        World->GetTimerManager().ClearTimer(PulseTimer);
    }
    PulseTimer.Invalidate();

    if (RevisionHandle.IsValid())
    {
        if (AGalleryRevisionHub* Hub = BoundHub.Get())
        {
            Hub->OnRevisionChanged().Remove(RevisionHandle);
        }
        RevisionHandle.Reset();
    }

    BoundHub.Reset();
}

void AGalleryLifetimePanel::OnPulse()
{
    check(IsInGameThread());

    if (!bAccepting || bEndPlayReached)
    {
        return;
    }

    if (PulseCount < MAX_int32)
    {
        ++PulseCount;
    }
}

void AGalleryLifetimePanel::OnHubRevision(int32 Revision)
{
    check(IsInGameThread());

    if (!bAccepting
        || bEndPlayReached
        || Revision <= LastHubRevision)
    {
        return;
    }

    LastHubRevision = Revision;
    RequestPreview();
}

bool AGalleryLifetimePanel::RequestPreview()
{
    check(IsInGameThread());

    if (!bAccepting
        || bEndPlayReached
        || RequestSequence == MAX_uint64)
    {
        return false;
    }

    CancelActiveWork();
    ++RequestSequence;

    const TSharedPtr<FGalleryPendingWork, ESPMode::ThreadSafe> Work =
        MakeShared<FGalleryPendingWork, ESPMode::ThreadSafe>(
            SessionEpoch,
            RequestSequence);

    ActiveWork = Work;

    // The weak UObject pointer is only resolved on the game thread.
    const TWeakObjectPtr<AGalleryLifetimePanel> WeakPanel(this);

    AsyncTask(
        ENamedThreads::AnyBackgroundThreadNormalTask,
        [Work, WeakPanel]()
        {
            FGalleryWorkResult Result;

            for (uint32 Term = 1; Term <= Work->Terms; ++Term)
            {
                if (Work->bCancel.load(std::memory_order_relaxed))
                {
                    Result.bCancelled = true;
                    break;
                }

                Result.Sum += static_cast<uint64>(Term);
                Result.CompletedTerms = Term;
            }

            Result.bCancelled =
                Result.bCancelled
                || Work->bCancel.load(std::memory_order_relaxed);

            // Completion may still be queued after cancellation.
            AsyncTask(
                ENamedThreads::GameThread,
                [Work, WeakPanel, Result]()
                {
                    AGalleryLifetimePanel* Panel = WeakPanel.Get();

                    if (Panel == nullptr)
                    {
                        return;
                    }

                    Panel->AcceptCompletion(Work, Result);
                });
        });

    return true;
}

void AGalleryLifetimePanel::AcceptCompletion(
    const TSharedPtr<FGalleryPendingWork, ESPMode::ThreadSafe>& Work,
    const FGalleryWorkResult& Result)
{
    check(IsInGameThread());

    if (!Work.IsValid())
    {
        return;
    }

    const bool bSameWork =
        ActiveWork.IsValid()
        && ActiveWork.Get() == Work.Get();

    const bool bCancelled =
        Result.bCancelled
        || Work->bCancel.load(std::memory_order_relaxed);

    const bool bCanCommit = GalleryLifetime::CanCommit(
        bAccepting && !bEndPlayReached,
        bSameWork,
        bCancelled,
        SessionEpoch,
        Work->Epoch,
        RequestSequence,
        Work->Request);

    if (!bCanCommit)
    {
        UE_LOG(
            LogTemp,
            Verbose,
            TEXT("Gallery completion discarded: stale or closed."));
        return;
    }

    const uint64 ExpectedSum =
        static_cast<uint64>(Work->Terms)
        * (static_cast<uint64>(Work->Terms) + 1)
        / 2;

    if (Result.CompletedTerms != Work->Terms
        || Result.Sum != ExpectedSum)
    {
        ActiveWork.Reset();

        UE_LOG(
            LogTemp,
            Warning,
            TEXT("Gallery completion rejected: incomplete payload."));
        return;
    }

    LastAppliedSum = Result.Sum;

    if (AppliedCompletions < MAX_int32)
    {
        ++AppliedCompletions;
    }

    ActiveWork.Reset();

    UE_LOG(
        LogTemp,
        Display,
        TEXT("Gallery preview applied. Sum=%llu"),
        static_cast<unsigned long long>(LastAppliedSum));
}

FString AGalleryLifetimePanel::DescribeSession() const
{
    check(IsInGameThread());

    return FString::Printf(
        TEXT("Accepting=%d Epoch=%llu Request=%llu Pulses=%d ")
        TEXT("Applied=%d HubRevision=%d Sum=%llu Pending=%d"),
        bAccepting ? 1 : 0,
        static_cast<unsigned long long>(SessionEpoch),
        static_cast<unsigned long long>(RequestSequence),
        PulseCount,
        AppliedCompletions,
        LastHubRevision,
        static_cast<unsigned long long>(LastAppliedSum),
        ActiveWork.IsValid() ? 1 : 0);
}

void AGalleryLifetimePanel::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    check(IsInGameThread());

    bEndPlayReached = true;
    StopSession();

    Super::EndPlay(EndPlayReason);
}
```

Phần cpp được trình bày trong một khối nguyên vẹn để tránh lẫn namespace hoặc bỏ sót include. Năm `static_assert` là các điều kiện compile-time **được đề xuất trong source**, không phải bằng chứng chúng đã được compiler thực tế chấp nhận.

### 8.6. Đọc các quyết định trong mã

**Chặn trước, gỡ sau.** `StopSession` đổi `bAccepting` trước khi clear timer và unbind. Callback tới sau ranh giới này không được cập nhật dữ liệu nghiệp vụ, kể cả khi target vẫn valid.

**Tách phiên và yêu cầu.** Epoch thay đổi khi đóng/mở; request sequence phân biệt các yêu cầu trong một phiên. Job cũ không được nhận chỉ vì panel đã mở lại.

**Đối chiếu cả job hiện hành.** Hai số định danh giải thích được nguồn gốc kết quả, còn so identity `ActiveWork.Get() == Work.Get()` xác nhận quyền giữ hiện tại. Không dùng địa chỉ pointer thô làm ID được lưu ra ngoài; shared work của completion còn sống, nên không có chuyện tự ý tái sử dụng vùng nhớ ấy trong khi nó vẫn được giữ.

**Không capture raw this vào background.** Weak target chỉ được resolve trên game thread. Task không sở hữu panel và không kéo dài vòng đời Actor một cách ngầm định.

**Cancellation là tối ưu, cổng commit là bảo vệ.** Sau một lần đọc cancel=false, game thread có thể đóng phiên ngay. Thuật toán có thể tính thêm một đoạn hoặc tính xong. Các bước kiểm tra ở completion vẫn là nơi quyết định quyền ghi.

**Không block EndPlay.** Native job hữu hạn tự kết thúc; shared token sống tới lúc capture cuối được bỏ. Điều này chỉ phù hợp phạm vi ứng dụng/module còn hoạt động, không chứng minh task an toàn nếu module chứa code bị unload khi lambda vẫn đang chạy.

### 8.7. Bàn giao ca mẫu và các cổng dừng

Sản phẩm đầu-cuối gồm bốn tệp ở mục 8.1, một hub và hai panel A/B cùng level, đường gọi Blueprint ở mục 10.2 và hồ sơ của từng ca L01–L09. Đầu vào tính toán cố định là 200.000 số hạng; đầu ra được chấp nhận của một request còn hiện hành là tổng 20.000.100.000 và đúng một lần tăng `AppliedCompletions`. Không cố định `PulseCount` theo thời gian bấm phím, không hứa `Pending=1` ở lần in ngay sau gửi: task có thể đã hoàn tất trước khi quan sát.

Sáu quyết định ở mục 8.6 giải thích vì sao không gom việc dọn vào một thao tác “hủy hết”. Bốn tệp hiện thực riêng quyền đăng ký của panel, lifetime token native, lifetime target và quyền commit. Khi bàn giao, đối chiếu một ca thành công cùng ít nhất một ca đóng/mở hoặc thay job; kết quả số học đúng không bù cho việc ghi vào sai phiên.

**Nhánh từ chối phải giữ:** `StartSession` kiểm tra hub cùng World, đã sẵn sàng publish và giới hạn epoch **trước** khi gọi `StopSession`. L09 bị từ chối thì không được phá phiên hợp lệ đang mở. `RequestPreview` khi đã đóng, EndPlay hoặc hết request sequence cũng trả false trước khi thay job. Nếu payload của current job không đủ, cổng cuối bỏ quyền giữ của current job và ghi warning; không chuyển một tổng dở dang thành thành công, không tự retry vô hạn. Đây là các đường có trong mã, chưa phải nhánh đã được quan sát trong Unreal.

**Dọn gọi lặp không có nghĩa mọi byte giữ nguyên:** mỗi lần `StopSession` vẫn tăng epoch nếu chưa bão hòa. Tính gọi lặp an toàn của bài là không thêm timer/binding, không nhận lại kết quả cũ và không làm thay đổi counters gameplay sau đóng; không phải hai chuỗi `DescribeSession` phải giống nhau hoàn toàn. Vì vậy, L02/L06 đối chiếu riêng Pulses, Applied, HubRevision và Sum, còn Epoch được ghi như dấu vết vô hiệu phiên.

| Cổng bàn giao | Chứng cứ phải thu | Trạng thái của bài |
| --- | --- | --- |
| Tích hợp | Đủ bốn tệp, macro/dependency đúng module; engine patch/build và log UHT/compiler | NOT RUN |
| Thành công hiện hành | L01 trên fixture mới, sum đúng, tăng Applied một lần; lưu thứ tự gửi/nhận | NOT RUN |
| Quyền của listener | L03 đóng A mà B vẫn nhận publish; không giả thứ tự callback | NOT RUN |
| Job và phiên cũ | L04/L05 ghi rõ có thực sự tạo được giao thoa; nếu chưa thì đánh chưa đủ điều kiện | NOT RUN |
| Từ chối và teardown | L06–L09 kiểm tra output/nguồn đã dọn theo từng ca độc lập; không dereference Actor đã Destroy | NOT RUN |
| Phạm vi shutdown | Ghi rõ module/Task Graph còn hoạt động; không dùng fixture làm bằng chứng hot-unload hoặc join | NOT RUN |

Nếu build chưa đạt, dừng các cổng runtime và lưu lỗi đầu tiên. Nếu không tạo được giao thoa cũ/mới, báo chưa có bằng chứng cho ca đó; không tăng tải tùy tiện rồi coi chậm là một cơ chế đồng bộ. Các static assertion, code guard và bảng oracle là đầu vào của kiểm chứng, không thay được log của lần chạy thật.

## 9. Lập luận theo từng đường kết thúc

### 9.1. Đóng phiên khi timer đang hoạt động

Trên game thread, handler timer và `StopSession` không thực thi đồng thời như hai thread tự do. Có thể có một pulse xảy ra trước khi stop được gọi; giá trị đó là lịch sử hợp lệ. Sau stop, timer bị clear và guard cũng không cho tăng nữa.

Tiêu chí cần đo là counter không tăng **từ snapshot sau StopSession trở đi**, không phải counter phải bằng 0. Stop không xóa lịch sử hiển thị; phiên mở mới mới reset counters.

### 9.2. Đóng panel nhưng hub vẫn phát revision

Panel gỡ handle của mình khỏi hub. Bảng khác vẫn có thể nhận revision. `BoundHub` là weak nên không có yêu cầu giữ hub sống chỉ để teardown panel.

Nếu hub EndPlay trước panel, hub chặn publish và clear danh sách. Panel có thể resolve được hoặc không resolve được hub tại lúc teardown tùy trạng thái engine; cả hai đường đều kết thúc bằng reset handle cục bộ.

Bài không dựa vào một thứ tự EndPlay cố định giữa các Actor. Không dùng `ensure(Hub != nullptr)` để khẳng định một invariant mà lifecycle không hứa.

### 9.3. Job thấy cancel trước khi tính xong

Job đặt `Result.bCancelled=true`, thoát vòng lặp và vẫn gửi completion về game thread. Đây là lựa chọn có chủ ý để thấy rằng callback vẫn có thể tồn tại sau cancel.

Nếu target còn valid, completion qua được bước weak nhưng bị guard từ chối. Nếu target không còn valid, lambda trả về trước khi gọi member. Trong cả hai đường, không commit dữ liệu.

Không dùng tổng dở dang để hiển thị như kết quả hoàn tất. `CompletedTerms` khác 200.000 là dữ kiện chưa đủ; nó không phải một kết quả gần đúng mà hợp đồng đã cho phép.

### 9.4. Job tính xong trước khi stop nhưng completion tới sau stop

Cancel có thể đã quá muộn để tiết kiệm công tính. Tuy nhiên, `ActiveWork` của panel đã reset, epoch đã đổi và panel đã đóng. Một kết quả hoàn chỉnh về mặt số học vẫn không có quyền ghi vào phiên hết hiệu lực.

Đây là lý do không đặt toàn bộ niềm tin vào `Result.bCancelled`. Lá cờ kết quả mô tả điều job đã quan sát, không mô tả mọi thay đổi sau đó trên game thread.

### 9.5. Mở lại cùng panel trước khi callback cũ tới

Weak pointer có thể resolve đúng cùng một Actor. `bAccepting` cũng có thể đã trở lại true. Nếu chỉ dùng hai điều đó thì completion cũ có thể trông hợp lệ.

Epoch mới và identity job mới ngăn đường này. Một request sequence trùng do reset về đầu trong phiên mới cũng không làm epoch cũ trở thành mới.

### 9.6. Hai yêu cầu liên tiếp trong cùng phiên

Request thứ hai đặt cancel cho job thứ nhất và thay `ActiveWork`. Nếu job thứ nhất đã xếp completion, completion đó không phải current work nữa. Chỉ job mới nhất có thể qua cổng commit.

Sau khi một completion hợp lệ được áp dụng, `ActiveWork` reset. Nếu có một lỗi tích hợp làm cùng completion bị giao lại, nó không được áp dụng lần thứ hai vì không còn là current work. Ví dụ này chỉ tạo một completion cho mỗi task; guard không được dùng làm cớ phát callback vô hạn.

### 9.7. Dữ liệu trả về không đạt hợp đồng

Ngay cả kết quả thuộc đúng phiên/job còn phải đủ số hạng và đúng tổng. Trong mã hiện tại, thuật toán thuần số nguyên có expected rõ ràng. Nếu mở rộng sang bài toán khác, không được giữ phép kiểm tổng này như một “validation tổng quát”.

Cổng payload thất bại sẽ bỏ current work và ghi warning. Nó không dùng dữ liệu dở dang, không tự gửi lại vô hạn và không giả update thành công.

## 10. Quy trình tích hợp và thu bằng chứng

### 10.1. Chuẩn bị project

1. Tạo project Unreal Engine C++ có module game.
2. Thêm đủ bốn source file, thay export macro đúng module.
3. Build bằng toolchain mà project đã cấu hình; nếu UHT/build lỗi, lưu lỗi đầu tiên và dừng các bước cần runtime.
4. Tạo Blueprint con của hub và panel nếu muốn gán tham chiếu thuận tiện trong Level Blueprint.
5. Đặt một hub và hai panel A, B trong cùng level.
6. Tạo các phím hoặc nút thử gọi API sau khi level đã vào gameplay: mở A/B, publish revision, request preview, stop A/B và in `DescribeSession`.
7. Khi thử Destroy, dùng API Destroy Actor của engine cho instance panel. Không tự `delete` Actor.
8. Lưu phiên bản engine đầy đủ, target/configuration và tên level bên cạnh kết quả.

Không tự gọi `EndPlay` từ Blueprint để giả lập Destroy. Đó là callback của lifecycle engine. Muốn thử hành vi nghiệp vụ khi object vẫn sống thì gọi `StopSession`; muốn thử lifecycle thì dùng Destroy Actor, dừng PIE hoặc chuyển level theo quy trình thật.

### 10.2. Driver tối thiểu bằng Blueprint

Các nút gợi ý, không phải asset Blueprint đã được tạo sẵn:

| Nút/phím thử | Chuỗi node cần thực hiện |
| --- | --- |
| Open A | `StartSession` trên A, tham số hub cùng level; in giá trị bool |
| Open B | Tương tự B |
| Publish | `PublishNextRevision` trên hub |
| Request A | `RequestPreview` trên A |
| Close A | `StopSession` trên A, rồi in snapshot sau stop |
| Print | `DescribeSession` của các panel còn valid |
| Destroy A | Destroy Actor A; bỏ reference dùng làm driver nếu không cần nữa |

Gọi Open sau khi các Actor đã vào gameplay; không dựa vào thứ tự BeginPlay. Nếu false, kiểm tra precondition trước khi thêm Delay.

Không gọi getter của một Actor đã bị Destroy để tạo bằng chứng. Bằng chứng về target không còn truy cập được cần thu từ driver/weak observer phù hợp hoặc log completion, không từ dereference không hợp lệ.

### 10.3. Các ca chức năng độc lập

Mỗi ca bắt đầu từ phiên/fixture mới trừ khi bảng nói rõ tiếp tục cùng Actor.

| Mã | Dữ kiện và thao tác | Kỳ vọng | Trạng thái hiện tại |
| --- | --- | --- | --- |
| L01 | Open A, gọi Request A, chờ completion tự nhiên | Một lần áp dụng, sum 20.000.100.000, pending về 0 | NOT RUN |
| L02 | Open A, ghi snapshot, Close A, ghi snapshot sau close; tiếp tục quan sát | Pulses/Applied/Revision/Sum không đổi sau snapshot đóng | NOT RUN |
| L03 | Open A và B, Close A, Publish | A không nhận revision; B nhận revision và có thể gửi preview | NOT RUN |
| L04 | Open A, Request hai lần liên tiếp | Chỉ job mới nhất được phép commit; job cũ có thể bị bỏ | NOT RUN |
| L05 | Open A, Request, Close, Open A lại | Completion từ epoch cũ không ghi vào epoch mới | NOT RUN |
| L06 | Open A, Close hai lần, Publish | Không có tác dụng gameplay mới trên A; không tạo đăng ký mới | NOT RUN |
| L07 | Open A, Request, Destroy A | Không dereference raw target từ task; không commit vào target kết thúc | NOT RUN |
| L08 | Hub kết thúc trước panel | Teardown panel xử lý hub không còn khả dụng, không phụ thuộc thứ tự | NOT RUN |
| L09 | Open A với hub null/khác World/không publish được | Trả false, không phá một phiên đang hoạt động hợp lệ | NOT RUN |

L04 và L05 là ca cạnh tranh lịch, không hứa thao tác tay sẽ ép đúng mọi interleaving. Task tính 200.000 số hạng có thể xong rất nhanh. Một lần thử không quan sát thấy completion cũ không chứng minh branch loại bỏ đã được thực thi.

### 10.4. Kiểm tra logic xác định và kiểm tra lịch thực thi

Có hai loại bằng chứng khác nhau:

- Các `static_assert` kiểm tra hàm thuần `CanCommit` theo các bộ điều kiện. Chúng giúp phát hiện sửa sai biểu thức, nhưng chỉ có hiệu lực sau khi source thực sự được compile.
- Một ca runtime có log epoch/request/job và sự kiện close/open mới chứng minh một interleaving cụ thể đã xảy ra.

Không tăng workload tùy tiện chỉ để “chắc chắn callback về muộn”. Đó không phải một đồng bộ hóa. Nếu dự án cần test tự động xác định, hãy tách scheduler/producer thành dependency có thể kiểm soát, giữ completion trong một hàng đợi giả của test rồi chủ động giao cũ/mới. Test double phải gọi cùng cổng commit, không viết một thuật toán khác cho test.

Test scheduler là mở rộng, chưa có trong bộ mã này; không có chứng cứ Automation Test hoặc test khi đóng process.

### 10.5. Phiếu chứng cứ nên lưu

```text
Case ID:
Engine patch/build:
Target/configuration:
Level:
Fixture mới hay tái sử dụng Actor:
Các thao tác theo thứ tự:
Snapshot trước:
Snapshot ngay sau StopSession:
Kết quả quan sát tiếp:
Có quan sát completion cũ tới sau close không:
Log/lỗi liên quan:
Kết luận giới hạn:
```

## 11. Điều ví dụ bảo đảm và điều chưa bảo đảm

### 11.1. Hợp đồng trong phạm vi

Thiết kế cho thấy cách tách ba lớp:

- **Lifetime UObject:** weak target, resolve trên game thread.
- **Authority nghiệp vụ:** accepting + epoch + current job/request.
- **Lifetime dữ liệu native:** shared copies của token và cancel atomic.

Mã teardown không cần ép GC, không dùng `AddToRoot` để “giữ cho khỏi lỗi” và không chặn game thread chờ task. Nó không hứa native work đã hoàn tất ngay khi stop trả về.

### 11.2. World, module và process là ba ranh giới khác

Một completion có thể chạy sau khi Actor EndPlay nhưng engine Task Graph vẫn hoạt động. Trong phạm vi đó, weak target và game-thread gate xử lý quyền ghi.

Nếu module chứa lambda có thể unload, weak pointer không giữ được **mã máy** của lambda. Cần một chủ sở hữu cấp module/service ngừng nhận việc, quản lý các job đang chạy và xác nhận quiescence trước unload. Bài không triển khai hot-unload.

Tương tự, khi process/engine đang shutdown, không dùng bài này để suy ra mọi completion sẽ luôn được chạy. Nếu công việc cần lưu bền hoặc báo hoàn tất tới hệ thống ngoài, phải thiết kế chính sách shutdown riêng, không dựa vào callback UI cuối cùng.

### 11.3. Thay phép tính bằng tác vụ khác

Nếu đổi thành HTTP, ngoài token còn có request object, API cancel của thư viện, timeout, response ownership và khả năng request đã gây side effect ở server.

Nếu đổi thành tải asset, có streamable handle, callback và tham chiếu giữ asset; cancel/release của hệ tải có hợp đồng riêng.

Nếu đổi thành ghi file, có thời điểm dữ liệu được ghi, flush/close và trạng thái file dở dang. Một bool cancel không tự phục hồi file.

Cổng commit vẫn hữu ích để ngăn UI nhận kết quả cũ, nhưng không thay việc đóng tài nguyên ở lớp tạo ra tài nguyên. Chỉ mở rộng khi đã lập bảng ownership tương tự mục 3 cho hệ thống mới.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân/hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Bảng đóng rồi tự cập nhật lại | Chỉ kiểm tra pointer valid | Thêm trạng thái tiếp nhận và epoch; đối chiếu snapshot sau stop |
| Mỗi lần mở nhận event nhiều lần | Add mới mà không Remove đăng ký cũ | Giữ handle theo phiên, gọi Stop trước setup phiên mới |
| Đóng A khiến B cũng im lặng | A Clear toàn bộ publisher delegate | Chỉ Remove handle do A sở hữu; chạy ca hai listener |
| Timer vẫn gọi sau thao tác đóng | Dùng sai handle/manager hoặc chỉ pause | Lưu handle của timer do bảng tạo, clear trong cùng World manager |
| ClearAllTimersForObject nhưng lambda vẫn sống | Đồng nhất capture object với binding theo object | Theo dõi cách đăng ký, dùng handle tường minh cho timer lambda |
| Stop trả về nhưng task vẫn còn chạy | Hiểu cancel như cưỡng bức terminate | Cho phép hủy hợp tác; chặn kết quả; không kết luận token đã chết |
| Completion cũ ghi vào phiên mở lại | Weak + accepting không phân biệt các phiên | So epoch và current work/request, không chỉ bool mở |
| Crash khi Destroy trong lúc tính | Background lambda capture/dereference raw this | Snapshot native input, capture weak target, resolve sau hop game thread |
| Dữ liệu race dù shared pointer ThreadSafe | Cho rằng refcount bảo vệ mọi field | Dùng payload immutable, atomic cancel, và chỉ sửa Actor trên game thread |
| Freeze lúc thoát level | Chờ một task cần game-thread continuation ngay trong EndPlay | Không block GT trong fixture; thiết kế shutdown drain ở lớp phù hợp nếu cần |
| Chỉ gỡ trong destructor | Callback có thể còn hợp lệ lâu sau khi phiên kết thúc | Dọn ở StopSession/EndPlay và dùng guard nghiệp vụ |
| Bỏ ActiveWork rồi nghĩ job bị hủy bộ nhớ | Task/completion vẫn giữ shared copies | Phân biệt bỏ quyền giữ của bảng với lifetime của token |
| Gọi getter sau Destroy để “test valid” | Driver tự dereference target không còn dùng được | Thu snapshot trước Destroy hoặc dùng observer hợp lệ từ ngoài |
| Kết quả cũ vô tình xóa job mới | Callback reset ActiveWork trước khi xác nhận identity | Chỉ reset current work sau khi đã xác nhận đúng job hoặc teardown chủ ý |
| Dùng số dòng log để kết luận leak | Log chỉ cho biết callback chạy/không chạy | Đo/đối chiếu ownership và giới hạn kết luận; không ép GC cho vừa kỳ vọng |

## 13. Bài thực hành độc lập

### Bài 1. Lập bảng teardown cho bảng hướng dẫn

Một Actor hướng dẫn có timer pulse, nghe sự kiện từ hub chung và giữ job tính dữ liệu native. Hãy liệt kê cho từng tài nguyên: ai đăng ký, handle nằm đâu, lúc dọn và điều chưa được bảo đảm sau thao tác dọn.

Yêu cầu: không dùng câu “engine tự dọn hết”; phải chỉ ra vì sao completion đã queue cần một cổng nhận riêng.

### Bài 2. Đọc các cổng commit

Đánh giá từng trường hợp độc lập sau; không cộng dồn các ca:

| Ca | Accepting | SameWork | Cancelled | Epoch hiện tại/kết quả | Request hiện tại/kết quả |
| --- | --- | --- | --- | --- | --- |
| A | true | true | false | 7/7 | 3/3 |
| B | false | true | false | 7/7 | 3/3 |
| C | true | true | false | 8/7 | 1/1 |
| D | true | false | false | 7/7 | 4/3 |
| E | true | true | true | 7/7 | 3/3 |

Ca nào qua **cổng định danh và quyền nhận**? Với ca qua cổng, còn phải kiểm tra payload gì trước khi ghi kết quả?

### Bài 3. Hai listener, một publisher

Bảng A và B đang nghe cùng hub. Một người sửa `StopSession` của A thành:

```cpp
if (AGalleryRevisionHub* Hub = BoundHub.Get())
{
    Hub->OnRevisionChanged().Clear();
}
```

Phân tích quyền sở hữu bị vi phạm. Viết lại ý tưởng dọn để A ngừng nghe mà B không bị ảnh hưởng. Nêu một ca kiểm chứng độc lập.

### Bài 4. Yêu cầu hủy đến muộn

Job cũ đã tính đủ 200.000 số hạng và đang chờ game-thread completion. Panel đóng phiên, sau đó mở lại cùng Actor và gửi một job mới.

Hãy mô tả vì sao `Result.bCancelled=false` của job cũ không đủ để cho phép commit. Chỉ ra những lớp kiểm tra nào trong bài chặn được nó và lớp nào có thể vẫn pass.

### Bài 5. Tìm data race trong cách dùng shared pointer

Một lập trình viên capture bản sao `TSharedPtr<FPending, ESPMode::ThreadSafe>` rồi cùng đọc/ghi một `bool bCancel` thường ở hai thread. Người đó nói “ThreadSafe đã làm cả struct thread-safe”.

Giải thích lỗi lập luận. Sửa thiết kế mà không thêm khả năng truy cập Actor từ background thread. Tại sao sửa shared-pointer mode thôi chưa đủ?

### Bài 6. Báo cáo test không phóng đại

Bạn mới quan sát được L01 và L02 trong một phiên PIE, nhưng chưa ép được completion cũ tới sau khi mở lại. Viết ba câu báo cáo: điều đã quan sát, điều chưa được kiểm chứng và bước tiếp theo để có test lịch xác định.

Không được viết “mọi race đã được xử lý” hoặc đổi kỳ vọng thành log thực tế.

## 14. Câu hỏi tự kiểm tra

1. Vì sao `IsValid` không thể thay `bAccepting`?
2. `ClearTimer` có hoàn tác một lần pulse đã tăng counter không?
3. Vì sao cần lưu hub đi kèm `FDelegateHandle`?
4. Weak binding của `AddUObject` có hiểu thời điểm đóng phiên nghiệp vụ không?
5. Vì sao completion vẫn được queue trong ví dụ dù job thấy cancel?
6. `ESPMode::ThreadSafe` bảo vệ phần nào, không tự bảo vệ phần nào?
7. Vì sao weak target chỉ được resolve trong lambda game thread của fixture?
8. Epoch và request sequence phân biệt những tình huống nào?
9. Tại sao không nên gọi `Wait` bừa bãi trong EndPlay?
10. Vì sao hot-unload module cần một hợp đồng khác với Destroy Actor?

## 15. Đáp án và hướng tự đối chiếu

<details>
<summary>Đáp án Bài thực hành 1–6</summary>

**Bài 1.** Timer do Actor tạo cần một timer handle, clear khi StopSession và EndPlay; không hoàn tác pulse đã xảy ra. Đăng ký delegate do panel tạo cần publisher weak và delegate handle; remove đăng ký của mình, không clear publisher chung. Job native giữ shared token; đặt cancel và bỏ quyền giữ của panel, nhưng task/completion vẫn có thể giữ token. Completion đã queue phải kiểm tra target, quyền nhận, epoch và current job ở điểm commit. Không có thao tác nào trong ba thao tác dọn đầu tự thay được toàn bộ cổng này.

**Bài 2.** Chỉ A qua cổng nêu trong đề. B bị đóng phiên, C sai epoch, D không phải work hiện hành đồng thời request cũng khác, E đã cancel. Với A vẫn cần đủ `CompletedTerms=200000` và tổng `20000100000` theo fixture. Đi qua cổng định danh không chứng minh payload đã hoàn tất.

**Bài 3.** Danh sách thuộc publisher có thể chứa nhiều listener, nên A không được xóa toàn bộ. A cần resolve đúng hub, remove `RevisionHandle` do lần đăng ký của A tạo ra rồi reset handle và weak hub cục bộ. Ca kiểm chứng: mở cả A/B, đóng A, publish một revision mới; A không đổi revision, B vẫn nhận. Không dùng thứ tự callback A/B làm tiêu chí.

**Bài 4.** Lá cờ false chỉ phản ánh thời điểm job đọc token; nó không biết panel đã đóng/mở sau khi tính xong. Weak target có thể pass vì Actor vẫn sống, accepting có thể true ở phiên mới. Epoch cũ khác epoch hiện hành và identity job cũ khác ActiveWork mới sẽ chặn; request cũ cũng phải được đối chiếu trong đúng ngữ cảnh phiên. Không chỉ so request nếu nó reset khi mở lại.

**Bài 5.** Thread-safe reference counting không đồng bộ hóa payload tùy ý. Token cancel được đọc/ghi qua atomic; các input còn lại immutable sau khi gửi; kết quả được tạo trong task rồi capture giá trị sang completion; Actor state chỉ được đọc/ghi trên game thread. Các thread giữ bản sao shared pointer riêng, không đồng thời reset một biến shared pointer chung mà không đồng bộ.

**Bài 6.** Ví dụ: “L01 đã quan sát tổng đúng và một lần áp dụng trong cấu hình ghi kèm; L02 giữ nguyên snapshot gameplay sau stop trong thời gian quan sát.” “Chưa có bằng chứng runtime cho old-completion sau reopen, nên chưa kết luận nhánh L05 đã chạy.” “Bước tiếp theo là dependency scheduler có thể giữ và giao completion theo thứ tự định trước, gọi cùng cổng commit, rồi lưu log epoch/request và trạng thái trước/sau.” Không biến việc có guard trong source thành chứng nhận mọi lịch thực thi.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–10</summary>

1. Valid nói target còn truy cập được trong bối cảnh kiểm tra, không nói target còn thuộc phiên đang nhận công việc. Bảng đóng nhưng chưa Destroy là ví dụ trực tiếp.
2. Không. Clear ngừng lịch tiếp theo của timer tương ứng; tác dụng trước đó là lịch sử. Muốn hoàn tác cần một quy tắc nghiệp vụ riêng.
3. Handle phải được dùng trên danh sách delegate nơi binding được tạo. Không có publisher đúng thì cùng một biến handle cục bộ không tự tìm và xóa mọi đăng ký.
4. Không. Binding yếu theo lifetime UObject, không tự hiểu một phiên hướng dẫn đã đóng trong khi Actor vẫn sống.
5. Để làm rõ cancel không đồng nghĩa callback biến mất và để cổng nhận xử lý cả kết quả bị hủy. Một hệ thống khác có thể bỏ post trong vài nhánh, nhưng vẫn không được giả mọi completion đã queue đều có thể rút.
6. Nó phục vụ quản lý tham chiếu giữa các bản sao pointer theo chế độ phù hợp. Field mutable của object được trỏ tới và một biến pointer chung vẫn cần hợp đồng đồng bộ riêng.
7. Fixture chủ ý không truy cập UObject từ background. Resolve và sử dụng target diễn ra trong cùng callback GT, sau đó còn kiểm tra quyền nhận và phiên. Đây là ràng buộc thiết kế chứ không phải một weak pointer tự làm toàn bộ Actor thread-safe.
8. Epoch tách các phiên đóng/mở trên cùng Actor; request sequence tách các yêu cầu thay thế nhau trong một phiên. Identity current work thêm một đối chiếu trực tiếp với job đang được panel chấp nhận.
9. Một task có thể cần continuation trên game thread. Chặn chính GT để chờ có thể tạo chờ vòng hoặc đóng băng; ngoài ra bounded computation của bài không cần block EndPlay. Shutdown cần drain phải được thiết kế ở lớp sở hữu phù hợp.
10. Weak target xử lý quyền truy cập object, không giữ module chứa code lambda còn loaded. Trước unload cần ngừng nhận việc và bảo đảm không còn code đang chạy/đang queue thuộc module theo một giao thức shutdown riêng.

</details>

## 16. Checklist nghiệm thu vòng đời và callback

- [ ] Tôi phân biệt StopSession, EndPlay và thời điểm GC thu hồi object.
- [ ] Tôi liệt kê đủ timer, binding và pending work do đối tượng đăng ký.
- [ ] Mỗi timer cần quản lý có handle được giữ rõ ràng.
- [ ] Mỗi binding native có đúng publisher và delegate handle.
- [ ] Đóng một listener không xóa đăng ký của listener khác.
- [ ] Teardown chặn quyền nhận trước khi gỡ các nguồn.
- [ ] Đóng/mở lại thay đổi định danh phiên.
- [ ] Yêu cầu mới vô hiệu hóa quyền commit của yêu cầu cũ.
- [ ] Background task không dereference Actor hay đọc member gameplay.
- [ ] Token cancel là atomic; input native còn lại bất biến sau gửi.
- [ ] Completion về game thread trước khi resolve weak target.
- [ ] Payload được kiểm tra sau cổng phiên/job.
- [ ] Cleanup gọi lặp không thêm tài nguyên hoặc phục hồi phiên đã đóng.
- [ ] Tôi không xem cancel như join, rollback hay bảo đảm callback không tới.
- [ ] Báo cáo ghi rõ case nào chưa chạy hoặc chưa ép được interleaving.
- [ ] Tôi không suy rộng fixture thành hỗ trợ hot-unload, HTTP hoặc save-file đầy đủ.

## 17. Tài liệu tham khảo chính thức

1. [Gameplay Timers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-timers-in-unreal-engine?application_version=5.6): vòng đời timer, handle, clear/pause và giới hạn thread. Dùng để đối chiếu timer cụ thể, không suy ra cơ chế hủy task tổng quát.
2. [Multicast Delegates — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/multicast-delegates-in-unreal-engine?application_version=5.6): các kiểu binding, remove và broadcast; lưu ý thứ tự listener không phải hợp đồng.
3. [Actor Lifecycle — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6): EndPlay trên nhiều đường kết thúc gameplay và phân biệt với thu hồi bộ nhớ.
4. [Object Pointers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6): object pointer/weak reference; bài không truy cập UObject từ background task.
5. [Unreal Smart Pointer Library — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/smart-pointers-in-unreal-engine?application_version=5.6): native shared ownership và giới hạn thread-safety; không dùng hệ shared pointer này thay GC của UObject.
6. [AsyncTask API — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Core/Async/AsyncTask?application_version=5.5): chữ ký và header của hàm gửi callable lên Task Graph. Trang được tra hiển thị 5.5; cần rà engine project thực tế trước khi build.

Các nguồn giải thích API và lifecycle, không phải bằng chứng bộ mã của bài đã chạy thành công. Kết quả của người học cần gắn với engine patch/build, cấu hình và ca cụ thể; giữ nguyên trạng thái chưa chạy cho những phần chưa có quan sát.
