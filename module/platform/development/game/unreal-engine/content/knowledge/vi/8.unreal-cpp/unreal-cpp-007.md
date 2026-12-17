# Dùng TArray, TMap, TSet cùng FName, FString và FText trong mã gameplay

> **Trọng tâm:** Chọn container theo quan hệ dữ liệu, chọn kiểu văn bản theo ý nghĩa, rồi giữ đúng các bất biến khi thay đổi trạng thái. Bài này xây một sổ đăng ký hiện vật cho phòng triển lãm ảo bằng C++ thuần của Unreal. **Nguyên tắc cốt lõi:** thứ tự trưng bày, tra cứu theo mã, tính duy nhất của tiến độ và lịch sử lần xem đầu là bốn quan hệ riêng; không suy quan hệ này từ thứ tự duyệt của quan hệ khác.

## Mục tiêu học tập

Sau bài, bạn có thể:

1. Tách thứ tự, tra cứu và tính duy nhất thành các cấu trúc phù hợp.
2. Dùng FName làm mã, FString làm diagnostic và FText cho nhãn bản địa hóa.
3. Nạp dữ liệu có kiểm tra trước commit, ghi nhận lần xem đầu và xóa nhất quán.
4. Giới hạn vòng đời pointer/reference/iterator; lấy bản sao hoặc tra cứu lại sau mutation.
5. Kiểm tra artifact với đầu vào, expected và observed tách biệt.

## 1. Bối cảnh và phạm vi

Cần biết class/struct C++, const, tham chiếu, con trỏ có thể null và cách tạo Actor C++ trong Unreal. Ví dụ dùng API thông dụng của UE5; đối chiếu phiên bản Engine và tên module của project khi tích hợp.

Bài không triển khai Blueprint containers, allocator tùy biến, replication, save game, tải asset bất đồng bộ hoặc UMG hoàn chỉnh. Đây là thiết kế native C++ về nghĩa dữ liệu và ownership, không phải chuyển từng node Blueprint sang C++.

**Tình trạng kiểm chứng:** artifact chưa được build, chạy PIE, automation test hoặc đo hiệu năng trong bài. Log dưới đây là **kỳ vọng**, không phải bằng chứng thực nghiệm.

## 2. Bài toán: sổ đăng ký cho phòng triển lãm ảo

Người thiết kế quy định thứ tự các biển giới thiệu; người chơi được xem hiện vật theo thứ tự khác. Gameplay cần tra mã, chống ghi nhận lần xem đầu bị trùng và hiển thị nhãn theo ngôn ngữ người chơi.

| Vị trí | Mã nội bộ | Nhãn nguồn tiếng Việt | Thời gian tối thiểu |
| --- | --- | --- | ---: |
| 0 | `exhibit.orrery` | Mô hình thiên thể | 90 giây |
| 1 | `exhibit.prism` | Lăng kính | 45 giây |
| 2 | `exhibit.fossil` | Hóa thạch | 120 giây |

Thời gian chỉ là metadata kiểm tra dữ liệu. Hàm đánh dấu đã xem **không tự chờ** đủ số giây; bên gọi quyết định tương tác hợp lệ.

Bốn câu hỏi tạo bốn vai trò:

- Biển nào trước? `TArray<FName> DisplayOrder`.
- Mã này có bản ghi nào? `TMap<FName, FExhibitRow> RowsById`.
- Đã xem chưa? `TSet<FName> VisitedIds`.
- Lần xem đầu diễn ra theo thứ tự nào? `TArray<FName> VisitHistory`.

### 2.1. Hợp đồng do ứng dụng quy định

- ID khác `NAME_None`; nhóm nội dung quản lý mã, khuyến nghị chữ thường ASCII có tiền tố `exhibit.`. Không suy mã từ nhãn dịch.
- Label không rỗng theo `FText::IsEmpty()`; đây chưa phải kiểm tra chất lượng hoặc toàn khoảng trắng.
- `MinViewSeconds` nằm trong `[1,600]`.
- Input load có ít nhất một row và không trùng FName. Registry mới tạo hoặc sau khi xóa hết có thể rỗng.
- Load thành công thay catalog và xóa tiến độ; load bị từ chối giữ cả dữ liệu lẫn tiến độ cũ.
- Xem lại không thêm visited/history. Xóa row phải xóa ID khỏi cả order, set và history.

Tính nguyên vẹn này áp dụng cho lỗi kiểm tra dữ liệu được API trả về, không phải bảo đảm phục hồi sau hết bộ nhớ hoặc lỗi tiến trình.

### 2.2. Bất biến sau mỗi thao tác công khai

1. Order và map có cùng số phần tử; các ID trong order duy nhất và đều có row.
2. Mỗi khóa map bằng `Value.Id`.
3. Visited là tập con các ID còn trong catalog.
4. History không trùng và có đúng tập ID của visited, nhưng lưu thứ tự riêng.
5. Truy vấn thiếu khóa không tự tạo row.

Array mã và map có phần dư thừa, đổi lại thứ tự và lookup độc lập. Nếu chỉ có vài row và rất ít lookup, một array bản ghi duy nhất có thể đơn giản hơn. Dùng nhiều cấu trúc nghĩa là phải chịu trách nhiệm duy trì bất biến.

## 3. Chọn container theo quan hệ dữ liệu

### 3.1. TArray giữ dãy có thứ tự

Index có nghĩa trong `[0,Num())`, không phải danh tính lâu dài. Reserve chuẩn bị sức chứa, chưa tạo phần tử; Add thêm cuối. Trong bài, xóa phải giữ thứ tự tương đối của các mã còn lại. Xem [TArray của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/array-containers-in-unreal-engine?application_version=5.6).

```cpp
TArray<FName> Order;
Order.Reserve(3); // Num() vẫn 0.
Order.Add(FName(TEXT("exhibit.orrery")));
Order.Add(FName(TEXT("exhibit.prism")));
Order.Add(FName(TEXT("exhibit.fossil")));
if (Order.IsValidIndex(1))
{
    const FName SecondId = Order[1]; // Bản sao mã.
}
```

Sau khi xóa vị trí 0, vị trí 1 cũ trở thành 0. Một index vẫn trong biên có thể chỉ đến hiện vật khác. Gameplay nên lưu mã rồi tra cứu lại.

### 3.2. TMap giữ khóa–giá trị

Key duy nhất không đồng nghĩa tự báo lỗi nhập trùng: Add cùng key có thể thay value cũ. Find trả pointer có thể null; đừng dùng operator[] cho key tùy ý bị thiếu. Thứ tự duyệt map không phải thứ tự trưng bày. Xem [TMap của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/map-containers-in-unreal-engine?application_version=5.6).

```cpp
const FExhibitRow* Found = RowsById.Find(RequestedId);
if (Found == nullptr)
{
    return false;
}
OutRow = *Found; // Không xuất pointer storage nội bộ.
```

Đây là đoạn minh họa bên trong hàm bool; artifact sau có định nghĩa đầy đủ. Không dùng FindOrAdd cho đường đọc vì nó có chủ đích thêm phần tử thiếu. FindRef cũng không thích hợp nếu giá trị mặc định làm caller nhầm với row tìm thấy.

### 3.3. TSet giữ thành viên duy nhất

Cấu hình mặc định của TSet không lưu các bản sao bằng nhau. Ta dùng Contains để phân biệt lần đầu và lần sau; không dùng thứ tự duyệt set làm chronology. Xem [TSet của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/set-containers-in-unreal-engine).

```cpp
if (VisitedIds.Contains(Id))
{
    return EExhibitVisitResult::AlreadyVisited;
}
VisitedIds.Add(Id);
VisitHistory.Add(Id);
```

Hai dòng thêm thuộc cùng thao tác tuần tự trên game thread; container không tự biết chúng đại diện cùng sự kiện. Bài không cho phép callback chen vào giữa cập nhật và không cung cấp đồng bộ nhiều thread.

Chọn theo nghĩa dữ liệu trước, không tuyên bố map luôn nhanh hơn array. Quy mô, tần suất, locality, bộ nhớ và chi phí snapshot cần đo riêng nếu trở thành vấn đề.

## 4. FName, FString, FText: chọn theo ý nghĩa

### 4.1. FName cho mã

