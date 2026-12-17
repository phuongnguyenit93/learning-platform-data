# Đọc thông báo lỗi biên dịch, cảnh báo và trạng thái import

## Mục tiêu bài học

Khi phát triển và phát hành trò chơi bằng **Unity**, việc lưu một script C#, kéo hình ảnh vào cửa sổ Project hoặc thay đổi Prefab đều có thể làm Unity Editor chạy các bước xử lý nền. Nếu chỉ nhìn thấy dòng chữ đỏ trong Console rồi thử sửa ngẫu nhiên, người học rất dễ mất thời gian và vô tình làm hỏng Scene, GameObject, tài nguyên hoặc bản build.

Bài này thuộc chương **Dự án và Editor** của module GAME_UNITY. Sau khi học, bạn có thể:

1. Phân biệt lỗi **biên dịch C#**, **cảnh báo**, **ngoại lệ lúc chạy**, **lỗi import tài nguyên** và **lỗi build**.
2. Đọc đường dẫn, dòng, cột, mã lỗi và stack trace trong Unity Console.
3. Nhận biết Editor đang import asset, compile script hay nạp lại assembly.
4. Sửa lỗi theo nguyên nhân gốc, kiểm chứng sau khi sửa, ghi bằng chứng để người khác có thể tái hiện.
5. Biết khi nào cần kiểm tra Inspector, Scene, Prefab, Package Manager, cấu hình build hoặc log chi tiết.

Thông báo và đường dẫn trong các ví dụ là **minh họa**. Câu chữ, giao diện và trình tự xử lý có thể khác giữa các phiên bản Unity, package và hệ điều hành.

## 1. Tại sao một thay đổi nhỏ có thể làm Editor bận?

Unity không chỉ chạy C#; Editor quản lý Asset Database, hình ảnh, âm thanh, model, shader, Scene, Prefab và dữ liệu đóng gói cho nền tảng đích. Một lần Refresh có thể kéo theo import file, compile script và cập nhật mã chạy trong Editor.

```mermaid
flowchart TD
    A[Thay đổi script hoặc asset] --> B[Unity phát hiện thay đổi / Refresh]
    B --> C{Nội dung nào cần cập nhật?}
    C -->|Script C#| D[Compile các assembly liên quan]
    C -->|Ảnh, âm thanh, prefab, model...| E[Import / cập nhật asset]
    D --> F{Compile thành công?}
    F -->|Không| G[Console: xem mã lỗi và file]
    F -->|Có| H[Editor cập nhật mã cần thiết]
    E --> I{Import thành công?}
    I -->|Không| J[Console / Inspector / Editor log]
    I -->|Có| K[Asset sẵn sàng sử dụng]
    H --> L[Play hoặc Build]
    K --> L
    L --> M[Kiểm thử trong Scene và trên thiết bị đích]
```

Đây là sơ đồ **khái niệm**, không phải một thứ tự thực thi cố định. Unity có thể thực hiện nhiều bước liên tiếp, lặp lại hoặc chạy nền; một asset thay đổi cũng có thể ảnh hưởng tới script và asset phụ thuộc.

| Giai đoạn | Unity đang làm gì? | Bằng chứng cần xem |
| --- | --- | --- |
| **Refresh** | Nhận diện file được thêm, sửa hoặc xóa trong project | File nào vừa thay đổi, có Refresh liên tục không? |
| **Import** | Đọc dữ liệu nguồn, áp Import Settings, sinh dữ liệu dùng trong Editor | Asset có hiện trong Project, preview đúng và Console không báo import lỗi? |
| **Compile** | Biên dịch mã C# theo assembly và tham chiếu | Có lỗi dạng `CS...` hay sai package/namespace không? |
| **Reload** | Cập nhật assembly/trạng thái code trong Editor | Có tiến trình `Reloading Domain/Assemblies` đang diễn ra không? |
| **Play** | Chạy `MonoBehaviour`, vật lý, hình ảnh, âm thanh và UI | Có exception, giá trị Inspector sai, GameObject không hoạt động không? |
| **Build** | Đóng gói game theo nền tảng và thiết lập đích | Có lỗi riêng của compiler, shader, tài nguyên hoặc toolchain nền tảng không? |

**Thanh tiến trình biến mất chưa chứng minh import hoặc dự án đã hoạt động đúng.** Tiếp tục kiểm tra Console, Inspector, Play Mode và bản build trên thiết bị đích khi cần.

