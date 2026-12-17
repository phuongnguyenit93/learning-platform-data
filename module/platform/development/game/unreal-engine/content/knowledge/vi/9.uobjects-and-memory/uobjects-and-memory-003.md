# Cách garbage collector theo dõi khả năng truy cập đối tượng

> **Trọng tâm bài học:** Một đối tượng còn địa chỉ trong biến C++ chưa chắc còn được GC giữ lại. **Nguyên tắc cốt lõi:** Hãy tìm **đường tham chiếu mạnh mà engine nhận biết, bắt đầu từ một điểm giữ sống hợp lệ**, thay vì đếm số con trỏ hoặc chờ một số giây cố định.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Vẽ đồ thị từ root/đối tượng đang được giữ sống tới các `UObject` mà một thuộc tính phản chiếu tham chiếu tới.
2. Dự đoán đúng trường hợp chuỗi còn chủ giữ sống, chuỗi bị cắt cạnh và chu trình không còn đường từ root.
3. Phân biệt thuộc tính mạnh `UPROPERTY() TObjectPtr<T>`, con trỏ quan sát `TWeakObjectPtr<T>` và biến raw pointer tạm thời.
4. Thiết kế thử nghiệm có mốc GC rõ ràng, không suy luận thời điểm thu hồi theo đồng hồ hay bằng cách truy cập địa chỉ cũ.
5. Giải thích giới hạn của `Outer`, vòng đời Actor và việc ép GC trong một fixture cô lập.

Bài học thuộc chương **UObject và bộ nhớ**, trong ngữ cảnh phát triển trò chơi bằng Unreal Engine với Blueprint và C++. Ví dụ xuyên suốt là dữ liệu của một phòng triển lãm ảo: các thẻ trưng bày liên kết với nhau, còn bảng điều khiển chỉ quan sát thẻ đang chọn. Không có tải tài nguyên, mạng, Niagara hay logic chiến đấu trong ví dụ để tránh lẫn nguyên nhân giữ sống đối tượng.

**Mốc kỹ thuật của bài:** Unreal Engine **5.6**, dự án C++ Blank tên `ReachabilityLab`, cấu hình **Development Editor**, thực thi thử nghiệm trên game thread. Nội dung và mã dưới đây là fixture học tập được thiết kế để người học biên dịch, chạy và ghi nhận. **Không có tuyên bố rằng fixture đã được biên dịch hoặc chạy trong một phiên Unreal Engine thực tế.** Các bảng kết quả đều ghi rõ là dự đoán cần kiểm chứng.

## 1. Câu hỏi cần trả lời là “đi tới được từ đâu?”

Giả sử một bộ quản lý triển lãm giữ thẻ A. A liên kết tới B, B liên kết tới C. Nếu các cạnh này là tham chiếu mạnh mà GC biết và bộ quản lý còn được giữ sống, C vẫn có một đường nối về điểm bắt đầu, dù bộ quản lý không có field riêng trỏ trực tiếp tới C.

Mô hình giải thích của GC là:

- Xác định các điểm bắt đầu giữ sống.
- Đi theo những tham chiếu mà hệ thống theo dõi.
- Những đối tượng được tìm thấy là reachable, tức có thể truy cập theo đồ thị đó.
- Đối tượng không được tìm thấy có thể trở thành ứng viên thu gom, với các ràng buộc vòng đời và cơ chế của engine.

Đây là cách nhìn theo đồ thị tham chiếu, không phải cơ chế “cứ còn một con trỏ bất kỳ là sống”. Epic mô tả root set và việc lần theo tham chiếu trong [Unreal Object Handling, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-object-handling-in-unreal-engine?application_version=5.6).

### 1.1. Đồ thị có hướng và loại cạnh

Trong sơ đồ, cạnh liền biểu diễn đường giữ sống của từng ca. Cạnh nét đứt biểu diễn quan sát, quan hệ không tạo quyền giữ, hoặc một lối vào đã bị xóa; **không được cộng cạnh nét đứt vào đường giữ sống**. Cụm chu trình minh họa một ca khác với chuỗi A–B–C, không phải các node được thêm vào cùng lượt dựng chuỗi.

```mermaid
flowchart TD
    Root["Root set của fixture"] --> Holder["Holder được giữ sống"]
    Holder -->|"Entry: UPROPERTY TObjectPtr"| A["Thẻ A"]
    A -->|"Next: UPROPERTY TObjectPtr"| B["Thẻ B"]
    B -->|"Next: UPROPERTY TObjectPtr"| C["Thẻ C"]
    Panel["Bảng quan sát"] -.->|"Weak C"| C
    Holder -.->|"Ca chu trình: Entry đã xóa, không giữ"| CycleA["Thẻ X"]
    CycleA -->|"Next mạnh"| CycleB["Thẻ Y"]
    CycleB -->|"Next mạnh"| CycleA
    OuterOnly["Thẻ chỉ có Outer = Holder"]
    Holder -.->|"Không tự suy ra cạnh giữ con"| OuterOnly
    RawTemp["Biến raw pointer tạm"] -.->|"Không là đường giữ sống"| B
```

Các quan hệ `Outer` không được vẽ như một cạnh sở hữu mạnh từ cha tới mọi con. Sơ đồ cố ý chỉ thể hiện các field giữ sống mà thiết kế này khai báo. Nó cũng không phải bản sao toàn bộ đồ thị nội bộ của engine.

### 1.2. Một thuật toán giấy để dự đoán

Với bài tập nhỏ, ta có thể dùng phép duyệt sau:

```text
Đầu vào:
    R: tập điểm bắt đầu được giữ sống
    E: tập cạnh mạnh có hướng mà mô hình đang xét công nhận

Seen = tập rỗng
Work = các phần tử của R

Trong khi Work không rỗng:
    Lấy một đối tượng x khỏi Work
    Nếu x chưa có trong Seen:
        Thêm x vào Seen
        Thêm các đích của cạnh mạnh đi ra từ x vào Work

Kết luận trong mô hình:
    Có trong Seen: reachable
    Không có trong Seen: chưa chứng minh được đường giữ sống
```

Đây là **mô hình suy luận do bài học xây dựng**, không phải mã triển khai GC của Unreal. Nó bỏ qua cluster, trạng thái đang hủy, tải bất đồng bộ và những tham chiếu đặc biệt của engine. Khi áp dụng vào mã thật, phải xác định thêm các điều kiện đó.

### 1.3. Vì sao một chu trình chưa đủ?

Với X → Y → X, mỗi đối tượng nhận được một cạnh mạnh từ đối tượng còn lại. Tuy nhiên, nếu không có đường bắt đầu từ root tới X hoặc Y, thuật toán giấy không bao giờ tới chu trình này.

Vì vậy cần phân biệt:

- “Có cạnh trỏ vào X” là tính chất cục bộ.
- “Có đường từ một điểm giữ sống tới X” là tính chất của toàn đồ thị.

Một chu trình gồm các field phản chiếu thông thường không tự biến thành root. Cũng không nên suy rộng sang mọi loại smart pointer: `TStrongObjectPtr` có cách giữ tham chiếu riêng, không phải loại cạnh mà fixture bên dưới đang dùng.

## 2. Đọc đúng ý nghĩa của field và biến C++

### 2.1. Ba vai trò khác nhau

| Vai trò trong thiết kế | Biểu diễn trong fixture | Ý nghĩa |
| --- | --- | --- |
| Chủ quản lý giữ thẻ đầu chuỗi | `UPROPERTY(Transient) TObjectPtr<UGalleryGCNode> Entry` | Đường tham chiếu mạnh từ một holder đang sống |
| Thẻ giữ thẻ tiếp theo | `UPROPERTY(Transient) TObjectPtr<UGalleryGCNode> Next` | Mở rộng đồ thị reachable theo chiều liên kết |
| Bảng kiểm tra chỉ quan sát | `TWeakObjectPtr<UGalleryGCNode>` | Không kéo dài vòng đời của thẻ |
| Biến tạm để nối các cạnh | `UGalleryGCNode* A` | Dùng trong đoạn đồng bộ ngắn, không là cam kết giữ sống qua GC |
| Một field `TObjectPtr` không được GC biết | Không dùng làm chủ giữ sống ở đây | Bọc con trỏ chưa đủ nếu đường theo dõi không được khai báo đúng |