Dùng FName cho mã do nhóm nội dung kiểm soát, ví dụ `exhibit.prism`. So sánh tên thông thường không phân biệt hoa thường; không dùng `EXHIBIT.PRISM` để chỉ hiện vật thứ hai. `NAME_None` là giá trị tên, không phải nullptr. Xem [FName của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/fname-in-unreal-engine?application_version=5.6).

Chính sách chữ thường giúp đọc dữ liệu nhưng không tạo ra ngữ nghĩa so sánh của engine. Artifact chỉ kiểm tra None và trùng, chưa triển khai parser tiền tố/bảng ký tự. Nếu nhận dữ liệu ngoài, kiểm tra schema chuỗi trước khi chuyển sang tên. Không đưa dữ liệu tự do liên tục như câu chat vào name pool chỉ vì hàm nhận FName.

Không dùng hash, index nội bộ hoặc thứ tự duyệt map làm ID bên ngoài. Mã nhóm quản lý, localization key và tên asset là các khái niệm khác nhau.

### 4.2. FString cho chuỗi làm việc

Diagnostic ghép dữ kiện bằng FString, không dùng để điều khiển nhánh gameplay bằng cách parse câu log. Printf với %s cần dữ liệu ký tự, thường dùng `*SomeString`; dấu * này không dereference UObject. Xem [FString của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/fstring-in-unreal-engine?application_version=5.6).

```cpp
const FString IdString = Id.ToString();
const FString Diagnostic = FString::Printf(
    TEXT("Unknown exhibit: %s"), *IdString);
UE_LOG(LogTemp, Warning, TEXT("%s"), *Diagnostic);
```

Không lưu con trỏ ký tự sau khi chuỗi bị hủy hoặc thay đổi. Diagnostic cho developer không phải thông báo UI được dịch.

### 4.3. FText cho người chơi

Label và summary dùng FText. Chuyển FName sang text không tự tạo bản dịch; chuyển FText sang FString làm mất thông tin localization. Snapshot sao chép FText trực tiếp, không ToString rồi FromString. Xem [FText của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/ftext-in-unreal-engine?application_version=5.6).

```cpp
#define LOCTEXT_NAMESPACE "GalleryExample"
const FText Label = LOCTEXT("PrismLabel", "Lăng kính");
FFormatNamedArguments Args;
Args.Add(TEXT("Visited"), FText::AsNumber(2));
Args.Add(TEXT("Total"), FText::AsNumber(3));
const FText Summary = FText::Format(
    LOCTEXT("VisitSummary", "{Visited}/{Total} hiện vật đã xem"), Args);
#undef LOCTEXT_NAMESPACE
```

Namespace/key nhận diện nguồn text; source là nội dung gốc. Format dùng placeholder, không ghép mảnh câu theo trật tự cố định. Macro tạo nguồn thu thập được, **không tự dịch**: vẫn cần cấu hình gather, bản dịch, compile và đóng gói culture. Thu hồi LOCTEXT_NAMESPACE cuối file. Xem [Text Localization của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/text-localization-in-unreal-engine?application_version=5.6).

Nguồn trong ví dụ là tiếng Việt; project dùng ngôn ngữ nguồn khác phải cấu hình rõ. Đổi câu dịch hoặc tên asset không được vô tình đổi mã tiến độ.

## 5. Vòng đời pointer, reference và iterator

Find pointer, reference phần tử và iterator nhìn vào storage do container quản lý. Thêm/xóa có thể làm mất hiệu lực địa chỉ phần tử, như lưu ý của [TArray API của Epic](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Core/TArray?application_version=5.8); các trang map/set đã dẫn cũng cảnh báo khả năng di chuyển storage khi phát triển.

Quy ước bảo thủ của artifact:

- Chỉ dùng Find pointer trong đoạn đọc ngắn; không xuất nó khỏi lớp.
- Không giữ qua Add, Remove, Reset, Empty, gán, MoveTemp hoặc lời gọi có thể đổi container liên quan.
- Sau mutation, dùng mã đã sao chép để Find lại hoặc dùng giá trị đã copy trước mutation.
- Không sửa cấu trúc container ngay trong ranged-for duyệt chính nó; thu mã trước rồi sửa lượt riêng.
- Reserve không phải bảo đảm mọi pointer/iterator sẽ sống mãi.

Quy ước này không khẳng định mọi mutation luôn vô hiệu mọi địa chỉ. Sửa một field hiện có khác với thêm phần tử; nhưng API không nên bắt caller phụ thuộc vào chi tiết cấp phát.

```cpp
// Phản ví dụ, không chạy:
const FExhibitRow* Cached = RowsById.Find(Id);
RowsById.Add(OtherId, OtherRow);
// Use(Cached->Label); // Không có hợp đồng còn hiệu lực.
```

Không crash trong ca nhỏ không chứng minh an toàn. Index array cũng có thể còn trong biên nhưng chỉ sang danh tính khác sau xóa.

**Snapshot là ranh giới dữ liệu:** array bản ghi được trả về có storage riêng. Xóa row nguồn không xóa row trong snapshot cũ; đây là dữ liệu cũ có chủ đích, không phải dangling pointer. UI cần cơ chế refresh hoặc giữ ID để hỏi lại.

Artifact chỉ có Name, Text và số nguyên, không chứa UObject. Nếu thêm object pointer, copy struct không tạo bản sao object, không tự giải quyết GC, Destroy hay thread-safety.

## 6. Luồng xử lý và lý do thiết kế

```mermaid
flowchart TD
    A[Nhận catalog ứng viên] --> B{Có bản ghi?}
    B -- Không --> C[Trả diagnostic, giữ trạng thái cũ]
    B -- Có --> D[Tạo map và order tạm]
    D --> E[Đọc một bản ghi]
    E --> F{ID, nhãn, thời gian hợp lệ?}
    F -- Không --> C
    F -- Có --> G{ID đã có trong map tạm?}
    G -- Có --> C
    G -- Không --> H[Thêm row vào map tạm và ID vào order tạm]
    H --> I{Còn bản ghi?}
    I -- Có --> E
    I -- Không --> J[Commit map và order mới]
    J --> K[Xóa tiến độ xem cũ]
    K --> L[Cho phép tra cứu, xem hoặc xóa]
    L --> M{Mã tồn tại và chưa xem?}
    M -- Có --> N[Thêm set và lịch sử lần xem đầu]
    M -- Không --> O[Trả kết quả không thay đổi tiến độ]
```

**Lựa chọn 1: lưu thứ tự riêng.** Tác giả cấp thứ tự qua array đầu vào. Map phục vụ lookup, không được dùng để tái tạo ý định sắp xếp. Đổi lấy một cấu trúc bổ sung, ta kiểm tra được UI với một thứ tự rõ ràng.

**Lựa chọn 2: dựng trạng thái tạm trước commit.** Nếu bản ghi cuối bị trùng, ta không để catalog thật có hai bản ghi đầu rồi dừng. Cách này tốn bộ nhớ tạm và sao chép/move, nhưng lỗi dữ liệu có kết quả dễ hiểu. Không cần engine transaction hoặc undo system cho hợp đồng nhỏ này.

**Lựa chọn 3: chỉ xuất bản sao hoặc kết quả đơn giản.** Nó giảm khả năng bên gọi giữ pointer map qua một lần load. Đổi lại, snapshot có chi phí tạo bản sao; khi quy mô lớn lên, phải đo rồi thiết kế giao diện đọc phù hợp chứ không tự trả reference lâu dài để “tối ưu” thiếu hợp đồng.

**Lựa chọn 4: lỗi có enum riêng, diagnostic có string riêng.** Gameplay phân nhánh theo `Visited`, `AlreadyVisited`, `UnknownExhibit`; không parse câu log. UI nếu cần thông báo cho từng kết quả sẽ ánh xạ sang `FText` riêng.

## 7. Sản phẩm mẫu hoàn chỉnh: Virtual Exhibit Registry

### 7.1. Bố trí tích hợp có kiểm soát

Ví dụ chọn module game tên **GalleryLab**, macro xuất `GALLERYLAB_API`. Nếu module thật có tên khác, thay macro và đường dẫn bằng tên module của bạn. Không tạo một module mới chỉ để chép ví dụ nếu project đã có module game dùng được.