## 2. Mở và đọc Unity Console

Trong nhiều phiên bản Unity, mở **Window → General → Console**. Console gom thông báo của Editor, compiler, package và code trò chơi, gồm `Debug.Log`, warning, error và exception.

### 2.1. Ba mức độ cơ bản

| Mức độ | Ví dụ | Cách hiểu và xử lý |
| --- | --- | --- |
| **Log / Info** | `Debug.Log("Score: 1")` | Dùng để quan sát; không tự động là lỗi. Log quá nhiều có thể gây nhiễu và ảnh hưởng đo hiệu năng. |
| **Warning** | Biến chưa dùng, API cũ, cấu hình asset đáng chú ý | Thường chưa chặn compile/Play, nhưng cần đánh giá rủi ro với game và nền tảng đích. |
| **Error / Exception** | `CS1002`, `NullReferenceException`, import failed | Một thao tác hoặc quá trình đã thất bại; cần xác định đúng giai đoạn và nguyên nhân. |

Đừng suy luận chỉ từ màu sắc. Hai dòng màu đỏ có thể cần hai cách sửa hoàn toàn khác nhau.

### 2.2. Tách một thông báo lỗi biên dịch thành từng phần

Ví dụ Console có dòng:

```text
Assets/Scripts/PlayerMotor.cs(12,29): error CS1002: ; expected
```

| Phần thông báo | Ý nghĩa |
| --- | --- |
| `Assets/Scripts/PlayerMotor.cs` | File nơi compiler phát hiện vấn đề. |
| `(12,29)` | Dòng 12, cột 29; vị trí lỗi thực có thể ở gần đó hoặc phía trước. |
| `error` | Lỗi biên dịch khiến việc tạo assembly không hoàn tất. |
| `CS1002` | Mã chẩn đoán của compiler C#. |
| `; expected` | Compiler đang chờ dấu chấm phẩy. |

Nếu cấu hình trình biên tập code đã đúng, **nhấp đúp** thông báo thường mở file tại vị trí liên quan. Hãy đọc **vài dòng phía trước**: compiler có thể chỉ phát hiện thiếu dấu `;`, dấu đóng ngoặc hoặc cú pháp ở token kế tiếp.

Đường dẫn `Assets/...` thường thuộc project đang làm; `Packages/...` thường thuộc package. Nếu lỗi nằm trong cache của package, kiểm tra **phiên bản, tham chiếu và API** trước; đừng chỉnh trực tiếp file được quản lý bởi package cache.

### 2.3. Khác biệt giữa lỗi biên dịch và ngoại lệ lúc chạy

**Compile error**:

```text
Assets/Scripts/PlayerMotor.cs(12,29): error CS1002: ; expected
```

Mã nguồn chưa biên dịch thành công. Trong quy trình thông thường, Unity không thể tiếp tục cập nhật script cho Play Mode hoặc build khi còn lỗi compiler.

**Runtime exception**:

```text
NullReferenceException: Object reference not set to an instance of an object
PlayerHud.Update() (at Assets/Scripts/PlayerHud.cs:28)
```

Ở đây, code đã biên dịch nhưng khi `Update()` chạy đã truy cập đối tượng chưa có tham chiếu hợp lệ. Với `MonoBehaviour`, cần kiểm tra đối tượng được gán từ Inspector, thời điểm khởi tạo hoặc GameObject đã bị hủy. Sửa `NullReferenceException` bằng cách tìm reference và đường gọi liên quan, không bằng cách thêm dấu `;`.

**Stack trace** cho biết chuỗi lời gọi dẫn đến exception. Với một stack trace dài, tìm frame có file script project mà bạn kiểm soát, xem dòng gây lỗi, rồi kiểm tra dữ liệu đầu vào và caller. Dòng trong package không nhất thiết chứng minh package sai: dữ liệu do project truyền vào cũng có thể là nguyên nhân.

### 2.4. Điều khiển Console quan trọng

