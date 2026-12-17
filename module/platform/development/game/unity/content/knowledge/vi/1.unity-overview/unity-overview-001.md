# Vai trò của Unity trong phát triển trò chơi 2D, 3D và ứng dụng tương tác

> **Chương:** Tổng quan Unity  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity. Tổ chức scene, GameObject và prefab, lập trình hành vi với C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của Unity như một **game engine** và môi trường xây dựng ứng dụng tương tác thời gian thực, phân biệt Unity Editor với ứng dụng đã build.
2. Mô tả cách **Scene, GameObject, Component, Prefab, Asset và script C#** phối hợp tạo ra một sản phẩm Unity.
3. Nhận biết các công cụ và hệ thống khác nhau khi phát triển trò chơi **2D**, **3D** hoặc ứng dụng tương tác ngoài lĩnh vực trò chơi.
4. Phác thảo quy trình từ ý tưởng, tạo mẫu, phát triển, kiểm thử đến phát hành và đo hiệu năng trên thiết bị đích.
5. Lựa chọn hướng tiếp cận phù hợp cho một nhu cầu cụ thể, đồng thời chỉ ra các giới hạn cần kiểm chứng.

## 1. Unity đóng vai trò gì trong một sản phẩm số?

**Unity** là một nền tảng phát triển nội dung tương tác thời gian thực, nổi bật trong sản xuất trò chơi 2D và 3D. Thay vì tự xây dựng từ đầu vòng lặp chương trình, hệ thống hiển thị, phát âm thanh, xử lý va chạm, quản lý tài nguyên và công cụ biên tập, nhóm phát triển sử dụng các khả năng sẵn có của engine rồi bổ sung nội dung và quy tắc riêng của sản phẩm.

Một ứng dụng tương tác cơ bản thực hiện vòng lặp: nhận thao tác của người dùng → cập nhật trạng thái và luật chơi → xử lý những hệ thống cần thiết như vật lý/hoạt ảnh → vẽ khung hình, phát âm thanh và phản hồi. Unity cung cấp các thành phần cho vòng lặp này; người phát triển quyết định **điều gì xảy ra**, **khi nào**, và **người dùng nhìn thấy hoặc cảm nhận ra sao**.

```mermaid
flowchart LR
    A[Người dùng: chạm, phím, tay cầm] --> B[Input]
    B --> C[Luật chơi và tương tác C#]
    C --> D[Trạng thái thế giới, vật lý, hoạt ảnh]
    D --> E[Hình ảnh, UI, âm thanh]
    E --> F[Màn hình và loa]
    F --> A
```

Ba lớp công việc thường được phân biệt:

| Lớp | Vai trò | Ví dụ |
| --- | --- | --- |
| **Unity Editor** | Tạo và chỉnh sửa scene, đặt đối tượng, cấu hình component, xem thử trong Play Mode, quản lý asset. | Kéo một prefab nhân vật vào scene, chỉnh tốc độ trong Inspector. |
| **Unity Engine / Player runtime** | Chạy logic, kết xuất hình ảnh, âm thanh, vật lý, nhận input khi ứng dụng hoạt động. | Nhân vật nhận lệnh di chuyển và va vào tường trên điện thoại. |
| **Build và hệ sinh thái tích hợp** | Đóng gói cho nền tảng đích; kết nối gói mở rộng, SDK và dịch vụ cần thiết. | Tạo bản thử nghiệm cho PC hoặc Android, tích hợp lưu tiến trình. |

**Lưu ý:** Nút **Play** trong Editor giúp thử nhanh, nhưng không thay thế việc build và kiểm thử trên thiết bị thật. Hiệu năng, định dạng đầu vào, quyền truy cập phần cứng và cách hiển thị có thể khác.

## 2. Các khối xây dựng dùng chung cho 2D, 3D và ứng dụng tương tác

