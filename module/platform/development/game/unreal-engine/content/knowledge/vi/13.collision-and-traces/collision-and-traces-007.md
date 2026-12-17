# Hiển thị debug draw để kiểm tra hình va chạm và đường truy vấn

> **Trọng tâm:** Debug draw là cách đưa dữ liệu chẩn đoán lên không gian của màn chơi, không phải cách bật va chạm cho một vật thể. Một hình hộp được vẽ đẹp và một đường màu xanh vẫn có thể mô tả sai dữ liệu nếu người viết vẽ từ biến khác với biến đã dùng để truy vấn. Bài này xây dựng một góc bảo tàng ảo nhỏ để đọc đồng thời hình vẽ, kết quả truy vấn và quy tắc chấp nhận nhãn hiện vật.
>
> **Nguyên tắc cốt lõi:** Một lần query tạo một snapshot; log và debug draw phải đọc cùng snapshot đó, còn replay không query lại. Chỉ kết luận về collision từ dữ liệu truy vấn cùng điều kiện cảnh, không từ màu đường, hình hộp hoặc `drawSubmitted` đứng riêng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt hình học hiển thị, hình học collision, đường truy vấn và hình vẽ chẩn đoán.
2. Vẽ một hộp có tâm, nửa kích thước và hướng quay đúng hệ tọa độ.
3. Ghi lại một lần truy vấn rồi dùng chính bản ghi đó để vẽ, thay vì truy vấn lần thứ hai.
4. Tách kết quả blocking của engine khỏi việc ứng dụng có chấp nhận nhãn hiện vật hay không.
5. Giới hạn thời gian sống, tần suất và phạm vi debug draw mà không sửa hành vi collision để làm hình ảnh “đúng”.
6. Lập hồ sơ kiểm tra có dữ kiện, kết quả dự kiến, giới hạn và bằng chứng thực tế.

## 1. Phạm vi và điều kiện thực hành

Trong chương **Va chạm và truy vấn** của Unreal Engine, bài này dùng C++ và Blueprint để quan sát một góc bảo tàng ảo. Đoạn kiểm tra cố định đi ngang bảng nhãn; kính có thể chặn trước nhãn, còn bệ nằm thấp hơn. Ứng dụng chỉ nhận đúng collision component của nhãn.

Sản phẩm không có điều khiển camera, mô phỏng động lực học hoặc replication. Kết quả không đại diện mọi loại trace, query bất đồng bộ hay toàn bộ physics. Cần biết Actor/Component, transform local/world, centimet và Output Log.

Chữ ký API đối chiếu tài liệu Epic UE 5.5 ở cuối bài. Với engine khác, đọc header tương ứng và biên dịch trong dự án thử trước. **Bài viết không khẳng định đã biên dịch, chạy PIE, đo hiệu năng hay kiểm thử bản đóng gói.** Không sửa preset collision toàn dự án đang có người khác dùng chỉ để làm phòng thử.

## 2. Bốn lớp thông tin phải tách biệt

| Lớp | Trong bảo tàng ảo | Câu hỏi nó trả lời | Không chứng minh được |
|---|---|---|---|
| Render | Mesh tấm kính, bệ và chữ trên bảng | Người dùng đang thấy gì? | Những bề mặt nào đang tham gia query |
| Collision | Ba `UBoxComponent` của fixture | Component nào có hình đơn giản và response nào? | Đoạn cụ thể đã chạm component nào |
| Query | Một lần `LineTraceSingleByChannel` | Có blocking hit đầu tiên trên đoạn không? | Ứng dụng có nên nhận nhãn đó không |
| Debug draw | Hộp, đường và điểm do ta gửi đi vẽ | Dữ liệu ta đang trực quan hóa là gì? | Physics thực sự có dùng đúng mọi dữ liệu đang được vẽ không |

Một mesh có thể hiện rõ trên màn hình nhưng không có collision. Ngược lại, một box collision có thể vô hình trong gameplay nhưng vẫn chặn query. Đổi màu đường vẽ không sửa hai tình trạng đó.

Trong bài này, ba box vừa là collision component do ta chủ động cấu hình, vừa là nguồn lấy dữ liệu để vẽ hộp. Điều này làm việc đối chiếu dễ hơn, nhưng vẫn cần bằng chứng truy vấn. Hình hộp được vẽ từ một `Center/Extent/Rotation` tự chọn không tự động trở thành “collision thật” của một Static Mesh bất kỳ.

### 2.1. Blocking hit khác với nhãn được chấp nhận

LineTraceSingleByChannel trả về blocking hit đầu tiên theo channel; ứng dụng còn yêu cầu Hit Component chính là LabelBox và không dùng kết quả start penetrating. Kính là blocking hit hợp lệ nhưng không phải nhãn hợp lệ. Vì ba box cùng thuộc một Actor, chỉ so Hit Actor không phân biệt được chúng. [API LineTraceSingleByChannel](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UWorld/LineTraceSingleByChannel?application_version=5.5)

### 2.2. Quy ước màu thuộc ứng dụng

Bài này tự đặt chú giải:

| Hình | Màu | Nghĩa chính xác |
|---|---|---|
| Đoạn đầy đủ Start → End | Xám | Miền truy vấn được yêu cầu |
| Start → ImpactPoint | Xanh lá | Có blocking hit dùng được và ứng dụng nhận đúng LabelBox |
| Start → ImpactPoint | Vàng | Có blocking hit dùng được nhưng không phải LabelBox |
| Điểm Start | Trắng | Đầu đoạn đã ghi lại |
| Điểm End | Xanh lam nhạt | Cuối đoạn đã ghi lại |
| Điểm ImpactPoint | Hồng tím | Điểm kết quả của lần query đã ghi lại |
| Box nhãn | Cam | Hình hộp của LabelBox trong bản ghi |
| Box kính | Tím | Hình hộp của GlassBox trong bản ghi |
| Box bệ | Xanh lam | Hình hộp của PlinthBox trong bản ghi |

Không có hit thì chỉ có đoạn xám và hai đầu đoạn. Không có đường xanh không có nghĩa debug bị hỏng. Với kết quả bắt đầu trong hình, bài giữ đường yêu cầu nhưng không dùng một điểm hay normal chưa đủ tin cậy để kết luận.

Màu xám sau điểm hit **không nói query đã bỏ qua kính rồi tiếp tục tìm nhãn**. Nó chỉ nhắc lại End của yêu cầu ban đầu. Single blocking trace không cung cấp danh sách mọi vật thể phía sau blocking hit đầu tiên.

## 3. Dữ liệu hình học: tâm, extent và transform

### 3.1. Extent là nửa kích thước

Với hộp trục thẳng có tâm `C=(300,0,120)` và extent `E=(5,45,30)`:

- Khoảng X là `[295,305]`.
- Khoảng Y là `[-45,45]`.
- Khoảng Z là `[90,150]`.
- Kích thước đầy đủ là `(10,90,60)` cm.

Nếu nhập kích thước đầy đủ vào tham số extent, hộp vẽ ra lớn gấp đôi theo từng chiều. Một đường vốn lệch khỏi collision có thể trông như đi qua hộp, tạo ra kết luận sai rằng engine bỏ sót hit.

`UBoxComponent` có API lấy extent đã tính scale của component. Với fixture này, ta lấy tâm world, extent đã scale và quaternion world rồi vẽ cùng một hộp. [UBoxComponent](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UBoxComponent?application_version=5.5)

### 3.2. Không trộn local và world

Không truyền GetRelativeLocation vào helper yêu cầu tâm world. Lỗi có thể tạm ẩn khi Actor ở gốc rồi lộ ra khi dịch fixture. Trong bài, lấy GetComponentLocation, GetScaledBoxExtent và GetComponentQuat của cùng component, tại cùng thời điểm capture.

Overload DrawDebugBox có rotation nhận đủ tâm, extent và quaternion. Nếu bỏ hướng quay, hình vẽ có thể là hộp trục thẳng trong khi component đã quay. [DrawDebugBox với rotation](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/DrawDebugBox/2?application_version=5.5)

### 3.3. Các giới hạn chủ động của bài

Fixture không nhận transform tùy ý:

- Actor và cả ba box phải có scale world gần `(1,1,1)`.
- Không có parent tạo biến dạng phức tạp.
- Box có relative rotation bằng không theo thiết lập ban đầu.
- Ma trận kết quả số ở dưới dùng Actor tại world origin, rotation bằng không.
- Có thể khảo sát dịch chuyển/quay cả fixture như một thử nghiệm riêng, nhưng phải đổi hệ tọa độ kỳ vọng tương ứng.
- Scale âm, scale không đồng nhất và hình collision compound không thuộc hợp đồng nghiệm thu của mã tối thiểu.

