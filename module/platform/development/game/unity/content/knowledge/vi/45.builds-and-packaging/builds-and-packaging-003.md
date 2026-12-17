# Lựa chọn backend scripting và đánh giá Mono hoặc IL2CPP

> **Chương:** Build và đóng gói  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity. Tổ chức scene, GameObject và prefab, lập trình hành vi bằng C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Bạn vừa hoàn thành một game Unity có nhân vật, AI, vật lý và UI. Trong Editor, game chạy ổn định. Khi đóng gói, mục **Scripting Backend** cho phép chọn **Mono** hoặc **IL2CPP** trên một số nền tảng. Đồng đội nói “IL2CPP luôn nhanh hơn”, người khác lại muốn giữ Mono vì build nhanh và dễ kiểm tra lỗi C#. Ai đúng?

Lựa chọn backend ảnh hưởng đến **cách mã C# trở thành chương trình có thể chạy**, quy trình đóng gói, tính tương thích thư viện, debugging và đôi khi hiệu năng/footprint. Nó **không tự động** tối ưu GPU, giảm số draw call hay chữa một thuật toán \(O(N^2)\). Và không phải nền tảng nào cũng cho phép chọn cả hai: **iOS và WebGL điển hình sử dụng IL2CPP/AOT trong Unity**, trong khi khả năng chọn Mono/IL2CPP của desktop và Android tùy phiên bản Unity, kiến trúc CPU và yêu cầu phát hành.

Bài học này hướng dẫn quyết định có bằng chứng: hiểu chuỗi biên dịch, kiểm tra giới hạn nền tảng, tạo hai bản build **cùng chức năng và điều kiện**, ghi nhận tốc độ build, khởi động, CPU, GC, memory, kích thước gói và lỗi tương thích, rồi lựa chọn backend phù hợp với sản phẩm.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **Mono runtime/JIT** và **IL2CPP/AOT** trong Unity, không nhầm IL2CPP với một ngôn ngữ lập trình mới.
2. Vẽ chuỗi **C# → managed assemblies (IL) → runtime hoặc C++/native code** và phân biệt thời điểm biên dịch.
3. Biết trường hợp nền tảng **bắt buộc dùng IL2CPP** và vì sao phải kiểm tra Player Settings theo **target/version cụ thể**.
4. Chọn các biến cần giữ cố định khi so hai backend: scene, code, backend build flags, kiến trúc, chất lượng, stripping và thiết bị.
5. Đo **thời gian build sạch/build gia tăng**, kích thước gói, startup, p50/p95 frame time, memory và GC mà không gộp sai metric.
6. Nhận diện những rủi ro **AOT**, `Reflection.Emit`, dynamic generic instantiation và thư viện tạo mã lúc runtime.
7. Phân biệt **managed code stripping** với AOT; biết khi nào dùng `[Preserve]` hoặc `link.xml` và giới hạn của chúng.
8. Viết mã nhỏ để xác nhận backend thật đang chạy và một workload C# xác định dùng trong profiler.
9. Lập ma trận smoke test cho serializer, reflection, plugin native, exceptions, async, UI và các scene quan trọng.
10. Ra quyết định dựa vào **yêu cầu nền tảng + số liệu player build + khả năng bảo trì**, không chỉ suy từ tốc độ Editor.

## 2. Mono và IL2CPP thực sự khác nhau ở đâu?

### 2.1. Cùng mã nguồn C#, khác cách đi tới mã máy

```mermaid
flowchart TD
    A["C# scripts của Unity"] --> B["C# compiler: managed assemblies / IL"]
    B --> C["Mono backend (nơi nền tảng hỗ trợ)"]
    C --> D["Managed runtime + JIT tại runtime"]
    D --> E["Mã máy thực thi trên CPU"]
    B --> F["IL2CPP backend"]
    F --> G["Managed stripping/linking theo cấu hình"]
    G --> H["IL2CPP chuyển IL sang mã C++"]
    H --> I["Native platform compiler/linker"]
    I --> J["Native executable/libraries"]
    J --> E
```

Các nút trên là **mô hình khái niệm**, không diễn tả mọi chi tiết tối ưu hóa hoặc thứ tự pipeline của từng Unity release. Cả hai phương án đều bắt đầu từ **mã C#** do bạn viết. Các script `MonoBehaviour`, `ScriptableObject`, prefab, scene và phần lớn Unity API mà người lập trình sử dụng **vẫn có dạng giống nhau**.

**Mono backend:** player sử dụng Mono managed runtime theo khả năng nền tảng; ở những nơi JIT được phép, mã IL được biên dịch thành native instructions khi cần. Điều này giúp giảm phần công việc chuyển C# qua C++ trước khi đóng gói và thuận tiện với một số workflow mã động, nhưng runtime vẫn có chi phí khởi động/managed code/GC.

**IL2CPP backend:** Unity chuyển các managed assemblies thành C++, sau đó dùng toolchain C++ của platform để biên dịch trước thành mã máy (**Ahead-of-Time — AOT**). Player không dựa vào việc JIT-compile tùy ý mã C# tại runtime để tạo các bản native tương ứng. Vì vậy build có thể lâu hơn; đổi lại tương thích với các nền tảng hạn chế runtime code generation và có cơ hội tối ưu native phù hợp target.

**IL2CPP không có nghĩa “mọi dòng C# sẽ chạy nhanh như C++ viết tay”.** Chi phí logic, memory layout, cache, calls vào Unity engine, allocations và render pipeline vẫn rất quan trọng.

### 2.2. JIT và AOT khác ở thời điểm biên dịch

| Vấn đề | Mono (nơi hỗ trợ JIT) | IL2CPP |
| --- | --- | --- |
| Chuyển IL thành mã máy | Phần việc có thể xảy ra lúc runtime. | Chuyển IL → C++ và native compile **trước khi phát hành**. |
| Thời gian build | Thường thuận lợi hơn trong vòng lặp chỉnh-sửa-build. | Có thêm bước IL2CPP/C++ compile/link, có thể lâu. |
| Runtime code generation | Phụ thuộc khả năng runtime/platform. | **Không được dựa vào JIT/Reflection.Emit** tạo native code mới khi chạy. |
| Khả năng tối ưu | Phụ thuộc JIT/runtime và workload. | Phụ thuộc C++ toolchain/AOT và workload. |
| Lỗi đặc thù | Runtime/JIT-specific; vẫn có managed errors. | AOT, stripping, native compile/link và managed↔native integration. |
| Bộ nhớ & GC | Có managed heap và GC. | **Vẫn có managed heap và GC**. |
| Debugging | Thường thuận tiện hơn ở môi trường Mono hỗ trợ. | Debug qua Development Build/symbols/tool tương thích; không giống mọi bước JIT. |
| Tính sẵn có | Không phải target nào cũng cho chọn. | Nhiều target yêu cầu hoặc hỗ trợ tốt; kiểm tra cụ thể. |

Không lấy bảng này làm kết luận hiệu năng. Cùng một game, một hệ máy có thể thấy IL2CPP cải thiện CPU, hệ khác ít chênh lệch; một thư viện serializer hoặc dynamic-code dependency có thể gây lỗi chỉ trong player IL2CPP.

### 2.3. Những gì backend **không** thay đổi trực tiếp

