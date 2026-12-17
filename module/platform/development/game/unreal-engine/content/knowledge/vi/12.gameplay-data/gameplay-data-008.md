# Kiểm tra dữ liệu thiếu, định danh trùng và tham chiếu sai trước khi chạy

> **Trọng tâm bài học:** Một tour triển lãm có thể có đầy đủ asset mà vẫn không thể chạy đúng: hai hiện vật dùng chung ID, một trạm trỏ tới ID không tồn tại hoặc trạm ở sảnh lại chọn hiện vật thuộc kho lưu trữ. Kiểm tra trước khi chạy phải tạo được chẩn đoán có địa chỉ, mã lỗi và phạm vi rõ ràng; một dấu tick “asset hợp lệ” không thay thế bằng chứng về cấu hình của đúng tour.
>
> **Nguyên tắc cốt lõi:** Chỉ công bố toàn bộ snapshot sau khi đúng schema, kiểm tra hoàn tất và không còn issue; không sửa ID hoặc chọn đích thay người biên soạn. Một kết quả chỉ có giá trị với đúng đầu vào, phạm vi và lần kiểm tra đã ghi nhận, không tự mở rộng thành bằng chứng cook hay rendering.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt trường bắt buộc, quy tắc nội bộ một bản ghi và quy tắc giữa nhiều bản ghi.
2. Xây kiểm tra theo nhiều lượt để không chọn tùy tiện một bản ghi khi ID bị trùng.
3. Trả báo cáo ổn định có đường dẫn trường và mã lỗi, không sửa dữ liệu ngầm trong lúc kiểm tra.
4. Dùng cùng một bộ quy tắc cho cổng runtime và adapter Data Validation của Editor.
5. Tách kiểm tra trên mô hình giá trị, kiểm tra asset đã nạp và bằng chứng của bản packaged.
6. Từ chối kích hoạt cấu hình sai mà không công bố một phần dữ liệu như thể đã sẵn sàng.

## 1. Phạm vi: bắt sai dữ liệu, không đoán một lần chạy sẽ thành công

Bài thuộc chương **Dữ liệu gameplay**, trong module phát triển trò chơi Unreal Engine với Blueprint và C++. Ví dụ là một tour bảo tàng ảo gồm hiện vật và các trạm tham quan. Không có vật phẩm giá trị thật, thanh toán, phần thưởng ngoài đời hoặc dữ liệu người dùng thật.

Mốc thiết kế là một project C++ thử nghiệm Unreal Engine 5.6, module minh họa `GalleryValidationLab`. Các API Editor được đối chiếu thêm ở nhánh tài liệu 5.5 và được ghi riêng ở nguồn. Tên macro export trong code là `GALLERYVALIDATIONLAB_API`; đổi đồng bộ nếu module thực của bạn có tên khác.

**Tình trạng bằng chứng:** toàn bộ mã, cấu hình asset, bảng oracle và test trong bài là artifact để người học tự tích hợp. Chưa có build/UHT, lượt Automation, PIE, commandlet hoặc bản packaged được chạy để xác nhận chúng. Mọi cổng thực thi hiện là **NOT RUN**. Không đổi nhãn này thành PASS chỉ vì đoạn mã có vẻ hợp lý.

Phạm vi của bộ kiểm tra:

- Một manifest có giới hạn tối đa 32 hiện vật và 32 trạm.
- ID được so sánh bằng `FString` theo hợp đồng ký tự tường minh, không tự trim hay đổi chữ.
- Hiện vật có một hard reference kiểu `UStaticMesh`; bộ kiểm tra xem đích đang available khi đọc manifest.
- Trạm tham chiếu hiện vật bằng ID, đồng thời phải nằm cùng phòng với hiện vật đó.
- Báo cáo không spawn Actor, không sửa asset, không đổi tên ID và không tự “chữa” tham chiếu.
- Cổng runtime chỉ chốt **bản dữ liệu giá trị đã kiểm tra**, chưa dựng hiện vật hoặc thực thi hành trình.
- Test native dùng cờ availability làm đầu vào mô hình. Nó không nạp mesh hoặc chứng minh đường dẫn asset tồn tại trong output.
- Không có quét tất cả thư mục dự án, dữ liệu nhập mạng, kiểm tra crash hoặc thí nghiệm trên địa chỉ con trỏ không hợp lệ.

## 2. Ba tầng quy tắc và bốn nghĩa của “thiếu”

### 2.1. Tầng một: schema và trường cục bộ

Schema là hợp đồng đọc dữ liệu. Bản v1 biết hai danh sách Exhibits và Stops cùng các trường dưới đây. Một `SchemaVersion=2` không được đọc như v1 rồi nhận “không thấy lỗi”. Bộ kiểm tra dừng sớm, trả `SCHEMA_UNSUPPORTED` và đánh báo cáo chưa hoàn tất phạm vi v1.

Một trường có thể:

| Tình trạng | Ví dụ | Cách xử lý của fixture |
|---|---|---|
| Không có dữ liệu bắt buộc | Id rỗng, Caption chỉ có khoảng trắng | Báo lỗi tại trường, không tự đặt giá trị |
| Có chuỗi nhưng sai hợp đồng | Id là `Glass` hoặc `glass panel` | Báo ID_FORMAT, không lowercase hoặc thay khoảng trắng |
| Có reference thuộc đúng kiểu nhưng không available | DisplayMesh=None | Báo MESH_UNAVAILABLE; không dựng mesh mặc định |
| Có giá trị hợp lệ riêng lẻ nhưng sai quan hệ | Stop ở Atrium trỏ hiện vật Archive | Báo TARGET_ROOM_MISMATCH |

Một label rỗng là lỗi biên soạn; một mesh không available là lỗi reference tại thời điểm kiểm tra; một ID sai định dạng là lỗi giao thức dữ liệu của bài. Chúng không có cùng nguyên nhân và không nên bị gom thành một dòng “config invalid”.

### 2.2. Tầng hai: uniqueness trong đúng namespace

Exhibit ID chỉ cần duy nhất trong danh sách hiện vật. Stop ID cần duy nhất trong danh sách trạm. Hai namespace khác nhau nên một trạm tên `intro` và hiện vật tên `intro` không tự tạo lỗi trùng xuyên hai danh sách.

Khi hiện vật GLASS xuất hiện hai lần, dùng `FindByPredicate` rồi lấy phần tử đầu không phải là một chính sách hợp lệ. Nó làm kết quả phụ thuộc thứ tự mảng và có thể âm thầm chọn sai phòng. Bộ kiểm tra phải đếm mọi ID hợp lệ trước khi resolve trạm.

Trong fixture, tất cả bản ghi mang ID bị trùng đều nhận lỗi `ID_DUPLICATE`. Trạm trỏ tới ID ấy nhận `TARGET_AMBIGUOUS`, không nhận một trong hai hiện vật. Báo cả nơi định nghĩa trùng lẫn nơi bị ảnh hưởng giúp người biên soạn sửa theo quan hệ, không chỉ xóa ngẫu nhiên một dòng báo lỗi.

### 2.3. Tầng ba: quan hệ và ý nghĩa

Trạm có `TargetExhibitId` cần:

1. Có chuỗi đúng định dạng.
2. Resolve tới đúng một hiện vật theo ID.
3. Hiện vật đích có cùng Room với trạm.
4. Bản manifest không có lỗi cục bộ hoặc lỗi tổng hợp khác trước khi được arm.

Một đích có mesh=None nhưng ID duy nhất không biến thành “không tìm thấy ID”. Nó vẫn là một định nghĩa có lỗi nội dung riêng. Vì vậy cổng từ chối cả manifest, đồng thời tránh phát sinh thêm lỗi “missing target” gây nhiễu.

Bài không yêu cầu mọi hiện vật phải có trạm dùng tới, không phát hiện tour có đường đi tối ưu và không kiểm tra thứ tự mở khóa. Không thêm điều kiện “không được có dữ liệu dư” nếu hợp đồng chưa yêu cầu; một hiện vật dự trữ có thể hoàn toàn có chủ đích.

### 2.4. Metadata Editor không là validator runtime

`EditAnywhere` cho biết cách property xuất hiện trong công cụ, còn metadata như ClampMin hỗ trợ biên tập. Đường ghi bằng code, dữ liệu cũ và quá trình thay schema vẫn cần được kiểm tra trước sử dụng. Epic mô tả specifier của property theo vai trò Editor/reflection riêng; chúng không làm bộ quy tắc liên bản ghi của sản phẩm tự xuất hiện. [Properties — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties?application_version=5.6)

## 3. Sản phẩm mẫu: hợp đồng của GalleryManifestLab

### 3.1. Hai phòng, hai hiện vật, hai trạm

Đầu vào baseline được giữ nhỏ để có thể dự đoán tất cả chẩn đoán:

| Hiện vật | Id | Caption | Room | DisplayMesh |
|---|---|---|---|---|
| A | glass | Glass study | Atrium | Một Static Mesh hợp lệ do người học gán |
| B | paper | Paper archive | Archive | Một Static Mesh hợp lệ do người học gán |

