# Mô hình Editor, runtime và bản dựng trên nền tảng đích

Trong Unity, trò chơi được **biên soạn trong Editor**, **thực thi bởi runtime** và **phân phối dưới dạng bản dựng (build/Player)** cho một nền tảng cụ thể. Ba khái niệm này liên hệ chặt chẽ nhưng không đồng nhất. Một scene chạy đúng trong cửa sổ **Game** của Editor chưa đủ chứng minh trò chơi sẽ hoạt động, hiển thị và đạt hiệu năng tương tự trên điện thoại, máy tính hay trình duyệt.

Sau bài này, bạn có thể:

- Phân biệt Unity Editor, runtime đang chạy trong Play Mode và Player đã được build.
- Giải thích cách scene, GameObject, prefab, component C#, tài nguyên và thiết lập dự án đi từ môi trường phát triển tới thiết bị đích.
- Thực hiện quy trình build cơ bản, nhận biết phần phụ thuộc nền tảng và kiểm tra một bản dựng thực tế.
- Khoanh vùng những lỗi chỉ xuất hiện sau khi rời Editor.

## 1. Ba lớp trong vòng đời ứng dụng Unity

| Khái niệm | Vai trò | Nơi hoạt động | Kết quả quan sát được |
| --- | --- | --- | --- |
| **Unity Editor** | Công cụ tạo và chỉnh sửa scene, prefab, tài nguyên, mã C# và cấu hình dự án; nhập tài nguyên và khởi động quá trình build. | Máy phát triển có cài Unity Editor. | Scene view, Hierarchy, Inspector, Project, Console, Profiler, Build Profiles. |
| **Unity runtime** | Thành phần thực thi logic trò chơi: quản lý scene và GameObject, gọi vòng đời MonoBehaviour, cập nhật hình ảnh, vật lý, âm thanh, hoạt ảnh… | Chạy **bên trong Editor khi bật Play Mode** hoặc **bên trong Player đã build**. | Game được cập nhật theo thời gian, xử lý va chạm và hiển thị khung hình. |
| **Player / bản dựng** | Ứng dụng hoặc gói triển khai chứa những thành phần cần để chạy trò chơi trên nền tảng đã chọn. | Windows, macOS, Linux, Android, iOS, Web hoặc nền tảng Unity hỗ trợ tương ứng. | Tệp thực thi, gói cài đặt, dự án nền tảng hoặc bộ tệp phục vụ triển khai. |

**Editor là công cụ phát triển; runtime là cơ chế thực thi; Player là sản phẩm được đóng gói để chạy.** Khi nhấn nút **Play**, Unity cho phép thử gameplay ngay trong Editor. Khi **Build**, Unity tạo đầu ra dành riêng cho nền tảng đã chọn để có thể thử hoặc phân phối bên ngoài Editor.

Ví dụ, một trò chơi điều khiển nhân vật bằng bàn phím có thể nhận phím và vẽ hình bình thường trong Play Mode trên PC. Bản Android của cùng dự án vẫn có runtime, scene và logic trò chơi, nhưng cần xử lý thao tác chạm, định dạng đồ họa và giới hạn tài nguyên phù hợp với điện thoại.

## 2. Editor quản lý những gì?

Trong một dự án Unity, các thành phần thường gặp gồm:

- **Scene:** lưu cấu trúc thế giới hoặc màn chơi, gồm các GameObject, component và quan hệ giữa chúng. Scene đang mở trong Editor là nơi bạn bố trí và kiểm thử nội dung.
- **GameObject và component:** GameObject là đối tượng chứa các component như `Transform`, `Camera`, `Light`, `Rigidbody`, `Collider`, `AudioSource` hoặc script `MonoBehaviour`. Hành vi xuất hiện khi các component tương tác ở runtime.
- **Prefab:** mẫu GameObject có thể tái sử dụng và tạo thành nhiều instance. Prefab giúp chia sẻ cấu trúc, thiết lập và hành vi giữa các scene.
- **Script C#:** mã điều khiển hành vi. Unity biên dịch mã thành các assembly phù hợp; các lớp kế thừa `MonoBehaviour` có thể được gắn làm component.
- **Asset:** hình ảnh, mô hình 3D, âm thanh, animation, material, shader, font và dữ liệu phục vụ trò chơi.
- **Project Settings / Player Settings / Build Profiles:** quyết định những thiết lập áp dụng cho dự án và bản dựng, chẳng hạn scene được đưa vào, nền tảng đích, chất lượng hiển thị, định hướng màn hình, kiến trúc hay scripting backend được hỗ trợ.