- **Rendering:** URP/HDRP/Built-in, shader, batching, overdraw và GPU fill rate không tự được tối ưu chỉ vì chọn IL2CPP.
- **Physics:** số rigidbody, collision pairs và fixed timestep vẫn do thiết kế hệ vật lý quyết định.
- **Asset loading:** texture compression, Addressables, shader warmup, scene structure cần tối ưu riêng.
- **Networking:** số RPC, băng thông và authority policy không đổi chỉ vì backend.
- **GC allocations:** `new`, boxing, LINQ allocation trong hot path vẫn có thể tạo GC pressure ở cả hai.
- **Thuật toán:** vòng lặp tìm mọi cặp enemy vẫn có chi phí gần \(O(N^2)\) ở cả Mono và IL2CPP.

Backend là **một tham số của build**, không thay thế profiling hay cải tiến kiến trúc.

## 3. Kiểm tra ràng buộc nền tảng trước khi so sánh

### 3.1. Không phải lúc nào Mono cũng là một lựa chọn

| Nền tảng | Điều cần xác nhận | Hướng xử lý thực tế |
| --- | --- | --- |
| **Windows/macOS/Linux desktop** | Unity version, target architecture, Player Settings và plugin của dự án có cho cả hai backend không? | Nếu **cả Mono và IL2CPP đều được hỗ trợ**, có thể so trực tiếp trên cùng target. |
| **Android** | Version Unity, CPU architecture, yêu cầu ARM64/phát hành cửa hàng và các tùy chọn Player. | Ưu tiên backend đáp ứng yêu cầu target; chỉ A/B nếu **hai cấu hình cùng architecture thực sự build/chạy được**. |
| **iOS** | Build pipeline AOT, Xcode/toolchain và các kiến trúc hỗ trợ. | Thông thường dùng **IL2CPP**, không giả định có Mono JIT để so trực tiếp trên iPhone. |
| **WebGL** | Hạn chế chạy managed runtime/JIT trong browser; build pipeline WebAssembly. | Thông thường đi qua **IL2CPP** và toolchain web; chú ý thư viện không hỗ trợ browser. |
| **Console/XR đặc thù** | SDK/license/platform restrictions, kiến trúc CPU và chính sách scripting backend của nhà sản xuất. | Dùng backend được target hỗ trợ; không suy từ desktop. |

Các tùy chọn UI và kiến trúc có thể đổi theo **Unity LTS/Unity 6**, platform modules và phiên bản plugin. Nếu Player Settings **không hiện Mono**, không nên tìm mẹo ép backend không được hỗ trợ. Hãy chọn cấu hình phù hợp target và kiểm thử ngay từ đầu dự án.

### 3.2. Không đánh tráo architecture khi so backend

Ví dụ **không công bằng**:

- Build A: Mono, Android ARMv7, Development Build;
- Build B: IL2CPP, Android ARM64, Release;
- sau đó kết luận “IL2CPP nhanh hơn 30%”.

Ba biến đã thay đổi: **backend, architecture, build flags**. Kết quả không thể quy riêng cho IL2CPP. Nếu một target chỉ hỗ trợ một backend ở architecture cần phát hành, đó là **ràng buộc sản phẩm**, không phải một phép A/B có đủ hai nhánh.

Một thử nghiệm A/B chuẩn phải chạy **trên cùng thiết bị và target kiến trúc**. Với sản phẩm nhiều nền tảng, hãy lập các kết quả **riêng cho desktop, Android, iOS…**, không chia tốc độ PC cho mobile rồi gọi là speedup.

### 3.3. Vòng lặp phát triển khác bản release

Nhiều nhóm chọn workflow:

1. Kiểm tra chức năng nhanh trong **Editor**.
2. Nếu target cho phép, dùng **Mono player** cho một phần vòng lặp dev/build nhanh.
3. Chạy **IL2CPP player** sớm trong CI hoặc theo nhịp thử thường xuyên để phát hiện AOT/stripping/plugin issues.
4. Phát hành bằng backend **được target và yêu cầu sản phẩm hỗ trợ**, sau khi benchmark release.

Đừng đợi sát ngày phát hành mới đổi sang IL2CPP. Lúc đó một serializer dùng Reflection.Emit hoặc plugin có native-code assumption sai có thể khiến toàn bộ pipeline bị chặn.

## 4. Chọn backend trong Unity và xác nhận bản build

### 4.1. Các bước thực hành

1. Mở project Unity và chuyển **Build Target** đúng nền tảng. Tùy version, dùng `File → Build Settings` hoặc `File → Build Profiles`.
2. Mở `Project Settings → Player` cho platform hiện tại.
3. Trong nhóm `Other Settings → Configuration` (tên/vị trí có thể thay đổi), tìm **Scripting Backend**.
4. Chọn **Mono** hoặc **IL2CPP** nếu lựa chọn đó được hỗ trợ.
5. Kiểm tra **Target Architecture**, **API Compatibility Level**, **Managed Stripping Level**, scripting define symbols và IL2CPP code generation settings nếu hiện.
6. Giữ scene, quality, resolution, graphics API, compression/asset settings và các backend-independent flags giống nhau.
7. Xác định build là **Development Build** hay **release build**; không dùng một loại cho A và loại khác cho B.
8. Build vào **hai thư mục output khác nhau** để không ghi đè artifacts, ví dụ `Builds/Windows_Mono` và `Builds/Windows_IL2CPP` nếu target hỗ trợ.
9. Chạy player thật, kiểm tra log backend/Unity version/architecture trước khi thu số liệu.
10. Lưu metadata build: Unity version, target, architecture, build flags, package versions và commit/code revision.

Các đường dẫn `Builds/...` ở đây chỉ minh họa workflow **trong project của người học**, không yêu cầu tự tạo file nào bên ngoài bài viết.

### 4.2. Managed Stripping Level là biến độc lập

Managed stripping loại code được hệ thống linker xác định là không cần cho player theo chính sách build. Mức stripping **cao hơn** có thể làm giảm managed code/binary size nhưng cũng tạo nguy cơ thiếu class/method chỉ dùng qua reflection hoặc convention.

**Không đồng nhất hai khái niệm:**

- **AOT:** mã cần thực thi phải có đường biên dịch native phù hợp trước lúc chạy.
- **Stripping:** mã/thành phần có thể bị loại nếu linker cho rằng không được tham chiếu.

Một loại lỗi có thể xảy ra **ngay cả khi** loại kia đã xử lý đúng. Ví dụ `link.xml` giữ một class reflection không tự biến `System.Reflection.Emit` thành khả năng JIT trên IL2CPP.

Nếu muốn so tác động **chỉ của backend**, giữ mức stripping và những settings liên quan càng tương đương càng tốt, ghi lại mọi bất đối xứng bắt buộc do target. Muốn khảo sát stripping level thì tổ chức **thử nghiệm riêng**.

### 4.3. Tùy chọn IL2CPP code generation

Một số phiên bản Unity cung cấp các tùy chọn ưu tiên như **faster runtime** hoặc **faster (smaller) builds** cho IL2CPP. Chúng có thể đổi thời gian build, kích thước và hiệu năng. Không so Mono với IL2CPP rồi thay cả kiểu tối ưu C++ giữa các lượt IL2CPP mà không ghi chú.

