# Hiểu giới hạn ngôn ngữ, thư viện .NET và backend của dự án Unity

## Mục tiêu học tập

Trong module **GAME_UNITY**, chúng ta phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab; lập trình hành vi với **C#** và **MonoBehaviour**; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Để mã chạy ổn định từ Unity Editor đến bản phát hành, người lập trình phải hiểu **Unity hỗ trợ ngôn ngữ C# nào, tập API .NET nào, và dùng backend nào để thực thi mã**.

Sau bài học thuộc chương **C# cho Unity**, bạn có thể:

- Tách biệt ba yếu tố: **phiên bản/tính năng ngôn ngữ C#**, **thư viện/API .NET có sẵn**, và **Scripting Backend**.
- Giải thích vì sao một đoạn C# chạy trong ứng dụng .NET thông thường nhưng không biên dịch hoặc không chạy được trong Unity.
- Phân biệt **Mono** và **IL2CPP**, hiểu tác động của **AOT**, **reflection** và **managed code stripping**.
- Đánh giá một thư viện .NET hoặc plugin bên thứ ba trước khi nhập dự án, kể cả dependency, nền tảng và kiến trúc CPU.
- Xây dựng quy trình kiểm tra mã trên Editor, bản build và thiết bị đích thay vì chỉ dựa vào việc IDE không báo lỗi.

## 1. Ba lớp tương thích cần phân biệt

Câu nói “Unity dùng C# nên thư viện .NET nào cũng chạy được” là **không chính xác**. Hỗ trợ mã trong một dự án phụ thuộc vào nhiều lớp:

| Lớp | Câu hỏi cần trả lời | Tình huống dễ gặp |
| --- | --- | --- |
| **Ngôn ngữ và trình biên dịch C#** | Phiên bản Unity đang dùng hỗ trợ cú pháp/tính năng C# nào? | Mã dùng cú pháp mới được chấp nhận trong một dự án .NET nhưng Unity báo lỗi biên dịch. |
| **API Compatibility Level / thư viện .NET** | Profile API mà Unity cung cấp có kiểu, phương thức và assembly cần thiết không? | Cú pháp C# hợp lệ nhưng `System.*` hoặc phương thức trong thư viện không tồn tại. |
| **Scripting Backend + nền tảng đích** | Mã managed được thực thi/biên dịch thế nào trên Windows, Android, iOS, WebGL...? | Code chạy trong Editor nhưng bản IL2CPP lỗi do AOT, stripping, native plugin hoặc API hệ điều hành. |

```mermaid
flowchart TD
    SRC["Mã nguồn C# và thư viện phụ thuộc"] --> LANG["Compiler C# theo phiên bản Unity"]
    API["API Compatibility Level + Unity API"] --> LANG
    LANG --> IL["Managed assemblies / IL"]
    IL --> MONO["Mono: runtime managed trên nền tảng hỗ trợ"]
    IL --> CPP["IL2CPP: chuyển IL thành C++"]
    CPP --> NATIVE["Toolchain nền tảng biên dịch mã native"]
    MONO --> PLAYER["Unity Player trên thiết bị đích"]
    NATIVE --> PLAYER
    PLATFORM["Ràng buộc OS / CPU / plugin / quyền truy cập"] --> PLAYER
```

**Lưu ý:** sơ đồ trên mô tả phần mã managed của trò chơi ở mức khái quát. Unity còn có engine native, shader, asset và các hệ thống build riêng. Không phải mọi nền tảng đều hỗ trợ cả Mono lẫn IL2CPP.

### Ba ví dụ để nhận biết lớp gây lỗi

1. Bạn chép đoạn mã dùng một tính năng C# mới vào `MonoBehaviour` và nhận lỗi cú pháp hoặc thiếu kiểu hỗ trợ trình biên dịch: hãy kiểm tra **hỗ trợ ngôn ngữ C# của phiên bản Unity**.
2. Mã biên dịch được theo cú pháp, nhưng thiếu một namespace hoặc overload trong thư viện .NET: hãy kiểm tra **API Compatibility Level** và target framework của DLL.
3. Mọi thứ chạy trong Editor, nhưng bản build iOS/WebGL bị lỗi liên quan reflection, AOT, plugin hoặc tải tài nguyên: hãy kiểm tra **backend, stripping và nền tảng đích**.

Không nên giải quyết cả ba loại vấn đề bằng cách đổi một tùy chọn duy nhất.