Giới hạn này không tuyên bố Unreal không hỗ trợ các trường hợp khác. Nó giữ cho phép đối chiếu “hộp vẽ có cùng dữ liệu với hộp query hay không” có thể tính tay và lặp lại.

## 4. Sản phẩm mẫu hoàn chỉnh: Gallery Debug Fixture

### 4.1. Cảnh chuẩn

Tạo level trống tên `L_GalleryDebugLab`. Chỉ đặt **một** Actor `GalleryDebugFixture` vào vùng kiểm tra. Không có tường, sàn hoặc mesh khác cắt qua đoạn thử. Nếu cần sàn để định hướng, đặt sàn dưới Z=0 và để nó Ignore Visibility.

Actor có gốc tại `(0,0,0)`, rotation `(0,0,0)`, scale `(1,1,1)`. Các số dưới đây đều là cm:

| Component | Tâm local | Extent | Phạm vi Z | Vai trò |
|---|---:|---:|---:|---|
| LabelBox | (300,0,120) | (5,45,30) | 90 đến 150 | Mặt collision của bảng nhãn |
| GlassBox | (200,0,120) | (5,70,45) | 75 đến 165 | Tấm kính có thể chặn trước nhãn |
| PlinthBox | (320,0,40) | (60,60,40) | 0 đến 80 | Bệ trưng bày, nằm thấp hơn đoạn |

Đoạn chuẩn:

```text
Start = (-100, 0, 120)
End   = ( 500, 0, 120)
Chiều dài = 600 cm
Channel = Visibility
TraceComplex = false
```

Đoạn lệch ngang:

```text
Start = (-100, 100, 120)
End   = ( 500, 100, 120)
```

Ở đoạn lệch, Y=100 lớn hơn nửa bề rộng lớn nhất là 70. Vì vậy không cắt bất kỳ hộp nào trong ba hộp, ngay cả khi các box đang Block Visibility.

### 4.2. Hình minh họa mặt bằng, không phải kết quả chạy

```text
Lát cắt Z=120, Y=0, World X tăng sang phải:

Start           GlassBox          LabelBox             End
 -100            195..205           295..305             500
   o----------------| |---------------| |----------------o

PlinthBox có Z=0..80, không cắt lát cắt này.
```

Có thể thêm mesh bệ, kính và Text Render ghi “Bình gốm phòng A” để nhận diện bảo tàng. Chúng phải No Collision trong phòng thử. Vật liệu trong suốt không quyết định response của kính.

### 4.3. Bốn ca có thể gọi

| Ca | LabelBox / Visibility | GlassBox / Visibility | PlinthBox / Visibility | Đường |
|---|---|---|---|---|
| LabelOnly | Block | Ignore | Block | Chuẩn |
| GlassBlocks | Block | Block | Block | Chuẩn |
| NoBlocking | Ignore | Ignore | Block | Chuẩn |
| OffsetLine | Block | Block | Block | Lệch Y=100 |

Tất cả box có `Collision Enabled = Query Only`, không simulate physics, không phát overlap event. Những lựa chọn này dành cho phòng query tĩnh, không phải preset chuẩn cho mọi trò chơi. Cơ chế response của collision và trace là các phần cấu hình cần xem riêng, thay vì suy từ vẻ ngoài của mesh. [Collision Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-in-unreal-engine---overview?application_version=5.5)

### 4.4. Luồng xử lý

```mermaid
flowchart TD
    A[Người học gọi một ca] --> B[Kiểm tra game world và component]
    B --> C{Transform và enum hợp lệ?}
    C -- Không --> D[Từ chối và ghi lý do]
    C -- Có --> E{Qua khoảng cách lệnh 0.25 giây?}
    E -- Không --> D
    E -- Có --> F[Đặt response của fixture]
    F --> G[Đổi Start End sang world]
    G --> H[Chụp tâm extent rotation của ba box]
    H --> I[Thực hiện đúng một line trace]
    I --> J[Ghi bool hit component impact và thời điểm]
    J --> K[Phân loại Clear LabelAccepted OtherBlocker hoặc bất thường]
    K --> L[Lưu snapshot có số thứ tự]
    L --> M{Được yêu cầu vẽ và build có hỗ trợ?}
    M -- Có --> N[Vẽ từ snapshot không query lại]
    M -- Không --> O[Giữ kết quả query không vẽ]
    N --> P[Ghi báo cáo cùng sequence]
    O --> P
```

Khi đọc luồng, chú ý rằng “vẽ” nằm **sau** việc chốt kết quả. Bật/tắt vẽ không thay đổi channel, response, bool hit hoặc component được chấp nhận.

### 4.5. Vì sao chọn thiết kế này?

| Quyết định | Lý do thiết kế | Rủi ro được kiểm soát |
|---|---|---|
| Ba box có tọa độ, extent và response tường minh | Có thể tính tay mặt gặp đầu tiên rồi đối chiếu với cùng sequence; mesh trang trí không làm đầu vào ngầm | Tránh lấy vẻ ngoài của kính hay bounds của mesh làm bằng chứng collision |
| Query một lần, chụp cả kết quả lẫn hình học, rồi mới vẽ | Log và hình có cùng mốc quan sát; replay giữ đúng dữ kiện cũ kể cả khi component đã dịch | Tránh query lần hai trả kết quả mới nhưng bị trình bày như minh họa cho kết quả cũ |
| So Hit Component với LabelBox, không chỉ so Actor | Kính, nhãn và bệ cùng thuộc một Actor nhưng có ý nghĩa ứng dụng khác nhau | Không nhận nhầm kính thành nhãn chỉ vì blocking hit đúng Actor |
| Tách `drawRequested`, `drawSubmitted` và quan sát hình thực tế | Gửi lệnh vẽ là một bước, còn world/camera/build quyết định người kiểm tra có quan sát được hay không | Không biến một bool submit thành chứng nhận đã thấy hình hoặc query đã đúng |
| Driver hữu hạn, lifetime giới hạn và không flush toàn world | Ca sau dễ tách khỏi ca trước, dữ liệu fixture không xóa hình của công cụ khác | Hạn chế hình chồng nhau và tác động ngoài phạm vi thí nghiệm |

### 4.6. Hợp đồng đầu-cuối và nhánh ngoại lệ

**Đầu vào cố định:** level, ba box, bốn response preset và hai đoạn của mục 4.1–4.3. **Sản phẩm bàn giao:** cặp `GalleryDebugFixture.h/.cpp` nguyên vẹn ở mục 6, một instance trong level cùng driver ở mục 7, và hồ sơ từng ca theo mẫu mục 9. Code và driver tạo thành một fixture tối thiểu; bảng dự kiến không phải biên bản đã chạy.

Một lượt thực hiện hợp lệ đi qua các cổng sau, không bỏ qua cổng lỗi:

1. Xác minh build phát triển, đúng game world, một fixture, transform và component hợp lệ trước khi tạo sample. Chưa biên dịch được thì ghi lỗi cụ thể và để các ca runtime là NOT RUN.
2. Chạy bốn ca riêng theo driver hữu hạn. Với mỗi CAPTURE, ghép log và hình bằng sequence, ca và cửa sổ world; nếu bị REJECT thì không dùng snapshot trước như đầu ra của lệnh mới.
3. Đối chiếu G01–G04: bool blocking, component và phân loại phải phù hợp cùng response; chỉ dùng sai số số học 0.5 cm trong cảnh chuẩn. Không có dữ liệu quan sát thì giữ NOT RUN, không điền PASS từ hình dự kiến.
4. Giữ cảnh không đổi, đối chiếu ca vẽ bật/tắt theo G05; sau đó dùng replay theo G06 để phân biệt dữ liệu lịch sử với một capture mới. Chờ lifetime cũ hết trước khi đánh giá việc ngừng submit.
5. Bàn giao hồ sơ có engine/build/map, đầu vào, dòng report, trạng thái quan sát và sai khác. Chỉ đánh PASS cho hàng thực sự có bằng chứng phù hợp; một hàng FAIL hoặc NOT RUN không bị “bù” bằng ba hàng khác đúng.