Khi thêm một tệp nguồn như `hero.png` hoặc `level.fbx`, Unity dùng bộ **importer** để tạo dữ liệu có thể sử dụng. Tệp `.meta` lưu thông tin định danh GUID và thiết lập import, giúp scene hoặc prefab tham chiếu tới asset ổn định hơn khi đổi tên hoặc chuyển vị trí trong dự án. Thư mục `Library` chủ yếu chứa dữ liệu đã import và cache trên máy phát triển; không nên hiểu đó là thư mục phải sao chép nguyên vẹn vào bản phát hành.

Các cửa sổ phục vụ mục đích khác nhau:

| Cửa sổ Editor | Câu hỏi được trả lời |
| --- | --- |
| **Scene** | Đối tượng được bố trí ở đâu, xoay và căn chỉnh thế nào? |
| **Game** | Camera của trò chơi đang cho người chơi thấy gì? |
| **Hierarchy** | GameObject nào nằm trong scene và quan hệ cha – con ra sao? |
| **Inspector** | Component và thuộc tính của đối tượng đang có giá trị gì? |
| **Project** | Asset, script, prefab và scene nằm ở đâu trong dự án? |
| **Console** | Mã hoặc hệ thống đang ghi log, cảnh báo hay lỗi gì? |

### Lưu ý về Play Mode

Khi bật Play Mode, runtime thực thi scene và bạn có thể quan sát các giá trị thay đổi theo thời gian trong Inspector. **Phần lớn các thay đổi lên instance của scene trong lúc Play sẽ trở về trạng thái trước khi Play khi thoát chế độ này.** Vì vậy, đừng dựa vào việc kéo một đối tượng hoặc chỉnh thông số trong lúc trò chơi chạy để thay thế thao tác lưu scene ở chế độ chỉnh sửa. Một số loại asset được chỉnh trực tiếp có quy tắc lưu riêng; cần xác nhận từng trường hợp.

## 3. Runtime thực thi scene như thế nào?

Khi scene được tải, runtime tạo hoặc khôi phục những GameObject và component tương ứng với dữ liệu đã lưu. Unity quản lý các hệ thống như rendering, physics, audio và animation, đồng thời gọi các phương thức vòng đời trên `MonoBehaviour` vào những thời điểm phù hợp.

Các callback thường gặp:

| Callback | Dùng khi nào? | Cách dùng điển hình |
| --- | --- | --- |
| `Awake()` | Khi instance script được nạp/khởi tạo theo vòng đời Unity. | Lấy tham chiếu, khởi tạo dữ liệu nội bộ. |
| `OnEnable()` | Khi component được bật và hoạt động. | Đăng ký sự kiện hoặc bắt đầu lắng nghe. |
| `Start()` | Trước lần cập nhật frame đầu tiên khi script đã bật. | Thiết lập việc cần thực hiện sau giai đoạn khởi tạo. |
| `FixedUpdate()` | Theo nhịp thời gian cố định của hệ thống vật lý. | Xử lý logic liên quan đến `Rigidbody` và lực. |
| `Update()` | Theo từng frame cập nhật của trò chơi. | Đọc điều khiển, cập nhật logic thường xuyên. |
| `LateUpdate()` | Sau `Update()` trong frame. | Điều chỉnh camera theo nhân vật đã di chuyển. |
| `OnDisable()` / `OnDestroy()` | Khi component bị tắt hoặc đối tượng bị hủy theo vòng đời. | Hủy đăng ký sự kiện, giải phóng tham chiếu/tài nguyên phù hợp. |