- **Bộ lọc Log / Warning / Error:** giúp khoanh vùng, nhưng hãy bật lại các loại đã ẩn khi đánh giá kết quả cuối.
- **Collapse:** nhóm thông báo trùng; một dòng có thể đại diện cho nhiều lần xuất hiện. Tắt Collapse hoặc đọc bộ đếm khi kiểm tra số lần và thứ tự.
- **Search:** lọc theo tên script, mã `CS0246`, `NullReferenceException` hoặc đường dẫn asset.
- **Clear / Clear on Play:** dọn thông điệp hiển thị để dễ nhìn lỗi mới. **Clear không sửa lỗi nguồn.**
- **Error Pause / Pause on Error (nếu phiên bản có):** có thể tạm dừng Play khi lỗi xuất hiện, để xem trạng thái GameObject và Inspector.

Trước khi Clear, lưu lại dòng quan trọng. Sau đó **tái hiện thao tác** và xác nhận thông báo có xuất hiện lại không. Nếu Console “trống”, kiểm tra bộ lọc đang tắt hay tùy chọn tự xóa trước khi kết luận không còn lỗi.

## 3. Những lỗi C# thường gặp trong dự án Unity

Một script lỗi có thể làm **cả assembly liên quan không compile được**, kể cả script đó không gắn vào Scene đang mở. Đây là lý do cần giải quyết compiler error trước khi kiểm thử vật lý, hình ảnh, âm thanh hoặc giao diện.

| Chẩn đoán | Tình huống thường gặp | Nên kiểm tra |
| --- | --- | --- |
| **CS1002: `; expected`** | Thiếu `;` hoặc cú pháp dòng trước không đúng | Dòng hiện tại và dòng phía trước, ngoặc và kết thúc biểu thức. |
| **CS0103: `The name ... does not exist in the current context`** | Gọi biến, hàm hoặc tên chưa có trong phạm vi | Chính tả, scope, vị trí khai báo, tên member. |
| **CS0246: `The type or namespace name ... could not be found`** | Compiler không tìm thấy kiểu hoặc namespace | `using`, package, class, assembly definition (`.asmdef`) và tham chiếu assembly. |
| **CS1061: `... does not contain a definition for ...`** | Gọi member không thuộc kiểu đang dùng | Kiểu biến, API thật, property/method đúng. |
| **CS1503: `cannot convert from ... to ...`** | Truyền tham số sai kiểu | Chữ ký hàm, overload, `Vector2` và `Vector3`, loại Component. |
| **CS0101 / CS0111** | Khai báo type hoặc member bị trùng trong phạm vi tương ứng | File nhân đôi, class trùng, namespace hoặc tham số overload. |
| **CS0618 (warning)** | Sử dụng API đã đánh dấu `Obsolete` | API thay thế tương thích phiên bản đang dùng. |
| **CS0168 (warning)** | Biến cục bộ khai báo nhưng chưa dùng | Xóa biến hoặc dùng đúng mục đích. |

Các mã **CS...** do compiler C# phát sinh; Unity còn có nhóm lỗi riêng của importer, shader, serialization, package và quá trình build.

### 3.1. Ví dụ lỗi cú pháp có thể tái hiện

Tạo script `Assets/Scripts/ConsolePractice.cs`:

```csharp
using UnityEngine;

public class ConsolePractice : MonoBehaviour
{
    [SerializeField] private float speed = 3f

    private void Update()
    {
        transform.Translate(Vector3.right * speed * Time.deltaTime);
    }
}
```

Đoạn trên thiếu dấu `;` sau `3f`. Compiler có thể báo **CS1002** ở vùng khai báo `speed` hoặc token kế tiếp tùy phiên bản. Sửa dòng thành:

```csharp
[SerializeField] private float speed = 3f;
```

Lưu file, quay về Unity, đợi compiler xử lý và xem **danh sách thông báo mới**. Đừng tiếp tục gắn script vào GameObject khi compile chưa thành công. Nếu có nhiều dòng đỏ sau một lỗi cú pháp, hãy sửa lỗi gốc, compile lại rồi đánh giá các lỗi còn tồn tại; không nhất thiết phải “sửa hết” toàn bộ lỗi dây chuyền theo thứ tự hiển thị.

### 3.2. Ví dụ thiếu package hoặc assembly reference

```csharp
using UnityEngine.InputSystem;

public class MoveReader : UnityEngine.MonoBehaviour
{
    private InputAction moveAction;
}
```

Nếu Console báo không tìm thấy `UnityEngine.InputSystem` hoặc `InputAction`, hãy xác nhận:

