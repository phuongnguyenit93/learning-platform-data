# Quy trình từ ý tưởng, prototype đến sản phẩm phát hành trong Unity

Một trò chơi hoàn chỉnh không hình thành chỉ bằng cách tạo vài `GameObject` và viết các script `MonoBehaviour`. Nhóm phát triển cần kiểm chứng ý tưởng có thú vị hay không, xây dựng một vòng chơi hoạt động ổn định, tạo nội dung, đo hiệu năng trên thiết bị thật, kiểm thử, đóng gói và đưa bản phát hành đến người chơi. Trong phạm vi **GAME_UNITY**, quy trình này gắn trực tiếp với cách tổ chức scene, GameObject, prefab, mã C#, vật lý, hình ảnh, âm thanh và tài nguyên của một dự án Unity.

Bài học trình bày một quy trình có thể áp dụng cho game 2D hoặc 3D, từ dự án cá nhân đến nhóm nhỏ. Các mốc thời gian và chỉ tiêu trong ví dụ mang tính minh họa; phải điều chỉnh theo thể loại, nền tảng đích, nhân lực và yêu cầu thực tế.

## 1. Nhìn toàn cảnh vòng đời phát triển game

Một dự án thường đi qua các giai đoạn sau:

```mermaid
flowchart TD
    A[Ý tưởng và mục tiêu] --> B[Prototype kiểm chứng cơ chế]
    B --> C{Có đủ bằng chứng khả thi?}
    C -- Chưa --> D[Điều chỉnh hoặc loại bỏ giả thuyết]
    D --> B
    C -- Có --> E[Tiền sản xuất và vertical slice]
    E --> F[Sản xuất nội dung và tính năng]
    F --> G[Tích hợp, kiểm thử, tối ưu]
    G --> H{Đạt tiêu chí phát hành?}
    H -- Chưa --> F
    H -- Có --> I[Đóng gói, phân phối, phát hành]
    I --> J[Giám sát và cập nhật]
```

Sơ đồ là **vòng lặp có cổng kiểm tra**, không phải một dây chuyền chỉ đi theo một chiều. Khi thử nghiệm cho thấy điều khiển chưa thuận tiện, nhóm có thể quay lại prototype. Khi bản build trên điện thoại không đạt tốc độ khung hình mục tiêu, nhóm phải điều chỉnh nội dung hoặc kỹ thuật trước khi phát hành.

| Giai đoạn | Câu hỏi cần trả lời | Sản phẩm bàn giao điển hình |
| --- | --- | --- |
| Ý tưởng | Ai sẽ chơi và điều gì khiến họ muốn chơi tiếp? | Bản mô tả game ngắn, mục tiêu và các rủi ro chính |
| Prototype | Vòng chơi cốt lõi có dễ hiểu và thú vị không? | Bản thử tương tác, ghi chép kết quả chơi thử |
| Tiền sản xuất | Có thể làm ra game này trong giới hạn dự án không? | Phạm vi MVP, kiến trúc Unity, kế hoạch và vertical slice |
| Sản xuất | Các tính năng, màn chơi và tài nguyên có hoạt động cùng nhau không? | Các bản build định kỳ với nội dung hoàn thiện dần |
| Kiểm thử và tối ưu | Game có đúng, ổn định và đủ nhanh trên thiết bị đích không? | Danh sách lỗi, kết quả kiểm thử, bản ứng viên phát hành |
| Phát hành | Người chơi có thể cài đặt, mở và sử dụng game an toàn không? | Gói phát hành, trang giới thiệu, tài liệu vận hành |
| Sau phát hành | Người chơi gặp vấn đề gì, nên sửa điều gì trước? | Báo cáo lỗi, bản vá, kế hoạch cải tiến |

Các nhóm có thể chạy một số công việc song song. Chẳng hạn, họa sĩ dựng phong cách hình ảnh trong khi lập trình viên thử điều khiển, nhưng hai bên cần thống nhất cùng một mục tiêu, kích thước tài nguyên và tiêu chí nghiệm thu.

## 2. Từ ý tưởng đến một giả thuyết có thể kiểm chứng

Ý tưởng ban đầu thường quá rộng: “làm game phiêu lưu 3D có chiến đấu, thế giới mở và chơi mạng”. Trước khi mở Unity Editor, hãy viết một bản mô tả game (*game pitch*) đủ cụ thể để trả lời:

1. **Người chơi mục tiêu:** người mới chơi, người chơi giải đố, người thích hành động nhanh hay một nhóm khác?
2. **Nền tảng đích:** PC, Android, iOS, console hoặc Web; chơi bằng chuột, bàn phím, tay cầm hay cảm ứng?
3. **Vòng chơi cốt lõi (*core loop*):** người chơi thực hiện hành động gì, nhận phản hồi gì, rồi có động lực lặp lại vì điều gì?
4. **Điểm khác biệt:** điều gì nổi bật so với một trò chơi cùng thể loại?
5. **Giới hạn:** số người, thời gian, chi phí, phần cứng thử nghiệm, phạm vi nội dung và phụ thuộc bên ngoài?
6. **Dấu hiệu thành công:** người thử có hiểu luật chơi, hoàn thành thử thách và muốn chơi thêm không?