Unity sử dụng mô hình **GameObject + Component** để tổ chức phần lớn đối tượng trong một scene. GameObject là thực thể chứa các component; component xác định dữ liệu và khả năng của thực thể. Mọi GameObject đều có `Transform` để biểu diễn vị trí, góc quay và tỷ lệ trong không gian (đối tượng UI có thể dùng `RectTransform`).

| Khái niệm | Cần hiểu | Ví dụ thực tế |
| --- | --- | --- |
| **Project** | Tập hợp scene, mã nguồn, asset, thiết lập dự án và các gói phụ thuộc. | Dự án trò chơi đi cảnh gồm nhiều màn. |
| **Scene** | Một tập đối tượng và thiết lập tạo nên màn chơi, menu hoặc không gian tương tác. | `MainMenu`, `Level01`, `Showroom`. |
| **GameObject** | Thực thể trong scene, có thể chứa nhiều component và có quan hệ cha–con. | Người chơi, camera, nguồn sáng, nút bấm. |
| **Component** | Đơn vị bổ sung khả năng hoặc dữ liệu cho GameObject. | `SpriteRenderer`, `MeshRenderer`, `AudioSource`, `Collider2D`. |
| **Prefab** | Mẫu GameObject và hệ phân cấp/component của nó, tái sử dụng để tạo nhiều instance. | Một loại kẻ địch xuất hiện ở nhiều vị trí. |
| **Asset** | Tài nguyên đầu vào của dự án, thường được import để sử dụng. | Ảnh, mô hình 3D, âm thanh, font, animation clip, material. |
| **C# / MonoBehaviour** | Viết hành vi và phản ứng sự kiện, gắn script như một component. | Điều khiển nhân vật, tính điểm, điều khiển cửa tự động. |

Ví dụ với một **chiếc rương**: hình ảnh hoặc mô hình rương là *asset*; GameObject trong scene mang component hiển thị, vùng va chạm và script mở rương; *prefab* lưu cấu hình ấy để tái sử dụng ở nhiều màn chơi. Khi người chơi bấm tương tác, script đổi trạng thái rương, phát animation hoặc âm thanh và cập nhật vật phẩm. Asset, prefab và GameObject vì vậy có vai trò khác nhau dù cùng góp phần tạo một đối tượng mà người dùng nhìn thấy.

Một scene thường có **Camera** để xác định góc nhìn, **hệ thống giao diện** để hiển thị thông tin, các đối tượng tương tác và nơi điều phối logic. Unity cho phép lập trình phần lớn hành vi bằng C#, nhưng nội dung không chỉ nằm trong mã: tham số của component và quan hệ giữa các GameObject cũng quyết định kết quả chạy.

## 3. Vai trò của Unity trong trò chơi 2D

Trò chơi 2D thường biểu diễn gameplay trên một mặt phẳng, phổ biến là **X–Y**, với camera nhìn theo trục Z. Unity cung cấp hệ thống chuyên biệt cho cách biểu diễn này:

- **Sprite và `SpriteRenderer`:** hiển thị nhân vật, vật phẩm, phông nền; có thể dùng sprite sheet và animation để tạo chuyển động.
- **Tilemap:** thiết kế bản đồ từ những ô lặp lại, phù hợp game đi cảnh, giải đố hoặc chiến thuật dạng lưới.
- **Camera Orthographic:** không làm đối tượng ở xa trông nhỏ hơn do phối cảnh, thường thuận tiện cho trò chơi 2D.
- **Sorting Layer, Order in Layer:** điều khiển thứ tự vẽ của sprite để tránh hiện tượng nhân vật bị nền che sai.
- **Vật lý 2D:** `Rigidbody2D`, `Collider2D`, `PhysicsMaterial2D` cùng các callback như `OnCollisionEnter2D` và `OnTriggerEnter2D`.
- **Âm thanh, UI, animation và input:** tạo phản hồi khi nhảy, ghi điểm, hoàn thành màn hoặc nhấn nút trên thiết bị cảm ứng.

### Ví dụ: game nhặt vật phẩm 2D

