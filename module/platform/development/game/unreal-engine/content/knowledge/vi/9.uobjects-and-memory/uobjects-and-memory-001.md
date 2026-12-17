# Phân biệt UObject với đối tượng C++ thông thường và dữ liệu dạng giá trị

> **Trọng tâm:** Chọn kiểu theo nhu cầu về danh tính, cách sao chép và vòng đời, không chọn chỉ vì tên bắt đầu bằng `U` hay `F`. Bản sao dữ liệu không phải một đối tượng dùng chung; bản sao con trỏ không phải bản sao đối tượng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao `UObject` vẫn là đối tượng C++ nhưng tham gia thêm hệ thống đối tượng của Unreal.
2. Phân biệt sao chép một giá trị với sao chép một tham chiếu đến cùng một danh tính.
3. Chọn `USTRUCT` cho ảnh chụp dữ liệu mà không mặc định mọi thành viên đều được sao chép sâu.
4. Vẽ đúng đường tham chiếu mạnh từ Actor đến `UObject`, kể cả khi đường đó đi qua một struct.
5. Tách việc giải phóng tài nguyên C++ bằng RAII khỏi việc bỏ tham chiếu để GC có thể thu hồi `UObject`.
6. Viết tiêu chí kiểm chứng không phụ thuộc vào thời điểm GC chạy.

## 1. Tình huống: cùng một bảng trưng bày, ba nhu cầu khác nhau

Trong một trò chơi tham quan bảo tàng, người chơi tương tác với các bảng giới thiệu hiện vật. Nhóm phát triển cần:

- Một sổ lượt xem đang hoạt động để nhiều hệ thống cùng đọc và cập nhật.
- Một ảnh chụp số liệu để giao diện so sánh trước và sau một thao tác.
- Một vùng làm việc C++ tạm để tính toán, bỏ đi ngay khi kết thúc phiên xử lý.

Nếu cả ba đều trở thành `UObject`, việc chụp số liệu có thể vô tình tạo thêm quan hệ tham chiếu thay vì chụp dữ liệu. Nếu cả ba chỉ là con trỏ C++ thuần, sổ dùng chung có thể thiếu đường tham chiếu mà Unreal nhận diện. Nếu vùng tạm dùng cơ chế GC chỉ để chờ được giải phóng sau này, ý định về vòng đời lại trở nên khó đọc.

Bài học xây dựng một **bàn kiểm chứng bộ nhớ Memory Gallery**. Đây là ví dụ mô phỏng an toàn, không tải tài nguyên ngoài, không ghi tệp, không gửi mạng. Mục tiêu không phải đo tốc độ GC mà là tạo những phép đối chiếu có thể giải thích bằng hợp đồng của từng kiểu.

**Mốc tham chiếu:** Unreal Engine 5.6, dự án C++ tên `MemoryGallery`. Mã và bảng kết quả dưới đây là tài liệu thực hành, **chưa được build hoặc chạy trong Unreal Editor**. Các kết quả được ghi là kỳ vọng theo mã, không phải log thực nghiệm.

## 2. Ba câu hỏi trước khi chọn kiểu

### 2.1. Có cần danh tính dùng chung hay chỉ cần dữ liệu?

**Danh tính đối tượng** trả lời câu hỏi: “Hai nơi đang nói đến chính cùng một thực thể hay chỉ có số liệu giống nhau?”

Giả sử sổ A ghi 13 lượt xem, sổ B cũng ghi 13 lượt xem:

- Nếu A và B là hai `UObject` được tạo riêng, chúng vẫn là hai đối tượng.
- Nếu hai biến con trỏ cùng trỏ đến A, chúng là hai đường truy cập cùng một đối tượng.
- Nếu hai ảnh chụp đều có `Visits = 13`, sự bằng nhau của số liệu không biến chúng thành một vùng dữ liệu dùng chung.

Mã hiện vật như `Panel_A` là **khóa nghiệp vụ của ví dụ**, không phải bằng chứng duy nhất về danh tính bộ nhớ. Hai đối tượng thử nghiệm có thể cùng mang khóa này. Trong sản phẩm thật, yêu cầu duy nhất của khóa phải được kiểm soát bằng quy tắc riêng.

### 2.2. Ai kết thúc vòng đời?

Một đối tượng C++ thông thường có thể được giữ bằng biến thành viên, biến cục bộ hoặc vùng nhớ động. RAII gắn vòng đời tài nguyên với vòng đời đối tượng quản lý nó. Ví dụ, `TUniquePtr<FExhibitScratch>` thể hiện một chủ sở hữu C++ duy nhất; hủy hoặc reset chủ sở hữu sẽ hủy đối tượng C++ được sở hữu.

Với `UObject`, không áp dụng `new`/`delete` hoặc `TUniquePtr<U...>`. Tạo instance runtime bằng `NewObject`, rồi thiết kế tham chiếu phù hợp với hệ thống GC. Epic phân biệt rõ cơ chế quản lý UObject với thư viện smart pointer C++ thông thường. [Objects, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/objects-in-unreal-engine?application_version=5.6), [Unreal Smart Pointer Library, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/smart-pointers-in-unreal-engine?application_version=5.6)

### 2.3. Unreal cần biết gì về dữ liệu?

Reflection là việc engine nhận diện kiểu, thuộc tính và hàm được khai báo đúng quy cách. Trong ví dụ:

- `UCLASS` khai báo lớp sổ có danh tính.
- `USTRUCT` khai báo kiểu ảnh chụp dùng được như dữ liệu reflected.
- `UPROPERTY` khai báo các trường mà hệ thống thuộc tính nhận diện.
- `UFUNCTION` khai báo các hàm cần được hệ thống hàm nhận diện.

Không phải mọi thành viên C++ của một `UObject` tự động trở thành thuộc tính reflected. Tương tự, `BlueprintType` không có nghĩa mọi trường đều được ghi save game hoặc đồng bộ mạng. Các khả năng đó còn cần khai báo và luồng xử lý tương ứng. [Unreal Object Handling, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-object-handling-in-unreal-engine?application_version=5.6)

## 3. Bảng quyết định cho Memory Gallery

| Nhu cầu cụ thể | Kiểu chọn trong bài | Ý nghĩa sao chép | Cách kết thúc sử dụng |
|---|---|---|---|
| Chụp số lượt xem trước thao tác | `FExhibitSnapshot`, một `USTRUCT` | Sao chép các trường dữ liệu của snapshot | Theo vòng đời vùng chứa giá trị |
| Sổ có trạng thái để hai bên cùng sửa | `UExhibitLedger` | Sao chép con trỏ chỉ tạo alias | Bỏ các tham chiếu mạnh do bên mình giữ; GC quản lý thu hồi |
| Bộ tính nháp không cần Blueprint | `FExhibitScratch`, C++ thuần | Bài này cấm copy kiểu scratch | `TUniquePtr::Reset` hoặc hủy chủ sở hữu |
| Phiếu giao diện vừa có nhãn vừa trỏ tới sổ | `FExhibitHandle`, một `USTRUCT` | Nhãn được chép; trường con trỏ vẫn trỏ cùng sổ | Xóa đường tham chiếu khi không còn cần |
| Bộ quan sát không giữ sổ sống | `TWeakObjectPtr<UExhibitLedger>` | Chép quan sát, không thành sở hữu mạnh | Kiểm tra tính hợp lệ trước khi truy cập |

Bảng này là quyết định thiết kế của ca thực hành, không phải quy tắc “mọi class dùng chung, mọi struct độc lập”. Một class C++ thường vẫn có thể được thiết kế mang value semantics; một struct có thể chứa con trỏ, tài nguyên hoặc bị cấm copy.

### 3.1. Value semantics không đồng nghĩa “nằm trên stack”

Một `FExhibitSnapshot` có thể là:

- Biến cục bộ trong một hàm.
- Thành viên nằm trong một Actor.
- Phần tử của `TArray<FExhibitSnapshot>`.
- Đối tượng được cấp phát động và sở hữu bằng cơ chế C++ phù hợp.

Không vị trí nào tự đổi nó thành một `UObject`. Trong bài, snapshot chỉ chứa `FName` và các số nguyên nên việc chép snapshot tạo ra số liệu có thể sửa độc lập. **Đây là tính chất của các thành viên đã chọn**, không phải lời hứa sao chép sâu cho mọi `USTRUCT`.

`USTRUCT` cho phép kiểu struct tham gia reflection; instance dữ liệu của nó không phải một UObject độc lập được GC thu gom như sổ. Không nhầm instance `FExhibitSnapshot` với đối tượng metadata mô tả kiểu mà engine quản lý. [Structs, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/structs-in-unreal-engine?application_version=5.6)

### 3.2. Alias cần được gọi đúng tên