```text
Source/GalleryLab/
  GalleryLab.Build.cs             (module hiện có)
  Public/
    ExhibitRegistry.h
    ExhibitRegistryProbe.h
  Private/
    ExhibitRegistry.cpp
    ExhibitRegistryProbe.cpp
```

Module cần các dependency nền tảng `Core`, `CoreUObject`, `Engine`. Đối chiếu `PublicDependencyModuleNames`/`PrivateDependencyModuleNames` với header công khai hiện có; không ghi đè toàn bộ `Build.cs` hoặc làm mất dependency project đang dùng. Bài không yêu cầu plugin, asset tải ngoài, actor tick hay dữ liệu mạng.

`FExhibitRow` và `FExhibitRegistry` là kiểu C++ native thông thường, **không phải USTRUCT/UObject**. Chúng không tự xuất vào Details Panel, không tự được Blueprint gọi, không có save game hoặc replication. Actor probe mới là lớp phản chiếu dùng `UCLASS`. Chủ đích là làm rõ container và ownership trước khi bọc một API phản chiếu.

### 7.2. `ExhibitRegistry.h`

```cpp
#pragma once

#include "CoreMinimal.h"

struct GALLERYLAB_API FExhibitRow
{
    FName Id = NAME_None;
    FText Label = FText::GetEmpty();
    int32 MinViewSeconds = 0;

    FExhibitRow() = default;

    FExhibitRow(FName InId, const FText& InLabel, int32 InSeconds)
        : Id(InId), Label(InLabel), MinViewSeconds(InSeconds)
    {
    }
};

enum class EExhibitVisitResult : uint8
{
    Visited,
    AlreadyVisited,
    UnknownExhibit
};

class GALLERYLAB_API FExhibitRegistry
{
public:
    // Thành công: thay catalog và xóa toàn bộ tiến độ xem.
    // Lỗi kiểm tra dữ liệu: không thay đổi bất kỳ trạng thái hiện có nào.
    bool LoadCatalog(const TArray<FExhibitRow>& Candidates,
                     FString& OutDiagnostic);

    EExhibitVisitResult MarkVisited(FName Id, FString& OutDiagnostic);
    bool RemoveExhibit(FName Id, FString& OutDiagnostic);

    // Không xuất con trỏ/reference vào map nội bộ.
    bool TryGetRowCopy(FName Id, FExhibitRow& OutRow) const;
    TArray<FExhibitRow> GetOrderedSnapshot() const;
    TArray<FName> GetDisplayOrderCopy() const { return DisplayOrder; }
    TArray<FName> GetVisitHistoryCopy() const { return VisitHistory; }

    int32 GetExhibitCount() const { return RowsById.Num(); }
    int32 GetVisitedCount() const { return VisitedIds.Num(); }
    bool HasVisited(FName Id) const { return VisitedIds.Contains(Id); }

    FText GetVisitSummary() const;
    bool Validate(FString& OutDiagnostic) const;

private:
    TArray<FName> DisplayOrder;
    TMap<FName, FExhibitRow> RowsById;
    TSet<FName> VisitedIds;
    TArray<FName> VisitHistory;
};
```

Không trả `const TArray<FName>&` chỉ vì có `const`: reference vẫn trỏ vào container của registry, và dữ liệu có thể thay đổi sau lời gọi khác. Bản sao mã nhỏ ở API này là quyết định đơn giản để dạy ranh giới sở hữu. `const` ở các hàm đọc thể hiện chúng không sửa registry qua `this`, không tuyên bố an toàn khi thread khác đồng thời sửa.

### 7.3. `ExhibitRegistry.cpp`

```cpp
#include "ExhibitRegistry.h"

#define LOCTEXT_NAMESPACE "GalleryRegistry"

bool FExhibitRegistry::LoadCatalog(
    const TArray<FExhibitRow>& Candidates, FString& OutDiagnostic)
{
    if (Candidates.IsEmpty())
    {
        OutDiagnostic = TEXT("EMPTY_CATALOG");
        return false;
    }

    TMap<FName, FExhibitRow> StagedRows;
    TArray<FName> StagedOrder;
    StagedRows.Reserve(Candidates.Num());
    StagedOrder.Reserve(Candidates.Num());

    for (int32 Index = 0; Index < Candidates.Num(); ++Index)
    {
        const FExhibitRow& Row = Candidates[Index];
        if (Row.Id.IsNone())
        {
            OutDiagnostic = FString::Printf(TEXT("EMPTY_ID index=%d"), Index);
            return false;
        }
        if (Row.Label.IsEmpty())
        {
            OutDiagnostic = FString::Printf(
                TEXT("EMPTY_LABEL id=%s"), *Row.Id.ToString());
            return false;
        }
        if (Row.MinViewSeconds < 1 || Row.MinViewSeconds > 600)
        {
            OutDiagnostic = FString::Printf(
                TEXT("INVALID_SECONDS id=%s value=%d"),
                *Row.Id.ToString(), Row.MinViewSeconds);
            return false;
        }
        if (StagedRows.Contains(Row.Id))
        {
            OutDiagnostic = FString::Printf(
                TEXT("DUPLICATE_ID id=%s"), *Row.Id.ToString());
            return false;
        }

        StagedRows.Add(Row.Id, Row);
        StagedOrder.Add(Row.Id);
    }

    // Từ đây không còn lỗi kiểm tra dữ liệu nào có thể trả false.
    RowsById = MoveTemp(StagedRows);
    DisplayOrder = MoveTemp(StagedOrder);
    VisitedIds.Reset();
    VisitHistory.Reset();
    OutDiagnostic = FString::Printf(
        TEXT("CATALOG_LOADED rows=%d"), RowsById.Num());
    return true;
}

EExhibitVisitResult FExhibitRegistry::MarkVisited(
    FName Id, FString& OutDiagnostic)
{
    if (!RowsById.Contains(Id))
    {
        OutDiagnostic = FString::Printf(
            TEXT("UNKNOWN_EXHIBIT id=%s"), *Id.ToString());
        return EExhibitVisitResult::UnknownExhibit;
    }
    if (VisitedIds.Contains(Id))
    {
        OutDiagnostic = FString::Printf(
            TEXT("ALREADY_VISITED id=%s"), *Id.ToString());
        return EExhibitVisitResult::AlreadyVisited;
    }

    VisitedIds.Add(Id);
    VisitHistory.Add(Id);
    OutDiagnostic = FString::Printf(
        TEXT("VISITED id=%s count=%d"), *Id.ToString(), VisitedIds.Num());
    return EExhibitVisitResult::Visited;
}

bool FExhibitRegistry::RemoveExhibit(FName Id, FString& OutDiagnostic)
{
    if (!RowsById.Contains(Id))
    {
        OutDiagnostic = FString::Printf(
            TEXT("REMOVE_MISSING id=%s"), *Id.ToString());
        return false;
    }

    RowsById.Remove(Id);
    DisplayOrder.Remove(Id);  // Giữ thứ tự tương đối của các mã còn lại.
    VisitedIds.Remove(Id);
    VisitHistory.Remove(Id);
    OutDiagnostic = FString::Printf(
        TEXT("REMOVED id=%s rows=%d visits=%d"),
        *Id.ToString(), RowsById.Num(), VisitedIds.Num());
    return true;
}

bool FExhibitRegistry::TryGetRowCopy(FName Id, FExhibitRow& OutRow) const
{
    const FExhibitRow* Found = RowsById.Find(Id);
    if (Found == nullptr)
    {
        OutRow = FExhibitRow(); // Không để caller đọc lại dữ liệu cũ.
        return false;
    }
    OutRow = *Found;
    return true;
}

TArray<FExhibitRow> FExhibitRegistry::GetOrderedSnapshot() const
{
    TArray<FExhibitRow> Snapshot;
    Snapshot.Reserve(DisplayOrder.Num());
    for (const FName Id : DisplayOrder)
    {
        // Private state phải giữ bất biến: mọi ID trong order đều có row.
        // FindChecked không được dùng cho request tùy ý từ người chơi.
        const FExhibitRow& Row = RowsById.FindChecked(Id);
        Snapshot.Add(Row);
    }
    return Snapshot;
}

FText FExhibitRegistry::GetVisitSummary() const
{
    FFormatNamedArguments Args;
    Args.Add(TEXT("Visited"), FText::AsNumber(VisitedIds.Num()));
    Args.Add(TEXT("Total"), FText::AsNumber(RowsById.Num()));
    return FText::Format(
        LOCTEXT("VisitSummary", "{Visited}/{Total} hiện vật đã xem"), Args);
}

bool FExhibitRegistry::Validate(FString& OutDiagnostic) const
{
    if (DisplayOrder.Num() != RowsById.Num())
    {
        OutDiagnostic = TEXT("INVARIANT_ORDER_COUNT");
        return false;
    }

    TSet<FName> SeenOrder;
    for (const FName Id : DisplayOrder)
    {
        const FExhibitRow* Row = RowsById.Find(Id);
        if (SeenOrder.Contains(Id) || Row == nullptr || Row->Id != Id)
        {
            OutDiagnostic = TEXT("INVARIANT_ORDER_MEMBERSHIP");
            return false;
        }
        SeenOrder.Add(Id); // Sửa set tạm, không sửa map đang đọc.
    }

    for (const TPair<FName, FExhibitRow>& Pair : RowsById)
    {
        if (Pair.Key != Pair.Value.Id || Pair.Key.IsNone())
        {
            OutDiagnostic = TEXT("INVARIANT_ROW_ID");
            return false;
        }
        if (Pair.Value.Label.IsEmpty() || Pair.Value.MinViewSeconds < 1 ||
            Pair.Value.MinViewSeconds > 600)
        {
            OutDiagnostic = TEXT("INVARIANT_ROW_VALUE");
            return false;
        }
    }

    if (VisitHistory.Num() != VisitedIds.Num())
    {
        OutDiagnostic = TEXT("INVARIANT_HISTORY_COUNT");
        return false;
    }

    TSet<FName> SeenHistory;
    for (const FName Id : VisitHistory)
    {
        if (!RowsById.Contains(Id) || !VisitedIds.Contains(Id) ||
            SeenHistory.Contains(Id))
        {
            OutDiagnostic = TEXT("INVARIANT_HISTORY_MEMBERSHIP");
            return false;
        }
        SeenHistory.Add(Id);
    }

    for (const FName Id : VisitedIds)
    {
        if (!RowsById.Contains(Id) || !SeenHistory.Contains(Id))
        {
            OutDiagnostic = TEXT("INVARIANT_VISITED_MEMBERSHIP");
            return false;
        }
    }

    OutDiagnostic = FString::Printf(
        TEXT("INVARIANTS_OK rows=%d visits=%d"),
        RowsById.Num(), VisitedIds.Num());
    return true;
}

#undef LOCTEXT_NAMESPACE
```