## 2. Giới hạn của ngôn ngữ C# trong Unity

Unity biên dịch script C# bằng toolchain gắn với **phiên bản Unity Editor** đang sử dụng. Một máy đã cài .NET SDK mới hoặc một IDE đời mới **không tự động nâng phiên bản C# mà Unity dùng để build**.

### Cú pháp C# và API .NET là hai vấn đề khác nhau

Ví dụ, các tính năng như pattern matching, tuple, nullable reference type, record, switch expression và những cách khai báo mới đều có **yêu cầu về phiên bản ngôn ngữ**. Một số tính năng còn cần **kiểu trợ giúp trong thư viện runtime**. Vì vậy:

- Trình biên dịch có thể từ chối cú pháp trước khi xét đến API.
- Trình biên dịch có thể hiểu cú pháp nhưng thiếu kiểu/phương thức đi kèm trong profile Unity đang dùng.
- Ngay cả khi biên dịch thành công, mã vẫn có thể vướng hạn chế runtime hoặc nền tảng khi chạy.

**Không nên tự suy ra** “Unity phiên bản bất kỳ hỗ trợ C# mới nhất” hoặc “bật .NET Framework compatibility là bật thêm tất cả tính năng C#”. Hai cấu hình này phục vụ những mục đích khác nhau.

Để kiểm tra một tính năng:

1. Ghi lại **Unity Editor version** và các package có liên quan.
2. Đọc tài liệu **C# language support** tương ứng với đúng phiên bản Unity đang làm việc.
3. Thử biên dịch một ví dụ tối thiểu ngay trong dự án, theo dõi **Console**.
4. Nếu tính năng phụ thuộc backend hoặc nền tảng, tiếp tục thử bằng **player build thật**.

### Mã C# thuần và API riêng của Unity

Phần lớn logic không phụ thuộc engine có thể dùng các cấu trúc C# quen thuộc như lớp, interface, collection, exception và các API `System` được hỗ trợ. Nhưng hành vi trong trò chơi còn dựa vào các API riêng:

```csharp
using System.Collections.Generic;
using UnityEngine;

public class CoinCounter : MonoBehaviour
{
    private readonly List<int> collectedCoins = new List<int>();

    public void Collect(int value)
    {
        if (value <= 0) return;

        collectedCoins.Add(value);
        Debug.Log("Đã thu thập " + collectedCoins.Count + " đồng xu.");
    }
}
```

Trong ví dụ này, `List<int>` thuộc thư viện collection của .NET, còn `MonoBehaviour` và `Debug.Log` thuộc **UnityEngine**. Script phải được Unity biên dịch và gắn làm component vào GameObject để tương tác với vòng đời của Unity. Không phải mọi chương trình console C# đều có thể đổi tên thành script rồi chạy trực tiếp như một `MonoBehaviour`.

**Chú ý khi tổ chức logic:** nên đưa thuật toán thuần C# và dữ liệu độc lập engine vào các lớp riêng khi phù hợp. Điều này giúp kiểm thử, tái sử dụng và giảm việc phụ thuộc vào GameObject/scene. Các thao tác phải chạy trên **Unity main thread** (ví dụ nhiều API sửa Transform, GameObject hoặc UnityEngine.Object) cần được gọi trong ngữ cảnh phù hợp; việc một API `Task` hoặc `Thread` tồn tại không đồng nghĩa bạn có thể gọi mọi Unity API từ luồng nền.

## 3. API Compatibility Level và thư viện .NET

**API Compatibility Level** xác định tập API .NET mà Unity cung cấp và cho phép script sử dụng ở cấu hình dự án/nền tảng tương ứng. Tên các profile và danh sách hỗ trợ có thể thay đổi theo Unity Editor; thường gặp các profile dựa trên **.NET Standard** hoặc mức tương thích **.NET Framework**.

Bạn thường kiểm tra tại **Edit > Project Settings > Player > Other Settings > Configuration > Api Compatibility Level**; giao diện hoặc cách phân chia theo build target có thể khác tùy phiên bản. Hãy lấy tên lựa chọn thực tế từ Editor đang dùng và đối chiếu tài liệu của phiên bản đó.

### .NET Standard không phải “một bản runtime .NET”

**.NET Standard** là một **hợp đồng tập API** dùng để các thư viện có thể nhắm tới nhiều runtime khác nhau. Một DLL nhắm đến `netstandard2.0` hoặc `netstandard2.1` có yêu cầu API nhất định; việc dự án dùng profile tương ứng **không biến Unity Player thành ứng dụng .NET 6/8/9**.