Ví dụ, với một game giải đố 2D góc nhìn từ trên xuống, bản mô tả một trang có thể là:

> **Tên tạm:** Trạm năng lượng. **Người chơi:** người thích giải đố ngắn trên PC. **Vòng chơi:** di chuyển qua mê cung → nhặt ba lõi năng lượng → mở cửa thoát → sang màn mới. **Điểm đặc trưng:** các ô công tắc làm đổi hướng chướng ngại vật. **Giả thuyết cần kiểm chứng:** người mới có thể hiểu cách nhặt lõi và mở cửa sau một lần chơi ngắn mà không cần giải thích bằng lời.

Hãy đặt giả thuyết ở dạng có thể quan sát, thay vì nhận định mơ hồ “game sẽ vui”. Ví dụ: “Trong một buổi thử với năm người chưa biết game, ít nhất bốn người hiểu mục tiêu và tìm được đường tới cửa sau khi nhìn hướng dẫn trong game”. Ngưỡng này là **tiêu chí thử nghiệm do nhóm đặt ra**, không phải một tiêu chuẩn chung của ngành.

### Kiểm soát phạm vi ngay từ đầu

Phân loại tính năng thành **phải có để thử vòng chơi**, **nên có nếu còn thời gian** và **để sau**. Với game ví dụ, di chuyển, nhặt lõi, kiểm tra điều kiện thắng và khởi động lại màn là phần phải có. Hệ thống vật phẩm hiếm, bảng xếp hạng trực tuyến và hàng chục màn chơi có thể để sau. Mỗi tính năng mới đều kéo theo công xây dựng, kiểm thử, giao diện, lưu dữ liệu và hỗ trợ phát hành.

## 3. Prototype: tìm câu trả lời nhanh bằng phiên bản chơi được

**Prototype** là bản thử nhằm giải đáp một hoặc một số câu hỏi khó nhất của game, chẳng hạn: “Di chuyển có đã tay không?”, “Cơ chế đổi trọng lực có dễ hiểu không?”, “Vật lý đẩy hộp có tạo câu đố thú vị không?”. Mục tiêu là **học được điều gì đó từ người chơi**, chưa phải đẹp mắt hay đầy đủ tính năng.

Trong Unity, có thể dựng prototype bằng hình vuông, capsule, sprite tạm, vật liệu đơn sắc và một scene nhỏ:

1. Tạo project Unity với template 2D hoặc 3D phù hợp nền tảng đích; xác định phiên bản Editor và các package dự án sẽ dùng.
2. Dựng một scene thử nghiệm với mặt sàn, vị trí xuất phát, vật cản và mục tiêu.
3. Tạo `GameObject` người chơi; thêm `Transform`, `SpriteRenderer` hoặc `MeshRenderer`, `Collider2D`/`Collider`, `Rigidbody2D`/`Rigidbody` nếu cơ chế cần vật lý.
4. Gắn script `MonoBehaviour` để nhận đầu vào, cập nhật trạng thái và phản hồi hành động. Chọn **một** cách xử lý đầu vào nhất quán, thường là package Input System cho dự án mới; cấu hình thao tác theo bàn phím, tay cầm hoặc cảm ứng dự kiến.
5. Gắn phản hồi tức thời: âm thanh nhặt vật phẩm, thay đổi UI, rung/hình ảnh phù hợp hoặc hiệu ứng thắng.
6. Tạo bản build trên thiết bị hoặc nền tảng gần với đích, cho người khác chơi mà không hướng dẫn quá nhiều, rồi ghi lại điểm họ gặp khó khăn.

Đánh giá prototype theo **hành vi quan sát được**: người thử có hiểu mục tiêu không, có thể điều khiển chính xác không, có chủ động thử lại không, phần nào khiến họ bỏ cuộc? Đừng đánh đồng việc prototype xấu về đồ họa với việc cơ chế không hấp dẫn; đồng thời đừng dùng hiệu ứng đẹp để che một vòng chơi thiếu rõ ràng.

### Phân biệt các mốc dễ nhầm