1. Project đã cài **Input System** qua **Window → Package Manager** với phiên bản tương thích hay chưa.
2. Script nằm trong assembly do file `.asmdef` quản lý không; nếu có, assembly đã tham chiếu dependency cần thiết chưa.
3. `using`, tên kiểu, API và cấu hình project có đúng với phiên bản Unity đang dùng không.

Không chép mã thư viện vào `Assets` hay sửa package cache để tạm che lỗi tham chiếu. Với API đã thay đổi qua các phiên bản, phải đối chiếu API của phiên bản hiện tại trước khi đổi code.

## 4. Cảnh báo không đồng nghĩa với “có thể bỏ qua”

Một **compiler warning** thông thường không làm việc biên dịch thất bại, nhưng có thể chỉ ra code chưa hoàn tất, API cũ hoặc rủi ro khi build sang nền tảng khác. Ngược lại, một cảnh báo liên quan import có thể báo asset bị tối ưu/đọc khác dự định dù game vẫn Play được.

Ví dụ:

```csharp
private void Update()
{
    int unusedCount;
    transform.Rotate(0f, 0f, 15f * Time.deltaTime);
}
```

Biến `unusedCount` khai báo nhưng chưa dùng; compiler có thể báo **CS0168**. Có thể xóa dòng này nếu nó thừa, thay vì tắt mọi warning để Console trông sạch.

| Nhóm cảnh báo | Tác động có thể gặp | Cách quyết định |
| --- | --- | --- |
| API cũ/deprecated | Có thể không còn tương thích sau khi nâng Unity/package | Tìm API thay thế, kiểm tra migration và build target. |
| Missing reference, missing script trên Scene/Prefab | Hành vi hoặc dữ liệu bị thiếu | Kiểm tra component, script và `.meta`; không xóa missing component hàng loạt. |
| Texture, audio, model, shader | Chất lượng kém, asset lớn, không hỗ trợ nền tảng | Kiểm tra Import Settings, platform override và preview. |
| Biến không dùng, code không tới được | Code khó hiểu hoặc tính năng chưa viết xong | Xác nhận ý định rồi dọn code. |
| Cảnh báo từ package | Có thể là tương thích phiên bản hoặc cấu hình project | Xác minh nguồn và package version trước khi sửa. |

Nếu tạm chấp nhận warning trong prototype, ghi rõ vì sao và khi nào cần xử lý. Khi chuẩn bị phát hành, ưu tiên cảnh báo liên quan tới hành vi sai, dữ liệu bị mất, bộ nhớ, input, shader và thiết bị đích.

## 5. Đọc trạng thái import và kiểm tra asset

**Import** là quá trình Unity đọc file nguồn (ví dụ `.png`, `.fbx`, `.wav`), áp thiết lập importer và tạo dữ liệu thích hợp cho Editor/build. Unity quản lý asset cùng file `.meta` chứa thông tin định danh và cấu hình; thư mục `Library` chứa nhiều dữ liệu trung gian do Unity sinh ra.

### 5.1. Nhận biết giai đoạn từ triệu chứng

| Thông báo hoặc hiện tượng | Khả năng đang diễn ra | Kiểm chứng phù hợp |
| --- | --- | --- |
| **Importing Assets** hoặc thanh tiến trình asset | Unity xử lý file mới hoặc đã thay đổi | Chờ hoàn tất, xem Console nếu bị lặp hoặc thất bại. |
| **Compiling Scripts** | Script hoặc assembly cần biên dịch lại | Tìm lỗi `CS...` nếu compiler không thành công. |
| **Reloading Domain/Assemblies** | Editor cập nhật trạng thái mã sau compile | Kiểm tra sau khi kết thúc; tránh đổi asset liên tục khi đang bận. |
| Asset thấy trong Project nhưng không preview/không gán được | Import Settings chưa đúng, importer lỗi hoặc sai loại asset | Chọn asset, kiểm tra Inspector và Console. |
| **Missing (Mono Script)** trên Component | Script/reference không còn khớp hoặc script compile lỗi | Kiểm tra compile, tên class/file, GUID và metadata. |
| Import diễn ra lặp lại | Có file hoặc công cụ thường xuyên viết lại asset, hoặc phụ thuộc vòng | Xác định source đang đổi; xem log chi tiết để khoanh vùng. |

