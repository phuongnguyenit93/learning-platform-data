# Kết nối sự kiện bằng delegate và quản lý thời điểm bỏ đăng ký

> **Trọng tâm:** Delegate tách nơi phát thông báo khỏi nơi phản ứng, nhưng không thay bạn quyết định ai sở hữu đăng ký và khi nào phải dừng nghe. Với mỗi đăng ký, luôn xác định đủ bộ ba: nguồn phát, người nghe, cách tháo đúng đăng ký đó.

## Mục tiêu học tập

- Phân biệt một lệnh yêu cầu thay đổi với một thông báo rằng thay đổi đã hoàn tất.
- Chọn native multicast hoặc dynamic multicast dựa trên người tiêu thụ, thay vì dùng một loại cho mọi việc.
- Lưu và tháo native subscription bằng đúng `FDelegateHandle` trên đúng nguồn phát.
- Ghép chữ ký dynamic delegate với một `UFUNCTION` và dùng cặp `AddUniqueDynamic` / `RemoveDynamic` cho đúng đối tượng.
- Thiết kế đường dừng nghe khi đổi nguồn hoặc kết thúc vòng đời, không xóa đăng ký của người khác.
- Dự đoán số lần callback trong một ca hữu hạn mà không phụ thuộc thứ tự gọi các listener.

## 1. Bối cảnh và phạm vi

Trong chương C++ của Unreal Engine, chúng ta đã có thể biểu diễn hành vi bằng Actor và gọi phương thức giữa các đối tượng. Khi một bảng thống kê trong phòng triển lãm thay đổi, bảng hiển thị, bộ ghi nhận và Blueprint hiệu ứng có thể đều muốn biết. Nếu nguồn dữ liệu giữ con trỏ tới từng bảng rồi gọi trực tiếp, thêm một người nghe lại buộc sửa nguồn. Delegate là một cách đảo chiều phụ thuộc này.

Bài dùng một phòng triển lãm ảo, không cần tài nguyên hình ảnh: nguồn phát quản lý số khách đang được hiển thị; các Actor quan sát nhận thông báo và lưu số đếm phục vụ đối chiếu. Ví dụ có hai đường nghe riêng, native C++ và dynamic multicast cho reflection/Blueprint. Mỗi người nghe chỉ chọn một đường tại một thời điểm.

**Phạm vi kỹ thuật:** Mã minh họa theo cách tổ chức dự án Unreal Engine 5.x, tham chiếu tài liệu Epic có chọn phiên bản 5.6 cho phần khái niệm. Đây là mã học tập và ca kiểm tra dự kiến, chưa được biên dịch, chạy Unreal Editor, đo hiệu năng hay đóng gói trong tài liệu này. Không xem bảng kết quả kỳ vọng là bằng chứng thực thi.

Người học nên biết cấu trúc `UCLASS`, `UPROPERTY`, `UFUNCTION`, header/cpp và vòng đời Actor ở mức cơ bản. Bài không yêu cầu viết mạng, tác vụ nền, hệ thống lưu game hay giao diện UMG.

## 2. Mô hình đúng: lệnh, trạng thái và thông báo

Giả sử số khách của quầy P đang là 0. Một tương tác gọi:

```text
TrySetVisitors(4)
```

Đây là **lệnh**, có thể bị từ chối nếu giá trị ngoài phạm vi hoặc nguồn đã dừng hoạt động. Nếu chấp nhận, nguồn ghi trạng thái mới rồi mới phát:

```text
OnVisitorsChanged(Sender=P, NewVisitors=4, Revision=1)
```

Đây là **thông báo**, không phải cuộc bỏ phiếu xem có nên đổi số khách hay không. Một bảng hiển thị bị ẩn hoặc không đăng ký không được làm lệnh cập nhật thất bại.

Ba vai trò cần tách biệt:

| Vai trò | Trách nhiệm trong ví dụ | Không nên làm |
| --- | --- | --- |
| Publisher | Kiểm tra lệnh, giữ trạng thái, tăng revision, phát thông báo | Biết danh sách lớp giao diện cụ thể |
| Observer | Đăng ký, cập nhật bản hiển thị, bỏ đăng ký đúng lúc | Sửa trạng thái nguồn ngay bên trong callback |
| Bộ điều khiển ca thử | Nối các Actor và gọi lệnh theo trình tự đã nêu | Suy ra thứ tự listener từ thứ tự dòng log |

`Revision` là số phiên bản của trạng thái trên **một nguồn**. Nó không phải thời gian thực, mã phiên làm việc toàn cục hay bảo đảm xử lý đúng một lần qua mạng. Hai nguồn độc lập đều có thể đang ở revision 1.

Thiết kế bài học giới hạn dữ liệu trong [0, 10000] và từ chối cập nhật khi revision không thể tăng tiếp trong miền `int32`. Giới hạn này là quyết định của sản phẩm minh họa, không phải quy tắc của delegate.

### 2.1. Đừng dùng multicast như một hàm trả kết quả

Nếu cần hỏi “có đủ chỗ để nhận thêm nhóm khách không?”, dùng một hàm truy vấn hoặc một lớp điều phối có hợp đồng rõ ràng. Không gom các giá trị trả về ngầm từ nhiều listener, vì native multicast thông thường không cung cấp một giá trị trả về tổng hợp.

Theo tài liệu [Multicast Delegates của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/multicast-delegates-in-unreal-engine?application_version=5.6), thứ tự gọi những hàm đã đăng ký không được bảo đảm. Vì vậy, observer B không được chờ observer A sửa một biến để B đọc trong cùng lần phát.

### 2.2. Delegate không phải hàng đợi hay cơ chế mạng

Trong ví dụ, mọi thao tác diễn ra nối tiếp trên game thread. `Broadcast` gọi các handler theo đường gọi hiện tại; bài không tạo task, không chuyển thread và không tự gửi dữ liệu tới máy khác.

Một callback tốn nhiều thời gian vẫn làm đường gọi đang phát phải chờ. Việc chọn dynamic thay cho native không biến công việc nặng thành bất đồng bộ. Muốn thiết kế hàng đợi, công việc nền hay replication phải có hợp đồng riêng, nằm ngoài ví dụ này.

## 3. Chọn native hay dynamic dựa trên ranh giới sử dụng

| Nhu cầu | Native multicast | Dynamic multicast |
| --- | --- | --- |
| Listener C++ biết kiểu lúc biên dịch | Phù hợp | Có thể dùng nhưng không mặc định cần |
| Mở điểm gắn sự kiện cho Blueprint | Không trực tiếp bằng native delegate này | Phù hợp với property phản chiếu |
| Cách gắn trong ví dụ | `AddUObject` | `AddUniqueDynamic` |
| Định danh để tháo | Handle của từng đăng ký | Cặp instance và hàm phản chiếu |
| Handler trong ví dụ | Phương thức C++ thường | Phương thức có `UFUNCTION()` |
| Tự bảo đảm không gắn trùng mọi trường hợp | Không | Chỉ unique theo cặp mà thao tác đó quản lý |
| Giải quyết ownership hay game-thread policy | Không | Không |