Xét hai thao tác ngắn:

```cpp
FExhibitSnapshot Copy = OriginalSnapshot;
UExhibitLedger* Alias = ExistingLedger;
```

Dòng đầu tạo một giá trị snapshot khác. Dòng sau không tạo sổ mới. Muốn có sổ khác trong bài, cần một lần `NewObject<UExhibitLedger>` khác rồi khởi tạo dữ liệu cho sổ đó.

Tương tự, `Copy.Visits = 99` không sửa `OriginalSnapshot.Visits`; nhưng `Alias->TryAddVisits(3)` tác động vào đối tượng mà `ExistingLedger` cũng đang chỉ tới. Phép so sánh con trỏ phù hợp để kiểm chứng alias trong cùng phiên làm việc này. Không lưu địa chỉ bộ nhớ làm khóa save game.

## 4. Sơ đồ sở hữu và đường GC phải nhìn thấy

```mermaid
flowchart TD
    World["World đang giữ Actor của màn kiểm chứng"] --> Bench["AMemoryExhibitBench"]
    Bench --> Strong["UPROPERTY: LedgerPrimary"]
    Strong --> Ledger["UExhibitLedger A"]
    Bench --> Alias["UPROPERTY: LedgerAlias"]
    Alias --> Ledger
    Bench --> H1["UPROPERTY: HandleOriginal"]
    H1 --> P1["UPROPERTY trong struct: Ledger"]
    P1 --> Ledger
    Bench --> H2["UPROPERTY: HandleCopy"]
    H2 --> P2["UPROPERTY trong struct: Ledger"]
    P2 --> Ledger
    Bench --> Other["UPROPERTY: LedgerIndependent"]
    Other --> LedgerB["UExhibitLedger B"]
    Bench -. "quan sát yếu" .-> Weak["WeakObserver"]
    Weak -. "không giữ sống" .-> Ledger
    Bench --> Native["TUniquePtr: Scratch"]
    Native --> Plain["FExhibitScratch: C++ thuần"]
```

Các cạnh nét liền ở nhánh sổ thể hiện đường tham chiếu mạnh **được reflected trong ca này**, không phải mọi quan hệ C++ đều được GC tự khám phá. Nhánh `TUniquePtr` là sở hữu C++ riêng, không phải một cạnh GC đến UObject.

`UPROPERTY() TObjectPtr<T>` là lựa chọn cho tham chiếu UObject bền vững trong đối tượng reflected. `TObjectPtr` đứng riêng trong vùng C++ không được truy vết không tự tạo đường GC mạnh. `TWeakObjectPtr` dùng cho quan sát không giữ sống mục tiêu. [Object Pointers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6)

**Hai điều kiện phải cùng được xem xét khi struct chứa UObject:**

1. Trường tham chiếu trong struct phải được khai báo để hệ thống thuộc tính biết đến.
2. Instance struct phải nằm trên một đường mà GC có thể đi tới, chẳng hạn property của Actor còn được giữ sống.

Một `UPROPERTY` bên trong khai báo kiểu struct không biến mọi biến cục bộ hoặc mọi vùng cấp phát của struct thành root. Trong bàn kiểm chứng, cả `HandleOriginal` và `HandleCopy` là property của Actor nên đường đi được biểu diễn rõ.

### Outer không thay thế hợp đồng giữ tham chiếu

Bài dùng:

```cpp
LedgerPrimary = NewObject<UExhibitLedger>(this);
```

`this` được truyền làm `Outer`, tức ngữ cảnh chứa đối tượng khi tạo. Điều giữ sổ bằng đường đang xét là property mạnh của Actor còn reachable, không phải kết luận “có Outer là khỏi cần property”. Chỉ dựa vào việc lệnh tạo chạy xong để tuyên bố sổ sẽ sống mãi là thiếu hợp đồng vòng đời. [UObject Instance Creation, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-objects-in-unreal-engine?application_version=5.6)

## 5. Sản phẩm mẫu: hợp đồng Memory Gallery

### 5.1. Đầu vào cố định

Chỉ dùng một hiện vật giả lập `Panel_A`:

| Dữ kiện | Giá trị |
|---|---:|
| Lượt xem ban đầu của sổ A | 10 |
| Lượt thêm thông qua alias | 3 |
| Lượt tăng trực tiếp trên snapshot copy | 5 |
| Lượt ban đầu của sổ B độc lập | 13 |
| Lượt thêm riêng cho sổ B | 2 |
| Lượt tăng trong scratch | 2 |
| Miền hợp lệ của số lượt trong sổ | 0 đến 10.000 |
| Miền hợp lệ của một lần cộng | 1 đến 100 |

`Revision` của sổ bắt đầu từ 0 và tăng một lần cho một phép cộng hợp lệ. Sửa trực tiếp một snapshot không phải cập nhật sổ nên không tự tăng revision sổ.

### 5.2. Tiêu chí nghiệm thu

Bàn kiểm chứng cần thể hiện đầy đủ:

- Snapshot gốc giữ 10 dù snapshot copy thành 15.
- Alias và primary ban đầu cùng chỉ sổ A.
- Gọi cộng 3 qua alias khiến cả hai đường đọc thấy 13, revision 1.
- Sổ B khác danh tính A; sau cộng riêng, B có 15 còn A vẫn 13.
- Hai handle sau copy có nhãn chỉnh riêng nhưng trường ledger cùng chỉ A.
- Xóa trường ledger của handle thứ nhất không xóa trường ledger của handle thứ hai.
- Sau khi xóa primary và alias, handle thứ hai vẫn giữ một đường mạnh tới A.
- Scratch có dữ liệu nháp 12 trong khi snapshot nguồn vẫn 10.
- Move `TUniquePtr` làm bên nguồn rỗng, không nhân đôi scratch.
- Hàm giải phóng bỏ tất cả đường mạnh do Actor giữ và reset scratch, nhưng không đưa ra cam kết “UObject đã bị hủy ngay”.

Tiêu chí cuối cùng đặc biệt quan trọng. “Tôi đã buông mọi tham chiếu của mình” là sự kiện có thể kiểm chứng từ mã; “GC đã thu hồi vào đúng thời điểm này” là phát biểu khác.

### 5.3. Giới hạn của ca

- Không đồng bộ mạng, không save game, không asynchronous task.
- Không dùng `AddToRoot`, `RemoveFromRoot`, ép GC hay gọi hủy UObject thủ công.
- Không so sánh tốc độ giữa kiểu bằng số đo tưởng tượng.
- Không tạo Actor bằng `NewObject`; Actor bàn kiểm chứng được đặt vào level bằng Editor.
- Không truy cập UObject từ worker thread. Toàn bộ thao tác thực hành này nằm trong luồng gameplay thông thường.
- Không lấy việc weak pointer đang hợp lệ làm chứng cứ rằng nó giữ mục tiêu sống.

### 5.4. Lý do thiết kế và nhánh từ chối

Bộ mã hoàn chỉnh ở mục 6 cùng quy trình mục 8 hiện thực hợp đồng trên. Bốn quyết định cần giữ khi điều chỉnh ca:

1. **Ảnh chụp là giá trị, sổ là danh tính:** `ReadSnapshot` chỉ trả mã, visits và revision. Vì snapshot không mang con trỏ tới sổ, báo cáo ở mốc trước không đổi theo thao tác hiện hành; handle được dành riêng cho nhu cầu liên hệ tới sổ sống.
2. **Đường mạnh được đặt ở chủ thể có thể truy vết:** Actor giữ sổ và hai handle bằng property, còn trường ledger trong handle cũng là property. Nhờ biểu diễn cả hai tầng, việc bỏ một cạnh không bị hiểu nhầm là đã bỏ toàn bộ quan hệ giữ sống. Observer yếu chỉ hỗ trợ kiểm tra hợp lệ, không thay đường giữ.
3. **Tài nguyên C++ dùng chủ sở hữu độc quyền:** scratch chỉ cần dữ liệu nháp và teardown xác định trong luồng C++ bình thường, nên `TUniquePtr` phù hợp hơn UObject. Move thể hiện chuyển quyền sở hữu mà không tạo một scratch thứ hai; reset không phải yêu cầu GC xử lý sổ.
4. **Từ chối thay vì sửa ngầm đầu vào:** miền delta và trần visits được kiểm tra trước cập nhật. Với sổ mới có visits 9.950, delta 60 phải trả false, giữ visits 9.950 và revision 0; delta 50 ở một ca độc lập được nhận, cho visits 10.000 và revision 1. Cách này giữ được ý nghĩa của một yêu cầu hợp lệ.