Tên nhãn tiến trình và cách hiển thị có thể khác theo phiên bản Unity. **Import xong chỉ chứng minh quá trình xử lý đã dừng**, chưa chứng minh cấu hình hoặc nội dung của asset đã đúng.

### 5.2. Chọn đúng Import Settings

- **Texture/Sprite:** xem `Texture Type`, kích thước tối đa, compression, alpha, `Pixels Per Unit` và override cho từng nền tảng.
- **Audio:** xem compression, load type, sample rate, mono/stereo và tác động tới bộ nhớ.
- **Model:** xem scale, trục, vật liệu, rig, animation và preview.
- **Shader/material:** xem pipeline được dùng (Built-in/URP/HDRP), shader compile và sự tương thích khi build.
- **Scene/Prefab/Script:** kiểm tra component, serialized reference, các `.meta` liên quan và lỗi compile có làm mất khả năng nhận script không.

**Ví dụ:** bạn thêm `coin.png` để dùng trong game 2D. File xuất hiện trong Project nhưng không gán đúng vào `SpriteRenderer`. Trước khi sửa C#, chọn file ảnh, kiểm tra `Texture Type` trong Inspector, đặt `Sprite (2D and UI)` nếu thích hợp, **Apply** và xem lại preview. Vấn đề ở importer thì sửa importer; vấn đề ở script thì sửa script.

### 5.3. Vai trò của `.meta`, `Library` và lệnh Reimport

File `.meta` chứa GUID và Import Settings quan trọng. Khi dùng hệ quản lý phiên bản, cần giữ asset và `.meta` tương ứng để tránh gãy tham chiếu Scene/Prefab. Đổi hoặc mất GUID có thể khiến Unity hiển thị missing reference dù file có tên gần giống.

Thư mục `Library` chủ yếu chứa dữ liệu Unity tái tạo từ project. **Không chỉnh sửa nội dung cache thủ công** để khắc phục lỗi source và không vội xóa cả thư mục chỉ vì một asset có vấn đề: Unity có thể phải import lại rất lâu.

Nếu import lỗi, ưu tiên kiểm tra file nguồn, Import Settings, quyền truy cập file, package và tham chiếu. Sau đó dùng Refresh hoặc **Reimport đúng asset** khi cần. **Reimport All** hoặc tái tạo toàn bộ cache là lựa chọn sau cùng khi đã có bằng chứng, sao lưu project và chấp nhận chi phí import lại. Với một texture lỗi, sửa đúng texture sẽ giúp xác định nguyên nhân tốt hơn.

## 6. Quy trình chẩn đoán sáu bước

### Bước 1 — Ghi ngữ cảnh lỗi

Bạn vừa lưu script, import hình, cập nhật package, chuyển platform build hay mở một project từ máy khác? Lỗi xuất hiện trong Edit Mode, khi vào Play, lúc chạy, hay khi Build? Ghi phiên bản Unity, đường dẫn, thao tác cuối và thông báo đầu tiên có ích. Với lỗi trên thiết bị đích, ghi thêm thiết bị, OS, cấu hình build và cách tái hiện.

### Bước 2 — Phân loại giai đoạn

- Dòng `error CS...`: bắt đầu từ **biên dịch**.
- Exception kèm `Update/Awake/Start` và stack trace: bắt đầu từ **runtime**, dữ liệu và vòng đời Component.
- `Import failed` hoặc asset không preview: bắt đầu từ **importer**, file nguồn và metadata.
- Chỉ hỏng khi Build: kiểm tra **build log, nền tảng đích, toolchain, package, shader hoặc cấu hình điều kiện**.

Không coi restart Unity, xóa Console hoặc xóa Library là giải pháp chung cho mọi giai đoạn.

### Bước 3 — Khoanh vùng nguyên nhân gốc

Ghi mã lỗi, file, dòng/cột và stack trace. Với nhiều lỗi compiler, sửa lỗi cú pháp hoặc tham chiếu gốc trước. Với runtime, kiểm tra GameObject và reference tại frame thuộc project. Với import, mở asset liên quan trong Inspector. Khi lỗi xuất hiện nhiều lần, kiểm tra Collapse, bộ đếm và thứ tự, thay vì xử lý mỗi dòng như một nguyên nhân độc lập.

### Bước 4 — Chỉ thay đổi một điều