| Trạm | Id | TargetExhibitId | Room | DurationSeconds |
|---|---|---|---|---:|
| S0 | welcome | glass | Atrium | 5 |
| S1 | reading | paper | Archive | 8 |

Mesh có thể là hai asset thử nghiệm đã có sẵn trong project. Hai hiện vật dùng chung một mesh không phải lỗi uniqueness: ID nghiệp vụ khác với reference tới tài nguyên dùng chung. Không xóa hoặc đổi tên asset thật để dựng một ca lỗi; None trên một bản manifest thử riêng đã đủ cho ca thiếu reference của bài.

Hợp đồng ID:

- Dài 1–24 ký tự.
- Ký tự đầu từ a tới z.
- Các ký tự còn lại chỉ là a–z, 0–9 hoặc dấu gạch ngang.
- So sánh exact sau validation, không tự chuẩn hóa.
- Chuỗi `glass` hợp lệ; `Glass`, ` glass`, `glass_` và chuỗi rỗng không hợp lệ.

Hợp đồng số và enum:

- `SchemaVersion=1`.
- Hai mảng đều có 1–32 phần tử.
- Room chỉ nhận Atrium hoặc Archive.
- DurationSeconds là số hữu hạn trong đoạn đóng [1,60].
- Caption sau bỏ khoảng trắng hai đầu phải còn ít nhất một ký tự.

### 3.2. Báo cáo có cấu trúc, không chỉ có bool

Mỗi issue có ba trường:

```text
Path:    Stops[00].TargetExhibitId
Code:    TARGET_MISSING
Message: Target 'bronze' does not identify an exhibit.
```

Path chỉ vị trí trong **một snapshot của một asset**. Nếu mảng được sắp lại, index có thể đổi; nó không phải ID bền. Hồ sơ phải giữ asset path và phiên bản dữ liệu của chính lần kiểm tra đó.

Code là khóa chương trình có thể so sánh. Message giúp người đọc hiểu; không parse text tiếng Anh hoặc tiếng Việt để quyết định pass. Trong code, report được sort theo Path rồi Code rồi Message, đều case-sensitive. Vì số phần tử tối đa là 32, index được format hai chữ số để thứ tự chuỗi cùng thứ tự số.

Hai cờ kết quả khác nhau:

- `bComplete=true`: validator đã đi hết bộ quy tắc v1 cho input trong ngân sách cấu trúc.
- `IsAcceptable()=true`: hoàn tất và không có issue.

Một báo cáo complete vẫn có thể không acceptable vì phát hiện lỗi. Nếu schema không hỗ trợ hoặc count vượt ngân sách, report incomplete và không được dùng một vài lỗi đã thấy như danh sách đầy đủ tất cả vấn đề.

### 3.3. Bất biến của validator và cổng arm

1. Validator chỉ đọc input và viết report do caller sở hữu.
2. Report được reset đầu mỗi lần, không cộng lỗi của lượt trước.
3. Cùng input tạo cùng dòng báo cáo theo thứ tự quy định.
4. Đếm ID trước khi resolve quan hệ, không dùng first-match.
5. Không cấp runtime state từ dữ liệu bị từ chối.
6. Runtime chỉ gọi quy tắc trên game thread, trong đoạn đồng bộ; không vừa kiểm tra vừa để callback sửa asset.
7. Khi đang Armed, yêu cầu Arm khác bị từ chối mà không thay bản đã chấp nhận.
8. Disarm bỏ bản giá trị đang nhận; EndPlay kết thúc quyền gọi, không chỉ hạ một con trỏ.

Đây không là một giao dịch chống mọi writer trong toàn engine. Fixture không phát callback giữa snapshot và commit; nếu tích hợp với biên tập runtime hoặc job nền, phải bổ sung chính sách concurrency thay vì suy ra từ bool pass của lần trước.

### 3.4. Luồng đầu-cuối

```mermaid
flowchart TD
    A["Manifest đã chọn"] --> B["Chụp trường giá trị và availability"]
    B --> C{"Schema v1 và counts trong ngân sách"}
    C -->|Không| D["Report incomplete và từ chối"]
    C -->|Có| E["Kiểm tra từng exhibit và stop"]
    E --> F["Đếm mọi ID đúng định dạng"]
    F --> G["Báo ID trùng tại từng bản ghi"]
    G --> H["Resolve target: zero một hay nhiều"]
    H --> I["Kiểm tra Room khi target duy nhất"]
    I --> J["Sort báo cáo theo Path và Code"]
    J --> K{"Complete và không issue"}
    K -->|Không| L["Giữ gate đóng, báo Rejected"]
    K -->|Có| M["Commit snapshot giá trị và serial mới"]
    M --> N["Armed: chỉ đọc bản đã nhận"]
    N --> O["Disarm hoặc EndPlay"]
    O --> P["Bỏ snapshot và quyền dùng"]
```

Sơ đồ là hợp đồng của mã bên dưới. Nó không bao hàm việc load async, cook tài nguyên, tạo mesh component hoặc rendering. “Trước khi chạy” ở đây là một gate có tên trước khi consumer nhận cấu hình, không phải lời hứa chặn mọi cách khởi động project.

### 3.5. Đầu ra bàn giao, lý do thiết kế và ca ngoại lệ

Sản phẩm mẫu là **bộ kiểm tra manifest triển lãm**, không phải một tour đã dựng hình. Bàn giao gồm bảy tệp ở mục 4, asset baseline ở mục 3.1, adapter Editor, gate với hai instance độc lập và ma trận V01–V14. Người tích hợp phải nối chúng qua mục 9; sự hiện diện của tệp chưa có nghĩa một cổng đã chạy.

Với baseline hai hiện vật và hai trạm, oracle trên mô hình là `complete=1 acceptable=1 issues=0`. Sau khi tích hợp và chạy trong đúng ngữ cảnh của gate, lần Arm đầu được kỳ vọng trả `true/ARMED`; một lượt `ReadAcceptedCounts` thành công phải cho serial=1, exhibits=2, stops=2. Đây là **đầu ra dự kiến**, chưa phải log quan sát. Consumer chỉ nhận số lượng từ Accepted; fixture không trả mesh để dựng hình.

Các quyết định cần giải thích khi review:

1. **Ba lượt thay cho first-match:** một lookup sớm không phân biệt ID duy nhất với ID xuất hiện về sau. Đếm trước làm cho trạm trỏ tới ID trùng bị chặn nhất quán, thay vì phụ thuộc bản ghi nào đứng đầu.
2. **ID sai định dạng không được làm khóa:** `Glass` đứng trước `glass` không được che định nghĩa đúng. Cả bước đếm và predicate cuối phải giữ cùng hợp đồng này; không chỉ thêm CaseSensitive ở một chỗ rồi cho rằng đã đủ.
3. **Một validator native, hai caller rõ ràng:** Editor gọi qua `IsDataValid`, runtime gọi trực tiếp trước commit. Dùng chung rule tránh hai bộ tiêu chuẩn lệch nhau, nhưng hook Editor không tự bảo vệ mọi đường đọc lúc game chạy.
4. **Commit cả snapshot hoặc không nhận gì mới:** chỉ gán Accepted sau `IsAcceptable()` để consumer không nhìn thấy nửa cấu hình. Serial đánh dấu lần nhận thành công, không phải số lần nhấn Arm hoặc phiên bản asset.
5. **Path/Code riêng với Message:** test dùng khóa có cấu trúc để không hỏng khi đổi câu giải thích. Vẫn lưu Message cho người biên soạn, cùng asset path và lần kiểm tra vì index có thể đổi.

**Ngoại lệ phải xử lý có chủ đích:** lấy một bản baseline mới rồi đổi ID `paper` thành `glass`, giữ hai Stops như cũ. Oracle có đúng bốn issue: hai `ID_DUPLICATE` tại hai Exhibit, một `TARGET_AMBIGUOUS` ở Stop welcome và một `TARGET_MISSING` ở Stop reading. Không suy thêm lỗi Room cho đích ambiguous. Nếu gate chưa Armed nhận bản này, nó trả `VALIDATION_REJECTED`, không cấp serial mới và không công bố Accepted.

Nếu GateA đã nhận baseline serial1 rồi Source mới được sửa thành ca sai ấy, Arm tiếp trả `ALREADY_ARMED` **trước khi kiểm tra Source**. Accepted, serial1 và LastReport cũ không đổi; report cũ không mô tả bản sai vừa sửa. Sau Disarm rồi Arm, ca sai mới được kiểm tra và LastReport cập nhật; gate vẫn không Armed, serial vẫn là 1 và `ReadAcceptedCounts` trả false cùng ba output 0. Sửa đúng rồi Arm thành công mới cấp serial2. Không bỏ qua Disarm để ép đổi bản đang sử dụng.

Tiêu chí bàn giao: baseline có oracle rõ; ca duplicate bị từ chối toàn bộ; ca `Glass` đứng trước `glass` chỉ báo lỗi format của bản ghi sai; GateA không giúp GateB qua rule; bằng chứng của từng cổng có nhãn riêng. Chỉ đánh PASS khi có kết quả thực cho chính tiêu chí ấy.