Đọc kỹ ba chỗ không giữ cùng một loại tham chiếu:

- `Row` trong vòng nạp là reference vào **Candidates**, còn các thao tác thêm làm trên **StagedRows/StagedOrder** riêng. Ta không làm array ứng viên thay đổi trong vòng đó.
- `Found` trong `TryGetRowCopy` chỉ dùng để sao chép; hàm không gọi mutation của map trước khi dùng nó.
- `Row` trong `GetOrderedSnapshot` là reference map chỉ sống trong một vòng đọc; `Snapshot.Add` thay array kết quả, không phải map nguồn.

`Validate` không sửa chữa dữ liệu hoặc tự gọi lại `LoadCatalog`. Nó giúp phân biệt vi phạm bất biến lập trình với yêu cầu người chơi không hợp lệ. Có thể kiểm tra registry mới tạo với catalog rỗng trước lần load; trạng thái rỗng vẫn nhất quán về cấu trúc, dù `LoadCatalog` từ chối **đầu vào catalog rỗng** theo hợp đồng sản phẩm.

### 7.4. `ExhibitRegistryProbe.h`

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ExhibitRegistryProbe.generated.h"

UCLASS()
class GALLERYLAB_API AExhibitRegistryProbe : public AActor
{
    GENERATED_BODY()

public:
    AExhibitRegistryProbe();

protected:
    virtual void BeginPlay() override;
};
```

Header generated phải là include cuối trong file header có reflection này. Không tạo file `.generated.h` bằng tay. Probe không cần component hiển thị; nó chỉ là điểm gọi có vòng đời rõ ràng để người học xem Output Log. Một instance probe tương ứng một lượt kịch bản; đặt nhiều instance sẽ tạo nhiều chuỗi log.

### 7.5. `ExhibitRegistryProbe.cpp`

```cpp
#include "ExhibitRegistryProbe.h"
#include "ExhibitRegistry.h"

#define LOCTEXT_NAMESPACE "GalleryRegistryProbe"

namespace ExhibitProbe
{
    TArray<FExhibitRow> MakeSeed()
    {
        TArray<FExhibitRow> Rows;
        Rows.Reserve(3);
        Rows.Emplace(FName(TEXT("exhibit.orrery")),
            LOCTEXT("OrreryLabel", "Mô hình thiên thể"), 90);
        Rows.Emplace(FName(TEXT("exhibit.prism")),
            LOCTEXT("PrismLabel", "Lăng kính"), 45);
        Rows.Emplace(FName(TEXT("exhibit.fossil")),
            LOCTEXT("FossilLabel", "Hóa thạch"), 120);
        return Rows;
    }

    FString JoinIds(const TArray<FName>& Ids)
    {
        FString Result;
        for (const FName Id : Ids)
        {
            if (!Result.IsEmpty())
            {
                Result += TEXT(",");
            }
            Result += Id.ToString();
        }
        return Result;
    }

    const TCHAR* ResultCode(EExhibitVisitResult Result)
    {
        switch (Result)
        {
        case EExhibitVisitResult::Visited:
            return TEXT("Visited");
        case EExhibitVisitResult::AlreadyVisited:
            return TEXT("AlreadyVisited");
        case EExhibitVisitResult::UnknownExhibit:
            return TEXT("UnknownExhibit");
        default:
            return TEXT("UnexpectedResult");
        }
    }
}

AExhibitRegistryProbe::AExhibitRegistryProbe()
{
    PrimaryActorTick.bCanEverTick = false;
}

void AExhibitRegistryProbe::BeginPlay()
{
    Super::BeginPlay();
    FExhibitRegistry Registry;
    FString Diagnostic;
    if (!Registry.LoadCatalog(ExhibitProbe::MakeSeed(), Diagnostic))
    {
        UE_LOG(LogTemp, Error, TEXT("PROBE_BLOCKED %s"), *Diagnostic);
        return;
    }
    UE_LOG(LogTemp, Display, TEXT("LOAD %s"), *Diagnostic);
    UE_LOG(LogTemp, Display, TEXT("ORDER %s"),
        *ExhibitProbe::JoinIds(Registry.GetDisplayOrderCopy()));

    const TArray<FExhibitRow> BeforeSnapshot = Registry.GetOrderedSnapshot();
    const FName PrismId(TEXT("exhibit.prism"));
    const FName OrreryId(TEXT("exhibit.orrery"));
    const FName UnknownId(TEXT("exhibit.unknown"));

    const auto LogVisit = [&Registry, &Diagnostic](FName Id)
    {
        const EExhibitVisitResult Result = Registry.MarkVisited(Id, Diagnostic);
        UE_LOG(LogTemp, Display, TEXT("VISIT result=%s %s"),
            ExhibitProbe::ResultCode(Result), *Diagnostic);
    };
    LogVisit(PrismId);
    LogVisit(PrismId);
    LogVisit(UnknownId);
    LogVisit(OrreryId);
    UE_LOG(LogTemp, Display, TEXT("HISTORY %s"),
        *ExhibitProbe::JoinIds(Registry.GetVisitHistoryCopy()));
    UE_LOG(LogTemp, Display, TEXT("SUMMARY %s"),
        *Registry.GetVisitSummary().ToString()); // Chỉ stringify tại log.

    TArray<FExhibitRow> InvalidSeed = ExhibitProbe::MakeSeed();
    const FExhibitRow Duplicate = InvalidSeed[1];
    InvalidSeed.Add(Duplicate); // Nguồn riêng, không alias storage của array.
    const bool bReloaded = Registry.LoadCatalog(InvalidSeed, Diagnostic);
    UE_LOG(LogTemp, Display, TEXT("BAD_RELOAD accepted=%d %s"),
        bReloaded ? 1 : 0, *Diagnostic);
    UE_LOG(LogTemp, Display, TEXT("AFTER_BAD_RELOAD rows=%d visits=%d"),
        Registry.GetExhibitCount(), Registry.GetVisitedCount());

    const bool bRemoved = Registry.RemoveExhibit(PrismId, Diagnostic);
    UE_LOG(LogTemp, Display, TEXT("REMOVE accepted=%d %s"),
        bRemoved ? 1 : 0, *Diagnostic);
    UE_LOG(LogTemp, Display, TEXT("ORDER_AFTER_REMOVE %s"),
        *ExhibitProbe::JoinIds(Registry.GetDisplayOrderCopy()));
    UE_LOG(LogTemp, Display, TEXT("HISTORY_AFTER_REMOVE %s"),
        *ExhibitProbe::JoinIds(Registry.GetVisitHistoryCopy()));
    UE_LOG(LogTemp, Display, TEXT("SNAPSHOT_OLD=%d SNAPSHOT_NEW=%d"),
        BeforeSnapshot.Num(), Registry.GetOrderedSnapshot().Num());

    FExhibitRow MissingRow;
    const bool bFoundRemoved = Registry.TryGetRowCopy(PrismId, MissingRow);
    UE_LOG(LogTemp, Display, TEXT("LOOKUP_REMOVED found=%d id_is_none=%d"),
        bFoundRemoved ? 1 : 0, MissingRow.Id.IsNone() ? 1 : 0);

    const bool bValid = Registry.Validate(Diagnostic);
    UE_LOG(LogTemp, Display, TEXT("VALIDATE accepted=%d %s"),
        bValid ? 1 : 0, *Diagnostic);
}