Dynamic delegate có hỗ trợ reflection và cơ chế tuần tự hóa phù hợp của Unreal; đây không phải lời hứa rằng mọi binding runtime trong ví dụ tự được lưu vào save game. Tài liệu [Dynamic Delegates](https://dev.epicgames.com/documentation/en-us/unreal-engine/dynamic-delegates-in-unreal-engine?application_version=5.6) mô tả nhóm delegate này và các macro gắn/tháo.

**Quyết định cho sản phẩm:** Hai observer C++ dùng native; hai observer khác dùng dynamic để chứng minh đường tích hợp Blueprint. Không để cùng một observer vừa nghe native vừa nghe dynamic cho cùng một thay đổi. Nếu cố tình nghe cả hai, đó là hai đăng ký, không phải một delegate bị lỗi.

### 3.1. Đăng ký native là một tài nguyên cần lưu dấu

```cpp
Handle = Source->NativeChanged().AddUObject(
    this,
    &AExhibitObserver::HandleNativeChanged);
```

Giá trị trả về đại diện cho **lần đăng ký đó**. Lưu mỗi con trỏ nguồn mà không lưu handle sẽ thiếu thông tin khi đối tượng có nhiều callback hoặc cùng hàm từng được gắn nhiều lần.

Tháo đúng cặp nguồn và handle:

```cpp
Source->NativeChanged().Remove(Handle);
Handle.Reset();
```

`Reset()` chỉ làm rỗng biến handle phía người nghe. Nếu bỏ dòng `Remove`, đăng ký trong nguồn chưa được tháo bởi thao tác reset đó. Ngược lại, nếu nguồn đã tháo đăng ký, handle phía người nghe có thể vẫn mang một định danh cũ.

Tài liệu [FDelegateHandle](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Core/FDelegateHandle) nhấn mạnh rằng `IsValid()` của handle không đủ để xác nhận đăng ký còn tồn tại trong nguồn. Ví dụ dùng handle như dữ liệu bookkeeping, không coi nó là chứng chỉ sức khỏe của cả đường kết nối.

### 3.2. Dynamic cần đúng instance, đúng hàm và đúng chữ ký

```cpp
Source->OnVisitorsChanged.AddUniqueDynamic(
    this,
    &AExhibitObserver::HandleDynamicChanged);

// Khi dừng nghe:
Source->OnVisitorsChanged.RemoveDynamic(
    this,
    &AExhibitObserver::HandleDynamicChanged);
```

Handler phải được Unreal reflection biết đến:

```cpp
UFUNCTION()
void HandleDynamicChanged(
    AExhibitPublisher* Sender,
    int32 NewVisitors,
    int32 NewRevision);
```

Thứ tự, kiểu tham số và kiểu trả về phải khớp khai báo delegate. Không thay `int32` thành `float`, bỏ tham số nguồn hoặc thêm tham số tùy ý rồi trông chờ reflection tự chuyển đổi.

Macro `AddUniqueDynamic` tránh thêm lại cùng binding được xác định trên delegate đó; nó không tìm và tháo đăng ký ở nguồn P khi bạn chuyển sang nguồn Q. Hành vi unique được mô tả tại API [AddUniqueDynamic của Epic](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Core/TDynamicMulticas-/__Internal_AddUniqueDynamic). Chỉ dùng macro public `AddUniqueDynamic`, không gọi hàm `__Internal_...` trong trang API.

## 4. Sơ đồ vòng đời một lần quan sát

```mermaid
flowchart TD
    A["Nhận yêu cầu quan sát nguồn"] --> B{"Nguồn và ngữ cảnh hợp lệ?"}
    B -- "Không" --> C["Từ chối, giữ kết nối cũ"]
    B -- "Có" --> D{"Đang trong lần phát?"}
    D -- "Có" --> C
    D -- "Không" --> E["Tháo đăng ký trước trên đúng nguồn cũ"]
    E --> F["Lưu nguồn mới bằng weak pointer"]
    F --> G{"Chọn đường native hay dynamic"}
    G -- "Native" --> H["AddUObject và lưu handle"]
    G -- "Dynamic" --> I["AddUniqueDynamic đúng UFUNCTION"]
    H --> J["Đọc snapshot hiện tại"]
    I --> J
    J --> K["Chờ thông báo của chính nguồn này"]
    K --> L{"Đổi nguồn, dừng nghe hoặc EndPlay?"}
    L -- "Có" --> M["Remove hoặc RemoveDynamic của chính mình"]
    M --> N["Reset handle, nguồn và trạng thái quan sát"]
    L -- "Chưa" --> K
```

Snapshot giải quyết một vấn đề khác với subscription: bạn có thể bắt đầu nghe khi nguồn đã có giá trị 7, nhưng nguồn chưa phát thay đổi mới nào. Nếu chỉ đợi sự kiện tiếp theo, màn hình có thể giữ giá trị mặc định 0 quá lâu.

Trong hợp đồng đơn luồng của bài, thao tác gắn rồi đọc snapshot không gọi lệnh thay đổi xen giữa. Vì vậy, snapshot cung cấp giá trị hiện tại mà không làm tăng số callback. Đây không phải thuật toán giải quyết cuộc đua trên nhiều thread.

## 5. Sản phẩm mẫu: Delegate Exhibit

### 5.1. Các phần và điều kiện nghiệm thu

Dùng một dự án C++ có module ví dụ tên `DelegateExhibit`. Macro xuất lớp tương ứng là `DELEGATEEXHIBIT_API`. Nếu dự án dùng tên module khác, thay macro này bằng macro đã được dự án tạo, không thêm module mới chỉ để khớp bài.

Sản phẩm gồm ba lớp Actor:

1. `AExhibitPublisher`: dữ liệu và hai kênh thông báo.
2. `AExhibitObserver`: một instance chọn native hoặc dynamic, có bộ đếm.
3. `ADelegateExhibitRig`: nhận tham chiếu tới các Actor đã đặt trong màn chơi và chạy ca hữu hạn.

Điều kiện nghiệm thu trước khi chạy thử:

- Hai nguồn P và Q độc lập, cả hai bắt đầu ở số khách 0, revision 0.
- Bốn observer là bốn instance khác nhau, không phải bốn biến cùng trỏ một Actor.
- Nguồn không gọi lệnh lồng nhau trong lúc đang phát.
- Handler chỉ ghi nhận dữ liệu; không hủy Actor, gắn/tháo listener hay đổi nguồn trong callback.
- Mỗi người nghe có đúng một đăng ký được ví dụ quản lý.
- Dừng nghe A không làm B mất thông báo.
- Khi đổi từ P sang Q, người nghe đọc snapshot Q, không tiếp tục dùng revision của P.
- Các bộ đếm chỉ phục vụ ca ngắn; không dùng như bộ đếm thống kê dài hạn không giới hạn.
- Toàn bộ ca diễn ra trên game thread, trong một World; không có nguồn phát phụ hoặc Blueprint phát sinh thay đổi khác.

### 5.2. Header của nguồn phát: ExhibitPublisher.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ExhibitPublisher.generated.h"

class AExhibitPublisher;

DECLARE_MULTICAST_DELEGATE_ThreeParams(
    FExhibitVisitorsChangedNative,
    AExhibitPublisher*,
    int32,
    int32);

DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(
    FExhibitVisitorsChangedDynamic,
    AExhibitPublisher*, Sender,
    int32, NewVisitors,
    int32, NewRevision);

UCLASS()
class DELEGATEEXHIBIT_API AExhibitPublisher : public AActor
{
    GENERATED_BODY()

public:
    AExhibitPublisher();

    UFUNCTION(BlueprintCallable, Category = "Delegate Exhibit")
    bool TrySetVisitors(int32 NewVisitors);

    bool ReadSnapshot(
        int32& OutVisitors,
        int32& OutRevision) const;

    FExhibitVisitorsChangedNative& NativeChanged()
    {
        return VisitorsChangedNative;
    }

    bool IsDispatching() const
    {
        return bDispatching;
    }

    bool IsRetiring() const
    {
        return bRetiring;
    }

    UPROPERTY(BlueprintAssignable, Category = "Delegate Exhibit")
    FExhibitVisitorsChangedDynamic OnVisitorsChanged;

protected:
    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    FExhibitVisitorsChangedNative VisitorsChangedNative;

    int32 Visitors = 0;
    int32 Revision = 0;
    bool bDispatching = false;
    bool bRetiring = false;
};
```

Header do Unreal sinh phải là include cuối trong danh sách include. Khai báo forward phía sau các include không vi phạm quy tắc đó. Cả hai delegate đều mang nguồn gửi để người nghe có thể đối chiếu, không phải đoán “sự kiện này có lẽ đến từ quầy mình đang nhìn”.

Accessor native trả một tham chiếu để minh họa binding trực tiếp. Nó không cưỡng chế rằng chỉ publisher được `Broadcast` từ C++; các thành phần của sản phẩm phải tôn trọng quy tắc chỉ nguồn tự phát. Khi cần ranh giới chặt hơn, có thể cung cấp API đăng ký hẹp hoặc kiểu event có giới hạn chủ thể phát, thay vì biến accessor thành một cổng sửa trạng thái tùy ý.

### 5.3. Cài đặt nguồn: ExhibitPublisher.cpp

```cpp
#include "ExhibitPublisher.h"
#include "Templates/UnrealTemplate.h"

AExhibitPublisher::AExhibitPublisher()
{
    PrimaryActorTick.bCanEverTick = false;
}

bool AExhibitPublisher::ReadSnapshot(
    int32& OutVisitors,
    int32& OutRevision) const
{
    if (!IsInGameThread() || bRetiring)
    {
        return false;
    }

    OutVisitors = Visitors;
    OutRevision = Revision;
    return true;
}

bool AExhibitPublisher::TrySetVisitors(int32 NewVisitors)
{
    if (!ensureMsgf(
            IsInGameThread(),
            TEXT("Delegate Exhibit requires the game thread.")))
    {
        return false;
    }

    if (bRetiring || bDispatching)
    {
        return false;
    }

    if (NewVisitors < 0 || NewVisitors > 10000)
    {
        return false;
    }

    if (NewVisitors == Visitors || Revision == MAX_int32)
    {
        return false;
    }

    Visitors = NewVisitors;
    ++Revision;

    const int32 CommittedVisitors = Visitors;
    const int32 CommittedRevision = Revision;

    TGuardValue<bool> DispatchGuard(bDispatching, true);

    VisitorsChangedNative.Broadcast(
        this,
        CommittedVisitors,
        CommittedRevision);

    OnVisitorsChanged.Broadcast(
        this,
        CommittedVisitors,
        CommittedRevision);

    return true;
}

void AExhibitPublisher::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bRetiring = true;
    Super::EndPlay(EndPlayReason);
}
```

Trạng thái được ghi **trước** khi gửi thông báo. Hai biến `Committed...` là bản sao giá trị để toàn bộ lần phát dùng cùng payload. [`TGuardValue`](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Core/TGuardValue) phục hồi cờ khi rời scope; lệnh thay đổi được gọi lồng từ handler sẽ thấy `bDispatching` và bị từ chối.

Đây là chính sách chống re-entry của ví dụ, không phải khóa đồng bộ. Một lệnh lồng bị từ chối sẽ không tự được đưa vào hàng đợi để chạy sau. Nếu sản phẩm cần xếp lệnh, thiết kế hàng đợi hữu hạn và quy tắc xử lý riêng.

Hai câu lệnh `Broadcast` trong hàm có trình tự do C++ của chúng ta viết. Tuy vậy, không listener nào được dùng trình tự giữa hai kênh làm điều kiện đúng đắn, càng không được giả định thứ tự các listener bên trong từng kênh.

Hàm trả `true` có nghĩa “nguồn đã chấp nhận thay đổi trong hợp đồng này”, không có nghĩa mọi giao diện đã render xong một frame hay một tác vụ ngoài hệ thống đã thành công.

### 5.4. Header người nghe: ExhibitObserver.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Delegates/IDelegateInstance.h"
#include "ExhibitObserver.generated.h"

class AExhibitPublisher;

UCLASS()
class DELEGATEEXHIBIT_API AExhibitObserver : public AActor
{
    GENERATED_BODY()

public:
    AExhibitObserver();

    UFUNCTION(BlueprintCallable, Category = "Delegate Exhibit")
    bool StartNative(AExhibitPublisher* NewSource);

    UFUNCTION(BlueprintCallable, Category = "Delegate Exhibit")
    bool StartDynamic(AExhibitPublisher* NewSource);

    UFUNCTION(BlueprintCallable, Category = "Delegate Exhibit")
    void StopObserving();

    int32 GetCallbackEntries() const
    {
        return CallbackEntries;
    }

    int32 GetAcceptedChanges() const
    {
        return AcceptedChanges;
    }

    int32 GetSnapshotReads() const
    {
        return SnapshotReads;
    }

    int32 GetDisplayedVisitors() const
    {
        return DisplayedVisitors;
    }

    int32 GetDisplayedRevision() const
    {
        return DisplayedRevision;
    }

    bool HasSnapshot() const
    {
        return bHasSnapshot;
    }

protected:
    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    bool StartObserving(
        AExhibitPublisher* NewSource,
        bool bWantDynamic);

    void HandleNativeChanged(
        AExhibitPublisher* Sender,
        int32 NewVisitors,
        int32 NewRevision);

    UFUNCTION()
    void HandleDynamicChanged(
        AExhibitPublisher* Sender,
        int32 NewVisitors,
        int32 NewRevision);

    void ConsumeChange(
        AExhibitPublisher* Sender,
        int32 NewVisitors,
        int32 NewRevision);

    TWeakObjectPtr<AExhibitPublisher> ObservedSource;
    FDelegateHandle NativeHandle;

    bool bDynamicRoute = false;
    bool bHasSnapshot = false;
    bool bEndingPlay = false;

    int32 DisplayedVisitors = 0;
    int32 DisplayedRevision = INDEX_NONE;

    int32 CallbackEntries = 0;
    int32 AcceptedChanges = 0;
    int32 SnapshotReads = 0;
};
```