Trong đường phản chiếu thông thường, `TObjectPtr` cần được khai báo với `UPROPERTY` để GC theo dõi đúng. Weak pointer không giữ đối tượng sống và phải kiểm tra `Get()` hoặc `IsValid()` trước khi sử dụng. Xem [Object Pointers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6).

Field `Next` chỉ có tác dụng khi **đối tượng chứa field đó cũng reachable**. Viết `UPROPERTY` trên một đảo đối tượng không có đường về root không làm cả đảo sống mãi.

### 2.2. `Transient` không có nghĩa là GC bỏ qua

Trong fixture, `Transient` được dùng vì dữ liệu chỉ phục vụ phiên thử nghiệm, không cần lưu thành tài sản dự án. Không được đọc nó thành “tham chiếu yếu” hoặc “không tham gia GC”. Hai quyết định khác nhau là:

1. Giá trị có được lưu theo cơ chế serialization tương ứng hay không.
2. Tham chiếu có giữ đối tượng đích trong đồ thị GC hay không.

Ví dụ `UPROPERTY(Transient) TObjectPtr<UGalleryGCNode>` vẫn là field giữ tham chiếu mạnh trong mô hình này.

### 2.3. Container không phải lối tắt bỏ khai báo

Nếu thay một thẻ đầu bằng nhiều thẻ:

```cpp
UPROPERTY(Transient)
TArray<TObjectPtr<UGalleryGCNode>> ActiveCards;
```

Ta vẫn cần một chủ chứa container được theo dõi. Một `TArray` C++ nằm trong cấu trúc native hoàn toàn không được khai báo cho GC không đột nhiên trở thành root chỉ vì có tên `TArray`.

Cách tự kiểm tra khi review: chỉ vào điểm bắt đầu, rồi đi qua **từng đoạn** của đường giữ sống. Nếu có một đoạn chỉ dựa vào giả định “biến này chắc còn ở đâu đó”, thiết kế chưa nêu rõ hợp đồng vòng đời.

### 2.4. Không thay UObject GC bằng shared ownership native

Không dùng `MakeShared<UGalleryGCNode>()`, `TUniquePtr<UGalleryGCNode>` hoặc `delete` để quản lý lớp mẫu này. Thư viện smart pointer native như `TSharedPtr` có miền sử dụng khác với hệ thống `UObject`. Epic nêu ranh giới đó trong [Unreal Smart Pointer Library, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/smart-pointers-in-unreal-engine?application_version=5.6).

Còn các kiểu giá trị thuần C++, chẳng hạn cấu hình số đo không kế thừa `UObject`, vẫn có thể dùng RAII hoặc cơ chế native phù hợp. Đừng biến mọi cấu trúc dữ liệu của trò chơi thành `UObject` chỉ để có cùng một kiểu quản lý.

## 3. Bỏ cạnh là thay đổi điều kiện sống, không phải lệnh hủy tức thì

Hãy tách các mốc:

| Mốc | Việc xảy ra trong ví dụ | Điều chưa được khẳng định |
| --- | --- | --- |
| T0 | `B.Next = nullptr` | Chưa khẳng định C đã được thu hồi |
| T1 | Chương trình đi tiếp, chưa xác nhận GC | Weak C có thể vẫn còn hợp lệ |
| T2 | Thực hiện mốc GC của fixture | Đối chiếu weak C với dự đoán của đồ thị |
| T3 | Gameplay hoặc bài thử đọc observer | Nếu `Get()` trả null thì xử lý nhánh không còn đối tượng |

Không viết assertion “sau 0,5 giây chắc chắn đã mất”. Đồng hồ chỉ đo thời gian, không chứng minh đã xảy ra một lượt thu gom đáp ứng điều kiện của bài thử. Cũng không đọc lại `C->Label` qua địa chỉ raw cũ để xem “nó còn không”; đó không phải phép kiểm tra vòng đời an toàn.

Ở UE 5.6 còn có incremental reachability analysis, được Epic mô tả là tính năng experimental, có write barrier dựa trên `TObjectPtr` và có giới hạn luồng. Vì vậy bài học không bật hoặc chỉnh cấu hình này, không hướng dẫn suy ra lịch GC từ số frame, cũng không xem fixture đơn luồng là kiểm chứng cho mã chạy nền. Xem [Incremental Garbage Collection, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/incremental-garbage-collection-in-unreal-engine?application_version=5.6).

### 3.1. Hai câu hỏi phải ghi riêng trong biên bản

- **Câu hỏi đồ thị:** Hiện tại có đường mạnh nào từ điểm giữ sống tới C không?
- **Câu hỏi quan sát:** Sau mốc GC đã chọn, observer có còn trả về một đối tượng hợp lệ không?

Nếu hai câu trả lời có vẻ mâu thuẫn, trước tiên kiểm tra có cạnh bị bỏ sót, trạng thái vòng đời đặc biệt hoặc thiết lập bài thử không đúng. Không sửa kết luận bằng cách tăng thời gian `Sleep` rồi gọi đó là giải pháp.

## 4. Hai ranh giới quan trọng: Outer và Actor

### 4.1. Outer không thay cho field giữ sống chủ động

`NewObject<T>(Outer)` đặt ngữ cảnh Outer khi tạo đối tượng. Điều đó không phải lời hứa tổng quát “Outer luôn giữ mạnh mọi UObject có Outer là nó”. Bài thử có một ca **Outer-only**: tạo một node với Outer là holder đang rooted, nhưng không đưa node vào `Entry`, `Spare` hay field giữ sống nào khác.

Kỳ vọng cho lớp UObject thường, không thêm cluster hoặc cơ chế giữ riêng của fixture này: node Outer-only không được giữ chỉ nhờ giả định cha-con. Nếu nghiệp vụ yêu cầu node sống cùng chủ quản lý, thiết kế phải khai báo một đường giữ sống thích hợp, thay vì dựa vào cái tên Outer.

Các quan hệ như Actor Owner, attachment, Outer và field `UPROPERTY` cũng không được coi là những từ đồng nghĩa. Mỗi quan hệ phục vụ một cơ chế; hãy nêu cụ thể cơ chế đang cần. Tham khảo vai trò tham số tạo đối tượng tại [UObject Instance Creation, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-objects-in-unreal-engine?application_version=5.6).

### 4.2. Reachable không phải “Actor vẫn sẵn sàng gameplay”

Fixture dùng `UObject` thường, không spawn Actor. Khi thay thẻ thành Actor trong trò chơi thật, phải tính tới `Destroy()`, `EndPlay()`, chuyển level và giai đoạn thu hồi bộ nhớ. Một field giữ tham chiếu không phải quyền phủ quyết việc Actor bị yêu cầu hủy.

Ví dụ một bảng chỉ dẫn có weak reference tới Actor trưng bày: bảng phải ngừng hành vi tương tác theo vòng đời gameplay thích hợp, không đợi đến khi quan sát thấy bộ nhớ được giải phóng. `EndPlay` và các bước GC không có cùng mục đích. Epic trình bày các đường kết thúc này trong [Actor Lifecycle, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6).

Không kiểm tra Actor bằng cách so sánh một raw pointer với `nullptr` rồi suy ra nó chưa bắt đầu teardown. Với tham chiếu quan sát, hãy lấy đối tượng qua weak pointer, và vẫn kiểm tra điều kiện nghiệp vụ như “đang hoạt động trong phiên hiện tại”.

