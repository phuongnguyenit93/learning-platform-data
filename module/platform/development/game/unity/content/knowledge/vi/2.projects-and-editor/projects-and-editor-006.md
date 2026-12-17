# Cấu hình nhập lại domain, scene và vòng lặp phát triển trong Unity

Khi nhấn **Play** trong Unity Editor, dự án không chỉ chạy tiếp từ hình ảnh đang thấy trên màn hình. Editor phải chuẩn bị môi trường thực thi C#, các đối tượng của scene và những hệ thống cần cho một phiên chơi. Những bước này giúp lần chạy mới dễ dự đoán, nhưng cũng có thể khiến nhà phát triển mất nhiều thời gian nếu liên tục sửa mã, vào Play Mode, kiểm tra và thoát ra.

Trong module **GAME_UNITY** – phát triển và phát hành trò chơi bằng Unity – việc hiểu **Domain Reload**, **Scene Reload** và **Enter Play Mode Options** giúp thử nghiệm hành vi C# và MonoBehaviour nhanh hơn mà vẫn kiểm soát trạng thái của scene, GameObject, prefab, vật lý, hình ảnh, âm thanh và tài nguyên. Bài này tập trung vào **vòng lặp phát triển trong Editor**; kết quả vẫn cần được xác minh qua bản build trên thiết bị đích.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích Domain Reload và Scene Reload xử lý những lớp trạng thái nào.
2. So sánh bốn cách bật/tắt hai thao tác và những rủi ro về trạng thái còn sót qua nhiều lượt Play.
3. Cấu hình Enter Play Mode Options cho mục đích thử nghiệm cụ thể.
4. Viết C# đặt lại biến tĩnh, bộ đăng ký sự kiện và trạng thái phiên chơi.
5. Đo thời gian vào Play, xác minh tính lặp lại và phân biệt kiểm thử Editor với kiểm thử bản build.

## 2. Hai lớp trạng thái: domain C# và scene

Hãy xét một game 2D có Player, ba vật phẩm Coin, Door và UI hiển thị số xu đã nhặt. Vị trí Player nằm trong Transform; bộ đếm điểm có thể nằm ở một trường `static` của class C#. Hai loại trạng thái được quản lý khác nhau.

**Domain Reload** là thao tác làm mới môi trường thực thi mã managed C# của Unity Editor khi chuyển sang Play Mode. Khi bật thao tác này, trạng thái tĩnh do script giữ, gồm các trường `static` và nhiều đăng ký sự kiện tĩnh, được khởi tạo lại cùng môi trường script. Tải lại domain có thể tốn thời gian nếu project có nhiều assembly và mã khởi tạo.

**Scene Reload** là thao tác tải lại dữ liệu scene để tạo trạng thái đối tượng phù hợp với phiên chạy. Các GameObject, component, vị trí, liên kết và hành vi khởi tạo trong scene có thể góp phần tạo nên thời gian chờ vào Play.

