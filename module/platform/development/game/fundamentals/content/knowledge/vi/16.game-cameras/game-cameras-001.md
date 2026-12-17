# Thiết kế camera cố định, bám theo và do người chơi điều khiển

> **Trọng tâm bài học:** Chọn camera cố định, bám theo hoặc do người chơi điều khiển bằng thông tin mà nhiệm vụ chơi đòi hỏi, rồi cài đặt quyền chuyển giữa chúng một cách có thể kiểm thử. **Nguyên tắc cốt lõi:** chỉ một bộ điều phối xuất trạng thái camera cuối cùng, giữ tách bạch đích với khung đang vẽ và không trộn đơn vị đầu vào hay thời điểm cập nhật.

## Mục tiêu học tập

1. Chọn một trong ba kiểu camera bằng nhu cầu quan sát của một tình huống chơi cụ thể.
2. Mô tả tách bạch vị trí, hướng nhìn, phép chiếu, mục tiêu và nguồn đầu vào.
3. Tính đổi tọa độ thế giới ↔ màn hình cho camera trực giao 2D không xoay.
4. Cài đặt một bộ điều phối chỉ có một nơi ghi tư thế camera mỗi khung hình.
5. Chuyển quyền điều khiển mà không vô tình nhảy hình hoặc phát lại đầu vào cũ.
6. Kiểm thử giới hạn, mất mục tiêu, thay đổi viewport và khác biệt tần số khung hình.

## 1. Camera là một quyết định về thông tin

Trong một trò chơi khám phá khu vườn, nhân vật có thể di chuyển đúng, va chạm đúng và hoạt ảnh đúng nhưng người chơi vẫn thấy khó điều khiển: khung hình không cho biết lối rẽ nằm ở đâu, camera bất ngờ quay khi đang chọn vật phẩm, hoặc nhân vật biến mất sau một lần chuyển cảnh. Những lỗi này không được giải quyết chỉ bằng cách tăng tốc độ camera.

Camera quyết định **người chơi biết gì, vào lúc nào và với bao nhiêu công sức điều khiển**. Ba kiểu cơ bản phân chia quyền quyết định ấy khác nhau:

- **Cố định:** tác giả quyết định một khung nhìn, người chơi hoạt động bên trong khung đó.
- **Bám theo:** hệ thống tự thay đổi khung nhìn theo một chủ thể hoặc điểm quan tâm.
- **Do người chơi điều khiển:** đầu vào của người chơi trực tiếp thay đổi vị trí, hướng hoặc độ phóng đại của khung nhìn.

Ba kiểu này không tương ứng một-một với 2D, 3D, góc nhìn từ trên xuống hay góc nhìn sau nhân vật. Một camera 3D có thể đứng yên nhưng xoay để giữ một đối tượng trong hình; một camera 2D có thể do người chơi kéo trên bản đồ; một camera bám theo có thể cho phép người chơi xoay quanh nhân vật. Hãy phân loại **từng thành phần được điều khiển**, thay vì gắn nhãn cho toàn bộ camera rồi suy đoán phần còn lại.

**Kiến thức đầu vào:** vector hai thành phần, vận tốc × thời gian, hàm và lớp JavaScript, vòng lặp cập nhật–vẽ. Không cần thư viện đồ họa để chạy phần kiểm thử. Ví dụ xuyên suốt là trò chơi chăm sóc khu vườn, không phụ thuộc chiến đấu, hệ thống mạng hay một engine cụ thể.

**Phạm vi:** bài xây nền tảng chọn kiểu và phân quyền camera. Làm mượt được dùng ở mức đủ để bộ điều khiển không phụ thuộc số khung hình khi đích đứng yên; thiết kế vùng chết, dự đoán chuyển động, chống che khuất 3D và hệ nhiều camera chia màn hình cần những bước triển khai riêng.

## 2. Tách những đại lượng thường bị gọi chung là “camera”

### 2.1. Trạng thái cần có

| Đại lượng | Câu hỏi cần trả lời | Ví dụ trong khu vườn |
|---|---|---|
| Vị trí | Điểm quan sát hoặc tâm khung nằm ở đâu trong thế giới? | Tâm trực giao tại `(1000, 600)` |
| Hướng | Khung nhìn quay theo hướng nào? | 2D không xoay; 3D nhìn về luống hoa |
| Phép chiếu | Không gian được ánh xạ thành hình ảnh như thế nào? | Trực giao cho bản đồ 2D |
| Kích thước khung | Bao nhiêu thế giới xuất hiện trên màn hình? | Viewport `800 × 450`, zoom `1` |
| Mục tiêu | Dữ liệu nào tạo vị trí hoặc hướng mong muốn? | Điểm neo trên người làm vườn |
| Quyền điều khiển | Ai được sửa thành phần nào ở thời điểm này? | Hệ bám vị trí; người chơi kéo khi mở bản đồ |
| Giới hạn | Những trạng thái nào được phép xuất hiện? | Không nhìn ra ngoài nền vườn, nếu nền đủ lớn |
| Chính sách chuyển | Giữ hình, cắt ngay hay nội suy sang khung khác? | Vào xem bản đồ thì giữ tâm hiện tại |

Một `Transform` không đủ mô tả toàn bộ chính sách camera. Nó là một phần của đầu ra. Nếu nhiều script cùng sửa `Transform` để giải quyết những mục đích khác nhau, kết quả thường phụ thuộc thứ tự chạy script.

### 2.2. Trạng thái mong muốn và trạng thái đang hiển thị

Phân biệt:

- `desired`: khung hình mà chế độ hiện tại đề xuất.
- `constrained`: khung hình mong muốn sau khi áp giới hạn.
- `actual`: khung hình đang dùng để vẽ, có thể đang tiến dần tới `constrained`.

Ví dụ nhân vật ở `x = 1400`, camera đang ở `x = 1000`, mục tiêu bám đặt `desired.x = 1400`. Sau một bước làm mượt, `actual.x` có thể mới bằng `1200`. Đọc `desired` để đổi màn hình sang thế giới sẽ khiến người chơi bấm nhầm, vì họ đang nhìn hình được vẽ từ `actual`.