Nhánh ngoại lệ bắt đầu ngay ở setup: nếu instance không hợp lệ hoặc `Configure` từ chối dữ liệu, `RunDemo` ghi `Setup rejected`, gọi `ReleaseOwnedReferences` rồi trả false, không đi tiếp các phép dereference của nhánh thành công. Nhánh này chưa được thực thi ở đây; không dùng việc có mã xử lý để báo đã thử lỗi. Nếu build hoặc setup chưa đạt, dừng nghiệm thu các cổng sau, không thay dữ kiện cố định chỉ để có log pass.

## 6. Triển khai tự chứa

### 6.1. Chuẩn bị dự án

Tạo một dự án C++ trống tên **MemoryGallery** trên Unreal Engine 5.6. Ví dụ dùng module runtime cùng tên. Hai tệp của bài được đặt ở:

```text
Source/MemoryGallery/MemoryExhibitBench.h
Source/MemoryGallery/MemoryExhibitBench.cpp
```

Dự án mẫu đã có tệp đăng ký primary game module do Unreal tạo. Không thêm một bản đăng ký module thứ hai. `MEMORYGALLERY_API` bên dưới là macro export của module cụ thể này. Nếu đưa vào module tên khác, đổi macro theo module đó, không bỏ qua tên một cách ngẫu nhiên.

Module cần các dependency `Core`, `CoreUObject`, `Engine`. Một tệp `MemoryGallery.Build.cs` tối thiểu cho dự án trống của ca này có dạng:

```csharp
using UnrealBuildTool;

public class MemoryGallery : ModuleRules
{
    public MemoryGallery(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

        PublicDependencyModuleNames.AddRange(
            new string[]
            {
                "Core",
                "CoreUObject",
                "Engine"
            });
    }
}
```

Không thay toàn bộ Build.cs của một dự án hiện hữu nếu dự án đó còn dependency khác. Cấu hình trên chỉ mô tả môi trường nhỏ của bài.

### 6.2. Header: giá trị, danh tính và bên giữ tham chiếu

`MemoryExhibitBench.generated.h` phải là include cuối trong header. Tệp generated do UHT sinh, không viết tay. Snapshot và handle được định nghĩa ở phạm vi header, không lồng khai báo `USTRUCT` bên trong lớp Actor.

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Templates/UniquePtr.h"
#include "UObject/Object.h"
#include "UObject/ObjectPtr.h"
#include "UObject/WeakObjectPtrTemplates.h"
#include "MemoryExhibitBench.generated.h"

USTRUCT(BlueprintType)
struct MEMORYGALLERY_API FExhibitSnapshot
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Memory Gallery")
    FName ExhibitId = NAME_None;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Memory Gallery")
    int32 Visits = 0;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Memory Gallery")
    int32 Revision = 0;
};

UCLASS(BlueprintType)
class MEMORYGALLERY_API UExhibitLedger : public UObject
{
    GENERATED_BODY()

public:
    bool Configure(FName InExhibitId, int32 InitialVisits);

    UFUNCTION(BlueprintCallable, Category = "Memory Gallery")
    bool TryAddVisits(int32 Delta);

    UFUNCTION(BlueprintPure, Category = "Memory Gallery")
    FExhibitSnapshot ReadSnapshot() const;

private:
    UPROPERTY(Transient)
    FName ExhibitId = NAME_None;

    UPROPERTY(Transient)
    int32 Visits = 0;

    UPROPERTY(Transient)
    int32 Revision = 0;
};

USTRUCT(BlueprintType)
struct MEMORYGALLERY_API FExhibitHandle
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Memory Gallery")
    FName DisplaySlot = NAME_None;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Memory Gallery")
    TObjectPtr<UExhibitLedger> Ledger = nullptr;
};

struct FExhibitScratch;

UCLASS()
class MEMORYGALLERY_API AMemoryExhibitBench : public AActor
{
    GENERATED_BODY()

public:
    AMemoryExhibitBench();
    virtual ~AMemoryExhibitBench() override;

    UFUNCTION(BlueprintCallable, Category = "Memory Gallery")
    bool RunDemo();

    UFUNCTION(BlueprintCallable, Category = "Memory Gallery")
    void ReleaseOwnedReferences();

    UFUNCTION(BlueprintPure, Category = "Memory Gallery")
    bool IsObservedLedgerValid() const;

    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = "Memory Gallery")
    FExhibitSnapshot SnapshotOriginal;

    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = "Memory Gallery")
    FExhibitSnapshot SnapshotCopy;

    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = "Memory Gallery")
    FExhibitHandle HandleOriginal;

    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = "Memory Gallery")
    FExhibitHandle HandleCopy;

    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = "Memory Gallery")
    bool bDemoPassed = false;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    UPROPERTY(Transient)
    TObjectPtr<UExhibitLedger> LedgerPrimary = nullptr;

    UPROPERTY(Transient)
    TObjectPtr<UExhibitLedger> LedgerAlias = nullptr;

    UPROPERTY(Transient)
    TObjectPtr<UExhibitLedger> LedgerIndependent = nullptr;

    UPROPERTY(Transient)
    TWeakObjectPtr<UExhibitLedger> WeakObserver;

    TUniquePtr<FExhibitScratch> Scratch;
};
```

Ba điểm đọc header:

1. `SnapshotOriginal` là giá trị nằm trong Actor, không phải con trỏ tới một snapshot UObject.
2. `HandleCopy` cũng là giá trị, nhưng có một trường là tham chiếu tới sổ.
3. `Scratch` không có `UPROPERTY`; nó chỉ quản lý kiểu C++ thuần và không chứa tham chiếu UObject trong ca này.

Khai báo destructor Actor rồi định nghĩa ngoài header giúp `TUniquePtr` được hủy ở nơi kiểu `FExhibitScratch` đã đầy đủ. Đây không phải yêu cầu tạo destructor thủ công để delete các UObject.

### 6.3. Source: phép kiểm chứng và teardown

```cpp
#include "MemoryExhibitBench.h"

#include "UObject/UObjectGlobals.h"

namespace
{
    constexpr int32 MaxVisits = 10000;
    constexpr int32 MaxDelta = 100;
}

struct FExhibitScratch
{
    explicit FExhibitScratch(const FExhibitSnapshot& Source)
        : Working(Source)
    {
        UE_LOG(LogTemp, Display, TEXT("[MemoryGallery] Scratch acquired"));
    }

    ~FExhibitScratch()
    {
        UE_LOG(LogTemp, Display, TEXT("[MemoryGallery] Scratch released"));
    }

    FExhibitScratch(const FExhibitScratch&) = delete;
    FExhibitScratch& operator=(const FExhibitScratch&) = delete;

    FExhibitSnapshot Working;
};

bool UExhibitLedger::Configure(FName InExhibitId, int32 InitialVisits)
{
    if (InExhibitId.IsNone()
        || InitialVisits < 0
        || InitialVisits > MaxVisits)
    {
        return false;
    }

    ExhibitId = InExhibitId;
    Visits = InitialVisits;
    Revision = 0;
    return true;
}

bool UExhibitLedger::TryAddVisits(int32 Delta)
{
    if (ExhibitId.IsNone()
        || Delta < 1
        || Delta > MaxDelta
        || Visits > MaxVisits - Delta
        || Revision == MAX_int32)
    {
        return false;
    }

    Visits += Delta;
    ++Revision;
    return true;
}

FExhibitSnapshot UExhibitLedger::ReadSnapshot() const
{
    FExhibitSnapshot Result;
    Result.ExhibitId = ExhibitId;
    Result.Visits = Visits;
    Result.Revision = Revision;
    return Result;
}

AMemoryExhibitBench::AMemoryExhibitBench()
{
    PrimaryActorTick.bCanEverTick = false;
}

AMemoryExhibitBench::~AMemoryExhibitBench() = default;

void AMemoryExhibitBench::BeginPlay()
{
    Super::BeginPlay();
    RunDemo();
}