**Ngoại lệ và biên cần giữ riêng:** thiếu snapshot dẫn tới `REJECT reason=NoSnapshot`; gọi quá sớm dẫn tới `REJECT reason=CommandRateLimit`; transform ngoài hợp đồng dẫn tới `REJECT reason=MissingComponentOrUnsupportedTransform`. Các nhánh này không tạo sample mới, không phải “query clear”. Nếu query trả về initial overlap hoặc impact không dùng được, lưu trạng thái bất thường và không suy normal mặt ngoài hay nhận nhãn từ điểm đó. Nếu không thấy hình dù submit được, mở nhánh kiểm tra quan sát ở mục 5.3, không đổi response để ép đường xanh. Các quy tắc này là hợp đồng của mẫu, chưa phải kết quả chạy Unreal Engine.

## 5. Hợp đồng giữa query và hình vẽ

### 5.1. Một lần query, một bản ghi

Snapshot chứa:

- Mã ca, sequence và thời gian world khi capture.
- Start và End chính xác đã truyền vào query.
- Bool blocking, trạng thái bắt đầu xuyên hình và component được trả về.
- ImpactPoint và normal nếu kết quả đủ điều kiện để biểu diễn chúng.
- Tâm, extent, hướng của ba box tại thời điểm capture.
- Chuỗi phân loại ứng dụng và tên Actor/component phục vụ log.

Phần replay chỉ đọc bản ghi này. Nó không gọi lại trace và không hỏi component hiện đang ở đâu. Nếu người học dịch bảng nhãn sau capture, replay cố ý vẽ trạng thái cũ. Dữ liệu đó là lịch sử, không phải lời khẳng định về scene hiện tại.

### 5.2. Tránh “bằng chứng tự dựng”

Không vẽ EditedStart/EditedEnd trong khi query dùng ActualStart/ActualEnd. Không query lần thứ hai chỉ để dựng hình cho lần thứ nhất. Khi geometry đổi giữa hai lần, hình mới không giải thích được kết quả cũ. Snapshot chung cho cả log và draw là cơ sở đối chiếu, chưa phải bảo đảm tuyệt đối rằng người viết không còn lỗi.

### 5.3. “Đã gửi lệnh vẽ” khác với “đã nhìn thấy”

Trường `drawSubmitted` trong báo cáo chỉ cho biết hàm mẫu đã gọi các helper vẽ trong điều kiện được cho phép. Nó không xác nhận:

- Cửa sổ PIE đang quan sát đúng world.
- Camera đang nhìn về đúng khu vực.
- Đường không bị che bởi hình khác.
- Độ dày và màu có đủ tương phản.
- GPU đã trình bày frame cho người kiểm tra.
- Bản build đang cài có hành vi giống bản engine đã đối chiếu tài liệu.

Đó là lý do cần kết hợp log, thiết lập cảnh và quan sát thực tế, không dùng một bool “debug thành công” để thay toàn bộ nghiệm thu.

## 6. Cài đặt C++ hoàn chỉnh cho fixture tối thiểu

Tạo lớp Actor tên `GalleryDebugFixture` trong một module game C++ có các dependency thông thường `Core`, `CoreUObject`, `Engine`. Hai file bên dưới thuộc cùng module. Nếu dự án xuất lớp sang module khác, thêm macro export đúng của dự án vào khai báo lớp; không dùng một tên macro giả rồi bỏ nguyên vào dự án.

Lớp không bật Tick, không đặt timer, không tự chạy query trong constructor. Người học gọi một ca từ Blueprint hoặc từ BeginPlay của level thử. Việc giới hạn lệnh áp dụng cho **bộ chạy thí nghiệm này**, không phải đề xuất trì hoãn mọi query gameplay trong trò chơi thật.

### 6.1. GalleryDebugFixture.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GalleryDebugFixture.generated.h"

class UBoxComponent;
class USceneComponent;

UENUM(BlueprintType)
enum class EGalleryDebugCase : uint8
{
    LabelOnly,
    GlassBlocks,
    NoBlocking,
    OffsetLine
};

// Plain value records: no UObject pointers are retained in the snapshot.
struct FGalleryBoxFrame
{
    FString Name;
    FVector Center = FVector::ZeroVector;
    FVector Extent = FVector::ZeroVector;
    FQuat Rotation = FQuat::Identity;
    bool bBlocksVisibility = false;
};

struct FGalleryTraceFrame
{
    bool bValid = false;
    uint64 Sequence = 0;
    EGalleryDebugCase Case = EGalleryDebugCase::LabelOnly;
    double CapturedWorldSeconds = 0.0;

    FVector Start = FVector::ZeroVector;
    FVector End = FVector::ZeroVector;
    bool bBlocking = false;
    bool bStartPenetrating = false;
    bool bUsableImpact = false;
    bool bLabelAccepted = false;

    FVector Impact = FVector::ZeroVector;
    FVector Normal = FVector::ZeroVector;
    FString HitActorName;
    FString HitComponentName;
    FString Classification;
    TArray<FGalleryBoxFrame> Boxes;
};

UCLASS()
class AGalleryDebugFixture : public AActor
{
    GENERATED_BODY()

public:
    AGalleryDebugFixture();

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gallery|Debug")
    bool bDrawEnabled = true;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gallery|Debug",
        meta = (ClampMin = "0.1", ClampMax = "3.0"))
    float DebugLifetime = 2.0f;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Gallery|Debug")
    FString LastReport;

    // True means a new sample was captured, not that a label was accepted.
    UFUNCTION(BlueprintCallable, Category = "Gallery|Debug")
    bool CaptureCase(EGalleryDebugCase Case);

    // No collision query is performed here.
    UFUNCTION(BlueprintCallable, Category = "Gallery|Debug")
    bool ReplayLastCapture();

    // Clears this actor's stored values; does not flush world debug lines.
    UFUNCTION(BlueprintCallable, Category = "Gallery|Debug")
    void DiscardSnapshot();

protected:
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    UPROPERTY(VisibleAnywhere, Category = "Gallery|Fixture")
    TObjectPtr<USceneComponent> SceneRoot;

    UPROPERTY(VisibleAnywhere, Category = "Gallery|Fixture")
    TObjectPtr<UBoxComponent> LabelBox;

    UPROPERTY(VisibleAnywhere, Category = "Gallery|Fixture")
    TObjectPtr<UBoxComponent> GlassBox;

    UPROPERTY(VisibleAnywhere, Category = "Gallery|Fixture")
    TObjectPtr<UBoxComponent> PlinthBox;

    FGalleryTraceFrame LastFrame;
    uint64 NextSequence = 1;
    double NextAllowedWorldSeconds = -1.0;

    bool Reject(const FString& Reason);
    bool TryAdmitCommand();
    bool HasValidFixtureTransform() const;
    void ApplyCase(EGalleryDebugCase Case);
    bool SubmitDebug(const FGalleryTraceFrame& Frame) const;
    static FGalleryBoxFrame ReadBox(const UBoxComponent* Box);
    static const TCHAR* CaseName(EGalleryDebugCase Case);
};
```

Các struct không có `UPROPERTY` vì chúng chỉ chứa dữ liệu giá trị cho một lần quan sát, không cung cấp serialization hoặc replication tự động. Chúng cố ý không giữ con trỏ trần tới Actor/component đã hit. Tên object trong snapshot phục vụ đối chiếu trong một phiên, không phải định danh bền vững giữa các lần mở dự án.

### 6.2. GalleryDebugFixture.cpp

```cpp
#include "GalleryDebugFixture.h"

#include "CollisionQueryParams.h"
#include "Components/BoxComponent.h"
#include "Components/SceneComponent.h"
#include "DrawDebugHelpers.h"
#include "Engine/World.h"

DEFINE_LOG_CATEGORY_STATIC(LogGalleryDebugLab, Log, All);

AGalleryDebugFixture::AGalleryDebugFixture()
{
    PrimaryActorTick.bCanEverTick = false;
    bReplicates = false;

    SceneRoot = CreateDefaultSubobject<USceneComponent>(TEXT("SceneRoot"));
    SetRootComponent(SceneRoot);

    LabelBox = CreateDefaultSubobject<UBoxComponent>(TEXT("LabelBox"));
    LabelBox->SetupAttachment(SceneRoot);
    LabelBox->SetRelativeLocation(FVector(300.0, 0.0, 120.0));
    LabelBox->InitBoxExtent(FVector(5.0, 45.0, 30.0));

    GlassBox = CreateDefaultSubobject<UBoxComponent>(TEXT("GlassBox"));
    GlassBox->SetupAttachment(SceneRoot);
    GlassBox->SetRelativeLocation(FVector(200.0, 0.0, 120.0));
    GlassBox->InitBoxExtent(FVector(5.0, 70.0, 45.0));

    PlinthBox = CreateDefaultSubobject<UBoxComponent>(TEXT("PlinthBox"));
    PlinthBox->SetupAttachment(SceneRoot);
    PlinthBox->SetRelativeLocation(FVector(320.0, 0.0, 40.0));
    PlinthBox->InitBoxExtent(FVector(60.0, 60.0, 40.0));

    UBoxComponent* Boxes[] = {
        LabelBox.Get(), GlassBox.Get(), PlinthBox.Get()
    };

    for (UBoxComponent* Box : Boxes)
    {
        Box->SetMobility(EComponentMobility::Movable);
        Box->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
        Box->SetCollisionObjectType(ECC_WorldDynamic);
        Box->SetCollisionResponseToAllChannels(ECR_Ignore);
        Box->SetGenerateOverlapEvents(false);
        Box->SetSimulatePhysics(false);
        Box->SetHiddenInGame(true);
    }

    ApplyCase(EGalleryDebugCase::LabelOnly);
}