Luồng thử có thứ tự:

1. Chọn backend theo target.
2. Giữ code generation setting cố định để đo baseline.
3. Nếu IL2CPP đã được chọn, thay **riêng** một tùy chọn code generation/stripping khi có lý do.
4. Đo lại build time, player frame, size và chức năng.

**Không ép dùng mức stripping/optimization tối đa chỉ vì build nhỏ hơn** khi smoke test chưa đủ.

## 5. Ma trận quyết định: khi nào chọn Mono, khi nào chọn IL2CPP?

| Tình huống | Lựa chọn nên xem xét | Lý do |
| --- | --- | --- |
| Phát triển desktop, sửa và build nhiều lần/ngày | **Mono nếu target hỗ trợ** | Có thể rút ngắn vòng lặp thử nhanh; vẫn cần test backend release. |
| iOS hoặc platform yêu cầu AOT | **IL2CPP** | Ràng buộc nền tảng quan trọng hơn benchmark lựa chọn. |
| Game cần tối ưu CPU trên player release | **Đo IL2CPP và Mono nếu cùng hỗ trợ** | Lợi ích khác theo workload, compiler và hardware. |
| Dự án dùng plugin reflection/code generation phức tạp | **Kiểm tra IL2CPP từ sớm** | Phát hiện giới hạn AOT/stripping, thay phụ thuộc nếu cần. |
| Gói cài đặt phải rất nhỏ | **Đo cả hai** khi khả dụng | Native binary, stripping, stripping support và symbols có thể làm size khác. |
| Game có nhiều GC spikes | **Tối ưu allocations ở cả hai** | IL2CPP vẫn có managed GC. |
| Có native plugin cho Android/iOS/desktop | **Xác minh ABI và backend** | P/Invoke, kiến trúc, calling convention và native dependencies. |
| Platform chỉ cho một backend | **Dùng backend được hỗ trợ** | Không có A/B trực tiếp hợp lệ tại target đó. |

**Không có quy tắc “Mono dành cho mọi bản Debug, IL2CPP dành cho mọi bản Release”** ở tất cả project. Đó có thể là workflow của một nhóm khi được target hỗ trợ, không phải cơ chế Unity bắt buộc. Sản phẩm cần chọn theo **thiết bị người chơi, quy định phát hành, thư viện và dữ liệu profiler**.

## 6. IL2CPP, AOT và những lỗi thư viện thường gặp

### 6.1. Reflection để tìm loại đã biên dịch khác với tạo mã mới

**Reflection thông thường** như `typeof(T)`, `GetType()`, `GetFields()`, `Activator.CreateInstance()` có thể hoạt động trong IL2CPP nếu các type/member cần thiết **còn được giữ** và các generic instantiations cần thiết có native code.

**Runtime code generation** như `System.Reflection.Emit`, dynamic proxy dựng mã IL mới hoặc serializer dựa vào việc JIT compile code mới **không nên mặc định hoạt động** trên IL2CPP AOT. Một số thư viện có fallback interpreter/source-generated code; phải kiểm thử đúng phiên bản thư viện.

Đừng kết luận “mọi reflection đều lỗi trên IL2CPP”. Vấn đề là **có đủ metadata/code sau stripping và có đường native AOT tương ứng không**.

### 6.2. Ví dụ plugin/factory nhận type bằng chuỗi

Giả sử project có một loader lấy tên kiểu từ cấu hình, rồi tạo đối tượng bằng reflection. Đây là ví dụ rủi ro khi type không được tham chiếu trực tiếp:

```csharp
using System;
using UnityEngine;

namespace Game.Save
{
    public sealed class SaveRecord
    {
        public int Level;
        public string SceneId;
    }

    public sealed class InventoryRecord
    {
        public int Gold;
    }
}

public sealed class BackendReflectionSmokeTest : MonoBehaviour
{
    [SerializeField] private string configuredTypeName =
        "Game.Save.SaveRecord, Assembly-CSharp";

    private void Start()
    {
        Type dataType = Type.GetType(
            configuredTypeName,
            throwOnError: false
        );

        if (dataType == null)
        {
            Debug.LogError(
                "Không tìm được type qua reflection."
            );
            return;
        }

        try
        {
            object instance =
                Activator.CreateInstance(dataType);

            Debug.Log(
                "Reflection created: " +
                instance.GetType().FullName
            );
        }
        catch (Exception error)
        {
            Debug.LogError(
                "Không thể tạo instance: " +
                error.GetType().Name
            );
        }
    }
}
```

Script trên dùng `Assembly-CSharp` **chỉ vì giả định file chưa được đặt trong assembly definition riêng**. Nếu project sử dụng `Game.Runtime.asmdef`, tên assembly trong chuỗi và linker config phải là **tên assembly thực tế**. Đừng dùng `Type.GetType` trả null rồi kết luận IL2CPP không hỗ trợ reflection.

Trong bản **Development Build IL2CPP**, kiểm tra:

- `Type.GetType` có trả đúng type không?
- Constructor và field cần serialize có bị stripping không?
- Ngoài smoke test này, luồng save/load thực có đọc được dữ liệu qua nhiều scene không?
- Có library nào cố sinh IL mới bằng `Reflection.Emit`/runtime proxy không?
- Lỗi chỉ xảy ra ở **High Stripping** hay cả mức thấp?

### 6.3. Dùng link.xml khi cần giữ type được truy cập động

Ví dụ `Assets/link.xml` trong project thực tế (được trình bày **để học**, không tạo file ở lượt này):

```xml
<linker>
  <assembly fullname="Assembly-CSharp">
    <type fullname="Game.Save.SaveRecord" preserve="all" />
    <type fullname="Game.Save.InventoryRecord" preserve="all" />
  </assembly>
</linker>
```

`preserve="all"` chỉ nên dùng khi thật sự cần đầy đủ member; giữ quá rộng có thể làm gói lớn, tăng code AOT và thời gian build. Có thể dùng `[UnityEngine.Scripting.Preserve]` trên type/member được xác định rõ. Tùy mức stripping và framework, một số thư viện có cấu hình bảo toàn riêng.

**Giới hạn của link.xml:**

1. Giữ metadata/methods không đồng nghĩa hỗ trợ tạo mã IL tại runtime.
2. Không tự giải quyết mọi trường hợp dynamic **closed generic instantiation**.
3. Không sửa native plugin bị sai kiến trúc hoặc symbol.
4. Không tự bảo đảm serializer hoạt động với mọi kiểu chưa từng test.
5. Cần kiểm tra **trong player IL2CPP thật**, không chỉ Editor.

### 6.4. Generics và AOT

C# generics thông thường vẫn được IL2CPP hỗ trợ. Nhưng nếu ứng dụng chỉ biết một tổ hợp `GenericMethod<SomeStruct>` **qua reflection sau khi build** và không có đường biên dịch AOT cho tổ hợp cần dùng, có thể gặp lỗi runtime hoặc codegen/stripping.

Một cách giảm rủi ro là **dùng các kiểu và generic combinations cụ thể trong code thật**, nhất là value-type specializations, đồng thời giữ type/member cần reflection và viết smoke tests cho chúng. Ví dụ:

```csharp
public static class SaveFactory<T> where T : new()
{
    public static T CreateDefault()
    {
        return new T();
    }
}

// Trong một đường chạy thực của player:
Game.Save.SaveRecord save =
    SaveFactory<Game.Save.SaveRecord>.CreateDefault();

Game.Save.InventoryRecord inventory =
    SaveFactory<Game.Save.InventoryRecord>.CreateDefault();
```

Đoạn cuối chỉ là **fragment trong method**, không phải file script độc lập. Lời gọi cụ thể cho phép toolchain nhìn thấy các tổ hợp được dùng, nhưng **không phải chứng minh** mọi thư viện reflection/generic trong game đã an toàn. Kiểm thử luồng runtime thực của serializer, DI container và plugin.

**Không giải quyết bằng cách thêm các lời gọi vào một nhánh `if (false)` rồi mặc định code compiler/linker sẽ giữ chúng**: optimizer có thể loại nhánh không thể chạy.

### 6.5. Native plugins và P/Invoke

Với `[DllImport]` hoặc plugin native:

- Thư viện phải được build cho đúng **CPU architecture** và OS (ARM64, x64, v.v.).
- Plugin Import Settings phải cho phép đúng platform; C# không thể nạp file DLL Windows trong iOS player.
- Kiểm tra **calling convention**, marshalling của string/array/struct, ownership bộ nhớ và thread.
- Các hàm native dùng callback về managed code cần kiểm tra ràng buộc **AOT callback/attribute** tương ứng backend/platform.
- Chạy thử chức năng plugin trên **thiết bị thật** và build release, không chỉ trong Editor.

Nếu Mono build chạy nhưng IL2CPP build lỗi, đừng chỉ nhìn một frame profiler. Đọc **Editor build log + player log/native crash symbols** để phân loại compilation, linking, runtime stripping, marshalling hay platform ABI.

## 7. Debugging và bảo mật bản phát hành

### 7.1. Mono thuận tiện trong quá trình phát triển nhưng không thay testing

Mono có thể phù hợp hơn với một số workflow debug managed và vòng lặp build nhanh ở target hỗ trợ. Tuy nhiên:

- Editor Play Mode **không phải** mô phỏng byte-for-byte player Mono/IL2CPP.
- IL2CPP Development Build có thể được **debug** qua workflow Unity/IDE/platform phù hợp, nhưng trải nghiệm và native symbols khác Mono.
- Native crashes cần stack traces/symbols của đúng build; không nhầm `C# exception` với crash CPU.
- Stripping/optimization có thể làm call stack khó đọc trong release, nên cần **symbol files và build IDs** được quản lý đúng.

**Đừng thêm `Development Build`/`Script Debugging` rồi dùng số đo performance của build đó làm kết luận release** mà không xác minh bản phát hành có flags tương đương về workload.

### 7.2. IL2CPP không phải anti-cheat tuyệt đối

IL2CPP biên dịch mã IL thành native binary, khiến cấu trúc phân tích khác managed assemblies Mono, nhưng **không tự làm game an toàn trước reverse engineering, memory editing hay cheat**. Những dữ liệu nhạy cảm và luật quan trọng trong multiplayer vẫn cần server authority, validation và security design đúng.

Không lưu API secret hoặc khóa riêng có thể truy xuất ở client rồi tin rằng “IL2CPP đã biên dịch native nên không ai đọc được”. Quyền sở hữu thông tin và mức tin cậy của client là vấn đề thiết kế hệ thống, không phải một tùy chọn build.

## 8. Thiết kế thí nghiệm A/B có ý nghĩa

### 8.1. Bảng điều kiện phải giống nhau

Chọn **một platform hỗ trợ cả Mono và IL2CPP**, ví dụ **Windows x64** trên phiên bản Unity đang dùng nếu Player Settings thực sự cho phép. Trong mỗi lượt:

| Biến | Cần giữ |
| --- | --- |
| **Source revision** | Cùng commit và package lock/dependencies. |
| **Scenes và assets** | Cùng danh sách scene, Addressables, texture, shader variants, audio. |
| **Target platform/architecture** | Cùng OS, x64/ARM64, Graphics API và driver. |
| **Release/development flags** | Cùng `Development Build`, profiler, script debugging, logging policy. |
| **Managed Stripping Level** | Tương đương/giống nhau khi có thể; công bố khác biệt bắt buộc. |
| **Quality/Rendering** | Cùng URP asset, resolution, VSync, FPS cap, shadows, dynamic resolution. |
| **Workload** | Cùng seed, số NPC, camera path, scene sequence và thời gian chơi. |
| **Thiết bị** | Cùng máy, chế độ nguồn, độ nóng ban đầu, app nền, network. |
| **Measurement window** | Cùng warm-up, thời lượng ghi, số lượt và phương pháp percentile. |

**Biến duy nhất mong muốn khác** là Scripting Backend. Những thứ buộc phải khác do backend/toolchain (ví dụ native output format và symbols) phải được **ghi vào metadata**, không cố giấu.

### 8.2. Tách bốn nhóm số đo

1. **Build pipeline:** cold build time, incremental build time, số lỗi native/link, độ ổn định CI. Không đo chung build lần đầu mới download SDK với build đã cache.
2. **Artifact:** installer/package size, installed size, code binary và symbol files. Đừng tính symbols vào một bên nhưng loại khỏi bên kia.
3. **Runtime steady-state:** CPU Main/Render/Job workers, frame p50/p95/p99, GC.Alloc, Unity managed/native memory và GPU khi cần.
4. **Compatibility/UX:** cold launch đến playable scene, scene switch, serializer/reflection, native plugins, async/network, crash, input và memory pressure.

Một backend có thể **build lâu hơn nhưng runtime tốt hơn**; mặt khác một game GPU-bound có thể có gần như **cùng frame time** dù marker C# giảm. Cần đánh giá theo ràng buộc sản phẩm, không có một “điểm nhanh nhất” cho mọi dự án.

### 8.3. Lặp nhiều lần và tránh nhiễu

- Build sạch **ít nhất vài lần**, không lẫn warm cache với cold cache. Phân biệt elapsed total và thời gian riêng IL2CPP/C++ native compilation.
- Chạy player sau khi đã tải đủ asset/shader; thu startup **riêng** nếu startup là mục tiêu.
- Đo 2–5 phút steady-state với cùng camera/gameplay. Với mobile, chạy dài hơn để thấy thermal throttling và memory.
- Luân phiên thứ tự Mono/IL2CPP khi có thể, để một backend không luôn được chạy lúc máy mát.
- Thu ít nhất ba lượt hợp lệ mỗi bản; báo median/độ phân tán, **không chọn một lần nhanh nhất**.
- Khi dùng Deep Profiling, hiểu rằng instrumentation có overhead lớn. Dùng profiler chi tiết ở các lượt chẩn đoán riêng.
- Sau khi chọn backend, chạy **release candidate** đúng architecture/stripping như sản phẩm thực.

### 8.4. Vì sao không benchmark trong Editor?

Editor sử dụng môi trường managed/runtime và nhiều subsystems khác Player; các chi phí như Editor UI, domain reload, Inspector và AssetDatabase không đại diện release. Đặt `Scripting Backend = IL2CPP` trong Player Settings **không làm Editor Play Mode trở thành một player IL2CPP**.