## 4. Chuẩn bị module và danh mục artifact

Tạo project thử nghiệm C++ Blank, không cần chỉnh project sản phẩm đang làm việc. Dùng module `GalleryValidationLab` trong các tên mẫu. Trong Build.cs hiện có, bảo đảm dependency:

```csharp
PublicDependencyModuleNames.AddRange(
    new string[] { "Core", "CoreUObject", "Engine" });
```

Đây là phần bổ sung dependency, không thay toàn bộ Build.cs. Hook UObject được bọc WITH_EDITOR; không cần thêm UnrealEd.

Bảy tệp của ca:

```text
Public/GalleryManifestValidation.h
Private/GalleryManifestValidation.cpp
Public/GalleryTourManifest.h
Private/GalleryTourManifest.cpp
Public/GalleryManifestGate.h
Private/GalleryManifestGate.cpp
Private/Tests/GalleryManifestValidationTest.cpp
```

Hai header có UCLASS/USTRUCT phải giữ generated include ở cuối danh sách include. Header native validator không có generated include vì không khai báo kiểu reflected. Test có conditional compile của framework như được ghi trong tệp; nó không chạy trong Shipping chỉ vì tồn tại trong cây Source.

## 5. Validator native: báo lỗi có địa chỉ và không phụ thuộc World

### 5.1. GalleryManifestValidation.h

Room nằm trong native model dưới dạng int32 với hai mã được công bố. Asset adapter chuyển enum sang mã ấy; validator không phụ thuộc header generated và test không cần tạo UObject. Đây là ranh giới của fixture, không phải lời khuyên thay mọi enum của game bằng số nguyên.

```cpp
#pragma once

#include "CoreMinimal.h"

namespace GalleryManifest
{
    constexpr int32 SchemaV1 = 1;
    constexpr int32 AtriumRoom = 0;
    constexpr int32 ArchiveRoom = 1;
    constexpr int32 MaxRecords = 32;

    struct FExhibitInput
    {
        FString Id;
        FString Caption;
        int32 Room = AtriumRoom;
        bool bMeshAvailable = false;
    };

    struct FStopInput
    {
        FString Id;
        FString TargetExhibitId;
        int32 Room = AtriumRoom;
        float DurationSeconds = 5.0f;
    };

    struct FInput
    {
        int32 SchemaVersion = SchemaV1;
        TArray<FExhibitInput> Exhibits;
        TArray<FStopInput> Stops;
    };

    struct FIssue
    {
        FString Path;
        FString Code;
        FString Message;
    };

    struct FReport
    {
        bool bComplete = false;
        TArray<FIssue> Issues;

        bool IsAcceptable() const
        {
            return bComplete && Issues.IsEmpty();
        }

        FString ToStableText() const;
        bool HasIssue(const FString& Path, const FString& Code) const;
    };

    GALLERYVALIDATIONLAB_API bool IsWellFormedId(const FString& Id);
    GALLERYVALIDATIONLAB_API void Validate(
        const FInput& Input,
        FReport& OutReport);
}
```

`bMeshAvailable` không phải giả một mesh. Nó là dữ kiện đầu vào mà adapter đã phân loại khi snapshot. Một test đặt cờ true chỉ kiểm chứng quy tắc “nếu reference được báo available thì không phát lỗi thiếu”, không chứng minh một UObject tồn tại.

### 5.2. GalleryManifestValidation.cpp — helper và schema gate

```cpp
#include "GalleryManifestValidation.h"

namespace GalleryManifest
{
namespace
{
    bool IsKnownRoom(const int32 Room)
    {
        return Room == AtriumRoom || Room == ArchiveRoom;
    }

    void AddIssue(
        FReport& Report,
        const FString& Path,
        const TCHAR* Code,
        const FString& Message)
    {
        FIssue Issue;
        Issue.Path = Path;
        Issue.Code = Code;
        Issue.Message = Message;
        Report.Issues.Add(MoveTemp(Issue));
    }

    FString ExhibitPath(const int32 Index)
    {
        return FString::Printf(TEXT("Exhibits[%02d]"), Index);
    }

    FString StopPath(const int32 Index)
    {
        return FString::Printf(TEXT("Stops[%02d]"), Index);
    }

    void SortReport(FReport& Report)
    {
        Report.Issues.Sort(
            [](const FIssue& A, const FIssue& B)
            {
                const int32 P = A.Path.Compare(
                    B.Path, ESearchCase::CaseSensitive);
                if (P != 0)
                {
                    return P < 0;
                }

                const int32 C = A.Code.Compare(
                    B.Code, ESearchCase::CaseSensitive);
                if (C != 0)
                {
                    return C < 0;
                }

                return A.Message.Compare(
                    B.Message, ESearchCase::CaseSensitive) < 0;
            });
    }

    void ValidateId(
        const FString& Id,
        const FString& Path,
        FReport& Report)
    {
        if (Id.IsEmpty())
        {
            AddIssue(Report, Path, TEXT("ID_MISSING"),
                TEXT("A required identifier is empty."));
        }
        else if (!IsWellFormedId(Id))
        {
            AddIssue(Report, Path, TEXT("ID_FORMAT"),
                TEXT("Use 1-24 chars: initial a-z, then a-z, 0-9 or '-'."));
        }
    }
}

bool IsWellFormedId(const FString& Id)
{
    if (Id.Len() < 1 || Id.Len() > 24)
    {
        return false;
    }

    if (Id[0] < TEXT('a') || Id[0] > TEXT('z'))
    {
        return false;
    }

    for (const TCHAR C : Id)
    {
        const bool bLetter = C >= TEXT('a') && C <= TEXT('z');
        const bool bDigit = C >= TEXT('0') && C <= TEXT('9');

        if (!bLetter && !bDigit && C != TEXT('-'))
        {
            return false;
        }
    }

    return true;
}

FString FReport::ToStableText() const
{
    FString Text = FString::Printf(
        TEXT("complete=%d acceptable=%d issues=%d"),
        bComplete ? 1 : 0,
        IsAcceptable() ? 1 : 0,
        Issues.Num());

    for (const FIssue& Issue : Issues)
    {
        Text += FString::Printf(
            TEXT("\n%s | %s | %s"),
            *Issue.Path, *Issue.Code, *Issue.Message);
    }

    return Text;
}

bool FReport::HasIssue(
    const FString& Path,
    const FString& Code) const
{
    for (const FIssue& Issue : Issues)
    {
        if (Issue.Path.Equals(Path, ESearchCase::CaseSensitive)
            && Issue.Code.Equals(Code, ESearchCase::CaseSensitive))
        {
            return true;
        }
    }

    return false;
}

void Validate(const FInput& Input, FReport& OutReport)
{
    OutReport = FReport{};

    if (Input.SchemaVersion != SchemaV1)
    {
        AddIssue(OutReport, TEXT("SchemaVersion"),
            TEXT("SCHEMA_UNSUPPORTED"),
            TEXT("This validator accepts schema version 1 only."));
        SortReport(OutReport);
        return;
    }

    const bool bExhibitCountOk =
        Input.Exhibits.Num() >= 1
        && Input.Exhibits.Num() <= MaxRecords;

    const bool bStopCountOk =
        Input.Stops.Num() >= 1
        && Input.Stops.Num() <= MaxRecords;

    if (!bExhibitCountOk)
    {
        AddIssue(OutReport, TEXT("Exhibits"),
            TEXT("EXHIBIT_COUNT"),
            TEXT("Expected between 1 and 32 exhibit records."));
    }

    if (!bStopCountOk)
    {
        AddIssue(OutReport, TEXT("Stops"),
            TEXT("STOP_COUNT"),
            TEXT("Expected between 1 and 32 stop records."));
    }

    if (!bExhibitCountOk || !bStopCountOk)
    {
        SortReport(OutReport);
        return;
    }

    TMap<FString, int32> ExhibitCounts;
    TMap<FString, int32> StopCounts;
```

Hai đoạn tiếp theo **tiếp tục cùng hàm Validate**, không mở thêm namespace hoặc tạo một implementation khác. Tách đoạn để đọc từng pass, không chia chúng thành ba hàm có biến cục bộ không nhìn thấy nhau.

### 5.3. GalleryManifestValidation.cpp — trường cục bộ và đếm ID