Sửa một dấu `;`, một reference trong Inspector, một Import Setting hoặc một tham chiếu assembly. Lưu rồi quan sát. Tránh đồng thời sửa nhiều script, đổi package và Reimport All; như thế khó biết thay đổi nào đã giải quyết vấn đề.

### Bước 5 — Đọc lại trạng thái và kiểm thử

Sau khi compile/import kết thúc, xem **Console mới**, xác nhận lỗi không trở lại khi lặp lại đúng thao tác. Kiểm thử Scene, GameObject, Prefab hoặc asset liên quan. Nếu mục tiêu là bản phát hành, tiếp tục build và thử trên **thiết bị đích**; Play trong Editor chưa đủ chứng minh build đúng.

### Bước 6 — Ghi kết quả và bằng chứng

| Trường báo cáo | Ví dụ |
| --- | --- |
| Môi trường | Unity phiên bản được dùng, hệ điều hành, package liên quan |
| Bước tái hiện | Mở Scene `PickupTest` → Play → nhặt một vật phẩm |
| Mong đợi | Điểm tăng một lần, không có exception |
| Thực tế | `NullReferenceException` tại `PickupHud.cs`, dòng xác định |
| Nguyên nhân | Trường `scoreLabel` chưa được gán trong Inspector |
| Khắc phục và xác minh | Gán đúng reference, Play lại nhiều lần, lỗi không tái xuất hiện |

Với lỗi khó, kèm đoạn log, ảnh Inspector, phiên bản package và một Scene tái hiện tối thiểu. Một ảnh chụp Console không có file/dòng thường chưa đủ để người khác hỗ trợ.

## 7. Thực hành có kiểm chứng: compile error, warning, import và runtime

Làm trong **project hoặc Scene thử nghiệm** đã có trạng thái lưu tốt; chủ động tạo lỗi chỉ để học cách đọc và phục hồi.

### A. Tạo và sửa compile error

1. Tạo `ConsolePractice.cs` theo ví dụ thiếu dấu `;` ở mục 3.1.
2. Lưu, trở lại Unity, quan sát `Compiling Scripts` nếu Editor hiển thị và mở Console.
3. Ghi mã `CS1002`, đường dẫn, dòng/cột và nội dung; nhấp đúp để mở code.
4. Sửa dấu `;`, lưu, đợi biên dịch, xác minh lỗi không còn.
5. Gắn script lên GameObject dễ quan sát, Play, xác nhận GameObject chuyển động.

**Bằng chứng:** thông báo trước/sau, thay đổi một ký tự, kết quả Play. Nếu còn lỗi khác, ghi riêng thay vì coi dự án đã sửa xong.

### B. Tạo warning và đánh giá

Khi mã đã biên dịch, thêm một biến cục bộ không dùng vào `Update()`:

```csharp
int unusedCount;
```

Lưu script và tìm cảnh báo kiểu **CS0168** nếu compiler phiên bản hiện tại sinh cảnh báo này. Phân loại nó là warning C#, xác định code vẫn có thể chạy, xóa biến thừa và kiểm tra lại. Nếu không thấy warning, xem bộ lọc Console và cấu hình compiler trước khi kết luận.

**Bằng chứng:** giải thích nguyên nhân, tác động tới Play và cách xử lý mà không tắt toàn bộ Warning.

### C. Theo dõi import một hình ảnh 2D

1. Thêm một PNG nhỏ, hợp lệ và có quyền sử dụng vào thư mục `Assets` của project thử.
2. Quan sát trạng thái Refresh/Import nếu được hiển thị; chọn asset mới trong Project.
3. Kiểm tra `Texture Type`, chọn `Sprite (2D and UI)` nếu cần và Apply.
4. Tạo GameObject có `SpriteRenderer`, gán Sprite, Play để xác nhận hình xuất hiện.
5. Nếu lỗi, ghi path, thông báo Console, Import Settings và preview; sau khi sửa nguyên nhân, thử Reimport **đúng asset**.

**Bằng chứng:** file nguồn, kiểu importer, preview và hình trong Scene. Việc thanh import biến mất không thay thế thử nghiệm hiển thị này.

### D. Tách runtime exception khỏi compile error

Tạo `ReferencePractice.cs`:

```csharp
using UnityEngine;

public class ReferencePractice : MonoBehaviour
{
    [SerializeField] private Transform target;

    private void Start()
    {
        Debug.Log(target.position);
    }
}
```