Trong Godot 4.5, tài liệu `Camera2D` cũng phân biệt vị trí node với tâm khung thực tế khi có giới hạn hoặc làm mượt; cần dùng giá trị phản ánh khung đang hiển thị nếu tác vụ phụ thuộc hình ảnh hiện tại. Đây là ví dụ engine cho nguyên tắc trên, không phải khẳng định mọi engine dùng cùng tên hàm. [Godot: Camera2D](https://docs.godotengine.org/en/4.5/classes/class_camera2d.html)

### 2.3. Không kéo cả thế giới để giả camera

Đối với mô hình học tập này, tọa độ thế giới của cây, hàng rào và nhân vật không đổi chỉ vì camera di chuyển. Chỉ phép biến đổi dùng khi vẽ thay đổi. Vật lý, lưu game và logic chọn ô vẫn dùng tọa độ thế giới.

Nếu camera sang phải 100 đơn vị mà mọi cây cũng bị trừ 100 trong dữ liệu mô phỏng, các hệ khác sẽ khó phân biệt cây thực sự di chuyển hay người chơi chỉ thay đổi góc nhìn. Ngoại lệ như tái định vị gốc tọa độ ở thế giới cực lớn là một thiết kế khác, không phải cách cài camera cơ bản.

## 3. Camera cố định: khung nhìn là một phần của màn chơi

### 3.1. Cố định những gì?

Cần phát biểu rõ: vị trí cố định, hướng cố định, phép chiếu cố định, hay cả ba. Trong ví dụ 2D ở bài này, `FIXED` giữ **tâm mong muốn** ở một điểm neo đã chọn, không nhận lệnh pan của người chơi và không dùng vị trí nhân vật để bám. Nếu vừa chuyển chế độ với nội suy, tâm thực tế còn di chuyển một thời gian; sau đó khung mới ổn định.

Một màn giải đố trồng cây có toàn bộ ô đất và cổng tưới nằm trong một phòng là ứng viên tốt: người chơi cần so sánh các vị trí, không cần tìm thông tin ngoài khung. Tác giả có thể sắp bố cục để vật quan trọng không nằm dưới thanh công cụ.

### 3.2. Lợi ích và cái giá

**Lợi ích:** giảm việc điều khiển, giữ bố cục dễ học, làm mốc không gian ổn định, thuận lợi cho màn chơi có phạm vi nhỏ. Hướng dẫn “chọn luống ở góc trên bên phải” ít mơ hồ hơn khi góc nhìn không thay đổi.

**Cái giá:** người chơi không tự sửa được một khung nhìn kém. Khi màn hình hẹp hơn, nhân vật đi ra ngoài vùng thấy, hoặc vật trang trí che mục tiêu, camera cố định có thể giấu mất thông tin cần thiết.

Không dùng câu “camera không di chuyển nên không có lỗi camera”. Phải thử màn hình khác tỷ lệ, vị trí HUD khác nhau và đường di chuyển sát mép màn.

### 3.3. Chuyển giữa các góc cố định

Nếu khu vườn có hai sân, có thể dùng hai điểm neo cố định. Cần quy tắc vùng chuyển có chủ sở hữu rõ ràng:

1. Mỗi vùng có ID và khung được tác giả đặt trước.
2. Khi nhân vật đi vào vùng mới, bộ điều phối nhận một yêu cầu chuyển.
3. Quy tắc ưu tiên chọn đúng một yêu cầu.
4. Chuyển theo `cut` hoặc `blend` đã định trước.
5. Tránh đổi qua lại khi nhân vật đứng sát ranh giới bằng vùng kích hoạt có độ trễ không gian hoặc điều kiện vào/ra tách nhau.

Một `cut` làm thay đổi khung ngay. Một `blend` thay đổi trạng thái camera theo thời gian; nó không nhất thiết là hòa hai ảnh. Cinemachine mô tả rõ sự khác biệt này trong hệ chuyển camera của nó. [Unity Cinemachine 3.1: Camera control and transitions](https://docs.unity3d.com/Packages/com.unity.cinemachine@3.1/manual/concept-camera-control-transitions.html)

Trong trò chơi có di chuyển tương đối theo camera, một lần cắt làm hướng “tiến lên” đổi đột ngột có thể gây khó hiểu. Phải quyết định giữ hướng di chuyển hiện hành đến khi người chơi thả cần, hay đổi ngay theo khung mới; không để hai script vô tình chọn hai cách khác nhau.

## 4. Camera bám theo: theo chủ thể nhưng không sao chép mọi rung động

### 4.1. Chọn điểm neo, không mặc định chọn tâm mô hình

Điểm neo nên phản ánh thông tin cần theo dõi:

- Người làm vườn di chuyển: chọn điểm logic ổn định trên nhân vật.
- Xe chở cây: chọn điểm trên thân xe hoặc trọng tâm thiết kế, không chọn bánh đang quay.
- Xem một nhóm luống: chọn điểm quan tâm do gameplay cung cấp, không gắn cứng vào một hoạt ảnh trang trí.

Với camera 2D không xoay:

\[
\mathbf c_{desired}=\mathbf p_{target}+\mathbf o
\]

Trong đó `o` là độ lệch theo thế giới. Khi `o = (0, 0)`, chủ thể có xu hướng nằm giữa khung nếu không bị giới hạn và đã hết độ trễ.

Muốn chủ thể nằm về bên trái màn hình, tâm camera phải nằm **bên phải** chủ thể. Ví dụ viewport rộng `800`, zoom `1`, nhân vật cần ở `x_screen = 280` thì:

\[
c_x=p_x+(400-280)=p_x+120.
\]

Đây là độ lệch thế giới. Trong 3D, độ lệch có thể được diễn giải trong hệ trục thế giới, hệ trục nhân vật hoặc một rig không xoay theo hoạt ảnh. Chọn nhầm hệ trục khiến camera quay vòng khi nhân vật chỉ quay người tại chỗ.

### 4.2. Bám chính xác hay bám có độ trễ?

Bám chính xác đặt `actual = desired` mỗi lần cập nhật. Nó phản hồi nhanh, dễ kiểm tra, phù hợp một số trò chơi 2D cần định vị rõ. Tuy nhiên, nó cũng đưa mọi thay đổi của điểm neo vào hình ảnh.

Bám có độ trễ làm camera tiến dần tới đích. Nó có thể giảm dao động nhỏ nhưng không chữa sai thời điểm cập nhật. Nếu nhân vật được cập nhật sau camera, camera vẫn đang bám một vị trí cũ.

Với đích đứng yên và thời gian bước `dt`, bài dùng nội suy mũ theo chu kỳ bán rã `h`:

\[
\alpha=1-2^{-dt/h},\qquad
\mathbf c_{new}=\mathbf c_{old}+\alpha(\mathbf c_{goal}-\mathbf c_{old}).
\]

`h` có đơn vị giây, phải dương; `h = 0` được code quy ước riêng là bám tức thì. Sau thời gian `h`, sai số còn một nửa **khi đích không đổi và không có tác động khác**. Với `h = 0.1`, camera ở `1000`, đích ở `1400`, sau `0.1 s` camera ở `1200`.

Công thức tránh cách làm `lerp(current, target, 0.1)` mỗi khung, vốn thay đổi tốc độ hội tụ theo số khung. Nhưng nó **không bảo đảm** quỹ đạo giống hệt nhau ở mọi tần số khi đích đang di chuyển, dữ liệu đầu vào được lấy mẫu khác nhau hoặc giới hạn có hiệu lực vào những thời điểm khác nhau. Đừng biến một tính chất toán học có điều kiện thành lời hứa cho cả trò chơi.

### 4.3. Mất mục tiêu và dịch chuyển tức thời

Hãy đặt quy tắc trước khi lỗi xảy ra:

| Tình huống | Chính sách trong ví dụ | Lựa chọn khác cần thiết kế riêng |
|---|---|---|
| Chưa có mục tiêu | Giữ tâm thực tế hiện tại | Chuyển sang góc tổng quan mặc định |
| Mục tiêu tạm biến mất | Giữ khung, không đọc tham chiếu lỗi | Giữ vị trí cuối, chờ thời hạn rồi đổi chế độ |
| Mục tiêu được gán lại | Tiếp tục bám từ khung hiện tại | Cắt ngay nếu là hồi sinh/chuyển khu vực |
| Mục tiêu dịch chuyển xa | Caller quyết định có yêu cầu `cut` hay không | Fade màn, khung trung gian, tái định vị rig |

Ví dụ chọn “giữ khung thực tế” khi mất mục tiêu, không tiếp tục trôi tới vị trí đích cũ. Đây là một lựa chọn có chủ ý, không phải quy tắc duy nhất đúng.

## 5. Camera do người chơi điều khiển: một hợp đồng đầu vào khác

### 5.1. Điều khiển cái gì?

Trong bản đồ khu vườn 2D, người chơi có thể kéo để đổi tâm quan sát và dùng bàn phím để pan. Trong khu trưng bày 3D, họ có thể xoay quanh một chậu cây nhưng không di chuyển điểm quan tâm. Cả hai đều là camera do người chơi điều khiển, nhưng quyền hạn rất khác nhau.

Không đồng nhất “manual” với “tự do tuyệt đối”. Người chơi có thể chỉ được đổi yaw/pitch, chỉ được pan trong một nền bản đồ hoặc chỉ được zoom trong một khoảng đọc được nhãn.

### 5.2. Đại lượng tốc độ khác đại lượng dịch chuyển

Đây là lỗi phổ biến nhất khi ghép chuột và bàn phím:

| Loại đầu vào | Đơn vị sau chuẩn hóa | Cách tích hợp |
|---|---|---|
| Phím pan hoặc cần analog | Trục vô thứ nguyên, thường trong `[-1, 1]` | Nhân tốc độ thế giới/giây và `dt` |
| Chuột kéo đã tích lũy | Pixel CSS trong khoảng lấy mẫu | Đổi sang đơn vị thế giới, **không nhân `dt` thêm** |
| Chuột xoay tương đối | Đơn vị dịch chuyển đầu vào | Nhân độ nhạy góc/đơn vị, không tự coi là tốc độ |
| Cần analog xoay | Mức yêu cầu tốc độ quay | Nhân tốc độ góc/giây và `dt` |

Nếu đã cộng các `movementX` của mọi sự kiện vào một delta cho khung hiện tại, nhân tổng đó với `dt` sẽ làm cùng một thao tác chuột quay khác nhau khi tần số khung hình thay đổi.

Với quy ước **kéo tấm bản đồ**, người chơi kéo nội dung sang phải `80` pixel CSS ở zoom `2`: camera phải sang trái `80 / 2 = 40` đơn vị thế giới. Nếu thiết kế là “đẩy camera sang phải” thì dấu ngược lại; phải đặt tên và giải thích thao tác, không đoán từ một dấu trừ.

### 5.3. Quyền điều khiển phải có đường thoát

Khi UI nhận thao tác kéo thanh cuộn, camera không được đồng thời pan nền. Khi mất focus, thả phím bị bỏ lỡ không được làm camera trôi mãi. Khi đóng chế độ xem bản đồ, delta chuột chưa dùng phải được xóa thay vì phát lại lúc mở tiếp.

Pointer Lock thích hợp với kiểu xoay tương đối liên tục trong một số camera 3D; nó không bắt buộc cho thao tác kéo bản đồ thông thường. API cần xử lý việc vào/thoát khóa và tương tác người dùng theo trình duyệt, không thể giả định tải trang là khóa chuột thành công. [MDN: Pointer Lock API](https://developer.mozilla.org/en-US/docs/Web/API/Pointer_Lock_API)

Hợp đồng đầu vào tối thiểu:

- Chỉ chế độ có quyền mới nhận lệnh pan/xoay.
- UI có thể chặn đầu vào camera bằng cờ rõ ràng.
- Mỗi delta được tiêu thụ tối đa một lần.
- Mất focus, đóng overlay hoặc đổi chế độ thì xóa delta tích lũy và trạng thái phím phù hợp.
- Cho phép đổi độ nhạy và đảo trục khi thiết kế dùng xoay; không bắt mọi người thích cùng một tốc độ.

## 6. Một bộ điều phối, nhiều chiến lược tạo khung nhìn

### 6.1. Dòng dữ liệu một chiều

```mermaid
flowchart TD
    A["Trạng thái gameplay đã cập nhật"] --> D["Bộ điều phối quyền camera"]
    B["Lệnh chế độ và chuyển cảnh"] --> D
    C["Đầu vào đã qua UI và focus"] --> D
    D --> E{"Chế độ đang có quyền"}
    E --> F["FIXED: điểm neo tác giả"]
    E --> G["FOLLOW: mục tiêu cộng độ lệch"]
    E --> H["MANUAL: tích hợp lệnh người chơi"]
    F --> I["Áp giới hạn và chính sách mất dữ liệu"]
    G --> I
    H --> I
    I --> J["Cắt hoặc cập nhật trạng thái thực tế"]
    J --> K["Một trạng thái camera dùng cho vẽ và chọn điểm"]
```

Các chiến lược có thể cùng tồn tại trong bộ nhớ nhưng không cùng ghi kết quả cuối. Chỉ bộ điều phối tạo `actual` được renderer sử dụng. Nếu cần blend hai đề xuất, chính bộ điều phối tính blend rồi xuất một trạng thái cuối, không để hai controller kéo nhau.

### 6.2. Bảng chuyển trạng thái trong ví dụ

| Từ | Sang | Khởi tạo đích mới | Khung ngay tại lệnh chuyển |
|---|---|---|---|
| Bất kỳ | `FIXED` có anchor | Điểm neo được truyền vào | Giữ nguyên nếu không `cut`; đặt tới anchor hợp lệ nếu `cut` |
| Khác `FIXED` | `FIXED` không anchor | Tâm đang hiển thị | Giữ hình, tương đương đóng băng khung |
| Bất kỳ | `FOLLOW` | Mục tiêu hiện tại + offset | Giữ nguyên nếu không `cut`; áp đích nếu có `cut` |
| Khác `MANUAL` | `MANUAL` | Tâm đang hiển thị | Giữ hình, không nhảy tới gốc thế giới |
| `MANUAL` | `MANUAL` | Giữ đích manual đang có | Không đặt lại đích mỗi khung |

Dòng cuối đặc biệt quan trọng. Nếu mỗi khung gọi “bật manual” rồi đặt đích manual bằng vị trí đang hiển thị, bộ làm mượt liên tục bị xóa phần đích chưa đi tới. Chỉ khởi tạo khi **thực sự chuyển vào** chế độ.

Lệnh `cut` trong bài là thay đổi tư thế tức thời theo yêu cầu gameplay. Nó khác việc “làm mượt rất nhanh” và không phụ thuộc `dt`. Đối với hồi sinh, cắt tới vị trí mới có thể hợp lý hơn việc camera bay xuyên qua cả khu vườn.

### 6.3. Thứ tự vòng lặp

Một thứ tự dễ kiểm tra cho mô hình không có vật lý nội suy:

1. Thu thập và chuẩn hóa đầu vào.
2. Cập nhật trạng thái mô phỏng của nhân vật.
3. Tạo điểm neo camera từ trạng thái vừa cập nhật.
4. Giải quyết lệnh đổi chế độ.
5. Cập nhật camera một lần.
6. Dùng cùng snapshot camera để vẽ và chuyển tọa độ tương tác trong khung.
7. Xóa delta đầu vào đã tiêu thụ.

Khi mô phỏng dùng bước cố định nhưng hình vẽ được nội suy, camera nên quan sát một tư thế trình bày nhất quán với nhân vật đang được vẽ. Không tùy tiện trộn vị trí vật lý mới nhất và vị trí nội suy cũ. Unity cung cấp `LateUpdate` sau `Update`, một điểm móc thường dùng cho camera bám khi nhân vật di chuyển trong `Update`; điều đó không tự giải quyết mọi cách kết hợp vật lý, animation và nội suy. [Unity: MonoBehaviour.LateUpdate](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/MonoBehaviour.LateUpdate.html)

## 7. Toán tối thiểu cho camera trực giao 2D

### 7.1. Quy ước của ví dụ

- Thế giới có trục `x` sang phải, `y` xuống dưới.
- Camera không xoay; `center` là tâm khung theo thế giới.
- `viewport.width` và `viewport.height` tính bằng pixel CSS, không phải mặc định số pixel vật lý trên màn hình.
- `zoom = z > 0` là số pixel CSS trên một đơn vị thế giới.
- Zoom tăng thì vật thể lớn hơn trên màn hình và vùng thế giới nhìn thấy nhỏ hơn.
- HUD được vẽ trong hệ màn hình riêng, không chịu phép biến đổi camera.

Với điểm thế giới `p`, tâm camera `c`, viewport `W × H`:

\[
s_x=(p_x-c_x)z+W/2,\qquad s_y=(p_y-c_y)z+H/2.
\]

Phép đổi ngược:

\[
p_x=(s_x-W/2)/z+c_x,\qquad p_y=(s_y-H/2)/z+c_y.
\]

Ví dụ `c=(1000,600)`, `W=800`, `H=450`, `z=2`, điểm thế giới `(1100,650)` xuất hiện ở `(600,325)` pixel CSS. Tâm camera luôn ánh xạ tới tâm viewport `(400,225)` trong mô hình không xoay này.

### 7.2. Giới hạn phải tính cả nửa khung

Thế giới trải từ `L` đến `R` theo trục x. Nửa bề rộng khung trong thế giới là:

\[
h_x=\frac{W}{2z}.
\]

Nếu thế giới đủ rộng, miền tâm hợp lệ là:

\[
L+h_x\le c_x\le R-h_x.
\]

Không chỉ clamp tâm vào `[L, R]`: cách đó vẫn cho nửa khung nhìn ra ngoài nền. Trục y áp dụng tương tự.

Nếu `R-L < 2h_x`, **không có tâm nào** giữ toàn bộ khung trong thế giới. Ví dụ thế giới rộng `300` nhưng khung nhìn rộng `800`: không thể giải bằng một phép clamp thông thường. Code đặt tâm ở giữa thế giới theo trục đó và chấp nhận phần nền ngoài. Một game thực có thể thêm nền trang trí, letterbox, đổi zoom tối thiểu hoặc giới hạn tỷ lệ viewport. Đó là quyết định trình bày, không phải một lỗi số học cần che giấu.

### 7.3. Zoom và resize có thể làm thay đổi miền hợp lệ

Khi zoom từ `2` về `1`, nửa khung tăng gấp đôi. Một tâm hợp lệ trước đó có thể không hợp lệ nữa. Ví dụ camera ở sát hàng rào phải phải lùi vào trong để không lộ nền trống.

Bộ điều khiển dưới đây tái áp giới hạn **ngay** khi đổi zoom hoặc viewport. Vì vậy thao tác cấu trúc này có thể dịch tâm tức thời. Nó không hứa giữ điểm dưới con trỏ khi zoom và không nội suy tỷ lệ phóng đại. Nếu muốn zoom bám con trỏ, cần giữ điểm thế giới dưới con trỏ trước/sau phép đổi bằng một quy tắc riêng, rồi giải xung đột với giới hạn.

## 8. Cài đặt tham chiếu: một camera, ba chế độ

### 8.1. Hợp đồng chạy ví dụ

Đoạn JavaScript sau tự chứa, không cần package ngoài. Lưu toàn bộ code block vào một file do người học tự chọn rồi chạy với Node.js có hỗ trợ cú pháp JavaScript hiện đại. Code chỉ tính trạng thái và kiểm thử; **không tạo cửa sổ, không render hình, không gọi API engine**.

Đầu vào `panX`, `panY` là mức yêu cầu tốc độ; `dragX`, `dragY` là tổng dịch chuyển kéo bằng pixel CSS kể từ lần lấy mẫu trước. `enabled: false` chỉ khóa thao tác manual; nó không dừng camera bám. `dt = 0` giữ nguyên trạng thái và bỏ qua mẫu thao tác của lần gọi đó. Khi tạm dừng, lớp tích hợp phải quyết định camera tiếp tục chạy bằng thời gian thực hay dừng, đồng thời xóa đầu vào cũ.

`setMode`, `setTarget`, `setViewport`, `setZoom` là các lệnh rời rạc. `step` được gọi một lần mỗi khung camera. Mọi dữ liệu vector đầu vào được sao chép; thay đổi đối tượng đầu vào sau lệnh không tự thay đổi camera.

```js
"use strict";

function number(value, name) {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new TypeError(`${name} must be a finite number`);
  }
  return value;
}
function point(value, name) {
  if (value === null || typeof value !== "object") {
    throw new TypeError(`${name} must be a point`);
  }
  return {
    x: number(value.x, `${name}.x`),
    y: number(value.y, `${name}.y`)
  };
}
function positive(value, name) {
  number(value, name);
  if (value <= 0) throw new RangeError(`${name} must be positive`);
  return value;
}
function clamp(value, lo, hi) {
  return Math.max(lo, Math.min(hi, value));
}
function fitAxis(value, lo, hi, halfView) {
  if (hi - lo < 2 * halfView) return (lo + hi) / 2;
  return clamp(value, lo + halfView, hi - halfView);
}

class GardenCamera {
  constructor({ world, viewport, center, zoom = 1,
                offset = { x: 0, y: 0 }, halfLife = 0.1,
                panSpeed = 240 }) {
    const min = point(world.min, "world.min");
    const max = point(world.max, "world.max");
    if (max.x <= min.x || max.y <= min.y) {
      throw new RangeError("world must have positive area");
    }
    const width = positive(viewport.width, "viewport.width");
    const height = positive(viewport.height, "viewport.height");
    positive(zoom, "zoom");
    number(halfLife, "halfLife");
    number(panSpeed, "panSpeed");
    if (halfLife < 0 || panSpeed < 0) {
      throw new RangeError("halfLife and panSpeed cannot be negative");
    }
    this._world = { min, max };
    this._viewport = { width, height };
    this._zoom = zoom;
    this._offset = point(offset, "offset");
    this._halfLife = halfLife;
    this._panSpeed = panSpeed;
    this._center = this._fit(point(center, "center"));
    this._fixed = { ...this._center };
    this._manual = { ...this._center };
    this._target = null;
    this._mode = "FIXED";
  }
  _fit(p) {
    const w = this._world;
    const v = this._viewport;
    return {
      x: fitAxis(p.x, w.min.x, w.max.x, v.width / (2 * this._zoom)),
      y: fitAxis(p.y, w.min.y, w.max.y, v.height / (2 * this._zoom))
    };
  }
  _goal() {
    if (this._mode === "FIXED") return this._fit(this._fixed);
    if (this._mode === "MANUAL") return this._fit(this._manual);
    if (this._target === null) return { ...this._center };
    return this._fit({
      x: this._target.x + this._offset.x,
      y: this._target.y + this._offset.y
    });
  }
  snapshot() {
    return {
      mode: this._mode,
      center: { ...this._center },
      zoom: this._zoom,
      viewport: { ...this._viewport }
    };
  }
  setTarget(target) {
    this._target = target === null ? null : point(target, "target");
  }
  setMode(mode, { anchor = null, cut = false } = {}) {
    if (!["FIXED", "FOLLOW", "MANUAL"].includes(mode)) {
      throw new RangeError("unknown camera mode");
    }
    if (typeof cut !== "boolean") throw new TypeError("cut must be boolean");
    const newAnchor = anchor === null ? null : point(anchor, "anchor");
    if (mode !== "FIXED" && newAnchor !== null) {
      throw new TypeError("anchor is only valid for FIXED mode");
    }
    const previous = this._mode;
    if (mode === "FIXED") {
      if (newAnchor !== null) this._fixed = newAnchor;
      else if (previous !== "FIXED") this._fixed = { ...this._center };
    }
    if (mode === "MANUAL" && previous !== "MANUAL") {
      this._manual = { ...this._center };
    }
    this._mode = mode;
    if (cut) this._center = this._goal();
    return this.snapshot();
  }
  setViewport(viewport) {
    const width = positive(viewport.width, "viewport.width");
    const height = positive(viewport.height, "viewport.height");
    this._viewport = { width, height };
    this._center = this._fit(this._center);
    this._manual = this._fit(this._manual);
  }
  setZoom(zoom) {
    positive(zoom, "zoom");
    this._zoom = zoom;
    this._center = this._fit(this._center);
    this._manual = this._fit(this._manual);
  }
  step(dt, input = {}) {
    number(dt, "dt");
    if (dt < 0) throw new RangeError("dt cannot be negative");
    let x = number(input.panX ?? 0, "panX");
    let y = number(input.panY ?? 0, "panY");
    const dragX = number(input.dragX ?? 0, "dragX");
    const dragY = number(input.dragY ?? 0, "dragY");
    const enabled = input.enabled ?? true;
    if (typeof enabled !== "boolean") {
      throw new TypeError("enabled must be boolean");
    }
    if (dt === 0) return this.snapshot();
    if (this._mode === "MANUAL" && enabled) {
      const length = Math.hypot(x, y);
      if (length > 1) { x /= length; y /= length; }
      this._manual = this._fit({
        x: this._manual.x + x * this._panSpeed * dt - dragX / this._zoom,
        y: this._manual.y + y * this._panSpeed * dt - dragY / this._zoom
      });
    }
    const goal = this._goal();
    const alpha = this._halfLife === 0
      ? 1 : -Math.expm1(-Math.LN2 * dt / this._halfLife);
    this._center = this._fit({
      x: this._center.x + (goal.x - this._center.x) * alpha,
      y: this._center.y + (goal.y - this._center.y) * alpha
    });
    return this.snapshot();
  }
  worldToScreen(worldPoint) {
    const p = point(worldPoint, "worldPoint");
    return {
      x: (p.x - this._center.x) * this._zoom + this._viewport.width / 2,
      y: (p.y - this._center.y) * this._zoom + this._viewport.height / 2
    };
  }
  screenToWorld(screenPoint) {
    const p = point(screenPoint, "screenPoint");
    return {
      x: (p.x - this._viewport.width / 2) / this._zoom + this._center.x,
      y: (p.y - this._viewport.height / 2) / this._zoom + this._center.y
    };
  }
}

let checks = 0;
function assert(condition, label) {
  checks++;
  if (!condition) throw new Error(`FAIL: ${label}`);
}
function near(actual, expected, label, epsilon = 1e-8) {
  assert(Math.abs(actual - expected) <= epsilon,
         `${label}: got ${actual}, expected ${expected}`);
}
function throws(action, label) {
  let didThrow = false;
  try { action(); } catch { didThrow = true; }
  assert(didThrow, label);
}
function make(extra = {}) {
  return new GardenCamera({
    world: { min: { x: 0, y: 0 }, max: { x: 2000, y: 1200 } },
    viewport: { width: 800, height: 450 },
    center: { x: 1000, y: 600 },
    ...extra
  });
}

const c = make();
near(c.worldToScreen({ x: 1000, y: 600 }).x, 400, "center maps to middle x");
near(c.worldToScreen({ x: 1000, y: 600 }).y, 225, "center maps to middle y");
c.setTarget({ x: 1400, y: 600 });
c.step(1, { panX: 1, dragX: 80 });
near(c.snapshot().center.x, 1000, "FIXED ignores target and pan");
c.setMode("FOLLOW");
near(c.snapshot().center.x, 1000, "mode switch without cut preserves pose");
c.step(0.1);
near(c.snapshot().center.x, 1200, "one half-life halves stationary error");
c.step(0);
near(c.snapshot().center.x, 1200, "zero time does not move");
c.setTarget(null);
c.step(1);
near(c.snapshot().center.x, 1200, "lost target holds actual pose");
c.setMode("FIXED", { anchor: { x: 700, y: 600 }, cut: true });
near(c.snapshot().center.x, 700, "explicit cut to fixed marker");
c.setMode("MANUAL");
near(c.snapshot().center.x, 700, "manual entry preserves pose");

const instant = make({ halfLife: 0 });
instant.setMode("MANUAL");
instant.step(0.5, { panX: 1 });
near(instant.snapshot().center.x, 1120, "pan uses world units per second");
const beforeDiagonal = instant.snapshot().center;
instant.step(0.5, { panX: 1, panY: 1 });
const afterDiagonal = instant.snapshot().center;
near(Math.hypot(afterDiagonal.x - beforeDiagonal.x,
                afterDiagonal.y - beforeDiagonal.y), 120, "diagonal is normalized");
instant.setZoom(2);
const beforeDrag = instant.snapshot().center.x;
instant.step(1 / 60, { dragX: 80 });
near(instant.snapshot().center.x, beforeDrag - 40, "drag CSS pixels divided by zoom");
const beforeBlocked = instant.snapshot().center.x;
instant.step(1, { panX: 1, dragX: 80, enabled: false });
near(instant.snapshot().center.x, beforeBlocked, "UI blocks manual input");
const mapped = instant.worldToScreen({ x: 1100, y: 650 });
const restored = instant.screenToWorld(mapped);
near(restored.x, 1100, "screen/world inverse x");
near(restored.y, 650, "screen/world inverse y");

const repeated = make();
repeated.setMode("MANUAL");
repeated.step(0.1, { panX: 1 });
near(repeated.snapshot().center.x, 1012, "manual desired is ahead of actual");
repeated.setMode("MANUAL");
repeated.step(0.1);
near(repeated.snapshot().center.x, 1018, "same-mode command retains pending goal");

const edge = make({ center: { x: 0, y: 0 }, halfLife: 0 });
near(edge.snapshot().center.x, 400, "left edge includes half view width");
near(edge.snapshot().center.y, 225, "top edge includes half view height");
edge.setTarget({ x: 2000, y: 1200 });
edge.setMode("FOLLOW", { cut: true });
near(edge.snapshot().center.x, 1600, "right edge includes half view width");
near(edge.snapshot().center.y, 975, "bottom edge includes half view height");
edge.setViewport({ width: 1200, height: 700 });
near(edge.snapshot().center.x, 1400, "resize reapplies x bounds immediately");
near(edge.snapshot().center.y, 850, "resize reapplies y bounds immediately");

const small = make({
  world: { min: { x: 0, y: 0 }, max: { x: 300, y: 200 } }
});
near(small.snapshot().center.x, 150, "small world centered on x");
near(small.snapshot().center.y, 100, "small world centered on y");

const aliased = make();
const source = { x: 1200, y: 600 };
aliased.setTarget(source);
source.x = 0;
aliased.setMode("FOLLOW", { cut: true });
near(aliased.snapshot().center.x, 1200, "target values are copied");
const externalSnapshot = aliased.snapshot();
externalSnapshot.center.x = -900;
near(aliased.snapshot().center.x, 1200, "snapshot cannot mutate camera");
throws(() => aliased.setZoom(0), "zero zoom rejected");
throws(() => aliased.step(-1), "negative dt rejected");
throws(() => aliased.step(NaN), "non-finite dt rejected");
throws(() => aliased.setTarget({ x: Infinity, y: 0 }), "bad target rejected");
throws(() => aliased.setMode("UNKNOWN"), "unknown mode rejected");
throws(() => aliased.setMode("FOLLOW", { anchor: { x: 0, y: 0 } }),
       "fixed anchor cannot silently affect another mode");
throws(() => aliased.setViewport({ width: 0, height: 450 }),
       "empty viewport rejected");
near(aliased.snapshot().zoom, 1, "failed zoom setter leaves previous zoom");
near(aliased.snapshot().center.x, 1200, "failed setters preserve center");

function followAfterOneSecond(hz) {
  const camera = make({ halfLife: 0.12 });
  camera.setTarget({ x: 1400, y: 700 });
  camera.setMode("FOLLOW");
  for (let i = 0; i < hz; i++) camera.step(1 / hz);
  return camera.snapshot().center;
}
const at30 = followAfterOneSecond(30);
const at144 = followAfterOneSecond(144);
near(at30.x, at144.x, "stationary target rate equivalence x");
near(at30.y, at144.y, "stationary target rate equivalence y");
near(at30.x, 1400 - 400 * 2 ** (-1 / 0.12), "analytic stationary solution");

const walk = make({ halfLife: 0 });
walk.setMode("MANUAL");
for (let i = 0; i < 250; i++) {
  walk.step(0.01 + (i % 3) * 0.01, {
    panX: Math.sin(i * 0.17) * 2,
    panY: Math.cos(i * 0.13) * 2,
    dragX: Math.sin(i * 0.3) * 35,
    dragY: Math.cos(i * 0.23) * 27
  });
  const lo = walk.screenToWorld({ x: 0, y: 0 });
  const hi = walk.screenToWorld({ x: 800, y: 450 });
  assert(lo.x >= -1e-8, "walk left containment");
  assert(lo.y >= -1e-8, "walk top containment");
  assert(hi.x <= 2000 + 1e-8, "walk right containment");
  assert(hi.y <= 1200 + 1e-8, "walk bottom containment");
  const p = { x: 25 + i * 3, y: 17 + i * 2 };
  const q = walk.screenToWorld(walk.worldToScreen(p));
  near(q.x, p.x, "walk inverse x");
  near(q.y, p.y, "walk inverse y");
}
console.log(`PASS ${checks} checks`);
console.log("stationary-follow x after 1s:", at30.x.toFixed(6));
```

### 8.2. Vì sao tách manual goal khỏi actual?

Khi người chơi đẩy camera sang phải, lệnh làm tăng `_manual`. Camera thực tế có thể đang tiến dần tới điểm ấy. Nếu chỉ cộng lệnh vào `_center`, sau đó ở nhánh bám lại ghi đè `_center`, đầu vào manual sẽ bị mất hoặc gây giật tùy thứ tự.

Tách hai trạng thái cũng đặt ra một lựa chọn quan trọng: sau khi thả phím, camera còn tiếp tục hội tụ tới đích manual đã tích lũy. Trong game cần dừng tức thì theo tay, dùng `halfLife = 0` cho manual hoặc thiết kế bộ điều khiển vận tốc/dừng khác. Đừng áp cùng một độ trễ cho mọi chế độ chỉ vì code cho phép.

Khi đích manual tới giới hạn, code clamp luôn `_manual`, không chỉ clamp `_center`. Nếu đích được tích lũy quá xa ngoài thế giới, người chơi phải giữ phím ngược rất lâu để “trả nợ” một khoảng không nhìn thấy. Việc chặn đích tránh hiện tượng đó trong mô hình này.

### 8.3. Vì sao dùng `Math.expm1`?

Biểu thức `-Math.expm1(-k * dt)` tương đương `1 - exp(-k * dt)` về mặt toán học. Nó tránh mất độ chính xác do trừ hai số rất gần nhau khi bước thời gian rất nhỏ. Đây không phải một mô hình camera khác và không làm cho toàn bộ hệ trở thành nội suy chính xác theo mọi quỹ đạo.

### 8.4. Giới hạn số học và cấu hình

Code kiểm tra giá trị hữu hạn, diện tích thế giới dương và zoom dương. Nó không phải bộ làm sạch dữ liệu tùy ý cho tọa độ gần giới hạn biểu diễn `Number`: thế giới cực lớn hoặc zoom cực nhỏ có thể làm các phép cộng/chia mất ý nghĩa thực tế. Trong dự án, đặt miền cấu hình phù hợp, chẳng hạn zoom thiết kế từ `0.5` đến `3`, và dùng đơn vị thế giới có độ lớn hợp lý.

Các thuộc tính bắt đầu bằng `_` là quy ước nội bộ trong ví dụ, không phải bảo vệ truy cập của ngôn ngữ. Caller phải dùng API công khai; phiên bản thư viện có thể dùng private fields để bảo vệ bất biến tốt hơn.

## 9. Từ kiểm thử trạng thái sang hình ảnh và tương tác

### 9.1. Kết quả tham chiếu và điều nó chứng minh

Khi chạy trọn code, chương trình in số kiểm tra đã qua và giá trị x của phép thử bám một giây. Hai dòng cuối có dạng:

```text
PASS 1539 checks
stationary-follow x after 1s: 1398.759843
```

Các kiểm tra bao phủ:

- Camera cố định không nhận lệnh di chuyển của chế độ khác.
- Chuyển không cắt giữ tư thế tại thời điểm lệnh.
- Bám mục tiêu đứng yên theo bán rã đã định nghĩa.
- Mất mục tiêu không đọc giá trị lỗi.
- Vào manual không nhảy về `(0,0)`.
- Lệnh manual lặp lại không xóa đích chưa hội tụ.
- Chuột kéo được đổi đơn vị theo zoom.
- Trục chéo không nhanh hơn chỉ vì có hai thành phần bằng một.
- Tọa độ màn hình/thế giới đảo ngược nhất quán.
- Giới hạn tâm tính đúng kích thước khung và trường hợp thế giới quá nhỏ.
- Setter lỗi không làm hỏng trạng thái đã kiểm tra.
- Cùng đích đứng yên cho kết quả gần nhau ở 30 và 144 bước/giây.

Đó là bằng chứng về logic và số học của mô hình. Nó **không** chứng minh camera thoải mái khi chơi, không bị tường che trong 3D, không rung với hệ vật lý cụ thể hoặc hiển thị đúng trên mọi thiết bị. Những điều đó cần tích hợp và quan sát hình ảnh thật.

### 9.2. Ghép với Canvas 2D mà không làm lệch hệ tọa độ

Với Canvas, tư thế camera có thể được biểu diễn bởi ma trận scale và translate. Trong hệ pixel CSS đang dùng:

`screen = world * zoom + (viewport / 2 - center * zoom)`.

Nếu backing store được tạo theo tỷ lệ `dpr` và renderer vẽ bằng đơn vị CSS, hệ số scale cho thế giới là `dpr * zoom`; phần translate cũng nhân `dpr`. Phải xóa canvas với transform phù hợp, rồi đặt transform thế giới và cuối cùng đặt lại transform HUD. Không tiếp tục nhân `translate` từ khung trước mà quên reset.

`setTransform` của Canvas đặt lại ma trận bằng các thành phần được truyền vào, khác với việc tiếp tục nhân dồn một transform mới. Khi dùng nó, cần giữ rõ đơn vị CSS và đơn vị backing store ở mọi bước. [MDN: CanvasRenderingContext2D.setTransform](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/setTransform)

Ví dụ thao tác chọn ô: trước hết đổi vị trí pointer từ tọa độ trang sang tọa độ tương đối bên trong canvas; nếu kích thước hiển thị khác viewport logic thì đổi tỷ lệ; sau đó gọi `screenToWorld` bằng **snapshot tương ứng hình đang thấy**. Với canvas có CSS transform phức tạp, chỉ trừ `getBoundingClientRect().left/top` có thể chưa đủ; cần xử lý phép biến đổi đó hoặc tránh nó trong bản mẫu.

### 9.3. Đồng hồ và lúc quay lại tab

`requestAnimationFrame` cung cấp timestamp tính bằng mili giây và phải được yêu cầu lại cho khung sau. Trong một lớp tích hợp dùng giây, hiệu timestamp cần chia `1000`. Không đặt tốc độ pan theo “đơn vị mỗi callback”, vì nhịp callback phụ thuộc môi trường hiển thị. [MDN: Window.requestAnimationFrame](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame)

Bộ điều khiển số học chấp nhận `dt` dương lớn. Điều này giữ kiểm thử công thức rõ ràng nhưng không thay lớp quản lý vòng đời. Nếu tab ngủ năm phút rồi dùng cả khoảng đó để tích hợp phím đang giữ, manual camera có thể chạy thẳng tới biên. Một chính sách bản mẫu phù hợp là:

1. Khi tài liệu mất hoạt động, xóa phím đang giữ và delta chuột.
2. Khi hoạt động trở lại, đặt lại timestamp trước; khung trở lại có `dt = 0`.
3. Sau đó tiếp tục lấy các bước bình thường.
4. Quyết định độc lập mô phỏng thế giới có tạm dừng hay tiến triển hay không.

Không âm thầm dùng một `dt` bị cap cho camera nhưng thời gian chuyển cảnh lại dùng đồng hồ khác rồi chờ chúng khớp chính xác. Nếu cap là chủ ý để giới hạn độ nhảy, cần ghi rõ phần thời gian nào được bỏ qua.

### 9.4. Quy trình quan sát tối thiểu

Dựng một nền lưới có số tọa độ, một nhân vật hình tròn và một thanh HUD. Vẽ thêm điểm neo, tâm actual và tâm desired bằng màu khác nhau. Không chỉ nhìn nhân vật: chính các đường lưới giúp thấy camera có rung hay không.

Thử tuần tự:

1. `FIXED`: nhân vật đi hết phòng, camera không tự bám.
2. `FOLLOW`: nhân vật đi, dừng, đổi hướng, tới hàng rào.
3. `MANUAL`: pan bằng phím, kéo bằng chuột, mở UI rồi kéo UI.
4. Chuyển `FOLLOW → MANUAL → FOLLOW` khi nhân vật đứng và khi đang đi.
5. Đổi viewport hẹp/rộng, zoom vào/ra sát mép.
6. Mất focus khi đang giữ phím, quay lại và không bấm tiếp.
7. Bỏ mục tiêu, gán lại mục tiêu mới và thử cả chuyển mềm lẫn cắt.

Ghi lại chế độ, tâm actual, tâm desired, viewport, zoom và timestamp khi gặp lỗi. Một video “hình bị giật” thiếu những trạng thái đó có thể không đủ phân biệt sai đầu vào, sai cập nhật hay sai render.

## 10. Mở rộng sang 3D mà không đổi nguyên tắc phân quyền

### 10.1. Theo vị trí khác theo hướng

Trong 3D, một camera có thể giữ vị trí cố định nhưng liên tục quay nhìn một tượng cây. Nó là cố định về vị trí, tự động về hướng. Một camera orbit có thể theo tâm nhân vật nhưng người chơi điều khiển yaw/pitch. Không để thao tác quay nhân vật vô tình ghi đè yaw mà người chơi vừa chọn, trừ khi đó là thiết kế đã công bố.

Cinemachine 3.1 tách các thành phần điều khiển vị trí và hướng; phần vị trí có những hành vi như Follow, Orbital Follow và Position Composer. Tên này là ví dụ cách một hệ thống tổ chức chức năng, không thay thế việc đọc cấu hình phiên bản package đang dùng. [Unity Cinemachine 3.1: Cinemachine Camera component](https://docs.unity3d.com/Packages/com.unity.cinemachine@3.1/manual/CinemachineCamera.html)

### 10.2. Một mô hình orbit để suy luận

Chọn hệ trục `Y` lên trên, tâm quan tâm `t`, bán kính `r > 0`, góc phương vị `θ`, góc cao `φ` tính từ mặt phẳng ngang. Một quy ước tọa độ nhất quán có thể là:

\[
\mathbf c=\mathbf t+r(\cos\varphi\sin\theta,\ \sin\varphi,\ \cos\varphi\cos\theta).
\]

Sau đó hướng nhìn được xác định theo `t - c` và một quy tắc up phù hợp engine. Đây là quy ước toán học của ví dụ; dấu trục forward và thứ tự quay của engine có thể khác.

Các tham số không được bỏ qua:

- `θ` có thể wrap để tránh góc tích lũy quá lớn.
- `φ` thường giới hạn tránh đi qua cực nếu không thiết kế cơ chế đổi up.
- `r` có khoảng nhỏ/lớn để tránh nhìn từ trong đối tượng hoặc không còn đọc được chi tiết.
- Độ nhạy chuột là radian/đơn vị delta; độ nhạy cần analog là radian/giây.
- Tắt hay bật auto-recenter phải có quy tắc, không giành lại hướng khi người chơi vẫn đang quan sát.

Nội suy từng góc Euler một cách ngây thơ qua ranh giới `359° → 1°` có thể chọn đường vòng gần trọn một lượt. Cần xử lý góc ngắn nhất hoặc dùng nội suy orientation thích hợp. Chỉ nội suy vị trí cũng không bảo đảm đường camera không xuyên tường. Kiểm tra che khuất và va chạm của camera là một lớp ràng buộc riêng, không có trong bộ điều khiển 2D ở trên.

### 10.3. Đừng dùng thay đổi phép chiếu để che mọi vấn đề

Trong trực giao, đổi zoom thay đổi kích thước biểu kiến đồng đều theo mô hình đã nêu. Trong phối cảnh, thay đổi FOV và di chuyển camera không phải một phép biến đổi tương đương: chúng thay đổi quan hệ không gian nhìn thấy theo những cách khác nhau.

Nếu camera không thấy cả nhân vật lẫn luống cây, lựa chọn có thể là đổi vị trí, đổi khoảng cách, chọn góc cố định mới, đổi bố cục màn chơi hoặc chuyển sang xem bản đồ. Tăng FOV vô điều kiện chỉ để nhét mọi thứ vào khung có thể làm chi tiết khó đọc và thay đổi cảm giác không gian.

## 11. Sản phẩm mẫu: ba công việc trong cùng một khu vườn

### 11.1. Dữ kiện và tiêu chí

Bản mẫu có nền thế giới `2000 × 1200` đơn vị. Viewport chuẩn `800 × 450` pixel CSS. Nhân vật đi với tốc độ tối đa `160` đơn vị/giây. Người chơi thực hiện ba công việc độc lập:

- **Sắp cây trong phòng trưng bày:** cần nhìn đồng thời các ô đất và bảng hướng dẫn.
- **Đi bộ giữa các luống:** cần thấy nhân vật và phần đường sắp đi tới.
- **Tìm luống cần tưới trên bản đồ:** cần tự xem khu vực ở xa, rồi quay lại chỗ nhân vật.

Đầu ra thiết kế là bảng quy tắc camera, sơ đồ chuyển và biên bản kiểm thử. Chưa có dữ liệu playtest, nên các con số dưới đây là cấu hình khởi đầu cần thử, không phải kết luận tối ưu.

| Công việc | Lựa chọn ban đầu | Tham số/điểm neo | Lý do và điều phải kiểm tra |
|---|---|---|---|
| Phòng trưng bày | `FIXED` | Tác giả đặt khung đủ ô đất; zoom riêng cho phòng | Không bắt người chơi pan để so sánh cây; thử tỷ lệ hẹp và vùng HUD |
| Đi bộ | `FOLLOW` | Điểm neo logic, offset ban đầu `(0,0)`, bán rã `0.1 s` | Tự giữ chủ thể trong vùng quan sát; đo độ trễ khi đổi hướng |
| Bản đồ | `MANUAL` | Vào từ tâm đang thấy; tốc độ pan `240` đơn vị/s, zoom ban đầu `1` | Cho phép xem xa; thử kéo, UI và trở về nhân vật |

### 11.2. Quy trình chuyển cụ thể

1. Khi vào bản đồ, lấy tâm actual hiện tại để khởi tạo manual. Không dùng lại một tâm bản đồ từ lần mở rất lâu trước nếu chưa có chủ ý lưu trạng thái ấy.
2. Tạm dừng hay không tạm dừng nhân vật là chính sách gameplay riêng. Dù chọn cách nào, tránh để cùng các phím mũi tên vừa điều khiển nhân vật vừa pan bản đồ ngoài ý muốn.
3. Đóng bản đồ bằng lệnh `FOLLOW` không cắt: camera bắt đầu quay về vị trí mục tiêu hiện hành. Nếu game cho nhân vật tiếp tục đi trong lúc xem bản đồ, khoảng quay về có thể lớn; cần thử thời gian người chơi mất thông tin.
4. Có nút “về nhân vật ngay” thực hiện cắt rõ ràng nếu phù hợp trải nghiệm. Không lén cắt khi người chơi đang đọc một khu vực khác.
5. Vào phòng trưng bày có thể chọn anchor cố định và một kiểu chuyển đã thiết kế. Khi ra phòng, trả quyền bám; xóa các delta thao tác của chế độ cũ.

### 11.3. Kiểm tra bằng số thay vì chỉ chỉnh cảm giác

Với tốc độ nhân vật `160` đơn vị/giây và zoom `1`, một khung rộng `800` đơn vị cho khoảng `400` đơn vị từ tâm tới cạnh theo trục ngang, nếu nhân vật ở giữa. Camera bám có độ trễ làm vị trí nhân vật lệch khỏi giữa khi đang di chuyển. Ở biên thế giới, camera bị giới hạn và chủ thể có thể tiến gần cạnh màn.

Vì thế không được kết luận “tầm nhìn trước luôn bằng `400 / 160 = 2.5 s`”. Con số `2.5 s` chỉ là tỷ lệ khoảng cách/tốc độ cho tình huống hình học cụ thể; nó chưa tính độ trễ, đổi hướng, kích thước nhân vật, vật che, giới hạn, HUD hoặc mục tiêu nằm ngoài trục di chuyển.

Một phép thử thực tế hơn: cho nhân vật đi theo đường có lối rẽ, ghi vị trí màn hình của dấu chỉ lối rẽ và thời điểm nó bắt đầu đọc được. Sau đó so sánh người chơi có đủ thông tin để chọn đường hay không. Chất lượng camera gắn với nhiệm vụ, không chỉ với sai số bám tính bằng đơn vị thế giới.

### 11.4. Bốn lựa chọn thiết kế có thể bảo vệ bằng lý do

- **Một nơi ghi tư thế:** làm lỗi thứ tự thực thi có thể truy ra được, thay vì thêm script sửa chồng script.
- **Vào manual từ actual:** giữ tính liên tục đúng với hình người chơi vừa thấy, không nhầm với đích chưa đạt.
- **Chuột dùng delta, phím dùng vận tốc:** mỗi thiết bị giữ đúng đơn vị, không đưa FPS vào độ nhạy một cách vô tình.
- **Giới hạn sau khi biết viewport/zoom:** bảo vệ toàn bộ khung khi có thể, và công khai trường hợp không thể giữ khung trong thế giới.

Nếu bản mẫu dùng công thức bán rã nhưng playtest vẫn khó theo dõi lối đi, hãy thay chính sách bố cục hoặc quyền điều khiển. Không nhất thiết thêm nhiều tầng làm mượt hơn.

### 11.5. Đầu ra hoàn chỉnh có thể tái hiện

Dùng lớp `GardenCamera` và hàm `make` ở mục 8 với **một instance mới**; không tiếp tục trạng thái cuối bộ kiểm thử. Giữ viewport `800 × 450`, zoom `1`, half-life `0.1 s`, panSpeed `240`, y mục tiêu và camera đều bằng `600`. Chuỗi lệnh dưới đây là một biên bản đầu ra số học, không phải kết quả playtest hoặc video đã render.

| Bước và lệnh theo thứ tự | Chế độ sau lệnh | Tâm actual x sau bước | Điều được nghiệm thu |
|---|---|---:|---|
| Khởi tạo bằng `make()` | `FIXED` | `1000` | Chưa có đầu vào thì giữ điểm neo ban đầu |
| Gán target `(1400,600)`, gọi `setMode("FOLLOW")`, rồi `step(0.1)` | `FOLLOW` | `1200` | Một bán rã thu hẹp sai số đứng yên từ 400 xuống 200 |
| Gọi `setMode("MANUAL")`, rồi `step(0.1,{panX:1})` | `MANUAL` | `1212` | Goal bắt đầu từ actual 1200 rồi tăng tới 1224; không nhảy tới đích bám 1400 |
| Gọi lại `setMode("MANUAL")`, rồi `step(0.1)` | `MANUAL` | `1218` | Goal vẫn 1224; lệnh lặp không xóa phần hội tụ còn lại |
| Gọi `setMode("FOLLOW")`, rồi `step(0.1)` | `FOLLOW` | `1309` | Trả quyền bám từ actual 1218; nửa khoảng tới 1400 bằng 91 |
| Gọi `setTarget(null)`, rồi `step(0.1)` | `FOLLOW` | `1309` | Nhánh mất mục tiêu giữ khung thực tế, không trôi tới đích cũ |

Ghép bảng này với bảng lựa chọn ba công việc ở mục 11.1, sơ đồ quyền ở mục 6 và code đầy đủ ở mục 8 tạo thành sản phẩm tham chiếu đầu-cuối: có yêu cầu, cấu hình, thuật toán, đầu ra và điều kiện đạt. Với phòng nhỏ hơn khung, thay điều kiện “không lộ nền ngoài” bằng chính sách căn giữa đã nêu ở mục 7.2; không thể nghiệm thu một bất biến hình học vô nghiệm. Trước khi phát hành bản chơi, bổ sung bằng chứng quan sát đường đi, HUD, UI và thiết bị thực, vì bảng trạng thái không chứng minh chất lượng hình ảnh.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách kiểm chứng và hướng sửa |
|---|---|---|
| Vào bản đồ thì nhảy về góc trên trái | Manual khởi tạo bằng `(0,0)` | Log actual trước/sau lệnh; khởi tạo từ tư thế đang hiển thị |
| Vừa bám vừa pan, hình rung hoặc mất lệnh | Hai controller cùng ghi camera | Đếm số nơi ghi tư thế mỗi khung; gom quyền ghi về bộ điều phối |
| Kéo chuột cùng quãng nhưng tốc độ khác theo FPS | Nhân `dt` vào delta đã tích lũy | Phát lại cùng tổng delta với nhiều cách chia khung; bỏ phép nhân thời gian thừa |
| Đi chéo pan nhanh hơn | Chưa giới hạn độ dài vector trục | So khoảng đường trong một giây; normalize khi độ dài vượt một, không phá mức analog nhỏ |
| Giữ phím ngược lâu mà camera chưa rời biên | Đích manual tích lũy ở rất xa ngoài nền | Vẽ cả actual lẫn manual goal; chặn đích vào miền hợp lệ |
| Bấm ô đất bị lệch khi camera đang đuổi | Dùng desired để đổi tọa độ hoặc sai tỷ lệ CSS | Vẽ điểm chọn lại lên màn; dùng trạng thái đã vẽ và kiểm tra đơn vị |
| Camera rung khi nhân vật chạy đều | Camera đọc trạng thái khác pha với hình nhân vật | Log thứ tự cập nhật và nguồn transform; dùng tư thế trình bày nhất quán |
| Thấy nền ngoài dù tâm không ra khỏi bản đồ | Chỉ clamp tâm vào mép thế giới | Vẽ bốn góc viewport trong thế giới; trừ nửa kích thước khung vào miền tâm |
| Viewport lớn làm clamp bất thường | Thế giới nhỏ hơn khung, cận dưới vượt cận trên | Kiểm tra từng trục; chọn căn giữa/zoom/nền ngoài thay vì clamp khoảng vô nghiệm |
| Đóng overlay rồi camera vẫn trôi | Trạng thái phím hoặc delta cũ không được xóa | Mất focus khi giữ phím; reset đầu vào trên sự kiện vòng đời thích hợp |
| Bật manual mỗi khung khiến cảm giác trễ khó hiểu | Mỗi lần bật lại reset goal bằng actual | Log thay đổi mode thật; chỉ seed goal khi chuyển từ chế độ khác |
| Camera 3D tự quay lại trong lúc đang quan sát | Auto-recenter không nhường quyền | Log nguồn thay đổi yaw/pitch; tách đầu vào thủ công và điều kiện lấy lại quyền |

Đừng sửa triệu chứng “rung” bằng cách tăng độ trễ trước khi biết sai ở đâu. Tắt làm mượt để kiểm tra thứ tự, sau đó mới thêm lại chính sách chuyển động cần thiết.

## Bài thực hành

### Bài 1 — Chọn kiểu camera bằng thông tin cần thấy

Ba bản mẫu độc lập:

- A: trò xếp cây trong một phòng, tất cả ô chơi phải được so sánh cùng lúc.
- B: nhân vật đi bộ qua khu vườn dài, người chơi chỉ dùng một tay trên thiết bị thử nghiệm.
- C: bản đồ quản lý cho phép chọn luống ở xa, không có một nhân vật bắt buộc ở giữa hình.

Chọn kiểu camera ban đầu cho từng mẫu. Với mỗi lựa chọn, viết một lợi ích, một rủi ro và một phép thử có thể khiến bạn thay đổi quyết định. Không trả lời chỉ bằng tên kiểu.

### Bài 2 — Đổi tọa độ và kéo bản đồ

Camera 2D không xoay có tâm `(1000,600)`, viewport `800 × 450`, zoom `2`.

1. Điểm thế giới `(1100,650)` nằm ở đâu trên màn hình?
2. Điểm màn hình `(200,125)` ứng với tọa độ thế giới nào?
3. Trong chế độ kéo tấm bản đồ, tổng drag `(80,-40)` pixel CSS làm đích camera thay đổi bao nhiêu theo thế giới? Không có phím pan; chưa chạm giới hạn.
4. Vì sao không nhân kết quả ở câu 3 với `dt` lần nữa?

### Bài 3 — Thế giới nhỏ hơn khung

Thế giới có x từ `0` tới `600`, y từ `0` tới `400`. Viewport `800 × 450`, zoom `1`, không xoay.

1. Có miền tâm nào giúp toàn bộ khung nằm trong thế giới không?
2. Chính sách ví dụ sẽ chọn tâm nào?
3. Zoom tối thiểu bao nhiêu để khung vừa trong thế giới ở cả hai trục, nếu được phép đổi zoom đồng đều? Bỏ qua HUD và phần đệm.

### Bài 4 — Chuyển chế độ không xóa đích

Đây là một ca độc lập: dùng camera mới ở `FIXED`, không chạm biên, actual ban đầu ở `x=1000`, half-life `0.1 s`, panSpeed `240` đơn vị/giây. Không có drag hoặc lệnh đổi zoom:

1. Vào manual rồi giữ pan phải trong `0.1 s`: manual goal và actual mới là bao nhiêu?
2. Ngay sau đó gọi lại `setMode("MANUAL")`, thả phím và cập nhật `0.1 s`: actual phải là bao nhiêu theo code?
3. Nếu lệnh lặp lại sai lầm reset goal bằng actual, kết quả khác ra sao?

### Bài 5 — Dữ liệu mới và thời điểm cập nhật

Tại khung đang vẽ, nhân vật ở world `x=1400`, actual camera ở `x=1200`, desired camera ở `x=1400`. Viewport rộng `800`, zoom `1`, không xoay và cùng y.

1. Nhân vật được vẽ ở screen x nào?
2. Nếu click đúng chỗ nhân vật nhưng đổi ngược bằng desired, hệ tương tác suy ra world x nào?
3. Viết thứ tự lấy dữ liệu giúp tránh lỗi này trong vòng lặp có mô phỏng bước cố định và render nội suy. Nêu rõ tư thế nào được dùng cho nhân vật và camera.

### Bài 6 — Thiết kế quan sát 3D không giành quyền

Một trò chăm cây 3D dùng orbit quanh chậu. Người chơi kéo chuột để đổi góc; cần analog được dùng trong cấu hình khác. Tác giả muốn tự đưa góc nhìn về phía trước sau một khoảng không thao tác.

Viết hợp đồng gồm: chủ thể quan tâm, thành phần do người chơi điều khiển, đơn vị chuột và cần, điều kiện auto-recenter được phép bắt đầu, việc gì xảy ra khi có thao tác mới, giới hạn pitch và tình huống chậu cây che khuất. Không cần cài đặt va chạm 3D.

<details>
<summary>Gợi ý tự đối chiếu sau khi đã làm</summary>

**Bài 1:** A thường bắt đầu bằng cố định để hỗ trợ so sánh bố cục; rủi ro là tỷ lệ màn hình hẹp làm mất ô hoặc bị HUD che, nên thử các tỷ lệ mục tiêu. B thường bắt đầu bằng bám để giảm thao tác một tay; rủi ro là không đủ nhìn trước, nên thử lối rẽ và đổi hướng bằng người dùng thực. C thường bắt đầu bằng manual để cho xem bất kỳ luống nào; rủi ro mất phương hướng, nên thử tìm một luống chỉ định và quay về mốc. Đây là lựa chọn có lý do, không phải định luật cấm kiểu khác.

**Bài 2:** (1) `(600,325)`; (2) `(900,550)`; (3) `(-40,+20)` đơn vị thế giới cho đích camera; (4) drag đã là dịch chuyển trong khoảng lấy mẫu, không phải tốc độ. Nhân `dt` thêm làm sai đơn vị và gây phụ thuộc cách chia khung.

**Bài 3:** (1) Không: bề rộng và bề cao khung đều lớn hơn thế giới. (2) Căn giữa tại `(300,200)` và chấp nhận nền ngoài theo chính sách ví dụ. (3) Cần `zoom >= max(800/600,450/400) = 4/3`. Tại `4/3`, trục x vừa khít; bề cao khung là `337.5`, nên trục y có khoảng dư. Đây là giới hạn toán học, chưa xét tính đọc được hay phong cách hình ảnh.

**Bài 4:** (1) Goal bằng `1024`; actual bằng `1012`, vì sau một bán rã đi được nửa sai số `24`. (2) Giữ goal `1024`; actual thành `1018`. (3) Nếu reset goal thành `1012`, camera đứng ở `1012` khi không có lệnh mới, làm mất phần hội tụ còn lại. Việc gọi cùng mode không nên đồng nghĩa bắt đầu lại chế độ.

**Bài 5:** (1) `(1400-1200)+400 = 600`. (2) `(600-400)+1400 = 1600`, lệch `200` đơn vị. (3) Tạo tư thế trình bày nhân vật bằng nội suy, dùng điểm neo tương thích từ tư thế đó để cập nhật camera, chụp trạng thái camera, rồi vẽ và đổi tọa độ bằng trạng thái phù hợp hình đang hiển thị. Nếu tương tác được xử lý ở bước mô phỏng khác, cần mang theo dữ liệu thời điểm hoặc quy tắc ánh xạ rõ ràng thay vì tự thay camera hiện tại.

**Bài 6:** Một hợp đồng hợp lý giữ tâm quan tâm trên chậu, cho người chơi sở hữu yaw/pitch, dùng góc/đơn vị delta chuột và góc/giây cho trục cần. Auto-recenter chỉ bắt đầu khi không có thao tác đủ lâu và không mở UI đang cần quan sát; thao tác mới hủy hoặc nhường quyền ngay theo quy tắc đã chọn. Pitch có miền tránh cực theo thiết kế, radius có miền đọc được. Nếu bị che, phải có lớp xử lý che khuất hoặc bố cục; chỉ đổi hướng bằng đầu vào không tự giải quyết vật cản.

</details>

## Câu hỏi tự kiểm tra

Trước khi mang bộ điều khiển vào engine, hãy tự giải thích được:

1. Vì sao “cố định” phải nêu rõ là cố định vị trí, hướng hay cả hai?
2. Tại sao chọn điểm neo theo hoạt ảnh bàn tay có thể làm camera khó chịu dù công thức bám đúng?
3. Nếu không cắt, vào manual nên lấy actual hay desired làm trạng thái bắt đầu? Hệ quả nhìn thấy là gì?
4. Tại sao thay zoom có thể làm camera dịch tâm dù không có lệnh pan?
5. Công thức bán rã có chứng minh quỹ đạo bám một mục tiêu chuyển động giống hệt nhau ở mọi FPS không?
6. Một bộ kiểm thử Node.js vượt qua toàn bộ assertions vẫn còn bỏ trống những kiểm tra nào của trải nghiệm camera?

<details>
<summary>Đáp án gợi ý cho sáu câu tự kiểm tra</summary>

1. “Cố định” chỉ có nghĩa khi biết thành phần bị khóa: camera đứng yên vẫn có thể quay về mục tiêu. Nếu không nêu vị trí, hướng và phép chiếu, hai người có thể cài hai hành vi khác nhau mà cùng gọi là fixed.
2. Bàn tay dao động theo hoạt ảnh không phải mốc quan sát ổn định. Camera sao chép chuyển động phụ ấy sẽ làm cả nền rung; chọn điểm neo logic hoặc rig ổn định, rồi kiểm tra thời điểm lấy tư thế trình bày.
3. Lấy actual, vì đó là khung người chơi đang thấy. Desired có thể còn ở xa do làm mượt; lấy desired làm trạng thái vào manual sẽ tạo bước nhảy không được yêu cầu.
4. Zoom thay đổi nửa kích thước viewport theo thế giới, nên miền tâm hợp lệ thay đổi. Gần mép, việc tái áp giới hạn buộc tâm dời vào trong; đó là chính sách hình học cần thông báo, không phải lệnh pan bí mật.
5. Không. Tính tương đương của công thức ở đây áp cho đích không đổi với cùng thời gian tích lũy, không có giới hạn hay thay đổi chính sách xen vào. Đích chuyển động được lấy mẫu khác theo FPS có thể cho quỹ đạo khác; phải thử thêm trường hợp động.
6. Các assertions kiểm tra trạng thái và số học, chưa kiểm tra render, tường che trong 3D, thứ tự engine thực, HUD, tương tác thiết bị hoặc sự thoải mái khi chơi. Cần tích hợp bản mẫu và quan sát nhiệm vụ thật; không dùng một dòng PASS làm bằng chứng cho toàn bộ trải nghiệm.

</details>

## Checklist nghiệm thu

- [ ] Lập bảng chỉ rõ ai điều khiển vị trí, hướng và phép chiếu ở từng nhiệm vụ.
- [ ] Xác nhận chỉ bộ điều phối ghi trạng thái camera cuối trong mỗi khung.
- [ ] Chạy lại ví dụ và đối chiếu cả `PASS 1539 checks` lẫn x bám một giây `1398.759843`.
- [ ] Tái hiện chuỗi chuyển ở mục 11.5; actual lần lượt đạt 1200, 1212, 1218 và 1309.
- [ ] Kiểm tra vào manual từ actual; lệnh cùng mode không reset goal đang chờ.
- [ ] Phát lại cùng tổng drag với cách chia khung khác; không nhân thêm `dt` vào delta.
- [ ] Kiểm tra pan chéo không vượt tốc độ cực đại và trục analog nhỏ không bị chuẩn hóa quá mức.
- [ ] Dùng snapshot tương ứng hình đang thấy cho vẽ và đổi tọa độ chọn điểm; thử một click khi camera còn trễ.
- [ ] Thử resize và zoom ở bốn mép; kiểm tra cả thế giới nhỏ hơn viewport theo từng trục.
- [ ] Bỏ/gán lại mục tiêu và thử chuyển mềm/cắt; đối chiếu chính sách giữ khung khi mất mục tiêu.
- [ ] Mất focus khi đang giữ phím và kéo UI; xác nhận không trôi camera hoặc phát lại delta cũ.
- [ ] Quan sát bản dựng thực với HUD và thiết bị mục tiêu; phân biệt lỗi hình ảnh với kiểm thử số học đã qua.

## Tổng kết

Khi dựng bản mẫu, giữ một bảng cấu hình theo **chế độ và nhiệm vụ**, không chỉ một biến `cameraSpeed` dùng cho mọi thứ. Bảng nên ghi: nguồn mục tiêu, nguồn đầu vào, đơn vị, giới hạn, kiểu chuyển, chính sách mất mục tiêu và đồng hồ được dùng. Thử một chế độ rõ ràng trước, sau đó mới kết hợp ba chế độ qua bộ điều phối.

Nguyên tắc cốt lõi là: **chọn người có quyền quyết định khung hình, giữ các đơn vị và thời điểm nhất quán, rồi kiểm chứng rằng khung hình cung cấp đúng thông tin để chơi**. Làm mượt là một công cụ của thiết kế ấy, không phải thiết kế ấy.

## Tài liệu tham khảo

1. [Godot 4.5 — Camera2D](https://docs.godotengine.org/en/4.5/classes/class_camera2d.html): điểm xuất phát để đối chiếu camera 2D, giới hạn, làm mượt và tâm khung thực tế trong Godot. Không suy tên thuộc tính giữa các phiên bản.
2. [Unity Cinemachine 3.1 — Camera control and transitions](https://docs.unity3d.com/Packages/com.unity.cinemachine@3.1/manual/concept-camera-control-transitions.html): quyền camera hoạt động, blend và cut trong Cinemachine.
3. [Unity Cinemachine 3.1 — Cinemachine Camera component](https://docs.unity3d.com/Packages/com.unity.cinemachine@3.1/manual/CinemachineCamera.html): cách hệ này phân tách hành vi vị trí và hướng.
4. [Unity 6000.0 — MonoBehaviour.LateUpdate](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/MonoBehaviour.LateUpdate.html): thứ tự callback so với `Update`; cần đối chiếu thêm pipeline trình bày của dự án cụ thể.
5. [MDN — Window.requestAnimationFrame](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame): timestamp, vòng gọi một lần và cách đặt lịch khung tiếp theo.
6. [MDN — Pointer Lock API](https://developer.mozilla.org/en-US/docs/Web/API/Pointer_Lock_API): đầu vào tương đối và vòng đời khóa con trỏ cho những chế độ cần nó.
7. [MDN — CanvasRenderingContext2D.setTransform](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/setTransform): đặt ma trận hiển thị mà không vô tình cộng dồn transform giữa các khung.

Code, dữ kiện khu vườn, bài tập và phép suy luận số học trong bài là mô hình học tập tự chứa. Các tài liệu trên dùng để đối chiếu API và khái niệm tương ứng; bài không tuyên bố đã chạy thử renderer, engine, Pointer Lock hay hiển thị Mermaid.