Một weak pointer nói “tôi muốn quan sát nguồn này nếu nó còn hợp lệ”, không nói “tôi sở hữu hoặc kéo dài phiên hoạt động của nguồn”. Tài liệu [Object Pointers](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6) là cơ sở để phân biệt tham chiếu không sở hữu này với tham chiếu giữ đối tượng cho GC.

Các biến đếm có hai tầng:

- `CallbackEntries`: số lần đi vào handler. Nếu gắn trùng, con số này có thể tăng dù bộ lọc revision bỏ qua payload lần hai.
- `AcceptedChanges`: số thay đổi được chấp nhận sau kiểm tra nguồn và revision.
- `SnapshotReads`: số lần chủ động đồng bộ trạng thái khi bắt đầu nghe, không tính là callback.

Chỉ nhìn `AcceptedChanges` sẽ có thể che mất lỗi gắn trùng. Vì vậy ca thử kiểm tra cả hai con số, không dùng bộ lọc revision để “chứng minh” binding không trùng.

### 5.5. Cài đặt người nghe: ExhibitObserver.cpp

```cpp
#include "ExhibitObserver.h"
#include "ExhibitPublisher.h"

AExhibitObserver::AExhibitObserver()
{
    PrimaryActorTick.bCanEverTick = false;
}

bool AExhibitObserver::StartNative(AExhibitPublisher* NewSource)
{
    return StartObserving(NewSource, false);
}

bool AExhibitObserver::StartDynamic(AExhibitPublisher* NewSource)
{
    return StartObserving(NewSource, true);
}

bool AExhibitObserver::StartObserving(
    AExhibitPublisher* NewSource,
    bool bWantDynamic)
{
    if (!IsInGameThread() || bEndingPlay || !IsValid(NewSource))
    {
        return false;
    }

    if (NewSource->IsRetiring() || NewSource->IsDispatching())
    {
        return false;
    }

    if (AExhibitPublisher* Previous = ObservedSource.Get())
    {
        if (Previous->IsDispatching())
        {
            return false;
        }
    }

    StopObserving();

    ObservedSource = NewSource;
    bDynamicRoute = bWantDynamic;

    if (bDynamicRoute)
    {
        NewSource->OnVisitorsChanged.AddUniqueDynamic(
            this,
            &AExhibitObserver::HandleDynamicChanged);
    }
    else
    {
        NativeHandle = NewSource->NativeChanged().AddUObject(
            this,
            &AExhibitObserver::HandleNativeChanged);
    }

    int32 CurrentVisitors = 0;
    int32 CurrentRevision = INDEX_NONE;

    if (!NewSource->ReadSnapshot(CurrentVisitors, CurrentRevision))
    {
        StopObserving();
        return false;
    }

    DisplayedVisitors = CurrentVisitors;
    DisplayedRevision = CurrentRevision;
    bHasSnapshot = true;
    ++SnapshotReads;

    return true;
}

void AExhibitObserver::StopObserving()
{
    if (!ensureMsgf(
            IsInGameThread(),
            TEXT("StopObserving requires the game thread.")))
    {
        return;
    }

    if (AExhibitPublisher* Previous = ObservedSource.Get())
    {
        if (NativeHandle.IsValid())
        {
            Previous->NativeChanged().Remove(NativeHandle);
        }

        if (bDynamicRoute)
        {
            Previous->OnVisitorsChanged.RemoveDynamic(
                this,
                &AExhibitObserver::HandleDynamicChanged);
        }
    }

    NativeHandle.Reset();
    ObservedSource.Reset();
    bDynamicRoute = false;

    bHasSnapshot = false;
    DisplayedVisitors = 0;
    DisplayedRevision = INDEX_NONE;
}

void AExhibitObserver::HandleNativeChanged(
    AExhibitPublisher* Sender,
    int32 NewVisitors,
    int32 NewRevision)
{
    ++CallbackEntries;
    ConsumeChange(Sender, NewVisitors, NewRevision);
}

void AExhibitObserver::HandleDynamicChanged(
    AExhibitPublisher* Sender,
    int32 NewVisitors,
    int32 NewRevision)
{
    ++CallbackEntries;
    ConsumeChange(Sender, NewVisitors, NewRevision);
}

void AExhibitObserver::ConsumeChange(
    AExhibitPublisher* Sender,
    int32 NewVisitors,
    int32 NewRevision)
{
    if (bEndingPlay || !bHasSnapshot)
    {
        return;
    }

    if (!IsValid(Sender) || Sender != ObservedSource.Get())
    {
        return;
    }

    if (NewRevision <= DisplayedRevision)
    {
        return;
    }

    DisplayedVisitors = NewVisitors;
    DisplayedRevision = NewRevision;
    ++AcceptedChanges;
}

void AExhibitObserver::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bEndingPlay = true;
    StopObserving();
    Super::EndPlay(EndPlayReason);
}
```

**Phân tích thiết kế:** Các lựa chọn dưới đây giữ rõ ownership, tránh mất kết nối tốt vì đầu vào sai và tách kiểm chứng subscription khỏi dữ liệu hiển thị; đó là các lý do chọn API có phiên bắt đầu/kết thúc thay cho bind rải rác.

1. **Kiểm tra nguồn mới trước khi tháo nguồn cũ.** Truyền `nullptr` không vô tình làm mất kết nối đang dùng. Muốn ngắt thật, gọi rõ `StopObserving`.
2. **Tháo trước khi ghi đè con trỏ nguồn.** Nếu gán Q vào `ObservedSource` rồi mới dùng nó để tháo, đăng ký trên P sẽ bị bỏ quên.
3. **Gắn lại cùng nguồn vẫn tháo lần trước.** Số binding được ví dụ quản lý luôn trở về một; số lần đọc snapshot vẫn tăng, nên “không gắn trùng” không có nghĩa mọi bộ đếm bất biến.
4. **Không reset bộ đếm khi dừng nghe.** Chúng tích lũy trong ca thử ngắn để ta phát hiện callback đến sau khi đã dừng. Trạng thái hiển thị thì bị xóa.
5. **Revision được đặt lại bằng snapshot của nguồn mới.** Q revision 1 vẫn hợp lệ dù P trước đó ở revision 20.
6. **Không gọi `RemoveAll` hoặc `Clear`.** Người nghe chỉ tháo phần nó quản lý.
7. **Không có xử lý thế giới nhiều thread.** Kiểm tra game thread là ràng buộc của mẫu, không phải miễn trừ trách nhiệm đồng bộ của một chương trình khác.