Gắn script lên một GameObject và **cố ý để trống** `Target` trong Inspector. Code có thể compile thành công, nhưng khi Play, truy cập `target.position` làm phát sinh `NullReferenceException`. Dừng Play, đọc stack trace, gán một Transform hợp lệ vào `Target` rồi Play lại. Khi viết code thực tế, có thể bảo vệ reference để phát thông điệp rõ:

```csharp
private void Start()
{
    if (target == null)
    {
        Debug.LogError("ReferencePractice: Target chua duoc gan.", this);
        return;
    }

    Debug.Log(target.position);
}
```

**Bằng chứng:** phân biệt thời điểm báo lỗi, frame trong stack trace và trường cần gán trong Inspector. Vấn đề nằm ở dữ liệu Component trong Scene/Prefab, không phải cú pháp C#.

## 8. Ba tình huống thường khiến người mới nhầm

**Tình huống 1 — Scene đang làm không có vấn đề nhưng không vào Play:** Một script khác xuất hiện `CS0246`. Unity cần biên dịch các assembly liên quan nên lỗi script ngoài Scene vẫn có thể ảnh hưởng. Kiểm tra file trong Console, sửa namespace/package/`.asmdef` rồi compile lại. Không cần xóa GameObject của Scene đang chạy tốt.

**Tình huống 2 — Prefab hiển thị “Missing (Mono Script)”:** Có thể do script không compile, đổi/mất asset hoặc GUID, tên class/file không còn đúng điều kiện Unity nhận script. Kiểm tra compile trước, sau đó file script và `.meta`; chỉ thay Component khi đã hiểu nguyên nhân. Xóa missing component hàng loạt có thể làm mất cấu hình Prefab.

**Tình huống 3 — Editor Play được nhưng build cho máy đích lỗi:** Platform, scripting backend, shader variant, texture compression, package và build symbols có thể khác Editor. Thu log bản build, thông tin nền tảng, thử Development Build hoặc công cụ profiler/debug phù hợp, thay đổi từng yếu tố rồi kiểm thử lại trên máy đích. Console Editor không có dòng đỏ **không bảo đảm** build đã đúng.

## 9. Checklist trước khi kết luận đã xử lý xong

| Tự kiểm tra | Điều kiện đạt |
| --- | --- |
| Đã đọc mã, file, dòng/cột hoặc stack trace? | Nêu được vị trí và nguyên nhân nghi ngờ. |
| Đã phân biệt compile, warning, import, runtime và build? | Kiểm tra đúng công cụ và giai đoạn. |
| Đã sửa nguyên nhân, không chỉ Clear Console? | Tái hiện thao tác cũ mà lỗi không quay lại. |
| Asset liên quan đã import đúng? | Inspector, Scene và reference Prefab hoạt động như yêu cầu. |
| Warning còn lại có rủi ro trên nền tảng đích không? | Đã sửa hoặc ghi rõ lý do tạm chấp nhận. |
| Đã Play/build và kiểm thử đúng môi trường? | Có bước tái hiện và bằng chứng kết quả thực tế. |

**Câu hỏi tự đối chiếu:** Console báo `Assets/Scripts/Hud.cs(18,10): error CS0103: The name 'scoreText' does not exist in the current context`. Hãy trả lời: (1) lỗi xảy ra ở giai đoạn nào; (2) file và vùng code cần mở; (3) ba nguyên nhân có thể; (4) cách xác minh sau khi sửa.

**Gợi ý đáp án:** Đây là **lỗi biên dịch C#**. Mở `Hud.cs` gần dòng 18, kiểm tra chính tả `scoreText`, phạm vi khai báo và tên member thực tế; sửa một nguyên nhân, lưu, chờ compile rồi xác nhận lỗi không còn. Khi script đã biên dịch, thử lại UI trong Scene nếu phù hợp.

Thói quen cần giữ trong mọi dự án Unity là: **xác định giai đoạn → đọc nguồn và vị trí → nêu giả thuyết → sửa nhỏ → chờ Editor cập nhật → tái kiểm thử**. Nó giúp quản lý đúng lỗi từ MonoBehaviour, GameObject và Prefab tới vật lý, tài nguyên hình ảnh/âm thanh, import, build và hiệu năng trên thiết bị đích.