## 5. Sản phẩm mẫu: fixture chứng minh đường giữ sống

### 5.1. Đặc tả đầu ra

Sản phẩm là một dự án C++ thử nghiệm nhỏ tên **ReachabilityLab**, có một Automation Test:

```text
LearningPlatform.UObject.Reachability.GraphContract
```

Bài thử dựng dữ liệu mới cho mỗi ca, tạo một holder được đưa vào root set trong phạm vi hẹp, rồi kiểm chứng các hợp đồng:

1. A → B → C còn sống khi holder giữ A.
2. C mất đường giữ sống sau khi cắt B → C và không có đường khác.
3. C vẫn được giữ khi holder còn field `Spare` trỏ tới C.
4. X ↔ Y có thể được thu gom sau khi holder bỏ lối vào chu trình.
5. Một weak observer độc lập không giữ node.
6. Outer-only không được dùng làm hợp đồng giữ node.
7. Kết thúc phạm vi bài thử phải bỏ root của holder.

Tất cả node được tạo ở runtime cho thử nghiệm. Không mở Details của node, không gắn chúng vào asset, không lưu vào biến Blueprint hay singleton khác. Nếu bổ sung một tham chiếu giữ sống ngoài đặc tả, phải sửa đồ thị dự đoán tương ứng.

### 5.2. Môi trường và giới hạn chạy

- Dùng bản Unreal Engine **5.6** và một **dự án Blank C++ mới** tên `ReachabilityLab`.
- Không chép bài thử vào phiên làm việc đang stream level, tải asset bất đồng bộ hoặc chứa công việc chưa lưu.
- Chỉ chạy một bài thử này trong Editor rảnh, trên game thread. Không chạy từ Tick, constructor, callback hủy đối tượng hoặc worker thread.
- Không bật thêm experimental GC settings cho lần đầu kiểm chứng.
- Không cần map có Actor, Blueprint, asset trưng bày hoặc plugin ngoài.
- Đóng Editor rồi build bằng IDE khi thêm lớp phản chiếu mới; không dựa vào Live Coding để xác minh thay đổi layout của UCLASS.
- Ghi lại bản engine, cấu hình build và kết quả thật. Việc đọc được mã trong tài liệu không tương đương build thành công.

Fixture chủ động gọi GC đồng bộ để tạo **mốc quan sát**. Đây không phải hướng dẫn tối ưu FPS. Hàm có phạm vi toàn tiến trình, không chỉ thu gom vài node của bài học; không đưa nguyên cơ chế này vào gameplay sản phẩm.

### 5.3. Cấu trúc file

Dự án Blank do Editor tạo đã có `.uproject` và các target. Giữ các target do công cụ sinh. Dưới đây là nội dung đầy đủ của những file module dùng cho mẫu, với tên module thống nhất là `ReachabilityLab`.

```text
Source/
  ReachabilityLab/
    ReachabilityLab.Build.cs
    ReachabilityLab.h
    ReachabilityLab.cpp
    Public/
      GalleryGCFixture.h
    Private/
      Tests/
        GalleryGCReachabilityTest.cpp
```

Nếu dùng một dự án khác, phải đổi tên module, tên lớp Build.cs, macro export và primary module đồng bộ. Không thêm một primary module thứ hai vào dự án đang có sẵn.

### 5.4. File `ReachabilityLab.Build.cs`

```csharp
using UnrealBuildTool;

public class ReachabilityLab : ModuleRules
{
    public ReachabilityLab(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

        PublicDependencyModuleNames.AddRange(
            new string[]
            {
                "Core",
                "CoreUObject",
                "Engine"
            }
        );
    }
}
```

### 5.5. File `ReachabilityLab.h`

```cpp
#pragma once

#include "CoreMinimal.h"
```

### 5.6. File `ReachabilityLab.cpp`

```cpp
#include "ReachabilityLab.h"
#include "Modules/ModuleManager.h"

IMPLEMENT_PRIMARY_GAME_MODULE(
    FDefaultGameModuleImpl,
    ReachabilityLab,
    "ReachabilityLab"
);
```

### 5.7. File `Public/GalleryGCFixture.h`

Hai lớp chỉ biểu diễn dữ liệu của đồ thị. Không có tick, tải tài nguyên hay kết nối với level.

```cpp
#pragma once

#include "CoreMinimal.h"
#include "UObject/Object.h"
#include "UObject/ObjectPtr.h"
#include "GalleryGCFixture.generated.h"

UCLASS()
class REACHABILITYLAB_API UGalleryGCNode final : public UObject
{
    GENERATED_BODY()

public:
    void SetLabel(const FName InLabel)
    {
        Label = InLabel;
    }

    FName GetLabel() const
    {
        return Label;
    }

    void SetNext(UGalleryGCNode* InNext)
    {
        Next = InNext;
    }

    UGalleryGCNode* GetNext() const
    {
        return Next.Get();
    }

private:
    UPROPERTY(Transient)
    FName Label = NAME_None;

    UPROPERTY(Transient)
    TObjectPtr<UGalleryGCNode> Next = nullptr;
};

UCLASS()
class REACHABILITYLAB_API UGalleryGCHolder final : public UObject
{
    GENERATED_BODY()

public:
    void SetEntry(UGalleryGCNode* InEntry)
    {
        Entry = InEntry;
    }

    UGalleryGCNode* GetEntry() const
    {
        return Entry.Get();
    }

    void SetSpare(UGalleryGCNode* InSpare)
    {
        Spare = InSpare;
    }

    void ClearSlots()
    {
        Entry = nullptr;
        Spare = nullptr;
    }

private:
    UPROPERTY(Transient)
    TObjectPtr<UGalleryGCNode> Entry = nullptr;

    UPROPERTY(Transient)
    TObjectPtr<UGalleryGCNode> Spare = nullptr;
};
```

`GalleryGCFixture.generated.h` phải là include cuối cùng trong header này. Hai field ở holder tạo ra hai đường giữ sống độc lập. Trong khi đó, các observer của bài thử nằm trong lớp native của Automation Framework và đều là weak pointer.

### 5.8. File `Private/Tests/GalleryGCReachabilityTest.cpp`

