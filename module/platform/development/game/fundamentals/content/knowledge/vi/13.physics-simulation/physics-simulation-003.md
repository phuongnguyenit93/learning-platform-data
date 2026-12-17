# Phân biệt vật thể tĩnh, động và động học

> **Trọng tâm bài học:** Phân biệt static, dynamic và kinematic bằng quyền quyết định chuyển động, không bằng việc một vật đang đứng yên hay di chuyển. **Nguyên tắc cốt lõi:** Chọn loại body theo luật chơi, giao quyền ghi pose chính cho một hệ thống và kiểm chứng hợp đồng tiếp xúc của đúng engine/version trước khi ghép vào màn chơi.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân loại nền, hộp đẩy, bệ chuyển động, cửa và vùng cảm biến theo yêu cầu gameplay thay vì theo vận tốc tức thời.
- Phân biệt chuyển động do lực, xung lực và chuyển động do mã lệnh quy định.
- Tính vận tốc, vị trí sau một tick bán ẩn và dự đoán phía được phép nhận phản ứng tiếp xúc.
- Chọn cách điều khiển cho nền di chuyển, hộp đẩy, cửa và nhân vật; chỉ ra quyết định bổ sung ngoài body type.
- Đối chiếu API 2D/3D và version tài liệu để ghi được ma trận tương tác, cách di chuyển và điều kiện phát sự kiện.
- Chạy mô hình đồ chơi, đối chiếu assertion và kiểm chứng trường hợp chuyển loại, đầu vào sai, tiếp xúc đang rời xa.

## Bối cảnh và phạm vi

Trong mô phỏng vật lý của trò chơi, hai chiếc hộp có cùng hình ảnh và cùng hình va chạm vẫn có thể cư xử hoàn toàn khác nhau. Một chiếc không nhúc nhích khi bị đẩy, một chiếc lăn đi, chiếc còn lại cứ theo đúng quỹ đạo do màn chơi quy định. Khác biệt quan trọng không nằm ở hình ảnh mà ở **quyền quyết định chuyển động của vật thể**.

Bài dùng bối cảnh nguyên mẫu trò chơi giải đố: nền cố định, xe hộp đồ chơi và một bệ chuyển động theo kịch bản. Đây không phải hướng dẫn mô phỏng kỹ thuật ngoài đời. Các công thức đơn giản hóa nhằm giải thích quyết định lập trình gameplay, không thay thế bộ giải vật lý hoàn chỉnh.

**Kiến thức nên có:** tọa độ, vận tốc, gia tốc, vòng lặp cập nhật và khái niệm va chạm cơ bản. Ví dụ chạy bằng JavaScript trên Node.js, không cần engine hay thư viện ngoài.

## 1. Ba câu hỏi trước khi chọn loại vật thể

Trước khi đặt thuộc tính `bodyType`, hãy viết câu trả lời cho ba câu hỏi:

1. Vật này có cần tự đổi vị trí hoặc góc quay trong quá trình chơi không?
2. Nếu vật khác đẩy hoặc va vào nó, nó có cần đổi chuyển động theo kết quả vật lý không?
3. Khi kịch bản và tiếp xúc mâu thuẫn, bên nào được quyền quyết định kết quả cuối?

Ví dụ cùng một khối hình vuông:

| Vai trò trong màn chơi | Yêu cầu thiết kế | Lựa chọn khởi đầu |
|---|---|---|
| Gạch nền cố định | Chặn xe hộp, không đổi vị trí | Tĩnh, static |
| Hộp người chơi có thể đẩy | Có quán tính, có thể bị vật khác đẩy | Động, dynamic |
| Bệ nâng theo đường đã định | Đi đúng lịch trình, không bị hộp làm lệch đường | Động học, kinematic hoặc loại tương đương của engine |

Đây là lựa chọn khởi đầu, không phải luật gắn cứng cho mọi vật thể có tên tương tự. Một cửa tự động có thể đi theo kịch bản; một cửa bản lề để người chơi đẩy lại cần mô phỏng động kèm ràng buộc. **Vai trò và cách điều khiển** quyết định loại, không phải danh từ “cửa”.

### Phân biệt ba thành phần dễ bị gộp làm một

- **Body:** trạng thái chuyển động và chính sách mô phỏng, chẳng hạn khối lượng và vận tốc.
- **Collider/shape:** hình dùng để kiểm tra giao nhau hoặc tạo tiếp xúc. Hình này không bắt buộc trùng chính xác với sprite hay mesh.
- **Đối tượng hiển thị:** sprite, mesh, animation, hiệu ứng. Một bông hoa có thể đung đưa bằng shader trong khi collider gốc vẫn cố định.

Bật chế độ trigger/sensor là một quyết định khác: phát hiện đi vào vùng không đồng nghĩa với tạo phản ứng đẩy tách. Body động cũng có thể mang shape cảm biến nếu engine hỗ trợ. Không suy ra “static = không có collider” hay “kinematic = trigger”.

## 2. Vật thể tĩnh: làm mốc cố định của thế giới

Vật thể **tĩnh** không được bộ tích phân di chuyển vì trọng lực, lực hay vận tốc vật lý thông thường. Trong nguyên mẫu giải đố, nền nhà và các mép tường cố định là những ví dụ rõ nhất. Bộ giải có thể thay đổi vận tốc của hộp động để hộp không xuyên nền, nhưng không đẩy nền lùi lại.

Từ “tĩnh” mô tả cách tham gia mô phỏng, không phải lệnh cấm tuyệt đối thay đổi tọa độ bằng mọi API. Khi nạp màn chơi, dựng lại bản đồ hoặc đặt một khối nền sang vị trí khác, engine có thể cho phép cập nhật pose. Tuy nhiên, **di chuyển một static body mỗi tick không phải lựa chọn mặc định cho nền chuyển động**: cập nhật này có thể mang nghĩa dịch chuyển tức thời, không tạo vận tốc bề mặt như mong đợi và có chi phí cập nhật tiếp xúc.

Một cách nghĩ hữu ích: nền là điều kiện biên của bài toán. Khi xe hộp đụng nền, bộ giải sửa xe hộp để đáp ứng điều kiện ấy. Nền không cần khối lượng cực lớn để “thắng” xe hộp; nó đã thuộc một chính sách khác.

### Khi nào không nên dùng static?

- Bệ phải đưa hộp đi cùng bằng chuyển động bề mặt.
- Cánh cửa cần được đẩy mở bằng lực.
- Đối tượng đang được cầm kéo liên tục qua màn chơi.
- Vật thể cần có quán tính và trao đổi chuyển động với vật khác.

Đừng biến một đối tượng đang chuyển động thành static chỉ để giảm chi phí trước khi đo đạc. Mất tiếp xúc đúng hoặc phải bổ sung nhiều mã sửa lỗi thường tốn hơn phần tối ưu tưởng tượng.

## 3. Vật thể động: bộ giải quyết định chuyển động từ tương tác

Vật thể **động** được mô phỏng với khối lượng hữu hạn, vận tốc và các tác động như lực, trọng lực, xung lực và tiếp xúc. Hộp đồ chơi trượt, bóng cao su và các mảnh ghép có thể đẩy là các ví dụ quen thuộc.

Trong mô hình tịnh tiến đơn giản:

\[
\mathbf a = \frac{\mathbf F}{m},\qquad
\mathbf v_{n+1}=\mathbf v_n+\mathbf a\Delta t,\qquad
\mathbf x_{n+1}=\mathbf x_n+\mathbf v_{n+1}\Delta t.
\]

Đây là dạng Euler bán ẩn dùng để giải thích ví dụ, không phải cam kết mọi engine chỉ dùng đúng ba dòng trên. Bộ giải thực còn xét ràng buộc, quay, tiếp xúc, bước con và các hiệu chỉnh khác.