**Không kết luận tốc độ IL2CPP từ profiler Editor.** Phải **Build & Run** trên target được hỗ trợ và đọc marker ngay trong player.

## 9. Script 1 — ghi dấu backend thực tế đang chạy

Tạo file ví dụ `Assets/Scripts/BackendBuildStamp.cs` trong dự án của người học:

```csharp
using UnityEngine;

public static class BackendBuildStamp
{
#if ENABLE_IL2CPP
    private const string Backend = "IL2CPP";
#elif ENABLE_MONO
    private const string Backend = "Mono";
#else
    private const string Backend = "Unknown/other";
#endif

    [RuntimeInitializeOnLoadMethod(
        RuntimeInitializeLoadType.BeforeSceneLoad)]
    private static void ReportOnce()
    {
        Debug.Log(
            "[GAME_UNITY Backend] " +
            "backend=" + Backend +
            "; platform=" + Application.platform +
            "; unity=" + Application.unityVersion +
            "; debugBuild=" + Debug.isDebugBuild +
            "; cpuCount=" + SystemInfo.processorCount +
            "; qualityIndex=" + QualitySettings.GetQualityLevel()
        );
    }
}
```

### 9.1. Cách dùng

1. Tạo script một lần trong source được compile cho player.
2. Build bản Mono, chạy player và ghi `backend=Mono`.
3. Build bản IL2CPP, chạy player và ghi `backend=IL2CPP`.
4. Nếu log báo `Unknown/other`, kiểm tra scripting symbols/Unity version trước khi tin số liệu.
5. Ghi build ID/commit/version/architecture thêm từ CI nếu có; ví dụ trên cố ý không đưa token hay thông tin người dùng vào log.

`ENABLE_IL2CPP` và `ENABLE_MONO` là scripting define symbols gắn với backend khi được Unity cung cấp. Chúng **không thay thế xác minh Player Settings và output build**. Chạy script trong **Editor** không chứng minh player tương lai dùng cùng backend; cần lấy log **trong executable đã build**.

### 9.2. Không ép định tuyến logic gameplay theo backend nếu không cần

Tránh:

```csharp
#if ENABLE_IL2CPP
    // Cứ là IL2CPP thì tắt AI để FPS cao hơn.
#else
    // Mono mới tính đủ AI.
#endif
```

Nếu bạn thay workload như vậy, phép A/B không còn cùng gameplay. Conditional compilation chỉ nên dùng khi thực sự phải xử lý **API/platform differences**, có test cho mỗi nhánh. Chỗ khác biệt cần được ghi vào báo cáo để không nhầm chênh lệch gameplay với lợi ích backend.

## 10. Script 2 — workload C# xác định để kiểm tra CPU marker

Đặt `BackendComparisonProbe.cs` vào scene benchmark, gắn trên một GameObject riêng. Script dùng **một mảng dữ liệu được khởi tạo theo seed cố định**, mô phỏng hàng nghìn đối tượng bằng phép toán float đơn giản, không tạo array/list mỗi frame. Nó dùng cùng C# source ở cả Mono và IL2CPP.

```csharp
using System;
using Unity.Profiling;
using UnityEngine;
using UnityEngine.Profiling;

public sealed class BackendComparisonProbe : MonoBehaviour
{
    private static readonly ProfilerMarker WorkMarker =
        new ProfilerMarker("GAME_UNITY.Backend.CpuWork");

    [SerializeField, Range(1000, 50000)]
    private int elementCount = 10000;

    [SerializeField, Range(1, 30)]
    private int passesPerFrame = 6;

    [SerializeField, Min(1)]
    private int warmupFrames = 120;

    [SerializeField, Min(60)]
    private int measureFrames = 600;

    private const float SimulationStep = 1f / 60f;
    private float[] positions;
    private float[] speeds;

    private int frames;
    private int samples;
    private long totalTicks;
    private float checksum;

    private void Awake()
    {
        int n = Mathf.Max(1, elementCount);
        positions = new float[n];
        speeds = new float[n];

        // Pseudo-random generator xác định.
        // Mọi backend nhận đúng cùng input cho cùng n.
        uint state = 20261215u;

        for (int i = 0; i < n; i++)
        {
            state = unchecked(
                state * 1664525u + 1013904223u
            );
            positions[i] = 20f *
                ((state & 0xFFFFu) / 65535f);

            state = unchecked(
                state * 1664525u + 1013904223u
            );
            speeds[i] = 0.2f +
                1.8f * ((state & 0xFFFFu) / 65535f);
        }
    }

    private void Update()
    {
        long startTicks;

        using (WorkMarker.Auto())
        {
            startTicks = System.Diagnostics.Stopwatch.GetTimestamp();

            for (int pass = 0; pass < passesPerFrame; pass++)
            {
                for (int i = 0; i < positions.Length; i++)
                {
                    float next =
                        positions[i] + speeds[i] *
                        SimulationStep;

                    if (next >= 20f)
                        next -= 20f;

                    positions[i] = next;
                }
            }

            // Cho kết quả cuối được sử dụng, tránh
            // một workload chỉ tính rồi bỏ.
            checksum =
                positions[0] +
                positions[positions.Length - 1];

            long ticks = System.Diagnostics.Stopwatch.GetTimestamp() -
                startTicks;

            if (frames >= warmupFrames &&
                frames < warmupFrames + measureFrames)
            {
                totalTicks += ticks;
                samples++;
            }
        }

        frames++;

        if (frames == warmupFrames + measureFrames)
        {
            ReportAndStop();
        }
    }

    private void ReportAndStop()
    {
        double meanMs = samples > 0
            ? 1000.0 * totalTicks /
              (System.Diagnostics.Stopwatch.Frequency * samples)
            : 0.0;

        long monoUsedBytes =
            Profiler.GetMonoUsedSizeLong();

        Debug.Log(
            "[Backend probe] frames=" + frames +
            ", n=" + positions.Length +
            ", passes=" + passesPerFrame +
            ", meanMarkerWorkMs=" +
            meanMs.ToString("F4") +
            ", checksum=" + checksum.ToString("F3") +
            ", managedUsedMB=" +
            (monoUsedBytes / 1048576.0).ToString("F1")
        );

        enabled = false;
    }
}
```

### 10.1. Dùng script thế nào để không tự lừa mình?

1. Cố định `elementCount = 10000`, `passesPerFrame = 6`, `warmupFrames = 120`, `measureFrames = 600`.
2. Đảm bảo **cùng scene** và không có script nào khác sửa các mảng này.
3. Build Mono và IL2CPP **cùng target architecture, graphics, quality, code, Development/Release flags**.
4. Chạy vài lượt player; lưu `meanMarkerWorkMs`, `checksum` và profiler frame distributions.
5. So checksum tại **cùng số frame**, với dung sai float nhỏ nếu backend/CPU có khác biệt rounding; không so giá trị ở hai thời điểm t khác nhau.
6. Dùng Unity Profiler `GAME_UNITY.Backend.CpuWork` để xem profile thực và p50/p95 của sample nếu cần.
7. Chạy thêm **gameplay scene thật**: kết quả từ một vòng lặp mảng **không đại diện** UI, AI pathfinding, physics, GPU hay toàn bộ game.