| Khái niệm | Mục đích chính | Mức độ hoàn thiện |
| --- | --- | --- |
| **Prototype** | Kiểm chứng một giả thuyết về gameplay hoặc kỹ thuật | Có thể dùng tài nguyên tạm, mã ngắn, chỉ một tình huống |
| **Vertical slice** | Chứng minh một lát cắt nhỏ có **chất lượng gần mục tiêu cuối cùng** | Có gameplay, hình ảnh, âm thanh, UI và quy trình tích hợp đi cùng nhau |
| **MVP** (*minimum viable product*) | Có tập tính năng tối thiểu tạo giá trị sử dụng và cho phép học từ người dùng | Vòng chơi đủ trọn vẹn với các chức năng thiết yếu; phạm vi tùy kênh thử nghiệm |
| **Alpha/Beta** | Đánh giá bản game đã có nhiều hệ thống và nội dung trong điều kiện rộng hơn | Alpha ưu tiên hoàn thiện và kết nối chức năng; beta ưu tiên ổn định, phản hồi người chơi và khả năng phát hành |
| **Release candidate** | Xác minh một bản build có khả năng phát hành | Chốt tập thay đổi, xử lý lỗi chặn, kiểm tra lại gói build |

Một vertical slice có thể chỉ gồm một màn chơi nhưng cần thể hiện luồng làm việc thật: từ thiết kế màn, tạo prefab, viết code, nhập tài nguyên, trộn âm thanh tới kiểm thử trên thiết bị đích.

## 4. Tiền sản xuất: biến bản thử thành kế hoạch triển khai được

Khi prototype cho tín hiệu tích cực, hãy quyết định **làm gì, làm bằng cách nào và kiểm tra ra sao** trước khi nhân rộng nội dung.

### 4.1. Chốt một bản thiết kế vừa đủ

Tài liệu thiết kế game (*game design document*, GDD) không nhất thiết là một tập tài liệu dài. Với nhóm nhỏ, nó có thể gồm: luật chơi và điều kiện thắng/thua, luồng menu, điều khiển, bản phác thảo màn chơi, các loại nhân vật/vật phẩm, phong cách hình ảnh/âm thanh, cách lưu tiến độ, yêu cầu nền tảng và phạm vi phiên bản đầu. Các quyết định còn chưa rõ nên được ghi thành câu hỏi cần thử nghiệm cùng người phụ trách.

Chia công việc thành hạng mục có thể kiểm tra độc lập. Ví dụ, “người chơi nhặt lõi năng lượng” phải có điều kiện nghiệm thu: chạm đúng vật phẩm sẽ tăng bộ đếm **một lần**, vật phẩm biến mất, UI cập nhật và khi đủ số lượng thì cửa mở. Câu “làm hệ thống thu thập tốt hơn” không đủ cụ thể để nghiệm thu.

### 4.2. Quyết định kỹ thuật dựa trên nền tảng đích

| Quyết định | Cách cân nhắc trong Unity |
| --- | --- |
| Bản Editor | Cả nhóm dùng cùng một phiên bản Unity được dự án khóa lại; ưu tiên phiên bản ổn định, được hỗ trợ và tương thích package cần thiết. |
| Công nghệ đồ họa | Chọn Built-in Render Pipeline, URP hoặc HDRP theo mục tiêu chất lượng, thiết bị và khả năng hỗ trợ; kiểm tra tính tương thích trước khi tạo nhiều tài nguyên. |
| Hệ đầu vào | Xác định thao tác bàn phím, chuột, tay cầm, cảm ứng; cấu hình Input System và cách ánh xạ thao tác theo thiết bị. |
| Vật lý | Chọn hệ **2D** (`Rigidbody2D`, `Collider2D`, `Physics2D`) hoặc hệ **3D** (`Rigidbody`, `Collider`, `Physics`) cho cơ chế tương ứng; không trộn tùy tiện hai hệ. |
| Quản lý scene | Phân biệt scene khởi động, menu, màn chơi và kết quả; chỉ tách scene khi giúp quản lý vòng đời và tải dữ liệu rõ ràng. |
| Dữ liệu và tài nguyên | Dùng prefab cho đối tượng tái sử dụng; cân nhắc `ScriptableObject` cho dữ liệu cấu hình; dùng cách tải tài nguyên phù hợp, chỉ thêm Addressables khi nhu cầu quản lý/tải nội dung biện minh được độ phức tạp. |
| Lưu tiến độ | Xác định trạng thái nào phải lưu, khi nào lưu, phiên bản dữ liệu và cách xử lý khi dữ liệu không hợp lệ. |

Một cấu trúc dự án tham khảo:

```text
Assets/
└── _Game/
    ├── Scenes/             # Boot, MainMenu, Level01, Result...
    ├── Scripts/
    │   ├── Gameplay/       # Điều khiển, tương tác, luật thắng/thua
    │   ├── Core/           # Quản lý phiên chơi và dịch vụ dùng chung
    │   └── UI/             # Hiển thị và nhận thao tác giao diện
    ├── Prefabs/            # Player, vật phẩm, kẻ địch, UI...
    ├── Art/                # Sprite, model, texture, animation
    ├── Audio/              # Nhạc, hiệu ứng, mixer
    ├── Data/               # Cấu hình, ScriptableObject
    └── Tests/              # Test nếu dự án có kiểm thử tự động
```