**Không giả định rằng `Awake()`, `Start()` hoặc `Update()` của hai GameObject khác nhau luôn chạy theo thứ tự bạn nhìn thấy trong Hierarchy.** Nếu một hệ thống cần phụ thuộc hệ thống khác, hãy thiết kế điểm khởi tạo, liên kết tham chiếu hoặc thứ tự thực thi rõ ràng.

### Ví dụ: một GameObject quay ở runtime

Tạo một script tên `Spinner.cs`:

```csharp
using UnityEngine;

public class Spinner : MonoBehaviour
{
    [SerializeField, Min(0f)]
    private float degreesPerSecond = 90f;

    private void Update()
    {
        float angle = degreesPerSecond * Time.deltaTime;
        transform.Rotate(Vector3.up, angle, Space.Self);
    }
}
```

Gắn `Spinner` lên một Cube trong scene và nhấn **Play**. Mỗi lần runtime gọi `Update()`, script xoay Cube quanh trục Y cục bộ. `Time.deltaTime` biểu diễn thời gian đã trôi qua giữa các frame cập nhật, nên tốc độ quay theo giây ít phụ thuộc vào số frame hơn cách cộng một góc cố định mỗi frame. Thuộc tính `degreesPerSecond` xuất hiện trong Inspector nhờ `[SerializeField]` dù trường được khai báo `private`.

Chính script này có thể chạy trong Player nếu scene chứa Cube được đưa vào build và script không sử dụng API chỉ có trong Editor. Với đối tượng điều khiển bằng vật lý, cần cân nhắc `Rigidbody` và `FixedUpdate()` thay cho việc tự thay đổi `Transform` trong `Update()`.

## 4. Từ dự án sang Player: đường đi của một bản build

```mermaid
flowchart TD
    A["Dự án: scene, prefab, C#, asset, settings"] --> B["Editor: import asset và biên dịch mã"]
    B --> C["Play Mode: runtime bên trong Editor"]
    B --> D["Build Profile: scene + nền tảng + cấu hình"]
    D --> E["Build pipeline: xử lý asset, code và đóng gói"]
    E --> F["Player hoặc gói triển khai cho nền tảng đích"]
    F --> G["Chạy, quan sát log và đo hiệu năng trên thiết bị"]
```

Quy trình có thể được hiểu qua năm bước:

1. **Chuẩn bị nội dung:** lưu scene, tạo GameObject/prefab, gắn component, import tài nguyên và viết các script cần thiết.
2. **Chọn nội dung cần đóng gói:** thêm các scene cần thiết vào danh sách scene của build; kiểm tra phụ thuộc asset và cách nạp nội dung bổ sung. Không phải mọi tệp trong thư mục `Assets` đều tự động trở thành một phần của Player.
3. **Chọn nền tảng và cấu hình:** chọn target như desktop hay Android; đặt tên ứng dụng, kiến trúc, cấu hình đồ họa, scripting backend và các lựa chọn phù hợp với target. Những lựa chọn cụ thể thay đổi theo phiên bản Unity và nền tảng.
4. **Thực hiện build:** Unity xử lý tài nguyên cho target, biên dịch/biến đổi mã theo backend và tạo tập tin triển khai cùng dữ liệu runtime cần thiết. Tùy cấu hình, các tài nguyên như Addressables/AssetBundles có quy trình build và phân phối riêng.
5. **Chạy thử trên môi trường đích:** mở Player hoặc cài gói ứng dụng, kiểm tra thao tác, giao diện, log, tiêu thụ bộ nhớ, FPS và khả năng tải scene/tài nguyên.

Trong **Unity 6**, giao diện thường dùng là **File → Build Profiles** để tạo/chọn cấu hình và quản lý build theo nền tảng. Ở các phiên bản Unity cũ, bạn thường làm việc trong **File → Build Settings**. Tên mục điều khiển có thể khác, nhưng các câu hỏi cần trả lời vẫn là: *build scene nào, cho nền tảng nào, với thiết lập nào và đầu ra nằm ở đâu?*