~~~mermaid
flowchart TD
    A[Edit Mode: sửa script và scene] --> B[Nhấn Play]
    B --> C{Reload Domain?}
    C -- Có --> D[Làm mới môi trường C#]
    C -- Không --> E[Giữ lại trạng thái managed có thể còn từ lượt trước]
    D --> F{Reload Scene?}
    E --> F
    F -- Có --> G[Tải lại trạng thái đối tượng scene]
    F -- Không --> H[Bỏ qua bước tải lại scene]
    G --> I[Chạy phiên game và kiểm thử]
    H --> I
    I --> J[Stop, quan sát, sửa và thử lại]
    J --> A
~~~

Đây là sơ đồ khái niệm, không khẳng định thứ tự callback chi tiết. Cách Unity gọi `Awake`, `OnEnable`, `Start`, `OnDisable` và những callback khác còn phụ thuộc cấu hình, trạng thái đối tượng và phiên bản Unity.

| Loại trạng thái | Ví dụ | Rủi ro cần chú ý |
| --- | --- | --- |
| Trường tĩnh | `static int totalCoins` | Lần Play mới có thể kế thừa bộ đếm cũ nếu tắt Domain Reload. |
| Sự kiện tĩnh | `static event Action ScoreChanged` | Callback từ lượt trước có thể còn, gây xử lý nhiều lần hoặc tham chiếu lỗi. |
| Singleton/cache tĩnh | `GameManager.Instance` | Có thể trỏ đến một component đã bị destroy khi scene thay đổi. |
| Component trong scene | Máu, vị trí Player, trạng thái cửa | Nếu tắt Scene Reload, phải kiểm soát cách giá trị đầu phiên được phục hồi. |
| Vật lý/animation/âm thanh | Velocity, Animator, AudioSource | Phải trở về trạng thái hợp lệ trước khi người chơi bắt đầu thao tác. |
| Dữ liệu lưu ngoài runtime | File save, tiến độ người chơi | Không tự biến mất khi tải lại domain hay scene; cần xử lý riêng. |

Từ “domain” ở đây là miền thực thi C#, **không phải** tên miền website. Scene Reload lúc vào Play cũng khác với thao tác `SceneManager.LoadScene` được game gọi để chuyển màn trong quá trình chơi.

## 3. Cấu hình Enter Play Mode Options

Trong Unity Editor, mở **Edit → Project Settings → Editor**, tìm nhóm **Enter Play Mode Settings** hoặc **Enter Play Mode Options** tùy phiên bản. Một số phiên bản hiển thị tùy chọn bật Enter Play Mode Options rồi cho chọn **Reload Domain** và **Reload Scene**; phiên bản khác có thể hiển thị các chế độ tương đương trong danh sách. Khi không bật cơ chế bỏ qua reload, mặc định phổ biến là Unity tải lại cả domain và scene lúc vào Play.

### Bốn tổ hợp

| Reload Domain | Reload Scene | Đặc điểm và việc cần kiểm soát |
| --- | --- | --- |
| **Bật** | **Bật** | Cơ sở dễ suy luận: làm mới trạng thái C# và scene; thời gian vào Play có thể dài hơn. |
| **Tắt** | **Bật** | Có thể giảm thời gian tải môi trường script; cần tự reset trạng thái `static`, singleton và event. |
| **Bật** | **Tắt** | Có thể giảm thời gian tải scene; phải kiểm tra trạng thái component và logic khởi tạo GameObject. |
| **Tắt** | **Tắt** | Có thể cho vòng lặp nhanh nhất ở một số dự án nhưng đặt yêu cầu cao nhất về khởi tạo lại trạng thái. |

Không có bảo đảm rằng tắt hai thao tác sẽ luôn tăng tốc đáng kể. Chi phí có thể đến từ việc compile code, import asset, khởi tạo plugin, tạo GameObject, nạp tài nguyên hoặc chính logic gameplay.

### Quy trình thay đổi an toàn

1. Lưu scene, xác định phiên bản Unity và ghi lại cấu hình hiện tại.
2. Chọn một scene đại diện cho quá trình phát triển; kiểm tra game chạy đúng với cấu hình cơ sở.
3. Đổi **một** tùy chọn mỗi lần, sau đó Play → Stop → Play mà không sửa script ở giữa.
4. Ghi thời gian chờ, nội dung Console, trạng thái Player, điểm, UI, âm thanh và các callback quan trọng.
5. So sánh qua nhiều lượt Play, sửa lỗi trạng thái trước khi áp dụng chế độ nhanh hơn cho cả nhóm.
6. Khi điều tra lỗi khó tái hiện, quay về cấu hình bật cả hai để có kết quả đối chiếu.

Các tên menu và chi tiết hành vi có thể thay đổi giữa các phiên bản Unity; luôn đối chiếu tài liệu của đúng bản Editor đang dùng khi triển khai một dự án thật.

## 4. Domain Reload và rủi ro trạng thái tĩnh

Với Domain Reload bật, Unity tải lại môi trường C# khi vào Play và thông thường các trường tĩnh trở về trạng thái khởi tạo. Nếu tắt Domain Reload, các trường đó **không mặc nhiên được đặt lại** giữa hai phiên Play liên tiếp.

### 4.1. Lỗi tăng điểm sau mỗi lần Play

~~~csharp
using UnityEngine;

public class CoinCounter : MonoBehaviour
{
    private static int totalCoins;

    public void CollectCoin()
    {
        totalCoins++;
        Debug.Log($"Tổng xu: {totalCoins}");
    }
}
~~~

Giả sử lần Play thứ nhất nhặt ba xu, nên `totalCoins == 3`. Khi Domain Reload tắt và không có hàm reset, lần Play thứ hai có thể bắt đầu từ `3`. Nhặt vật phẩm đầu tiên sẽ thành `4`, mặc dù người chơi mới bắt đầu ván.

Điểm cốt lõi không phải cách hiển thị số, mà là **ai chịu trách nhiệm khởi tạo trạng thái cho mỗi phiên chơi**.

### 4.2. Đặt lại biến và sự kiện tĩnh

Unity cung cấp `RuntimeInitializeOnLoadMethod` với lựa chọn `RuntimeInitializeLoadType.SubsystemRegistration` để chạy một phương thức khi bắt đầu môi trường runtime, kể cả trong tình huống bỏ qua Domain Reload khi vào Play.

~~~csharp
using System;
using UnityEngine;

public static class RunScore
{
    public static int Coins { get; private set; }
    public static event Action<int> CoinsChanged;

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void ResetForPlaySession()
    {
        Coins = 0;
        CoinsChanged = null;
    }

    public static void CollectCoin()
    {
        Coins++;
        CoinsChanged?.Invoke(Coins);
    }
}
~~~

Phương thức `ResetForPlaySession` đưa bộ đếm về `0` và dọn các callback tĩnh được đăng ký ở phiên trước. Khi người chơi nhặt xu, `CollectCoin` tăng điểm và phát sự kiện để các thành phần khác cập nhật giao diện hoặc xử lý điều kiện mở cửa.

**Phạm vi của ví dụ:** Đây là điểm lưu trạng thái của **một ván chơi**, không phải hệ thống save game. Nếu muốn giữ tiến độ sau khi tắt ứng dụng, cần nạp và lưu dữ liệu riêng; không đặt lại dữ liệu bền vững bằng hàm reset ngắn này. `RuntimeInitializeOnLoadMethod` cũng không tự đặt lại mọi trường của mọi component trong scene.

### 4.3. Đăng ký và hủy đăng ký callback

Một nguyên nhân khác của lỗi lặp là đăng ký static event nhiều lần bằng `+=` nhưng không hủy bằng `-=`. Mẫu component dưới đây dùng TextMeshPro để theo dõi bộ đếm:

~~~csharp
using TMPro;
using UnityEngine;

public class CoinCounterView : MonoBehaviour
{
    [SerializeField] private TMP_Text counterText;

    private void OnEnable()
    {
        RunScore.CoinsChanged -= UpdateText;
        RunScore.CoinsChanged += UpdateText;
        UpdateText(RunScore.Coins);
    }

    private void OnDisable()
    {
        RunScore.CoinsChanged -= UpdateText;
    }

    private void UpdateText(int count)
    {
        if (counterText != null)
            counterText.text = $"Xu: {count}";
    }
}
~~~

Gắn component vào đối tượng UI và gán `counterText` trong Inspector. Cặp `OnEnable`/`OnDisable` quản lý đăng ký khi vòng đời component vận hành thông thường. Phép `-=` trước `+=` giúp tránh việc cùng một handler được thêm lặp do một lần bật/đăng ký thừa.

Mẫu trên là điểm xuất phát thích hợp khi **tắt Domain Reload nhưng vẫn bật Scene Reload**. Với **cả hai reload cùng tắt**, phải kiểm tra cách callback vòng đời thực tế được gọi, đồng thời thiết kế một bước khởi tạo phiên tường minh để đăng ký lại listener khi cần. Không tự giả định rằng `OnEnable`, `OnDisable` hoặc `Start` luôn được gọi lại giống lúc tạo mới scene.

Lưu ý thêm: nếu đăng ký một lambda ẩn danh vào event, hãy lưu delegate để có thể hủy chính xác. Viết một lambda mới trong lệnh `-=` không bảo đảm xóa được lambda đã đăng ký trước đó.

### 4.4. Singleton, cache và Unity Object đã bị destroy

Ví dụ thường gặp là `public static GameManager Instance` giữ tham chiếu đến một component của scene cũ. Khi scene được tải lại nhưng domain vẫn giữ nguyên, singleton có thể còn trỏ tới một `UnityEngine.Object` đã bị hủy. Unity có cơ chế so sánh null đặc thù với đối tượng engine đã bị destroy, nên cache phải được quản lý theo vòng đời thực tế.

Cách thiết kế nên cân nhắc:

- Xóa hoặc gán lại singleton tại thời điểm phiên chơi mới được tạo; dọn `Instance` khi đối tượng sở hữu nó bị hủy nếu thích hợp.
- Reset các danh sách, dictionary, cache tĩnh chứa tham chiếu scene object khi bắt đầu phiên.
- Tránh lưu lâu các `Transform`, `Renderer`, `AudioSource` hoặc `MonoBehaviour` từ một scene đã bị thay thế.
- Xác định service nào có chủ đích tồn tại xuyên scene; kiểm soát rõ việc tạo, đăng ký và hủy của chúng.

**Phân biệt với biên dịch script:** Tắt Domain Reload ở tùy chọn vào Play **không vô hiệu hóa mọi cơ chế nạp lại C# của Editor**. Khi sửa script dẫn tới biên dịch assembly hoặc thực hiện một thao tác yêu cầu script reload, Unity vẫn có thể làm mới môi trường script vì một lý do khác. Do đó, kiểm chứng lỗi trạng thái tĩnh bằng chuỗi **Play → Stop → Play không sửa script**; nếu luôn sửa một dòng mã ở giữa, bạn có thể vô tình che mất lỗi.

## 5. Scene Reload và trạng thái của các GameObject

Khi Scene Reload bật, Unity thực hiện công việc tải lại scene thông thường khi vào Play để xây dựng trạng thái đối tượng. Đây là lý do các giá trị đã đặt trong Inspector, các collider, camera, UI và những đối tượng có trong scene thường có điểm xuất phát dễ suy luận hơn.

Khi tắt Scene Reload, Unity bỏ qua phần công việc tải lại scene, vì vậy trạng thái instance và các bước khởi tạo có thể khác một lần nạp scene mới. Tắt Scene Reload có ích ở dự án có scene nặng **nếu** logic game đã biết khởi tạo lại trạng thái một cách chủ động.

### 5.1. Danh sách trạng thái cần làm mới

| Đối tượng/hệ thống | Đầu phiên nên bảo đảm | Ví dụ cách kiểm soát |
| --- | --- | --- |
| Player Transform | Vị trí và hướng quay tại spawn | Đặt lại từ điểm xuất phát được chỉ định. |
| Rigidbody2D/Rigidbody | Vận tốc và trạng thái vật lý thích hợp | Đặt lại theo API vật lý tương ứng với phiên bản Unity. |
| Máu, đạn và điểm | Giá trị mới cho từng ván | Hàm reset của game state, sau đó cập nhật các listener. |
| Coin/Enemy/Door | Trạng thái bật/tắt, đã thu thập, cửa mở | Khôi phục trạng thái hoặc tạo mới prefab theo vòng đời rõ ràng. |
| Animator/hiệu ứng | Trạng thái animation ban đầu | Dừng hoặc reset effect cần thiết khi tạo ván. |
| UI | Điểm, thanh máu, trạng thái nhiệm vụ | Lấy dữ liệu từ game state đã được reset. |
| Âm thanh | Nhạc nền, hiệu ứng, mixer | Xác định cần dừng/phát lại âm thanh nào. |
| Các event listener | Chỉ một subscription hợp lệ cho mỗi consumer | Kiểm tra đăng ký/hủy và khởi tạo lại khi cần. |

Đoạn mã minh họa một component có hàm reset riêng:

~~~csharp
using UnityEngine;

public class PlayerRunState : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxHealth = 3;
    [SerializeField] private Transform spawnPoint;

    public int CurrentHealth { get; private set; }

    public void ResetForNewRun()
    {
        CurrentHealth = maxHealth;

        if (spawnPoint != null)
        {
            transform.SetPositionAndRotation(
                spawnPoint.position,
                spawnPoint.rotation
            );
        }
    }
}
~~~