Với một xung lực \(\mathbf J\):

\[
\Delta\mathbf v=\frac{\mathbf J}{m}.
\]

**Lực** tác dụng trong một khoảng thời gian; **xung lực** thay đổi động lượng trong một sự kiện. Giữ nút quạt đẩy hộp có thể được mô hình hóa bằng lực liên tục. Một cú bật ngắn trong trò chơi có thể dùng xung lực. Không nhân thêm `deltaTime` tùy tiện nếu API đã nhận xung lực.

Ví dụ độc lập, bỏ qua mọi lực khác: hộp có khối lượng `2 kg`, bắt đầu đứng yên, nhận lực `4 N` trong một tick `0,1 s`. Khi đó gia tốc là `2 m/s²`, vận tốc cuối tick `0,2 m/s`, dịch chuyển bán ẩn `0,02 m`. Khối lượng `4 kg` nhận cùng lực chỉ tăng vận tốc `0,1 m/s` trong tick ấy.

### Đứng yên không làm vật thể động trở thành tĩnh

Một hộp động nằm trên bàn có thể có vận tốc bằng 0. Nó vẫn có quyền bị đẩy ở tick sau. Engine còn có thể cho một body động “ngủ” khi không còn cần giải liên tục. Ngủ là trạng thái tối ưu mô phỏng, không phải loại body thứ tư và cũng không đồng nghĩa static.

Tương tự:

- Tắt trọng lực không biến dynamic thành kinematic.
- Khóa quay không biến dynamic thành static.
- Khối lượng lớn không biến dynamic thành “không thể bị đẩy”.
- Gán vận tốc cho dynamic không đổi nó thành kinematic. Tiếp xúc vẫn có thể sửa vận tốc nếu cấu hình cho phép.

### Ai nên ghi tọa độ?

Với một body động thông thường, mã gameplay gửi ý định bằng lực, xung lực, vận tốc mục tiêu qua bộ điều khiển hoặc API chuyên dụng; mô phỏng trả lại pose để hiển thị. Nếu animation ghi transform trong khi solver cũng cập nhật cùng body, hai hệ thống có thể liên tục giành quyền điều khiển. Hậu quả thường là rung, xuyên hoặc vận tốc bị xóa đột ngột.

Điều đó không có nghĩa không bao giờ được đặt trực tiếp pose. Hồi sinh, nạp checkpoint và dịch chuyển tức thời là các nhu cầu hợp lệ. Hãy coi chúng là thao tác có chủ đích: chọn thời điểm, kiểm tra vị trí đến, quyết định giữ hay xóa vận tốc và xử lý trạng thái tiếp xúc theo API của engine.

## 4. Vật thể động học: mã lệnh quy định chuyển động

Vật thể **động học** trong ngữ cảnh này là body chuyển động theo vận tốc, đích hoặc quỹ đạo do chương trình/animation đặt, thay vì nhận chuyển động từ lực của các vật khác. Bệ trong màn chơi có thể giữ đúng tốc độ `1 m/s` dù trên đó có một hay nhiều hộp. Nó vẫn có thể ảnh hưởng lên body động khi tạo tiếp xúc, nhưng hộp không được tự ý đẩy bệ lệch khỏi quỹ đạo.

Đừng hiểu “động học” là “một vật không cần va chạm” hoặc “một vật động với khối lượng bằng 0”. Đó là **hợp đồng điều khiển**. Các tên lớp như `CharacterBody2D`, `AnimatableBody2D`, `Rigidbody` có cấu hình kinematic biểu diễn những hợp đồng khác nhau, không phải các tên thay thế hoàn toàn cho nhau.

### Lựa chọn quỹ đạo không tự giải quyết chuyện bị chặn

Giả sử bệ đi ngang và phía trước có một tường tĩnh. Có ít nhất ba luật gameplay hợp lý:

1. Bệ dừng tại tường và chờ.
2. Bệ đổi chiều trước khi chạm tường.
3. Quỹ đạo đã được thiết kế không đi vào tường; nếu giao nhau thì đó là lỗi màn chơi.

Không được mặc định từ “kinematic” rằng engine sẽ tự chọn luật thứ nhất. Một số cấu hình không tạo phản ứng vật lý giữa kinematic và static. Bộ điều khiển có thể phải cast/sweep hình, tính quãng đường hợp lệ, rồi gửi chuyển động đã giới hạn. Khi đó **chương trình dùng kết quả truy vấn để chọn chuyển động**; không phải lực va chạm làm đổi quỹ đạo của kinematic.

### Nền di chuyển và người đứng trên nền

Để người chơi đứng yên tương đối với bệ, hệ thống phải có cách truyền chuyển động của bề mặt. Tùy kiến trúc, điều này đến từ tiếp xúc/ma sát, thông tin vận tốc nền trong controller, hoặc một quy tắc chuyển động tương đối riêng. Chỉ gán hình ảnh người chơi làm con của bệ không phải giải pháp vật lý tổng quát.

Hãy đặt rõ hai vận tốc:

- Vận tốc theo thế giới: bệ đi phải `1 m/s`, người chơi đi cùng bệ cũng có phần vận tốc này.
- Vận tốc tương đối với bệ: người chơi đang đứng yên tương đối có giá trị 0.

Nếu controller vừa tự cộng vận tốc nền, vừa nhận đầy đủ chuyển động ấy từ một cơ chế khác, nhân vật có thể bị cộng hai lần và trượt đi nhanh hơn bệ. Ngược lại, đặt lại vận tốc thế giới bằng 0 mỗi tick dễ xóa phần vận tốc nền cần thiết.

## 5. Bảng so sánh theo quyền điều khiển

Bảng sau là mô hình tư duy của bài, không phải ma trận API áp dụng nguyên xi cho mọi engine.

| Câu hỏi | Tĩnh | Động | Động học |
|---|---|---|---|
| Ai quyết định chuyển động bình thường? | Không có chuyển động được tích phân | Mô phỏng từ trạng thái, tác động và ràng buộc | Mã lệnh/controller/animation quy định |
| Lực thông thường có làm đổi vận tốc không? | Không | Có, theo khối lượng và cấu hình | Không theo cơ chế lực thông thường |
| Tiếp xúc có được phép đổi chuyển động của chính nó không? | Không | Có | Không theo phản hồi lực thông thường; controller có thể tự giới hạn đường đi |
| Có thể ảnh hưởng body động không? | Có thể làm mốc chặn/đỡ | Có thể trao đổi phản ứng với body động khác | Có thể đẩy/đỡ theo chuyển động đã quy định |
| Khối lượng để nhận phản ứng? | Không dùng khối lượng hữu hạn như dynamic | Khối lượng dương hữu hạn | Không dùng khối lượng hữu hạn để tiếp xúc đẩy lệch quỹ đạo |
| Ví dụ phù hợp | Nền cố định | Hộp có thể đẩy | Bệ theo đường định sẵn |
| Hiểu lầm thường gặp | “Không được đổi pose bằng bất kỳ cách nào” | “Đứng yên là static” | “Tự bị mọi tường chặn lại” |

### Vì sao có lúc thấy `mass = 0`?

Bộ giải thường dùng **khối lượng nghịch đảo** \(w=1/m\) để tính phản ứng. Trong mô hình của bài:

\[
w = \begin{cases}
1/m & \text{nếu là dynamic, }m>0,\\
0 & \text{nếu là static hoặc kinematic.}
\end{cases}
\]

`w = 0` nghĩa là không phân bổ thay đổi chuyển động do xung lực cho body đó. Nó không bảo bạn lấy `1 / 0` trong mã ứng dụng. Không dùng `Infinity` hoặc khối lượng âm để giả lập loại body nếu API đã có kiểu rõ ràng.