```cpp
    for (int32 I = 0; I < Input.Exhibits.Num(); ++I)
    {
        const FExhibitInput& E = Input.Exhibits[I];
        const FString Path = ExhibitPath(I);

        ValidateId(E.Id, Path + TEXT(".Id"), OutReport);

        if (IsWellFormedId(E.Id))
        {
            ++ExhibitCounts.FindOrAdd(E.Id);
        }

        if (E.Caption.TrimStartAndEnd().IsEmpty())
        {
            AddIssue(OutReport, Path + TEXT(".Caption"),
                TEXT("CAPTION_MISSING"),
                TEXT("A visible caption is required."));
        }

        if (!IsKnownRoom(E.Room))
        {
            AddIssue(OutReport, Path + TEXT(".Room"),
                TEXT("ROOM_INVALID"),
                TEXT("Room must be Atrium or Archive."));
        }

        if (!E.bMeshAvailable)
        {
            AddIssue(OutReport, Path + TEXT(".DisplayMesh"),
                TEXT("MESH_UNAVAILABLE"),
                TEXT("The assigned mesh is not available in this snapshot."));
        }
    }

    for (int32 I = 0; I < Input.Stops.Num(); ++I)
    {
        const FStopInput& S = Input.Stops[I];
        const FString Path = StopPath(I);

        ValidateId(S.Id, Path + TEXT(".Id"), OutReport);
        ValidateId(S.TargetExhibitId,
            Path + TEXT(".TargetExhibitId"), OutReport);

        if (IsWellFormedId(S.Id))
        {
            ++StopCounts.FindOrAdd(S.Id);
        }

        if (!IsKnownRoom(S.Room))
        {
            AddIssue(OutReport, Path + TEXT(".Room"),
                TEXT("ROOM_INVALID"),
                TEXT("Room must be Atrium or Archive."));
        }

        if (!FMath::IsFinite(S.DurationSeconds)
            || S.DurationSeconds < 1.0f
            || S.DurationSeconds > 60.0f)
        {
            AddIssue(OutReport, Path + TEXT(".DurationSeconds"),
                TEXT("DURATION_RANGE"),
                TEXT("Duration must be finite and inside [1,60] seconds."));
        }
    }
```

Một caption rỗng không ngăn đếm ID đúng định dạng. Điều này giữ được chẩn đoán riêng: trạm vẫn resolve đúng định nghĩa, trong khi cả manifest không được arm vì caption lỗi. Ngược lại, ID sai format không tham gia lookup. Bài không đoán rằng chuỗi sai đó “chắc muốn nói glass”.

### 5.4. GalleryManifestValidation.cpp — uniqueness rồi quan hệ

```cpp
    for (int32 I = 0; I < Input.Exhibits.Num(); ++I)
    {
        const FExhibitInput& E = Input.Exhibits[I];
        const int32* Count = ExhibitCounts.Find(E.Id);

        if (IsWellFormedId(E.Id) && Count && *Count > 1)
        {
            AddIssue(OutReport,
                ExhibitPath(I) + TEXT(".Id"),
                TEXT("ID_DUPLICATE"),
                FString::Printf(
                    TEXT("Exhibit id '%s' occurs %d times."),
                    *E.Id, *Count));
        }
    }

    for (int32 I = 0; I < Input.Stops.Num(); ++I)
    {
        const FStopInput& S = Input.Stops[I];
        const FString Path = StopPath(I);
        const int32* StopCount = StopCounts.Find(S.Id);

        if (IsWellFormedId(S.Id) && StopCount && *StopCount > 1)
        {
            AddIssue(OutReport, Path + TEXT(".Id"),
                TEXT("ID_DUPLICATE"),
                FString::Printf(
                    TEXT("Stop id '%s' occurs %d times."),
                    *S.Id, *StopCount));
        }

        if (!IsWellFormedId(S.TargetExhibitId))
        {
            continue;
        }

        const int32* TargetCount =
            ExhibitCounts.Find(S.TargetExhibitId);

        if (!TargetCount)
        {
            AddIssue(OutReport, Path + TEXT(".TargetExhibitId"),
                TEXT("TARGET_MISSING"),
                FString::Printf(
                    TEXT("Target '%s' does not identify an exhibit."),
                    *S.TargetExhibitId));
            continue;
        }

        if (*TargetCount != 1)
        {
            AddIssue(OutReport, Path + TEXT(".TargetExhibitId"),
                TEXT("TARGET_AMBIGUOUS"),
                FString::Printf(
                    TEXT("Target '%s' identifies more than one exhibit."),
                    *S.TargetExhibitId));
            continue;
        }

        const FExhibitInput* Target =
            Input.Exhibits.FindByPredicate(
                [&S](const FExhibitInput& E)
                {
                    return IsWellFormedId(E.Id)
                        && E.Id.Equals(S.TargetExhibitId,
                            ESearchCase::CaseSensitive);
                });

        if (!Target)
        {
            AddIssue(OutReport, Path + TEXT(".TargetExhibitId"),
                TEXT("LOOKUP_INCONSISTENT"),
                TEXT("Unique target could not be resolved."));
            continue;
        }

        if (IsKnownRoom(S.Room)
            && IsKnownRoom(Target->Room)
            && S.Room != Target->Room)
        {
            AddIssue(OutReport, Path + TEXT(".TargetExhibitId"),
                TEXT("TARGET_ROOM_MISMATCH"),
                TEXT("Stop and target exhibit belong to different rooms."));
        }
    }

    OutReport.bComplete = true;
    SortReport(OutReport);
}
}
```

Dù có FindByPredicate, nó chỉ chạy sau khi `TargetCount==1`; đây là nơi khác biệt với một lookup first-match ngay từ đầu. Hàm không đọc qua null và không lấy index chưa được xác nhận.

Mọi key đi vào TMap đều đã qua hợp đồng ASCII chữ thường; không dựa vào so sánh mặc định của FString để tạo chính sách phân biệt hoa/thường. Lookup cuối dùng Equals với CaseSensitive và loại ID sai định dạng, tránh chọn nhầm một dòng Glass đứng trước glass. Tài liệu TMap của Epic lưu ý chính sách so sánh/hash và thứ tự không ổn định của map. [TMap — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/map-containers-in-unreal-engine?application_version=5.6)

Không duyệt TMap để sinh issue nên thứ tự hash không lọt vào báo cáo. Pass tổng hợp duyệt lại mảng gốc; cuối cùng SortReport chốt thứ tự công bố. `LOOKUP_INCONSISTENT` là nhánh phòng vệ cho việc bảo trì mã về sau, không phải ca yêu cầu người học sửa bộ nhớ để kích hoạt nó.

Với giới hạn 32 phần tử, lookup tuyến tính sau đếm đủ rõ; cache global sẽ thêm ownership/invalidation ngoài phạm vi.

## 6. Data Asset: chuyển reference thành snapshot đúng phạm vi

### 6.1. GalleryTourManifest.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "GalleryManifestValidation.h"

#if WITH_EDITOR
#include "Misc/DataValidation.h"
#endif

#include "GalleryTourManifest.generated.h"

class UStaticMesh;

UENUM(BlueprintType)
enum class EGalleryManifestRoom : uint8
{
    Atrium = 0,
    Archive = 1
};

USTRUCT(BlueprintType)
struct FGalleryExhibitRecord
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Manifest")
    FString Id;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Manifest")
    FText Caption;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Manifest")
    EGalleryManifestRoom Room = EGalleryManifestRoom::Atrium;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Manifest")
    TObjectPtr<UStaticMesh> DisplayMesh = nullptr;
};

USTRUCT(BlueprintType)
struct FGalleryStopRecord
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Manifest")
    FString Id;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Manifest")
    FString TargetExhibitId;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Manifest")
    EGalleryManifestRoom Room = EGalleryManifestRoom::Atrium;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Manifest")
    float DurationSeconds = 5.0f;
};

UCLASS(BlueprintType)
class GALLERYVALIDATIONLAB_API UGalleryTourManifest : public UDataAsset
{
    GENERATED_BODY()

public:
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Manifest")
    int32 SchemaVersion = 1;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Manifest")
    TArray<FGalleryExhibitRecord> Exhibits;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Manifest")
    TArray<FGalleryStopRecord> Stops;

    GalleryManifest::FInput MakeInput() const;

#if WITH_EDITOR
    virtual EDataValidationResult IsDataValid(
        FDataValidationContext& Context) const override;
#endif
};
```

Picker kiểu StaticMesh không chứng minh đã chọn đúng hiện vật, bounds hoặc collision; những yêu cầu ấy cần rule/ca riêng.

BlueprintReadOnly không đóng băng asset trong C++/Editor; gate chỉ chốt snapshot tại lần nhận. [Properties — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties?application_version=5.6)

### 6.2. GalleryTourManifest.cpp

```cpp
#include "GalleryTourManifest.h"

#include "Engine/StaticMesh.h"

GalleryManifest::FInput UGalleryTourManifest::MakeInput() const
{
    GalleryManifest::FInput Input;
    Input.SchemaVersion = SchemaVersion;
    Input.Exhibits.Reserve(Exhibits.Num());
    Input.Stops.Reserve(Stops.Num());

    for (const FGalleryExhibitRecord& Record : Exhibits)
    {
        GalleryManifest::FExhibitInput E;
        E.Id = Record.Id;
        E.Caption = Record.Caption.ToString();
        E.Room = static_cast<int32>(Record.Room);
        E.bMeshAvailable = IsValid(Record.DisplayMesh.Get());
        Input.Exhibits.Add(MoveTemp(E));
    }

    for (const FGalleryStopRecord& Record : Stops)
    {
        GalleryManifest::FStopInput S;
        S.Id = Record.Id;
        S.TargetExhibitId = Record.TargetExhibitId;
        S.Room = static_cast<int32>(Record.Room);
        S.DurationSeconds = Record.DurationSeconds;
        Input.Stops.Add(MoveTemp(S));
    }

    return Input;
}