Trong game thật, một `GameSessionController` hoặc bước bootstrap có thể gọi `ResetForNewRun()` khi bắt đầu ván mới. Các hệ thống khác cần có hàm reset tương đương hoặc lấy trạng thái mới từ game state chung. Mã trên **chưa reset vận tốc rigidbody**, animation hay input; nếu nhân vật dùng vật lý, cần bổ sung xử lý tương ứng với cơ chế di chuyển và API Unity đang sử dụng.

### 5.2. Tách khởi tạo tham chiếu khỏi khởi tạo phiên

Để mã dễ kiểm thử khi thay đổi cấu hình reload, nên phân biệt:

1. **Thiết lập phụ thuộc:** tìm hoặc nhận tham chiếu đến các component khác; ví dụ gán `Rigidbody2D` hay `AudioSource`.
2. **Khởi tạo phiên:** đặt lại máu, vị trí, điểm số, trạng thái nhiệm vụ và giao diện mỗi khi có ván mới.
3. **Quản lý vòng đời:** đăng ký/hủy sự kiện, bật/tắt input hoặc hiệu ứng khi GameObject có thay đổi.
4. **Khởi tạo một lần:** thiết lập service và tài nguyên thực sự cần tồn tại trong một vòng đời ứng dụng dài hơn.