Script thu **mean thời gian công việc** bằng `Stopwatch` và ghi log **một lần** sau cửa sổ, không thu p95 trong mã. Marker và Stopwatch có chút overhead, chung với cả hai build; muốn số liệu frame p95/p99, đọc profiler hoặc capture nhiều frame phù hợp. `Profiler.GetMonoUsedSizeLong()` cho **managed memory theo counter Unity**, không phải RAM tiến trình theo OS.

### 10.2. Tại sao dùng fixed simulation step trong benchmark?

Nếu Mono chạy 58 FPS và IL2CPP chạy 63 FPS, dùng `Time.deltaTime` sẽ làm vị trí thay đổi theo thời gian và có thể đưa logic sang nhánh khác. `SimulationStep = 1/60` và số passes cố định giúp hai lượt thực thi **cùng số phép tính mỗi frame**. Đó là mục tiêu của **CPU micro-workload có kiểm soát**.

Tuy nhiên, **gameplay thực** vẫn thường cập nhật bằng delta time/tick cố định theo thiết kế và có coupling với physics/render. Không sửa mọi gameplay thành fixed per-frame step chỉ để các số profiler đẹp. Đây là **phép thử bổ sung**, không phải kiến trúc gameplay khuyến nghị.

### 10.3. Chuyển từ micro-workload sang phép đo người chơi cảm nhận

Trên game thật:

- Giữ camera replay, scene, UI, network và số enemy tương đương.
- Đo **total frame p50/p95/p99** cùng CPU Main/Render/GPU time.
- Khi CPU work giảm nhưng **GPU 20 ms/frame**, FPS có thể không đổi; CPU không phải nút cổ chai.
- Khi IL2CPP làm build lớn hơn, xem giới hạn download/install trước khi chọn.
- Khi IL2CPP lỗi serializer, sửa compatibility trước khi so FPS; một bản chạy thiếu gameplay không phải bản “nhanh hơn”.

Đừng gộp `meanMarkerWorkMs` của script với `total frame p95` rồi tính một tỷ số “backend speedup” không có nghĩa.

## 11. Đo build time, startup, memory và kích thước gói

### 11.1. Cold build và incremental build

| Metric | Định nghĩa cần thống nhất | Điều có thể gây nhiễu |
| --- | --- | --- |
| **Clean build time** | Từ bắt đầu tác vụ build tới player artifact hoàn chỉnh sau khi điều kiện cache được mô tả. | Lần đầu download SDK, shader cache, antivirus scan, native compiler startup. |
| **Incremental build time** | Build lại sau một thay đổi C# giống nhau, giữ cache theo protocol. | Build cache không cùng trạng thái, asset import lẫn vào thời gian đo. |
| **Package output size** | Dung lượng installer/archive/app bundle theo cùng quy tắc. | Symbols/debug files, compression khác nhau. |
| **Installed footprint** | Dung lượng sau cài đặt theo OS/giải nén. | Shared runtime/platform support và data cache. |
| **Native symbols size** | Symbols phục vụ crash reporting/debugging. | Bên A mang symbols theo gói, bên B đặt ngoài gói. |

IL2CPP thường thêm bước **convert IL → C++ → native compile/link**, có thể tăng clean build time. Tuy nhiên thời gian thực tùy CPU build agent, cache, Unity version, IL2CPP code generation, stripping và platform toolchain. Cần đo **thời gian vòng lặp phát triển** nếu đây là mục tiêu; không chỉ đo build full clean một lần.

### 11.2. Startup không chỉ là scripting backend

Một game mở chậm có thể do:

- cold launch process/OS;
- nạp managed/native runtime và thư viện;
- load scene, preload Addressables, shader variants;
- khởi tạo texture/mesh, AudioMixer, network;
- tạo nghìn GameObjects ngay trong `Awake/Start`.

Muốn đo **từ người dùng nhấn icon đến màn hình có thể tương tác**, cần timestamp/OS instrumentation từ **lúc launch**, không chỉ đọc `Time.realtimeSinceStartup` tại `Start()` rồi gọi đó là tổng cold-start. Unity timebase có thể bắt đầu sau những bước OS launch/loader đã diễn ra.

Phân đoạn:

```text
OS launch
  -> runtime/native libraries ready
  -> first scene loading
  -> Awake / OnEnable / Start
  -> assets & shaders critical ready
  -> first interactive frame
```

Cùng một backend có thể nhanh ở **runtime initialization** nhưng chậm ở **asset loading**. Cần marker/hệ đo phù hợp để phân biệt.

### 11.3. IL2CPP không loại bỏ managed heap/GC

Cả hai backend đều thực thi mã managed theo mô hình C# và Unity vẫn quản lý heap/GC. Ví dụ:

```csharp
// Cần tránh trong hot path nếu gây allocations không cần:
void Update()
{
    string label = "HP: " + currentHp;
    hpText.text = label;
}
```

Dù player dùng IL2CPP, phép nối chuỗi và gán text mỗi frame vẫn có thể cấp phát và khiến UI rebuild; code cần tối ưu theo **khi giá trị thực sự đổi**. Tương tự, LINQ, closures/delegates, boxing và tạm tạo List mỗi frame không tự biến mất vì native compilation.

Khi so memory:

- Managed heap: Unity/Profiler managed counters;
- native Unity allocations: `Profiler.GetTotalAllocatedMemoryLong()` và các module phù hợp;
- graphics resources: counters GPU/texture;
- OS process footprint/RSS/PSS: công cụ của hệ điều hành.

**Không cộng bừa managed + native + OS footprint** nếu counters chồng lấp. Đo trong cùng điều kiện load scene và ở cả **peak lúc chuyển scene**, không chỉ memory ổn định.

### 11.4. Điều gì làm binary IL2CPP lớn hoặc nhỏ?

- Native code do IL2CPP tạo, C++ compiler/linker optimization;
- generic instantiations, số type/method cần giữ;
- managed stripping và các cấu hình `link.xml`/`[Preserve]`;
- native plugins, runtime libraries, debug symbols;
- architecture universal/multi-ABI;
- mức nén package và phần assets (textures/audio có thể chiếm phần lớn).

Vì thế **không có bảo đảm IL2CPP luôn làm build nhỏ hơn hoặc lớn hơn Mono** trên mọi target. Đo **cả code binary lẫn toàn package**, và giải thích có/không gồm symbols.

## 12. Ví dụ bảng kết quả và cách rút kết luận

### 12.1. Bảng trống để ghi thực nghiệm

| Chỉ số | Mono | IL2CPP | Ghi chú |
| --- | --- | --- | --- |
| Unity version / target / arch | Ghi | Ghi | Phải cùng target hỗ trợ cả hai. |
| Managed Stripping Level | Ghi | Ghi | Công bố khác biệt bắt buộc. |
| Clean build time | Đo | Đo | Cùng quy trình cache. |
| Incremental build time | Đo | Đo | Cùng thay đổi C#. |
| Package size (MB) | Đo | Đo | Quy định rõ gồm/không symbols. |
| Cold startup to interactive (s) | Đo | Đo | OS launch → usable scene. |
| CPU work marker p50 (ms) | Đo | Đo | Cùng workload, cùng window. |
| Total frame p95 (ms) | Đo | Đo | Nhiều lượt, player build. |
| Managed/OS memory | Đo | Đo | Cùng counter và thời điểm. |
| GC spike count | Đo | Đo | Cùng gameplay, theo phiên. |
| Reflection/plugin smoke tests | Pass/Fail | Pass/Fail | Không chấp nhận một nhánh chạy thiếu tính năng. |