Một nguyên mẫu đơn giản có thể chứa scene `Level01`, GameObject `Player` (sprite, `Rigidbody2D`, `Collider2D`), các prefab `Coin` (sprite, `Collider2D` đặt **Is Trigger**) và giao diện hiển thị điểm. Khi người chơi đi vào vùng của đồng xu, script xử lý sự kiện trigger, tăng điểm và hủy instance đồng xu. Để callback trigger 2D hoạt động, các đối tượng phải có cấu hình Collider2D phù hợp và ít nhất một bên thuộc cặp tương tác phải có `Rigidbody2D`; việc lọc theo layer và thiết lập ma trận tương tác cũng ảnh hưởng đến kết quả.

Ví dụ về phần nhận sự kiện trong script gắn vào prefab đồng xu:

```csharp
using UnityEngine;

public class CoinPickup2D : MonoBehaviour
{
    private void OnTriggerEnter2D(Collider2D other)
    {
        if (!other.CompareTag("Player")) return;

        // Trong dự án thực tế, gọi bộ quản lý điểm trước khi hủy vật phẩm.
        Destroy(gameObject);
    }
}
```

Để thử mã: gắn script vào prefab `Coin`, bật **Is Trigger** trên `Collider2D` của đồng xu, cấu hình `Rigidbody2D` và `Collider2D` cho người chơi, rồi gán tag `Player` cho đúng GameObject. Khi người chơi chạm đồng xu, đồng xu biến mất. Đoạn mã cố ý chỉ minh họa **sự kiện tương tác 2D**; hệ thống tính điểm được xây dựng riêng khi phát triển tính năng đầy đủ.

Một thiết kế 2D không có nghĩa Unity chỉ xử lý hai chiều ở mọi cấp: dự án có thể dùng hiệu ứng hạt, ánh sáng, mô hình 3D hoặc UI nhiều lớp. Điều quyết định là **cách tổ chức gameplay và biểu diễn hình ảnh**.

## 4. Vai trò của Unity trong trò chơi 3D

Với trò chơi 3D, Unity tổ chức thế giới trong ba trục **X–Y–Z**, kết hợp mô hình, góc nhìn, ánh sáng và vật lý để tạo cảm giác không gian. Những hệ thống thường gặp gồm:

- **Mesh, `MeshRenderer`, Material và Shader:** hiển thị hình học, bề mặt và hiệu ứng ánh sáng.
- **Camera Perspective:** tạo cảm giác gần–xa theo phối cảnh; góc nhìn người thứ nhất, người thứ ba hoặc camera tự do được xây dựng từ camera và logic điều khiển.
- **Lighting và bóng đổ:** quyết định hình khối và bầu không khí; chi phí kết xuất tăng theo cách bố trí nguồn sáng, chất lượng bóng và thiết bị.
- **Vật lý 3D:** `Rigidbody`, `Collider`, `PhysicsMaterial` và các callback như `OnCollisionEnter` hoặc `OnTriggerEnter`.
- **Animation, Animator và hệ thống camera:** điều khiển chuyển động nhân vật, cảnh quay và chuyển tiếp trạng thái. Các gói như Cinemachine có thể hỗ trợ quản lý camera khi được cài đặt.
- **Điều hướng và AI:** có thể sử dụng hệ thống NavMesh hoặc giải pháp khác để hỗ trợ tìm đường cho nhân vật tùy nhu cầu dự án.

### Ví dụ: phòng trưng bày 3D tương tác

Một scene `Gallery` chứa mặt sàn, các GameObject mô hình sản phẩm, hệ thống đèn và camera. Người dùng đi lại, nhìn sản phẩm từ nhiều phía và chọn một vật thể để xem thông tin. Đội phát triển cần kết hợp **mô hình 3D** (hình dáng), **material/ánh sáng** (độ rõ và tính thẩm mỹ), **collider hoặc raycast** (xác định vật thể được chọn), **script C#** (mở bảng thông tin) và **UI** (trình bày dữ liệu). Mỗi hệ thống giải quyết một phần; chỉ nhập mô hình vào scene chưa tạo ra một trải nghiệm tương tác.