### Scene được chọn và scene được tải

Nếu bạn tạo `MainMenu` và `Level01` nhưng chỉ đưa `MainMenu` vào danh sách scene của build, việc chuyển sang `Level01` bằng tên hoặc chỉ số scene có thể thất bại trong Player. Hãy kiểm tra danh sách scene được đưa vào build và cách sử dụng `SceneManager.LoadScene()`; scene cần được cung cấp qua cơ chế phù hợp với cấu hình dự án (ví dụ scene trong build hoặc nội dung tải riêng). Editor có khả năng mở các scene nằm trong dự án, nhưng không có nghĩa Player được đóng gói sẽ có sẵn toàn bộ các scene đó.

### Mã C# có vào Player như thế nào?

Các script runtime được biên dịch thành assembly C#. Tùy nền tảng và thiết lập, Unity có thể sử dụng backend **Mono** hoặc **IL2CPP**; IL2CPP chuyển mã trung gian .NET thành C++ để tiếp tục tạo mã máy trước khi chạy. Nền tảng đích có thể yêu cầu một backend nhất định. Người phát triển không nên coi cách mã chạy bên trong Editor luôn giống hệt đường biên dịch của Player.

API trong namespace `UnityEditor` dùng để mở rộng hoặc điều khiển Editor, vì vậy không được tham chiếu trực tiếp từ mã runtime đưa vào Player. Có thể tách mã công cụ vào assembly/thư mục chỉ dành cho Editor, hoặc bảo vệ phần sử dụng API Editor bằng chỉ thị biên dịch như `#if UNITY_EDITOR`.

Ví dụ sau giúp xác định mã đang chạy ở môi trường nào:

```csharp
using UnityEngine;

public class RuntimeContext : MonoBehaviour
{
    private void Start()
    {
        Debug.Log($"Platform: {Application.platform}");
        Debug.Log($"Running in Editor: {Application.isEditor}");

#if UNITY_EDITOR
        Debug.Log("Đoạn mã chỉ được biên dịch khi chạy trong Editor.");
#endif
    }
}
```

Trong Play Mode, `Application.isEditor` có giá trị `true`; trong Player, giá trị này là `false`. Khối `#if UNITY_EDITOR` chỉ xuất hiện ở bản biên dịch dành cho Editor. Để chẩn đoán Player, phải xem log do **chính Player** ghi ra, không chỉ Console của phiên Play Mode trước đó.

## 5. Nền tảng đích quyết định đầu ra và giới hạn gì?

| Nền tảng đích | Đầu ra điển hình | Điểm cần quan tâm |
| --- | --- | --- |
| **Windows** | Chương trình `.exe` và các tệp/thư mục dữ liệu đi kèm. | Kiến trúc CPU, đồ họa, driver, đường dẫn và tệp đi kèm; không chỉ sao chép riêng `.exe`. |
| **macOS** | Gói ứng dụng `.app`. | Kiến trúc máy, ký ứng dụng, quyền hệ điều hành và cách phân phối. |
| **Linux** | Tệp chạy và dữ liệu Player. | Kiến trúc, thư viện hệ thống, quyền thực thi và phân biệt chữ hoa/chữ thường của đường dẫn. |
| **Android** | Gói `.apk` hoặc Android App Bundle `.aab` theo phương thức build/phát hành. | CPU/ABI, thiết bị cảm ứng, GPU, quyền truy cập, bộ nhớ, SDK và yêu cầu cửa hàng ứng dụng. |
| **iOS** | Thường là dự án Xcode để tiếp tục build, ký và triển khai ứng dụng. | Thiết bị Apple, chứng chỉ, quyền hệ thống và quy trình phân phối. |
| **Web** | Bộ tệp triển khai web như HTML/JavaScript/WebAssembly và dữ liệu. | Trình duyệt, giới hạn bộ nhớ, chính sách bảo mật, tải tài nguyên và khả năng tương thích. |