`AddUObject` có cơ chế nhận biết vòng đời UObject, nhưng việc đối tượng vẫn còn tồn tại không đồng nghĩa nó vẫn muốn nghe. Đổi quầy, đóng một cửa sổ hay kết thúc một phiên quan sát đều có thể xảy ra **trước** GC. Cleanup chủ động giải quyết ý nghĩa phiên quan sát chứ không chỉ tránh con trỏ treo.

### 5.6. Rig thực hành: DelegateExhibitRig.h

Rig không tìm Actor đầu tiên trong World. Tham chiếu được gán tường minh trong màn chơi để tránh ca thử “chạy đúng” với một nguồn không mong muốn.

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "DelegateExhibitRig.generated.h"

class AExhibitPublisher;
class AExhibitObserver;

UCLASS()
class DELEGATEEXHIBIT_API ADelegateExhibitRig : public AActor
{
    GENERATED_BODY()

public:
    ADelegateExhibitRig();

    UPROPERTY(EditInstanceOnly, Category = "Delegate Exhibit")
    TObjectPtr<AExhibitPublisher> PublisherP;

    UPROPERTY(EditInstanceOnly, Category = "Delegate Exhibit")
    TObjectPtr<AExhibitPublisher> PublisherQ;

    UPROPERTY(EditInstanceOnly, Category = "Delegate Exhibit")
    TObjectPtr<AExhibitObserver> NativeA;

    UPROPERTY(EditInstanceOnly, Category = "Delegate Exhibit")
    TObjectPtr<AExhibitObserver> NativeB;

    UPROPERTY(EditInstanceOnly, Category = "Delegate Exhibit")
    TObjectPtr<AExhibitObserver> DynamicA;

    UPROPERTY(EditInstanceOnly, Category = "Delegate Exhibit")
    TObjectPtr<AExhibitObserver> DynamicB;

protected:
    virtual void BeginPlay() override;
};
```

### 5.7. Rig thực hành: DelegateExhibitRig.cpp

```cpp
#include "DelegateExhibitRig.h"
#include "ExhibitObserver.h"
#include "ExhibitPublisher.h"

ADelegateExhibitRig::ADelegateExhibitRig()
{
    PrimaryActorTick.bCanEverTick = false;
}