`Awake`, `OnEnable` và `Start` vẫn hữu ích nhưng không nên là nơi **duy nhất** chứa logic “bắt đầu ván mới” nếu dự án chủ động bỏ qua scene reload. Một phương thức `StartNewRun` riêng, được gọi từ luồng bắt đầu chơi, thường dễ quan sát và kiểm thử hơn.

### 5.3. Những điều cần kiểm tra khi tắt Scene Reload

- Dữ liệu nhìn thấy trong Inspector khi Play có đúng trạng thái thiết kế hay không; giá trị runtime không mặc nhiên là cấu hình lưu bền vững cho scene.
- Đối tượng tạo bởi `Instantiate`, hủy bằng `Destroy` hoặc giữ xuyên scene bằng `DontDestroyOnLoad` có được quản lý đúng vòng đời hay không.
- Các prefab động có dùng đúng tham chiếu đến asset, không giữ đối tượng cũ ngoài ý muốn.
- Camera, Animator, physics, UI, AudioSource có trạng thái hợp lệ ngay ở những frame đầu hay không.
- Các callback vòng đời có thực sự chạy theo giả định của script hay không. Khi chưa chắc, hãy log thời điểm gọi và thử nghiệm theo đúng phiên bản Unity.

Không thể kết luận toàn bộ hành vi chỉ từ hai ô tùy chọn. Một dự án có hệ thống bootstrap, package, script thực thi trong Editor hoặc cách tải asset riêng có thể cần bước xử lý bổ sung.