### Vật lý 2D và 3D là hai hệ thống khác nhau

| Nhu cầu | Trong không gian 2D | Trong không gian 3D |
| --- | --- | --- |
| Vật chịu tác dụng của vật lý | `Rigidbody2D` | `Rigidbody` |
| Hình dạng va chạm | `BoxCollider2D`, `CircleCollider2D`, … | `BoxCollider`, `SphereCollider`, `MeshCollider`, … |
| Bắt đầu đi vào vùng trigger | `OnTriggerEnter2D(Collider2D other)` | `OnTriggerEnter(Collider other)` |
| Kiểm tra va chạm bằng tia | `Physics2D.Raycast` | `Physics.Raycast` |

Không thể mặc định ghép `Rigidbody2D` với `Collider` 3D rồi mong chúng mô phỏng cùng một va chạm. Cần chọn hệ thống tương ứng với cách thiết kế vật lý của gameplay; trò chơi có thể có đối tượng 2D và 3D cùng xuất hiện nhưng sự tương tác giữa hai hệ thống phải được thiết kế chủ động.

## 5. Unity ngoài trò chơi: ứng dụng tương tác thời gian thực

Những khả năng vốn phục vụ game cũng hữu ích khi người dùng cần **thao tác và nhận phản hồi ngay lập tức** trong một môi trường mô phỏng. Ví dụ:

| Bối cảnh | Unity hỗ trợ phần nào? | Điều cần thiết kế thêm |
| --- | --- | --- |
| **Đào tạo và mô phỏng** | Scene tình huống, tương tác từng bước, âm thanh, hoạt ảnh và phản hồi. | Kịch bản đào tạo, tiêu chí đánh giá, tính đúng đắn của mô phỏng. |
| **Trưng bày sản phẩm 3D** | Mô hình, camera, đổi cấu hình hiển thị, hiệu ứng thời gian thực. | Dữ liệu sản phẩm, bảng thông tin, quy trình kết nối thương mại. |
| **Triển lãm hoặc bảo tàng số** | Không gian tham quan, đối tượng tương tác, UI đa phương tiện. | Nội dung thuyết minh, khả năng tiếp cận và phương thức điều hướng. |
| **AR/VR/XR** | Kết xuất không gian, input từ thiết bị và các gói XR khi tương thích. | Thiết bị hỗ trợ, SDK/gói phù hợp, hiệu năng, tính thoải mái khi sử dụng. |
| **Trực quan hóa dữ liệu hoặc quy trình** | Hiển thị mô hình đang thay đổi, điều khiển camera và tham số. | Nguồn dữ liệu, kết nối mạng, độ chính xác và cập nhật theo thời gian. |

Chẳng hạn, ứng dụng huấn luyện kiểm tra an toàn thiết bị có thể dựng một nhà xưởng 3D và yêu cầu học viên chọn thao tác theo thứ tự. **Scene** biểu diễn nơi làm việc; **GameObject** mô tả thiết bị; **Collider và input** nhận thao tác; **C#** kiểm tra quy tắc; **UI và audio** phản hồi. Các tính năng đánh giá, bảo mật tài khoản, lưu bài làm hoặc đồng bộ với hệ thống quản lý học tập là những phần cần tích hợp hoặc phát triển thêm, không tự có chỉ vì sử dụng Unity.

Vì vậy, lựa chọn Unity có ý nghĩa khi sản phẩm cần **đồ họa tương tác, mô phỏng không gian, nhiều trạng thái hoặc phản hồi trực tiếp**. Một trang nội dung tĩnh hay biểu mẫu thông thường có thể phù hợp với công nghệ nhẹ hơn; quyết định nên dựa trên trải nghiệm cần xây dựng, nền tảng đích và chi phí duy trì.