Tương tự, profile tương thích .NET Framework có thể cung cấp tập API rộng hơn trong một số phiên bản Unity, nhưng **không bảo đảm** các API phụ thuộc Windows hoặc runtime desktop sẽ hoạt động trên Android, iOS hay WebGL.

| Loại mã/thư viện | Khả năng dùng trong Unity | Cách quyết định |
| --- | --- | --- |
| Thuật toán C# thuần, collections, thao tác chuỗi và toán học | Thường phù hợp nếu API nằm trong profile Unity hỗ trợ | Kiểm tra biên dịch và logic trên phiên bản Unity đang dùng. |
| Thư viện **.NET Standard** | Có thể dùng khi target framework, dependency và API phù hợp | Xem các target framework trong package, thư viện phụ thuộc và build player. |
| DLL chỉ nhắm `net6.0`, `net8.0` hoặc framework mới hơn Unity hỗ trợ | Không thể mặc nhiên sử dụng trực tiếp | Chọn bản target tương thích hoặc chuyển phần logic sang mã/thư viện hỗ trợ Unity. |
| API gắn chặt Windows như WPF, Windows Forms, Registry hoặc một số API hệ thống | Có thể không có ý nghĩa hay không chạy trên thiết bị đích | Dùng API đa nền tảng hoặc cơ chế riêng của Unity/OS tương ứng. |
| Plugin có thư viện native (`.dll`, `.so`, `.a`, `.framework`, …) | Phụ thuộc OS, CPU architecture, cách đóng gói và quyền của nền tảng | Kiểm tra từng build target, cấu hình Plugin Inspector và chạy trên thiết bị. |

**Phân biệt lỗi thường gặp:**

- Lỗi **namespace/type not found** (`CS0246`, `CS0234`...): có thể thiếu assembly/reference/package hoặc API không được hỗ trợ.
- Lỗi **missing method/type** khi chạy: có thể DLL và runtime không tương thích, dependency sai phiên bản, hoặc code bị stripping.
- Lỗi **`DllNotFoundException`**: thường liên quan thư viện native không có, sai kiến trúc, sai nền tảng hoặc thiếu dependency native.
- Lỗi **`PlatformNotSupportedException`**: API có thể tồn tại ở cấp biên dịch nhưng không được triển khai/hỗ trợ tại nền tảng runtime.

Chỉ nhìn tên DLL hoặc việc nó xuất hiện trong Project là chưa đủ để kết luận tương thích.

### Quản lý dependency trong dự án Unity

Unity thường quản lý package bằng **Package Manager** và `Packages/manifest.json`; có thể sử dụng DLL managed hoặc plugin native được tích hợp vào dự án. **NuGet** là hệ sinh thái phổ biến của .NET, nhưng không phải package NuGet nào cũng được Unity nhập, phục hồi dependency và dùng đúng cách chỉ bằng thao tác sao chép một DLL.

Trước khi sử dụng một package:

1. Xác định Unity Editor version, build target, API Compatibility Level và Scripting Backend dự kiến.
2. Xem package cung cấp target framework nào (ví dụ `netstandard2.0`, `netstandard2.1`, `net6.0`) và có bản nào phù hợp Unity không.
3. Kiểm tra **toàn bộ dependency**: thư viện managed, mã native, yêu cầu runtime và license.
4. Xác nhận plugin hỗ trợ môi trường Editor và **mọi nền tảng bạn định phát hành** (Windows, Android, iOS, WebGL...).
5. Nhập package theo cơ chế được nhà phát hành hỗ trợ, chạy ví dụ nhỏ trên target và kiểm tra log.

Nếu không có target phù hợp, cần đổi package, dùng bản phát hành hỗ trợ Unity hoặc triển khai phần chức năng tương đương; **đổi C# compiler** không giải quyết một DLL phụ thuộc runtime không tồn tại.

## 4. Scripting Backend: Mono và IL2CPP

Trong cấu hình Unity, **Scripting Backend** là cách phần **managed code C#** được chuyển thành chương trình chạy trên thiết bị. Đây là khái niệm khác với “backend server” dùng API web, database hoặc multiplayer.