```cpp
#include "GalleryGCFixture.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Misc/AutomationTest.h"
#include "UObject/Package.h"
#include "UObject/UObjectGlobals.h"
#include "UObject/WeakObjectPtrTemplates.h"

namespace GalleryReachabilityLab
{
    // Root thu cong chi de co diem bat dau ro rang trong fixture.
    // Pham vi RAII dam bao bo root ke ca khi RunTest return som.
    class FScopedFixtureRoot final
    {
    public:
        explicit FScopedFixtureRoot(UGalleryGCHolder* InHolder)
            : Holder(InHolder)
        {
            check(Holder != nullptr);
            Holder->AddToRoot();
        }

        ~FScopedFixtureRoot()
        {
            Holder->RemoveFromRoot();
        }

        FScopedFixtureRoot(const FScopedFixtureRoot&) = delete;
        FScopedFixtureRoot& operator=(const FScopedFixtureRoot&) = delete;

    private:
        UGalleryGCHolder* Holder = nullptr;
    };

    struct FNodeObservers
    {
        TWeakObjectPtr<UGalleryGCNode> A;
        TWeakObjectPtr<UGalleryGCNode> B;
        TWeakObjectPtr<UGalleryGCNode> C;
    };

    FNodeObservers MakeChain(UGalleryGCHolder* Holder)
    {
        UGalleryGCNode* A =
            NewObject<UGalleryGCNode>(GetTransientPackage());
        A->SetLabel(FName(TEXT("Card_A")));
        Holder->SetEntry(A);

        UGalleryGCNode* B =
            NewObject<UGalleryGCNode>(GetTransientPackage());
        B->SetLabel(FName(TEXT("Card_B")));
        A->SetNext(B);

        UGalleryGCNode* C =
            NewObject<UGalleryGCNode>(GetTransientPackage());
        C->SetLabel(FName(TEXT("Card_C")));
        B->SetNext(C);

        FNodeObservers Result;
        Result.A = A;
        Result.B = B;
        Result.C = C;
        return Result;
    }

    FNodeObservers MakeCycle(UGalleryGCHolder* Holder)
    {
        UGalleryGCNode* A =
            NewObject<UGalleryGCNode>(GetTransientPackage());
        A->SetLabel(FName(TEXT("Cycle_X")));
        Holder->SetEntry(A);

        UGalleryGCNode* B =
            NewObject<UGalleryGCNode>(GetTransientPackage());
        B->SetLabel(FName(TEXT("Cycle_Y")));

        A->SetNext(B);
        B->SetNext(A);

        FNodeObservers Result;
        Result.A = A;
        Result.B = B;
        return Result;
    }

    TWeakObjectPtr<UGalleryGCNode> MakeWeakOnlyNode()
    {
        UGalleryGCNode* Node =
            NewObject<UGalleryGCNode>(GetTransientPackage());
        Node->SetLabel(FName(TEXT("Weak_Only")));
        return TWeakObjectPtr<UGalleryGCNode>(Node);
    }

    TWeakObjectPtr<UGalleryGCNode> MakeOuterOnlyNode(
        UGalleryGCHolder* Holder)
    {
        UGalleryGCNode* Node = NewObject<UGalleryGCNode>(Holder);
        Node->SetLabel(FName(TEXT("Outer_Only")));
        return TWeakObjectPtr<UGalleryGCNode>(Node);
    }

    void CollectForFixture()
    {
        check(IsInGameThread());

        // Moc GC dong bo cho du an thu nghiem co lap.
        // Khong goi helper nay tu gameplay san pham.
        CollectGarbage(RF_NoFlags, true);
    }
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FGalleryGCReachabilityTest,
    "LearningPlatform.UObject.Reachability.GraphContract",
    EAutomationTestFlags::EditorContext |
    EAutomationTestFlags::EngineFilter
)

bool FGalleryGCReachabilityTest::RunTest(const FString& Parameters)
{
    using namespace GalleryReachabilityLab;
    (void)Parameters;

    if (!IsInGameThread())
    {
        AddError(TEXT("Fixture must run on the game thread."));
        return false;
    }

    TWeakObjectPtr<UGalleryGCHolder> HolderObserver;

    {
        UGalleryGCHolder* Holder =
            NewObject<UGalleryGCHolder>(GetTransientPackage());
        FScopedFixtureRoot RootScope(Holder);
        HolderObserver = Holder;

        // Ca 1: chuoi con duong tu root.
        const FNodeObservers Chain = MakeChain(Holder);
        CollectForFixture();

        TestTrue(TEXT("Chain: A survives"), Chain.A.IsValid());
        TestTrue(TEXT("Chain: B survives"), Chain.B.IsValid());
        TestTrue(TEXT("Chain: C survives"), Chain.C.IsValid());

        // Chi lay raw pointer tam thoi trong doan dong bo nay.
        if (UGalleryGCNode* B = Chain.B.Get())
        {
            B->SetNext(nullptr);
        }
        else
        {
            AddError(TEXT("Setup failed: chain B is unavailable."));
            return false;
        }

        AddInfo(TEXT(
            "B.Next was cleared. No pre-GC invalidation assertion."
        ));

        CollectForFixture();

        TestTrue(TEXT("Cut: A is still retained"), Chain.A.IsValid());
        TestTrue(TEXT("Cut: B is still retained"), Chain.B.IsValid());
        TestFalse(TEXT("Cut: C has no retaining path"), Chain.C.IsValid());

        Holder->ClearSlots();
        CollectForFixture();

        TestFalse(TEXT("Release: A is collected"), Chain.A.IsValid());
        TestFalse(TEXT("Release: B is collected"), Chain.B.IsValid());

        // Ca 2: cat mot canh nhung con duong Spare.
        const FNodeObservers Alternate = MakeChain(Holder);

        if (UGalleryGCNode* C = Alternate.C.Get())
        {
            Holder->SetSpare(C);
        }
        else
        {
            AddError(TEXT("Setup failed: alternate C is unavailable."));
            return false;
        }

        if (UGalleryGCNode* B = Alternate.B.Get())
        {
            B->SetNext(nullptr);
        }
        else
        {
            AddError(TEXT("Setup failed: alternate B is unavailable."));
            return false;
        }

        CollectForFixture();

        TestTrue(
            TEXT("Spare: C survives through another strong slot"),
            Alternate.C.IsValid()
        );

        Holder->SetSpare(nullptr);
        CollectForFixture();

        TestFalse(
            TEXT("Spare cleared: C is collected"),
            Alternate.C.IsValid()
        );

        Holder->ClearSlots();
        CollectForFixture();

        TestFalse(TEXT("Alternate: A released"), Alternate.A.IsValid());
        TestFalse(TEXT("Alternate: B released"), Alternate.B.IsValid());

        // Ca 3: chu trinh ton tai nhung khong tu lam root.
        const FNodeObservers Cycle = MakeCycle(Holder);
        CollectForFixture();

        TestTrue(TEXT("Cycle reachable: X survives"), Cycle.A.IsValid());
        TestTrue(TEXT("Cycle reachable: Y survives"), Cycle.B.IsValid());

        Holder->ClearSlots();
        CollectForFixture();

        TestFalse(TEXT("Cycle isolated: X collected"), Cycle.A.IsValid());
        TestFalse(TEXT("Cycle isolated: Y collected"), Cycle.B.IsValid());

        // Ca 4: observer yeu khong phai chu giu song.
        const TWeakObjectPtr<UGalleryGCNode> WeakOnly =
            MakeWeakOnlyNode();

        CollectForFixture();

        TestFalse(
            TEXT("Weak-only observer does not retain node"),
            WeakOnly.IsValid()
        );

        // Ca 5: Outer khong thay the field giu node cua holder.
        const TWeakObjectPtr<UGalleryGCNode> OuterOnly =
            MakeOuterOnlyNode(Holder);

        CollectForFixture();

        TestTrue(
            TEXT("Outer-only case: holder remains alive"),
            HolderObserver.IsValid()
        );

        TestFalse(
            TEXT("Outer-only node has no retaining slot"),
            OuterOnly.IsValid()
        );

        Holder->ClearSlots();
        AddInfo(TEXT("Leaving scope: fixture root will be removed."));
    }

    // Khong giu raw Holder ra ngoai pham vi RootScope.
    CollectForFixture();

    TestFalse(
        TEXT("Holder is collectable after root removal"),
        HolderObserver.IsValid()
    );

    return true;
}

#endif
```

### 5.9. Vì sao fixture được tổ chức như vậy?

**Holder có root được giới hạn phạm vi.** Automation Test không phải một UObject có field phản chiếu. Ta tạo một điểm bắt đầu giữ sống rõ ràng thay vì mong rằng biến local tự được quét. `FScopedFixtureRoot` là lớp C++ native dùng RAII cho việc cân bằng `AddToRoot()` và `RemoveFromRoot()`; nó không tự `delete` holder.

**Các hàm dựng chỉ trả observer yếu.** Sau khi hàm kết thúc, người đọc không thể nhầm các biến local A/B/C là chủ giữ sống lâu dài. Những cạnh cần giữ nằm trong các field đã thấy trong header.

**Đường thay thế được kiểm tra riêng.** Ca `Spare` chứng minh một lần gán null chưa đủ kết luận đối tượng sẽ bị thu gom. Phải tìm mọi đường mạnh, không chỉ cạnh mình vừa sửa.