Kèm **build ID, revision, GPU/CPU/OS, graphics API, quality, resolution, FPS cap** và log của mỗi lượt. Tách **Development Build** và **release** thành các bảng riêng nếu flags khác.

### 12.2. Số liệu hoàn toàn giả định để luyện suy luận

Giả sử **Windows x64**, cùng PC và code, hai backend đều được target hỗ trợ, mỗi bản chạy lại nhiều lần với điều kiện tương đương. Các số sau chỉ là **ví dụ minh họa — không phải kết quả đo Unity thật**:

| Chỉ số | Mono | IL2CPP |
| --- | ---: | ---: |
| Clean build time (phút) | 3,2 | 9,5 |
| Incremental build (giây) | 34 | 78 |
| Installed size, không gồm debug symbols (MB) | 180 | 192 |
| Cold startup to playable (giây) | 2,0 | 1,9 |
| CPU gameplay marker p50 (ms) | 4,1 | 3,4 |
| Total frame p95 (ms) | 19,8 | 18,9 |
| Managed used at minute 5 (MB) | 122 | 120 |
| Save/load/Reflection/native plugin smoke test | Pass | Pass |

Cách hiểu hợp lệ:

- IL2CPP giảm CPU marker p50 khoảng \((4,1-3,4)/4,1 \approx 17,1\%\) **trong workload minh họa**.
- Total frame p95 chỉ cải thiện \((19,8-18,9)/19,8 \approx 4,5\%\); điều này **không mâu thuẫn** vì CPU marker chỉ là một phần tổng frame.
- Build sạch lâu hơn và installed size lớn hơn trong kịch bản này; **chưa phải quy luật** cho các target khác.
- Chênh lệch managed memory 2 MB chưa đủ kết luận backend nào tiết kiệm RAM hơn nếu không kiểm tra biến động và OS footprint.
- Nếu người chơi bị GPU-bound ở 25 ms/frame, cải thiện CPU 17% có thể **không giúp đạt 60 FPS**.

Nếu IL2CPP smoke test **Fail**, việc nhanh hơn ở một scene không đủ để chọn phát hành. Phải sửa lỗi chức năng, rebuild và đo lại cùng hành vi.

### 12.3. Mô hình chọn theo mục tiêu sản phẩm

Giả sử game desktop có ưu tiên:

1. **Tính đúng và crash-free** ở các scene/serializer/plugins;
2. **đạt frame budget** trên thiết bị tối thiểu;
3. **đáp ứng kích thước tải/cài đặt**;
4. vòng lặp build đủ nhanh cho nhóm.

Khi cả hai backend hợp lệ, so số liệu theo các ưu tiên. Nếu chỉ IL2CPP đạt mức frame mục tiêu mà chức năng vẫn đúng, lựa chọn có lý do rõ. Nếu cả hai đạt mục tiêu mà Mono giảm đáng kể iteration time, nhóm có thể dùng Mono trong dev rồi **vẫn test IL2CPP thường xuyên** nếu release yêu cầu. Nhưng nếu platform mục tiêu chỉ cho IL2CPP, quyết định “chọn Mono vì build nhanh” **không phải một phương án phát hành hợp lệ**.

## 13. Lỗi thường gặp khi đổi backend

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Không thấy tùy chọn Mono | Target/architecture/version không hỗ trợ. | Kiểm tra Player Settings và Unity platform support; không ép backend khác bằng hack. |
| Editor chạy, IL2CPP build lỗi C++ | Toolchain/native compiler, SDK, plugin architecture, generated-code issues. | Đọc Editor build log và lỗi C++ đầu tiên có ý nghĩa. |
| IL2CPP build xong nhưng `Type.GetType` trả null | Type/metadata chỉ tham chiếu động bị stripping hoặc sai assembly-qualified name. | Kiểm tra tên assembly, linker logs, dùng `link.xml`/Preserve đúng phạm vi. |
| `MissingMethodException` trong player | Method/constructor bị strip hoặc đường generic AOT thiếu. | So stripping level, type/member references, smoke test IL2CPP. |
| Serializer/DI container crash trên IL2CPP | Thư viện dựa vào JIT/dynamic IL/proxy hoặc AOT generic edge. | Dùng phiên bản hỗ trợ AOT, generated code/factory cụ thể, test luồng thật. |
| `Reflection.Emit` không hoạt động | IL2CPP không JIT-compile mã mới ở runtime. | Chuyển sang source generation, precompiled code hoặc thư viện AOT-compatible. |
| Native DLL nạp được trong Editor nhưng không trong player | Sai OS/CPU architecture, plugin import, ABI hoặc native symbols. | So target architecture, P/Invoke, marshalling và plugin binary. |
| Frame p95 không đổi dù C# marker nhanh hơn | GPU/Render Thread hoặc VSync/frame cap đang giới hạn. | Xem total frame + GPU/CPU Timeline trên player. |
| GC vẫn giật ở IL2CPP | Allocations trong hot path/GC vẫn tồn tại. | Profile GC.Alloc, managed heap, giảm string/LINQ/boxing. |
| Size IL2CPP tăng nhiều | Native code, generic specializations, symbols, stripping và ABI. | Phân tích size theo code/assets/symbols, không so thư mục khác phạm vi. |
| Clean build nhanh nhưng incremental rất chậm | Cache hoặc IL2CPP build pipeline khác. | Đo cold/incremental riêng, ghi build cache và compiler. |
| Release có lỗi khác Development | Stripping/optimization/configuration khác, assertion/logging không giống. | Kiểm thử release candidate cùng flags; lưu symbols. |
| Phần mềm bảo mật false-positive khi phân phối | Packaging/signing/reputation hoặc native output. | Kiểm tra signature và quy trình phân phối, không tắt bảo mật bừa. |
| Crash chỉ trên ARM64 | Native ABI, alignment, platform library, AOT hoặc plugin. | Test trên thiết bị ARM64 thật và lấy native symbolicated stack. |
| Người học kết luận từ Editor Play Mode | Editor không phải player IL2CPP. | Build & Run player và xác minh backend bằng log. |
| Thêm `link.xml` xong mọi thứ vẫn lỗi | Preserve không chữa runtime codegen, generic AOT hay plugin sai ABI. | Phân loại AOT vs stripping vs native integration. |
| Build Mono dùng Development, IL2CPP dùng release | Khác flags và instrumentation. | Dựng lại phép A/B cùng configuration. |
| “IL2CPP là anti-cheat” | Native binary không ngăn mọi reverse engineering. | Thiết kế server authority, bảo vệ credentials và validation. |

## 14. Bài tập tự luyện

### Bài 1 — Đọc pipeline

Một lập trình viên nói: “Chọn IL2CPP nghĩa là Unity không biên dịch C# nữa; script sẽ trở thành C++ và mất hoàn toàn managed GC”. Hãy chỉ ra ít nhất **ba điểm sai** và mô tả pipeline chính xác.

### Bài 2 — Công bằng khi benchmark