| Khía cạnh | **Mono** | **IL2CPP** |
| --- | --- | --- |
| Cách hoạt động ở mức khái quát | Chạy managed IL bằng Mono runtime; có thể dùng JIT khi nền tảng cho phép | Chuyển managed IL thành C++ rồi biên dịch thành mã máy trước khi phát hành (**AOT**) |
| Đặc điểm trong phát triển | Thường thuận tiện cho vòng lặp build/debug nhanh trên các nền tảng hỗ trợ | Thường tốn thêm thời gian chuyển đổi và biên dịch native |
| Khả năng tùy biến mã động | Chịu ràng buộc runtime/nền tảng; không thể giả định tính năng JIT nào cũng dùng được | Không thể dựa vào JIT hoặc sinh mã máy động khi chạy như ứng dụng desktop thông thường |
| Rủi ro cần kiểm tra | Tương thích API, plugin, nền tảng và hiệu năng thực tế | AOT, reflection, generic instantiation, code stripping, plugin và toolchain native |
| Hỗ trợ nền tảng | Không phải nền tảng nào cũng cho chọn Mono | Bắt buộc hoặc thường được dùng trên một số nền tảng; khả năng lựa chọn phụ thuộc Unity/version |

**Không thể kết luận** backend nào luôn chạy nhanh hơn ở mọi trò chơi. Thời gian build, kích thước bản phát hành, khả năng debug, CPU và mức cấp phát bộ nhớ cần đo trong **player build** trên thiết bị đích. Hiệu năng thường chịu ảnh hưởng mạnh từ graphics, physics, scene, asset loading và cách lập trình `Update`/allocation bên cạnh backend.

### Chọn backend và build target

Trong nhiều phiên bản Unity, cấu hình nằm tại **Project Settings > Player > Other Settings > Configuration > Scripting Backend** cho platform được chọn trong **Build Profiles** hoặc **Build Settings**. Một số nền tảng chỉ có một lựa chọn được hỗ trợ; nếu không thấy tùy chọn Mono hoặc IL2CPP, đừng cố chỉnh file cấu hình để ép dùng backend không được hỗ trợ.

Cần phân biệt ba môi trường:

1. **IDE** giúp viết và gợi ý mã, không quyết định toàn bộ cách Unity Player chạy.
2. **Unity Editor / Play Mode** cho phép thử nhanh mã, nhưng không mô phỏng hoàn toàn môi trường player của iOS, Android, WebGL hoặc build IL2CPP.
3. **Player build trên nền tảng đích** là nơi xác thực hành vi thật, dependency, stripping và hiệu năng.

## 5. AOT, reflection, generic và code stripping

### AOT là gì?

**Ahead-of-Time compilation (AOT)** biên dịch mã cần thiết trước khi chạy. Với IL2CPP, quá trình build phải xác định và sinh mã native phù hợp. Đây là khác biệt quan trọng so với mô hình dựa vào JIT để sinh mã cho một số trường hợp tại runtime.

Các trường hợp đáng chú ý:

- **Reflection** tìm kiểu/phương thức bằng tên chuỗi tại runtime.
- **Dependency injection** hoặc **serializer** tự phát hiện và tạo kiểu qua reflection.
- **Generic** được kết hợp với reflection theo cách khiến compiler/linker khó tìm đủ những instantiation cần dùng.
- **Code generation** dựa vào `System.Reflection.Emit`, `DynamicMethod` hoặc sinh mã máy khi ứng dụng đang chạy.

Không phải mọi generic hoặc reflection đều lỗi với IL2CPP; những cách sử dụng phổ biến vẫn hoạt động. Vấn đề xuất hiện khi đường gọi chỉ được biết lúc runtime, bị loại khỏi build hoặc đòi hỏi sinh mã không có sẵn.

### Managed code stripping là gì?

Để giảm kích thước player, Unity có thể **loại bỏ phần managed code được xem là không sử dụng**. Một class hoặc phương thức chỉ được gọi bằng tên chuỗi, JSON hoặc reflection có nguy cơ không được nhận diện là cần giữ. Kết quả: mã chạy trong Editor, nhưng bản player không tìm thấy kiểu hoặc hoạt động khác dự kiến.

Các phương án giảm rủi ro:

1. **Ưu tiên tham chiếu tĩnh** đến những kiểu/phương thức cần thiết khi kiến trúc cho phép.
2. Dùng cơ chế **preserve** được Unity hỗ trợ (ví dụ `[UnityEngine.Scripting.Preserve]` hoặc `link.xml`) cho những thành phần thực sự cần giữ.
3. Đảm bảo các đường đi **generic/AOT** cần thiết được compiler xử lý; `Preserve` không phải phép bảo đảm cho mọi kiểu generic tạo động.
4. Kiểm tra **Managed Stripping Level** của cấu hình build theo phiên bản Unity, cân nhắc kích thước build và rủi ro.
5. Chạy luồng chức năng liên quan reflection/serializer trong **IL2CPP player build** thật.