**Không đọc raw pointer sau GC.** Mỗi lần cần thao tác thẻ, bài thử gọi `Get()` trên observer rồi dùng con trỏ trong đoạn đồng bộ ngắn. Khi chỉ cần nhận biết còn hay mất, bài thử dùng `IsValid()`.

**Root không được dùng làm giải pháp sản phẩm mặc định.** Nó chỉ giúp fixture có điều kiện đầu vào xác định. Nếu thêm root cho mọi thẻ để các test hết lỗi, người học đã thay đổi hợp đồng, không sửa nguyên nhân.

**Tất cả GC đều ở mốc cố định của bài thử.** Không có timer, vòng chờ, Sleep hoặc assertion dựa trên tốc độ máy. Hàm `CollectGarbage` có tham số cờ giữ và lựa chọn full purge; tham khảo [API CollectGarbage của Epic](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/CollectGarbage?lang=en-US). Mẫu dùng `RF_NoFlags` trong **dự án thử nghiệm trống**, không đưa ra lựa chọn cờ dùng chung cho mọi công cụ Editor.

### 5.10. Cách build và chạy để tạo bằng chứng thật

1. Tạo đúng dự án Blank C++ và tên module đã nêu.
2. Thêm hoặc thay các file mẫu tương ứng; không tạo bản sao primary module.
3. Đóng Unreal Editor.
4. Build target Editor ở cấu hình Development bằng IDE/toolchain được UE 5.6 hỗ trợ.
5. Mở lại Editor, bảo đảm không đang PIE và không đang thực hiện công việc tải hoặc biên dịch khác.
6. Mở cửa sổ Automation/Session Frontend của bản Editor đang dùng, tìm tên `LearningPlatform.UObject.Reachability.GraphContract` và chạy riêng bài thử.
7. Có thể dùng console Editor để yêu cầu Automation Framework chạy tên test:

```text
Automation RunTests LearningPlatform.UObject.Reachability.GraphContract
```

8. Đọc **kết quả của framework và từng assertion**, không chỉ dòng `return true`.
9. Ghi lại bản engine cụ thể, build configuration, số lần chạy, kết quả từng ca và lỗi nếu có.
10. Chạy lại cùng test sau khi phiên trước kết thúc để kiểm tra trạng thái root/tham chiếu không bị tích lũy bởi chính fixture.

Cơ sở về simple automation test và macro khai báo có trong [Write C++ Tests của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/write-cplusplus-tests-in-unreal-engine?application_version=5.6). Bài học không dùng framework này để suy ra khả năng chạy ở Shipping hoặc trên một nền tảng đóng gói chưa kiểm chứng.

### 5.11. Nhánh dừng và hồ sơ nghiệm thu của ca mẫu

Ca mẫu có cả nhánh thành công lẫn nhánh không được phép diễn giải tiếp. Chúng cần được ghi nhận trước khi xem các assertion là bằng chứng:

- **Sai môi trường:** Nếu không phải dự án Blank riêng, đang PIE, có tải nền hoặc có công việc chưa lưu, không gọi helper GC. Quay về điều kiện ở mục 5.2; không thay cờ thu gom để cố chạy trong một phiên sản phẩm.
- **Sai luồng:** `RunTest` kiểm tra game thread trước khi tạo holder. Nhánh này gọi `AddError` và trả `false`; không dựng fixture rồi chuyển UObject sang một worker thread để tiếp tục.
- **Không resolve được node cần sửa:** Các nhánh lấy B hoặc C bằng weak pointer đã có `else` ghi lỗi setup và `return false`. Khi rời scope theo đường C++ bình thường, `RootScope` vẫn gỡ root. Tuy nhiên, mốc GC cuối hàm bị bỏ qua khi trả sớm, nên không được báo rằng holder đã được thu gom trong lượt thất bại ấy.
- **Assertion lệch oracle:** Giữ kết quả FAIL cùng mốc cụ thể. Các lời gọi `TestTrue`/`TestFalse` ghi nhận vào Automation Framework; `return true` cuối hàm không xóa những lỗi assertion đã ghi. Không sửa kỳ vọng, thêm root hoặc chèn thêm lượt GC chỉ để bảng chuyển xanh.
- **Process bị dừng bất thường:** RAII giúp cân bằng root khi scope được thoát theo đường C++ bình thường, không là cam kết chạy destructor sau crash, lỗi fatal hoặc việc kết thúc cưỡng bức tiến trình. Nếu phiên đã lỗi nặng, không suy ra trạng thái root từ một dòng log trước đó.

Hồ sơ đầu-cuối gồm năm tệp module ở mục 5.3, tên test duy nhất, oracle mục 6 và bản ghi của lần chạy. Bảng sau là **phiếu chưa chạy**, không phải kết quả quan sát sẵn:

| Cổng | Đầu vào hoặc điều kiện phải đối chiếu | Tiêu chí kỳ vọng | Bằng chứng hiện có |
| --- | --- | --- | --- |
| Chuẩn bị | UE 5.6, Blank `ReachabilityLab`, Development Editor, không thay GC settings | Tên module/macro/target thống nhất; không dùng phiên sản phẩm | NOT RUN |
| Build và đăng ký test | Năm tệp đúng đường dẫn, UHT xử lý header mới | Build không lỗi; Automation tìm được đúng tên GraphContract | NOT RUN |
| Giữ sống đúng | Holder rooted và Entry nối chuỗi; một ca riêng có chu trình reachable | Những node được nêu trong oracle vẫn hợp lệ sau mốc tương ứng | NOT RUN |
| Bỏ và thay cạnh | Cắt Next; giữ rồi xóa Spare trong ca mới | Kết quả phân biệt rõ mất đường cuối với còn đường thay thế | NOT RUN |
| Không có chủ giữ | Weak-only; Outer-only với holder vẫn rooted | Node không được cứu bởi observer hoặc suy luận Outer giữ mọi con | NOT RUN |
| Kết thúc scope | Thoát đường thành công, gỡ root rồi qua mốc GC cuối | Holder observer không hợp lệ theo đúng giả định fixture | NOT RUN |
| Lặp lại và chẩn đoán | Kết thúc lượt trước rồi chạy lại test, ghi lỗi đầu tiên nếu có | Không dùng dữ liệu phiên cũ; phân biệt setup lỗi với oracle lệch | NOT RUN |

Khi thực hành, ghi engine patch/build đầy đủ, cấu hình target, có thay mã hay không, kết quả từng assertion và log lỗi đầu tiên. Nếu build chưa đạt, các cổng runtime vẫn là NOT RUN. Nếu setup bị từ chối giữa chừng, đánh dấu các cổng sau là chưa thực hiện; không điền kết quả suy đoán thay cho quan sát. Một lần chạy thành công cũng không chứng minh chính sách GC phù hợp về hiệu năng cho toàn trò chơi.

## 6. Dự đoán từng ca và cách đọc kết quả

**Bảng này là oracle thiết kế, không phải log đã đo.** Tất cả hàng đều giả định không có nơi khác giữ node, không tự thêm root/strong handle và không sửa fixture.

| Mốc trong fixture | Đường giữ sống còn lại | Dự đoán sau GC của mốc đó |
| --- | --- | --- |
| Dựng chuỗi A → B → C | Root → Holder.Entry → A → B → C | A, B, C hợp lệ |
| Cắt B.Next | Root → Holder.Entry → A → B | A, B hợp lệ; C không hợp lệ |
| Xóa Entry sau ca chuỗi | Chỉ còn root của Holder | A, B không hợp lệ |
| Dựng chuỗi mới, Spare → C, cắt B.Next | Holder.Entry → A → B và Holder.Spare → C | C vẫn hợp lệ |
| Xóa Spare, giữ Entry | Chỉ còn đường tới A, B | C không hợp lệ |
| Giữ lối vào chu trình X ↔ Y | Root → Holder.Entry → X ↔ Y | X, Y hợp lệ |
| Xóa Entry của chu trình | Không có đường root tới X hoặc Y | X, Y không hợp lệ |
| Chỉ có weak observer | Không có đường mạnh tới node | Node không hợp lệ |
| Outer = Holder, không có slot giữ node | Holder rooted, không có field giữ node | Holder hợp lệ; node không hợp lệ |
| Ra khỏi phạm vi RootScope | Root thủ công của Holder đã được gỡ | Holder không hợp lệ sau GC |