Khi A và B là hai body động, hiệu chỉnh tiếp xúc có thể được chia theo hai khối lượng nghịch đảo. Nếu chỉ A là dynamic, A nhận toàn bộ hiệu chỉnh trong mô hình đơn giản. Nếu cả hai có `w = 0`, không có phía nào nhận phản ứng kiểu này; phải dựa vào hợp đồng của engine/controller hoặc sửa nội dung màn chơi.

## 6. Kiểm tra tài liệu engine thay vì đoán theo tên

### Box2D: một ma trận cụ thể, không phải định luật chung

Tài liệu Box2D 3.2 mô tả static không được mô phỏng di chuyển; kinematic di chuyển theo vận tốc do người dùng đặt; dynamic có khối lượng dương và được mô phỏng từ lực. Các cặp không có dynamic, gồm static–static, static–kinematic và kinematic–kinematic, không tạo va chạm theo chính sách body types được tài liệu mô tả. Dynamic có thể va chạm với cả ba loại. Tất nhiên cấu hình shape, lọc và cảm biến vẫn ảnh hưởng việc tương tác cụ thể. Xem [Box2D: Simulation, Body types](https://box2d.org/documentation/md_simulation.html) và [Box2D: Body API](https://box2d.org/documentation/group__body.html).

Không chuyển ma trận này thành kết luận “mọi engine đều bỏ qua static–kinematic”. Các API 2D và 3D, chế độ phát sự kiện, truy vấn và character controller có thể có quy tắc khác. Cũng không suy từ “không có phản ứng chặn” sang “không thể truy vấn giao nhau”. Query và contact response là hai việc khác nhau.

### Unity: phân biệt yêu cầu di chuyển với teleport

Trong tài liệu Unity 6000.0 cho `Rigidbody` 3D, `MovePosition` phục vụ di chuyển kinematic và tôn trọng thiết lập interpolation; ví dụ được gọi trong `FixedUpdate`. Tài liệu phân biệt cách này với dùng `Rigidbody.position` để teleport. Đây là chỉ dẫn cho API/version đó, không phải bảo đảm body sẽ tự dừng trước mọi chướng ngại và cũng không phải mã cho `Rigidbody2D`. Xem [Unity: Rigidbody.MovePosition](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/rigidbody/moveposition).

### Godot: lớp chuyên dụng cho bệ có animation

Godot 4.5 có `AnimatableBody2D`: ngoại lực và tiếp xúc không di chuyển chính body; khi nó được di chuyển, engine ước lượng vận tốc để ảnh hưởng body khác. Thuộc tính `sync_to_physics` hỗ trợ đồng bộ chuyển động theo khung vật lý. Tài liệu cũng nêu không dùng chế độ ấy cùng `move_and_collide()`. Đây là ví dụ vì sao cần đọc hợp đồng lớp, không chỉ nhìn chữ “Body”. Xem [Godot 4.5: AnimatableBody2D](https://docs.godotengine.org/en/4.5/classes/class_animatablebody2d.html).

**Thói quen khi chuyển engine:** ghi lại version, loại API 2D/3D, cách gửi chuyển động, cặp body tạo tiếp xúc và cách nhận sự kiện. Kiểm tra trong một scene tối thiểu trước khi ghép vào màn chơi lớn.

## 7. Luồng cập nhật hợp lý trong một nguyên mẫu

```mermaid
flowchart TD
    A[Đọc ý định người chơi và kịch bản] --> B[Tick vật lý cố định]
    B --> C[Gửi lực hoặc xung lực cho dynamic]
    B --> D[Tính chuyển động hợp lệ của kinematic]
    B --> E[Giữ static làm hình học cố định]
    C --> F[Tích phân và giải tiếp xúc theo engine]
    D --> F
    E --> F
    F --> G[Đọc trạng thái vật lý mới]
    G --> H[Nội suy pose để hiển thị nếu cần]
    H --> A
```

Trong thiết kế này, logic không dùng pose đã nội suy của hình ảnh làm nguồn chân lý để tính tick vật lý kế tiếp. Nếu render chạy `144 FPS` còn vật lý chạy `60 Hz`, một khung hiển thị có thể không chứa tick vật lý nào hoặc chứa nhiều tick. Chuyển động kinematic cần đi theo **thời gian mô phỏng** và lịch cập nhật tương ứng, không theo số khung hình được vẽ.

Ví dụ bệ có tốc độ `1,2 m/s`, tick `1/60 s`: yêu cầu dịch chuyển mỗi tick là `0,02 m`. Không đặt `0,02 m` cho mỗi render frame; cách đó sẽ làm tốc độ phụ thuộc FPS. Nếu đang tạm dừng mô phỏng, đừng tăng thời gian quỹ đạo của bệ bằng đồng hồ render trừ khi đó là chủ ý thiết kế.

Một trình tự thực dụng cho mỗi tick:

1. Chốt ý định đầu vào và sự kiện thay đổi loại body.
2. Tính mục tiêu kinematic; nếu gameplay yêu cầu, truy vấn đường đi trước khi gửi lệnh.
3. Gửi lực/xung lực cho dynamic đúng một lần theo ý nghĩa của lệnh.
4. Tiến mô phỏng bằng bước cố định.
5. Đọc kết quả, xử lý tiếp xúc/sự kiện ở thời điểm API cho phép.
6. Lưu pose trước/sau để hiển thị; không để animation ghi đè pose của body động.

## 8. Ví dụ hoàn chỉnh: cùng hình dạng, khác quyền điều khiển

### 8.1. Hợp đồng của mô hình đồ chơi

**Bối cảnh và sản phẩm đầu ra:** Nhà thiết kế cần chốt cách nền, xe hộp và bệ trong trò chơi giải đố trao quyền điều khiển. Sản phẩm là chương trình kiểm thử hai body bên dưới, chạy từ dữ kiện khởi tạo qua một tick, phản ứng tiếp xúc và chuyển loại đến log cùng assertion. Mỗi ca A–H độc lập; riêng ca C dùng bệ tại `x=0`, `v=1 m/s`, hộp tại `x=1,05`, `m=2 kg`, mỗi body có `half=0,5`, với `dt=0,1 s`. Đầu ra nghiệm thu của ca C là bệ tại `0,1`, hộp tại `1,1`, cả hai có `v=1`, xung lực tiếp xúc `2 kg·m/s`; các ca còn lại kiểm tra những phần khác của cùng hợp đồng.

Đoạn mã dưới đây mô phỏng **hai đoạn thẳng trên một đường ray ngang không ma sát**. Mỗi đoạn có tâm `x` và nửa chiều dài `half`. Trục dương hướng sang phải; đơn vị minh họa là mét, giây, kilôgam. Không có trọng lực vì chuyển động chỉ được xét theo phương ngang.

Các quy tắc do ví dụ này tự chọn:

- Static có vận tốc bằng 0, không nhận lực/xung lực.
- Dynamic nhận lực, xung lực và hiệu chỉnh tiếp xúc.
- Kinematic di chuyển bằng vận tốc được đặt; lực/xung lực không ảnh hưởng nó.
- Mọi cặp có ít nhất một dynamic được kiểm tra tiếp xúc ở cuối tick. Cặp có tổng khối lượng nghịch đảo bằng 0 được báo giao nhau nhưng không đẩy tách.
- Va chạm hoàn toàn không đàn hồi theo phương đang xét: không nảy, chỉ loại bỏ vận tốc tương đối đang tiến vào nhau.
- Mỗi thí nghiệm chỉ có đúng hai body. Không có ma sát, quay, sleeping, layer, sensor, CCD hay hệ ràng buộc nhiều body.
- Phát hiện rời rạc ở cuối tick có thể bỏ qua vật đi xuyên từ bên này sang bên kia trong một tick. Đây **không phải engine sử dụng được ngay cho trò chơi thật**.

API cố ý làm rõ cách điều khiển: `applyForce` và `applyImpulse` trả `false` với static/kinematic; `setKinematicVelocity` chỉ chấp nhận kinematic. Việc một engine thực bỏ qua hay báo lỗi khi gọi nhầm phải được kiểm tra riêng.

### 8.2. Mã hoàn chỉnh

Sao chép toàn bộ khối JavaScript thành `body-types.cjs` trên máy thực hành, rồi chạy `node body-types.cjs`. Tệp chỉ dùng thư viện `node:assert/strict` có sẵn của Node.js. Không cần ảnh, scene hay gói cài đặt ngoài.

```javascript
'use strict';
const assert = require('node:assert/strict');
const TYPES = new Set(['static', 'dynamic', 'kinematic']);

function finite(value, name) {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    throw new TypeError(`${name} must be finite`);
  }
}

function validateBody(b) {
  if (!b || typeof b !== 'object') throw new TypeError('body required');
  if (typeof b.id !== 'string' || b.id.trim() === '') {
    throw new TypeError('non-empty id required');
  }
  if (!TYPES.has(b.type)) throw new TypeError('unknown body type');
  for (const name of ['x', 'half', 'mass', 'v', 'force']) finite(b[name], name);
  if (!(b.half > 0)) throw new RangeError('half must be positive');
  if (b.type === 'dynamic') {
    if (!(b.mass > 0)) throw new RangeError('dynamic mass must be positive');
    if (!Number.isFinite(1 / b.mass)) throw new RangeError('mass too small');
  } else {
    if (b.mass !== 0 || b.force !== 0) {
      throw new RangeError('non-dynamic mass and force must be zero');
    }
  }
  if (b.type === 'static' && b.v !== 0) {
    throw new RangeError('static velocity must be zero');
  }
}

function body({ id, type, x, half = 0.5, mass, v = 0 }) {
  const b = {
    id, type, x, half,
    mass: mass === undefined ? (type === 'dynamic' ? 1 : 0) : mass,
    v, force: 0
  };
  validateBody(b);
  return b;
}

function inverseMass(b) {
  return b.type === 'dynamic' ? 1 / b.mass : 0;
}

function applyForce(b, force) {
  validateBody(b);
  finite(force, 'force');
  if (b.type !== 'dynamic') return false;
  const next = b.force + force;
  finite(next, 'accumulated force');
  b.force = next;
  return true;
}

function applyImpulse(b, impulse) {
  validateBody(b);
  finite(impulse, 'impulse');
  if (b.type !== 'dynamic') return false;
  const next = b.v + impulse * inverseMass(b);
  finite(next, 'resulting velocity');
  b.v = next;
  return true;
}

function setKinematicVelocity(b, velocity) {
  validateBody(b);
  finite(velocity, 'velocity');
  if (b.type !== 'kinematic') throw new TypeError('kinematic required');
  b.v = velocity;
}

// Quy tắc chuyển loại của ví dụ: gọi rõ mass, velocity; xóa lực cũ.
// Không tự giữ vận tốc hay tự khôi phục khối lượng từ engine nào khác.
function changeType(b, type, { mass, velocity }) {
  validateBody(b);
  const next = { ...b, type, mass, v: velocity, force: 0 };
  validateBody(next);
  Object.assign(b, next);
}

function integrate(b, dt) {
  if (b.type === 'dynamic') b.v += b.force * inverseMass(b) * dt;
  if (b.type !== 'static') b.x += b.v * dt;
  b.force = 0; // Lực chỉ tích lũy cho một tick trong mô hình này.
}

function resolveContact(a, b) {
  const distance = b.x - a.x;
  const penetration = a.half + b.half - Math.abs(distance);
  if (penetration < 0) {
    return { touching: false, solved: false, impulse: 0 };
  }
  const wa = inverseMass(a);
  const wb = inverseMass(b);
  const sum = wa + wb;
  if (sum === 0) {
    return { touching: true, solved: false, impulse: 0 };
  }
  // Nếu trùng tâm, chọn hướng +1 cố định cho thí nghiệm hai body.
  const n = distance >= 0 ? 1 : -1;
  a.x -= n * penetration * wa / sum;
  b.x += n * penetration * wb / sum;
  const relativeNormalVelocity = (b.v - a.v) * n;
  let impulse = 0;
  if (relativeNormalVelocity < 0) {
    impulse = -relativeNormalVelocity / sum; // e = 0: không nảy.
    a.v -= n * impulse * wa;
    b.v += n * impulse * wb;
  }
  return { touching: true, solved: true, impulse };
}

function stepPair(a, b, dt) {
  validateBody(a);
  validateBody(b);
  finite(dt, 'dt');
  if (!(dt > 0 && dt <= 0.1)) throw new RangeError('use 0 < dt <= 0.1');
  if (a === b || a.id === b.id) throw new TypeError('two distinct bodies required');
  // Tính trên bản sao để lỗi đầu vào/tràn số không sửa dở trạng thái gốc.
  const nextA = { ...a };
  const nextB = { ...b };
  integrate(nextA, dt);
  integrate(nextB, dt);
  validateBody(nextA);
  validateBody(nextB);
  const result = resolveContact(nextA, nextB);
  validateBody(nextA);
  validateBody(nextB);
  finite(result.impulse, 'contact impulse');
  Object.assign(a, nextA);
  Object.assign(b, nextB);
  return result;
}

const near = (actual, expected) => {
  assert.ok(Math.abs(actual - expected) <= 1e-9, `${actual} != ${expected}`);
};
const farWall = () => body({ id: 'far-wall', type: 'static', x: 10 });
const snapshot = (...bodies) => JSON.stringify(bodies);

// A. Cùng một lực: chỉ dynamic nhận gia tốc.
const fixed = body({ id: 'fixed', type: 'static', x: 0 });
assert.equal(applyForce(fixed, 4), false);
stepPair(fixed, farWall(), 0.1);
near(fixed.x, 0);
const free = body({ id: 'free', type: 'dynamic', x: 0, mass: 2 });
assert.equal(applyForce(free, 4), true);
stepPair(free, farWall(), 0.1);
near(free.v, 0.2);
near(free.x, 0.02);
near(free.force, 0);
const scripted = body({ id: 'scripted', type: 'kinematic', x: 0 });
setKinematicVelocity(scripted, 1.5);
assert.equal(applyForce(scripted, 4), false);
stepPair(scripted, farWall(), 0.1);
near(scripted.x, 0.15);
near(scripted.v, 1.5);
console.log('A: static x=0; dynamic x=0.02 v=0.2; kinematic x=0.15 v=1.5');

// B. Static chặn dynamic, không bị đẩy lùi.
const wall = body({ id: 'wall', type: 'static', x: 0 });
const cart = body({ id: 'cart', type: 'dynamic', x: 1.1, mass: 2, v: -2 });
const contactB = stepPair(wall, cart, 0.1);
near(wall.x, 0);
near(wall.v, 0);
near(cart.x, 1);
near(cart.v, 0);
near(contactB.impulse, 4);
console.log('B: wall x=0; cart x=1 v=0; impulse=4');

// C. Kinematic đẩy dynamic nhưng giữ nguyên vận tốc đã đặt.
const platform = body({ id: 'platform', type: 'kinematic', x: 0, v: 1 });
const box = body({ id: 'box', type: 'dynamic', x: 1.05, mass: 2 });
const contactC = stepPair(platform, box, 0.1);
near(platform.x, 0.1);
near(platform.v, 1);
near(box.x, 1.1);
near(box.v, 1);
near(contactC.impulse, 2);
console.log('C: platform x=0.1 v=1; box x=1.1 v=1; impulse=2');

// D. Hai dynamic cùng đổi vận tốc; tổng động lượng được giữ trong ca này.
const left = body({ id: 'left', type: 'dynamic', x: 0, mass: 1, v: 1 });
const right = body({ id: 'right', type: 'dynamic', x: 1.05, mass: 3 });
const initialMomentum = left.mass * left.v + right.mass * right.v;
const contactD = stepPair(left, right, 0.1);
near(left.x, 0.0625);
near(right.x, 1.0625);
near(left.v, 0.25);
near(right.v, 0.25);
near(contactD.impulse, 0.75);
near(left.mass * left.v + right.mass * right.v, initialMomentum);
console.log('D: left x=0.0625 v=0.25; right x=1.0625 v=0.25; impulse=0.75');

// E. Static không tự chặn kinematic trong hợp đồng đồ chơi này.
const fixedStop = body({ id: 'stop', type: 'static', x: 0 });
const mover = body({ id: 'mover', type: 'kinematic', x: 1.05, v: -1 });
const contactE = stepPair(fixedStop, mover, 0.1);
assert.equal(contactE.touching, true);
assert.equal(contactE.solved, false);
near(mover.x, 0.95);
near(mover.v, -1);
console.log('E: kinematic x=0.95 v=-1; touching=true solved=false');

// F. Thả một body khỏi kịch bản, giữ vận tốc có chủ đích.
const released = body({ id: 'released', type: 'kinematic', x: 0, v: 1 });
assert.equal(applyImpulse(released, 2), false);
changeType(released, 'dynamic', { mass: 2, velocity: released.v });
assert.equal(applyImpulse(released, 2), true);
near(released.v, 2);
stepPair(released, farWall(), 0.1);
near(released.x, 0.2);
console.log('F: released dynamic mass=2 x=0.2 v=2');

// G. Tiếp xúc đang rời xa không nhận xung lực hút ngược.
const departing = body({ id: 'departing', type: 'dynamic', x: 0.99, v: 1 });
const contactG = stepPair(body({ id: 'origin', type: 'static', x: 0 }), departing, 0.01);
near(departing.v, 1);
near(contactG.impulse, 0);

// H. Lỗi API và đầu vào không được làm thay đổi một phần trạng thái.
let before = snapshot(wall, cart);
assert.throws(() => stepPair(wall, cart, 0), RangeError);
assert.throws(() => stepPair(wall, cart, NaN), TypeError);
assert.throws(() => stepPair(wall, cart, 0.2), RangeError);
assert.equal(snapshot(wall, cart), before);
before = snapshot(released);
assert.throws(() => changeType(released, 'dynamic', { mass: 0, velocity: 0 }), RangeError);
assert.throws(() => setKinematicVelocity(released, 1), TypeError);
assert.throws(() => applyForce(released, Infinity), TypeError);
assert.equal(snapshot(released), before);
assert.throws(() => body({ id: 'bad', type: 'static', x: 0, v: 1 }), RangeError);
assert.throws(() => stepPair(wall, wall, 0.1), TypeError);
console.log('PASS: all assertions');
```

### 8.3. Kết quả mong đợi và ý nghĩa

```text
A: static x=0; dynamic x=0.02 v=0.2; kinematic x=0.15 v=1.5
B: wall x=0; cart x=1 v=0; impulse=4
C: platform x=0.1 v=1; box x=1.1 v=1; impulse=2
D: left x=0.0625 v=0.25; right x=1.0625 v=0.25; impulse=0.75
E: kinematic x=0.95 v=-1; touching=true solved=false
F: released dynamic mass=2 x=0.2 v=2
PASS: all assertions
```

Mỗi nhóm A–H tạo hoặc kiểm tra một tình huống riêng. Không cộng kết quả lực, xung lực hay vị trí giữa các ca không liên quan.

Ở ca B, sau tích phân hộp ở `x = 0,9`; hai đoạn chồng `0,1 m`. Chỉ hộp có khối lượng nghịch đảo khác 0, nên hộp nhận toàn bộ hiệu chỉnh vị trí và xung lực. Tường ở nguyên chỗ cũ.

Ở ca C, bệ đi tới `x = 0,1`, hộp ở `1,05`, khoảng cách tâm còn `0,95 m`; tổng hai nửa chiều dài là `1 m`. Hộp được tách sang `1,1`. Vận tốc tương đối trước phản ứng là `0 - 1 = -1 m/s`, tổng khối lượng nghịch đảo `0,5 kg⁻¹`, nên xung lực là `2 kg·m/s`. Hộp tăng vận tốc tới `1 m/s`; bệ không giảm tốc. Đây là **quy tắc điều khiển kinematic**, không phải chứng minh bảo toàn động lượng cho hai vật kín: nguồn điều khiển bên ngoài đang giữ bệ theo kịch bản.

Ở ca D, hai body đều nhận phản ứng theo khối lượng nghịch đảo. Tổng động lượng ban đầu là `1 kg·m/s`, sau va chạm vẫn là `1 × 0,25 + 3 × 0,25 = 1 kg·m/s`. Động năng không được giữ vì ví dụ chọn va chạm không đàn hồi. Đừng dùng kiểm tra bảo toàn động năng cho một mô hình chủ ý không nảy.

Ở ca E, `touching` chỉ nói hai đoạn đang giao/tiếp xúc theo phép kiểm tra hình học. `solved=false` nói bộ giải không thay đổi chuyển động để đẩy chúng ra. Đây là một cờ chẩn đoán do ví dụ tự định nghĩa, không phải sự kiện contact/sensor của Box2D, Unity hoặc Godot.

### 8.4. Tại sao mã tách tích phân và tiếp xúc?

`integrate()` trả lời: với quyền điều khiển hiện tại, body muốn ở đâu sau tick? `resolveContact()` trả lời: các body được phép nhận phản ứng sẽ đổi vị trí và vận tốc thế nào để đáp ứng tiếp xúc? Sự phân chia ấy giúp nhìn rõ:

- Dynamic đứng yên vẫn được tích phân khi có lực mới.
- Kinematic vẫn được tiến theo vận tốc, dù không nhận lực.
- Static tham gia hình học mà không cần tích phân.
- Cùng một công thức tiếp xúc có thể giữ nguyên static/kinematic vì khối lượng nghịch đảo của chúng bằng 0.

Bản sao trong `stepPair()` bảo đảm các kiểm tra đầu vào và kết quả số hoàn tất trước khi ghi kết quả lên hai object gốc. Đây chỉ là tính nguyên vẹn trạng thái của mô hình nhỏ chạy đồng bộ trên object thường; không phải giao dịch đa luồng hay cơ chế rollback mạng.

### 8.5. Phân tích quyết định thiết kế và nhánh biên

1. **Chọn quyền điều khiển trước tham số:** Static giữ nền cố định; dynamic cho xe hộp nhận phản ứng; kinematic giữ lịch trình bệ. Đặt khối lượng hộp rất lớn không thay thế được hợp đồng kinematic vì một dynamic vẫn có quyền bị solver thay đổi chuyển động.
2. **Dùng khối lượng nghịch đảo trong tiếp xúc:** Đặt trọng số phản ứng bằng 0 cho static/kinematic cho phép dùng một công thức phân bổ duy nhất mà không chia cho khối lượng 0. Ca B và C chứng minh phía không được nhận phản ứng vẫn giữ trạng thái chuyển động đã quy định.
3. **Tách tích phân, tiếp xúc và giao trạng thái:** Từng bước có trách nhiệm rõ ràng, nên ca G kiểm tra riêng việc không hút vật đang rời xa; ca H xác nhận dữ kiện sai không làm ghi dở một body. Bản sao cũng giúp phát hiện kết quả không hữu hạn trước khi commit.
4. **Dùng assertion thay cho quan sát hình ảnh:** Sai số `1e-9` chỉ dành cho số trong mô hình nhỏ này; ca D kiểm động lượng và không đòi giữ động năng. Khi chuyển sang engine khác, phải chọn dung sai theo đơn vị, solver và bước thời gian của engine, không sao chép máy móc.

**Nhánh biên có chủ đích:** Với hai body đều có khối lượng nghịch đảo 0, ca E trả `touching=true`, `solved=false`; mã không chia cho 0 và không tự chọn luật dừng cho bệ. Nếu gameplay yêu cầu dừng trước tường, controller phải truy vấn đường đi và giới hạn đích, hoặc nội dung màn chơi phải loại bỏ đường đi đó. Với `dt=0`, `NaN`, bước lớn hơn `0,1`, mass dynamic bằng 0 hoặc hai tham chiếu cùng một body, ca H phải báo lỗi và giữ nguyên trạng thái đầu vào; đây là tiêu chí nghiệm thu, không phải lỗi cần bỏ qua để chương trình chạy tiếp.

## 9. Chuyển loại body là đổi hợp đồng, không chỉ đổi nhãn

Một hộp được cầm kéo theo con trỏ có thể dùng điều khiển kinematic; khi thả, nó trở lại dynamic. Trạng thái cần xử lý không chỉ có `type`:

| Dữ kiện | Câu hỏi phải chốt |
|---|---|
| Pose hiện tại | Khi chuyển loại có đang chồng vào nền hoặc hộp khác không? |
| Vận tốc | Giữ vận tốc bề mặt khi thả hay chủ ý thả đứng yên? |
| Khối lượng/quán tính | Dùng lại giá trị mô phỏng nào cho dynamic? |
| Lực đã tích lũy | Xóa hay áp dụng trong tick chuyển tiếp? |
| Controller/animation | Hệ thống cũ đã ngừng ghi pose chưa? |
| Tiếp xúc và ngủ | Có cần đánh thức, tái tạo tiếp xúc hay chờ tick sau theo API? |

Không dựa vào một giả định chung về việc engine giữ hoặc xóa vận tốc khi đổi type. Trong ví dụ, `changeType()` bắt truyền khối lượng và vận tốc đích rõ ràng, rồi xóa lực tích lũy. Ca F giữ `1 m/s` của kinematic khi chuyển thành dynamic, sau đó xung lực `2 kg·m/s` làm body `2 kg` tăng thêm `1 m/s`. Kết quả `2 m/s` là quyết định của mã mẫu, không phải hành vi mặc định được gán cho mọi engine.

Một thiết kế state machine đơn giản cho cơ chế kéo thả:

```text
FREE_DYNAMIC
  -> nhận yêu cầu cầm và vị trí cầm hợp lệ
HELD_SCRIPTED
  -> tick: tính đích, giới hạn đường đi theo luật trò chơi
  -> nhận yêu cầu thả, xác nhận vị trí cuối hợp lệ
FREE_DYNAMIC
  -> khôi phục khối lượng và đặt vận tốc thả có chủ đích
```

Không đổi qua lại static/dynamic mỗi khi vận tốc thấp hơn một ngưỡng để tự chế sleeping. Cách đó làm thay đổi cả khả năng tương tác và hợp đồng điều khiển. Hãy dùng chức năng ngủ hoặc cơ chế đóng băng phù hợp khi engine cung cấp, rồi đo tác động thực tế.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân và hệ quả | Cách sửa và phép kiểm chứng |
|---|---|---|
| Gọi lực nhưng hộp không chuyển động | Hộp có thể là static/kinematic; cũng có thể đang ngủ, dùng sai API hoặc lực quá nhỏ. Tăng lực vô hạn không sửa đúng quyền điều khiển. | Log type, mass và trạng thái ngủ; chọn dynamic nếu hộp phải nhận lực, dùng đúng API/version và thử xung lực rõ ràng trong scene tối thiểu. |
| Di chuyển bệ bằng cách ghi pose như teleport mỗi render frame | Vận tốc bề mặt không được truyền như mong đợi; hộp không đi theo hoặc bệ phụ thuộc FPS. | Gửi chuyển động bằng API kinematic phù hợp trong tick vật lý cố định, kiểm tra vận tốc bệ và cơ chế tiếp xúc/ma sát; tách animation hiển thị khỏi pose vật lý. |
| Animation và solver cùng ghi transform của dynamic | Hai bên liên tục ghi đè, gây rung, xuyên hoặc mất vận tốc. | Chỉ định solver là chủ pose; dùng pose vật lý để hiển thị. Tắt lần lượt animation/controller để xác nhận nguồn ghi đè. |
| Coi kinematic đương nhiên bị mọi tường chặn | Cặp body có thể không có phản ứng chặn theo engine; bệ đi vào tường dù collider đúng. | Đọc ma trận tương tác; nếu luật chơi cần dừng, cast/sweep hình rồi giới hạn đích trước khi gửi chuyển động. |
| Cộng vận tốc nền hai lần hoặc xóa vận tốc thế giới mỗi tick | Controller vừa nhận chuyển động nền vừa tự cộng lại, hoặc xóa mất nó; nhân vật trượt quá nhanh hoặc tuột khỏi bệ. | Log vận tốc thế giới và tương đối trong cùng tick; chọn một cơ chế truyền chuyển động nền rồi chỉ cộng đúng một lần. |
| Đổi body type để chữa xuyên ở tốc độ cao | Vấn đề là phép kiểm tra rời rạc bỏ lỡ đường đi, không phải nhãn static/kinematic. Collider mỏng làm lỗi dễ thấy hơn. | Tái hiện với hai body, giảm bước/tốc độ để phân biệt; chọn CCD hoặc cast/sweep phù hợp và kiểm lại tốc độ lớn nhất của game. |
| Thả hộp rồi giữ nguyên controller cũ hoặc bỏ quyết định vận tốc | Chuyển type có thể xóa vận tốc, còn controller tiếp tục ghi pose làm hộp khựng hoặc giật. | Ghi trạng thái trước/sau chuyển loại; dừng chủ điều khiển cũ, truyền mass và vận tốc thả rõ ràng, kiểm tra vị trí thả hợp lệ. |
| Thấy hình giao nhau rồi kết luận chắc chắn có callback | Phát hiện hình học, phản ứng đẩy tách và sự kiện là ba hợp đồng khác nhau; filter/sensor có thể loại sự kiện. | Kiểm tra body enable, lớp lọc, sensor và đăng ký sự kiện theo API/version; log riêng kết quả query, phản ứng và callback. |

Bảng nêu các giả thuyết, không khẳng định mọi lỗi đều do body type. Kiểm tra từng yếu tố với hai hoặc ba vật thể, giữ phần còn lại cố định. Một scene nhỏ có log đúng tick thường hữu ích hơn việc tăng hàng loạt tham số trên scene lớn.

### Chi phí và lựa chọn có chủ đích

Địa hình cố định thường là ứng viên cho static; các vật cần trao đổi động lượng là ứng viên cho dynamic; các chuyển động bị kịch bản chi phối là ứng viên cho kinematic. Nhưng chi phí thực tế còn phụ thuộc số collider, số cặp tiếp xúc, hình học, tốc độ, ngủ và cách cập nhật.

Không hứa rằng kinematic luôn rẻ hơn dynamic hoặc rằng giảm khối lượng làm mô phỏng nhanh hơn. Đo thời gian physics tick và lượng tiếp xúc trong bối cảnh thực. Tối ưu loại body chỉ đúng nếu vẫn giữ được luật chơi.

Trong trò chơi nhiều người, loại body cũng không thay thế quyết định về bên có quyền xác nhận trạng thái. Server có thể mô phỏng dynamic; client hiển thị bản sao bằng một cơ chế nội suy khác. Đó là kiến trúc đồng bộ mạng riêng, không nên giải bằng việc tùy tiện đổi mọi đối tượng nhận từ mạng thành static.

## Bài thực hành

### Bài 1: Chọn loại và giải thích quyền điều khiển

Với từng đối tượng dưới đây, chọn phương án khởi đầu và viết một câu nêu ai có quyền đổi chuyển động. Các ca độc lập:

1. Tấm nền cố định suốt màn chơi, chỉ cần chặn hộp.
2. Hộp gỗ đồ chơi phải bị người chơi đẩy, rơi và dừng trên nền.
3. Bệ trượt đều theo kịch bản, không được chậm lại vì các hộp nằm trên.
4. Cửa bản lề cần mở ít hay nhiều tùy lực đẩy.
5. Cửa tự động phải dừng khi gặp hộp chắn, sau đó thử mở lại.
6. Vùng nhận điểm vô hình, chỉ cần biết hộp đi vào và không đẩy hộp.

Đặc biệt với câu 5 và 6, hãy nêu thêm quyết định ngoài body type. Không trả lời chỉ bằng một tên lớp.

### Bài 2: Tính một tick không tiếp xúc

Một dynamic body có `m = 3 kg`, `x = 2 m`, `v = 0,5 m/s`. Trong một tick `0,1 s`, tổng lực là `6 N`, không có lực khác. Dùng tích phân bán ẩn của mã mẫu để tìm vận tốc và vị trí mới.

Sau đó xét **một ca mới độc lập**: kinematic body ở `x = 2 m`, được đặt `v = 0,5 m/s`, có lệnh `applyForce(6)`. Theo hợp đồng mã mẫu, lệnh lực có hiệu lực không? Vị trí sau cùng là gì?

### Bài 3: Dự đoán rồi sửa tham số ca C

Tạo một ca độc lập theo API mẫu: bệ kinematic có `x=0`, `v=1 m/s`, hộp dynamic có `x=1,05`, `v=0`, `mass=4 kg`; cả hai có `half=0,5`, lực bằng 0 và `dt=0,1 s`. Đây là biến thể khối lượng của ca C, không dùng lại trạng thái cuối ca C. Dự đoán:

- Vị trí bệ và hộp sau tick.
- Vận tốc bệ và hộp sau phản ứng.
- Xung lực tiếp xúc mới.

Cập nhật các assertion tương ứng rồi chạy lại. Giải thích vì sao xung lực đổi nhưng vận tốc bệ không đổi. Không giữ nguyên assertion `impulse=2` khi đã đổi dữ kiện.

### Bài 4: Chứng minh giới hạn của mô hình

Tạo một ca riêng với static ở `x=0`, dynamic ở `x=-2`, cùng `half=0,5`; dynamic có vận tốc `40 m/s`, bước `0,1 s`. Trước khi chạy, dự đoán tọa độ cuối và liệu phép kiểm tra cuối tick có phát hiện vật đã đi ngang qua static không.

Nêu hai hướng xử lý thích hợp trong một game engine thực. Không “sửa” bằng cách đổi static thành kinematic, vì điều đó không bổ sung kiểm tra đường đi.

### Bài 5: Thử nghiệm trong engine bạn dùng

Dựng scene đồ chơi nhỏ với nền, hộp và bệ. Ghi rõ engine/version, 2D hay 3D. Chọn đơn vị sao cho một cạnh hộp tương ứng `1 m`, khóa chuyển động còn trục ngang, khóa quay, tắt trọng lực và damping, dùng tick `1/60 s`. Mỗi ca tạo lại scene từ đầu, không dùng kết quả ca trước:

- **Ca A:** hộp dynamic `m=2 kg`, `x=0`, `v=0`, nhận lực ngang `4 N` liên tục trong `60 tick`; không có vật chắn trong đường đi.
- **Ca B:** tường static có tâm `x=0`, hộp dynamic `m=2 kg`, tâm `x=1,1`, `v=-1 m/s`; mỗi vật có nửa chiều rộng `0,5`, không có lực ngoài và không nảy. Theo dõi `30 tick`.
- **Ca C:** bệ kinematic tại `x=0`, vận tốc đặt `0,5 m/s`; hộp dynamic `m=2 kg` tại `x=1,05`, `v=0`; mỗi vật có nửa chiều rộng `0,5`. Theo dõi `60 tick` và cách bệ đẩy hộp.

**Đầu ra:** một bảng cấu hình, log đầu/cuối và sự kiện của từng ca, nêu hệ nào được quyền ghi pose. Ca A cần cho thấy dynamic nhận gia tốc; ca B cần cho thấy tường không lùi; ca C cần cho thấy bệ giữ điều khiển đã đặt. Không dùng sai số và log chính xác của bộ giải đồ chơi làm oracle bắt buộc cho engine thực. Ghi rõ dung sai, bộ lọc, chế độ tiếp xúc và API đã dùng; không ghi “đã quan sát” cho ca chỉ mới dự đoán.

Tiếp theo tạo một ca hai body riêng: bệ kinematic tại `x=0`, `v=0,5 m/s` và tường static tại `x=2`, mỗi body có nửa chiều rộng `0,5`; quan sát `240 tick`. Ghi nhận engine tự tạo phản ứng nào, controller có giới hạn chuyển động không, callback nào thực sự xuất hiện. Kết luận phải khớp scene và cấu hình đã chạy, không suy rộng cho mọi engine.

## Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án Bài 1–5 và cách tự đối chiếu</summary>

**Bài 1:**

1. Static: nền không được solver di chuyển.
2. Dynamic: chuyển động được mô phỏng từ tác động và tiếp xúc.
3. Kinematic hoặc lớp nền chuyển động phù hợp: kịch bản giữ quỹ đạo; hộp không đẩy lệch bệ.
4. Dynamic kèm bản lề/ràng buộc thích hợp: body type không tự tạo bản lề.
5. Có thể dùng controller kinematic với truy vấn đường đi và luật dừng/thử lại; cũng có thể thiết kế bằng dynamic có cơ cấu điều khiển. Chỉ đặt kinematic rồi mặc định mọi hộp đều chặn cửa là chưa đủ.
6. Cần shape cảm biến/trigger, bộ lọc và đăng ký sự kiện phù hợp. Chọn body tham gia vùng theo quy tắc engine; “trigger” không phải đáp án đồng nghĩa với kinematic.

**Bài 2:** dynamic có `a = 6/3 = 2 m/s²`, `v mới = 0,5 + 2 × 0,1 = 0,7 m/s`, `x mới = 2 + 0,7 × 0,1 = 2,07 m`. Kinematic không nhận lực theo API mẫu, vẫn giữ `0,5 m/s` nên tới `2,05 m`. Hai ca không chia sẻ trạng thái.

**Bài 3:** vẫn có bệ `x=0,1`, hộp `x=1,1`, vận tốc cuối đều `1 m/s`. Khối lượng nghịch đảo hộp là `0,25 kg⁻¹`, nên xung lực là `1/0,25 = 4 kg·m/s`. Bệ giữ vận tốc do kịch bản; mô hình không cho hộp phản hồi làm chậm bệ.

**Bài 4:** dynamic tới `x = -2 + 40 × 0,1 = 2 m`. Hai đoạn không chồng ở cuối tick nên mô hình bỏ lỡ việc đi xuyên. Hai hướng là dùng cơ chế phát hiện va chạm liên tục phù hợp hoặc cast/sweep để giới hạn chuyển động. Giảm bước/substep có thể giảm rủi ro nhưng không phải lời bảo đảm tuyệt đối cho mọi tốc độ/hình học. Chọn và kiểm chứng theo engine thực.

**Bài 5:** không có một log duy nhất đúng cho mọi engine. Một báo cáo có ích phải có cấu hình, dự đoán, kết quả quan sát và lời giải thích dựa trên hợp đồng API. Khi bỏ damping và không có tác động ngoài khác, ca A có gia tốc lý tưởng `4/2=2 m/s²` và vận tốc khoảng `2 m/s` sau một giây; vị trí cuối còn phụ thuộc sơ đồ tích phân/substep. Ca B phải giữ tường ở `x=0`; ca C phải giữ vận tốc điều khiển của bệ, còn log hộp phải được giải thích bằng tiếp xúc thực sự được bật. Nếu bệ gặp tường mà vẫn đi tiếp, trước tiên kiểm tra luật điều khiển thay vì kết luận physics engine “hỏng”. Không tự chép kết quả một engine sang engine khác hay khẳng định callback khi chưa ghi nhận được.

</details>

## Câu hỏi tự kiểm tra

1. Một hộp dynamic đứng yên và đang ngủ có trở thành static không? Dữ kiện nào mới quyết định loại body?
2. Vì sao tắt trọng lực hoặc đặt vận tốc cho dynamic không tự biến nó thành kinematic?
3. Hai body có cùng collider nhưng một bên có trọng số phản ứng bằng 0 sẽ chia hiệu chỉnh tiếp xúc thế nào trong mã mẫu? Có được tính `1/0` để tạo trọng số này không?
4. Kinematic đẩy dynamic mà không chậm lại có mâu thuẫn với mô hình của bài không? Vì sao không dùng bảo toàn động lượng cho riêng cặp này để kết luận mã sai?
5. Query báo hai hình giao nhau có đủ để khẳng định sẽ có lực đẩy tách hoặc callback không? Cần kiểm tra những hợp đồng nào?
6. Khi render chạy 144 FPS và vật lý 60 Hz, nên dùng thời gian nào cho quỹ đạo bệ? Vì sao không lấy pose nội suy làm đầu vào mô phỏng kế tiếp?

<details>
<summary>Mở đáp án Câu hỏi 1–6</summary>

1. **Không.** Đứng yên và ngủ là trạng thái vận hành; dynamic vẫn có quyền được đánh thức và nhận tác động. Loại body/configuration của API xác định hợp đồng, không phải vận tốc đo tại một thời điểm.
2. **Vì các thay đổi này không chuyển quyền điều khiển.** Tắt một lực chỉ bỏ tác động đó; vận tốc được gán vẫn có thể bị tiếp xúc sửa ở dynamic. Kinematic giữ chuyển động theo hợp đồng controller của nó.
3. **Phía dynamic nhận toàn bộ hiệu chỉnh nếu chỉ nó có trọng số khác 0.** Với hai dynamic, chia theo khối lượng nghịch đảo; nếu tổng bằng 0, mã báo tiếp xúc chưa giải. Gán trọng số 0 theo nhánh loại body, không thực hiện phép chia cho 0.
4. **Không mâu thuẫn.** Controller bên ngoài giữ bệ theo kịch bản và có thể cung cấp động lượng cho hộp; đây không phải hệ kín gồm hai dynamic tự do. Ca D mới là kiểm tra động lượng của hai dynamic trong mô hình không có lực ngoài.
5. **Chưa đủ.** Query kiểm hình học; phản ứng phụ thuộc cặp body và cấu hình solver; callback còn phụ thuộc sensor, filter, bật body và đăng ký sự kiện. Phải xem tài liệu và chạy scene tối thiểu cho từng tầng đó.
6. **Dùng thời gian mô phỏng và tick vật lý.** Render chỉ nội suy giữa trạng thái đã mô phỏng; đưa pose nội suy trở lại tích phân sẽ trộn hai dòng thời gian và có thể làm kết quả phụ thuộc FPS. Bệ `1,2 m/s` chỉ yêu cầu `0,02 m` mỗi tick `1/60 s`, không phải mỗi render frame.

</details>

## Checklist nghiệm thu

- [ ] Ghi được vai trò, chủ điều khiển và lý do chọn loại cho từng body nền, hộp, bệ.
- [ ] Xác nhận dynamic đang đứng yên/ngủ vẫn là dynamic, không đổi type theo ngưỡng vận tốc.
- [ ] Tách collider, body và hình ảnh; khai báo sensor/trigger riêng nếu chỉ cần phát hiện vùng.
- [ ] Ghi engine/version, API 2D/3D và ma trận cặp body từ tài liệu chính thức.
- [ ] Chỉ một hệ thống ghi pose chính; animation và render không ghi đè dynamic mỗi frame.
- [ ] Gửi chuyển động kinematic theo tick cố định; ghi rõ luật dừng/đổi chiều khi gặp vật chắn.
- [ ] Chạy ca A–H của mã mẫu đến dòng `PASS: all assertions` và đối chiếu toàn bộ log mong đợi.
- [ ] Kiểm tra ca có tổng khối lượng nghịch đảo bằng 0 không chia cho 0 và không tự giả định phản ứng chặn.
- [ ] Khi chuyển loại, kiểm mass, vận tốc thả, lực tích lũy, vị trí hợp lệ và việc controller cũ đã dừng.
- [ ] Tái hiện trường hợp xuyên rời rạc ở Bài 4; không dùng đổi body type để tuyên bố đã sửa CCD.
- [ ] Log riêng query, phản ứng và callback; phân biệt kết quả quan sát với dự đoán chưa chạy trong engine.

## Ghi nhớ

- **Tĩnh:** làm mốc hình học cố định trong mô phỏng thông thường.
- **Động:** bộ giải được quyền thay đổi chuyển động theo tác động và tiếp xúc.
- **Động học:** mã lệnh quy định chuyển động; muốn dừng/trượt theo chướng ngại có thể cần controller truy vấn và giới hạn đường đi.
- Đang đứng yên, tắt trọng lực, sleeping và trigger không thay thế khái niệm loại body.
- Quy tắc tương tác cụ thể phải được kiểm tra theo engine/version; không có một ma trận contact chung cho mọi hệ thống.
- Chọn loại theo luật chơi, giao cho một hệ thống quyền ghi pose chính, rồi kiểm chứng bằng scene tối thiểu và log cùng tick.

## Tài liệu tham khảo

- [Box2D 3.2 — Simulation, Body types](https://box2d.org/documentation/md_simulation.html): Tra định nghĩa ba loại body, ma trận tương tác và khuyến nghị bước mô phỏng; đối chiếu trước khi chuyển hợp đồng đồ chơi sang Box2D.
- [Box2D 3.2 — Body API](https://box2d.org/documentation/group__body.html): Tra `b2BodyType`, đổi loại body, vận tốc, lực và xung lực trong API chính thức.
- [Unity 6000.0 — Rigidbody.MovePosition](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/rigidbody/moveposition): Tra cách di chuyển kinematic 3D trong `FixedUpdate`, interpolation và sự khác nhau với teleport bằng `Rigidbody.position`.
- [Godot 4.5 — AnimatableBody2D](https://docs.godotengine.org/en/4.5/classes/class_animatablebody2d.html): Tra lớp cho bệ/cửa có chuyển động quy định, vận tốc ước lượng và ràng buộc `sync_to_physics` với `move_and_collide()`.