Đây là **gợi ý tổ chức**, không phải cấu trúc Unity bắt buộc. Đặt tên scene, prefab và script nhất quán; tách dữ liệu khỏi hành vi khi phù hợp; tránh để một `GameManager` khổng lồ chứa mọi trách nhiệm. Prefab nên đại diện cho những đối tượng tái sử dụng thực sự, ví dụ `Coin`, `Door` và `Enemy`.

### 4.3. Thiết lập cộng tác và quy trình build

Dùng hệ quản lý phiên bản như Git ngay từ đầu. Với dự án Unity, cần giữ các thư mục `Assets`, `Packages`, `ProjectSettings` và các tệp `.meta` đi kèm tài nguyên; những thư mục tạo lại được như `Library`, `Temp` và sản phẩm build thường không đưa vào lịch sử Git. Có thể dùng Git LFS với tệp nhị phân lớn nếu quy trình nhóm yêu cầu. Cần thống nhất cách xử lý scene/prefab khi nhiều người cùng sửa, quy tắc branch, người duyệt thay đổi và cách tạo build thử.

Không xóa hoặc tạo lại `.meta` một cách tùy tiện: GUID trong metadata giúp Unity duy trì tham chiếu giữa asset, scene và prefab. Trước khi bắt đầu sản xuất số lượng lớn, hãy thử quy trình tối thiểu: thành viên khác clone dự án, mở đúng phiên bản Unity, import thành công và chạy được scene mẫu.

## 5. Sản xuất: ghép gameplay, nội dung và trải nghiệm

Sản xuất thường diễn ra theo các vòng lặp ngắn: **chọn một chức năng → cài đặt → tích hợp → chơi thử → sửa → tạo build**. Mỗi vòng nên để lại một trạng thái project có thể mở và chạy. Không chờ tới cuối mới thử ghép code, art, UI và âm thanh.

### 5.1. Trách nhiệm của các thành phần Unity

- **Scene** chứa bối cảnh và các đối tượng cần tồn tại trong một phần của trò chơi; cần có cách chuyển scene, khởi tạo dữ liệu và dọn dẹp đối tượng.
- **GameObject** là thực thể trong scene; **Component** quyết định cách nó được vẽ, va chạm, phát âm thanh và thực thi hành vi.
- **Prefab** lưu một mẫu đối tượng để đặt nhiều lần hoặc tạo trong lúc chạy; sửa prefab đúng cách giúp các thể hiện dùng chung một thiết kế.
- **`MonoBehaviour`** triển khai hành vi gắn với GameObject, như đọc đầu vào, xử lý tương tác hay cập nhật UI. Nên giữ script có trách nhiệm rõ và hạn chế phụ thuộc ẩn giữa nhiều scene.
- **`Rigidbody2D`/`Rigidbody` và Collider** cung cấp va chạm, trigger và chuyển động vật lý. Cấu hình layer collision để tránh tính toán không cần thiết.
- **Animator, Renderer, AudioSource, Canvas** đảm nhận phần hoạt ảnh, hình ảnh, âm thanh và giao diện. Chúng phải phản hồi cùng một trạng thái gameplay để người chơi không thấy tín hiệu mâu thuẫn.

Ví dụ, một `Coin` prefab có sprite, `Collider2D` bật **Is Trigger** và tag `Coin`. Player có `Collider2D`, `Rigidbody2D` được cấu hình phù hợp và script sau:

```csharp
using UnityEngine;
using UnityEngine.Events;

public class CoinCollector : MonoBehaviour
{
    [SerializeField, Min(1)] private int requiredCoins = 3;
    [SerializeField] private UnityEvent onTargetReached;

    private int collectedCoins;
    private bool completed;

    private void OnTriggerEnter2D(Collider2D other)
    {
        if (completed || !other.CompareTag("Coin"))
            return;

        // Vô hiệu hóa ngay để tránh đếm lặp ở các lần tương tác kế tiếp.
        other.gameObject.SetActive(false);
        collectedCoins++;

        if (collectedCoins < requiredCoins)
            return;

        completed = true;
        onTargetReached?.Invoke();
    }
}
```

Đặt `requiredCoins` bằng số lõi cần nhặt. Trong Inspector, nối sự kiện `On Target Reached` đến hành động mở cửa hoặc hiển thị thông báo thắng. Mã này chỉ mô tả **một cơ chế thử nghiệm**, chưa bao gồm di chuyển, lưu game, UI đếm vật phẩm hay hiệu ứng hình ảnh. Hai đối tượng phải có cấu hình va chạm 2D hợp lệ để `OnTriggerEnter2D` được gọi; ít nhất một bên cần `Rigidbody2D`, và collider của vật phẩm mang đúng tag `Coin`. Khi sản xuất chính thức, nên tách sự kiện nhặt vật phẩm khỏi logic hiển thị và xác định rõ cách xử lý khi tải lại màn.