## 6. Những điểm chung và khác biệt trong cách triển khai

| Câu hỏi thiết kế | Trò chơi 2D | Trò chơi 3D | Ứng dụng tương tác |
| --- | --- | --- | --- |
| Người dùng nhìn thấy gì? | Sprite, tile, hiệu ứng và UI. | Mesh, material, camera, ánh sáng, UI. | Có thể dùng 2D, 3D hoặc kết hợp. |
| Tương tác cốt lõi? | Di chuyển trên mặt phẳng, chạm/nhặt vật, giải đố. | Di chuyển trong không gian, ngắm/chọn vật, tương tác vật lý. | Xem, chọn, cấu hình, học, thao tác quy trình. |
| Bộ công cụ quan trọng? | `SpriteRenderer`, Tilemap, `Physics2D`. | `MeshRenderer`, lighting, `Physics`. | Input, UI, C#, dữ liệu, camera và hệ thống đồ họa phù hợp. |
| Rủi ro điển hình? | Thứ tự lớp vẽ, kích thước sprite, tương tác 2D. | Chi phí polygon/shader/đèn, camera, va chạm. | Trải nghiệm người dùng, dữ liệu, khả năng tiếp cận, độ trễ. |
| Cách kiểm chứng? | Đúng luật chơi, dễ đọc hình, thao tác mượt. | Đúng góc nhìn/va chạm, hình ảnh và hiệu năng ổn định. | Hoàn thành được nhiệm vụ, kết quả đúng, thao tác rõ ràng. |

**Trò chơi 2.5D** là một ví dụ giao thoa: gameplay có thể chủ yếu đi theo hai hướng nhưng nhân vật, môi trường hoặc camera được xây dựng bằng công cụ 3D. Đừng suy đoán hệ thống vật lý chỉ từ hình thức đồ họa; hãy kiểm tra scene và component thực tế.

## 7. Từ Scene đến hành vi: một script dùng được trong hai bối cảnh

Unity cho phép tạo hành vi bằng một script C# kế thừa `MonoBehaviour` rồi gắn nó lên GameObject. Ví dụ sau xoay một vật thể theo tốc độ tính bằng độ/giây:

```csharp
using UnityEngine;

public class RotateVisual : MonoBehaviour
{
    [SerializeField] private Vector3 degreesPerSecond = new Vector3(0f, 90f, 0f);

    private void Update()
    {
        transform.Rotate(degreesPerSecond * Time.deltaTime, Space.Self);
    }
}
```

**Cách sử dụng:** tạo script tên `RotateVisual.cs`, gắn lên một GameObject có hình hiển thị và điều chỉnh `Degrees Per Second` trong Inspector. Với một sprite 2D nhìn theo trục Z, đặt `(0, 0, 90)` để xoay trong mặt phẳng hình ảnh; với một mô hình 3D muốn quay quanh trục đứng Y, đặt `(0, 90, 0)` nếu cấu hình hướng trục của mô hình phù hợp. `Update()` được gọi mỗi khung hình; nhân với `Time.deltaTime` giúp lượng góc quay tỷ lệ với thời gian đã trôi qua thay vì số lượng khung hình.

Đây là ví dụ cho **biến đổi hình ảnh trực tiếp**, không phải cách điều khiển một vật thể đang cần phản ứng đúng theo hệ vật lý. Khi dùng `Rigidbody`/`Rigidbody2D`, cần thiết kế cách di chuyển và đồng bộ với bước mô phỏng vật lý (thường qua `FixedUpdate()` và API tương ứng), đồng thời kiểm tra tính phù hợp với cơ chế nội suy và va chạm của dự án.

Từ ví dụ nhỏ có thể rút ra ba điểm: cùng một script có thể tái sử dụng giữa các scene; **component và tham số Inspector** quyết định hành vi cụ thể; và **trục tọa độ, camera, vật lý** ảnh hưởng đến việc hành vi đó thể hiện như thế nào ở 2D và 3D.