bool AMemoryExhibitBench::RunDemo()
{
    ReleaseOwnedReferences();
    WeakObserver.Reset();

    SnapshotOriginal = FExhibitSnapshot();
    SnapshotCopy = FExhibitSnapshot();
    HandleOriginal = FExhibitHandle();
    HandleCopy = FExhibitHandle();

    LedgerPrimary = NewObject<UExhibitLedger>(this);
    LedgerIndependent = NewObject<UExhibitLedger>(this);

    if (!IsValid(LedgerPrimary.Get())
        || !IsValid(LedgerIndependent.Get())
        || !LedgerPrimary->Configure(FName(TEXT("Panel_A")), 10)
        || !LedgerIndependent->Configure(FName(TEXT("Panel_A")), 13))
    {
        UE_LOG(LogTemp, Error, TEXT("[MemoryGallery] Setup rejected"));
        ReleaseOwnedReferences();
        return false;
    }

    SnapshotOriginal = LedgerPrimary->ReadSnapshot();
    SnapshotCopy = SnapshotOriginal;
    SnapshotCopy.Visits += 5;

    const bool bValueCopyOk =
        SnapshotOriginal.Visits == 10
        && SnapshotCopy.Visits == 15
        && SnapshotOriginal.Revision == 0
        && SnapshotCopy.Revision == 0;

    LedgerAlias = LedgerPrimary;
    WeakObserver = LedgerPrimary.Get();

    const bool bSameIdentity =
        LedgerPrimary.Get() == LedgerAlias.Get();

    const bool bAliasUpdateAccepted = LedgerAlias->TryAddVisits(3);
    const FExhibitSnapshot ThroughPrimary = LedgerPrimary->ReadSnapshot();
    const FExhibitSnapshot ThroughAlias = LedgerAlias->ReadSnapshot();

    const bool bAliasOk =
        bSameIdentity
        && bAliasUpdateAccepted
        && ThroughPrimary.Visits == 13
        && ThroughAlias.Visits == 13
        && ThroughPrimary.Revision == 1
        && SnapshotOriginal.Visits == 10;

    const bool bIndependentUpdateAccepted =
        LedgerIndependent->TryAddVisits(2);
    const FExhibitSnapshot Independent =
        LedgerIndependent->ReadSnapshot();

    const bool bIndependentOk =
        LedgerIndependent.Get() != LedgerPrimary.Get()
        && bIndependentUpdateAccepted
        && Independent.Visits == 15
        && LedgerPrimary->ReadSnapshot().Visits == 13;

    HandleOriginal.DisplaySlot = FName(TEXT("Left"));
    HandleOriginal.Ledger = LedgerPrimary;

    HandleCopy = HandleOriginal;
    HandleCopy.DisplaySlot = FName(TEXT("Right"));

    const bool bHandleCopyOk =
        HandleOriginal.DisplaySlot == FName(TEXT("Left"))
        && HandleCopy.DisplaySlot == FName(TEXT("Right"))
        && HandleOriginal.Ledger.Get() == HandleCopy.Ledger.Get();

    HandleOriginal.Ledger = nullptr;
    LedgerPrimary = nullptr;
    LedgerAlias = nullptr;

    const bool bRemainingStrongEdgeOk =
        HandleOriginal.Ledger == nullptr
        && LedgerPrimary == nullptr
        && LedgerAlias == nullptr
        && IsValid(HandleCopy.Ledger.Get())
        && HandleCopy.Ledger->ReadSnapshot().Visits == 13;

    Scratch = MakeUnique<FExhibitScratch>(SnapshotOriginal);
    Scratch->Working.Visits += 2;

    TUniquePtr<FExhibitScratch> MovedScratch = MoveTemp(Scratch);
    const bool bMovedOk =
        !Scratch.IsValid()
        && MovedScratch.IsValid()
        && MovedScratch->Working.Visits == 12
        && SnapshotOriginal.Visits == 10;

    Scratch = MoveTemp(MovedScratch);

    bDemoPassed =
        bValueCopyOk
        && bAliasOk
        && bIndependentOk
        && bHandleCopyOk
        && bRemainingStrongEdgeOk
        && bMovedOk;

    UE_LOG(
        LogTemp,
        Display,
        TEXT("[MemoryGallery] Values=%d Alias=%d Independent=%d ")
        TEXT("Handle=%d StrongEdge=%d Move=%d"),
        static_cast<int32>(bValueCopyOk),
        static_cast<int32>(bAliasOk),
        static_cast<int32>(bIndependentOk),
        static_cast<int32>(bHandleCopyOk),
        static_cast<int32>(bRemainingStrongEdgeOk),
        static_cast<int32>(bMovedOk));

    const int32 FinalAVisits = IsValid(HandleCopy.Ledger.Get())
        ? HandleCopy.Ledger->ReadSnapshot().Visits
        : -1;
    const int32 FinalScratchVisits = Scratch.IsValid()
        ? Scratch->Working.Visits
        : -1;

    UE_LOG(
        LogTemp,
        Display,
        TEXT("[MemoryGallery] Snapshot=%d Copy=%d A=%d B=%d Scratch=%d"),
        SnapshotOriginal.Visits,
        SnapshotCopy.Visits,
        FinalAVisits,
        Independent.Visits,
        FinalScratchVisits);

    return bDemoPassed;
}

void AMemoryExhibitBench::ReleaseOwnedReferences()
{
    bDemoPassed = false;

    Scratch.Reset();

    HandleOriginal.Ledger = nullptr;
    HandleCopy.Ledger = nullptr;

    LedgerAlias = nullptr;
    LedgerPrimary = nullptr;
    LedgerIndependent = nullptr;

    UE_LOG(
        LogTemp,
        Display,
        TEXT("[MemoryGallery] Owned references released; GC time unspecified"));
}

bool AMemoryExhibitBench::IsObservedLedgerValid() const
{
    return WeakObserver.IsValid();
}