## 6. Chọn cấu hình theo mục tiêu

| Tình huống | Cấu hình khởi đầu hợp lý | Lý do |
| --- | --- | --- |
| Dự án mới, chưa có cơ chế reset rõ | Bật cả Domain và Scene Reload | Có điểm tham chiếu đáng tin để phát hiện lỗi gameplay. |
| Nhiều script, scene tương đối nhẹ | Thử tắt Domain Reload | Tiết kiệm phần thời gian tải script nếu các trạng thái tĩnh đã được kiểm soát. |
| Scene có nhiều đối tượng, mã reset instance rõ ràng | Thử tắt Scene Reload | Giảm phần thời gian tải scene, nhưng phải kiểm tra trạng thái component. |
| Dự án có bootstrap và test lặp tốt | Có thể thử tắt cả hai | Đổi tốc độ lấy trách nhiệm quản lý toàn bộ trạng thái của phiên. |
| Đang truy một lỗi không ổn định | So sánh với cấu hình bật cả hai | Dùng làm mốc đối chiếu để tìm trạng thái còn sót. |
| Kiểm thử phát hành | Kiểm tra build trên thiết bị đích | Enter Play Mode Options chỉ chi phối thao tác trong Editor, không bảo đảm Player hoạt động đúng. |

Một cấu hình có thời gian vào Play thấp chưa chắc cho **vòng lặp phát triển** ngắn nhất nếu lỗi xuất hiện sau nhiều lần chạy. Cần tính thời gian từ khi sửa code đến khi có một kết quả kiểm thử đủ tin cậy.

## 7. Đo vòng lặp phát triển, không chỉ đo thời gian Play

Vòng lặp hiệu quả có đầu vào nhỏ, bước kiểm tra rõ và kết quả có thể tái lập.