Nhóm A build Mono **Windows x64, Development Build**, nhóm B build IL2CPP **Android ARM64, release**. Kết quả B có `GAME_UNITY.Backend.CpuWork` thấp hơn. Có thể khẳng định IL2CPP nhanh hơn không? Thiết kế lại phép thử.

### Bài 3 — Reflection và stripping

Một factory dùng `Type.GetType("Game.Save.SaveRecord, Game.Runtime")`. Editor chạy, IL2CPP ở stripping level cao không tìm thấy type. Một đồng đội đề nghị tăng `link.xml` lên preserve toàn bộ assemblies. Bạn nên làm gì trước, và vì sao không cần preserve mọi type?

### Bài 4 — JIT/AOT và thư viện

Một plugin tạo serializer bằng `Reflection.Emit` lúc runtime. Game chạy ở desktop Mono, nhưng cần phát hành iOS. Có thể chỉ bật `Managed Stripping Level = Minimal` rồi kỳ vọng plugin hoạt động không? Đề xuất giải pháp.

### Bài 5 — Tính lợi ích và trade-off

Dữ liệu **giả định** cùng PC: Mono có CPU marker p50 **5,0 ms**, IL2CPP **4,0 ms**; total frame p95 tương ứng **22,0 ms** và **21,5 ms**. IL2CPP build sạch lâu hơn 6 phút. Hãy tính tỷ lệ cải thiện marker và total frame p95; vì sao hai tỷ lệ khác nhau? Khi nào build time trở thành yếu tố đáng cân nhắc?

### Bài 6 — Memory và package size

Một báo cáo ghi Mono Total Allocated 720 MB, IL2CPP 700 MB và kết luận “IL2CPP tiết kiệm 20 MB RAM thiết bị”. Đồng thời bản IL2CPP có installer lớn hơn 25 MB do symbols được đóng gói kèm. Hãy chỉ ra hai lỗi diễn giải và cách sửa protocol đo.

### Gợi ý tự đối chiếu

**Bài 1:** Unity vẫn biên dịch **C# thành managed IL**. IL2CPP chuyển **IL sang C++**, native toolchain build mã máy **trước runtime**. Mô hình managed allocations và GC vẫn tồn tại. IL2CPP thay thời điểm/phương thức biên dịch, không biến mọi code managed thành C++ được quản lý như chương trình native viết tay.

**Bài 2:** Không. Khác OS/CPU architecture, build flags, renderer và thiết bị. Chọn một platform **hỗ trợ cả hai backend cùng architecture**, cùng code/scene/quality/config, chạy trên cùng thiết bị, nhiều lượt. Test Android ARM64 riêng theo backend mà target thực sự hỗ trợ; không lấy Windows Mono so Android IL2CPP để suy tốc độ backend.

**Bài 3:** Kiểm tra **assembly-qualified name**, log linker, constructor/member được reflection gọi và xác minh lỗi do stripping chứ không phải sai tên type. Giữ **đúng các type/member** qua `[Preserve]` hoặc `link.xml`, smoke test IL2CPP release. Preserve toàn bộ assembly có thể tăng binary size/build time và che thiết kế phản xạ thiếu kiểm soát.

**Bài 4:** Không. Stripping và AOT là hai vấn đề. `Reflection.Emit` phụ thuộc khả năng **tạo mã IL/native mới lúc chạy**, điều IL2CPP AOT không hỗ trợ theo cách JIT Mono. Dùng serializer **source-generated**, metadata/precompiled converters hoặc library có chế độ AOT-compatible, test trên iOS player.

**Bài 5:** CPU marker cải thiện \((5,0-4,0)/5,0=20\%\). Total frame p95 cải thiện \((22,0-21,5)/22,0\approx2,27\%\). CPU marker chỉ là một phần của frame; GPU, engine, threading và cap còn lại. Nếu cả hai đạt mục tiêu player, tốc độ iteration/build của nhóm có thể quyết định workflow dev, song vẫn phải đáp ứng backend phát hành.

**Bài 6:** `Total Allocated` là counter thuộc Unity allocator, **không đồng nghĩa OS resident footprint**; cần đối chiếu công cụ OS cùng scene/mốc và peak. Installer size phải đo **cùng chính sách symbols** (gồm hay không gồm ở cả hai), tách app code/assets và debug symbols; không so hai phạm vi khác nhau.

## 15. Checklist trước khi chốt Scripting Backend

- [ ] Đã biết chính xác **Unity version, target platform, architecture, yêu cầu phát hành** và backend nào được hỗ trợ.
- [ ] Không cố ép Mono/JIT vào nền tảng yêu cầu IL2CPP/AOT.
- [ ] Hiểu C# → IL → Mono runtime hoặc IL2CPP/C++/native compile.
- [ ] Không coi IL2CPP là bảo đảm FPS cao hơn, GC biến mất, GPU nhanh hơn hay anti-cheat.
- [ ] Đã chọn và ghi lại **Scripting Backend, API Compatibility, Managed Stripping, IL2CPP code generation, Architecture**.
- [ ] Có build ID/commit/Unity/package versions của mỗi artifact, không nhầm output Mono với IL2CPP.
- [ ] Đã xác minh backend thực tế trong **player build**, không chỉ trong Editor.
- [ ] Nếu A/B, hai bản dùng cùng platform, architecture, code, scene, quality, flags và thiết bị.
- [ ] Đã đo **cold clean build** và **incremental build** theo protocol cache rõ ràng.
- [ ] Đã so installer size, installed size và debug symbols **cùng phạm vi**.
- [ ] Đã đo cold startup đến playable scene, tách runtime init khỏi asset loading.
- [ ] Đã thu CPU marker, total frame p50/p95/p99, GC, memory và GPU khi có.
- [ ] Có ít nhất vài lượt player build và release candidate trên thiết bị đích.
- [ ] Đã test serializer/reflection, DI/native plugins, async, scene load, UI, save/load và network theo project.
- [ ] Đã kiểm tra AOT generic combinations và thư viện sinh mã runtime.
- [ ] `link.xml`/`[Preserve]` chỉ giữ type/member thật cần; không dùng để che mọi lỗi khác.
- [ ] Có symbols/logs/crash reporting phù hợp backend và target.
- [ ] Không thay gameplay workload theo `ENABLE_IL2CPP` trong phép benchmark rồi gọi đó là speedup backend.
- [ ] Mọi khác biệt bắt buộc giữa target đã được **ghi rõ**, không ép so chéo nền tảng.
- [ ] Quyết định chốt đã cân nhắc **ràng buộc target, tính đúng, frame budget, build time và kích thước phân phối**.

**Kết luận:** **Mono và IL2CPP không phải hai mức chất lượng cố định “chậm” và “nhanh”**. Mono cung cấp một vòng lặp managed runtime/JIT hữu ích trên nền tảng cho phép; IL2CPP chuyển managed IL sang native code bằng AOT và là lựa chọn cần thiết ở nhiều target. Với GAME_UNITY, quyết định đúng bắt đầu từ **ràng buộc nền tảng**, tiếp theo là **kiểm tra compatibility/AOT/stripping**, sau đó mới đến **đo build time, startup, frame, memory và package size của player thật**. Cùng workload, cùng thiết bị, nhiều lượt đo và một checklist smoke test đầy đủ sẽ cho phép bạn chọn backend có căn cứ thay vì tin vào một lời khẳng định tổng quát.