void AMemoryExhibitBench::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    ReleaseOwnedReferences();
    WeakObserver.Reset();
    Super::EndPlay(EndPlayReason);
}
```

### 6.4. Vì sao ví dụ không dùng constructor UObject để truyền dữ liệu?

`Configure` tách dữ liệu phiên thử nghiệm khỏi constructor mặc định. Sau khi `NewObject` trả về, Actor cung cấp mã hiện vật và số lượt ban đầu. Không chuyển sang cách `new UExhibitLedger(...)` chỉ để truyền tham số.

Hàm `Configure` trong ca này là API C++ phục vụ tạo fixture, không công khai thành node Blueprint. Đối với sản phẩm thật, có thể cần thêm ràng buộc “chỉ configure một lần” hoặc tạo factory của hệ thống. Không suy ra từ ví dụ rằng mọi hệ thống đều nên cho phép reset sổ tùy lúc.

### 6.5. Vì sao TryAddVisits kiểm tra trước khi cộng?

Với `Visits = 9.950`, cộng 60 phải bị từ chối; cộng 50 được chấp nhận. Kiểm tra `Visits > MaxVisits - Delta` sau khi xác nhận miền của `Delta` tránh thực hiện một phép cộng vượt miền rồi mới sửa hậu quả.

Nếu `Delta = 0`, thao tác không được chấp nhận và không tăng revision. Hàm không dùng `Clamp` để âm thầm biến đầu vào sai thành thao tác khác. Hợp đồng này giúp người kiểm thử phân biệt “đã thay đổi dữ liệu” với “yêu cầu bị từ chối”.

Snapshot là dữ liệu rời nên có thể bị người giữ nó sửa thành số không hợp lệ. Việc nhận lại snapshot từ bên ngoài phải có bước kiểm tra riêng; bài này không đưa snapshot đã sửa trở lại sổ.

## 7. Đọc từng phép chứng minh

### 7.1. Sao chép giá trị: một ảnh chụp không phải subscription

Sau:

```cpp
SnapshotOriginal = LedgerPrimary->ReadSnapshot();
SnapshotCopy = SnapshotOriginal;
SnapshotCopy.Visits += 5;
```

kỳ vọng là `SnapshotOriginal.Visits = 10`, `SnapshotCopy.Visits = 15`.

Ảnh chụp cũ không tự cập nhật khi sổ thay đổi. Đây chính là tính chất cần có cho đối chiếu trước và sau. Nếu giao diện muốn số liệu hiện tại, nó phải yêu cầu ảnh chụp mới hoặc tham gia một cơ chế cập nhật được thiết kế riêng.

Điểm tinh tế: snapshot copy có revision 0 nhưng visits 15. Nó là dữ liệu thử nghiệm đã chỉnh riêng, không phải chứng cứ sổ từng ở trạng thái đó. Tên biến và luồng dữ liệu phải ngăn việc vô tình coi nó là báo cáo chính thức của sổ.

### 7.2. Alias: hai đường truy cập, một trạng thái

Sau:

```cpp
LedgerAlias = LedgerPrimary;
LedgerAlias->TryAddVisits(3);
```

cả primary và alias đọc thấy 13. Revision của sổ A là 1. Việc gọi hàm qua tên biến nào không thay đổi đối tượng nhận lời gọi.

Ở đây có hai property mạnh cùng giữ một mục tiêu. Không diễn giải chúng như hai “bản sao sổ đã đồng bộ”. Không có luồng đồng bộ nào cả: chỉ có một sổ được truy cập qua hai tham chiếu.

### 7.3. Hai instance: giống khóa không có nghĩa giống danh tính

`LedgerIndependent` được tạo bằng lần `NewObject` riêng. Mã cố ý gán cho B cùng `Panel_A` để tách hai khái niệm:

- Khóa nghiệp vụ có thể bằng nhau vì fixture cho phép.
- Con trỏ đối tượng khác nhau vì đây là hai instance đang cùng tồn tại.

B nhận thêm 2, từ 13 thành 15. A vẫn là 13. Nếu dùng alias thay cho lần tạo thứ hai, thay đổi B sẽ thực ra sửa A và phép kiểm chứng độc lập sẽ thất bại.

Tạo đối tượng mới cũng không tự tạo bản sao nghiệp vụ đầy đủ. Trong ví dụ, `Configure` khởi tạo các trường đã nêu. Nếu sổ thực tế có lịch sử, quyền truy cập hoặc liên kết khác, phải xác định chính sách clone thay vì gán con trỏ.

### 7.4. Struct chứa UObject: copy vỏ, không clone mục tiêu

`HandleCopy = HandleOriginal` chép nhãn và trường tham chiếu. Đổi `HandleCopy.DisplaySlot` sang `Right` không đổi nhãn `Left` của handle gốc. Nhưng hai trường `Ledger` vẫn chỉ vào A.

Tiếp theo:

```cpp
HandleOriginal.Ledger = nullptr;
LedgerPrimary = nullptr;
LedgerAlias = nullptr;
```

không xóa trường `HandleCopy.Ledger`. Đây là cạnh mạnh còn lại do Actor giữ tới A trong cấu hình của ca. Kiểm tra đọc được 13 từ cạnh này không cần đợi hay ép một lần GC.

Không suy rộng thành “mọi struct có pointer đều giữ UObject sống”. Cần kiểm tra cả trường reflected lẫn nơi chứa instance struct như đã vẽ ở sơ đồ.

### 7.5. Plain C++: cấm copy vẫn không thành UObject

`FExhibitScratch` không có `USTRUCT`, không có `GENERATED_BODY` và không kế thừa `UObject`. Bài chủ động xóa copy constructor/copy assignment. Kiểu này không copy được, nhưng vẫn là đối tượng C++ thuần.

Nó chứa một snapshot làm vùng nháp. Tăng visits trong scratch từ 10 lên 12 không sửa snapshot nguồn. Destructor ghi log khi vòng đời C++ của scratch kết thúc; không chờ GC quyết định xử lý scratch.

Đây là ví dụ RAII nhỏ nhất để nhìn thấy ranh giới sở hữu. Trong hệ thống lớn hơn, một lớp RAII có thể quản lý buffer hoặc tài nguyên C++ khác, nhưng không nên thêm tệp hay kết nối thật chỉ để chứng minh sự khác biệt của bài.

### 7.6. Move chủ sở hữu: không nhân bản đối tượng được sở hữu

`MoveTemp(Scratch)` cho phép chuyển quyền sở hữu sang `MovedScratch`. Sau phép chuyển, mã kiểm tra nguồn rỗng và đích hợp lệ. Sau đó quyền sở hữu được chuyển lại vào thành viên `Scratch`.

Không thực hiện:

```cpp
// Khong hop le: TUniquePtr khong cho copy chu so huu.
TUniquePtr<FExhibitScratch> SecondOwner = Scratch;
```

Đoạn trên chỉ minh họa lỗi thiết kế và **không thuộc source cần build**. Cũng không tạo smart pointer thứ hai từ `Scratch.Get()`; như vậy sẽ tạo hai chủ sở hữu hủy cùng một đối tượng.

## 8. Quy trình thao tác và kết quả kỳ vọng

### 8.1. Tạo một level kiểm chứng riêng

1. Thêm hai tệp C++ và xác nhận dependency của dự án thực hành.
2. Thực hiện build bằng quy trình C++ của dự án. Nếu thêm kiểu reflected mới, đóng Editor và build đầy đủ là phương án dễ phân tích hơn việc dựa vào một phiên Live Coding cũ.
3. Nếu build báo lỗi, xử lý lỗi đầu tiên trong log trước; chưa được coi bảng kết quả dưới đây là đã xác nhận.
4. Mở level thử trống, đặt đúng một instance `AMemoryExhibitBench`.
5. Chạy Play In Editor. Actor gọi `RunDemo` từ `BeginPlay`; không cần Tick.
6. Xem Output Log và kiểm tra instance runtime, không kiểm tra Class Default Object.
7. Có thể tạo Blueprint con để gọi `RunDemo`, `ReleaseOwnedReferences` và `IsObservedLedgerValid` từ một giao diện thử nghiệm. Không bắt buộc làm UI để hiểu phép đối chiếu.
8. Kết thúc Play; xem nhánh teardown. Không dùng thời điểm dừng Play để suy ra chu kỳ thu hồi UObject trong một bản phát hành.

Bài này chưa thực hiện các bước chạy Editor ở trên. Người học phải ghi lại phiên bản engine, target build, lỗi nếu có và log quan sát thực tế.

### 8.2. Bảng trạng thái tính theo mã

| Mốc | Snapshot gốc | Snapshot copy | Sổ A | Sổ B | Scratch |
|---|---:|---:|---:|---:|---:|
| Sau configure và chụp gốc | 10, rev 0 | Chưa chụp | 10, rev 0 | 13, rev 0 | Chưa tạo |
| Sau sửa snapshot copy | 10, rev 0 | 15, rev 0 | 10, rev 0 | 13, rev 0 | Chưa tạo |
| Sau cộng qua alias | 10, rev 0 | 15, rev 0 | 13, rev 1 | 13, rev 0 | Chưa tạo |
| Sau cập nhật B riêng | 10, rev 0 | 15, rev 0 | 13, rev 1 | 15, rev 1 | Chưa tạo |
| Sau tạo scratch và move hai chiều | 10, rev 0 | 15, rev 0 | 13, rev 1 | 15, rev 1 | 12, rev 0 |
| Sau ReleaseOwnedReferences | Giá trị lịch sử còn trong Actor | Giá trị lịch sử còn trong Actor | Không còn cạnh mạnh do bàn giữ | Không còn cạnh mạnh do bàn giữ | Đã reset chủ sở hữu |

Cột sổ sau release không ghi “đã bị GC xóa”. Đó không phải dữ kiện được kiểm chứng bởi việc gán null. Weak pointer có thể còn hợp lệ trong một khoảng thời gian sau khi bỏ tham chiếu mạnh; khoảng đó không phải hợp đồng để tiếp tục sử dụng sổ.

### 8.3. Dạng log kỳ vọng, không phải bản chạy đã thu được

```text
[MemoryGallery] Owned references released; GC time unspecified
[MemoryGallery] Scratch acquired
[MemoryGallery] Values=1 Alias=1 Independent=1 Handle=1 StrongEdge=1 Move=1
[MemoryGallery] Snapshot=10 Copy=15 A=13 B=15 Scratch=12
```

Dòng release đầu tiên đến từ việc dọn trạng thái trước mỗi lần chạy. Khi gọi release sau một lần chạy đã tạo scratch, nhánh RAII dự kiến ghi:

```text
[MemoryGallery] Scratch released
[MemoryGallery] Owned references released; GC time unspecified
```

Không yêu cầu tên instance UObject, địa chỉ con trỏ hay thứ tự log của toàn bộ engine cố định giữa các lần Play. Chỉ kiểm tra các dữ kiện nghiệp vụ và sở hữu do ca quy định.

### 8.4. Kiểm chứng chạy lại

Gọi `RunDemo` hai lần. Mỗi lần bắt đầu bằng giải phóng tham chiếu của lần trước và reset weak observer trước khi tạo bộ sổ mới. Kết quả kỳ vọng của fixture vẫn là bộ số 10, 15, 13, 15, 12.

Điều này không có nghĩa đối tượng cũ đã được thu hồi trước khi lần mới bắt đầu. Hai thế hệ đối tượng có thể cùng tồn tại vật lý một thời gian. Mã không cần truy cập thế hệ cũ, không giữ raw pointer cũ và không so sánh địa chỉ qua nhiều thế hệ.

Gọi `ReleaseOwnedReferences` hai lần liên tiếp phải an toàn theo hợp đồng của hàm: reset một unique pointer rỗng và gán null các trường đã null không nhân đôi thao tác hủy scratch. `bDemoPassed` bị đặt false để trạng thái giao diện không quảng bá “demo hiện còn đầy đủ” sau khi đã dọn.

### 8.5. Phiếu chứng cứ: tách kết quả kỳ vọng khỏi quan sát

Đầu ra của ca không chỉ là hai tệp source: còn cần một phiếu đối chiếu gắn với phiên chạy cụ thể. Bảng dưới là phiếu **chưa chạy**, không phải báo cáo thành công. `NOT RUN` nghĩa là chưa có quan sát thực tế; không được đọc cột kỳ vọng như log đã thu được.

| Cổng nghiệm thu | Dữ kiện phải đối chiếu khi chạy | Quan sát hiện có |
|---|---|---|
| Build/UHT | Header generated hợp lệ; module có đủ dependency; không có lỗi build | NOT RUN |
| Giá trị và alias | Snapshot gốc 10, copy 15; A đọc qua alias là 13, revision 1; snapshot gốc vẫn revision 0 | NOT RUN |
| Instance độc lập và handle | B là instance khác A, B 15; nhãn Left/Right khác nhau, hai trường ledger cùng trỏ A | NOT RUN |
| Cạnh giữ còn lại | Sau null primary, alias và handle gốc, handle copy vẫn là đường mạnh do Actor giữ tới A | NOT RUN |
| RAII và move | Scratch nháp 12, nguồn snapshot 10; chủ sở hữu nguồn rỗng sau move; release reset chủ sở hữu hiện tại | NOT RUN |
| Biên cập nhật | Hai fixture mới 9.950: delta 60 bị từ chối không tăng revision; delta 50 được nhận | NOT RUN |
| Chạy lại và teardown | Lần mới dùng fixture mới; release lặp an toàn; không truy cập thế hệ cũ, không đặt hạn thu hồi UObject | NOT RUN |

Người chạy cần ghi phiên bản UE đầy đủ, target/configuration, level, các bước đã làm và log/lỗi thực tế bên cạnh từng cổng. Nếu build thất bại thì đánh dấu cổng đầu là FAIL kèm lỗi đầu tiên, giữ các cổng cần runtime ở NOT RUN; chỉ đánh PASS cho cổng đã có chứng cứ tương ứng. Ca biên cần setup riêng, không chèn delta 60 vào sổ A của `RunDemo` rồi so với bảng số cố định. Sau teardown chỉ xác nhận các đường mạnh do bàn giữ đã được dọn; không đổi quan sát weak còn hợp lệ thành kết luận leak hoặc thời hạn GC.

## 9. Teardown: tách ba sự kiện thường bị nhập làm một

### 9.1. Dừng sử dụng về mặt nghiệp vụ

Khi bàn kiểm chứng không cần sổ, code ngừng phát sinh thao tác và bỏ các đường giữ của nó. Trong ca không có timer hoặc delegate ngoài Actor; vì vậy teardown không phải gỡ thêm callback.

Nếu sau này bổ sung timer, subscription hoặc tác vụ bất đồng bộ, phải hủy hoặc vô hiệu hóa chúng theo hợp đồng riêng trước khi cho phép callback truy cập lại trạng thái đã dọn. Thêm một `nullptr` check cuối hàm không thay thế thiết kế vòng đời.

### 9.2. Hủy đối tượng C++ do unique pointer sở hữu

`Scratch.Reset()` kết thúc sở hữu scratch hiện tại và gọi destructor C++ của nó trong thao tác reset thông thường. Đây là vị trí có thể gắn việc trả tài nguyên cần tính xác định của lớp C++ này.

Không chuyển trách nhiệm đó sang một destructor UObject chỉ vì bên ngoài có Actor. Cũng không suy ra rằng mọi shutdown, crash hoặc kết thúc tiến trình đều đảm bảo cùng một chuỗi log như luồng thực thi bình thường của bài.

### 9.3. Thu hồi UObject do GC quản lý

Sau khi bỏ các đường mạnh, sổ không còn được bàn này giữ sống. Khả năng thu hồi còn phụ thuộc những tham chiếu khác và hoạt động của engine. Mã không gọi `delete`, không gọi `BeginDestroy` và không ép GC để đạt một mốc thời gian giả tạo.

`EndPlay` là nơi bài chủ động bỏ các quan hệ gameplay của Actor. Nó không đồng nghĩa destructor C++ của Actor hay mọi UObject con đã chạy tại cùng thời điểm. Bài cũng không dùng một property mạnh để hứa Actor/Component không thể bị hệ thống gameplay chủ động kết thúc.

### 9.4. Thứ không nên dùng làm tiêu chí pass

- “Sau đúng hai frame weak pointer phải invalid.”
- “Sau khi gán null destructor UObject phải log ngay.”
- “Outer là Actor nên khỏi cần giữ tham chiếu reflected.”
- “Có `TArray` ở đâu đó nên GC tự tìm được mọi phần tử trong mọi ngữ cảnh.”
- “`IsValid` trên một raw pointer đã treo là cách sửa vòng đời.”
- “Mỗi UObject tương ứng một tài nguyên phải được giải phóng đúng thời điểm người dùng bấm nút.”

Thay vào đó, tiêu chí pass của bài là đồ thị tham chiếu rõ ràng, không truy cập sau release, dữ liệu sao chép đúng và tài nguyên C++ được reset đúng chủ sở hữu.

## 10. Lỗi thường gặp và cách sửa

| Cách làm sai | Biểu hiện / hệ quả | Nguyên nhân | Cách sửa trong ca này |
|---|---|---|---|
| Gán `LedgerAlias = LedgerPrimary` rồi gọi đó là clone | Sửa alias làm primary thay đổi | Hai biến chứa tham chiếu tới cùng instance, không có thao tác tạo sổ mới | Đặt tên alias; nếu cần instance riêng, tạo sổ mới và khởi tạo theo hợp đồng |
| Dùng UObject cho mọi ảnh chụp | Trạng thái “trước thao tác” tiếp tục đổi cùng sổ | Báo cáo giữ tham chiếu tới dữ liệu sống thay vì số liệu của một mốc | Trả `FExhibitSnapshot` chỉ chứa dữ liệu cần chụp |
| Cho rằng `USTRUCT` copy luôn độc lập hoàn toàn | Hai handle có cùng ledger dù nhãn khác | Copy từng thành viên không tự clone mục tiêu của trường con trỏ | Phân tích từng trường; tách dữ liệu snapshot khỏi handle |
| Giữ UObject dài hạn trong raw pointer không được truy vết | Engine không thấy đường cần giữ; có thể thành tham chiếu không an toàn | Biến C++ đó không tạo cạnh mạnh trong đồ thị GC đang thiết kế | Giữ bằng property `TObjectPtr` trên đối tượng reflected phù hợp |
| Bỏ `UPROPERTY` của trường Actor chứa handle | Đường GC qua struct không còn đúng như sơ đồ | Chỉ trường bên trong được đánh dấu, còn nơi chứa instance đã rời đường truy vết | Khôi phục đường reflected đầy đủ; không chỉ nhìn khai báo kiểu struct |
| Dùng `MakeUnique<UExhibitLedger>` | Trộn cơ chế cấp phát/hủy với UObject | Unique pointer có hợp đồng delete C++ không phù hợp hệ thống UObject | Dùng `NewObject` cho sổ; unique pointer chỉ sở hữu scratch C++ |
| Cố copy `TUniquePtr` | Ý định sở hữu mâu thuẫn; mã copy không hợp lệ | Kiểu chỉ cho một chủ sở hữu, không cung cấp phép copy chia sẻ sở hữu | Move quyền sở hữu hoặc thay thiết kế, không bọc lại raw pointer |
| Gán null primary nhưng quên handle copy | Sổ vẫn được Actor giữ qua đường khác | Xóa một trường không xóa những bản sao tham chiếu khác | Kiểm kê mọi cạnh mạnh và dọn đúng cả handle |
| Gọi `IsObservedLedgerValid` để kết luận đã thu hồi | Giá trị thay đổi tùy trạng thái engine | Observer kiểm tra hợp lệ, không báo việc mọi chủ thể đã buông tham chiếu hay lịch GC | Dùng weak chỉ để kiểm tra trước truy cập; không đặt lịch GC dựa vào nó |
| Làm nhiều việc runtime trong constructor UObject | Trộn thiết lập mặc định với dữ liệu phiên chạy | Constructor còn phục vụ khởi tạo mặc định, không phải điểm nhận fixture của từng phiên | Constructor nhẹ; cấu hình fixture sau khi tạo |
| Dùng cùng tên biến cho snapshot và sổ | Người đọc không biết đâu là dữ liệu lịch sử | Tên che mất sự khác nhau giữa giá trị đã chụp và danh tính đang sống | Tên rõ vai trò: Snapshot, Ledger, Handle, Scratch |
| Chỉ kiểm tra log “pass” mà không xem code | Bỏ sót đường giữ hoặc sửa nhầm nguồn | Một dòng tổng hợp không chỉ ra các cạnh đã dọn hay dữ kiện từng cổng | Đối chiếu từng boolean với một tiêu chí trong hợp đồng |

### 10.1. Ca sửa sai: handle “bỗng” giữ sổ sống

Một thành viên nhóm đã xóa `LedgerPrimary` và `LedgerAlias`, rồi kết luận có memory leak vì sổ chưa biến mất. Trình tự kiểm tra tốt hơn là:

1. Liệt kê mọi trường có thể trỏ đến sổ, không chỉ hai biến có chữ Ledger.
2. Kiểm tra `HandleCopy.Ledger` còn đang là property được truy vết.
3. Xác định cạnh đó còn cần về nghiệp vụ hay đã lỗi thời.
4. Nếu không còn cần, dọn nó ở teardown.
5. Không kết luận leak chỉ từ thời điểm GC chưa thu hồi ngay sau đó.
6. Nếu vẫn nghi ngờ trong dự án thật, điều tra đường tham chiếu và số lượng đối tượng theo vòng đời thực tế bằng công cụ phù hợp; không “chữa” bằng force GC theo mỗi lần bấm nút.

Trong fixture này, cạnh handle copy cố ý tồn tại cho đến release. Nó là hành vi được thiết kế, không phải leak.

### 10.2. Ca sửa sai: value copy làm đổi dữ liệu ngoài dự kiến

Đổi `FExhibitSnapshot` thành struct chứa `TObjectPtr<UExhibitLedger>` rồi giữ nguyên tên “snapshot” sẽ làm người đọc hiểu sai. Bản copy struct vẫn có thể truy cập sổ hiện tại qua con trỏ.

Cách sửa không nhất thiết là tìm một hàm deep copy tổng quát. Trước hết hãy hỏi: ảnh chụp cần giữ **số liệu nào tại thời điểm nào**? Với bài này, đáp án là mã hiện vật, visits và revision. Giữ ba giá trị đó sẽ rõ hơn việc mang cả sổ sống vào dữ liệu lịch sử.

## 11. Câu hỏi tự kiểm tra

Trả lời trước khi mở phần đối chiếu. Không cần chạy Editor để giải thích các câu này.

1. Hai biến cùng trỏ một `UExhibitLedger` có tạo ra hai instance không?
2. Vì sao `SnapshotOriginal` vẫn là 10 sau khi sổ A thành 13?
3. Vì sao sửa nhãn handle copy không sửa nhãn handle gốc, nhưng hai handle vẫn có thể sửa cùng một sổ?
4. Một instance `USTRUCT` đặt trong `TUniquePtr` có tự trở thành UObject được GC quản lý không?
5. `UPROPERTY` nằm trong khai báo struct có đủ để mọi instance struct trở thành root không?
6. Sau `Scratch.Reset()` và sau `LedgerPrimary = nullptr`, sự kiện nào có thể mô tả là hủy C++ xác định trong luồng bình thường của bài?
7. Bàn đã xóa primary, alias và handle gốc. Vì sao A vẫn đọc được qua handle copy?
8. `WeakObserver.IsValid() == true` ngay sau release có chứng minh weak pointer giữ sống mục tiêu không?
9. `Transient` ở các trường runtime có nghĩa là dữ liệu tự động được ghi save game không?
10. Hai sổ có cùng `ExhibitId` và cùng visits có bắt buộc bằng nhau về danh tính không?

<details>
<summary>Đối chiếu tự kiểm tra</summary>

1. Không. Gán con trỏ tạo alias đến instance có sẵn.
2. Snapshot là giá trị được trả về ở mốc trước cập nhật, không phải liên kết cập nhật trực tiếp.
3. Nhãn là một trường giá trị được chép; trường ledger là tham chiếu được chép đến cùng mục tiêu.
4. Không. Nó vẫn là dữ liệu struct; cơ chế sở hữu vùng chứa do C++ quyết định.
5. Không. Phải xem nơi chứa instance và đường reflected có được GC đi tới hay không.
6. Reset unique pointer đang sở hữu scratch gọi destructor C++ của scratch. Gán null một property sổ chỉ bỏ một đường tham chiếu, không hứa hủy sổ ngay.
7. `HandleCopy` là property trên Actor và trường `Ledger` của nó vẫn là đường mạnh được reflected trong ca.
8. Không. Mục tiêu có thể chưa được GC thu hồi hoặc còn đường mạnh khác.
9. Không. Trong ví dụ nó đánh dấu trạng thái runtime không được lưu theo cơ chế serialization thông thường của property; save game cần thiết kế riêng.
10. Không. Bằng dữ liệu nghiệp vụ không đồng nghĩa cùng instance. Fixture có hai lần tạo sổ riêng.

</details>

## 12. Bài thực hành độc lập

Các bài dưới đây dùng dữ liệu riêng, không cộng dồn trạng thái giữa các bài. Có thể giải bằng cách đọc mã và tính tay trước; nếu triển khai, ghi rõ kết quả quan sát thay vì điền trước chữ “đã chạy”.

### Bài 1: chụp hai mốc của một sổ

Một sổ C được configure với `ExhibitId = Panel_C`, visits 20, revision 0. Tạo snapshot X. Tạo alias đến C rồi gọi `TryAddVisits(4)`. Tạo snapshot Y sau lời gọi. Sau đó sửa riêng `X.Visits = 7`.

Yêu cầu:

- Cho biết visits/revision của C, X và Y cuối chuỗi.
- Nêu thao tác nào tác động tới danh tính dùng chung.
- Đề xuất tên biến giúp tránh nhầm X là số liệu hiện hành.

### Bài 2: hai handle, một mục tiêu

Actor đang giữ hai property `First` và `Second` kiểu `FExhibitHandle`. `First.Ledger` trỏ đến sổ D có visits 30. Thực hiện:

```text
Second = First
Second.DisplaySlot = Bottom
First.Ledger = null
Second.Ledger.TryAddVisits(6)
```

Yêu cầu:

- Còn đường mạnh nào do hai handle giữ?
- D có visits bao nhiêu?
- Vì sao không thể kết luận việc gán null ở First đã xóa D?

### Bài 3: kiểm tra biên cập nhật

Bốn ca độc lập, mỗi ca là một sổ mới:

| Ca | Visits ban đầu | Delta |
|---|---:|---:|
| A | 9.950 | 50 |
| B | 9.950 | 60 |
| C | 40 | 0 |
| D | 40 | -2 |

Với mỗi ca, ghi kết quả trả về, visits cuối và revision cuối. Không tự clamp đầu vào; dùng đúng hợp đồng `TryAddVisits`.

### Bài 4: thiết kế bản sao đúng mục đích

Giao diện cần lưu báo cáo “trước khi khách tương tác”, chỉ gồm mã hiện vật, số lượt và revision. Một lập trình viên đề xuất:

```text
Report = HandleOriginal
```

Yêu cầu:

- Chỉ ra dữ liệu nào có nguy cơ tiếp tục trỏ tới trạng thái sống.
- Chọn kiểu khác phù hợp với yêu cầu.
- Nêu một trường hợp khác mà handle lại đúng mục đích hơn snapshot.

### Bài 5: chuyển quyền sở hữu scratch

Có `OwnerA = MakeUnique<FExhibitScratch>(Snapshot)`. Chuyển quyền sở hữu từ A sang B, rồi reset B.

Yêu cầu:

- Viết hai dòng C++ cho move và reset.
- Mô tả trạng thái A/B sau mỗi thao tác.
- Nêu thời điểm hủy scratch theo C++ trong luồng bình thường.
- Giải thích vì sao không dùng lại mô hình này cho `UExhibitLedger`.

### Bài 6: đánh giá một tuyên bố GC

Một báo cáo thử nghiệm ghi: “Đã gán null primary lúc bấm nút. Sau 0,1 giây weak pointer vẫn valid, vậy GC bị lỗi và Outer giữ object vĩnh viễn.”

Yêu cầu:

- Chỉ ra ít nhất ba suy luận thiếu cơ sở.
- Viết lại tiêu chí nghiệm thu không dựa vào mốc thời gian GC.
- Đưa ra thứ tự kiểm tra các đường tham chiếu của bàn Memory Gallery.

### Bài 7: giá trị nằm ở đâu?

Đánh giá từng phát biểu:

1. “Struct luôn ở stack nên không thể là thành viên heap của một đối tượng.”
2. “Copy struct có pointer luôn clone đối tượng mà pointer chỉ tới.”
3. “Lớp C++ không có reflection vẫn có thể cấm copy.”
4. “Đặt snapshot trong TArray làm snapshot thành UObject.”
5. “Một kiểu có USTRUCT có thể dùng làm trường property của một UObject nếu khai báo hợp lệ.”

Viết lại các phát biểu sai thành câu chính xác và liên hệ với một kiểu trong ca.

<details>
<summary>Đáp án bài 1: chụp hai mốc</summary>

- C: visits 24, revision 1.
- X: visits 7, revision 0, vì X đã được sửa riêng sau khi chụp.
- Y: visits 24, revision 1.
- Lời gọi `TryAddVisits(4)` qua alias tác động tới sổ C dùng chung.
- Việc sửa X chỉ sửa dữ liệu lịch sử cục bộ; ví dụ đặt tên `BeforeInteractionSnapshot` thay vì `CurrentLedger`.
- Y không thay đổi khi X bị sửa vì snapshot của ca không chứa tham chiếu tới một vùng đếm dùng chung.

</details>

<details>
<summary>Đáp án bài 2: handle</summary>

- `First.Ledger` đã null.
- `Second.Ledger` vẫn là property nằm trong struct được Actor giữ bằng property, nên còn một đường mạnh của hai handle tới D.
- Nếu D đã configure hợp lệ, cộng 6 được chấp nhận: visits 36, revision 1.
- Gán null vào một trường chỉ sửa trường đó. Nó không sửa các bản sao trường con trỏ khác, không clone và không ra lệnh hủy D.
- Nếu cần ngừng mọi tương tác, phải dọn cả đường thứ hai hoặc thay đổi hợp đồng dùng chung, không gọi delete lên D.

</details>

<details>
<summary>Đáp án bài 3: biên cập nhật</summary>

| Ca | Kết quả | Visits cuối | Revision cuối |
|---|---|---:|---:|
| A | true | 10.000 | 1 |
| B | false | 9.950 | 0 |
| C | false | 40 | 0 |
| D | false | 40 | 0 |

Ca B bị từ chối vì vượt trần. C và D bị từ chối vì delta không thuộc 1 đến 100. Một thao tác bị từ chối không tăng revision.

</details>

<details>
<summary>Đáp án bài 4: chọn dữ liệu báo cáo</summary>

- `Report.Ledger` vẫn có thể trỏ đến sổ đang thay đổi; copy handle không chụp giá trị visits tại thời điểm copy.
- Dùng `FExhibitSnapshot Report = Ledger->ReadSnapshot()` sau khi đã bảo đảm Ledger hợp lệ.
- Snapshot của ca chỉ mang mã, visits và revision; nó không giữ một đường tới sổ.
- Handle phù hợp khi một ô giao diện cần mở đúng sổ hiện hành để thao tác hoặc đọc lại, đồng thời có một nhãn/slot độc lập. Khi ấy tính dùng chung là yêu cầu, không phải lỗi.
- Tên “Report” không biến handle thành dữ liệu lịch sử. Hợp đồng nằm ở cấu trúc và luồng lấy dữ liệu.

</details>

<details>
<summary>Đáp án bài 5: RAII và move</summary>

```cpp
TUniquePtr<FExhibitScratch> OwnerB = MoveTemp(OwnerA);
OwnerB.Reset();
```

Sau dòng một, A rỗng, B sở hữu scratch cũ; không có scratch thứ hai được tạo bởi move. Sau dòng hai, B rỗng và scratch đã được hủy theo cơ chế unique ownership trong luồng C++ bình thường.

Không chuyển mô hình delete của unique pointer sang `UExhibitLedger`. Sổ thuộc hệ thống UObject; tạo bằng `NewObject` và giữ bằng đường tham chiếu thích hợp, rồi bỏ đường giữ khi xong. Không bọc con trỏ sổ trong unique pointer.

</details>

<details>
<summary>Đáp án bài 6: báo cáo GC</summary>

Ít nhất ba vấn đề:

1. Chỉ null primary chưa chứng minh mọi đường mạnh đã bị bỏ; alias và hai handle phải được kiểm tra.
2. Weak pointer còn hợp lệ không chứng minh nó giữ mục tiêu sống.
3. Mốc 0,1 giây không phải cam kết thu hồi của ca.
4. Outer không phải cơ sở để tuyên bố object sống vĩnh viễn.
5. Chưa có đủ dữ kiện để gọi hành vi là lỗi GC.

Tiêu chí thay thế: sau release, mọi property mạnh do bàn giữ đều null; scratch đã reset; mã không tiếp tục truy cập sổ; không có cam kết thời gian thu hồi.

Thứ tự kiểm tra: primary, alias, handle gốc, handle copy, sổ độc lập, rồi mọi đường giữ mới do người học bổ sung. Với sổ A, `HandleCopy.Ledger` là cạnh cố ý còn lại trước release. Nếu có hệ thống khác giữ sổ, phải bổ sung vào đồ thị thay vì suy đoán.

</details>

<details>
<summary>Đáp án bài 7: nơi lưu và kiểu</summary>

1. Sai. Struct có thể là biến cục bộ, thành viên, phần tử container hoặc được cấp phát động; vị trí lưu không quyết định nó có phải UObject.
2. Sai. Copy struct chép các thành viên theo quy tắc kiểu của chúng. Con trỏ trong handle vẫn chỉ cùng mục tiêu trừ khi có chính sách sao chép riêng.
3. Đúng. `FExhibitScratch` của ca xóa các phép copy.
4. Sai. Container không biến kiểu phần tử thành UObject. `TArray<FExhibitSnapshot>` vẫn chứa các giá trị snapshot.
5. Đúng. Trong ca, `HandleOriginal`, `HandleCopy` và hai snapshot đều là property struct trên Actor. Cần phân biệt khai báo kiểu struct ở phạm vi phù hợp với việc dùng instance struct làm thành viên.

</details>

## 13. Checklist nghiệm thu và áp dụng vào dự án

### Khi khai báo kiểu

- [ ] Đã xác định cần danh tính dùng chung hay chỉ cần một gói dữ liệu.
- [ ] Đã ghi rõ phép copy được phép, bị cấm hay cần chính sách riêng.
- [ ] Không lấy tiền tố `F`/`U` thay cho phân tích vòng đời.
- [ ] Không mô tả `USTRUCT` là “chỉ nằm trên stack”.
- [ ] Những trường reflected dùng đúng kiểu mà UHT hỗ trợ.

### Khi giữ tham chiếu

- [ ] UObject sống dài hạn có đường giữ được thiết kế rõ, không chỉ có một raw pointer tình cờ tồn tại.
- [ ] Nếu đường đi qua struct, đã kiểm tra cả trường bên trong lẫn nơi chứa struct.
- [ ] Đã phân biệt observer yếu với tham chiếu giữ sống.
- [ ] Không dùng Outer làm lý do bỏ hợp đồng giữ tham chiếu.
- [ ] Không dùng unique/shared pointer C++ thông thường để delete UObject.

### Khi chụp dữ liệu và dọn trạng thái

- [ ] Snapshot chỉ chứa dữ liệu cần chụp hoặc ghi rõ trường nào còn chia sẻ mục tiêu.
- [ ] Báo cáo trước/sau không vô tình mang sổ sống.
- [ ] Teardown liệt kê mọi cạnh mạnh, bao gồm trường nằm trong struct.
- [ ] Tài nguyên C++ được trả bằng chủ sở hữu RAII đúng chỗ.
- [ ] Không hứa GC hủy UObject vào một số frame/giây cố định.
- [ ] Log kỳ vọng và log đã chạy được ghi tách biệt.

## 14. Tài liệu tham khảo chính thức

Các liên kết dưới đây cố định bộ tài liệu Unreal Engine 5.6. Ví dụ Memory Gallery là thiết kế thực hành riêng của bài, không phải mã mẫu được Epic chứng nhận hay kết quả chạy đã được xác nhận.

1. [Epic Games: Objects](https://dev.epicgames.com/documentation/en-us/unreal-engine/objects-in-unreal-engine?application_version=5.6) — quy cách UObject, reflection và ranh giới với kiểu giá trị.
2. [Epic Games: UObject Instance Creation](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-objects-in-unreal-engine?application_version=5.6) — ý nghĩa tạo instance bằng `NewObject` và tham số Outer.
3. [Epic Games: Object Pointers](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6) — lựa chọn giữa property mạnh, tham chiếu yếu và các loại con trỏ UObject.
4. [Epic Games: Structs](https://dev.epicgames.com/documentation/en-us/unreal-engine/structs-in-unreal-engine?application_version=5.6) — khai báo reflected struct và thuộc tính của kiểu dữ liệu.
5. [Epic Games: Unreal Smart Pointer Library](https://dev.epicgames.com/documentation/en-us/unreal-engine/smart-pointers-in-unreal-engine?application_version=5.6) — unique ownership, move và việc tách thư viện này khỏi hệ thống UObject.
6. [Epic Games: Unreal Object Handling](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-object-handling-in-unreal-engine?application_version=5.6) — các khả năng engine cung cấp khi lớp, trường và hàm được khai báo đúng.

**Kết luận:** Hãy dùng snapshot để giữ điều đã quan sát, handle để liên hệ tới điều đang sống, UObject khi cần danh tính trong hệ thống đối tượng của Unreal, và RAII cho tài nguyên C++ có chủ sở hữu xác định. Mỗi lựa chọn phải đi kèm câu trả lời rõ ràng cho hai câu: “copy cái gì?” và “ai kết thúc vòng đời?”.