### 5.2. Luồng triển khai một tính năng

Lấy tính năng “nhặt ba lõi để mở cửa” làm ví dụ:

1. **Thiết kế:** xác định trạng thái ban đầu, luật đếm vật phẩm, điều kiện mở cửa và cách xử lý khi người chơi khởi động lại.
2. **Logic:** cài đặt tương tác và bộ đếm; bảo đảm một vật phẩm không thể được tính hai lần.
3. **Nội dung:** tạo prefab lõi năng lượng, cửa, hiệu ứng nhặt và âm thanh; cấu hình collider, sorting/layer, animation.
4. **Giao diện:** hiển thị `0/3`, `1/3`, `2/3`, `3/3`; bảo đảm thông báo vừa đủ và không che khuất điều khiển.
5. **Tích hợp:** đặt nhiều prefab trong scene, kết nối sự kiện đếm tới UI và trạng thái cửa.
6. **Kiểm thử:** chơi lại, nhặt theo các thứ tự khác nhau, chạm nhiều lần, thoát và vào lại scene, chạy trên thiết bị đích.

Một tính năng chỉ được coi là hoàn thành khi hoạt động **trong một bản build tích hợp**, không chỉ khi script chạy đúng ở một scene thử riêng của lập trình viên.

### 5.3. Quản lý tài nguyên và chất lượng nội dung

Thống nhất trước kích thước sprite/texture, tỷ lệ hiển thị, quy tắc import, atlas, cách nén âm thanh, số lượng animation và mức chi tiết model. Dùng asset tạm có ghi rõ trạng thái để tránh nhầm với asset cuối cùng. Với nội dung mua hoặc lấy từ thư viện, ghi nguồn và điều kiện sử dụng; kiểm tra quyền dùng trong sản phẩm phát hành.

Thiết lập những điểm kiểm tra dễ đo: chữ có đọc được trên màn hình nhỏ không, UI có hoạt động với nhiều tỷ lệ khung hình không, âm lượng hiệu ứng có lấn nhạc nền không, các prefab có thiếu tham chiếu sau khi sửa không. Các tiêu chí này cần được kiểm thử bằng build thật.

## 6. Kiểm thử liên tục: từ chức năng đến trải nghiệm

Kiểm thử không bắt đầu khi “viết xong game”. Mỗi thay đổi có thể làm hỏng scene, prefab, input, tỉ lệ màn hình hoặc dữ liệu lưu cũ. Nên kết hợp các kiểu kiểm thử sau:

| Kiểu kiểm thử | Ví dụ câu hỏi | Cách thực hiện |
| --- | --- | --- |
| Chức năng | Nhặt đủ vật phẩm có mở cửa đúng một lần? | Kiểm tra các trường hợp bình thường và biên trong scene/build |
| Tích hợp | UI, âm thanh và scene tiếp theo có nhận đúng sự kiện? | Chơi qua toàn bộ luồng màn chơi |
| Hồi quy | Sửa điều khiển có làm hỏng màn cũ? | Chạy lại tập ca kiểm thử trọng yếu sau thay đổi |
| Khả dụng | Người mới có hiểu luật và biểu tượng UI? | Quan sát người chơi thật, ghi tình huống mắc lỗi |
| Tương thích | Tỉ lệ màn hình, tay cầm, cảm ứng có đúng? | Ma trận thiết bị, độ phân giải, phương thức nhập liệu |
| Ổn định và dữ liệu | Tạm dừng, thoát, mở lại có giữ trạng thái hợp lệ? | Khởi động lạnh, chuyển nền/tiếp tục, dữ liệu thiếu hoặc sai |
| Hiệu năng | Khung hình và bộ nhớ có đạt mục tiêu? | Profiler và công cụ đo trên phần cứng đích |

Unity Test Framework có thể hỗ trợ các kiểm thử Edit Mode và Play Mode cho phần mã phù hợp. Tuy vậy, kiểm thử tự động không thay thế được việc đánh giá cảm giác điều khiển, cân bằng độ khó hoặc lỗi riêng của GPU, âm thanh và thiết bị.

Một báo cáo lỗi hữu ích cần ghi **bản build**, thiết bị/hệ điều hành, bước tái hiện, kết quả thực tế, kết quả mong đợi, tần suất và chứng cứ như log/video. Ví dụ: “Build thử A12 trên Android, sau khi trở về từ màn hình nền ở màn 2, nút di chuyển không nhận thao tác; mong đợi game tiếp tục nhận cảm ứng”. Thông tin cụ thể giúp tái hiện và xác minh bản sửa.

### Các cổng kiểm tra chất lượng