Đầu ra cụ thể còn tùy phiên bản Unity, module nền tảng đã cài và tùy chọn build. **Chọn đúng target không chỉ đổi đuôi tệp**: Unity phải chọn hoặc chuyển đổi dữ liệu, mã và thành phần runtime phù hợp với target đó.

Những khác biệt cần kiểm tra trước khi coi một tính năng đã hoàn thành:

- **Đồ họa:** GPU, graphics API, shader, chất lượng ánh sáng, texture compression, độ phân giải và tỉ lệ màn hình có thể khác. Một hiệu ứng nhìn đúng ở Editor có thể không được hỗ trợ hoặc quá nặng trên điện thoại.
- **Nhập liệu:** bàn phím/chuột, gamepad và cảm ứng cần đường xử lý và giao diện tương ứng. Mã phụ thuộc vào một thiết bị nhập liệu có thể không dùng được trên target khác.
- **Đường dẫn và quyền truy cập:** thư mục được ghi, quyền lưu trữ, phân biệt chữ hoa/chữ thường và giới hạn sandbox khác nhau. Dùng các đường dẫn do Unity cung cấp, như `Application.persistentDataPath` cho dữ liệu cần lưu giữa các lần chạy, thay vì mặc định ghi vào thư mục dự án.
- **Hiệu năng và bộ nhớ:** tốc độ CPU/GPU, mức RAM, quản lý nhiệt và FPS thực tế khác máy phát triển. Kiểm tra trên thiết bị đích, đặc biệt với vật lý, animation, âm thanh, tải scene và texture lớn.
- **Mã và plugin:** plugin native phải đúng kiến trúc; mã phụ thuộc reflection/dynamic loading có thể cần kiểm tra kỹ khi dùng IL2CPP hoặc managed code stripping. API dành riêng cho Editor không khả dụng trong Player.
- **Vòng đời ứng dụng:** mobile có thể bị pause, resume hoặc mất focus; việc lưu trạng thái, âm thanh và kết nối cần xử lý phù hợp thay vì chỉ kiểm thử nút Play/Stop trong Editor.

## 6. Play Mode, Development Build và Release Build khác nhau ra sao?

| Cách chạy | Thích hợp để làm gì? | Giới hạn cần nhớ |
| --- | --- | --- |
| **Play Mode trong Editor** | Kiểm thử lặp nhanh: bố cục, prefab, script, va chạm, animation, logic. | Có thêm môi trường Editor; dữ liệu, cấu hình và hiệu năng có thể khác Player. |
| **Development Build trên target** | Ghi log và chẩn đoán lỗi trên thiết bị, kết nối Profiler, bật tùy chọn debug phù hợp. | Các tính năng đo đạc/debug có thể làm thay đổi hiệu năng và kích thước bản dựng. |
| **Build phát hành trên target** | Xác minh hành vi và hiệu năng gần với sản phẩm giao cho người dùng. | Khả năng quan sát/debug thường hạn chế hơn; cần có kịch bản kiểm thử và cơ chế thu thập lỗi phù hợp. |

Ví dụ: Play Mode báo 120 FPS trên PC không có nghĩa điện thoại sẽ đạt 120 FPS. Kể cả Development Build chạy trên điện thoại cũng có thể tiêu tốn thêm tài nguyên để thu log và kết nối Profiler. Khi đánh giá mức hiệu năng cuối cùng, cần dùng bản build và thiết lập đại diện cho phiên bản phát hành trên thiết bị thực tế.

Một trường hợp dễ nhầm khác là **Enter Play Mode Options**: nếu dự án cấu hình bỏ qua một số bước reload scene/domain để Play nhanh hơn, trạng thái `static` và đường khởi tạo khi Play có thể khác cấu hình mặc định. Hãy kiểm tra lại vòng đời khởi tạo và trực tiếp chạy Player khi phát hiện lỗi trạng thái khó tái hiện.

## 7. Thực hành: từ Cube trong Editor tới ứng dụng desktop