Ví dụ về annotation với một kiểu được sử dụng qua reflection:

```csharp
using UnityEngine.Scripting;

[Preserve]
public class MessagePayload
{
    public string eventName;
    public int score;
}
```

Annotation này gợi ý cho cơ chế stripping giữ kiểu; **nó không tự thực hiện deserialize, không thay thế việc đăng ký dependency, và không giải quyết mọi hạn chế AOT**. Nếu một thư viện có hướng dẫn IL2CPP riêng, hãy làm theo tài liệu của thư viện và thử bản build.

## 6. API phụ thuộc nền tảng: không phải cứ có trong .NET là chạy

Ngoài phiên bản API và backend, **khả năng thực thi** còn chịu giới hạn nền tảng:

| Nhu cầu | Điều cần lưu ý trong Unity |
| --- | --- |
| Ghi/đọc file | Đường dẫn tuyệt đối Windows không dùng chung cho Android/iOS/WebGL; `Application.persistentDataPath` giúp chọn vùng lưu phù hợp, nhưng cơ chế lưu và giới hạn vẫn khác nhau theo nền tảng. |
| HTTP / network | Có thể dùng `UnityWebRequest` theo khả năng platform; WebGL chịu quy định trình duyệt/CORS, thiết bị di động còn liên quan quyền mạng và chứng chỉ. |
| Nhiều luồng | `Thread`, `Task`, synchronization context và hỗ trợ thread có thể khác trên target; nhiều Unity API phải chạy ở main thread. |
| Sinh mã động | Kỹ thuật dựa trên JIT, runtime emit hoặc assembly loading động có thể bị hạn chế với AOT/IL2CPP và một số nền tảng. |
| Mã native | `DllImport`/PInvoke phải trỏ đến thư viện phù hợp OS, CPU, ABI và cấu hình plugin; một DLL Windows không thể dùng làm bản native Android hoặc iOS. |
| UI và đồ họa | Thư viện desktop .NET không thay thế `UnityEngine`, render pipeline và hệ UI của Unity. |

**Ví dụ lưu dữ liệu:** dùng `Application.persistentDataPath` để xây dựng đường dẫn lưu thay vì hardcode `C:\\Users\\...\\save.json` vào game chạy đa nền tảng. Tuy nhiên, với WebGL, trình duyệt có hệ thống lưu trữ riêng và các ràng buộc về phiên, dung lượng, đồng bộ; phải kiểm tra hành vi lưu/tải trong player thực tế.

## 7. Ví dụ tự kiểm tra: mã chạy ở đâu, dùng API gì?

Tạo script `RuntimeCapabilityProbe.cs` và gắn nó vào một GameObject trong scene. Ví dụ này chỉ sử dụng **API C# phổ biến** và **UnityEngine**, giúp phân biệt thư viện với backend.

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

public sealed class RuntimeCapabilityProbe : MonoBehaviour
{
    [Serializable]
    private sealed class Snapshot
    {
        public string unityVersion;
        public string platform;
        public int total;
    }

    private void Start()
    {
        var values = new List<int> { 2, 3, 5 };
        var snapshot = new Snapshot
        {
            unityVersion = Application.unityVersion,
            platform = Application.platform.ToString(),
            total = 0
        };

        foreach (int value in values)
        {
            snapshot.total += value;
        }

        Debug.Log("Kết quả thử: " + JsonUtility.ToJson(snapshot));

#if ENABLE_IL2CPP
        Debug.Log("Biên dịch với định nghĩa ENABLE_IL2CPP");
#elif ENABLE_MONO
        Debug.Log("Biên dịch với định nghĩa ENABLE_MONO");
#else
        Debug.Log("Không có định nghĩa backend được kiểm tra.");
#endif
    }
}
```

**Đọc đúng ý nghĩa đoạn mã:**

- `System`, `List<int>` và vòng `foreach` là các thành phần C#/.NET; `Application`, `MonoBehaviour`, `Debug.Log` và `JsonUtility` là API Unity.
- `JsonUtility` minh họa serializer tích hợp của Unity cho lớp `[Serializable]` với **field** được hỗ trợ. Nó không có đầy đủ hành vi của mọi thư viện JSON .NET; ví dụ, không nên giả định nó tự serialize một `Dictionary<TKey,TValue>` theo cách thư viện JSON tổng quát làm được.
- `#if ENABLE_IL2CPP` và `#if ENABLE_MONO` là **điều kiện biên dịch** khi các symbol tương ứng được định nghĩa. Thông báo cho biết **nhánh mã được biên dịch**, không phải phép đo runtime backend; kết quả trong Editor không thay thế việc xác nhận player IL2CPP.
- `Application.platform` và `Application.unityVersion` hỗ trợ quan sát môi trường đang chạy; chúng không tự chứng minh một API bên thứ ba tương thích.