- **Trước khi chuyển từ prototype:** vòng chơi hoạt động, giả thuyết chính đã được thử với người ngoài nhóm, rủi ro lớn có hướng xử lý.
- **Trước khi tăng quy mô sản xuất:** vertical slice chứng minh được chất lượng mục tiêu, tài nguyên và build chạy được trên thiết bị đích.
- **Trước beta:** có thể chơi hết luồng nội dung dự kiến thử nghiệm; những lỗi ngăn hoàn thành game đã được xử lý hoặc có phương án rõ ràng.
- **Trước phát hành:** không còn lỗi chặn nghiêm trọng đã biết trong phạm vi được duyệt; đã kiểm tra cài đặt, mở lần đầu, lưu/khôi phục, thao tác chính và bản build cuối.

Các cổng này do dự án định nghĩa; tránh dùng số lượng bug “bằng không” như lời bảo đảm rằng sản phẩm không còn lỗi.

## 7. Đo và tối ưu trên đúng thiết bị đích

Một scene chạy mượt trong Unity Editor không chứng minh game chạy mượt trên điện thoại hoặc máy tính cấu hình thấp. Hãy tạo **development build** khi cần chẩn đoán, đo bằng Unity Profiler, Frame Debugger hoặc công cụ phù hợp trên thiết bị thật, rồi kiểm tra lại bằng cấu hình build gần với phát hành.

Định nghĩa sớm mục tiêu hiệu năng, ví dụ 60 FPS tương ứng khoảng **16,7 ms/khung hình**, còn 30 FPS tương ứng khoảng **33,3 ms/khung hình**. Đây là ngân sách thời gian tổng quát; việc đạt mục tiêu còn phụ thuộc tốc độ làm mới màn hình, giới hạn khung hình, hệ điều hành và cấu hình đồ họa.

Quy trình phân tích nên đi theo trình tự:

1. **Tái hiện:** ghi scene, số lượng đối tượng, thiết bị, cấu hình đồ họa và tình huống gây giật.
2. **Đo:** xác định nghẽn ở CPU, GPU, bộ nhớ, tải tài nguyên hoặc các khối công việc khác; xem thời gian khung hình theo thời gian thay vì chỉ đọc FPS trung bình.
3. **Khoanh vùng:** dùng profiler và một thay đổi có kiểm soát để kiểm tra giả thuyết.
4. **Sửa nguyên nhân:** giảm công việc lặp lại không cần thiết trong `Update`, hạn chế cấp phát gây GC, dùng object pooling khi tạo/hủy nhiều đối tượng, giảm overdraw, tối ưu ánh sáng/shader/texture hoặc điều chỉnh số đối tượng vật lý tùy nút thắt.
5. **Đo lại:** so sánh cùng một cảnh, thiết bị và cấu hình; xác nhận hình ảnh/gameplay không bị suy giảm ngoài ý muốn.

Không áp dụng mọi “mẹo tối ưu” theo thói quen. Ví dụ, object pooling có thể có ích với đạn và hiệu ứng được tạo liên tục, nhưng làm tăng độ phức tạp nếu một prefab chỉ xuất hiện một lần. Tương tự, giảm chất lượng texture sẽ không chữa được tình huống CPU đang bị script chiếm phần lớn thời gian.

Ngoài FPS, hãy theo dõi thời gian tải scene, mức sử dụng bộ nhớ, nhiệt độ/tiêu thụ pin nếu nền tảng có thể đo, kích thước gói cài đặt và tỉ lệ crash. Mỗi dự án cần tự xác lập ngưỡng phù hợp với thiết bị hỗ trợ và trải nghiệm mong muốn.

## 8. Từ bản ứng viên đến sản phẩm phát hành

Phát hành là một giai đoạn kỹ thuật lẫn vận hành. “Chạy được bằng nút Play” chỉ cho thấy scene chạy trong Editor, chưa nói gì về gói cài đặt thực tế.

### 8.1. Chuẩn bị build

Trong Unity, chọn nền tảng và cấu hình build tương ứng (tên giao diện có thể là **Build Profiles** hoặc **Build Settings**, tùy phiên bản Editor). Kiểm tra danh sách scene được đưa vào build, scene khởi đầu, kiến trúc/định dạng gói, mức chất lượng, quyền truy cập thiết bị, biểu tượng, tên sản phẩm và các thiết lập nền tảng.

Trước khi phát hành cần xác nhận:

- **Định danh và phiên bản:** tên ứng dụng, application/bundle identifier, version và số build phù hợp kênh phân phối.
- **Cấu hình phân phối:** chế độ build phát hành, thiết lập backend/kiến trúc được hỗ trợ, ký ứng dụng và chứng chỉ/khóa khi nền tảng yêu cầu; giữ khóa ký an toàn.
- **Nội dung:** tất cả scene, prefab, âm thanh, font và tài nguyên cần thiết có mặt trong gói hoặc được tải hợp lệ; không để lộ tài nguyên thử nghiệm vô tình.
- **Quyền và pháp lý:** quyền sử dụng art, nhạc, font, SDK; thông báo quyền riêng tư và quyền truy cập thiết bị tương ứng với dữ liệu thực sự thu thập.
- **Trải nghiệm cài đặt:** cài mới, nâng cấp từ bản trước, mở lần đầu, mất kết nối mạng (nếu áp dụng), tạm dừng/tiếp tục, gỡ cài đặt.
- **Tài liệu cửa hàng:** ảnh chụp màn hình đúng gameplay, mô tả, trailer nếu có, hỗ trợ người dùng, thông tin độ tuổi và các biểu mẫu mà kênh phân phối yêu cầu.

Các yêu cầu kỹ thuật và chính sách của Steam, Google Play, App Store hoặc nền tảng khác **có thể thay đổi**. Trước lúc nộp bản phát hành, kiểm tra lại tài liệu và cổng nhà phát triển chính thức của nền tảng đã chọn thay vì dùng một danh sách yêu cầu cố định cho mọi sản phẩm.

### 8.2. Quy trình phát hành có thể truy vết

Một chuỗi thao tác thực tế là:

1. Chốt phạm vi thay đổi của **release candidate** và lưu phiên bản mã nguồn cùng cấu hình build.
2. Tạo gói build từ trạng thái đã chốt; ghi nhận phiên bản, kênh, nền tảng, người phụ trách và kết quả build.
3. Cài chính gói đó lên thiết bị sạch và thiết bị nâng cấp; kiểm tra luồng chơi từ mở ứng dụng đến kết thúc.
4. Đưa lên kênh thử nội bộ hoặc nhóm thử giới hạn nếu nền tảng hỗ trợ; thu thập log, crash và phản hồi.
5. Xử lý lỗi chặn, tạo release candidate mới và **kiểm thử lại gói mới**; không coi một lần test gói cũ là bằng chứng cho gói mới.
6. Phê duyệt và phân phối trên kênh phù hợp, sau đó xác nhận người dùng thực sự có thể tải, mở và chơi.

Với hệ thống hỗ trợ phát hành theo đợt, nhóm có thể bắt đầu bằng tỉ lệ người dùng nhỏ rồi mở rộng sau khi theo dõi độ ổn định. Phương án khắc phục cần tính tới khả năng cập nhật/hạ phiên bản và tương thích dữ liệu lưu; không phải kênh nào cũng cho phép thu hồi hoặc quay về phiên bản cũ ngay lập tức.

## 9. Sau phát hành: theo dõi, học và bảo trì

Phát hành không kết thúc vòng đời game. Lập danh sách nơi nhận phản hồi (kênh hỗ trợ, đánh giá cửa hàng, báo lỗi trong ứng dụng nếu có), quy trình phân loại sự cố và cách liên hệ nội bộ khi xuất hiện lỗi nghiêm trọng.

Những chỉ số có thể hữu ích gồm tỉ lệ mở game thành công, crash, độ dài phiên chơi, tỉ lệ hoàn thành màn, điểm mà người chơi rời bỏ và mức độ trở lại chơi. Chỉ thu thập dữ liệu cần thiết, minh bạch về mục đích và tuân thủ chính sách của nền tảng cũng như quy định áp dụng. Khi diễn giải số liệu, phân biệt rõ lỗi kỹ thuật với khó khăn về thiết kế: một màn có tỉ lệ bỏ cuộc cao có thể do độ khó, điều khiển, tải chậm hoặc lỗi lưu tiến độ.

Sắp xếp cập nhật theo mức ảnh hưởng: lỗi mất dữ liệu và crash nghiêm trọng được xử lý trước; sau đó là lỗi chặn tiến trình, vấn đề tương thích và cải tiến trải nghiệm. Mỗi bản vá cần phiên bản, ghi chú thay đổi và kiểm thử hồi quy tương ứng.

## 10. Ví dụ xuyên suốt: triển khai game “Trạm năng lượng”

Giả sử nhóm hai người muốn phát hành một game giải đố 2D ngắn cho PC. Đây là **kịch bản minh họa**, không phải ước tính cố định cho dự án thực tế.