Mục tiêu: tạo một Cube quay liên tục, chạy được trong Play Mode và trong một Player desktop được khởi động riêng khỏi Unity Editor.

**Điều kiện chuẩn bị:** một dự án Unity 3D mở được trong Editor, script C# biên dịch thành công và module hỗ trợ build desktop cho hệ điều hành hoặc target mà bạn muốn dùng đã được cài đặt.

1. **Tạo scene:** mở một scene 3D có Camera nhìn thấy vị trí gốc, thêm Cube ở gần `(0, 0, 0)` và lưu scene với tên `Main`. Nếu cần, điều chỉnh Camera để Cube nằm trọn trong khung hình.
2. **Gắn hành vi:** tạo `Spinner.cs` đúng như ví dụ mục 3, gắn lên Cube, đặt `Degrees Per Second = 90` trong Inspector.
3. **Kiểm tra runtime trong Editor:** nhấn Play, quan sát Cube quay; tạm dừng/thoát Play để xác nhận không còn chuyển động khi runtime dừng. Quan sát xem Console có lỗi biên dịch hoặc exception nào không.
4. **Chuẩn bị build:** vào **File → Build Profiles** (hoặc **Build Settings** ở phiên bản cũ), chọn một target desktop phù hợp, thêm `Main` vào danh sách scene của build và đặt scene này làm scene khởi đầu. Kiểm tra Player Settings cơ bản và lựa chọn target architecture.
5. **Tạo và chạy Player:** chọn **Build and Run** hoặc Build rồi mở đầu ra trên hệ thống đích. Với Windows, giữ `.exe` cùng các tệp dữ liệu đi kèm do Unity tạo; đừng di chuyển riêng tệp thực thi. Không cần mở Editor để quan sát Cube quay trong Player.
6. **Đối chiếu:** thử đổi `Degrees Per Second` trong Edit Mode thành `180`, lưu scene và build lại. Bản Player mới phải quay nhanh hơn; bản build cũ không tự nhận thay đổi từ dự án sau khi đã được đóng gói.

**Tiêu chí hoàn thành:** Player khởi chạy được ngoài Editor; Cube xuất hiện và quay liên tục; không có lỗi runtime nghiêm trọng; bạn chỉ ra được scene, component, script và thiết lập nền tảng nào đã tạo nên bản build. Nếu muốn mở rộng sang Android, cần thêm module Android phù hợp, triển khai lên thiết bị và điều chỉnh các yếu tố hiển thị/tương tác cho cảm ứng.

### Nếu Player không chạy đúng như Play Mode

| Biểu hiện | Nguyên nhân cần kiểm tra trước | Cách xác minh |
| --- | --- | --- |
| Player mở nhưng không thấy Cube hoặc scene mong muốn. | Scene chưa được thêm vào build, camera không nhìn đúng vùng hoặc scene khởi đầu khác. | Kiểm tra danh sách scene, Camera và cảnh đang được tải trong Player. |
| Build báo lỗi liên quan `UnityEditor`. | Script dùng API Editor trong phần mã được biên dịch vào Player. | Tách code Editor khỏi code runtime hoặc giới hạn phần chỉ dành cho Editor bằng điều kiện biên dịch. |
| Game vào scene mới trong Editor nhưng lỗi ở Player. | Scene/tài nguyên không được đóng gói hoặc cơ chế nạp chưa được thiết lập đúng. | Kiểm tra scene list, tên scene và phụ thuộc tài nguyên; xem log Player. |
| Hình ảnh khác giữa máy phát triển và điện thoại. | Chênh lệch graphics API, shader, chất lượng, texture format, độ phân giải. | Test đúng target và thiết bị, so sánh cấu hình import/quality cùng log đồ họa. |
| Chạy chậm hoặc giật trên thiết bị. | Quá tải CPU/GPU, cấp phát bộ nhớ, tài nguyên lớn hoặc chi phí vật lý/rendering. | Dùng Profiler trên thiết bị, tái hiện bằng dữ liệu và cấu hình đại diện cho phát hành. |
| Dữ liệu lưu được khi thử trong Editor nhưng mất trên Player. | Ghi vào đường dẫn không có quyền, phụ thuộc thư mục làm việc hoặc lỗi tuần tự hóa. | Kiểm tra đường dẫn thực tế, quyền truy cập, `persistentDataPath` và log khi đọc/ghi. |