### Quy trình chạy và ghi kết quả

1. Tạo một scene thử có GameObject `Probe`, gắn `RuntimeCapabilityProbe`; mở **Console**.
2. Nhấn Play trong Editor, xác nhận log hiển thị `total = 10` bên trong JSON, đồng thời ghi lại Unity version và platform.
3. Chọn build target mà dự án cần phát hành; xem **API Compatibility Level** và **Scripting Backend** có sẵn. Nếu target hỗ trợ Mono và IL2CPP, có thể thực hiện hai bản build thử với cùng scene.
4. Tạo **Development Build** (và script debugging nếu phù hợp/được hỗ trợ), chạy player trên hệ điều hành hoặc thiết bị thật. Quan sát **player log**, thay vì chỉ nhìn Console của Editor.
5. So sánh hành vi. Nếu khác nhau, thu thập **thông báo lỗi đầy đủ, call stack, Unity version, build target, backend, plugin version và Managed Stripping Level** trước khi sửa.

Bảng ghi chép khuyến nghị:

| Môi trường | Cần ghi nhận | Kết quả đạt yêu cầu |
| --- | --- | --- |
| Editor Play Mode | Unity version, `Application.platform`, Console | Script biên dịch và JSON ghi `total:10`. |
| Player Mono (nếu target hỗ trợ) | Platform, backend, player log | Cùng chức năng hoạt động; không có lỗi dependency. |
| Player IL2CPP (nếu target hỗ trợ) | Platform, backend, stripping level, player log | Cùng kết quả logic; không lỗi AOT/stripping/native plugin. |

Nếu backend không được target cho phép chọn thì **không cần ép buộc chạy đủ ba dòng**; chỉ kiểm thử những cấu hình thực sự được Unity hỗ trợ và dự án sẽ phát hành.

## 8. Tình huống thực tế: thêm thư viện JSON cho hệ thống lưu game

**Bài toán:** Game dùng `MonoBehaviour` quản lý scene và prefab, còn dữ liệu save gồm tên người chơi, điểm và vật phẩm. Nhóm cân nhắc dùng một thư viện JSON .NET bên ngoài để serialize dữ liệu, sau đó build Android và WebGL bằng Unity.

**Cách phân tích trước khi chọn package:**

1. **Tính năng cần dùng:** dữ liệu chỉ gồm class có field đơn giản, hay cần dictionary, polymorphism, converter, reflection và versioning?
2. **Framework:** package cung cấp thư viện tương thích với API Compatibility Level của Unity không? Dependency có kéo theo runtime hoặc API chỉ có trong một bản .NET mới hơn không?
3. **Backend:** thư viện có hỗ trợ IL2CPP/AOT không? Có dùng dynamic code generation, reflection tạo generic không được gọi tĩnh hay yêu cầu `link.xml`/preserve không?
4. **Platform:** dependency có native plugin hoặc tính năng file/network không hoạt động trên WebGL không?
5. **Kiểm chứng:** viết mẫu save/load nhỏ, build trên **Android và WebGL**, kiểm tra dữ liệu đọc lại và lỗi trên player.

Nếu dữ liệu đơn giản và hợp với các quy tắc serialize của Unity, có thể bắt đầu bằng `JsonUtility`. Nếu cần những cấu trúc Unity serializer không hỗ trợ, chọn thư viện được xác nhận phù hợp với **Unity version + API profile + IL2CPP + target platform**. Quyết định theo yêu cầu dữ liệu và bằng chứng build thực tế, không chỉ theo mức phổ biến của package trong dự án .NET khác.

Ví dụ một kiểu dữ liệu đơn giản phù hợp cách serialize bằng field:

```csharp
using System;
using UnityEngine;

[Serializable]
public class SaveData
{
    public string playerName;
    public int score;
    public string[] itemIds;
}

public static class SaveDataCodec
{
    public static string ToJson(SaveData data)
    {
        if (data == null) throw new ArgumentNullException(nameof(data));
        return JsonUtility.ToJson(data);
    }

    public static SaveData FromJson(string json)
    {
        if (string.IsNullOrEmpty(json))
            throw new ArgumentException("JSON rỗng.", nameof(json));

        return JsonUtility.FromJson<SaveData>(json);
    }
}
```

Đoạn này xử lý **chuyển đổi dữ liệu sang/từ JSON**, chưa triển khai ghi file, đồng bộ cloud, migration phiên bản save hay chống sửa dữ liệu. `JsonUtility.FromJson<T>` áp dụng cho kiểu dữ liệu thường được hỗ trợ; không nên dùng nó để tạo trực tiếp một `MonoBehaviour` hoặc `ScriptableObject` như lớp dữ liệu độc lập.

## 9. Những lỗi thường gặp và cách khoanh vùng

| Hiện tượng | Kiểm tra đầu tiên | Hướng xử lý |
| --- | --- | --- |
| Cú pháp C# mới báo lỗi ngay trong Console | Unity version và mức hỗ trợ C# | Dùng cú pháp được hỗ trợ hoặc nâng Unity theo kế hoạch dự án; không chỉ đổi phiên bản IDE. |
| `CS0246`, `CS0234`, không tìm thấy thư viện | Namespace, assembly reference, target framework, asmdef, plugin import settings | Thêm dependency đúng bản và đảm bảo assembly được tham chiếu trong cấu hình phù hợp. |
| DLL chạy trong project .NET nhưng không vào Unity | TFM, API Compatibility Level, dependency | Chọn build thư viện có target tương thích Unity; không chỉ sao chép file DLL. |
| Script chạy trong Editor nhưng hỏng trên iOS/WebGL | Scripting Backend, platform APIs, IL2CPP, stripping, platform-specific code | Tạo player development build, đọc log, tạo ví dụ tối thiểu theo lỗi thực. |
| Reflection tìm được class trong Editor nhưng không tìm thấy ở player | Linker stripping hoặc tên kiểu/assembly không đúng | Giữ đúng kiểu cần dùng, kiểm tra `[Preserve]`/`link.xml` và đường gọi AOT. |
| `DllNotFoundException` hoặc lỗi native plugin | Plugin OS/CPU/ABI, dependency native và Import Settings | Chọn thư viện đúng platform/architecture và đóng gói theo hướng dẫn nhà phát hành. |
| Mã ghi file dùng đường dẫn Windows bị lỗi trên mobile | Đường dẫn, quyền ghi, sandbox của OS | Dùng vùng lưu phù hợp như `Application.persistentDataPath`, kiểm thử trên thiết bị. |
| Tác vụ nền làm Unity báo lỗi truy cập API | Script gọi Unity API từ thread khác main thread | Chuyển thao tác UnityEngine về main thread; cân nhắc cách phối hợp tác vụ phù hợp. |
| IL2CPP build chậm, player kích thước lớn | Toolchain native, stripping, plugin và cấu hình build | Đo thời gian/kích thước thực tế, tối ưu dependency và chọn cấu hình theo nhu cầu phát hành. |

### Quy trình tìm nguyên nhân theo thứ tự

```text
Lỗi xuất hiện khi nào?
├─ Ngay khi nhập/biên dịch script trong Editor
│   ├─ Cú pháp/tính năng C#? → Kiểm tra version hỗ trợ
│   └─ Thiếu kiểu/assembly?  → Kiểm tra API profile + dependencies + asmdef
└─ Chỉ khi build/chạy player
    ├─ Lỗi toolchain/nền tảng? → Kiểm tra target, native plugin, backend
    ├─ Lỗi reflection/generic? → Kiểm tra AOT + managed stripping
    ├─ Lỗi đường dẫn/network? → Kiểm tra API platform + quyền truy cập
    └─ Hành vi/hiệu năng khác? → Đo và kiểm thử trên thiết bị đích
```

Để phân tích có thể tái hiện, luôn lưu lại **Unity Editor version, package/SDK version, API Compatibility Level, Scripting Backend, build target, lỗi đầy đủ và các bước tái hiện**. Chỉ đổi từng yếu tố một khi thử khắc phục để biết điều gì thực sự gây lỗi.