~~~mermaid
flowchart LR
    A[Chọn một thay đổi cụ thể] --> B[Sửa script/prefab/scene]
    B --> C[Biên dịch, kiểm tra Console]
    C --> D[Play với cấu hình đã biết]
    D --> E[Thực hiện ca kiểm thử]
    E --> F{Đúng mục tiêu?}
    F -- Không --> G[Ghi lỗi và tìm nguyên nhân]
    G --> B
    F -- Có --> H[Stop, kiểm tra trạng thái, lưu]
    H --> A
~~~

### 7.1. Phương pháp đo thời gian vào Play

1. Chọn cùng một scene, phiên bản Editor, máy và điều kiện chạy.
2. Đợi quá trình compile và import asset hoàn tất; không sửa script giữa các lượt.
3. Ghi thời điểm nhấn Play và thời điểm gameplay **sẵn sàng nhận input**. Chỉ nhìn nút Play đổi màu có thể chưa phản ánh toàn bộ quá trình khởi tạo.
4. Thực hiện cùng một chuỗi hành động: di chuyển, nhặt xu, mở cửa, chuyển màn nếu có.
5. Stop và lặp lại ít nhất vài lần; ghi cả thời gian và sự khác biệt về kết quả gameplay.
6. Đổi từng cấu hình, lặp lại cùng phép thử để so sánh công bằng.

Biểu mẫu có thể dùng:

| Reload Domain / Scene | Lượt 1 | Lượt 2 | Lượt 3 | Trạng thái có nhất quán? |
| --- | --- | --- | --- | --- |
| Bật / Bật | … giây | … giây | … giây | … |
| Tắt / Bật | … giây | … giây | … giây | … |
| Bật / Tắt | … giây | … giây | … giây | … |
| Tắt / Tắt | … giây | … giây | … giây | … |

Các dấu **…** là nơi người học điền **số liệu tự đo**, không phải benchmark của Unity. Nếu thời gian chờ cao, nên xem thêm công cụ chẩn đoán của Unity để phân biệt compile, import, script startup, scene initialization và công việc từ plugin; không mặc định mọi chậm trễ là do reload.

### 7.2. Giảm chi phí thử nghiệm mà không mất độ chính xác

- Tạo scene thử nhỏ cho một cơ chế vật lý, UI hoặc điều khiển cụ thể, rồi kiểm thử lại khi tích hợp vào scene chính.
- Tránh đưa công việc nạp asset nặng hoặc duyệt toàn bộ GameObject vào bước khởi tạo mỗi lần Play nếu không cần thiết.
- Dùng prefab cho đối tượng lặp lại, ScriptableObject cho dữ liệu cấu hình phù hợp; chúng không tự thay thế việc reset trạng thái runtime.
- Ghi Console ngắn gọn để kiểm tra điểm bắt đầu phiên, số event đăng ký và thứ tự khởi tạo; bỏ log ồn khi không còn cần.
- Ghi cả cài đặt reload và thiết bị/Editor khi báo lỗi để người khác có thể tái hiện.
- Tạo build định kỳ để xác nhận input, đồ họa, âm thanh, tài nguyên và hiệu năng trên thiết bị đích.

### 7.3. Enter Play Mode khác script compilation và build

Phân biệt ba việc:

1. **Enter Play Mode:** bắt đầu một phiên thử trong Editor, áp dụng tùy chọn reload.
2. **Script compilation/assembly reload:** xảy ra khi có thay đổi mã hoặc những thao tác đòi hỏi Unity biên dịch/tải lại assembly; không được loại bỏ hoàn toàn bằng Enter Play Mode Options.
3. **Build & Run:** đóng gói game để chạy như một ứng dụng độc lập trên PC, Android, iOS hoặc nền tảng khác; hành vi khởi động, tài nguyên và hiệu năng phải được kiểm thử riêng.

Tắt Domain Reload trong Editor không có nghĩa ứng dụng phát hành sẽ tự giữ bộ nhớ C# qua hai lần đóng và mở ứng dụng. Ngược lại, việc một game chạy đúng trong Editor cũng không bảo đảm các scene, shader, texture, audio và asset cần thiết đã được đưa đúng vào bản build.

## 8. Chẩn đoán những lỗi thường gặp