| Mốc | Việc nhóm thực hiện | Tiêu chí để đi tiếp |
| --- | --- | --- |
| Ý tưởng | Viết mô tả một trang: di chuyển, nhặt ba lõi, mở cửa, vượt chướng ngại | Người trong nhóm hiểu thống nhất luật thắng/thua và người chơi đích |
| Prototype | Dùng sprite hình học, một scene, collider/trigger và script nhặt vật phẩm | Người thử hiểu mục tiêu; điều khiển và luật đủ rõ để tiếp tục |
| Vertical slice | Hoàn thiện một màn với art nhất quán, animation, âm thanh, menu, UI và luồng chơi từ đầu đến cuối | Toàn bộ chuỗi chạy ổn định trên cấu hình PC mục tiêu |
| Sản xuất | Tạo các màn có cơ chế mới từ prefab và dữ liệu cấu hình; thêm lưu tiến độ | Không có tham chiếu prefab hỏng; mỗi màn có đường hoàn thành hợp lệ |
| Beta | Cho nhóm thử chưa biết game chơi; đo lỗi, độ khó, thời gian hoàn thành | Xử lý lỗi chặn, hướng dẫn rõ hơn ở các điểm người chơi thường mắc |
| Phát hành | Chốt build, kiểm tra cài mới/nâng cấp, chuẩn bị trang phân phối | Bản phát hành cuối đã qua checklist và chạy được khi cài độc lập |
| Sau phát hành | Theo dõi sự cố và phản hồi từng màn | Có danh sách ưu tiên sửa lỗi/cải tiến cho bản tiếp theo |

Một **đường đi tối thiểu để chơi được từ đầu đến cuối** của game này gồm:

```text
MainMenu
   │ Chọn Play
   ▼
Level01: 0/3 lõi → 1/3 → 2/3 → 3/3
   │ Cửa mở; người chơi tới cửa
   ▼
Result: Hoàn thành → Chơi lại / Về menu
```

Khi xây xong đường đi này, nhóm đã có thứ để kiểm thử trọn vẹn. Nếu thời gian bị cắt giảm, họ có thể giảm số màn, hiệu ứng và nội dung phụ mà vẫn giữ được một sản phẩm có mở đầu, luật chơi, mục tiêu và kết thúc rõ ràng.

### Checklist tự đánh giá trước khi phát hành

- [ ] Mô tả rõ người chơi, nền tảng đích, vòng chơi cốt lõi và tiêu chí thành công.
- [ ] Prototype đã được người ngoài nhóm chơi thử; có quyết định tiếp tục hoặc điều chỉnh dựa trên quan sát.
- [ ] Phạm vi MVP và các tính năng để sau được ghi rõ; vertical slice chạy được trên thiết bị đích.
- [ ] Scene, prefab, script C#, vật lý 2D/3D, UI, hình ảnh và âm thanh hoạt động nhất quán.
- [ ] Dự án mở và build được từ một bản mã nguồn có thể truy vết; tài nguyên và `.meta` không bị mất tham chiếu.
- [ ] Đã kiểm thử các luồng quan trọng, trạng thái lỗi và dữ liệu lưu; lỗi chặn được giải quyết.
- [ ] Đã đo và đáp ứng mục tiêu hiệu năng, bộ nhớ và thời gian tải trên cấu hình hỗ trợ.
- [ ] Gói phát hành được kiểm tra bằng cách cài thật; cấu hình, quyền sử dụng tài nguyên và thông tin phân phối đã xác nhận.
- [ ] Có đầu mối nhận lỗi, cách phân loại mức độ ưu tiên và kế hoạch vá sau phát hành.

## 11. Câu hỏi ôn tập và bài tập vận dụng

**Câu hỏi 1.** Vì sao một prototype được nhiều người khen “đẹp” vẫn chưa đủ cơ sở để mở rộng sản xuất? Hãy nêu hai bằng chứng về gameplay cần thu thập.

**Câu hỏi 2.** Phân biệt prototype, vertical slice và MVP bằng một ví dụ cụ thể trong game bạn muốn làm. Tại sao vertical slice thường hữu ích trước khi sản xuất nhiều màn?

**Câu hỏi 3.** Một game Unity chạy mượt trong Editor nhưng bị giật trên điện thoại. Bạn cần đo ở đâu, thu thập dữ liệu nào và thử thay đổi gì trước khi quyết định giảm chất lượng hình ảnh?

**Bài tập thực hành.** Thiết kế một game Unity nhỏ có tối đa hai cơ chế gameplay chính. Viết pitch không quá một trang, xác định ba rủi ro cần kiểm chứng, tạo prototype một scene, rồi lập bảng gồm: tính năng tối thiểu, điều kiện nghiệm thu, prefab/script/scene liên quan, bài kiểm thử quan trọng và điều kiện để phát hành bản đầu. Nếu có thể chạy Unity, hãy tạo một bản build độc lập để người khác chơi thử và ghi lại ba quan sát có thể dẫn đến thay đổi thiết kế.

**Tự đối chiếu.** Một phương án đủ tốt sẽ có phạm vi khả thi; giả thuyết quan sát được; phân biệt được “đã chạy trong Editor” với “đã kiểm thử bản build”; lựa chọn thành phần Unity phù hợp; và nêu rõ **bằng chứng** cần có trước mỗi quyết định mở rộng hoặc phát hành. Không có một số màn, số ngày phát triển hay chỉ số FPS cố định áp dụng cho mọi game.