## 10. Bài tập thực hành và tự đối chiếu

### Đề bài

Bạn đang làm game có ba target: **Windows, Android và WebGL**. Một đồng đội đề xuất ba phương án:

1. Dùng thư viện JSON chỉ có DLL target `net8.0` vì máy phát triển đã cài .NET 8.
2. Dùng một plugin được giới thiệu là “hỗ trợ Unity” nhưng chưa nêu rõ IL2CPP, Android hoặc WebGL.
3. Dùng `JsonUtility` cho dữ liệu đơn giản gồm `string playerName`, `int score` và `string[] itemIds`; chỉ bổ sung thư viện JSON khác khi xác định tính năng thiếu.

Hãy thực hiện:

1. Phân loại các rủi ro của từng phương án theo ba lớp **ngôn ngữ C#**, **API .NET/dependency**, **backend/platform**.
2. Chỉ ra thông tin bắt buộc phải biết trước khi kết luận một DLL `net8.0` có dùng trực tiếp trong dự án Unity hiện tại được không.
3. Tạo script `RuntimeCapabilityProbe` ở mục 7; chạy trong Editor và một player build mà nền tảng của bạn cho phép, ghi lại JSON và log.
4. Dùng `SaveData` ở mục 8 để encode/decode dữ liệu ví dụ: `playerName = "Linh"`, `score = 120`, `itemIds = {"key", "potion"}`. Kiểm tra các giá trị được khôi phục.
5. Giải thích vì sao **một lượt test Play Mode thành công** chưa đủ để bảo đảm thư viện dùng ổn trên cả ba target.

### Tự đối chiếu

- **Phương án 1:** cài .NET SDK trên máy không thay đổi runtime/API profile của Unity Player. Phải xác nhận target framework và dependency mà Unity/version/profile hỗ trợ; không được mặc định một DLL `net8.0` hoạt động.
- **Phương án 2:** cần ma trận hỗ trợ **Unity version, backend, OS, CPU architecture** và dependency. Nhãn “Unity compatible” chưa đủ để kết luận hỗ trợ WebGL/Android IL2CPP.
- **Phương án 3:** hợp lý để thử với dữ liệu đơn giản mà `JsonUtility` hỗ trợ; vẫn phải test dữ liệu thực và xử lý version/save/load khi mở rộng yêu cầu.
- `RuntimeCapabilityProbe` tính tổng `2 + 3 + 5 = 10`; JSON có `unityVersion`, `platform` và `total`. Platform và thông báo define có thể khác giữa Editor với player.
- Dữ liệu round-trip cần khôi phục `"Linh"`, điểm `120` và hai phần tử `"key"`, `"potion"` theo đúng thứ tự. Việc chuyển đổi JSON này không tự chứng minh tính bền vững của thao tác lưu file.
- Play Mode kiểm tra một môi trường; Android/WebGL còn có AOT, stripping, native plugin, sandbox, browser và các khác biệt thực thi khác, nên phải thử build trên target.

## 11. Ghi nhớ khi phát triển và phát hành game

Trước khi thêm tính năng C# hoặc thư viện .NET vào dự án Unity, tự hỏi:

1. **Ngôn ngữ:** phiên bản Unity có biên dịch cú pháp và kiểu hỗ trợ cần thiết không?
2. **API:** profile .NET và dependency có cung cấp đúng API dự định sử dụng không?
3. **Backend:** Mono hay IL2CPP, có vướng AOT, reflection hoặc stripping không?
4. **Thiết bị đích:** OS, kiến trúc CPU, plugin native, quyền file/network và các giới hạn nền tảng có phù hợp không?
5. **Bằng chứng:** tính năng đã chạy trong player trên thiết bị đích, với log và dữ liệu thực chưa?

**Backend C# của Unity** quyết định cách mã managed được thực thi; **backend server** là hệ thống máy chủ mà trò chơi có thể kết nối để đăng nhập, lưu dữ liệu hoặc đồng bộ multiplayer. Hai khái niệm khác nhau, dù một trò chơi trực tuyến có thể dùng cả hai.

Hiểu đúng các lớp tương thích giúp bạn chọn thư viện có căn cứ, tránh lỗi chỉ phát sinh khi phát hành và tập trung tối ưu đúng chỗ: hành vi MonoBehaviour, scene/prefab, xử lý vật lý, hình ảnh, âm thanh, phân bổ bộ nhớ và hiệu năng thực tế trên thiết bị đích.