### 6.1. Mẫu biên bản thực nghiệm không bịa số liệu

Người học điền bản ghi sau **sau khi chạy**:

```text
Engine chính xác:
Cấu hình:
Dự án/module:
Ngày chạy:
Bài test:
Số lượt chạy:

Chuỗi còn cạnh: chưa chạy / PASS / FAIL
Cắt cạnh tới C: chưa chạy / PASS / FAIL
Đường Spare: chưa chạy / PASS / FAIL
Chu trình mất lối vào: chưa chạy / PASS / FAIL
Weak-only: chưa chạy / PASS / FAIL
Outer-only: chưa chạy / PASS / FAIL
Gỡ root holder: chưa chạy / PASS / FAIL

Assertion lỗi đầu tiên:
Đồ thị tại mốc lỗi:
Có thay mã hoặc settings so với fixture không:
Kết luận trong đúng phạm vi đã thử:
```

Không điền “PASS” chỉ vì quan sát thấy Editor không crash. Bài thử đúng cần cả ca **được giữ** và ca **không được giữ**. Một fixture luôn giữ mọi thứ bằng root có thể không crash nhưng đã thất bại về ý nghĩa.

### 6.2. Nếu một ca “đáng ra mất” vẫn còn

Thực hiện theo thứ tự:

1. Xác minh mình đang chạy đúng binary vừa build, không phải bản test cũ.
2. Chỉ ra mốc GC đã thực sự đi qua trong test.
3. Kiểm tra các slot `Entry`, `Spare` và `Next` liên quan.
4. Kiểm tra có thêm root, native strong handle, field phản chiếu hoặc tham chiếu từ công cụ quan sát không.
5. Đối chiếu settings, lớp thực tế và phiên bản engine với giả định của fixture.
6. Thu nhỏ lại ca đúng như tài liệu trước khi diễn giải thành một quy tắc tổng quát.

Không “sửa” bằng cách gọi GC liên tục trong Tick. Nếu có một đường mạnh hợp lệ, nhiều lượt GC cũng không phải lý do xóa đối tượng đang được giữ.

### 6.3. Nếu một ca “đáng ra còn” đã mất

Trước hết đặt câu hỏi liệu holder có đang sống không. Sau đó đi từng cạnh từ holder tới đích:

- Field có nằm trong lớp phản chiếu đúng không?
- `UPROPERTY` có được sinh metadata qua UHT chưa?
- Node có được gán vào field trước mốc GC không?
- Có vô tình dùng field yếu ở một đoạn cần giữ sống không?
- Có đang thử với Actor bị yêu cầu hủy thay vì UObject dữ liệu của fixture không?

Đừng thêm root ở node cuối để che đoạn tham chiếu bị khai báo sai. Cách đó làm test không còn kiểm tra đường mà sản phẩm dự định sử dụng.

## 7. Chuyển kiến thức sang thiết kế phòng triển lãm thật

Fixture không có gameplay, nhưng hợp đồng của nó giúp tách trách nhiệm trong trò chơi:

| Thành phần giả định | Trách nhiệm hợp lý | Câu hỏi vòng đời phải giải đáp |
| --- | --- | --- |
| Bộ quản lý phiên triển lãm | Giữ danh sách thẻ đang dùng | Ai giữ chính bộ quản lý? Khi nào xóa danh sách? |
| Thẻ dữ liệu | Giữ dữ liệu hoặc liên kết cần tồn tại | Liên kết có cần giữ thẻ đích sống không? |
| Bảng chỉ dẫn UI | Quan sát lựa chọn hiện tại | Khi đích mất, UI xóa nội dung hoặc chuyển trạng thái thế nào? |
| Hệ thống chuyển phòng | Đổi chủ thể đang hoạt động | Có còn slot cũ hoặc cache mạnh sau khi chuyển không? |
| Mã theo dõi chẩn đoán | Thu thập trạng thái | Bản thân công cụ có vô tình giữ đối tượng để quan sát không? |

Ví dụ UI chỉ cần hiển thị thẻ mà phiên hiện tại đã quản lý. Nếu UI dùng tham chiếu mạnh không cần thiết, việc đóng phòng nhưng giữ UI có thể kéo dài dữ liệu ngoài ý định. Nếu UI dùng weak, nó phải có trạng thái “không còn lựa chọn” thay vì dereference mù quáng.

Đây là quyết định thiết kế từ **nhu cầu sở hữu**, không phải quy tắc “mọi UI đều phải weak”. Một màn hình đang chủ động giữ dữ liệu tạm để hoàn tất thao tác có thể cần hợp đồng khác, nhưng phải ghi rõ chủ thể giữ và điểm giải phóng.

### Tiêu chí chấp nhận cho một thay đổi sản phẩm

- Có sơ đồ chỉ ra chủ quản lý nào còn sống trong phiên.
- Mỗi cạnh mạnh đều gắn với một lý do giữ dữ liệu.
- Các observer không bị dùng ngầm làm chủ.
- Có một ca đóng/chuyển phòng chứng minh tham chiếu cũ được bỏ.
- Có nhánh xử lý observer hết hợp lệ.
- Có kiểm thử ca giữ sống đúng, không chỉ ca thu gom.
- Nếu đối tượng là Actor, kiểm thử gameplay teardown tách khỏi thử nghiệm GC dữ liệu.

## 8. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Lưu raw pointer nhiều frame, rồi dereference sau mốc GC | Địa chỉ C++ không phải đường giữ sống hay observer; cache có thể trỏ tới vùng không còn an toàn | Nếu chỉ quan sát, dùng weak và resolve tại điểm dùng. Nếu phải giữ sống, thiết kế chủ giữ hợp lệ cùng đường mạnh rõ ràng |
| Thay kiểu field thành `TObjectPtr` nhưng bỏ `UPROPERTY` | Đường từ đối tượng chứa field tới GC chưa được khai báo; type wrapper không bù cho metadata phản chiếu bị thiếu | Với field UObject của fixture, khai báo property và kiểm tra từng cạnh từ holder. Với chủ native, chọn cơ chế giữ tham chiếu native được engine hỗ trợ và review riêng |
| Assert weak phải invalid ngay sau `SetNext(nullptr)` | Gán null chỉ sửa đồ thị, không đồng nghĩa đã đi qua thu gom; phép thử phụ thuộc thời điểm và dễ lúc qua lúc không | Ghi mốc bỏ cạnh riêng với mốc GC. Sau gán null chỉ kết luận về đồ thị; sau mốc của fixture mới đối chiếu observer với oracle |
| Phá mọi liên kết hai chiều vì cho rằng chu trình luôn rò | Nhầm GC theo reachability với đếm tham chiếu kiểu shared pointer; bỏ qua khác biệt giữa chu trình reachable và chu trình cô lập | Vẽ đường từ root, dùng ca Entry còn/mất để phân biệt, rồi đánh giá ý nghĩa nghiệp vụ của liên kết hai chiều |
| Tạo `NewObject<T>(Manager)` rồi không lưu kết quả vào field giữ | Suy ra quyền giữ từ tên Outer; node có thể mất đường giữ dù manager còn sống | Nếu cần giữ node tới cuối phiên, thêm slot hoặc container phản chiếu trên chủ đang reachable; đối chiếu ca Outer-only thay vì dựa vào quan hệ cha-con |
| Root từng node để mọi assertion “còn sống” đều qua | Root thêm thay đổi hợp đồng và có thể không bao giờ được gỡ; ca dự kiến thu gom không còn kiểm tra đúng bài toán | Trong fixture chỉ root holder và cân bằng bằng RAII. Trong sản phẩm thiết kế quyền giữ theo vòng đời hệ thống, không sao chép thủ thuật root cho mọi lớp |
| Gọi Force GC mỗi frame để UI sớm nhận null hoặc bộ nhớ giảm | Thu gom không loại bỏ một đối tượng vẫn có đường mạnh hợp lệ; chi phí tăng mà nguyên nhân giữ ngoài ý định vẫn còn | Kiểm tra mọi cạnh và quy trình dọn trạng thái, sửa đường thừa. Đo hiệu năng bằng công cụ riêng trước khi đổi chính sách GC |
| Xem Actor sau `Destroy()` vẫn sẵn sàng tương tác vì còn strong field | Khả năng còn trong bộ nhớ bị nhầm với trạng thái gameplay; tham chiếu không phủ quyết teardown | Tách kiểm thử Actor/`EndPlay` và trạng thái phiên khỏi fixture UObject dữ liệu, ngừng tương tác theo hợp đồng gameplay |
| Gọi `OldRaw->GetName()` sau GC để “chẩn đoán vô hại” | Phép ghi log tự dereference địa chỉ có thể đã hết hiệu lực, gây lỗi ngay trong công cụ điều tra | Lưu nhãn giá trị trước khi bỏ cạnh; sau GC chỉ truy vấn observer hợp lệ, không đọc đối tượng cũ bằng raw pointer |