#undef LOCTEXT_NAMESPACE
```

**Lưu ý alias trong dòng tạo lỗi:** biến `Duplicate` là bản sao độc lập trước khi `InvalidSeed.Add` có thể làm array cấp phát lại. Không truyền trực tiếp reference `InvalidSeed[1]` làm nguồn cho một thao tác thêm vào chính array này. Cách viết bằng biến riêng giữ quy tắc vòng đời tường minh, không dựa vào implementation có xử lý self-alias hay không. Quy tắc đó cũng áp dụng khi muốn nhân đôi một mã trong array thứ tự.

## 8. Đối chiếu end-to-end: kỳ vọng, không phải bằng chứng đã chạy

### 8.1. Quy trình tích hợp và bằng chứng

1. Dùng nhánh/project thử có thể hoàn nguyên. Đối chiếu tên module, macro xuất, dependency và lưu bốn file UTF-8.
2. Giữ biến Duplicate riêng trong probe, không rút thành dòng tự tham chiếu vào array đang thêm.
3. Build theo quy trình project. Nếu compiler/UHT lỗi, kiểm tra lỗi đầu tiên, include, generated header và macro module. Chưa build được thì ghi **BLOCKED**, không ghi đã chạy.
4. Sau build thành công thực tế, đặt đúng một probe vào level thử, mở Output Log rồi chạy PIE. Nhiều instance tạo nhiều chuỗi log.
5. Lưu phiên bản UE, target/configuration, setup, expected, observed và log thật. Dừng rồi chạy lại để có lượt mới: Registry là biến local của BeginPlay.

### 8.2. Phiếu đối chiếu expected và observed

Bốn file ở mục 7 là sản phẩm nguồn để tích hợp, không phải bản thực thi đã được nghiệm thu. Bảng dưới đây là phiếu ghi bằng chứng ban đầu cho **cùng một lượt probe**; các ca C1–C12 ở mục 9 vẫn là các ca độc lập. Không cộng kết quả của bảng này sang setup của ca độc lập.

Ký hiệu O = exhibit.orrery, P = exhibit.prism, F = exhibit.fossil, U = exhibit.unknown. Tập trong ngoặc nhọn không ngụ ý thứ tự.

| Điểm quan sát | Expected theo hợp đồng | Observed hiện có | Điều kiện kết luận sau khi tự chạy |
| --- | --- | --- | --- |
| Sau load seed và xem P, P, U, O | Order `[O,P,F]`; visited có P và O; history `[P,O]` | Chưa chạy UE | Đối chiếu đồng thời order, enum và history, không suy history từ set |
| Sau reload có P trùng ở cuối | Load false; 3 row, 2 visited; history vẫn `[P,O]` | Chưa chạy UE | Có log từ chối và trạng thái sau lỗi giống trạng thái trước reload |
| Sau xóa P | Order `[O,F]`; history `[O]`; snapshot cũ 3 row, snapshot mới 2 row | Chưa chạy UE | Xóa catalog không sửa bản sao cũ và không bỏ sót cấu trúc phụ |
| Lookup P đã xóa và Validate | Lookup false; output mặc định; Validate true với 2 row, 1 visited | Chưa chạy UE | Không lấy giá trị cũ ở output để hiển thị; log bất biến phải khớp trạng thái |

Ở lượt kiểm chứng thực tế, ghi phiên bản UE, target/configuration, số instance probe, culture và đường dẫn log thật cùng phiếu. Chỉ thay observed bằng quan sát đã thu được; dùng FAIL khi đã quan sát khác hợp đồng, BLOCKED khi chưa build/chạy được, không đánh PASS dựa trên bảng expected. Phiếu này không thay thế kiểm thử localization hoặc kiểm tra luồng đa thread.

### 8.3. Trace dự kiến của một lượt

| Sau thao tác | Order | VisitedIds | History | Kết quả |
| --- | --- | --- | --- | --- |
| Load seed | [O,P,F] | {} | [] | true, 3 row |
| Xem P | [O,P,F] | {P} | [P] | Visited |
| Xem P lần hai | [O,P,F] | {P} | [P] | AlreadyVisited |
| Xem U | [O,P,F] | {P} | [P] | UnknownExhibit |
| Xem O | [O,P,F] | {P,O} | [P,O] | Visited, 2 đã xem |
| Load seed có P trùng | [O,P,F] | {P,O} | [P,O] | false, giữ cả trạng thái |
| Xóa P | [O,F] | {O} | [O] | true, 2 row, 1 đã xem |
| Lookup P | [O,F] | {O} | [O] | false, output mặc định |
| Validate | [O,F] | {O} | [O] | true |

Các dòng mốc log **dự kiến**, chưa phải observed:

```text
LOAD CATALOG_LOADED rows=3
ORDER exhibit.orrery,exhibit.prism,exhibit.fossil
VISIT result=Visited VISITED id=exhibit.prism count=1
VISIT result=AlreadyVisited ALREADY_VISITED id=exhibit.prism
VISIT result=UnknownExhibit UNKNOWN_EXHIBIT id=exhibit.unknown
VISIT result=Visited VISITED id=exhibit.orrery count=2
HISTORY exhibit.prism,exhibit.orrery
SUMMARY 2/3 hiện vật đã xem
BAD_RELOAD accepted=0 DUPLICATE_ID id=exhibit.prism
AFTER_BAD_RELOAD rows=3 visits=2
REMOVE accepted=1 REMOVED id=exhibit.prism rows=2 visits=1
ORDER_AFTER_REMOVE exhibit.orrery,exhibit.fossil
HISTORY_AFTER_REMOVE exhibit.orrery
SNAPSHOT_OLD=3 SNAPSHOT_NEW=2
LOOKUP_REMOVED found=0 id_is_none=1
VALIDATE accepted=1 INVARIANTS_OK rows=2 visits=1
```

Culture có thể đổi label/định dạng số, name pool có thể ảnh hưởng biểu diễn case. Kiểm tra FName và số đếm, không chỉ so sánh byte toàn bộ log. Summary trên dùng nguồn Việt và cách thể hiện số tương ứng.

### 8.4. Nghiệm thu và phân loại lỗi

- Display order không đổi vì P được xem trước O.
- Lượt xem lại/unknown không tăng tiến độ; reload lỗi giữ trạng thái cũ.
- Xóa P làm sạch bốn cấu trúc, không sửa snapshot cũ; lookup sau xóa reset output.
- Validate đúng sau thao tác; nếu sai phải tìm mutation đầu tiên làm hỏng.
- UI nhận FText; diagnostic dùng FString; điều khiển dùng bool/enum.

DUPLICATE_ID hoặc UnknownExhibit là lỗi input dự kiến. Lỗi compiler, không có log hoặc chưa chạy là **bị chặn kiểm chứng**, không phải bằng chứng container sai. Label chưa đổi ngôn ngữ cần kiểm tra pipeline localization, không đổi key gameplay. Build thành công cũng chưa chứng minh đường lỗi đúng.

## 9. Các ca độc lập để tự kiểm tra

Mỗi hàng dưới đây bắt đầu với một registry **mới**, load seed chuẩn thành công, trừ khi hàng chỉ rõ input load khác. Không cộng kết quả từ hàng trước.

| Mã ca | Đầu vào và thao tác độc lập | Kỳ vọng |
| --- | --- | --- |
| C1 | Chỉ load seed chuẩn | 3 row, 0 visited, order `[O,P,F]`, validate đúng |
| C2 | Xem F, xem F, xem F | Kết quả Visited, AlreadyVisited, AlreadyVisited; 1 visited; history `[F]` |
| C3 | Xem U | UnknownExhibit; 0 visited; order không đổi |
| C4 | Xem O, rồi nạp seed có P trùng | Nạp false; 3 row, 1 visited, history `[O]` |
| C5 | Đầu vào load có ID `NAME_None` ở index 0 | Nạp false; registry mới vẫn 0 row, 0 visited |
| C6 | Đầu vào load có thời gian 0 cho F | Nạp false; registry mới vẫn rỗng |
| C7 | Xem P rồi xóa P | 2 row, 0 visited; order `[O,F]`; history rỗng |
| C8 | Xóa U | false; 3 row, 0 visited; không thay thứ tự |
| C9 | Lấy snapshot A, xóa O, lấy snapshot B | A có 3 row; B có 2 row `[P,F]`; A không tự đổi |
| C10 | Xem P, nạp lại seed chuẩn hợp lệ | Nạp true; tiến độ trở về 0 theo hợp đồng |
| C11 | Giữ ba row seed, rồi thêm row thứ tư có ID `EXHIBIT.PRISM`, nhãn hợp lệ và 20 giây | Từ chối vì trùng với P theo FName; không xem đây là ID thứ tư |
| C12 | Lookup U với OutRow trước đó đang giữ O | false; OutRow.Id là None, label rỗng, giây bằng 0 |

Đối với C5/C6, không load seed chuẩn trước: đó là kiểm tra nạp input xấu vào registry mới. Đối với C4, việc load seed chuẩn là bước chuẩn bị, lượt xem O là trạng thái cần chứng minh không bị xóa. Ghi rõ setup là cách tránh một bảng test tự mâu thuẫn.

Khi lưu bằng chứng, một bản ghi ca nên gồm: mã ca, phiên bản UE, setup, thao tác, expected, observed, PASS/FAIL/BLOCKED và vị trí log thật. Để `observed = chưa chạy` nếu chưa có quan sát; không chép expected sang observed cho đủ cột.

## 10. Mở rộng mà không phá hợp đồng

### 10.1. Xóa nhiều hiện vật

Muốn xóa row có thời gian >100 giây, không Remove ngay trong vòng duyệt container nguồn:

```cpp
const TArray<FExhibitRow> Snapshot = Registry.GetOrderedSnapshot();
TArray<FName> ToRemove;
for (const FExhibitRow& Row : Snapshot)
{
    if (Row.MinViewSeconds > 100)
    {
        ToRemove.Add(Row.Id);
    }
}
for (const FName Id : ToRemove)
{
    FString Diagnostic;
    Registry.RemoveExhibit(Id, Diagnostic);
}
```

Chỉ F có 120 giây bị xóa; O=90 và P=45 còn lại. Hai lượt chỉ chuyển ID bằng giá trị nên thao tác xóa không phụ thuộc vào reference đang duyệt. Phân biệt rõ: reference tới phần tử của **Snapshot riêng** vẫn có thể hợp lệ khi registry nguồn thay đổi, miễn chính Snapshot còn sống và không bị sửa cấu trúc; nó chỉ biểu diễn dữ liệu tại thời điểm chụp. Điều đó không bảo đảm pointer từ `RowsById.Find` sống qua mutation của chính map. Đây là hệ quả của [ngữ nghĩa sao chép phần tử TArray](https://dev.epicgames.com/documentation/en-us/unreal-engine/array-containers-in-unreal-engine?application_version=5.6), không phải một quan sát runtime của ví dụ.

### 10.2. Thay nhãn khác thay ID

Cập nhật nhãn FText không nên đổi mã tiến độ. Đổi ID ảnh hưởng key map, order, visited, history và dữ liệu ngoài registry: đó là migration riêng. Không gán Row.Id mới mà để key cũ; không sửa phần tử set/map khiến hash và equality không còn khớp.

### 10.3. Ranh giới tiếp theo

Bọc Blueprint cần thiết kế USTRUCT/UPROPERTY/UFUNCTION và chữ ký xuất dữ liệu, không thêm macro tùy ý. Thêm UObject cần hợp đồng ownership/GC. Replication và save game không được suy ra từ container native; không chép raw memory làm protocol hoặc file lưu.

## 11. Lỗi thường gặp và cách sửa

| Lỗi | Dấu hiệu và hậu quả | Nguyên nhân | Cách sửa có kiểm chứng |
| --- | --- | --- | --- |
| Duyệt map để vẽ menu | Thứ tự biển thay đổi sau thêm/xóa | Nhầm lookup với order | Duyệt DisplayOrder và lookup từng mã; so với fixture |
| Dùng set làm lịch sử | Không biết người chơi xem gì trước | Tập thành viên không có chronology | Giữ VisitHistory và chỉ thêm ở lần đầu |
| Dùng index làm ID | Xóa hiện vật đầu khiến tương tác chọn nhầm | Index thay đổi theo cấu trúc dãy | Lưu FName rồi lookup lại |
| Gọi Add vào map để “bắt lỗi trùng” | Nội dung cũ bị thay mà không có lỗi | Add cùng key có thể overwrite | Kiểm tra trùng trên staged map trước Add |
| Dùng operator[] cho input bất kỳ | Khóa thiếu gây lỗi thay vì kết quả nghiệp vụ | Không kiểm tra tồn tại | Find và xử lý null, hoặc Contains khi chỉ cần thành viên |
| Dùng FindOrAdd khi đọc | Catalog tự xuất hiện row mặc định | Truy vấn có side effect | Tách hàm đọc khỏi hàm tạo |
| Chỉ xóa RowsById | Menu có ID mồ côi hoặc visited vượt tổng | Không cập nhật cấu trúc phụ | Xóa order/set/history rồi Validate |
| Clear catalog thật trước kiểm tra | Nạp sai làm mất dữ liệu đang tốt | Commit quá sớm | Staging rồi thay sau khi hết lỗi dữ liệu |
| Tạo ID từ nhãn dịch | Đổi culture khiến lookup không thấy | Trộn định danh với presentation | Mã nội bộ ổn định và FText label riêng |
| Phân biệt ID chỉ bằng hoa/thường | Hai bản ghi bị coi cùng mã | Không theo ngữ nghĩa FName | Chính sách mã rõ và ca trùng khác case |
| Ghép FString rồi FromString cho UI | Text không có nguồn dịch như mong muốn | Mất hoặc không tạo localization identity | LOCTEXT/String Table theo pipeline và FText::Format |
| Giữ Find pointer qua mutation | Lỗi chỉ xuất hiện khi catalog đủ lớn | Storage phần tử có thể di chuyển | Copy giá trị/mã, mutation xong Find lại |
| Dùng Reserve rồi ghi Order[0] | Num vẫn 0 nên truy cập ngoài phạm vi | Nhầm capacity với số phần tử | Add hoặc SetNum phù hợp ý định rồi kiểm tra index |
| Remove trong ranged-for cùng container | Vòng lặp bỏ sót hoặc không hợp lệ | Mutation làm đổi iterator/quan hệ phần tử | Thu mã vào array tạm rồi xóa lượt riêng |
| Coi snapshot là dữ liệu sống | UI còn hiện hiện vật vừa xóa | Bản sao không tự cập nhật | Event refresh hoặc lookup lại bằng ID |
| Đọc OutRow sau false mà không rõ hợp đồng | Hiển thị lại nhãn của lần lookup trước | Out parameter giữ giá trị cũ | Reset output khi thiếu khóa và caller kiểm tra bool |
| Ghi PASS vì log mẫu có sẵn | Báo cáo không phản ánh project thực tế | Nhầm expected với observed | Lưu log thực, cho phép BLOCKED/chưa chạy |
| Sửa Row.Id mà không đổi key | Validate thất bại, lookup sai danh tính | Hai bản sao ID mất nhất quán | Cấm đổi ID tại chỗ; có migration rõ ràng |

Lỗi compile/UHT và lỗi hợp đồng dữ liệu cần chẩn đoán khác nhau. Một macro module sai không chứng minh thuật toán set sai; một lần build thành công cũng không chứng minh đường reload lỗi giữ nguyên tiến độ.

## 12. Bài thực hành độc lập

Mỗi bài tập tự tạo registry mới và dùng dữ kiện được nêu. Không cần hoàn thành bài trước. Tự ghi kết quả trước khi mở lời giải; không sửa artifact gốc chỉ để khớp expected của một bài có chính sách khác.

### Bài 1. Thứ tự nào thuộc về ai?

Catalog có order `[O,P,F]`. Người chơi xem `F`, sau đó `O`, sau đó `F` lần nữa. Hãy ghi display order, tập visited, history và ba enum kết quả. Giải thích vì sao không thể suy history từ map.

### Bài 2. Trùng mã ở bản ghi cuối

Registry mới nạp seed chuẩn, rồi xem P. Tạo catalog ứng viên mới gồm seed chuẩn cộng thêm một row có ID `EXHIBIT.PRISM`, nhãn `Lăng kính phụ`, thời gian 20 giây. Dự đoán kết quả load, số row, số visited và history sau load. Có cần thay đổi ID cũ thành chữ thường trong registry để phát hiện không?

### Bài 3. Sửa chỗ giữ con trỏ không an toàn

Bạn có đoạn mã nằm trong một lớp có thể sửa map:

```cpp
const FExhibitRow* Row = RowsById.Find(Id);
if (Row != nullptr)
{
    RowsById.Add(NewId, NewRow);
    DisplayLabel(Row->Label);
}
```

Viết lại theo hai cách: một cách cần hiển thị nhãn **trước** mutation, một cách cần nhãn **mới nhất sau** mutation. Không yêu cầu triển khai `DisplayLabel`, nhưng phải giữ nó nhận `FText` và giải thích vòng đời.

### Bài 4. Bộ lọc xóa theo ngưỡng

Registry mới load seed và xem cả O, P, F. Dùng phương pháp hai lượt để xóa các row có thời gian lớn hơn hoặc bằng 90 giây. Ghi order, visited count, history và kết quả Validate sau thao tác. Không dùng ngưỡng lớn hơn 100 của ví dụ mở rộng.

### Bài 5. Tách localization khỏi ID

Một đồng đội đề xuất dùng `FName(*Row.Label.ToString())` làm khóa nhằm tiết kiệm trường `Id`. Nêu ít nhất ba tình huống sai cụ thể. Thiết kế lại ba dữ liệu `Id`, `Label`, `Diagnostic` với đúng kiểu, và viết một câu tổng kết có placeholder visited/total ở dạng `FText`.

### Bài 6. Kiểm tra ranh giới nạp dữ liệu

Cho từng input sau vào registry mới, xét **độc lập**: catalog rỗng; row có `NAME_None`; row có label rỗng; row có thời gian 600; row có thời gian 601. Các row không bị thay đổi dùng ID O và nhãn hợp lệ. Liệt kê true/false, diagnostic chính và trạng thái sau gọi. Đừng suy rằng `Validate` phải false chỉ vì LoadCatalog từ chối input.

### Bài 7. Snapshot và bản sao output

Registry mới load seed. Lấy snapshot A, lấy bản sao P bằng `TryGetRowCopy`, rồi xóa P. Snapshot A còn bao nhiêu phần tử? Bản sao P trước đó có bị hủy không? Lookup P sau xóa trả gì? Nêu điểm khác giữa dữ liệu cũ có chủ đích và pointer không còn hiệu lực.

## 13. Lời giải bài tập, mở sau khi tự làm

<details>
<summary>Lời giải bài 1: ba loại thứ tự không trộn lẫn</summary>

Display order vẫn `[O,P,F]`. Tập visited là `{F,O}` không có thứ tự. History là `[F,O]`, vì lần F thứ hai không thêm mục. Ba enum lần lượt `Visited`, `Visited`, `AlreadyVisited`. Map trả bản ghi theo mã, không ghi quan hệ trước/sau của hành vi người chơi; duyệt nó không khôi phục được chronology đã không lưu.

</details>

<details>
<summary>Lời giải bài 2: ngữ nghĩa tên và commit muộn</summary>

Load trả false với `DUPLICATE_ID`, vì P và bản viết hoa so sánh bằng nhau theo FName thông thường. Catalog thật vẫn 3 row, visited count 1, history `[P]`. Không cần đổi mã đã tồn tại tại chỗ để bắt trường hợp này; `StagedRows.Contains` dùng chính ngữ nghĩa key. Chính sách chữ thường vẫn hữu ích cho dữ liệu, nhưng không phải thứ tạo ra tính không phân biệt hoa/thường của FName.

</details>

<details>
<summary>Lời giải bài 3: copy trước hoặc tìm lại sau</summary>

Nếu cần nhãn trước mutation, sao chép text trước khi map thay đổi:

```cpp
const FExhibitRow* Found = RowsById.Find(Id);
if (Found != nullptr)
{
    const FText LabelBefore = Found->Label;
    RowsById.Add(NewId, NewRow);
    DisplayLabel(LabelBefore);
}
```

Không dùng lại Found sau Add. Nếu cần giá trị mới nhất, thực hiện mutation rồi lookup lại:

```cpp
RowsById.Add(NewId, NewRow);
if (const FExhibitRow* FoundAfter = RowsById.Find(Id))
{
    DisplayLabel(FoundAfter->Label);
}
```

Cần kiểm tra ID có còn tồn tại; trong một API rộng hơn mutation có thể là xóa hoặc thay toàn bộ catalog. `DisplayLabel` cũng không được lưu reference vào text trong map vô hạn; giao diện bên nhận cần nhận giá trị hoặc có hợp đồng sao chép. Hai đoạn chỉ minh họa ranh giới đọc map, chưa tự duy trì order hay các bất biến của registry đầy đủ; không thêm API public để caller sửa riêng map.

</details>

<details>
<summary>Lời giải bài 4: không nhầm ngưỡng</summary>

O có 90 và F có 120 nên đều bị xóa với điều kiện `>= 90`; P có 45 còn lại. Tạo ToRemove từ snapshot, sau đó lần lượt gọi RemoveExhibit. Kết quả order `[P]`, visited count 1, history `[P]`, Validate true. Tất cả ba đã được xem trong setup; xóa O và F phải xóa cả tiến độ tương ứng. Nếu chỉ xóa map thì không thỏa nghiệm thu.

</details>

<details>
<summary>Lời giải bài 5: định danh không phụ thuộc câu dịch</summary>

Các lỗi cụ thể: hai hiện vật có thể có cùng nhãn; đổi bản dịch/culture tạo chuỗi khác dù cùng hiện vật; chỉnh câu biên tập làm mất key tiến độ; chuyển qua string/name làm mất ngữ nghĩa localization và còn áp đặt so sánh không phân biệt hoa/thường. Giữ `FName Id`, `FText Label`, `FString Diagnostic` riêng.

Một format hợp lệ trong file có namespace LOCTEXT đã định nghĩa:

```cpp
FFormatNamedArguments Args;
Args.Add(TEXT("Visited"), FText::AsNumber(VisitedCount));
Args.Add(TEXT("Total"), FText::AsNumber(TotalCount));
const FText Summary = FText::Format(
    LOCTEXT("ExerciseSummary", "Đã xem {Visited} trong {Total} hiện vật"), Args);