## 8. Nguyên tắc thiết kế để sớm phát hiện lỗi nền tảng

- **Tách code chạy game khỏi code hỗ trợ Editor.** Script runtime không được cần `UnityEditor`; code công cụ dùng assembly hoặc thư mục dành cho Editor.
- **Chủ động quản lý scene và tài nguyên.** Lưu đúng scene, prefab; kiểm tra asset references và cách tải nội dung được đóng gói hoặc phân phối riêng. Không dựa vào việc Editor tìm thấy một asset trong Project để suy ra Player cũng sẽ tìm thấy.
- **Chọn thiết lập phù hợp từng target.** Xem lại input, đồ họa, texture, scripting backend, quyền truy cập, kiến trúc và chế độ build.
- **Kiểm chứng theo nhiều cấp.** Play Mode để sửa nhanh logic, Development Build trên thiết bị để chẩn đoán, build đại diện cho phát hành để đánh giá trải nghiệm và hiệu năng.
- **Ghi lại điều kiện tái hiện.** Khi báo lỗi, cần có nền tảng, thiết bị, phiên bản build, scene, bước thao tác, log và thông số hiệu năng; thông tin này giúp phân biệt lỗi nội dung, code hay khác biệt môi trường.

## 9. Tự kiểm tra kiến thức

Hãy tự trả lời trước khi mở phần đối chiếu:

1. Nhấn Play trong Unity Editor có tạo ra một ứng dụng Android/Windows để phát hành chưa? Vì sao?
2. Tại sao một scene có thể mở được trong Editor nhưng `SceneManager.LoadScene()` thất bại trên Player?
3. Một script dùng `UnityEditor` để thay đổi đối tượng khi thiết kế có nên nằm trong assembly runtime không?
4. Khi một hiệu ứng đồ họa chạy tốt trên PC nhưng giật ở điện thoại, nên lấy số đo hiệu năng từ đâu?
5. Sau khi sửa một prefab hoặc thay đổi `Spinner.degreesPerSecond` trong scene, Player đã build từ hôm trước có tự cập nhật không?

**Đáp án tự đối chiếu:**

1. **Chưa.** Play Mode sử dụng runtime bên trong Editor; cần thực hiện quy trình build cho target để tạo đầu ra triển khai.
2. Scene có thể chưa nằm trong nội dung Player hoặc cơ chế tải scene ngoài build chưa được cấu hình đúng; khả năng duyệt scene của Editor không đảm bảo scene hiện diện trong Player.
3. **Không.** Đặt mã công cụ trong phần chỉ dành cho Editor hoặc dùng điều kiện biên dịch để không đưa phần đó vào Player.
4. Đo trên **Player chạy ở thiết bị đích**, dùng Profiler, log và cấu hình build phù hợp; số FPS của Editor trên PC không đại diện cho điện thoại.
5. **Không.** Player đã đóng gói chứa phiên bản nội dung tại thời điểm build (trừ nội dung được ứng dụng chủ động cập nhật/tải riêng); cần tạo build mới để đưa thay đổi scene/prefab đã lưu vào Player thông thường.

Khi phát triển trò chơi bằng Unity, hãy luôn nhìn một tính năng qua đủ ba môi trường: **tạo và cấu hình trong Editor → quan sát hành vi ở runtime → xác nhận bản dựng thực chạy trên nền tảng đích**. Cách kiểm chứng này đặc biệt quan trọng khi dự án dùng nhiều scene/prefab, thành phần vật lý, đồ họa, âm thanh, tài nguyên tải động và những thiết bị có giới hạn hiệu năng khác nhau.