## 8. Unity trong vòng đời phát triển và phát hành

Với phạm vi `GAME_UNITY`, trách nhiệm của người phát triển vượt khỏi việc đặt đối tượng trong Editor: cần tổ chức nội dung, lập trình, tích hợp hệ thống và đánh giá sản phẩm trên nền tảng thực tế.

1. **Xác định trải nghiệm và thiết bị đích.** Làm rõ đối tượng người dùng, 2D hay 3D, màn hình, cách điều khiển, yêu cầu tương tác và mức hiệu năng cần đạt.
2. **Tạo project và mẫu chơi được (prototype).** Chọn phiên bản Editor, template và các gói thực sự cần; dựng một scene nhỏ để chứng minh hành vi cốt lõi hoạt động.
3. **Tổ chức scene và asset.** Phân chia hợp lý các thư mục như `Scenes`, `Scripts`, `Prefabs`, `Art`, `Audio`; sử dụng prefab để tái dùng đối tượng và giảm sai khác giữa các màn. Quản lý thay đổi bằng hệ thống kiểm soát phiên bản phù hợp với nhóm.
4. **Lập trình và kết nối hệ thống.** Dùng C#/MonoBehaviour để xử lý input, luật chơi, vật lý, UI, âm thanh và chuyển scene. Phân tách trạng thái, nội dung và logic để dễ sửa, kiểm thử, mở rộng.
5. **Hoàn thiện hình ảnh và quản lý tài nguyên.** Cấu hình camera, vật liệu, ánh sáng, animation, âm thanh và cách nạp asset. Chọn render pipeline (ví dụ URP hoặc lựa chọn khác phù hợp phiên bản/dự án), kích thước texture, mức chi tiết và phương án tải nội dung theo nền tảng.
6. **Kiểm thử hành vi và đo hiệu năng.** Dùng Play Mode để phản hồi nhanh, sau đó build thử trên thiết bị đích. Theo dõi CPU, GPU, bộ nhớ, thời gian khung hình, cấp phát bộ nhớ và các lỗi thực tế bằng công cụ Profiler cùng phương tiện chẩn đoán thích hợp.
7. **Build, phân phối và cập nhật.** Cấu hình đúng target platform, quyền và SDK cần thiết; tạo bản build, kiểm tra đầu vào/âm thanh/đồ họa; phát hành qua kênh phù hợp và xử lý phản hồi, lỗi, phiên bản tiếp theo.

Ví dụ, yêu cầu **60 khung hình/giây** tương ứng ngân sách khoảng **16,7 mili giây/khung hình**; 30 khung hình/giây tương ứng khoảng **33,3 mili giây/khung hình**. Đây là cách ước lượng ngân sách thời gian xử lý, không phải cam kết mọi thiết bị đều đạt. Một scene chạy mượt trên máy phát triển vẫn có thể chậm trên điện thoại vì GPU, CPU, bộ nhớ, nhiệt độ hoặc cách nạp asset khác nhau.

### Các lỗi tư duy dễ gặp

- **“Có mô hình hoặc sprite đẹp là đã thành trò chơi.”** Gameplay cần thêm input, trạng thái, luật chơi, phản hồi và mục tiêu rõ ràng.
- **“Play Mode chạy ổn nghĩa là bản phát hành ổn.”** Cần kiểm tra build thật ở độ phân giải, cấu hình và thiết bị đại diện.
- **“2D và 3D dùng chung mọi component.”** Những API vật lý, cách bố trí camera và một số thành phần kết xuất khác nhau rõ rệt.
- **“Prefab và instance trong scene là một.”** Prefab là mẫu tái sử dụng; instance có thể mang các giá trị ghi đè và cần quản lý có chủ đích.
- **“Unity sẽ tự cung cấp mọi dịch vụ trực tuyến.”** Tài khoản, máy chủ, đồng bộ dữ liệu hoặc hệ thống vận hành phải được thiết kế và tích hợp theo yêu cầu.