## 9. Bài thực hành độc lập

Các đề sau không cần mở mã fixture để tìm một con số có sẵn. Với mỗi đề, hãy vẽ đồ thị tại từng mốc, chỉ ra cạnh mạnh/yếu, rồi mới viết kết luận. **Các đáp án chỉ giả định những tham chiếu được nêu trong đề**, không tự thêm tham chiếu từ Editor hoặc hệ thống khác.

### Bài 1. Một đường vòng qua danh mục

Root giữ manager M. M có hai field mạnh `Primary` và `Catalog`. Ban đầu:

```text
M.Primary -> A
A.Next -> B
B.Next -> C
M.Catalog -> C
UI.Weak -> B
```

Tất cả mũi tên trừ `UI.Weak` là field mạnh được phản chiếu. Sau đó chương trình:

1. Xóa `A.Next`, rồi đi qua một mốc GC.
2. Xóa `M.Catalog`, rồi đi qua mốc GC tiếp theo.
3. Xóa `M.Primary`, rồi đi qua mốc GC cuối.

Hỏi A, B, C còn hợp lệ ở từng mốc nào? Cạnh `B.Next` có cứu được B không? UI phải làm gì trước khi hiển thị thông tin B?

<details>
<summary>Đối chiếu bài 1</summary>

- Sau bước 1: A còn qua `M.Primary`; C còn qua `M.Catalog`; B không còn đường từ M. Cạnh từ B tới C không giữ ngược B.
- Sau bước 2: A còn; C không còn đường giữ sống được đề nêu. B đã không còn từ bước trước.
- Sau bước 3: A cũng không còn đường giữ sống.
- Weak UI không giữ B. UI phải gọi `Get()` hoặc kiểm tra hợp lệ tại điểm dùng và chuyển sang trạng thái không có đối tượng nếu observer không còn hợp lệ.

Chiều của cạnh là điểm quyết định. Không được đổi `B -> C` thành `C -> B` trong lúc suy luận.

</details>

### Bài 2. Chu trình của hai thẻ hướng dẫn

M được root giữ và có field mạnh `Entry`. Hai node D và E có liên kết mạnh D → E → D. Lúc đầu `M.Entry = D`. Một bảng HUD chỉ giữ weak E.

1. Dự đoán sau GC khi Entry vẫn còn.
2. Xóa Entry nhưng chưa xác nhận GC. Có thể khẳng định HUD đã nhận null chưa?
3. Dự đoán sau GC với Entry rỗng.
4. Nếu HUD được đổi thành field mạnh thuộc một UObject khác đang reachable thì kết luận bước 3 thay đổi thế nào?

<details>
<summary>Đối chiếu bài 2</summary>

1. D và E reachable qua Entry.
2. Chưa thể khẳng định null chỉ từ thao tác gán.
3. Cả chu trình mất đường từ root; weak HUD không cứu được hai node trong mô hình đề.
4. HUD mạnh tới E tạo đường từ chủ HUD tới E rồi tới D. Nếu chủ HUD thật sự reachable, cả hai node vẫn có đường giữ sống. Khi đó không còn là ca “chu trình cô lập”.

Cụm từ “HUD có một con trỏ” chưa đủ; loại con trỏ và vòng đời chủ HUD đều cần được nêu.

</details>

### Bài 3. Thiết kế cache không làm kéo dài phiên

Một bộ quản lý phiên có container mạnh giữ 20 thẻ trưng bày. Một widget chỉ cần nhớ thẻ cuối người chơi nhìn, nhưng không có trách nhiệm giữ cả phiên sống. Khi bộ quản lý xóa danh sách, widget phải chuyển về dòng chữ “Không có thẻ đang chọn”.

Thiết kế:

- Kiểu tham chiếu widget nên lưu.
- Vị trí kiểm tra trước khi đọc dữ liệu.
- Nhánh giao diện khi không lấy được thẻ.
- Một ca thử chứng minh widget không giữ thẻ ngoài ý định.
- Một ca thử chứng minh thẻ vẫn đọc được khi manager còn giữ nó.

Không cần cung cấp widget hoàn chỉnh; cần hợp đồng và các bước thử có thể đối chiếu.

<details>
<summary>Đối chiếu bài 3</summary>

Một lựa chọn đáp ứng đề là widget lưu weak pointer tới thẻ. Tại điểm cập nhật giao diện, widget lấy thẻ bằng `Get()`; nếu không có thì xóa nội dung cũ và hiển thị thông báo. Không lưu raw pointer lấy từ weak qua nhiều frame để bỏ qua các kiểm tra sau đó.

Ca không giữ ngoài ý định: manager bỏ các tham chiếu mạnh, xác nhận không có đường khác, đi qua mốc GC của bài thử, rồi kiểm tra weak hết hợp lệ và UI hiện trạng thái rỗng.

Ca giữ đúng: manager vẫn giữ thẻ qua container được theo dõi, đi qua GC, widget vẫn lấy được thẻ và đọc nhãn mong đợi.

Hai ca bổ sung cho nhau. Chỉ thử UI không crash khi rỗng chưa chứng minh thiết kế giữ sống đúng.

</details>

### Bài 4. Chẩn đoán một kết quả lệch dự đoán

Một người học chạy ca cắt B → C. Sau GC, C vẫn hợp lệ. Họ đề nghị chèn thêm ba lần GC và chờ hai giây.

Hãy viết kế hoạch kiểm tra tối đa sáu bước, ưu tiên các lỗi rẻ để xác minh. Chỉ ra tối thiểu ba loại tham chiếu hoặc cấu hình có thể khiến đồ thị thực khác đồ thị nghĩ trong đầu. Đề xuất một thay đổi bài thử khiến lỗi dễ thấy hơn mà không sửa engine settings.

<details>
<summary>Đối chiếu bài 4</summary>

Một kế hoạch phù hợp:

1. Xác nhận test name và binary vừa build.
2. Xác nhận đã qua helper GC tại mốc cần đo.
3. In hoặc ghi nhận trạng thái các slot trước GC bằng dữ liệu an toàn.
4. Kiểm tra `Spare`, container giữ thẻ, singleton/root/strong handle thêm ngoài fixture.
5. Kiểm tra có đang dùng lớp hoặc phiên bản khác, có cơ chế cluster hay công cụ giữ đối tượng không.
6. Khôi phục fixture tối giản, chạy riêng rồi so sánh.