const TCHAR* AGalleryDebugFixture::CaseName(EGalleryDebugCase Case)
{
    switch (Case)
    {
    case EGalleryDebugCase::LabelOnly:
        return TEXT("LabelOnly");
    case EGalleryDebugCase::GlassBlocks:
        return TEXT("GlassBlocks");
    case EGalleryDebugCase::NoBlocking:
        return TEXT("NoBlocking");
    case EGalleryDebugCase::OffsetLine:
        return TEXT("OffsetLine");
    default:
        return TEXT("Invalid");
    }
}

bool AGalleryDebugFixture::Reject(const FString& Reason)
{
    LastReport = FString::Printf(TEXT("REJECT reason=%s"), *Reason);
    UE_LOG(LogGalleryDebugLab, Warning, TEXT("%s"), *LastReport);
    return false;
}

bool AGalleryDebugFixture::TryAdmitCommand()
{
    UWorld* World = GetWorld();
    if (!World || !World->IsGameWorld())
    {
        return Reject(TEXT("GameWorldRequired"));
    }

    const double Now = World->GetTimeSeconds();
    if (Now < NextAllowedWorldSeconds)
    {
        return Reject(TEXT("CommandRateLimit"));
    }

    NextAllowedWorldSeconds = Now + 0.25;
    return true;
}

bool AGalleryDebugFixture::HasValidFixtureTransform() const
{
    if (!IsValid(LabelBox.Get()) ||
        !IsValid(GlassBox.Get()) ||
        !IsValid(PlinthBox.Get()))
    {
        return false;
    }

    const FVector UnitScale(1.0, 1.0, 1.0);
    if (GetActorLocation().ContainsNaN() ||
        GetActorQuat().ContainsNaN() ||
        !GetActorScale3D().Equals(UnitScale, 0.001))
    {
        return false;
    }

    const UBoxComponent* Boxes[] = {
        LabelBox.Get(), GlassBox.Get(), PlinthBox.Get()
    };

    for (const UBoxComponent* Box : Boxes)
    {
        const FVector Extent = Box->GetScaledBoxExtent();
        if (Box->GetComponentLocation().ContainsNaN() ||
            Box->GetComponentQuat().ContainsNaN() ||
            !Box->GetComponentTransform().GetScale3D().Equals(UnitScale, 0.001) ||
            Extent.ContainsNaN() ||
            Extent.X <= 0.0 || Extent.Y <= 0.0 || Extent.Z <= 0.0)
        {
            return false;
        }
    }
    return true;
}

void AGalleryDebugFixture::ApplyCase(EGalleryDebugCase Case)
{
    // Reset only this fixture's response configuration.
    UBoxComponent* Boxes[] = {
        LabelBox.Get(), GlassBox.Get(), PlinthBox.Get()
    };
    for (UBoxComponent* Box : Boxes)
    {
        Box->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
        Box->SetCollisionResponseToAllChannels(ECR_Ignore);
    }

    PlinthBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);

    const bool bNoLabelBlock =
        Case == EGalleryDebugCase::NoBlocking;
    LabelBox->SetCollisionResponseToChannel(
        ECC_Visibility, bNoLabelBlock ? ECR_Ignore : ECR_Block);

    const bool bGlassBlocks =
        Case == EGalleryDebugCase::GlassBlocks ||
        Case == EGalleryDebugCase::OffsetLine;
    GlassBox->SetCollisionResponseToChannel(
        ECC_Visibility, bGlassBlocks ? ECR_Block : ECR_Ignore);
}

FGalleryBoxFrame AGalleryDebugFixture::ReadBox(const UBoxComponent* Box)
{
    FGalleryBoxFrame Frame;
    Frame.Name = Box->GetName();
    Frame.Center = Box->GetComponentLocation();
    Frame.Extent = Box->GetScaledBoxExtent();
    Frame.Rotation = Box->GetComponentQuat();
    Frame.bBlocksVisibility =
        Box->GetCollisionResponseToChannel(ECC_Visibility) == ECR_Block;
    return Frame;
}

bool AGalleryDebugFixture::CaptureCase(EGalleryDebugCase Case)
{
    // Check before ApplyCase so an invalid enum cannot mutate fixture state.
    switch (Case)
    {
    case EGalleryDebugCase::LabelOnly:
    case EGalleryDebugCase::GlassBlocks:
    case EGalleryDebugCase::NoBlocking:
    case EGalleryDebugCase::OffsetLine:
        break;
    default:
        return Reject(TEXT("InvalidCase"));
    }

    if (!HasValidFixtureTransform())
    {
        return Reject(TEXT("MissingComponentOrUnsupportedTransform"));
    }
    if (!TryAdmitCommand())
    {
        return false;
    }

    UWorld* World = GetWorld();
    ApplyCase(Case);

    FGalleryTraceFrame Sample;
    Sample.Sequence = NextSequence++;
    Sample.Case = Case;
    Sample.CapturedWorldSeconds = World->GetTimeSeconds();

    const double Y = Case == EGalleryDebugCase::OffsetLine ? 100.0 : 0.0;
    const FTransform RootTransform = GetActorTransform();
    Sample.Start =
        RootTransform.TransformPosition(FVector(-100.0, Y, 120.0));
    Sample.End =
        RootTransform.TransformPosition(FVector(500.0, Y, 120.0));

    Sample.Boxes.Reserve(3);
    Sample.Boxes.Add(ReadBox(LabelBox.Get()));
    Sample.Boxes.Add(ReadBox(GlassBox.Get()));
    Sample.Boxes.Add(ReadBox(PlinthBox.Get()));

    // Do not ignore 'this': all three query boxes belong to this Actor.
    FCollisionQueryParams Params(
        SCENE_QUERY_STAT(GalleryLabelDebug), false);
    Params.bTraceComplex = false;

    FHitResult Hit(ForceInit);
    const bool bReturnedBlocking = World->LineTraceSingleByChannel(
        Hit, Sample.Start, Sample.End, ECC_Visibility, Params);

    Sample.bBlocking = bReturnedBlocking && Hit.bBlockingHit;
    Sample.bStartPenetrating =
        Sample.bBlocking && Hit.bStartPenetrating;
    Sample.bUsableImpact =
        Sample.bBlocking &&
        !Sample.bStartPenetrating &&
        !Hit.ImpactPoint.ContainsNaN() &&
        !Hit.ImpactNormal.ContainsNaN();

    Sample.HitActorName =
        Sample.bBlocking ? GetNameSafe(Hit.GetActor()) : TEXT("None");
    Sample.HitComponentName =
        Sample.bBlocking ? GetNameSafe(Hit.GetComponent()) : TEXT("None");

    if (Sample.bUsableImpact)
    {
        Sample.Impact = Hit.ImpactPoint;
        Sample.Normal = Hit.ImpactNormal.GetSafeNormal();
    }

    Sample.bLabelAccepted =
        Sample.bUsableImpact && Hit.GetComponent() == LabelBox.Get();

    if (!Sample.bBlocking)
    {
        Sample.Classification = TEXT("Clear");
    }
    else if (Sample.bStartPenetrating)
    {
        Sample.Classification = TEXT("InitialOverlap");
    }
    else if (!Sample.bUsableImpact)
    {
        Sample.Classification = TEXT("InvalidImpact");
    }
    else
    {
        Sample.Classification =
            Sample.bLabelAccepted ? TEXT("LabelAccepted") : TEXT("OtherBlocker");
    }

    Sample.bValid = true;
    LastFrame = MoveTemp(Sample);

    const bool bSubmitted =
        bDrawEnabled && SubmitDebug(LastFrame);

    LastReport = FString::Printf(
        TEXT("CAPTURE seq=%llu case=%s t=%.3f channel=Visibility ")
        TEXT("complex=0 block=%d startInside=%d label=%d class=%s ")
        TEXT("actor=%s component=%s start=%s end=%s impact=%s ")
        TEXT("drawRequested=%d drawSubmitted=%d"),
        static_cast<unsigned long long>(LastFrame.Sequence),
        CaseName(LastFrame.Case),
        LastFrame.CapturedWorldSeconds,
        LastFrame.bBlocking ? 1 : 0,
        LastFrame.bStartPenetrating ? 1 : 0,
        LastFrame.bLabelAccepted ? 1 : 0,
        *LastFrame.Classification,
        *LastFrame.HitActorName,
        *LastFrame.HitComponentName,
        *LastFrame.Start.ToCompactString(),
        *LastFrame.End.ToCompactString(),
        LastFrame.bUsableImpact
            ? *LastFrame.Impact.ToCompactString() : TEXT("NA"),
        bDrawEnabled ? 1 : 0,
        bSubmitted ? 1 : 0);

    UE_LOG(LogGalleryDebugLab, Display, TEXT("%s"), *LastReport);
    for (const FGalleryBoxFrame& Box : LastFrame.Boxes)
    {
        UE_LOG(LogGalleryDebugLab, Display,
            TEXT("BOX seq=%llu name=%s center=%s extent=%s rot=%s blockVis=%d"),
            static_cast<unsigned long long>(LastFrame.Sequence),
            *Box.Name, *Box.Center.ToCompactString(),
            *Box.Extent.ToCompactString(), *Box.Rotation.Rotator().ToCompactString(),
            Box.bBlocksVisibility ? 1 : 0);
    }
    return true;
}