## 9. Thực hành tự khám phá: một hành vi, ba cách ứng dụng

**Tình huống:** nhóm phát triển cần minh họa sản phẩm bằng một vật thể có thể xoay. Bạn được chọn một trong ba hướng: đồng xu xoay trong trò chơi 2D, mô hình vật phẩm xoay trong trò chơi 3D, hoặc mô hình sản phẩm xoay trong showroom tương tác.

**Các bước thực hiện:**

1. Tạo một scene thử nghiệm, thêm sprite hoặc mô hình phù hợp và gắn script `RotateVisual` ở mục 7.
2. Chọn trục xoay phù hợp với cách bố trí camera; đặt tốc độ xoay khoảng 45–90 độ/giây rồi chạy Play Mode.
3. Tạo một prefab từ đối tượng đã cấu hình và đặt thêm ít nhất hai instance trong scene. Thử thay đổi tốc độ ở từng instance rồi quan sát khác biệt.
4. Thêm một camera và ít nhất một yếu tố tương tác có ý nghĩa (chẳng hạn nút bật/tắt đối tượng, lựa chọn mẫu hoặc thao tác người dùng). Giải thích component nào chịu trách nhiệm hiển thị và component/script nào xử lý hành vi.
5. Nếu có môi trường build và thiết bị đích phù hợp, tạo bản build thử; quan sát hình ảnh, khả năng thao tác và độ mượt. Ghi nhận ít nhất một vấn đề cần điều chỉnh nếu kết quả khác Play Mode.

**Tiêu chí tự đánh giá:** người học giải thích được quan hệ giữa asset–GameObject–prefab; chọn trục xoay đúng bối cảnh; nhận ra hành vi C# dùng chung nhưng cách hiển thị/điều khiển khác nhau; phân biệt được chạy thử trong Editor và kiểm thử bản build.

### Câu hỏi tự kiểm tra

1. Một ảnh nhân vật đã import vào project có tự trở thành GameObject hoạt động trong scene không? Cần thêm những gì?
2. Vì sao prefab có ích khi một loại vật phẩm xuất hiện 50 lần ở nhiều màn?
3. Vì sao một `Collider2D` không thể tùy ý thay cho `Collider` 3D?
4. Một ứng dụng đào tạo có thể sử dụng Unity dù không có điểm số hay đối thủ không? Vì sao?
5. Nếu bản build trên điện thoại giật nhưng chạy trong Editor mượt, cần kiểm tra gì trước khi kết luận Unity không phù hợp?

**Gợi ý đối chiếu:** (1) Chưa; cần đưa asset vào scene, cấu hình đối tượng/component và hành vi cần có. (2) Prefab cho phép tái sử dụng cấu hình và quản lý các instance nhất quán. (3) Chúng thuộc hai hệ thống vật lý với API và mô hình mô phỏng khác nhau. (4) Có; tương tác thời gian thực, mô phỏng và phản hồi vẫn là nhu cầu chính. (5) Đo thời gian khung hình, CPU/GPU, bộ nhớ, cấu hình đồ họa, asset, input và các đặc điểm của thiết bị đích bằng bản build thực tế.

## Kết luận

Unity là **nền tảng kết nối nội dung, hành vi và hệ thống vận hành thời gian thực**. Ở 2D, trọng tâm thường là sprite, bố cục mặt phẳng và vật lý 2D; ở 3D, trọng tâm mở rộng sang hình học không gian, camera, ánh sáng và vật lý 3D; với ứng dụng tương tác, các công cụ ấy phục vụ những mục tiêu như đào tạo, trải nghiệm sản phẩm hoặc mô phỏng. Kỹ năng xuyên suốt là biết tổ chức scene/GameObject/prefab, viết hành vi C# phù hợp, kết hợp các hệ thống đồ họa–vật lý–âm thanh và kiểm chứng trải nghiệm sau khi build trên thiết bị thực tế.