#if WITH_EDITOR
EDataValidationResult UGalleryTourManifest::IsDataValid(
    FDataValidationContext& Context) const
{
    const EDataValidationResult ParentResult =
        Super::IsDataValid(Context);

    GalleryManifest::FReport Report;
    GalleryManifest::Validate(MakeInput(), Report);

    for (const GalleryManifest::FIssue& Issue : Report.Issues)
    {
        Context.AddError(FText::FromString(
            FString::Printf(
                TEXT("%s | %s | %s"),
                *Issue.Path, *Issue.Code, *Issue.Message)));
    }

    if (!Report.IsAcceptable()
        || ParentResult == EDataValidationResult::Invalid)
    {
        return EDataValidationResult::Invalid;
    }

    return EDataValidationResult::Valid;
}
#endif
```

Hook trên là tùy chọn tích hợp Editor của ca nhưng đã được viết đầy đủ, không chỉ đặt tên một hàm `Validate` rồi mong Content Browser tự biết nó. API `UObject::IsDataValid(FDataValidationContext&) const` phân biệt Valid, Invalid và NotValidated; context tiếp nhận lỗi. Hai chữ ký được đối chiếu theo API UE 5.5. [UObject::IsDataValid](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/UObject/UObject/IsDataValid/1?application_version=5.5), [FDataValidationContext](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/Misc/FDataValidationContext?application_version=5.5)

Bộ quy tắc riêng của lớp đã thực hiện nên nếu report acceptable và parent không Invalid, trả Valid là chủ đích. Nếu parent Invalid thì không lấy kết quả riêng để che lỗi cha. NotValidated của cha không được đọc là “asset sai”; nó nói cha không cung cấp rule đã validate cho lần ấy.

Các giới hạn phải giữ:

- MakeInput được gọi trên game thread bởi cổng của bài; không chuyển việc đọc UObject/property này sang một task chỉ vì validator native không có World.
- Hard reference có thể kéo mesh vào tập đang dùng. Validator không đo chi phí tải, không khẳng định thiết kế đã tối ưu streaming.
- Snapshot native chỉ giữ cờ availability, không giữ chính mesh. Nó chưa đủ cho một renderer dùng tài nguyên sau này.
- IsValid không là phép kiểm tra một raw pointer tùy ý. Ở đây đích lấy từ property kiểu UObject do engine quản lý; không dựng địa chỉ lỗi để “test validator”.
- MakeInput copy mảng trước khi validator xét count. Giới hạn 32 là ngân sách logic của nội dung do project kiểm soát, không là giới hạn bộ nhớ cho một nguồn nhập không tin cậy.
- Hook chỉ kiểm tra manifest đang được gọi. Nó không tìm manifest khác trong thư mục rồi bảo đảm ID duy nhất toàn dự án.

## 7. Cổng runtime: từ chối trước khi cấp dữ liệu cho consumer

### 7.1. GalleryManifestGate.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GalleryManifestValidation.h"
#include "GalleryManifestGate.generated.h"

class UGalleryTourManifest;

UCLASS()
class GALLERYVALIDATIONLAB_API AGalleryManifestGate : public AActor
{
    GENERATED_BODY()

public:
    AGalleryManifestGate();

    UFUNCTION(BlueprintCallable, Category = "Manifest")
    bool TryArm(FString& OutReason);

    UFUNCTION(BlueprintCallable, Category = "Manifest")
    void Disarm();

    UFUNCTION(BlueprintPure, Category = "Manifest")
    bool ReadAcceptedCounts(
        int32& OutSerial,
        int32& OutExhibits,
        int32& OutStops) const;

    UFUNCTION(BlueprintPure, Category = "Manifest")
    FString GetLastReport() const;

    UFUNCTION(BlueprintPure, Category = "Manifest")
    FString DescribeGate() const;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    UPROPERTY(EditInstanceOnly, Category = "Manifest")
    TObjectPtr<UGalleryTourManifest> Source = nullptr;

    GalleryManifest::FInput Accepted;
    GalleryManifest::FReport LastReport;

    bool bAcceptingCommands = false;
    bool bArmed = false;
    bool bClosed = false;
    int32 LastIssuedSerial = 0;

    bool CanOperate() const;
};
```

Gate không Tick hoặc auto-arm; mỗi yêu cầu phải giữ kết quả riêng trước khi consumer nhận dữ liệu.

### 7.2. GalleryManifestGate.cpp

```cpp
#include "GalleryManifestGate.h"

#include "Engine/World.h"
#include "GalleryTourManifest.h"

AGalleryManifestGate::AGalleryManifestGate()
{
    PrimaryActorTick.bCanEverTick = false;
}

void AGalleryManifestGate::BeginPlay()
{
    Super::BeginPlay();
    bClosed = false;
    bArmed = false;
    Accepted = GalleryManifest::FInput{};
    bAcceptingCommands = true;
}

bool AGalleryManifestGate::CanOperate() const
{
    if (!IsInGameThread()
        || !bAcceptingCommands
        || bClosed)
    {
        return false;
    }

    const UWorld* World = GetWorld();
    return World && World->GetNetMode() == NM_Standalone;
}

bool AGalleryManifestGate::TryArm(FString& OutReason)
{
    OutReason.Reset();

    if (!CanOperate())
    {
        OutReason = TEXT("CONTEXT_UNAVAILABLE");
        return false;
    }

    if (bArmed)
    {
        OutReason = TEXT("ALREADY_ARMED");
        return false;
    }

    if (LastIssuedSerial == MAX_int32)
    {
        OutReason = TEXT("SERIAL_EXHAUSTED");
        return false;
    }

    const UGalleryTourManifest* Manifest = Source.Get();

    if (!IsValid(Manifest))
    {
        LastReport = GalleryManifest::FReport{};

        GalleryManifest::FIssue Issue;
        Issue.Path = TEXT("Source");
        Issue.Code = TEXT("SOURCE_UNAVAILABLE");
        Issue.Message = TEXT("Assign a valid GalleryTourManifest.");
        LastReport.Issues.Add(MoveTemp(Issue));

        OutReason = TEXT("MANIFEST_UNAVAILABLE");
        return false;
    }

    GalleryManifest::FInput Candidate = Manifest->MakeInput();
    GalleryManifest::FReport CandidateReport;
    GalleryManifest::Validate(Candidate, CandidateReport);
    LastReport = MoveTemp(CandidateReport);

    if (!LastReport.IsAcceptable())
    {
        OutReason = TEXT("VALIDATION_REJECTED");
        return false;
    }

    Accepted = MoveTemp(Candidate);
    ++LastIssuedSerial;
    bArmed = true;
    OutReason = TEXT("ARMED");
    return true;
}

void AGalleryManifestGate::Disarm()
{
    if (!CanOperate())
    {
        return;
    }

    bArmed = false;
    Accepted = GalleryManifest::FInput{};
}

bool AGalleryManifestGate::ReadAcceptedCounts(
    int32& OutSerial,
    int32& OutExhibits,
    int32& OutStops) const
{
    OutSerial = 0;
    OutExhibits = 0;
    OutStops = 0;

    if (!CanOperate() || !bArmed)
    {
        return false;
    }

    OutSerial = LastIssuedSerial;
    OutExhibits = Accepted.Exhibits.Num();
    OutStops = Accepted.Stops.Num();
    return true;
}

FString AGalleryManifestGate::GetLastReport() const
{
    return LastReport.ToStableText();
}

FString AGalleryManifestGate::DescribeGate() const
{
    return FString::Printf(
        TEXT("accepting=%d closed=%d armed=%d serial=%d exhibits=%d stops=%d"),
        bAcceptingCommands ? 1 : 0,
        bClosed ? 1 : 0,
        bArmed ? 1 : 0,
        LastIssuedSerial,
        bArmed ? Accepted.Exhibits.Num() : 0,
        bArmed ? Accepted.Stops.Num() : 0);
}

void AGalleryManifestGate::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bAcceptingCommands = false;
    bClosed = true;
    bArmed = false;
    Accepted = GalleryManifest::FInput{};

    Super::EndPlay(EndPlayReason);
}
```

### 7.3. Readiness, báo cáo và serial trả lời ba câu khác nhau

- `TryArm=true` nhận snapshot và cấp serial mới. Nó không spawn mesh, không bắt đầu animation hoặc chứng minh tour đã render đúng.
- `ReadAcceptedCounts=false` đưa mọi output về 0. Giá trị 0 ấy là **không có kết quả được công bố**, không phải đã xác nhận một tour hợp lệ có zero trạm.
- `GetLastReport` trả báo cáo của lần validation hoặc lần thiếu Source gần nhất. Yêu cầu ALREADY_ARMED không chạy validation mới nên không được gắn report cũ cho dữ kiện đã chỉnh sau đó.
- `Disarm` bỏ Accepted nhưng không reset serial và không xóa báo cáo lịch sử. Bản Source vẫn là property trên Actor, nên không hứa tài nguyên đã rời bộ nhớ.
- EndPlay đóng quyền gọi trước khi xóa snapshot. Không sử dụng một reference Actor cũ sau Destroy để kiểm chứng getter còn “an toàn”.