bool AGalleryDebugFixture::SubmitDebug(const FGalleryTraceFrame& Frame) const
{
#if ENABLE_DRAW_DEBUG && !UE_BUILD_SHIPPING && !UE_BUILD_TEST
    UWorld* World = GetWorld();
    if (!Frame.bValid || !World || !World->IsGameWorld() ||
        World->GetNetMode() == NM_DedicatedServer)
    {
        return false;
    }

    const float Life = FMath::IsFinite(DebugLifetime)
        ? FMath::Clamp(DebugLifetime, 0.1f, 3.0f) : 2.0f;
    constexpr bool bPersistent = false;
    constexpr uint8 Depth = 0;

    DrawDebugLine(World, Frame.Start, Frame.End, FColor(120, 120, 120),
                  bPersistent, Life, Depth, 1.0f);
    DrawDebugPoint(World, Frame.Start, 10.0f, FColor::White,
                   bPersistent, Life, Depth);
    DrawDebugPoint(World, Frame.End, 10.0f, FColor::Cyan,
                   bPersistent, Life, Depth);

    // Index order is fixed by CaptureCase: Label, Glass, Plinth.
    const FColor BoxColors[] = {
        FColor(255, 140, 0), FColor(170, 70, 230), FColor(40, 100, 255)
    };
    const int32 Count = FMath::Min(Frame.Boxes.Num(), 3);
    for (int32 Index = 0; Index < Count; ++Index)
    {
        const FGalleryBoxFrame& Box = Frame.Boxes[Index];
        DrawDebugBox(World, Box.Center, Box.Extent, Box.Rotation,
                     BoxColors[Index], bPersistent, Life, Depth, 1.5f);
    }

    if (Frame.bUsableImpact)
    {
        const FColor ResultColor =
            Frame.bLabelAccepted ? FColor::Green : FColor::Yellow;
        DrawDebugLine(World, Frame.Start, Frame.Impact, ResultColor,
                      bPersistent, Life, Depth, 2.5f);
        DrawDebugPoint(World, Frame.Impact, 14.0f, FColor::Magenta,
                       bPersistent, Life, Depth);
        DrawDebugLine(World, Frame.Impact,
                      Frame.Impact + Frame.Normal * 25.0,
                      FColor::Magenta, bPersistent, Life, Depth, 1.5f);
    }
    return true; // Commands submitted, not proof of visibility.
#else
    return false;
#endif
}

bool AGalleryDebugFixture::ReplayLastCapture()
{
    if (!LastFrame.bValid)
    {
        return Reject(TEXT("NoSnapshot"));
    }
    if (!TryAdmitCommand())
    {
        return false;
    }

    // Intentionally do not read current box transforms or query again.
    const bool bSubmitted = bDrawEnabled && SubmitDebug(LastFrame);
    const double Age =
        GetWorld()->GetTimeSeconds() - LastFrame.CapturedWorldSeconds;

    LastReport = FString::Printf(
        TEXT("REPLAY seq=%llu captured=%.3f age=%.3f ")
        TEXT("class=%s drawRequested=%d drawSubmitted=%d queryAgain=0"),
        static_cast<unsigned long long>(LastFrame.Sequence),
        LastFrame.CapturedWorldSeconds, Age,
        *LastFrame.Classification,
        bDrawEnabled ? 1 : 0,
        bSubmitted ? 1 : 0);

    UE_LOG(LogGalleryDebugLab, Display, TEXT("%s"), *LastReport);
    return true;
}

void AGalleryDebugFixture::DiscardSnapshot()
{
    LastFrame = FGalleryTraceFrame();
    LastReport = TEXT("SnapshotDiscarded; existing finite-life drawings may remain");
    UE_LOG(LogGalleryDebugLab, Display, TEXT("%s"), *LastReport);
}

void AGalleryDebugFixture::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    LastFrame = FGalleryTraceFrame();
    Super::EndPlay(EndPlayReason);
}
```

### 6.3. Ba quy tắc tích hợp

- Không thêm Params.AddIgnoredActor(this): toàn bộ box của fixture cùng thuộc Actor này nên sẽ bị bỏ qua.
- Bool trả về của CaptureCase nói thao tác đã tạo sample, không phải đã nhận nhãn. Ca NoBlocking có thể trả true nhưng label=0.
- Một lệnh REJECT không xóa sample trước. Đọc loại dòng và sequence để tránh ghép ảnh cũ với một lệnh thất bại mới.

SetHiddenInGame không tắt collision. ApplyCase chỉ đặt response của ba box, không dọn geometry ngoại lai khỏi level. Nếu hit một component khác, điều tra dữ kiện đó thay vì thêm ignore để ép ra đáp án.

## 7. Tích hợp vào level và điều khiển bằng Blueprint

### 7.1. Chuẩn bị một lượt thử sạch

1. Tạo hoặc mở level thử riêng, không dùng map đang phục vụ gameplay chính.
2. Biên dịch lớp C++ bằng cấu hình phát triển phù hợp với bản engine đang cài. Nếu chưa biên dịch được, dừng ở lỗi cụ thể; đừng ghi rằng bài đã được kiểm thử.
3. Tạo Blueprint kế thừa `GalleryDebugFixture`, đặt tên `BP_GalleryDebugFixture`.
4. Đặt đúng một instance vào level. Kiểm tra Transform của Actor: location bằng không, rotation bằng không, scale bằng một.
5. Kiểm tra ba box có relative location và extent như bảng cảnh chuẩn. Không thêm một box collision phụ vào cùng đoạn thử.
6. Đặt `bDrawEnabled = true`, `DebugLifetime = 2.0`.
7. Mở Output Log, lọc theo `LogGalleryDebugLab`.
8. Đặt góc nhìn xiên để quan sát đoạn X=-100 đến 500 tại Z=120, không đứng trùng đường query.
9. Nếu có mesh trang trí, xác minh chúng No Collision. Trong level thử này, không dùng Transparency để suy ra response.
10. Ghi phiên bản engine, cấu hình build, map và số lượng fixture trước khi chạy.

Khi dùng PIE nhiều cửa sổ, tên world và cửa sổ đang xem rất quan trọng. Mẫu không replicate, không gửi hình vẽ từ server sang client. Quan sát một cửa sổ khác với cửa sổ thực hiện command có thể không cho hình bạn mong đợi.

### 7.2. Driver không dùng Tick

Trong Level Blueprint của level thử:

- Chọn instance `BP_GalleryDebugFixture` trong World Outliner.
- Tạo tham chiếu trực tiếp tới instance đó trong Level Blueprint.
- Từ Event BeginPlay, gọi `Capture Case` với `Case = LabelOnly`.
- Delay 3.0 giây, gọi `Capture Case` với `Case = GlassBlocks`.
- Delay 3.0 giây, gọi `Capture Case` với `Case = NoBlocking`.
- Delay 3.0 giây, gọi `Capture Case` với `Case = OffsetLine`.
- Sau mỗi lệnh, đọc `LastReport` hoặc theo dõi Output Log. Nếu dùng Print String, chỉ in sau lệnh tương ứng, không đọc trước rồi in giá trị cũ.

Driver này tạo bốn sample dự kiến trong một lượt PIE, cách nhau đủ để lifetime mặc định hết trước ca tiếp theo. Delay là công cụ trình diễn; nó không chứng minh thời gian thực trên mọi máy luôn chính xác tuyệt đối. Không đặt vòng lặp vô hạn cho bài.

```text
BeginPlay
  -> CaptureCase(LabelOnly)
  -> Delay(3.0)
  -> CaptureCase(GlassBlocks)
  -> Delay(3.0)
  -> CaptureCase(NoBlocking)
  -> Delay(3.0)
  -> CaptureCase(OffsetLine)