void ADelegateExhibitRig::BeginPlay()
{
    Super::BeginPlay();

    const bool bAllPresent =
        IsValid(PublisherP.Get()) &&
        IsValid(PublisherQ.Get()) &&
        IsValid(NativeA.Get()) &&
        IsValid(NativeB.Get()) &&
        IsValid(DynamicA.Get()) &&
        IsValid(DynamicB.Get());

    if (!bAllPresent)
    {
        UE_LOG(LogTemp, Error, TEXT("Exhibit: assign all six references."));
        return;
    }

    const bool bDistinct =
        PublisherP.Get() != PublisherQ.Get() &&
        NativeA.Get() != NativeB.Get() &&
        NativeA.Get() != DynamicA.Get() &&
        NativeA.Get() != DynamicB.Get() &&
        NativeB.Get() != DynamicA.Get() &&
        NativeB.Get() != DynamicB.Get() &&
        DynamicA.Get() != DynamicB.Get();

    const bool bSameWorld =
        PublisherP->GetWorld() == GetWorld() &&
        PublisherQ->GetWorld() == GetWorld() &&
        NativeA->GetWorld() == GetWorld() &&
        NativeB->GetWorld() == GetWorld() &&
        DynamicA->GetWorld() == GetWorld() &&
        DynamicB->GetWorld() == GetWorld();

    if (!bDistinct || !bSameWorld)
    {
        UE_LOG(LogTemp, Error, TEXT("Exhibit: distinct actors in one World required."));
        return;
    }

    auto Check = [](bool bCondition, const TCHAR* Label)
    {
        if (!bCondition)
        {
            UE_LOG(LogTemp, Error, TEXT("Exhibit check failed: %s"), Label);
        }
        return bCondition;
    };

    auto HasCounts = [this](int32 NA, int32 NB, int32 DA, int32 DB)
    {
        return
            NativeA->GetCallbackEntries() == NA &&
            NativeA->GetAcceptedChanges() == NA &&
            NativeB->GetCallbackEntries() == NB &&
            NativeB->GetAcceptedChanges() == NB &&
            DynamicA->GetCallbackEntries() == DA &&
            DynamicA->GetAcceptedChanges() == DA &&
            DynamicB->GetCallbackEntries() == DB &&
            DynamicB->GetAcceptedChanges() == DB;
    };

    int32 PCount = INDEX_NONE;
    int32 PRevision = INDEX_NONE;
    int32 QCount = INDEX_NONE;
    int32 QRevision = INDEX_NONE;

    const bool bFreshSources =
        PublisherP->ReadSnapshot(PCount, PRevision) &&
        PublisherQ->ReadSnapshot(QCount, QRevision) &&
        PCount == 0 && PRevision == 0 &&
        QCount == 0 && QRevision == 0;

    if (!Check(bFreshSources && HasCounts(0, 0, 0, 0), TEXT("fresh state")))
    {
        return;
    }

    if (!Check(
            NativeA->StartNative(PublisherP.Get()) &&
            NativeB->StartNative(PublisherP.Get()) &&
            DynamicA->StartDynamic(PublisherP.Get()) &&
            DynamicB->StartDynamic(PublisherP.Get()),
            TEXT("initial subscriptions")))
    {
        return;
    }

    if (!Check(
            NativeA->StartNative(PublisherP.Get()) &&
            DynamicA->StartDynamic(PublisherP.Get()) &&
            NativeA->GetSnapshotReads() == 2 &&
            DynamicA->GetSnapshotReads() == 2 &&
            HasCounts(0, 0, 0, 0),
            TEXT("repeat attach has no callback")))
    {
        return;
    }

    if (!Check(
            PublisherP->TrySetVisitors(4) &&
            HasCounts(1, 1, 1, 1),
            TEXT("P becomes four")))
    {
        return;
    }

    if (!Check(
            !PublisherP->TrySetVisitors(4) &&
            !PublisherP->TrySetVisitors(-1) &&
            !PublisherP->TrySetVisitors(10001) &&
            HasCounts(1, 1, 1, 1),
            TEXT("no-op and rejected commands")))
    {
        return;
    }

    NativeA->StopObserving();
    DynamicA->StopObserving();

    if (!Check(
            PublisherP->TrySetVisitors(5) &&
            HasCounts(1, 2, 1, 2),
            TEXT("only B observers remain on P")))
    {
        return;
    }

    if (!Check(
            NativeA->StartNative(PublisherQ.Get()) &&
            DynamicA->StartDynamic(PublisherQ.Get()) &&
            NativeA->GetDisplayedVisitors() == 0 &&
            NativeA->GetDisplayedRevision() == 0 &&
            DynamicA->GetDisplayedVisitors() == 0 &&
            DynamicA->GetDisplayedRevision() == 0 &&
            HasCounts(1, 2, 1, 2),
            TEXT("A observers read Q snapshot")))
    {
        return;
    }

    if (!Check(
            PublisherP->TrySetVisitors(6) &&
            HasCounts(1, 3, 1, 3),
            TEXT("P cannot update Q observers")))
    {
        return;
    }

    if (!Check(
            PublisherQ->TrySetVisitors(2) &&
            HasCounts(2, 3, 2, 3),
            TEXT("Q updates only A observers")))
    {
        return;
    }

    NativeA->StopObserving();
    NativeB->StopObserving();
    DynamicA->StopObserving();
    DynamicB->StopObserving();

    if (!Check(
            PublisherP->TrySetVisitors(7) &&
            PublisherQ->TrySetVisitors(3) &&
            HasCounts(2, 3, 2, 3) &&
            !NativeA->HasSnapshot() &&
            !DynamicA->HasSnapshot(),
            TEXT("all subscriptions explicitly released")))
    {
        return;
    }

    UE_LOG(
        LogTemp,
        Display,
        TEXT("Exhibit: reached all expected checks in this finite case."));
}
```

Hai lambda trong rig chỉ là hàm trợ giúp cục bộ, được gọi ngay trên stack. Chúng không được lưu vào delegate. Đừng suy từ `[this]` ở đây sang kết luận rằng giữ một lambda `[this]` lâu dài trong một publisher là an toàn.

Rig dừng sớm khi phát hiện sai khác; vì vậy không dùng dòng log cuối nếu đã thấy một dòng `Exhibit check failed`. Nếu cần dọn đăng ký ngay khi một bước thất bại, có thể thêm cơ chế cleanup theo scope cho rig. Trong bản học tập này, observer vẫn có cleanup ở `EndPlay`; khi sửa lỗi và chạy lại, bắt đầu một phiên PIE mới thay vì tái sử dụng giữa chừng các bộ đếm cũ.

### 5.8. Cách lắp ca thử trong Editor

1. Tạo các lớp và thêm sáu file đúng vào module dự án C++ của bạn.
2. Đảm bảo macro API khớp module; các phụ thuộc C++ cơ bản của dự án Actor đã có `Core`, `CoreUObject`, `Engine`.
3. Tự build dự án bằng quy trình phù hợp với phiên bản Unreal đang cài. Tài liệu này chưa thực hiện bước đó thay bạn.
4. Trong một map thử mới, đặt hai `ExhibitPublisher`, bốn `ExhibitObserver` và một `DelegateExhibitRig`.
5. Gán sáu tham chiếu trong Details của rig, đúng instance P/Q và NativeA/NativeB/DynamicA/DynamicB.
6. Không gắn thêm Blueprint listener có tác dụng thay đổi dữ liệu, không gọi lệnh trong construction hay `BeginPlay` của Actor khác.
7. Chạy PIE và đọc Output Log. Rig chạy một lần trong `BeginPlay`; dừng PIE trước khi bắt đầu lại ca.
8. Đối chiếu từng bước với bảng dưới. Khi lỗi, sửa bước đầu tiên sai thay vì chỉ cố làm xuất hiện dòng log cuối.

C++ observer dùng đường dynamic đã đủ để kiểm tra cơ chế phản chiếu. Nếu muốn gắn thêm một Blueprint observer trực quan, dùng `On Visitors Changed` của đúng nguồn, tạo event có đủ ba tham số và quản lý bind/unbind riêng. Khi làm vậy, bạn đã mở rộng tập người nghe; bảng số đếm của bốn observer C++ vẫn không biến thành bảng mô tả tất cả listener trong World.

## 6. Kết quả dự kiến của ca hữu hạn

**Bảng sau là tính toán từ hợp đồng và mã minh họa, chưa phải kết quả đo trong Editor.** Ký hiệu NA/NB là native A/B, DA/DB là dynamic A/B. Mỗi con số ở bốn cột cuối là cả `CallbackEntries` và `AcceptedChanges` trong ca chuẩn.

| Mốc | Thao tác sau mốc trước | Trạng thái nguồn liên quan | NA | NB | DA | DB |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 0 | Bắt đầu phiên mới | P=0/r0; Q=0/r0 | 0 | 0 | 0 | 0 |
| 1 | Gắn cả bốn vào P | Đọc snapshot, không phát | 0 | 0 | 0 | 0 |
| 2 | Gắn lại NA và DA vào P | Mỗi A đọc snapshot lần hai | 0 | 0 | 0 | 0 |
| 3 | P nhận giá trị 4 | P=4/r1 | 1 | 1 | 1 | 1 |
| 4 | P nhận lại 4, rồi -1 và 10001 | Cả ba lệnh không đổi trạng thái | 1 | 1 | 1 | 1 |
| 5 | Dừng NA/DA, P nhận 5 | P=5/r2 | 1 | 2 | 1 | 2 |
| 6 | Gắn NA/DA vào Q | Hai A thấy Q=0/r0 | 1 | 2 | 1 | 2 |
| 7 | P nhận 6 | P=6/r3 | 1 | 3 | 1 | 3 |
| 8 | Q nhận 2 | Q=2/r1 | 2 | 3 | 2 | 3 |
| 9 | Dừng tất cả, P nhận 7 và Q nhận 3 | P=7/r4; Q=3/r2 | 2 | 3 | 2 | 3 |

Từ mốc 5 thấy rõ hai kiểu bỏ đăng ký riêng: tháo native handle của NA vẫn để NB hoạt động; tháo cặp dynamic instance/hàm của DA vẫn để DB hoạt động.

Ở mốc 8, NA và DA chấp nhận revision 1 của Q. Điều này đúng vì snapshot ở mốc 6 đã thay revision hiển thị bằng revision của Q, không giữ revision 1 trước đó của P để so một cách thiếu định danh nguồn.

Tổng số lượt đi vào handler trong ca chuẩn là 10, phân bố 2 + 3 + 2 + 3. Con số này chỉ kiểm tra bốn observer của ca trên, không phải mức trần khả năng của delegate, không phải kết quả benchmark và không suy ra các callback chạy đồng thời.

### 6.1. Kiểm tra vòng đời tách khỏi kiểm tra dừng nghe thủ công

Ca rig chứng minh đường `StopObserving` tường minh; nó không tự chứng minh mọi đường `EndPlay`. Cần một ca riêng, không chạy đồng thời với rig:

- Đặt một nguồn và hai observer cùng nghe; cập nhật một lần để xác nhận cả hai đã nối.
- Cho một observer kết thúc bằng `Destroy` và quan sát breakpoint hoặc log của `EndPlay`.
- Sau khi đường kết thúc đó hoàn tất, phát một thay đổi từ nguồn còn hoạt động.
- Observer còn lại phải tiếp tục nhận; không đọc getter hoặc gọi hàm trên observer đã bị hủy để “xem có nhận không”.
- Thử tiếp việc kết thúc PIE và chuyển màn chơi để xem đường cleanup dự kiến có được gọi trong ngữ cảnh dự án hay không.

Tài liệu [Actor Lifecycle của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6) mô tả `EndPlay` xuất hiện trong nhiều đường kết thúc gameplay, không chỉ một lệnh `Destroy`. Đó là lý do bài đặt việc dừng quan sát tại đây thay vì đợi destructor C++ hay chỉ xử lý sự kiện bị hủy.

Nếu nguồn kết thúc trước observer, weak pointer có thể không còn cung cấp nguồn hợp lệ để gọi `Remove`. Observer vẫn phải xóa bookkeeping của chính nó. Không cố khôi phục một con trỏ đã vô hiệu chỉ để thực hiện cleanup “cho đủ dòng”.

Mẫu đang mô tả Actor theo một phiên hoạt động kết thúc. Nếu dự án chủ động tái kích hoạt cùng instance sau streaming, cần thiết kế lại ranh giới activation/deactivation và reset cờ/bộ đếm thích hợp; không giả định rằng việc bộ nhớ chưa được GC đồng nghĩa phiên cũ vẫn đang hoạt động.

### 6.2. Cổng kiểm chứng và sổ expected–observed

Chỉ đổi kết quả một cổng sang `PASS` khi đã có bằng chứng của đúng phiên chạy và đúng phạm vi. `NOT_RUN` là chưa thực hiện; `BLOCKED` là đã xác định trở ngại như thiếu Unreal hoặc thiếu toolchain; `FAIL` là đã thực hiện nhưng sai điều kiện. Không chuyển `NOT_RUN` thành `PASS` vì đọc code thấy hợp lý. Toàn bộ cột quan sát dưới đây hiện là `NOT_RUN`, không phải log được thu trong tài liệu.

| Cổng | Điều kiện/đầu vào | Expected: điều kiện đạt dự kiến | Observed và bằng chứng cần ghi |
| --- | --- | --- | --- |
| E1: Build/reflection | Sáu file, macro API của module thật, toolchain của dự án | Build thành công; UHT nhận handler dynamic đúng chữ ký; không lỗi generated header | `NOT_RUN`; ghi phiên bản UE, target/configuration, lệnh hoặc thao tác build và log kết thúc |
| E2: Chuẩn bị ca | Map mới, sáu tham chiếu khác instance đúng vai trò trong cùng World | Không có lỗi `assign all six references`, `distinct actors` hoặc `fresh state` | `NOT_RUN`; ghi tên map, instance được gán và log đầu phiên |
| E3: Gắn lặp và no-op | Mốc 1–4, không listener phụ đổi dữ liệu | Snapshot A tăng lên 2; callback còn 0 trước P=4, rồi cả bốn là 1; lệnh 4/-1/10001 không tăng tiếp | `NOT_RUN`; ghi từng mốc và bốn bộ đếm, không chỉ ảnh giá trị cuối |
| E4: Cleanup cục bộ | Dừng NA/DA, P=5 rồi P=6 sau khi A chuyển Q | Ở mốc 7, A vẫn 1, B là 3; không có callback P lọt vào A | `NOT_RUN`; ghi cả `CallbackEntries` lẫn `AcceptedChanges` của từng observer còn hợp lệ |
| E5: Đổi nguồn | Snapshot Q=0/r0 rồi Q=2/r1 | A đọc Q ngay, không đợi lần phát; mốc 8 cho 2/3/2/3; revision thấp của Q không bị loại | `NOT_RUN`; ghi nguồn đang quan sát, snapshot và bốn bộ đếm |
| E6: Dừng toàn bộ | Dừng bốn observer rồi P=7, Q=3 | Mốc 9 giữ 2/3/2/3; không có `Exhibit check failed`; dòng cuối chỉ xuất hiện sau mọi kiểm tra của rig | `NOT_RUN`; lưu Output Log trọn phiên, không chọn riêng dòng thành công |
| E7: Vòng đời riêng | Ca riêng ở mục 6.1, A bị hủy trong khi B và nguồn còn hoạt động | EndPlay/cleanup A được ghi nhận; B tăng đúng một callback và một accepted change sau cập nhật kế tiếp | `NOT_RUN`; ghi log/breakpoint trước khi A không còn dùng được, chỉ đọc bộ đếm B sau hủy |
| E8: Biên ngoài rig | Ca riêng: thử nguồn mới không hợp lệ; ca âm theo bài 6 dùng handler thử lệnh lồng | Bắt đầu nghe bị từ chối trước khi mất kết nối cũ; lệnh lồng bị từ chối, không tự được xếp hàng | `NOT_RUN`; ghi đầu vào, giá trị trả về, nguồn/counters trước–sau; không thêm/bớt listener trong lúc phát |

Rig chỉ cung cấp sẵn các kiểm tra E2–E6; E1 cần build thật, E7–E8 cần bố trí ca riêng và bổ sung quan sát phù hợp. Khi một cổng `FAIL`, ghi mốc sai đầu tiên, dừng phiên và sửa nguyên nhân; không chạy tiếp trên trạng thái dở để so với bảng của phiên mới. Nếu E1 bị `BLOCKED` vì thiếu toolchain, các cổng cần chạy Editor vẫn là chưa có bằng chứng, không suy thành thất bại của delegate.

Đối với sản phẩm này, nghiệm thu hành vi gồm build và tất cả ca trong phạm vi đã chọn đạt bằng chứng; kiểm tra nội dung bài chỉ xác nhận cấu trúc/hợp đồng. Kết quả rig không đại diện cho packaged build, nhiều World, replication, streaming tái kích hoạt hoặc thread khác. Các phạm vi đó phải có ca và cổng riêng trước khi tuyên bố hỗ trợ.

## 7. Thời điểm nào phải bỏ đăng ký?

Không có một thời điểm duy nhất đúng cho mọi loại observer. Chọn ranh giới theo **phiên quan sát**:

| Ngữ cảnh | Bắt đầu nghe | Dừng nghe | Lưu ý |
| --- | --- | --- | --- |
| Actor chỉ quan sát trong suốt phiên gameplay | Khi được cấp nguồn hợp lệ | `EndPlay` và khi đổi nguồn | Không dựa vào thứ tự BeginPlay của hai Actor bất kỳ |
| Actor còn sống nhưng ngừng làm bảng quan sát | Khi kích hoạt bảng | Khi ngừng vai trò, trước EndPlay | UObject còn sống vẫn có thể không còn nhu cầu nghe |
| Widget có vòng đời hiển thị riêng | Khi thật sự mở một phiên hiển thị | Khi đóng hoặc hủy phiên đó | “Ẩn” không mặc định đồng nghĩa đối tượng đã bị hủy |
| Component có bật/tắt vai trò | Khi vai trò được bật | Khi vai trò được tắt; thêm cleanup vòng đời phù hợp | Ghép cặp API riêng của Component, không chép nguyên Actor một cách mù quáng |
| Observer thay đối tượng mục tiêu | Khi bắt đầu mục tiêu mới | Tháo mục tiêu cũ trước khi ghi đè tham chiếu | Nguồn và handle phải đi cùng nhau |
| Subscription nằm ở đối tượng sống lâu | Khi bắt đầu phiên nghiệp vụ | Khi phiên nghiệp vụ kết thúc | Weak binding không thay thế ranh giới phiên |

Bảng widget và component là định hướng thiết kế, không phải hướng dẫn rằng phải bind ở một callback cố định trong mọi framework. Hãy xác định một hàm bắt đầu và một hàm kết thúc idempotent, rồi nối chúng vào vòng đời thật mà sản phẩm đang dùng.

Trong mẫu, `StopObserving` có thể được gọi nhiều lần nối tiếp trên game thread. Lần đầu tháo và xóa trạng thái; những lần sau thấy nguồn rỗng, không tháo nhầm một người khác. Đây là tính chất quan trọng vì đường đóng chức năng và `EndPlay` có thể đều đi qua cleanup.

### 7.1. Không dùng GC như công tắc ngắt phiên

Một observer vẫn tồn tại có thể tiếp tục nhận callback dù không còn hiển thị. Cơ chế weak của binding giúp tránh một số trường hợp gọi vào UObject không hợp lệ; nó không biết rằng người dùng vừa chuyển sang quầy khác.

Tương tự, một `UPROPERTY` giữ tham chiếu không biến Actor đã rời gameplay thành Actor nên tiếp tục phát. Phân biệt tính hợp lệ bộ nhớ, trạng thái gameplay và nhu cầu quan sát là điều giúp code dừng đúng lúc.

### 7.2. Không nhầm cục bộ và toàn cục

`Remove(Handle)` chọn một đăng ký native trên một nguồn. Theo API [Remove](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Core/TMulticastDelegateRegistration_v-/Remove?lang=en-US), thao tác này làm việc với handle của instance đăng ký; không cần dựa vào vị trí listener trong một danh sách.

`RemoveDynamic(this, &Class::Handler)` chọn cặp đối tượng/hàm ở dynamic delegate đó. Hai instance cùng lớp, cùng handler vẫn là hai người nghe khác nhau.

`RemoveAll(this)` có phạm vi rộng hơn một handle: nó có thể tháo các hàm khác của chính đối tượng đó trên nguồn. `Clear()` rộng hơn nữa, làm mất các đăng ký khác. Không dùng hai thao tác rộng này làm nút “sửa mọi lỗi trùng binding” trong một listener chỉ sở hữu một subscription.

## 8. Lỗi thường gặp và cách sửa

### 8.1. Gắn trong Tick nên một thay đổi gọi hàng chục lần

**Triệu chứng:** Giá trị cuối vẫn đúng nhưng log lặp, âm thanh phát nhiều lần hoặc tổng số handler tăng theo thời gian chơi.

**Nguyên nhân:** Mỗi Tick thêm một binding mới. Bộ lọc revision có thể che mất lỗi ở dữ liệu hiển thị nhưng không xóa chi phí đi vào handler.

**Cách sửa:** Chuyển sang API bắt đầu quan sát có cleanup trước khi gắn; lưu handle native. Đo cả số lượt vào handler lẫn số thay đổi được chấp nhận. Không chỉ đổi `AddDynamic` thành `AddUniqueDynamic` rồi bỏ qua phần vòng đời của native.

### 8.2. Đã Reset handle nhưng vẫn nhận sự kiện

**Triệu chứng/hệ quả:** Sau khi màn hình đã đóng, `CallbackEntries` vẫn tăng; lần đăng ký cũ bị bỏ quên còn khiến việc gắn lại có thể tạo hai lần đi vào handler.

**Nguyên nhân:** Mới xóa định danh trong observer, chưa gọi `Remove` trên nguồn đang chứa binding.

**Cách sửa:** Lưu đúng nguồn khi đăng ký, tháo ở nguồn đó rồi mới reset handle. Nếu không còn nguồn hợp lệ, chỉ reset bookkeeping cục bộ, không dereference con trỏ cũ.

### 8.3. Đổi nguồn rồi tháo nhầm nguồn mới

**Triệu chứng/hệ quả:** Đang nhìn Q nhưng thay đổi P vẫn làm tăng lượt vào handler; bộ lọc nguồn có thể giữ hình đúng và che đi đăng ký rò rỉ. Nguyên nhân là đã ghi đè con trỏ P trước khi dùng handle của P để tháo.

**Mã sai về thứ tự:**

```cpp
ObservedSource = NewSource;
// Bây giờ mất dấu nguồn cũ mà NativeHandle thuộc về.
ObservedSource->NativeChanged().Remove(NativeHandle);
```

**Cách sửa:** Giữ cặp nguồn cũ/handle cho đến khi cleanup xong. Gán nguồn mới sau đó. Handle không tự mang một API đủ để tìm lại publisher đúng cho bạn.

### 8.4. Dynamic handler không được gọi

**Biểu hiện/nguyên nhân:** Native observer cập nhật nhưng dynamic observer đứng yên, hoặc build phản chiếu báo lỗi vì chữ ký/UFUNCTION không khớp. Chọn sai instance hay lệnh bị từ chối cũng gây biểu hiện tương tự; không sửa bằng cách tăng số lần bind.

**Cách sửa:** Xác định nhánh đầu tiên sai bằng danh sách dưới, sửa khai báo/chữ ký/instance hoặc điều kiện lệnh tương ứng, build lại nếu đổi reflection rồi chạy một phiên mới.

Kiểm tra có hệ thống:

1. Property thật sự dùng dynamic multicast hay đang là native?
2. Handler đã có `UFUNCTION()` trong header chưa?
3. Chữ ký có khớp kiểu, thứ tự tham số và `void` không?
4. Instance được bind có đúng instance đang quan sát không?
5. Publisher có chấp nhận lệnh không hay vừa trả `false` vì không đổi giá trị?
6. Đã rebuild theo quy trình phản chiếu của dự án sau khi thay header chưa?
7. Có một đường cleanup nào vừa tháo binding không?

Không giả định thêm `BlueprintCallable` cho handler sẽ thay được `UFUNCTION` đúng chữ ký. Handler trong bài có `UFUNCTION()` nhưng không cần mở cho Blueprint gọi như một lệnh.

### 8.5. Dừng một người nghe làm tất cả mất sự kiện

**Triệu chứng/hệ quả:** Sau khi A đóng, bộ đếm B cũng ngừng ở giá trị cũ dù nguồn vẫn chấp nhận lệnh. Đây là mất cập nhật cho chức năng còn hoạt động, không phải chỉ cleanup thừa vài dòng.

**Nguyên nhân thường thấy:** Listener gọi `Clear()` trên delegate dùng chung, hoặc một “manager cleanup” không phân biệt ownership.

**Cách sửa:** Native dùng handle của chính lần đăng ký; dynamic dùng đúng instance/hàm. Kiểm tra NB/DB vẫn tăng sau khi NA/DA dừng, không chỉ kiểm tra A đã im lặng.

### 8.6. Listener mới không có số liệu cho tới lần cập nhật sau

**Triệu chứng/hệ quả:** Nguồn đã ở 7 nhưng bảng vừa mở hiển thị mặc định 0 trong lúc không có lệnh mới; binding có thể hoàn toàn đúng mà dữ liệu khởi tạo vẫn sai.

**Nguyên nhân:** Sự kiện là lịch sử “vừa thay đổi”, không tự phát lại trạng thái hiện tại cho người đăng ký muộn.

**Cách sửa:** Đọc snapshot khi bắt đầu quan sát. Đừng ép nguồn phát lại một thay đổi giả cho tất cả listener chỉ để khởi tạo một màn hình mới.

### 8.7. So revision giữa hai nguồn rồi loại nhầm dữ liệu mới

**Triệu chứng/hệ quả:** Sau khi chuyển từ P revision 12 sang Q revision 0, callback Q đi vào nhưng `AcceptedChanges` không tăng cho tới khi Q vượt mốc 12; màn hình vì thế giữ dữ liệu lạc hậu.

**Nguyên nhân:** Revision của P được mang nguyên sang Q.

**Cách sửa:** Xác nhận nguồn trong payload, reset tiến trình so phiên bản bằng snapshot của Q. Nếu sau này nguồn có thể reset revision trong cùng instance, cần thêm generation/session ID vào hợp đồng; bài hiện không triển khai cơ chế đó.

### 8.8. Dùng lambda giữ this vì thấy cú pháp ngắn hơn

**Triệu chứng/hệ quả:** Lỗi truy cập bộ nhớ chỉ xuất hiện khi callback đến sau khi observer kết thúc, khó tái hiện ở ca chạy ngắn. Vấn đề là capture raw `this` không ràng buộc lifetime đối tượng theo cơ chế UObject.

Một lambda `[this]` được giữ lâu hơn vòng đời người nghe có thể lưu một con trỏ không còn dùng được. `AddLambda` không tự biến mọi capture thành weak UObject binding.

**Cách sửa:** Với phương thức của Actor, ví dụ ưu tiên `AddUObject`. Nếu thiết kế thật cần lambda, chọn cơ chế lifetime phù hợp, lưu handle và xác định ranh giới hủy. Đừng bọc con trỏ raw bằng một phép kiểm tra `!= nullptr` rồi coi đó là kiểm tra UObject còn hợp lệ.

### 8.9. Callback phát lệnh mới và tạo chuỗi đệ quy

**Biểu hiện/nguyên nhân:** Handler coi thông báo như lệnh cập nhật tiếp theo, tạo vòng phụ thuộc giữa các observer; nếu không có chính sách chống lồng, đường gọi có thể đệ quy và phát nhiều thay đổi không dự kiến. Trong mẫu có guard nên biểu hiện thay thế là lệnh lồng trả `false`, không phải cập nhật 6 bị trễ.

**Cách sửa:** Tôn trọng việc handler chỉ ghi nhận trạng thái đã commit, kiểm tra giá trị trả về; chuyển nhu cầu phối hợp sang bộ điều phối có hợp đồng thay vì tiếp tục gọi nguồn trong callback.

Trong mẫu, `bDispatching` làm lệnh lồng trả `false`. Không viết handler giả định rằng lệnh lồng luôn thành công.

Nếu muốn phản ứng dây chuyền, tách thành một bộ điều phối hoặc hàng đợi có giới hạn, kiểm soát vòng lặp và điểm xử lý. Không thêm `Delay` tùy tiện để che một vòng phụ thuộc mà chưa hiểu đường dữ liệu.

## 9. Bài thực hành

Làm phần này trước khi mở đáp án. Mỗi bài độc lập trừ khi đề nói rõ dùng tiếp cùng ca. Không cần tài nguyên ngoài mã và hợp đồng trong bài.

### Bài 1. Phân biệt số snapshot và số callback

Một observer mới có tất cả bộ đếm bằng 0. Nguồn P đang có 8 khách ở revision 3. Lần lượt:

1. Gọi `StartNative(P)` thành công.
2. Gọi lại `StartNative(P)` thành công.
3. P nhận lại giá trị 8.
4. P nhận giá trị 9 thành công.

Hãy cho số `SnapshotReads`, `CallbackEntries`, `AcceptedChanges`, số khách và revision đang hiển thị sau cùng. Giải thích vì sao có đọc snapshot nhưng không có callback tương ứng.

### Bài 2. Tìm lỗi ở bộ đôi nguồn/handle

Một observer đăng ký vào P và giữ handle H. Khi chọn Q, mã gán `ObservedSource = Q`, sau đó gọi `Q.NativeChanged().Remove(H)` rồi đăng ký vào Q.

Chỉ ra thông tin đã bị làm mất, hậu quả khi P phát tiếp và thứ tự sửa đúng. Không dùng `Clear` để giải bài.

### Bài 3. Dynamic với hai instance

DA và DB là hai instance cùng lớp. Cả hai dùng cùng hàm `HandleDynamicChanged` và cùng nghe P bằng `AddUniqueDynamic`.

DA thực hiện `RemoveDynamic(DA, Handler)`. Khi P đổi dữ liệu hợp lệ, DB có còn nhận không? Nếu một lập trình viên thay bằng `Clear()`, điều gì sai về ownership?

### Bài 4. Chuyển nguồn có revision thấp hơn

Observer đang nhìn P revision 12, giá trị 20. Q đang ở revision 0, giá trị 0. Observer chuyển sang Q thành công rồi Q nhận giá trị 2.

Hãy cho snapshot và revision sau khi chuyển; sau đó cho revision/giá trị khi Q cập nhật. Nêu lỗi của cách giữ nguyên mốc 12 khi chuyển nguồn.

### Bài 5. Thiết kế ca kiểm tra EndPlay

Viết các bước kiểm tra rằng hủy observer A không làm observer B mất sự kiện và không cần dereference A sau khi hủy. Phân biệt điều gì kiểm tra bằng log/breakpoint với điều gì kiểm tra bằng bộ đếm của B.

### Bài 6. Kiểm tra chính sách re-entry

Một dynamic handler cố gọi `Sender->TrySetVisitors(6)` ngay trong lúc đang xử lý thông báo đã chấp nhận giá trị 4.

Theo mã nguồn trong bài, lệnh lồng trả gì, nguồn giữ giá trị nào và có tự phát thêm một thông báo cho 6 sau đó không? Giải thích đây là chính sách của mẫu hay đặc tính tự động của tất cả delegate.

## 10. Tự đối chiếu lời giải

<details>
<summary>Bài 1: Snapshot không phải một lần phát</summary>

Hai lần bắt đầu quan sát thành công làm `SnapshotReads = 2`. Mỗi lần đều đọc giá trị 8/r3; lần thứ hai tháo binding native trước rồi gắn một binding mới.

P nhận lại 8 không đổi trạng thái, không tăng revision và không phát. P nhận 9 làm revision từ 3 lên 4 và gọi handler đúng một lần trong hợp đồng chuẩn.

Kết quả: `CallbackEntries = 1`, `AcceptedChanges = 1`, hiển thị 9/r4. Hai snapshot là hai truy vấn chủ động, không phải hai thông báo thay đổi.

</details>

<details>
<summary>Bài 2: Handle không thay thế tham chiếu tới nguồn</summary>

H thuộc đăng ký trên delegate của P. Gán Q trước đã làm mất dữ liệu cần để gọi `P.NativeChanged().Remove(H)`. Tháo H ở Q không tháo được đăng ký còn nằm ở P.

Khi P phát tiếp, handler cũ có thể vẫn được gọi nếu observer còn hợp lệ. Nếu handler có đối chiếu nguồn, dữ liệu có thể bị bỏ qua nhưng lỗi subscription và số lần đi vào handler vẫn còn.

Thứ tự sửa: giữ P và H; tháo H khỏi delegate của P; reset H; xóa phiên quan sát cũ; lưu Q; gắn handler vào Q và lưu handle mới; đọc snapshot Q. Không sử dụng handle P để thao tác đăng ký Q.

</details>

<details>
<summary>Bài 3: Cùng lớp không đồng nghĩa cùng người nghe</summary>

DB vẫn nhận vì binding của DA và DB khác instance. `RemoveDynamic` của DA không có quyền xóa binding DB chỉ vì cả hai dùng cùng phương thức lớp.

`Clear()` xóa phạm vi dùng chung rộng hơn phần DA sở hữu. Kết quả làm DB mất kết nối là lỗi cleanup, không phải lợi ích của dynamic multicast.

`AddUniqueDynamic` không gộp hai instance DA/DB thành một listener. Cụm “unique” phải được hiểu theo cặp binding, trên một delegate cụ thể.

</details>

<details>
<summary>Bài 4: Revision có phạm vi theo nguồn</summary>

Ngay khi chuyển thành công, observer đọc Q=0/r0, không tăng bộ đếm callback. Khi Q nhận 2, revision Q thành 1; observer hiển thị 2/r1 và tăng một callback, một accepted change.

Giữ mốc 12 của P sẽ làm bộ lọc `NewRevision <= DisplayedRevision` loại nhầm revision 1 của Q. Giá trị revision không có ý nghĩa so sánh độc lập với định danh nguồn hoặc phiên.

</details>

<details>
<summary>Bài 5: Không truy vấn đối tượng đã rời vòng đời</summary>

Bắt đầu một ca riêng với P và hai observer A/B hợp lệ. Gắn cả hai, cập nhật P một lần và xác nhận A/B đều nhận. Đặt log hoặc breakpoint vào `EndPlay` của A và đường `StopObserving`.

Gọi `Destroy` cho A bằng cách phù hợp với ca thử. Xác nhận đường EndPlay/cleanup đã đi qua, sau đó không gọi getter của A nữa. Cập nhật P một lần tiếp theo.

B còn hoạt động phải tăng thêm đúng một callback và một accepted change. A không được gây lỗi gọi vào đối tượng kết thúc; bằng chứng đường cleanup lấy từ log/breakpoint trước khi không còn dùng A, không lấy bằng dereference A sau hủy.

Ca này không chứng minh mọi kiểu teardown hoặc streaming đều đúng. Muốn hỗ trợ các ngữ cảnh đó, thử riêng ranh giới phiên của từng ngữ cảnh.

</details>

<details>
<summary>Bài 6: Không tự xếp lại lệnh bị từ chối</summary>

Lệnh lồng thấy `bDispatching == true` nên trả `false`. Nguồn giữ giá trị đã commit là 4 và revision của thay đổi đó.

Không có hàng đợi trong mẫu, nên sau khi lần phát kết thúc sẽ không tự có thông báo giá trị 6. Muốn xử lý 6, một thành phần phải gửi một lệnh mới sau đó theo thiết kế được chấp thuận.

Đây là chính sách bảo vệ của `TrySetVisitors` trong ví dụ. Delegate nói chung không tự thêm cờ chống re-entry, không tự hoãn mọi lệnh và không tự bảo đảm chuỗi phản ứng sẽ kết thúc.

</details>

## 11. Câu hỏi tự kiểm tra

Trả lời ngắn theo hợp đồng bài học, không cần mở Editor. Các câu này kiểm tra giới hạn của mô hình, không thay cho số liệu thực hành.

1. `FDelegateHandle::IsValid()` trả `true` có đủ chứng minh subscription native hiện vẫn tồn tại trên publisher không? Cần phân biệt trạng thái nào?
2. Một Actor còn hợp lệ về UObject nhưng đã ngừng vai trò hiển thị có tự thôi nhận thông báo nhờ `AddUObject` hoặc weak pointer không? Ai quyết định ranh giới này?
3. Vì sao không thiết kế native multicast thành cuộc bỏ phiếu đồng ý/từ chối trước khi commit trạng thái? Nên đặt quyết định ở đâu?
4. Đổi từ native sang dynamic có làm một callback nặng chạy trên thread khác không? Điều đó ảnh hưởng thế nào tới lệnh đang `Broadcast` trong mẫu?
5. Mã publisher gọi native trước dynamic. Điều đó có cho phép listener B dựa vào việc listener A đã cập nhật xong, hoặc suy ra thứ tự listener bên trong một kênh không?
6. Một phiên rig có dòng cuối thành công nhưng chưa thử streaming tái kích hoạt. Có thể kết luận `bEndingPlay`/`bRetiring` của cùng instance đã sẵn sàng cho phiên mới không? Vì sao?

<details>
<summary>Đáp án câu hỏi tự kiểm tra 1–6</summary>

1. **Không đủ.** Handle giữ định danh cục bộ của một đăng ký từng được tạo; nguồn có thể đã tháo đăng ký mà biến handle chưa được reset. Tài liệu `FDelegateHandle` yêu cầu đối chiếu với owning delegate để biết binding còn hiện hữu; không dùng `IsValid()` như phép kiểm tra toàn bộ đường kết nối.
2. **Không tự dừng theo vai trò.** Weak pointer không sở hữu nguồn, còn weak UObject binding không hiểu màn hình đã đóng hay đổi mục tiêu. Observer hoặc thành phần quản lý phiên phải gọi `StopObserving` tại ranh giới ngừng vai trò, rồi có thêm cleanup vòng đời phù hợp.
3. **Sai ranh giới quyết định.** Native multicast không tổng hợp giá trị trả về và không bảo đảm thứ tự listener. Quyết định chấp nhận phải nằm ở hàm lệnh hoặc bộ điều phối có hợp đồng trước commit; thông báo sau đó chỉ cho biết trạng thái đã đổi, không trao quyền phủ quyết ngầm cho giao diện.
4. **Không.** Trong mẫu, callback chạy trên đường gọi game thread đang phát; dynamic thêm cơ chế reflection chứ không tạo task. Handler nặng kéo dài thời gian lệnh phải chờ, nên muốn công việc nền phải thiết kế một cơ chế riêng, không chỉ thay loại delegate.
5. **Không được xây phụ thuộc như vậy.** Hai câu `Broadcast` có thứ tự do mã publisher viết, nhưng thứ tự bound functions trong từng multicast không được bảo đảm; hợp đồng mẫu cũng cấm lấy trình tự giữa hai kênh làm điều kiện đúng. Nếu thật sự cần A rồi B, bộ điều phối phải gọi một chuỗi có hợp đồng rõ thay vì dựa vào thứ tự đăng ký.
6. **Không thể kết luận.** Rig chỉ kiểm tra dừng/gắn/chuyển nguồn trong một ca hữu hạn. Các cờ kết thúc của mẫu được đặt cho một phiên kết thúc, không có đường tái kích hoạt reset chúng; streaming có thể giữ lại chính instance và biến cũ. Hỗ trợ phiên mới cần hợp đồng activation/deactivation, reset có chủ đích và ca kiểm tra riêng, không suy từ việc bộ nhớ vẫn tồn tại.

</details>

## 12. Checklist nghiệm thu khi mang mô hình sang dự án thật

- [ ] Xác định rõ đây là thông báo sau commit hay yêu cầu cần kết quả.
- [ ] Chọn native/dynamic theo người tiêu thụ thật, không chỉ theo độ ngắn cú pháp.
- [ ] Chữ ký dynamic và UFUNCTION khớp; generated header ở đúng vị trí.
- [ ] Mỗi native subscription có nơi lưu handle và đúng nguồn đi kèm.
- [ ] Dynamic cleanup dùng đúng instance/hàm; không xóa phần của listener khác.
- [ ] Đổi nguồn tháo nguồn cũ trước khi ghi đè tham chiếu.
- [ ] Bắt đầu nghe có snapshot nếu cần trạng thái hiện tại.
- [ ] Handler không phụ thuộc thứ tự listener.
- [ ] Có ranh giới bắt đầu/kết thúc phiên quan sát trước khi nói tới GC.
- [ ] Có đường cleanup vòng đời và đường dừng vai trò chủ động.
- [ ] Không dùng weak binding như lời hứa về thread safety hoặc hủy phiên tự động.
- [ ] Ca thử kiểm tra người đã dừng im lặng và người còn nghe vẫn hoạt động.
- [ ] Ghi trạng thái từng cổng E1–E8 bằng bằng chứng đúng phiên; chưa chạy giữ `NOT_RUN`, thiếu môi trường ghi `BLOCKED`, sai điều kiện ghi `FAIL`.
- [ ] Phân biệt kiểm tra dự kiến với build/PIE/package đã thật sự thực hiện.
- [ ] Khi thêm streaming, pooling, mạng hoặc tác vụ nền, xem lại giả định thay vì sao chép nguyên mẫu.

## Tài liệu tham khảo

Các trang khái niệm dưới đây chọn UE 5.6. Trang API có thể mở ở phiên bản mặc định khác của website; khi áp dụng, chọn lại phiên bản UE của dự án và đối chiếu header được trang API chỉ ra, không xem việc mở link là bằng chứng build tương thích.

- [Epic: Multicast Delegates, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/multicast-delegates-in-unreal-engine?application_version=5.6): khai báo, phát nhiều listener và giới hạn thứ tự.
- [Epic: Dynamic Delegates, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/dynamic-delegates-in-unreal-engine?application_version=5.6): nhóm delegate phản chiếu và macro bind/unbind.
- [Epic: FDelegateHandle](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Core/FDelegateHandle): ý nghĩa handle, `IsValid` và `Reset`.
- [Epic: AddUniqueDynamic API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Core/TDynamicMulticas-/__Internal_AddUniqueDynamic): ngữ nghĩa thêm binding duy nhất; sử dụng macro public, không gọi hàm internal.
- [Epic: Remove API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Core/TMulticastDelegateRegistration_v-/Remove?lang=en-US): tháo một đăng ký bằng handle.
- [Epic: Actor Lifecycle, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6): phân biệt EndPlay và giai đoạn thu hồi bộ nhớ.
- [Epic: Object Pointers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6): tham chiếu UObject có sở hữu và không sở hữu.

**Điểm chốt:** Delegate giải quyết việc nối các bên, không tự quản lý phiên quan sát cho chúng. Một thiết kế tốt biết chính xác ai đã đăng ký ở đâu, bắt đầu bằng trạng thái nào và tháo phần của ai khi nhu cầu kết thúc.