Nếu consumer thật cần mesh, nó không được đọc `bMeshAvailable=true` rồi dereference một reference lấy ở thời điểm khác. Cần thiết kế bản accepted payload mang reference thích hợp và nguồn giữ rõ ràng. Ca này chỉ là cổng kiểm tra cấu hình; không lén mở rộng nó thành một asset loader.

## 8. Test cùng quy tắc bằng dữ kiện xác định

### 8.1. GalleryManifestValidationTest.cpp

Test chỉ gọi đúng validator native. Nó không tạo manifest asset, không nạp mesh và không thực hiện Editor validation menu. Dữ liệu đầu vào nhỏ, không có fuzzing, injection, thử crash hoặc cố dereference sau GC.

```cpp
#include "GalleryManifestValidation.h"

#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"

namespace
{
    GalleryManifest::FInput MakeBaseline()
    {
        GalleryManifest::FInput Input;

        GalleryManifest::FExhibitInput Glass;
        Glass.Id = TEXT("glass");
        Glass.Caption = TEXT("Glass study");
        Glass.Room = GalleryManifest::AtriumRoom;
        Glass.bMeshAvailable = true;
        Input.Exhibits.Add(Glass);

        GalleryManifest::FExhibitInput Paper;
        Paper.Id = TEXT("paper");
        Paper.Caption = TEXT("Paper archive");
        Paper.Room = GalleryManifest::ArchiveRoom;
        Paper.bMeshAvailable = true;
        Input.Exhibits.Add(Paper);

        GalleryManifest::FStopInput Welcome;
        Welcome.Id = TEXT("welcome");
        Welcome.TargetExhibitId = TEXT("glass");
        Welcome.Room = GalleryManifest::AtriumRoom;
        Welcome.DurationSeconds = 5.0f;
        Input.Stops.Add(Welcome);

        GalleryManifest::FStopInput Reading;
        Reading.Id = TEXT("reading");
        Reading.TargetExhibitId = TEXT("paper");
        Reading.Room = GalleryManifest::ArchiveRoom;
        Reading.DurationSeconds = 8.0f;
        Input.Stops.Add(Reading);

        return Input;
    }
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FGalleryManifestValidationTest,
    "GalleryManifest.Validation.LocalAndAggregate",
    EAutomationTestFlags::EditorContext
        | EAutomationTestFlags::EngineFilter)

bool FGalleryManifestValidationTest::RunTest(
    const FString& Parameters)
{
    using namespace GalleryManifest;

    FReport Report;
    const FInput Baseline = MakeBaseline();
    Validate(Baseline, Report);
    TestTrue(TEXT("Baseline is complete"), Report.bComplete);
    TestTrue(TEXT("Baseline is acceptable"), Report.IsAcceptable());
    TestEqual(TEXT("Baseline has zero issues"),
        Report.Issues.Num(), 0);

    FInput Missing = MakeBaseline();
    Missing.Exhibits[0].Caption = TEXT("   ");
    Missing.Exhibits[0].bMeshAvailable = false;
    Validate(Missing, Report);
    TestEqual(TEXT("Two local errors"), Report.Issues.Num(), 2);
    TestTrue(TEXT("Caption has its own address"),
        Report.HasIssue(TEXT("Exhibits[00].Caption"),
            TEXT("CAPTION_MISSING")));
    TestTrue(TEXT("Mesh has its own address"),
        Report.HasIssue(TEXT("Exhibits[00].DisplayMesh"),
            TEXT("MESH_UNAVAILABLE")));

    FInput Duplicate = MakeBaseline();
    Duplicate.Exhibits[1].Id = TEXT("glass");
    Validate(Duplicate, Report);
    TestEqual(TEXT("Two duplicates and two affected references"),
        Report.Issues.Num(), 4);
    TestTrue(TEXT("First duplicate reported"),
        Report.HasIssue(TEXT("Exhibits[00].Id"),
            TEXT("ID_DUPLICATE")));
    TestTrue(TEXT("Second duplicate reported"),
        Report.HasIssue(TEXT("Exhibits[01].Id"),
            TEXT("ID_DUPLICATE")));
    TestTrue(TEXT("Glass reference is ambiguous"),
        Report.HasIssue(TEXT("Stops[00].TargetExhibitId"),
            TEXT("TARGET_AMBIGUOUS")));
    TestTrue(TEXT("Paper no longer exists"),
        Report.HasIssue(TEXT("Stops[01].TargetExhibitId"),
            TEXT("TARGET_MISSING")));

    FReport Repeated;
    Validate(Duplicate, Repeated);
    TestEqual(TEXT("Same input gives stable report"),
        Repeated.ToStableText(), Report.ToStableText());

    FInput WrongRoom = MakeBaseline();
    WrongRoom.Stops[0].TargetExhibitId = TEXT("paper");
    Validate(WrongRoom, Report);
    TestEqual(TEXT("One semantic reference error"),
        Report.Issues.Num(), 1);
    TestTrue(TEXT("Target exists but belongs elsewhere"),
        Report.HasIssue(TEXT("Stops[00].TargetExhibitId"),
            TEXT("TARGET_ROOM_MISMATCH")));

    FInput DuplicateStops = MakeBaseline();
    DuplicateStops.Stops[1].Id = TEXT("welcome");
    Validate(DuplicateStops, Report);
    TestEqual(TEXT("Both duplicate stops reported"),
        Report.Issues.Num(), 2);

    FInput InvalidId = MakeBaseline();
    InvalidId.Exhibits[0].Id = TEXT("Glass");
    Validate(InvalidId, Report);
    TestEqual(TEXT("Bad format plus exact target missing"),
        Report.Issues.Num(), 2);
    TestTrue(TEXT("Uppercase is not silently normalized"),
        Report.HasIssue(TEXT("Exhibits[00].Id"),
            TEXT("ID_FORMAT")));
    TestEqual(TEXT("Input not auto-repaired"),
        InvalidId.Exhibits[0].Id, FString(TEXT("Glass")));

    FInput Mixed = MakeBaseline();
    FExhibitInput BadCase = Mixed.Exhibits[0];
    BadCase.Id = TEXT("Glass");
    BadCase.Room = ArchiveRoom;
    Mixed.Exhibits.Insert(BadCase, 0);
    Validate(Mixed, Report);
    TestEqual(TEXT("Invalid case cannot shadow valid lower-case id"),
        Report.Issues.Num(), 1);
    TestTrue(TEXT("Only bad-case definition is rejected"),
        Report.HasIssue(TEXT("Exhibits[00].Id"), TEXT("ID_FORMAT")));

    FInput Boundary = MakeBaseline();
    Boundary.Stops[0].DurationSeconds = 1.0f;
    Boundary.Stops[1].DurationSeconds = 60.0f;
    Validate(Boundary, Report);
    TestTrue(TEXT("Closed duration boundaries accepted"),
        Report.IsAcceptable());

    Boundary.Stops[1].DurationSeconds = 60.5f;
    Validate(Boundary, Report);
    TestTrue(TEXT("Out-of-range duration rejected"),
        Report.HasIssue(TEXT("Stops[01].DurationSeconds"),
            TEXT("DURATION_RANGE")));

    FInput WrongSchema = MakeBaseline();
    WrongSchema.SchemaVersion = 2;
    Validate(WrongSchema, Report);
    TestFalse(TEXT("Unknown schema is incomplete"), Report.bComplete);
    TestEqual(TEXT("Schema gate reports one issue"),
        Report.Issues.Num(), 1);

    FInput NoExhibits = MakeBaseline();
    NoExhibits.Exhibits.Reset();
    Validate(NoExhibits, Report);
    TestFalse(TEXT("Count gate is incomplete"), Report.bComplete);
    TestTrue(TEXT("Count gate has its own code"),
        Report.HasIssue(TEXT("Exhibits"), TEXT("EXHIBIT_COUNT")));

    Validate(Baseline, Report);
    TestTrue(TEXT("Reusing report resets earlier issues"),
        Report.IsAcceptable());
    TestEqual(TEXT("No stale report lines"), Report.Issues.Num(), 0);

    return true;
}
#endif
```

Các mảng được truy cập ở [0]/[1] đều do MakeBaseline tạo đúng hai phần tử ngay trước đó. Test không lấy index từ report khi chưa kiểm tra count. Các assertion dùng path/code để không phụ thuộc lời diễn giải của Message.

Epic đặt Simple Automation Test trong hạ tầng C++ ngoài hệ UObject, với macro khai báo và vị trí tệp thường là Private/Tests. Test của bài dùng EditorContext, không chứng nhận chạy headless, trên dedicated server hoặc trong bản packaged. [Write C++ Tests — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/write-cplusplus-tests-in-unreal-engine?application_version=5.6)

`return true` cuối hàm không được dùng để bỏ qua kết quả TestTrue/TestEqual đã ghi vào framework. Báo cáo thật phải giữ các assertion và lỗi đầu tiên, không chỉ in dòng “RunTest returned true”.

### 8.2. Oracle cần đọc đúng