```

Để xem lâu hơn, dùng replay có chủ đích và ghi rõ đang xem sample lịch sử. Không tăng lifetime lên hàng trăm giây rồi chuyển ca liên tiếp; các hộp và đường chồng nhau sẽ làm mất quan hệ một hình với một sample.

### 7.3. Thử bật/tắt vẽ mà không đổi query

Capture LabelOnly khi vẽ bật; giữ report. Đợi hình cũ hết hạn, đặt bDrawEnabled=false rồi capture lại trong fixture không đổi. So block, label, class và component: các trường này cần giữ nguyên. Sequence, thời điểm và trường draw được phép khác.

Tắt vẽ chỉ ngăn submit mới, không xóa hình trước đó. Vì vậy phải đợi lifetime hết trong world đang chạy trước khi kết luận việc tắt có hiệu lực.

### 7.4. Nếu chỉ dùng Blueprint

Có thể thay C++ bằng một Actor Blueprint chứa ba Box Collision, custom event hữu hạn, các biến snapshot và một lần Line Trace By Channel. Lưu Return Value/Out Hit, so Hit Component với LabelBox rồi vẽ từ biến đã lưu. Nếu tự vẽ, để Draw Debug Type của node trace là None để không lẫn hai bộ hình.

Epic có hướng dẫn node trace với tùy chọn For One Frame. Khi xem nhanh, dùng lựa chọn đó; khi cần chú giải ứng dụng và replay, giữ nguyên hợp đồng một query, một snapshot của bài. [Hướng dẫn Blueprint Single Line Trace](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-a-single-line-trace-raycast-by-channel-in-unreal-engine?application_version=5.5)

## 8. Ma trận nghiệm thu có biên định lượng

Các hàng sau là **kết quả dự kiến để kiểm tra**, không phải kết quả đã đo. Điều kiện áp dụng: fixture gốc chuẩn, không có geometry ngoài fixture cắt đoạn, mỗi ca được chạy riêng hoặc cách nhau 3 giây, box chưa bị người học chỉnh vị trí hoặc extent.

### 8.1. Bốn ca cơ sở

| Mã | Input | Blocking / nhãn | Component dự kiến | Điểm dự kiến | Hình dự kiến |
|---|---|---|---|---|---|
| G01 | LabelOnly, Y=0 | 1 / 1 | LabelBox | (295,0,120) | Đường xám đầy đủ; đoạn xanh tới nhãn; điểm hồng tím tại mặt X=295 |
| G02 | GlassBlocks, Y=0 | 1 / 0 | GlassBox | (195,0,120) | Đoạn vàng tới kính; không có đoạn xanh tới nhãn |
| G03 | NoBlocking, Y=0 | 0 / 0 | None | Không áp dụng | Đường xám và hai đầu đoạn; không vẽ impact hoặc normal |
| G04 | OffsetLine, Y=100 | 0 / 0 | None | Không áp dụng | Đường nằm lệch khỏi mọi box; không có điểm hit |

Cho G01 và G02, dùng sai số vị trí cho phép **0.5 cm** khi đọc dữ liệu số trong phòng thử đơn giản. Đây là ngưỡng của bài thực hành, không phải cam kết sai số của mọi query Unreal. Kiểm tra điểm có nằm trên đoạn với cùng sai số; đừng dùng vài pixel trong screenshot để xác nhận sai số centimet.

Ở fixture chuẩn:

- G01: khoảng cách Start đến mặt nhãn là `295 - (-100) = 395` cm.
- G02: khoảng cách Start đến mặt kính là `195 - (-100) = 295` cm.
- Độ dài đoạn là 600 cm.
- Tỉ lệ vị trí tương ứng trên đoạn xấp xỉ 0.65833 và 0.49167.

Các con số này giúp bắt lỗi dùng nhầm End, nhầm extent hoặc nhầm hệ tọa độ. Chúng không thay thế báo cáo `FHitResult` thực tế. Nếu scene đã đổi thì không áp bảng tọa độ cũ để ép kết luận.

### 8.2. Kiểm tra tính độc lập và vòng đời

| Mã | Thao tác | Điều cần giữ | Điều được phép khác |
|---|---|---|---|
| G05 | G01 với vẽ bật rồi tắt | block, label, class, component | sequence, t và trường draw |
| G06 | Capture G01, dịch LabelBox, replay | Snapshot cũ giữ tâm và hit cũ; không query lại | age tăng; geometry hiện tại có thể không trùng hình cũ |
| G07 | G06 rồi capture mới sau khoảng cách lệnh | Sample mới dùng transform hiện tại | component/hit có thể đổi nếu hình không còn cắt đoạn |
| G08 | Gọi replay trước capture | Không vẽ dữ liệu chưa tồn tại | LastReport là REJECT NoSnapshot |
| G09 | Hai lệnh cách nhau 0.10 giây world | Lệnh thứ hai không tạo sample hoặc submit mới | REJECT CommandRateLimit; snapshot trước còn giữ |
| G10 | Đổi lifetime thành 100 trong code gọi ngoài | Lifetime được chặn tối đa 3 giây khi submit | Giá trị thuộc tính có thể vẫn lưu 100; thời gian submit đã clamp |
| G11 | Scale Actor thành (2,1,1) rồi capture | Không áp nghiệm thu fixture gốc | REJECT UnsupportedTransform; không có sample mới |
| G12 | DiscardSnapshot sau capture | Không còn snapshot để replay | Hình cũ có thể tồn tại đến hết lifetime |
| G13 | Kết thúc PIE rồi mở lượt mới | Không tái dùng snapshot của lượt trước | Sequence bắt đầu lại trên instance mới |
| G14 | Build mà nhánh vẽ bị loại | Query và report không được coi hình vẽ là đầu vào | drawSubmitted=0; không yêu cầu debug helper hiện hình |

Cụm reason thực tế cho G11 trong mã là `MissingComponentOrUnsupportedTransform`; tên ngắn trong bảng chỉ mô tả nguyên nhân. Người lập hồ sơ nên chép nguyên văn reason của log.

### 8.3. Kiểm tra biên hình học

Ở GlassBlocks và Z=120, Y=69 còn trong kính, Y=71 đã ngoài kính lẫn nhãn. Dùng hai giá trị nằm rõ hai phía này trước khi khảo sát đúng biên Y=70. Tại Z=79, đoạn còn có thể cắt bệ; tại Z=81 thì ngoài bệ nhưng vẫn trong kính. Vật cản đầu tiên còn phụ thuộc thứ tự mặt theo X, không chỉ số box bị cắt.

Start nằm trong shape hoặc đoạn dài bằng không không thuộc ma trận cơ sở. Ghi điều kiện đó và thiết kế validation riêng; không ép normal mặt ngoài hoặc kết quả G01 cho chúng.

NoBlocking chỉ nói không có box nào chặn đoạn chuẩn. PlinthBox vẫn Block Visibility nhưng nằm thấp hơn, không có nghĩa toàn scene không còn collision.

## 9. Hồ sơ bằng chứng tối thiểu

Mỗi lần kiểm tra lưu ba tầng: cấu hình đầu vào, dữ liệu query và quan sát hình. Screenshot chỉ có giá trị khi biết đúng sequence, world và ca; ảnh đường xanh không sửa được log ghi component=GlassBox label=0.

Dùng mẫu sau và giữ NOT RUN tới khi thực sự chạy:

```text
Engine / build / map:
Fixture count / transform / response:
Case / sequence / world time:
Start / End / channel / complex:
Blocking / start penetrating:
Hit actor / component / classification:
Impact or NA:
Draw requested / submitted:
Current capture or historical replay:
Expected matrix row:
Observed data and screenshot:
PASS / FAIL / NOT RUN:
Difference and next single variable to inspect:
```

Trong ca GlassBlocks, nếu thật sự có report OtherBlocker và hit GlassBox thì chỉ kết luận kính cản đoạn trước nhãn. Không kết luận nhãn thiếu collision, vì query không chứng minh toàn bộ hình phía sau vật cản đầu tiên. Để kiểm tra nhãn, chạy ca LabelOnly mới và ghi rõ response kính đã đổi.

## 10. Lifetime, phạm vi và chi phí

### 10.1. Thời gian sống không phải lịch sử tự động

`DrawDebugLine` và các helper liên quan nhận world và các tùy chọn như lifetime, persistent, depth và thickness. Những tham số này thuộc việc hiển thị, không tham gia phép chọn nhãn. [DrawDebugLine](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/DrawDebugLine?application_version=5.5)

Trong fixture:

- Không dùng persistent vô hạn.
- Mọi submit có lifetime được chặn trong khoảng 0.1 đến 3.0 giây.
- Giá trị mặc định 2.0 giây cho quan sát ngắn.
- Replay có thể tạo thêm một lượt hiển thị từ cùng snapshot nhưng không tạo thêm query.
- Snapshot chỉ lưu bản gần nhất; không xây một bộ ghi lịch sử vô hạn.

`bPersistentLines=false` không có nghĩa “bỏ qua mọi lifetime và chỉ có một frame”. Mẫu vẫn truyền lifetime dương để yêu cầu vẽ trong một khoảng hữu hạn theo cách helper của bản engine xử lý. Nếu cần chính xác hành vi hết hạn trong bản đang dùng, chạy kiểm tra riêng và đọc implementation tương ứng.

Khi pause PIE, time dilation hoặc ứng dụng không tiến frame, đừng quy lifetime thành cam kết thời gian đồng hồ ngoài đời. Ghi rõ dùng thời gian world cho limiter, và thử hết hạn khi simulation đang chạy bình thường.

### 10.2. Không xóa hình của hệ thống khác

Bài không gọi hàm flush debug line toàn world. Việc xóa toàn bộ có thể làm mất hình của một hệ thống khác đang chẩn đoán trong cùng world.

`DiscardSnapshot` chỉ xóa dữ liệu thuộc fixture. Nó không hứa xóa ngay các line đã gửi vào batch của world. Đây là một hợp đồng có chủ đích:

- Muốn hết hình cũ: chờ lifetime hữu hạn trong lượt chạy bình thường.
- Muốn ngừng tạo thêm: tắt bDrawEnabled hoặc ngừng driver.
- Muốn thử không vẽ: chờ hình cũ hết rồi đo lại.
- Muốn một cơ chế xóa chọn lọc tức thời: cần thiết kế bộ vẽ có ownership riêng, ngoài sản phẩm tối thiểu.

Không đổi sang flush toàn world chỉ để làm một video trình diễn trông sạch hơn.

### 10.3. Ngân sách của bài

Mỗi instance nhận tối đa một capture hoặc replay mỗi 0.25 giây world. Đây là giới hạn bộ chạy thí nghiệm, không phải đề xuất trì hoãn query gameplay thật.

Một submit có impact gồm ba box (36 cạnh), đoạn đầy đủ, đoạn tới impact, đoạn normal và ba điểm: tối đa 39 đoạn + 3 điểm = 42 primitive hình học theo cách đếm của bài. Đây không phải số GPU draw call hay thời gian CPU engine cam kết.

Với lifetime tối đa 3 giây, lấy biên bảo thủ 13 lượt submit ở thời điểm giáp ranh hết hạn: tối đa 546 đoạn/điểm trên một fixture. Giả định: thời gian world tăng bình thường, helper hết hạn như dự kiến, không có nhánh vẽ khác và mọi submit qua limiter. Cần chạy đo mới xác nhận chi phí thực tế.

Nhân thành 100 Actor không giữ nguyên ngân sách tổng. Công cụ nhiều đối tượng cần giới hạn chung, chọn đối tượng đang xem và profiling trong môi trường mục tiêu. Không coi debug draw là miễn phí vì nó không dùng mesh gameplay.

### 10.4. Build phát triển và build phát hành

Mã chủ động không submit hình khi `ENABLE_DRAW_DEBUG` không bật, hoặc trong Shipping/Test theo các macro ở nhánh tiền xử lý. Đây là lựa chọn của mẫu, không phải khẳng định mọi dự án Unreal đều có cùng chính sách.

Epic phân biệt trạng thái build như Development, Shipping và Test. Hãy kiểm tra cả trạng thái lẫn target Editor/Game khi nghiệm thu công cụ. Một hình xuất hiện trong Editor không đảm bảo nó có trong bản phát hành. [Build Configurations Reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/build-configurations-reference-for-unreal-engine?application_version=5.5)

Không xây logic chọn nhãn phụ thuộc vào helper debug có còn được biên dịch hay không. Mặt khác, Actor fixture và driver thí nghiệm cũng không nên tự động đi vào map sản phẩm phát hành. Trước khi đóng gói, kiểm tra map, driver BeginPlay, dữ liệu log và tài nguyên thử nghiệm theo quy trình của dự án.

## 11. Lỗi thường gặp và cách sửa

Mỗi hàng là một hướng khoanh vùng, không phải khẳng định nguyên nhân đã được đo. Giữ nguyên dữ kiện đầu vào và chỉ sửa một biến mỗi lần để biết thay đổi nào thực sự giải thích sai khác.

| Biểu hiện / cách làm sai | Nguyên nhân có thể có và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Hộp vẽ lớn hơn collision | Nhầm size với extent hoặc scale hai lần làm người xem tưởng đoạn đã cắt collision | So extent log với kích thước đầy đủ chia hai; lấy `GetScaledBoxExtent` một lần, không nhân scale thêm khi vẽ |
| Hộp ở gốc trong khi nhãn đã dịch | Trộn relative và world location khiến hình và query ở hai vị trí khác nhau | Lấy tâm, extent và quaternion của cùng component tại capture; dùng tâm world thay relative location |
| Hình vẫn còn sau khi tắt vẽ | Submit cũ còn lifetime, nên dễ kết luận nhầm công tắc tắt không có hiệu lực | Ngừng submit, chờ quá lifetime khi world chạy bình thường rồi gọi ca mới; không flush toàn world |
| Có hit nhưng không nhận nhãn, hoặc nhận sai kính thành nhãn | Blocking hit có thể là kính hay component khác; so Actor thay Component còn làm ứng dụng nhận nhầm vì cả ba box cùng Actor | Đọc Hit Component trước khi coi là lỗi; giữ response ca GlassBlocks, chỉ nhận LabelBox khi impact dùng được; kính phải giữ OtherBlocker và label=0 |
| Không thấy hình nhưng report có hit | Sai cửa sổ, góc nhìn, build hoặc nhánh vẽ làm thiếu bằng chứng quan sát, không đồng nghĩa thiếu hit | Đọc drawRequested/drawSubmitted, đối chiếu đúng world và build rồi quan sát vùng fixture; chưa thấy thì ghi thiếu quan sát, không đổi collision |
| Hình cũ không trùng vật hiện tại | Replay cố ý dùng snapshot lịch sử; ghép với scene mới dẫn tới báo lỗi transform giả | Đọc sequence, captured time và age; giữ nhãn “replay lịch sử”, capture mới nếu câu hỏi là trạng thái hiện tại |
| Mọi ca đều clear bất thường | Ignore nhầm this, response sai hoặc Actor ngoài cảnh chuẩn có thể loại cả ba box khỏi query | Đối chiếu params, bỏ ignore chính fixture nếu đã thêm nhầm và khôi phục đúng preset ca; kiểm tra tâm world trước khi đổi channel |
| Report mới nhưng ảnh không đổi | Lệnh REJECT giữ sample trước, nên ảnh cũ có thể bị gắn cho một lệnh chưa capture thành công | Phân biệt CAPTURE, REPLAY, REJECT và sequence; ghi lệnh bị từ chối riêng, chỉ ghép ảnh khi có đúng sample |
| Normal trông vô nghĩa | Start trong hình hoặc impact không dùng được làm hướng vẽ không đại diện mặt vào thông thường | Ghi startInside và trạng thái sample; không dùng impact/normal nếu `bUsableImpact` sai; khôi phục Start chuẩn khi đối chiếu G01–G04 |
| Càng chạy càng rối và chậm | Nhiều instance, lifetime dài hoặc vẽ trên Tick tích lũy hình, đồng thời phá giả định ngân sách một fixture | Đếm instance và nguồn submit, trở về một driver hữu hạn qua limiter, chờ lifetime hết; chỉ kết luận chi phí sau khi profiling thực tế |

Không sửa nhiều biến cùng lúc. Ví dụ, khi thấy clear bất thường, đừng đồng thời đổi channel, bật complex trace, tăng hộp và đổi vị trí đoạn. Làm vậy có thể tạo hit nhưng không biết nguyên nhân ban đầu.

Với Static Mesh thật, một debug box bao quanh bounds không chứng minh simple collision trùng bounds. Nếu thay fixture bằng mesh của bảo tàng, phải đối chiếu collision asset và query phù hợp, không tiếp tục gọi hộp bao là collision chính xác. Tương tự, một đường chỉ có độ dài và không có bán kính không mô tả đầy đủ một sphere sweep.

## 12. Bài thực hành

Các bài tập độc lập với nhau. Khôi phục cảnh chuẩn trước mỗi bài; không cộng dồn biến đổi. Viết dự đoán trước khi chạy, để phần quan sát là NOT RUN nếu chưa có engine.

### Bài tập 1: Nhãn hẹp hơn

Trong một bản thử riêng, giữ kính Ignore. Đổi extent LabelBox thành (10,25,20), tâm vẫn (300,0,120). Hai đoạn có X từ -100 tới 500, Z=120; lần lượt dùng Y=30 và Y=20.

- Dự đoán đoạn nào cắt nhãn.
- Tính mặt X đầu tiên và điểm hit dự kiến cho đoạn cắt.
- Nêu một dữ kiện log cần có để tránh suy từ box vẽ sai.

### Bài tập 2: Nhầm Actor với component

Chạy ca GlassBlocks trong fixture chuẩn. Một người đổi điều kiện nhận nhãn thành “Hit Actor bằng GalleryDebugFixture”.

- Vì sao điều kiện đó nhận sai kính?
- Viết điều kiện ngắn đúng hơn.
- Chọn màu và phân loại ứng dụng phù hợp, không đổi response để che lỗi.

### Bài tập 3: Quan sát quá khứ

Capture LabelOnly ở cảnh chuẩn. Sau đó dịch LabelBox thêm 150 cm theo Y, không di chuyển Actor. Đợi 3 giây rồi replay; tiếp tục capture LabelOnly mới.

- Hình và component nào thuộc sample cũ?
- Sample mới có nên vẫn nhận nhãn không?
- Trường nào giúp phân biệt hai quan sát?

### Bài tập 4: Giới hạn lượng hình

Một biến thể vẫn tối đa một submit mỗi 0.25 giây world, nhưng lifetime tối đa là 1 giây. Mỗi submit có tối đa 42 đoạn/điểm theo mô hình bài. Không pause, không có nguồn vẽ khác.

- Dùng cách đếm giáp biên bảo thủ để tính lượng hình còn liên quan của một fixture.
- Tính cho 10 fixture độc lập.
- Vì sao kết quả chưa nói được FPS?

<details>
<summary>Gợi ý và đáp án đối chiếu cho bốn bài tập</summary>

**Bài 1.** Nhãn trải Y từ -25 tới 25 và X từ 290 tới 310. Đoạn Y=30 không cắt; đoạn Y=20 cắt mặt X=290, điểm dự kiến (290,20,120). Khoảng cách từ Start là 390 cm. Cần log Start/End, extent đã dùng, component và impact của cùng sequence; hộp vẽ một mình không đủ.

**Bài 2.** Kính và nhãn cùng thuộc một Actor nên kiểm tra Actor nhận cả hai. Với kết quả dùng được và không start penetrating, cần Hit Component bằng LabelBox. Ca này phải là OtherBlocker, label=0, đoạn vàng tới kính. Không sửa kính thành Ignore chỉ để biến điều kiện sai thành có vẻ đúng.

**Bài 3.** Replay giữ hộp và hit cũ tại Y=0, vẫn mô tả LabelBox của sample cũ. Capture mới dùng nhãn tại Y=150; đoạn Y=0 không cắt nhãn có extent Y=45, kính Ignore, bệ thấp nên dự kiến Clear. Sequence mới tăng, thời điểm capture đổi; replay giữ sequence và có age.

**Bài 4.** Một giây chia 0.25 bằng bốn khoảng; lấy thêm một lượt ở biên thành năm lượt, tối đa 210 đoạn/điểm. Mười fixture là 2.100 theo cùng giả định. Đây là số primitive lý thuyết, không đo CPU, GPU, batching, culling hoặc tải phần còn lại của scene.

</details>

## 13. Câu hỏi tự kiểm tra

1. Tại sao box vẽ không tự bật collision?
2. Extent (5,45,30) biểu diễn kích thước đầy đủ nào?
3. Vì sao không query thêm một lần chỉ để vẽ?
4. Tắt bDrawEnabled có xóa ngay hình cũ không?
5. Một blocking hit vào kính chứng minh điều gì về nhãn phía sau?
6. Vì sao debug trong Editor không thay nghiệm thu build mục tiêu?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Helper chỉ nhận dữ liệu để biểu diễn, không đăng ký hoặc cấu hình body collision của component.
2. Kích thước đầy đủ là (10,90,60) cm trong fixture scale bằng một.
3. Lần gọi mới có thể thấy scene khác; hình đó không giải thích chắc chắn kết quả cũ. Vẽ từ snapshot của lần cần giải thích.
4. Không. Nó ngăn submit mới; hình hữu hạn trước đó có thể còn tới lúc hết lifetime.
5. Chỉ chứng minh kính là blocking hit được trả về trên đoạn đó. Chưa kiểm chứng đầy đủ collision hoặc khả năng nhận nhãn phía sau.
6. Target, macro, world, renderer và điều kiện đóng gói có thể khác. Cần ghi môi trường và bằng chứng đúng bản cần kiểm tra, không suy từ một cửa sổ Editor.

</details>

## 14. Checklist nghiệm thu / rà soát

- [ ] Đối chiếu H1, mục tiêu và fixture: chỉ hiển thị debug cho query tĩnh trong bảo tàng ảo.
- [ ] Ghi được một ví dụ cho từng lớp render mesh, collision component, query và debug shape; không dùng hình debug làm bằng chứng collision đứng riêng.
- [ ] Cảnh có đúng một fixture và không có vật cản ngoài hợp đồng.
- [ ] Tâm, extent và rotation được chụp trong cùng hệ world.
- [ ] Một capture có đúng một query; replay không query lại.
- [ ] Blocking của engine được tách khỏi điều kiện nhận LabelBox.
- [ ] G01 đến G04 có dự đoán riêng, không trộn dữ liệu các ca.
- [ ] Bật/tắt vẽ giữ nguyên các trường collision ở cảnh không đổi.
- [ ] Snapshot cũ được nhận diện bằng sequence và thời điểm.
- [ ] Lifetime và khoảng cách lệnh có giới hạn; không flush toàn world.
- [ ] Có kiểm tra build và world trước khi yêu cầu thấy hình.
- [ ] Ghi PASS / FAIL / NOT RUN cho từng hàng có mã; giữ NOT RUN ở mọi hàng chưa có bằng chứng chạy và ghi sai khác cụ thể ở hàng FAIL.

**Kết luận:** Hình debug có ích khi nó gắn với đúng dữ liệu, đúng thời điểm và đúng câu hỏi. Trong bảo tàng ảo này, mục tiêu không phải làm cho mọi đường đều xanh, mà làm rõ đoạn nào được hỏi, component nào trả lời và vì sao ứng dụng chấp nhận hoặc từ chối nhãn.

## 15. Tài liệu tham khảo

- [Epic: DrawDebugLine, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/DrawDebugLine?application_version=5.5): đối chiếu tham số world, điểm đầu/cuối và tùy chọn hiển thị.
- [Epic: DrawDebugBox có rotation, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/DrawDebugBox/2?application_version=5.5): đối chiếu overload dùng quaternion.
- [Epic: DrawDebugPoint, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/DrawDebugPoint?application_version=5.5): điểm đánh dấu chỉ là trực quan hóa, không phải một query mới.
- [Epic: LineTraceSingleByChannel, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UWorld/LineTraceSingleByChannel?application_version=5.5): đối chiếu hợp đồng blocking hit đầu tiên.
- [Epic: Collision Overview, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-in-unreal-engine---overview?application_version=5.5): đọc thêm về response và phân biệt query với sự kiện collision.
- [Epic: Build Configurations Reference, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/build-configurations-reference-for-unreal-engine?application_version=5.5): ghi đúng trạng thái và target khi kiểm tra công cụ.