```

`VisitedCount`/`TotalCount` là biến số đã có ở bên gọi; đây là đáp án định dạng, không phải một chương trình độc lập. Nhớ thu hồi macro namespace cuối file và cấu hình pipeline bản địa hóa riêng.

</details>

<details>
<summary>Lời giải bài 6: input bị từ chối không phá trạng thái</summary>

- Catalog rỗng: false, `EMPTY_CATALOG`, registry vẫn rỗng.
- ID None: false, `EMPTY_ID index=0`, registry vẫn rỗng.
- Label rỗng: false, `EMPTY_LABEL`, registry vẫn rỗng.
- Thời gian 600 với một row hợp lệ: true, `CATALOG_LOADED rows=1`, có 1 row và 0 visited.
- Thời gian 601: false, `INVALID_SECONDS`, registry vẫn rỗng.

Registry rỗng nhưng nhất quán vẫn Validate true. Validate kiểm tra bất biến storage hiện tại, không kiểm tra lịch sử rằng một request trước đó có được chấp nhận hay không. Các ca này độc lập, nên ca 601 không được thừa hưởng row của ca 600.

</details>

<details>
<summary>Lời giải bài 7: dữ liệu cũ không đồng nghĩa địa chỉ hỏng</summary>

A còn 3 bản ghi. Bản sao P trong biến của bên gọi vẫn tồn tại theo vòng đời biến và giữ `FText` của chính giá trị đã sao chép; không bị RemoveExhibit tác động như một phần tử map. Lookup P sau xóa trả false, OutRow mới được reset mặc định. Đừng dùng A để khẳng định catalog hiện tại vẫn có P. Pointer trỏ trực tiếp vào phần tử đã xóa thì không được dereference; snapshot chứa bản sao giá trị là trường hợp khác.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao có map bản ghi rồi vẫn lưu DisplayOrder?
2. `Reserve(10)` có làm index 9 truy cập được ngay không?
3. Thêm cùng key vào TMap khác gì từ chối dữ liệu trùng theo hợp đồng?
4. Khi nào dùng Find thay cho truy cập `[]` hoặc FindOrAdd?
5. Hai mã FName chỉ khác case có phù hợp để chỉ hai hiện vật khác nhau không?
6. Vì sao FromString của câu đã ghép không thay được toàn bộ quy trình localization?
7. Giữ con trỏ từ Find qua một lần LoadCatalog có an toàn theo API bài này không?
8. Snapshot không tự thay đổi sau Remove là lỗi bộ nhớ hay đặc tính bản sao?
9. Tại sao LoadCatalog lỗi ở row cuối không được xóa tiến độ cũ?
10. Xóa một row cần cập nhật những cấu trúc nào?
11. Vì sao Validate true không chứng minh bản dịch đã được đóng gói?
12. Bạn cần ghi gì để phân biệt expected với observed của một ca thử?

<details>
<summary>Đáp án tự kiểm tra 1–12</summary>

1. Map phục vụ lookup; DisplayOrder lưu ý định thứ tự của tác giả, không suy từ hash iteration.
2. Không. Reserve không tạo số phần tử logic; cần Add/SetNum theo ý định và kiểm tra chỉ số.
3. Add có thể thay giá trị; từ chối trùng là một kiểm tra và kết quả do API nghiệp vụ định nghĩa trước commit.
4. Khi key có thể thiếu và cần trả kết quả có kiểm soát mà không tạo dữ liệu mới.
5. Không với so sánh FName thông thường; cần mã khác thật sự, không dựa vào case.
6. FString không mang sẵn namespace/key/history tương đương text localizable; còn cần nguồn, gather, bản dịch và culture được đóng gói.
7. Không. Load có thể thay toàn bộ container; giữ ID/bản sao rồi hỏi lại.
8. Là đặc tính bản sao, nhưng bên dùng phải xử lý độ mới dữ liệu. Nó khác với pointer storage bị xóa.
9. Vì hợp đồng quy định lỗi kiểm tra không thay trạng thái; staging giúp thực hiện điều đó.
10. RowsById, DisplayOrder, VisitedIds, VisitHistory theo chính sách của artifact. Xóa chỉ ở map sẽ để lại ID mồ côi ở order hoặc tiến độ; xóa cả bốn giữ đúng quan hệ catalog–thành viên–lịch sử.
11. Validate chỉ kiểm tra quan hệ dữ liệu trong registry, không kiểm tra localization pipeline hoặc UI.
12. Setup, thao tác, expected, observed thực, phiên bản/configuration, log và trạng thái PASS/FAIL/BLOCKED; chưa chạy phải ghi chưa chạy.

</details>

## 15. Checklist nghiệm thu mã gameplay

- [ ] Tôi phân biệt order, lookup, uniqueness và chronology trước khi chọn container.
- [ ] Tôi có chính sách mã nội bộ rõ và không tạo ID từ nhãn hiển thị.
- [ ] Tôi không dựa vào thứ tự duyệt map/set để tạo menu hoặc lịch sử.
- [ ] Tôi phân biệt Num với capacity và kiểm tra index trước truy cập.
- [ ] Tôi từ chối duplicate theo hợp đồng trước khi Add có thể overwrite.
- [ ] Tôi xử lý khóa thiếu mà không ngầm tạo row trong đường đọc.
- [ ] Tôi giới hạn Find pointer/reference vào một đoạn đọc không mutation.
- [ ] Tôi không giữ pointer/iterator qua thay đổi storage hoặc reload.
- [ ] Tôi copy phần tử ra biến riêng trước khi thêm vào chính array nguồn.
- [ ] Tôi cập nhật mọi cấu trúc phụ khi xóa hoặc đổi chính sách.
- [ ] Tôi nạp vào staging trước khi thay catalog thật và kiểm tra trạng thái sau lỗi.
- [ ] Tôi giữ FText cho UI, FString cho diagnostic và enum/bool cho điều khiển gameplay.
- [ ] Tôi hiểu LOCTEXT tạo nguồn dịch, không tự cung cấp bản dịch hoàn chỉnh.
- [ ] Tôi biết snapshot là bản sao có thời điểm, không tự cập nhật.
- [ ] Tôi không suy GC, replication hoặc save game từ container native.
- [ ] Tôi có ca độc lập, ca âm tính và bằng chứng observed riêng với expected.

## 16. Tài liệu tham khảo chính thức và giới hạn áp dụng

Các đường dẫn sau là tài liệu sơ cấp của Epic. Trang có query phiên bản được dùng làm mốc đọc; trang TSet hiện hành có thể hiển thị phiên bản mới hơn. Khi áp dụng, đối chiếu lại API/header với phiên bản Engine của project, không suy một đường dẫn docs là bằng chứng artifact đã biên dịch.

1. [TArray: Arrays in Unreal Engine, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/array-containers-in-unreal-engine?application_version=5.6): mô hình dãy và thao tác array.
2. [TMap, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/map-containers-in-unreal-engine?application_version=5.6): khóa–giá trị, khóa duy nhất, lookup và lưu ý storage.
3. [TSet, trang hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/set-containers-in-unreal-engine): tập thành viên, hash và giới hạn thứ tự/địa chỉ.
4. [FName, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fname-in-unreal-engine?application_version=5.6): định danh tên, so sánh và chuyển đổi.
5. [FString, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fstring-in-unreal-engine?application_version=5.6): chuỗi làm việc, Printf và dữ liệu ký tự.
6. [FText, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/ftext-in-unreal-engine?application_version=5.6): văn bản hiển thị và giới hạn chuyển đổi.
7. [Text Localization, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/text-localization-in-unreal-engine?application_version=5.6): literal, namespace/key/source và format text.
8. [TArray API, UE 5.8](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Core/TArray?application_version=5.8): lưu ý hiệu lực con trỏ khi thêm/xóa; dùng như nguyên tắc tham khảo, kiểm tra lại bản Engine đang dùng.

**Kết luận:** cấu trúc dữ liệu tốt không chỉ tìm được một phần tử. Nó thể hiện rõ điều gì là danh tính, điều gì là thứ tự, điều gì được phép trùng, văn bản nào cần dịch và một tham chiếu có thể sống đến đâu. Sổ đăng ký triển lãm dùng ít API nhưng làm các ranh giới ấy thành hợp đồng có thể kiểm tra.