Duplicate paper→glass tạo hai ID_DUPLICATE, một TARGET_AMBIGUOUS và một TARGET_MISSING; không so Room khi chưa có đích duy nhất. Glass sai format không vào lookup nên có thêm lỗi ở nơi dùng glass. Count gate trả incomplete và chưa quét target. Ca cuối tái dùng Report sau lỗi để xác nhận không giữ issue cũ.

## 9. Tích hợp asset và cổng Editor

Build bảy tệp với đúng module/macro; dừng tại lỗi UHT/compiler đầu tiên. Trong Content Browser tạo Data Asset lớp GalleryTourManifest, đặt DA_TourValid, điền baseline và gán hai mesh hợp lệ. Tạo bản sao cho từng ca sai; không xóa asset thật để tạo lỗi.

Tạo Blueprint con GalleryManifestGate, đặt GateA/GateB trong level trống, gán Source riêng. Controller có reference tới hai gate: phím 1 gọi A.TryArm, 2 gọi A.Disarm, 3 gọi B.TryArm. Sau mỗi lệnh in bool/reason, DescribeGate và GetLastReport. Widget nếu có chỉ đọc, không sửa Armed hoặc Source.

Với Data Validation plugin bật, chọn manifest → Asset Actions → Validate Assets. Một asset pass không chứng minh cả project đã được kiểm tra; Validate Assets and Dependencies và commandlet là các cổng phạm vi khác. [Data Validation — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/data-validation-in-unreal-engine?application_version=5.6)

## 10. Ma trận nghiệm thu

Mỗi ca dùng bản manifest riêng và gate chưa Armed, trừ nơi ghi khác.

| Ca | Đầu vào/thao tác | Kỳ vọng |
|---|---|---|
| V01 | Baseline | Complete/acceptable, zero issue, arm serial1 |
| V02 | Caption A trắng, Mesh A=None | Hai lỗi cục bộ; không Armed |
| V03 | Paper đổi thành glass | Bốn issue của mục 8.2 |
| V04 | Welcome trỏ paper | TARGET_ROOM_MISMATCH |
| V05 | Hai Stop cùng Id | Hai ID_DUPLICATE |
| V06 | glass đổi thành Glass | ID_FORMAT và TARGET_MISSING |
| V07 | Schema=2 | Incomplete, SCHEMA_UNSUPPORTED |
| V08 | Exhibits rỗng | Incomplete, EXHIBIT_COUNT; chưa quét target |
| V09 | Duration=1/60, rồi ca riêng 60,5 | Hai biên nhận; ngoài miền từ chối |
| V10 | Source=None | Không serial mới; SOURCE_UNAVAILABLE |
| V11 | Arm lại khi Armed | ALREADY_ARMED, bản cũ giữ nguyên |
| V12 | Disarm rồi Arm | Không đọc lúc disarm; lần mới serial2 |
| V13 | A đúng, B sai | A không giúp B qua validation |
| V14 | Cùng input kiểm tra hai lần | StableText trùng; input không đổi |

Hồ sơ ghi engine patch/build, target, map, asset path, dữ kiện và kết quả thực. Năm cổng **build, model test, Editor hook, runtime gate, packaged content** hiện đều **NOT RUN**. Mỗi cổng chỉ nhận bằng chứng của chính nó: test mô hình không nạp mesh; hook không chạy gate; gate không chứng nhận rendering hoặc cook.

Sửa Source sau arm không tự cập nhật Accepted. Muốn nhận bản mới, Disarm rồi Arm có chủ đích; report pass cũ không chứng nhận dữ kiện mới.

Khi thực hiện nghiệm thu, tách hồ sơ theo bảng sau; cột trạng thái ở đây vẫn là kế hoạch, không giả log để điền PASS.

| Cổng | Bằng chứng cần lưu sau khi thực hiện | Không được suy ra | Trạng thái hiện tại |
|---|---|---|---|
| Build/UHT | Engine patch, target, cấu hình, kết quả compile và lỗi đầu nếu có | Asset đúng hoặc tour chạy đúng | NOT RUN |
| Test mô hình | Tên test, từng assertion, input và StableText của ca cần đối chiếu | Có UObject/mesh thật, hook hoặc gate đã chạy | NOT RUN |
| Editor IsDataValid | Asset path, snapshot đã chọn, phạm vi menu và lỗi Path/Code | Mọi manifest trong project hoặc runtime đã được chặn | NOT RUN |
| Gate runtime | Map, instance A/B, chuỗi lệnh, bool/reason, serial/counts và report của đúng lượt | Mesh được dựng hoặc snapshot tự theo Source mới | NOT RUN |
| Packaged content | Target, output thực, asset được dùng và kết quả quan sát trên bản đó | Một lượt Editor/model test thay được cổng này | NOT RUN |

Một ghi nhận hữu ích phải nối được **đầu vào → lệnh/cổng → kỳ vọng → quan sát → kết luận trong phạm vi**. Nếu không chạy được một cổng, ghi lý do cùng NOT RUN; không lấy oracle dự kiến ở mục 10 làm cột quan sát.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân hoặc hậu quả | Cách sửa và dấu hiệu kiểm tra lại |
|---|---|---|
| Trùng ID nhưng dùng dòng đầu | Lookup sớm làm đích phụ thuộc thứ tự mảng | Đếm trước, báo mọi ID_DUPLICATE và TARGET_AMBIGUOUS; không resolve Room cho đích chưa duy nhất |
| Chỉ hiện lỗi đầu | Return ở mọi field sai làm mất lỗi độc lập | Gom lỗi trường; chỉ schema/count chặn pass sau; ca V02 phải có hai issue |
| Sửa rồi vẫn báo lỗi cũ | Report chưa reset làm tích lũy lỗi của lượt khác | Reset đầu Validate; chạy ca sai rồi baseline với cùng Report, baseline phải zero issue |
| Đổi ngôn ngữ làm test sai | Parse Message thay vì khóa có cấu trúc | Assert Path/Code; Message chỉ để đọc và không quyết định pass |
| Counts 0 bị xem là dữ liệu hợp lệ | Bỏ qua bool của ReadAcceptedCounts | Chỉ dùng output khi true; false cùng output 0 nghĩa chưa công bố kết quả |
| Editor pass, runtime vẫn dùng dữ liệu sai | Bỏ qua gate vì tin hook đã chạy | Gọi validation trước commit runtime, lưu chứng cứ hook và gate riêng |
| Mesh available nhưng packaged thiếu | Đọc cờ mô hình thành chứng cứ tài nguyên đã cook | Nghiệm thu output/nền tảng đích riêng; giữ packaged là NOT RUN nếu chưa chạy |
| Candidate sai vẫn lọt một phần | Commit từng record trước khi report acceptable | Chỉ gán toàn Accepted sau complete và zero issue; V03 không cấp serial mới |
| Glass che glass dù đã báo ID_FORMAT | Predicate lookup cho ID sai tham gia hoặc bỏ so sánh exact | Giữ IsWellFormedId và Equals CaseSensitive trong lookup; dùng ca Mixed ở mục 8 |
| Arm lại không thấy lỗi Source mới | ALREADY_ARMED không chạy validation mới | Không gắn LastReport cũ cho Source mới; Disarm rồi Arm có chủ đích và lưu report mới |
| Một issue bị hiểu là chỉ còn một lỗi | Báo cáo incomplete đã dừng vì schema/count | Sửa cổng cấu trúc rồi chạy lại; không diễn giải số issue thành toàn bộ lỗi của input |

## 12. Bài thực hành

Mỗi bài bắt đầu từ dữ kiện được nêu riêng, không nối thay đổi của bài trước. Có thể lập bảng oracle trên giấy trước; chỉ ghi kết quả thực thi khi đã chạy đúng cổng.

1. **Đếm đủ ba định nghĩa trùng:** lấy baseline mục 3.1, giữ nguyên paper và hai Stops; thêm hai bản sao đầy đủ của Exhibit glass. Bốn Exhibit nay có ba ID glass, một ID paper; Caption, Room và availability vẫn hợp lệ. Liệt kê từng Path/Code, tổng số issue, complete/acceptable và giải thích có so Room của welcome hay không.
2. **Ba nghĩa của tham chiếu sai:** tạo ba bản baseline độc lập: A đặt mesh của glass=None; B đổi target của welcome thành bronze; C đổi target của welcome thành paper nhưng giữ Room=Atrium. Với mỗi bản, ghi loại lỗi, Path/Code, số issue và liệu gate chưa Armed có cấp serial mới không.
3. **Một lỗi quan sát chưa phải toàn bộ lỗi:** trên baseline mới, đặt SchemaVersion=2 và Caption của glass chỉ chứa khoảng trắng. Dự đoán report lần đầu, rồi chỉ sửa schema về 1 và dự đoán lần sau. Nộp hai hàng complete/acceptable/issue và giải thích vì sao không được kết luận “input chỉ có một lỗi” ở lượt đầu.
4. **Snapshot không tự cập nhật:** giả sử GateA trong đúng ngữ cảnh đã nhận baseline serial1. Sửa Source để welcome trỏ bronze; lần lượt Arm, Disarm, Arm. Lập bảng reason, Armed, serial đã cấp, kết quả ReadAcceptedCounts và thời điểm LastReport thay đổi. Tách serial lịch sử với output serial của lượt đọc thất bại.
5. **Không sửa ngầm, không chọn tùy tiện:** bản baseline X được chèn một Exhibit Glass ở index 0, Room=Archive, các trường khác hợp lệ; glass ban đầu vẫn ở Atrium. Bản baseline Y riêng có hai Exhibit cùng ID glass do đổi paper thành glass, giữ Stops cũ. Nộp oracle X/Y và nhận xét vì sao “lowercase X rồi chọn dòng đầu cho cả hai bản” không phải cách sửa validator.
6. **Viết kết luận bằng chứng:** hồ sơ giả định chỉ có kết quả các assertion của test native ở mục 8, chưa build/tích hợp hook và gate của project sản phẩm, chưa thử asset thật hoặc packaged. Viết một câu kết luận được phép, một câu không được phép và bảng cổng nào còn NOT RUN. Phân biệt một test đã chạy ở môi trường ghi nhận với fixture trong bài hiện chưa được thực thi.