### Trường hợp A: điểm khởi đầu tăng sau mỗi lượt Play

**Dấu hiệu:** Play lần đầu có `0` xu, lần hai có `3` và lần ba có `6`.

**Nghi ngờ:** một trường `static` giữ số đếm vì Domain Reload tắt, không có reset đầu phiên.

**Cách kiểm tra:** Play/Stop nhiều lần mà không sửa mã, log biến tĩnh tại đầu phiên; thêm reset với `SubsystemRegistration`, rồi thử lại.

### Trường hợp B: một sự kiện được xử lý nhiều lần

**Dấu hiệu:** nhặt một xu nhưng UI cập nhật hai lần hoặc tiếng nhặt xu phát lặp, nhất là sau nhiều lượt Play.

**Nghi ngờ:** đăng ký event tĩnh bị tích lũy, cùng một listener đăng ký nhiều lần, hoặc nhiều GameObject cùng lắng nghe ngoài ý định.

**Cách kiểm tra:** log điểm đăng ký, hủy đăng ký và số lần callback; làm sạch event ở đầu phiên, dùng đăng ký/hủy đối xứng và kiểm tra vòng đời khi Scene Reload tắt.

### Trường hợp C: Player hoặc cửa bắt đầu ở trạng thái cũ

**Dấu hiệu:** vị trí Player, trạng thái mở cửa, máu hoặc animation không giống cấu hình mới bắt đầu.

**Nghi ngờ:** Scene Reload tắt nhưng game không đặt lại đủ trạng thái instance; hoặc state được giữ trong một service xuyên scene.

**Cách kiểm tra:** so sánh với Scene Reload bật; thêm bước `ResetForNewRun` cho đối tượng liên quan; đối chiếu Transform, vật lý, Animator, UI, audio và các prefab sinh động.

### Trường hợp D: sửa script một lần thì lỗi biến mất

**Dấu hiệu:** lỗi chỉ xuất hiện khi liên tiếp Play/Stop, nhưng hết sau khi sửa một dòng code.

**Nghi ngờ:** việc biên dịch và reload assembly đã vô tình làm mới trạng thái managed, khiến lỗi Domain Reload tắt bị che.

**Cách kiểm tra:** tái hiện trong chuỗi Play → Stop → Play không sửa script; sau đó mới so sánh với lần có biên dịch.

### Trường hợp E: chạy trong Editor đúng nhưng bản build sai

**Dấu hiệu:** bản build độc lập thiếu tham chiếu, mất tài nguyên, hiển thị UI sai hoặc không nhận input.

**Nghi ngờ:** project dựa vào trạng thái tồn tại trong Editor; scene chưa nằm trong danh sách build; asset chỉ được tìm thấy trong Editor; cách khởi tạo, input hoặc nền tảng đích khác.

**Cách kiểm tra:** kiểm tra danh sách scene build, cấu hình Player, tài nguyên và log thực tế trên thiết bị. Đừng coi việc thay đổi Enter Play Mode Options là đủ để xử lý lỗi của bản phát hành.

## 9. Bài thực hành xuyên suốt: Player nhặt ba xu mở cửa

Tạo một project Unity 2D nhỏ với một scene gồm Player, ba prefab Coin có Collider2D dạng trigger, một Door và một UI hiển thị tiến độ `0/3`. Chọn cơ chế di chuyển phù hợp với hệ input đang dùng. Đặt một sự kiện mở cửa khi bộ đếm đạt ba; sử dụng `RunScore` và `CoinCounterView` ở ví dụ trên hoặc cơ chế tương đương.

**Dữ kiện kiểm thử:**

- Đầu mỗi phiên chơi: `0/3` xu, Player tại spawn, Door đóng.
- Mỗi coin chỉ tăng bộ đếm **một lần**.
- Sau coin thứ ba: UI hiển thị `3/3`, Door mở **một lần**.
- Khi Stop và Play lại: người chơi bắt đầu một ván mới với cùng trạng thái ban đầu.
- Phép thử phải chạy ít nhất ba lượt Play/Stop **không chỉnh sửa script** giữa các lượt.

Với từng tổ hợp cấu hình:

1. Ghi thời gian từ nhấn Play đến khi nhận input.
2. Ghi số xu và vị trí Player ở thời điểm đầu phiên.
3. Nhặt một xu; ghi số callback và thay đổi trên UI.
4. Stop, Play lại mà không biên dịch code; kiểm tra lần hai và lần ba.
5. Nếu sai, xác định đó là biến tĩnh, event, tham chiếu object hay trạng thái scene; thêm logic reset cụ thể.
6. Sau khi thành công trong Editor, tạo bản build độc lập và chạy từ lúc mở ứng dụng mới để kiểm tra luồng chơi thật.

Biểu mẫu kết quả:

| Ca kiểm thử | Kết quả mong đợi | Kết quả quan sát |
| --- | --- | --- |
| Play lần 1 | `0/3`; Player tại spawn; Door đóng | … |
| Play lần 2, không sửa code | Vẫn `0/3`; Player tại spawn; Door đóng | … |
| Nhặt một coin | `1/3`, callback cập nhật một lần | … |
| Nhặt đủ ba coin | `3/3`, cửa mở đúng một lần | … |
| Play lần 3 | Không tích lũy trạng thái hoặc event ngoài dự tính | … |
| Chạy bản build | Bắt đầu từ trạng thái khởi tạo thiết kế | … |

Khi thử cả hai reload tắt, người học cần kiểm tra liệu cơ chế khởi tạo và đăng ký listener có thực sự được gọi cho mỗi phiên hay không; chỉ dùng `OnEnable`/`Start` mà không kiểm chứng hành vi thực tế có thể làm bài thử sai.

## 10. Checklist vận dụng cho dự án Unity

- [ ] Xác định phiên bản Unity Editor, scene đại diện và trạng thái Enter Play Mode Options.
- [ ] Đo được thời gian vào Play trước khi tối ưu.
- [ ] Thống kê những trường `static`, singleton, cache và sự kiện tĩnh có thể giữ trạng thái.
- [ ] Có điểm reset trạng thái tĩnh ở đầu phiên, được kiểm thử qua nhiều lần Play.
- [ ] Đăng ký và hủy listener rõ ràng; không có callback tích lũy ngoài mong muốn.
- [ ] Khởi tạo lại các trạng thái của Player, physics, UI, Animator, AudioSource và prefab đúng vòng đời.
- [ ] Kiểm tra Play/Stop nhiều lần không chỉnh sửa script.
- [ ] Ghi cấu hình reload trong báo cáo lỗi để người khác tái hiện.
- [ ] Chạy thử bản build trên thiết bị đích trước khi kết luận tính năng hoàn thành.

## 11. Câu hỏi ôn tập và vận dụng

**Câu hỏi 1.** Domain Reload khác Scene Reload ở điểm nào? Cho một ví dụ trạng thái thuộc mỗi loại.

**Câu hỏi 2.** Một biến `static` đếm mạng của Player không trở về giá trị mặc định sau khi Stop và Play lại. Bạn sửa bằng cách nào và thử ra sao để chứng minh đã hết lỗi?

**Câu hỏi 3.** Event nhặt xu kích hoạt tiếng động ba lần sau nhiều lượt Play. Hãy nêu hai nguyên nhân khả dĩ và phép thử để phân biệt.

**Câu hỏi 4.** Vì sao một cấu hình vào Play nhanh nhất chưa chắc là cấu hình giúp nhóm phát triển nhanh nhất?

**Bài tập:** Thực hiện bảng thử bốn tổ hợp Domain Reload/Scene Reload với game nhặt xu ở mục 9. Chủ động tạo lỗi lưu bộ đếm `static` và quan sát sai khác, sửa bằng phương thức reset, rồi đo lại. Nếu tắt Scene Reload, bổ sung cơ chế khởi tạo phiên cho Player và UI; kiểm tra cả ba lượt Play/Stop. Cuối cùng so sánh kết quả trong Editor với một bản build chạy độc lập.

**Tự đối chiếu:** Bài thực hành đạt yêu cầu khi nêu rõ cấu hình, cách tái hiện, số liệu đo thực tế, trạng thái đầu phiên nhất quán và cách xử lý event không tích lũy. Việc giảm thời gian khởi động chỉ có ý nghĩa khi gameplay vẫn đúng, có thể lặp lại kết quả và không phụ thuộc vào trạng thái vô tình lưu trong Editor.