Có thể thêm assertion rằng `B->GetNext() == nullptr` ngay trước mốc GC, khi B vẫn hợp lệ, và ghi nhãn ca thử riêng. Điều này kiểm tra hành động cắt cạnh, nhưng không biến nó thành bằng chứng rằng không còn bất kỳ cạnh giữ sống khác nào.

Ba lượt GC hoặc hai giây chờ không sửa được một đường mạnh bị bỏ sót.

</details>

### Bài 5. Outer, root và kết luận quá rộng

Một công cụ tạo node Z bằng `NewObject<UGalleryGCNode>(Manager)`. Manager còn sống. Công cụ không lưu Z vào field nào, chỉ trả weak observer. Một đồng nghiệp nói: “Outer là Manager nên Z sẽ sống đúng bằng Manager”.

Hãy:

1. Chỉ ra giả định còn thiếu của phát biểu.
2. Viết thiết kế thay thế nếu Z phải được giữ tới lúc đóng phiên.
3. Nêu lúc bỏ tham chiếu trong thiết kế đó.
4. Giải thích vì sao không được dùng kết quả ca này để khẳng định mọi subobject của mọi lớp engine đều có cùng hành vi.

<details>
<summary>Đối chiếu bài 5</summary>

1. Phát biểu đã tự suy ra một cạnh giữ sống từ quan hệ Outer. Đề chưa có field hoặc cơ chế giữ Z.
2. Manager có thể có `UPROPERTY(Transient) TObjectPtr<UGalleryGCNode> SessionCard`, hoặc một container phản chiếu nếu có nhiều thẻ, và Manager phải có đường giữ sống của chính nó.
3. Khi kết thúc phiên, bỏ slot/container theo quy trình quản lý phiên; sau đó đối chiếu khả năng thu gom ở mốc GC thích hợp.
4. Các lớp engine có thể tham gia cơ chế sở hữu, đăng ký tham chiếu, cluster hoặc vòng đời riêng. Ca học chỉ cô lập UObject dữ liệu thông thường với các giả định đã nêu.

Thiết kế mới phải kiểm thử cả “còn phiên thì còn Z” và “đóng phiên thì không còn đường giữ Z ngoài ý định”.

</details>

## 10. Câu hỏi tự kiểm tra

Trả lời trước khi mở phần đối chiếu:

1. Vì sao một node có field `UPROPERTY` không tự động trở thành root?
2. Cắt cạnh cuối cùng tới node có phải là lệnh `delete` không?
3. Sự khác nhau giữa “weak còn hợp lệ trước GC” và “weak giữ node sống” là gì?
4. Vì sao ca Spare quan trọng hơn một ca chỉ có chuỗi?
5. Nếu `HolderObserver` còn hợp lệ sau khi ra khỏi `RootScope` và GC, bước điều tra đầu tiên là gì?
6. Vì sao bài thử không đọc tên qua raw pointer cũ sau GC?
7. Kết quả fixture có chứng minh một Actor vừa nhận `Destroy()` vẫn sẵn sàng gameplay nếu còn strong field không?
8. Thay `TObjectPtr` bằng `TStrongObjectPtr` khắp nơi có giữ nguyên bài toán đồ thị không?

<details>
<summary>Đối chiếu tự kiểm tra</summary>

1. Field tạo cạnh đi ra; bản thân node vẫn cần được đi tới từ điểm giữ sống.
2. Không. Nó đổi đồ thị. Thời điểm xử lý vòng đời và thu gom là vấn đề riêng.
3. Trước GC, đối tượng chưa nhất thiết đã được xử lý; weak chỉ quan sát trạng thái, không tạo cạnh giữ sống.
4. Nó kiểm tra một đường giữ sống thứ hai. Nếu chỉ nghĩ về cạnh vừa cắt, ta dễ kết luận sai rằng node phải mất.
5. Kiểm tra đúng binary, việc cân bằng root và các tham chiếu giữ holder ngoài fixture, không kết luận ngay rằng GC lỗi.
6. Raw pointer có thể chỉ còn lưu địa chỉ không an toàn. Lưu nhãn dạng giá trị trước đó hoặc quan sát bằng weak mới đúng mục tiêu.
7. Không. Actor có quá trình kết thúc gameplay/teardown riêng; strong field không phủ quyết `Destroy()`.
8. Không. Đó là thay loại cơ chế giữ tham chiếu và có thể thay đổi cả khả năng thu gom. Fixture cố ý không làm vậy.

</details>

## 11. Checklist nghiệm thu và áp dụng

- [ ] Tôi chỉ được điểm giữ sống và đi theo đúng chiều của từng cạnh tới đối tượng đích.
- [ ] Tôi phân biệt field giữ mạnh, observer yếu và biến raw tạm thời.
- [ ] Tôi không dựa vào một field mạnh nằm trong một chủ cũng đã unreachable.
- [ ] Tôi kiểm tra mọi đường thay thế trước khi dự đoán thu gom.
- [ ] Tôi tách mốc bỏ cạnh khỏi mốc GC, không dùng số giây làm bằng chứng.
- [ ] Tôi biết Outer không thay cho một hợp đồng giữ sống được thiết kế rõ.
- [ ] Tôi không dùng `delete`, `MakeShared` hoặc `TUniquePtr` để quản lý UObject mẫu.
- [ ] Tôi không mang `AddToRoot` hoặc helper ép GC của fixture sang gameplay mặc định.
- [ ] Tôi không suy từ UObject dữ liệu sang trạng thái gameplay của Actor đang teardown.
- [ ] Tôi ghi riêng dự đoán, kết quả chạy thật và phạm vi chưa thử.

## 12. Phạm vi và điều chưa được chứng minh

Bài học giải thích đồ thị reachability và đưa ra một fixture dữ liệu tối giản. Nó không đo chi phí GC, không xác nhận không rò bộ nhớ cho toàn dự án, không thử đồ thị có cluster tùy biến, không thử luồng nền, không thử tải asset, không thử networking và không bảo đảm hành vi trên một bản engine khác.

Ngay cả khi mọi assertion của fixture đều PASS, kết luận hợp lệ chỉ là: **trong môi trường đã ghi nhận, những quan hệ giữ sống và observer của chính fixture đã cho kết quả phù hợp với oracle**. Để áp dụng cho sản phẩm, phải bổ sung thử nghiệm theo chủ sở hữu, dữ liệu, cấu hình và vòng đời thực tế của sản phẩm đó.

## 13. Tài liệu tham khảo chính thức

- [Epic: Unreal Object Handling, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-object-handling-in-unreal-engine?application_version=5.6): root set và mô hình theo dõi tham chiếu.
- [Epic: Object Pointers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6): `TObjectPtr`, `TWeakObjectPtr` và các loại con trỏ UObject khác.
- [Epic: UObject Instance Creation, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-objects-in-unreal-engine?application_version=5.6): tạo đối tượng bằng `NewObject` và tham số Outer.
- [Epic: Unreal Smart Pointer Library, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/smart-pointers-in-unreal-engine?application_version=5.6): ranh giới với quản lý UObject.
- [Epic: Incremental Garbage Collection, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/incremental-garbage-collection-in-unreal-engine?application_version=5.6): write barrier, trạng thái experimental và giới hạn.
- [Epic: Actor Lifecycle, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6): teardown gameplay và các bước thu hồi Actor.
- [Epic API: CollectGarbage](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/CollectGarbage?lang=en-US): tra `KeepFlags`, `bPerformFullPurge` và header. Trang không ghim phiên bản đang hiển thị UE 5.9; đối chiếu header engine 5.6 của dự án trước khi build, không coi trang API mới là bằng chứng đã chạy 5.6.
- [Epic: Write C++ Tests, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/write-cplusplus-tests-in-unreal-engine?application_version=5.6): simple automation test, macro khai báo và vị trí mã kiểm thử C++.