<details>
<summary>Đáp án và lý giải bài thực hành 1–6</summary>

1. Complete=true, acceptable=false, tổng bốn issue: ID_DUPLICATE ở Exhibits[00].Id, Exhibits[02].Id và Exhibits[03].Id; TARGET_AMBIGUOUS ở Stops[00].TargetExhibitId. Paper vẫn tồn tại duy nhất nên reading không missing. Glass chưa duy nhất nên không so Room của welcome. Đây khác ca V03, nơi paper bị đổi tên và không còn tồn tại.
2. A có một MESH_UNAVAILABLE ở Exhibits[00].DisplayMesh: ID vẫn resolve được nhưng reference không available trong snapshot. B có một TARGET_MISSING ở Stops[00].TargetExhibitId: bronze đúng format nhưng không có định nghĩa. C có một TARGET_ROOM_MISMATCH tại cùng Path: paper tồn tại duy nhất nhưng ở Archive. Cả ba complete=true, acceptable=false; gate hợp lệ nhưng chưa Armed đều trả VALIDATION_REJECTED, không cấp serial mới.
3. Lượt đầu incomplete, unacceptable và một SCHEMA_UNSUPPORTED tại SchemaVersion; validator chưa xét Caption. Lượt sau complete nhưng unacceptable, một CAPTION_MISSING tại Exhibits[00].Caption. Hai lượt đều có một issue nhưng phạm vi đã xét khác nhau; chỉ kết quả hoàn tất mới mô tả hết bộ quy tắc v1 trong ngân sách của fixture.
4. Arm đầu sau khi sửa trả ALREADY_ARMED: vẫn Armed, serial đã cấp=1, đọc thành công trả 1/2/2 và LastReport vẫn là baseline cũ. Disarm không có reason trả về, bỏ Accepted; đọc false với output 0/0/0 nhưng serial lịch sử vẫn 1, report không đổi. Arm cuối trả VALIDATION_REJECTED, cập nhật LastReport với TARGET_MISSING; vẫn không Armed, không cấp serial2 và đọc false với output 0/0/0. Nếu ngữ cảnh không hợp lệ thì nhánh khác áp dụng; giả định bài đã loại trường hợp đó.
5. X chỉ có ID_FORMAT ở Exhibits[00].Id; complete=true, acceptable=false. Glass không vào count/lookup, nên welcome resolve glass ở Atrium, không có lỗi Room. Y có hai ID_DUPLICATE, TARGET_AMBIGUOUS ở welcome và TARGET_MISSING ở reading, tổng bốn issue như V03. Lowercase sẽ sửa input và tạo trùng mới; chọn dòng đầu lại che ambiguity và làm kết quả phụ thuộc thứ tự. Chỉ biên soạn lại dữ liệu có chủ đích rồi chạy lại, không “chữa” trong Validate.
6. Câu được phép: “Các assertion native đã ghi nhận kiểm chứng các quy tắc trên input giá trị tại đúng môi trường test đó.” Câu không được phép: “Tour đã chạy đúng và mesh chắc chắn có trong bản packaged.” Với project chưa tích hợp, build/UHT của tích hợp, Editor hook, runtime gate và packaged đều NOT RUN; test mô hình chỉ đánh theo hồ sơ thực có. Riêng tình trạng artifact bài này vẫn giữ mọi cổng NOT RUN như mục 1, không kế thừa kết quả giả định của bài tập.

</details>

## 13. Câu hỏi tự kiểm tra

1. Complete có đồng nghĩa acceptable?
2. Vì sao đếm trước lookup?
3. Hai namespace có thể cùng một ID?
4. Typed property chứng minh mesh đúng nội dung?
5. Vì sao sort report?
6. Editor hook có tự xuất hiện từ tên Validate?
7. Disarm có unload mesh?
8. Cờ availability của test có tạo UObject?
9. Report cũ có mô tả Source mới?
10. Snapshot pass có bảo đảm lần đọc sau?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Không. Complete nói đã xét hết rule v1 trong ngân sách; acceptable còn đòi không có issue. Schema/count bị chặn thì ngay cả complete cũng false.
2. Để phân biệt zero/one/many trước khi chọn đích: zero là missing, nhiều là ambiguous; chỉ một mới đủ điều kiện so Room.
3. Có. Exhibit và Stop có namespace riêng, nên một ID xuất hiện một lần ở mỗi danh sách không tạo ID_DUPLICATE.
4. Chưa. Typed property giới hạn loại tài nguyên; không xác nhận hình ảnh, collision hay ý nghĩa hiện vật đã đúng.
5. Để cùng input có báo cáo đối chiếu được theo Path/Code/Message. Không dựa vào thứ tự duyệt TMap, cũng không coi index là ID bền qua lần sửa mảng.
6. Không. Hàm native Validate không tự được Editor phát hiện; adapter IsDataValid chuyển lỗi vào Context. Cổng runtime vẫn cần lời gọi rõ trước commit.
7. Không. Disarm chỉ bỏ snapshot giá trị; Source property và holder khác vẫn có thể giữ mesh. Nó cũng không reset serial lịch sử hoặc LastReport.
8. Không. Cờ true chỉ mô hình hóa availability mà adapter cung cấp; test này không tạo hay load UObject và không xác nhận cook.
9. Không. LastReport gắn lần kiểm tra thực gần nhất; nhánh ALREADY_ARMED bỏ qua kiểm tra nên không cho kết luận về Source mới sửa.
10. Không. Snapshot chỉ mang dữ kiện giá trị của lần nhận, không giữ mesh payload. Consumer phải tôn trọng owner/ngữ cảnh, bool đọc thành công và vòng đời; không dereference tài nguyên lấy ở thời điểm khác dựa trên cờ cũ.

</details>

## 14. Checklist nghiệm thu

- [ ] Chốt schema/miền ID/count trước khi viết rule.
- [ ] Tách local, uniqueness và reference rule.
- [ ] Báo đủ nơi trùng và nơi ambiguous.
- [ ] Không sửa nguồn hoặc tự chọn fallback.
- [ ] Reset/sort report và kiểm tra lặp.
- [ ] Chỉ commit sau complete và zero issue.
- [ ] Bỏ qua output khi gate chưa Armed.
- [ ] Giữ chứng cứ model/hook/gate/output riêng.
- [ ] Không dùng report cũ cho Source mới.
- [ ] Giữ NOT RUN cho ca chưa thực hiện.
- [ ] Dùng ca Mixed để xác nhận Glass sai format không che glass hợp lệ.
- [ ] Đối chiếu V11/V12: ALREADY_ARMED không đổi report, Disarm không reset serial, lần nhận mới mới tăng serial.
- [ ] Ghi asset path và input snapshot cùng Path/Code trước khi so báo cáo qua hai lần biên soạn.

## 15. Tài liệu tham khảo chính thức

- [Data Validation — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/data-validation-in-unreal-engine?application_version=5.6): phạm vi plugin/menu và điểm mở rộng.
- [UObject::IsDataValid — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/UObject/UObject/IsDataValid/1?application_version=5.5): chữ ký hook/kết quả.
- [FDataValidationContext — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/Misc/FDataValidationContext?application_version=5.5): header và AddError, dùng khi chuyển issue sang chẩn đoán Editor.
- [Properties — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties?application_version=5.6): specifier và metadata property, để không nhầm quyền biên tập với quy tắc nghiệp vụ runtime.
- [TMap — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/map-containers-in-unreal-engine?application_version=5.6): key/hash và thứ tự phần tử, làm nền cho quyết định đếm ID rồi sort report.
- [Write C++ Tests — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/write-cplusplus-tests-in-unreal-engine?application_version=5.6): khai báo Automation Test, flags và vị trí tệp, không phải kết quả thực thi của fixture.

Properties, TMap và Write C++ Tests UE5.6 cũng đã được dẫn tại phần sử dụng. API 5.5 cần đối chiếu header của engine thực tế; các nguồn không chứng nhận fixture đã build. GalleryManifestLab, rule, dữ kiện và oracle là thiết kế học tập riêng, chưa là kết quả thực thi.
