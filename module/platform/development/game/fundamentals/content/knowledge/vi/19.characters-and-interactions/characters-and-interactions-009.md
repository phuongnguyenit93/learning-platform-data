# Truyền đạt trạng thái nhân vật bằng hình ảnh và âm thanh

> **Trọng tâm bài học:** Truyền đạt cùng một trạng thái nhân vật qua hình ảnh, chữ, âm báo và lời đọc từ một nguồn ý nghĩa có thẩm quyền, để người chơi biết điều gì đang đúng và có thể làm gì tiếp. **Nguyên tắc cốt lõi:** Tách trạng thái duy trì khỏi sự kiện một lần, diễn giải đúng một lần rồi phân phối cùng kết quả cho các adapter; mute, giảm chuyển động hay tải lại scene không được làm mất thông tin thiết yếu hoặc phát cue của vòng đời cũ.

## Mục tiêu học tập

1. Phân biệt dữ liệu đang đúng với sự kiện vừa xảy ra, rồi chọn phản hồi duy trì hoặc phản hồi một lần.
2. Lập bảng ý nghĩa để một trạng thái có thể được nhận ra mà không chỉ dựa vào màu hoặc một tiếng âm báo.
3. Tách tầng luật chơi, tầng diễn giải và adapter trình bày; xác định bên nào sở hữu pin, pose, âm lặp và lời nhắc.
4. Dùng ngưỡng vào/ra khác nhau, số phiên và thứ tự sự kiện để tránh cảnh báo rung qua lại hoặc phát lại lời cũ.
5. Viết bộ dựng mô hình phản hồi có hàng đợi hữu hạn, ưu tiên rõ ràng, lựa chọn giảm chuyển động và âm lượng âm báo độc lập.
6. Kiểm tra hợp đồng bằng trace xác định, sau đó nêu những điều chỉ có thể đánh giá trong engine và qua thử nghiệm tự nguyện.

Một robot trong khu vườn đang đứng yên. Người chơi bấm tưới, nghe một tiếng ngắn nhưng không thấy cây thay đổi. Robot hết nước, đang trong thời gian chờ, bị giữ bởi cửa sổ giao diện, hay nút bấm chưa được nhận? Nếu bốn nguyên nhân dùng cùng một tiếng “bíp”, hiệu ứng có thể đúng kỹ thuật nhưng phản hồi vẫn sai mục đích.

Bài học này xây dựng cầu nối giữa **trạng thái có thẩm quyền của nhân vật** và **thông tin người chơi nhận được**. Hình ảnh, âm báo, chữ và lời đọc phải diễn tả cùng một ý nghĩa; chúng không được trở thành những bộ luật gameplay riêng. Ta dùng robot chăm cây, pin, bình nước và trạm sạc. Toàn bộ ví dụ là mô hình trò chơi phi bạo lực, không liên quan chấn thương hay hoạt động của thiết bị ngoài đời.

## 1. Bối cảnh và kiến thức chuẩn bị

Cần biết hàm, mảng, đối tượng, vòng lặp và kiểm tra điều kiện trong JavaScript; hiểu snapshot là bản sao dữ liệu tại một thời điểm. Không cần thư viện dựng hình hoặc âm thanh để chạy ví dụ số học. Bài này không triển khai bộ điều khiển chuyển động, hệ thống vật lý, bộ đọc màn hình hoặc bộ trộn âm thanh hoàn chỉnh.

## 2. Từ dữ liệu nội bộ đến quyết định của người chơi

### 2.1. “Có hiệu ứng” khác “đã hiểu được”

Phản hồi hữu ích trả lời ít nhất một trong các câu hỏi:

- **Tôi đang ở trạng thái nào?** Robot đang chờ, di chuyển, tưới hay đã dừng?
- **Điều gì vừa thay đổi?** Bình vừa hết nước hay đang hết từ trước?
- **Vì sao thao tác không thực hiện được?** Bình hết nước khác robot đang bận.
- **Tôi có thể làm gì tiếp?** Tìm điểm châm nước, về trạm sạc hoặc chờ thao tác hiện tại kết thúc.
- **Tín hiệu thuộc về ai?** Robot đang điều khiển hay một robot trang trí ngoài màn hình?

Một vòng sáng đẹp không mặc nhiên trả lời được năm câu hỏi này. Tương tự, thêm nhiều âm báo có thể làm thông tin kém rõ hơn nếu mọi trạng thái đều đòi chen lên trước.

Thiết kế bắt đầu bằng **ý nghĩa và hành động tiếp theo**, không bắt đầu bằng thư mục hiệu ứng. “Pin thấp, cần tìm trạm sạc” là ý nghĩa. Vòng pin ba vạch, nhãn “Pin thấp” và âm báo `battery-low` là các cách mã hóa ý nghĩa ấy.

### 2.2. Ba lớp không nên trộn

| Lớp | Sở hữu điều gì? | Không nên tự làm |
|---|---|---|
| Mô phỏng gameplay | Pin, nước, vị trí, điều kiện tưới, thời điểm hoàn thành | Gọi HUD để hỏi còn được tưới không |
| Bộ diễn giải phản hồi | Chọn dấu hiệu đang đúng, chuyển sự kiện sang ý nghĩa, ưu tiên và lọc | Trừ nước, cộng điểm hay đặt lại cooldown |
| Adapter trình bày | Đặt chữ, chọn pose, quản lý voice và âm lặp thực tế | Suy ra việc tưới thành công từ animation hoặc tiếng phát xong |

Đây là hợp đồng kiến trúc của ví dụ. Một engine có thể gộp các đối tượng vào cùng scene, nhưng quyền quyết định vẫn cần tách. Đặc biệt, callback “âm thanh kết thúc” không phải bằng chứng giao dịch tưới cây đã commit.

Ta có thể chụp snapshot tại cuối tick mô phỏng, diễn giải một lần, sau đó phân phối cùng một mô hình cho HUD, nhân vật, captions và audio. Công nghệ signal/event hữu ích để chuyển thông tin, nhưng không tự quy định thứ tự và quyền sở hữu. Godot mô tả signal như cơ chế để node phản ứng trước sự kiện mà giảm liên kết trực tiếp; thứ tự xử lý của mô hình ở bài này vẫn do ta thiết kế. [Tài liệu Godot về signals](https://docs.godotengine.org/en/stable/getting_started/step_by_step/signals.html).

### 2.3. Trạng thái và sự kiện có tuổi thọ khác nhau

| Dữ kiện | Loại | Cách trình bày phù hợp |
|---|---|---|
| Pin bằng 18/100 | Trạng thái | Thanh và số hiện tại |
| Robot đang trong vùng pin thấp | Trạng thái có nhớ | Badge, nhãn và mô tả đọc lại |
| Vừa đi từ ngoài vào vùng pin thấp | Sự chuyển trạng thái | Một thông báo ngắn, có thể kèm một âm báo |
| Vừa tưới xong luống cây | Sự kiện | Dấu xác nhận hoặc lời báo hữu hạn |
| Tưới đang diễn ra | Trạng thái | Pose và ý định âm lặp |
| Một yêu cầu tưới bị từ chối vì hết nước | Sự kiện có nguyên nhân | Lời giải thích cụ thể, không đổi lượng nước |

Đặt `play("battery-low")` trong mọi frame mà pin nhỏ hơn 20 tạo hàng chục lệnh phát mỗi giây. Đặt badge pin thấp chỉ trong callback “vào vùng thấp” lại làm mất badge khi người chơi mở HUD sau sự kiện ấy. Hai lỗi ngược nhau đến từ việc không tách **giá trị đang đúng** và **cạnh chuyển đổi**.

## 3. Thiết kế từ một bảng ý nghĩa chung

### 3.1. Từ vựng cho robot trong khu vườn

Ví dụ sử dụng các đơn vị riêng của trò chơi:

- Pin là số nguyên từ 0 đến 100 điểm.
- Bình chứa từ 0 đến 10 đơn vị nước.
- `tick` là số nguyên không âm; mô phỏng mẫu dùng 60 tick/giây.
- `locomotion` gồm `idle` và `moving`.
- `action` gồm `none` và `watering`.
- Pin bằng 0 nghĩa là robot dừng trong mô hình; không có ý nghĩa y tế.
- Đầu vào hợp lệ nhưng đến sai vòng đời hoặc quá cũ bị bỏ qua, không sửa snapshot.

| Ý nghĩa | Hình ảnh trong thế giới | Dấu hiệu HUD không phụ thuộc màu | Âm thanh hoặc lời đọc |
|---|---|---|---|
| Đang chờ | Pose đứng yên, hướng nhìn ổn định | “Đang chờ” | Không cần âm lặp |
| Di chuyển | Pose theo vận tốc của mô phỏng | “Đang di chuyển” khi xem trạng thái | Không phát lại âm xác nhận mỗi frame |
| Đang tưới | Pose làm việc và tia nước trang trí | “Đang tưới”, mức nước hiện tại | Âm lặp gắn với trạng thái, không phải mỗi input |
| Pin thấp | Biểu tượng pin ít vạch | Hình pin + “Pin thấp” + số pin | Âm báo vào vùng, mô tả có thể đọc lại |
| Hết nước | Biểu tượng giọt gạch chéo | “Hết nước”, mức 0/10 | Chú thích ý nghĩa và nguyên nhân từ chối tưới |
| Đã dừng | Pose dừng thay cho pose làm việc | Hình vuông + “Đã dừng” | Lời ngắn “Hãy về trạm sạc” |
| Tưới thành công | Dấu xác nhận trên đúng luống | “Đã tưới luống cây” | Một cue xác nhận có giới hạn |
| Đang bận | Không khởi động thêm pose tưới | “Chưa thể tưới: robot đang bận” | Không dùng câu “Hết nước” thay thế |

Màu có thể bổ sung phong cách, nhưng không phải mã định danh duy nhất. Trong thiết kế này, người chơi có thể nhận biết badge bằng hình và nhãn khi xem ảnh đơn sắc. Nguyên tắc không chỉ dùng màu được giải thích trong WCAG; áp dụng vào HUD cần thêm kiểm tra tương phản và kích thước thực tế, không chỉ thêm một nhãn nhỏ. [W3C: Use of Color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html).

### 3.2. Dư thừa ý nghĩa, không dư thừa tiếng ồn

Hai cách cùng nói “pin thấp” không nhất thiết có cùng khả năng tiếp nhận:

- Đổi màu cả thanh pin và viền robot vẫn chủ yếu là dấu hiệu thị giác.
- Âm cao hơn và âm lớn hơn vẫn chỉ là kênh nghe, có thể bị nhạc nền che.
- Chữ “Pin thấp” hỗ trợ việc hiểu icon, nhưng vẫn cần nhìn hoặc cần được công cụ đọc tiếp cận.
- Thông tin chữ có cấu trúc, được adapter narration tiếp nhận, mở thêm đường nhận biết qua lời đọc.
- Một chế độ âm báo có thể tùy chọn hỗ trợ nhận biết nhanh, nhưng phải có ánh xạ được học và không bị lẫn các nguồn.

Mục tiêu không phải phát tất cả kênh mọi lúc. Ta xây một nguồn ý nghĩa chung, rồi cho phép người chơi và bối cảnh chọn cách tiếp nhận phù hợp. XAG 103 đề cập việc cung cấp thông tin quan trọng qua nhiều phương thức cảm nhận; bảng robot và các chính sách hàng đợi dưới đây là thiết kế riêng của bài, không phải cấu hình chuẩn của XAG. [Xbox: Additional channels](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues).

### 3.3. Tên gọi phải nhất quán qua các màn

Nếu HUD gọi tài nguyên là “Nước”, thông báo lỗi không nên đột nhiên gọi là “nhiên liệu”. Nếu icon pin thấp có hình pin, narration không nên đọc tên file `low_energy_03.ogg`.

Trong dự án nhiều ngôn ngữ, một cue có thể mang:

- `kind` ổn định, chẳng hạn `denied-water`;
- khóa văn bản và tham số, chẳng hạn lượng nước hiện tại;
- khóa asset âm thanh;
- mức ưu tiên;
- ngữ cảnh nguồn và vòng đời.

Ví dụ chạy được dùng câu tiếng Việt trực tiếp để tự chứa. Khi bản địa hóa, chuyển câu sang catalog văn bản, nhưng không thay `kind` bằng câu đã dịch để làm khóa dedup. Hai câu dịch khác nhau vẫn có thể thuộc cùng một sự kiện, và hai nguyên nhân khác nhau có thể vô tình có cùng câu rút gọn.

## 4. Snapshot, thứ tự, vòng đời và giới hạn tin cậy

### 4.1. Định danh một phiên nhân vật

Mỗi dữ liệu trong bài mang bốn phần ngữ cảnh:

| Trường | Ý nghĩa trong mô hình |
|---|---|
| `scene` | Tên logic của khu vườn |
| `epoch` | Vé vòng đời presentation, phải tăng khi reset bộ diễn giải |
| `entity` | ID robot |
| `generation` | Lần tồn tại của đối tượng mang ID ấy |

Tên scene có thể trùng khi tải lại. Một entity ID có thể được tái sử dụng. Vì vậy, chỉ kiểm tra `scene === "garden"` không chặn được callback của lượt trước.

Bộ diễn giải ở đây quản lý **một robot đang được theo dõi**. Khi đổi robot, scene, nhân vật hoặc lượt chơi, caller gọi `reset` với `epoch` lớn hơn. Tất cả đầu ra cũ cần được adapter hủy theo vé cũ. Đây là lựa chọn vòng đời cục bộ, không phải giao thức mạng và không chứng minh chống gian lận.

### 4.2. Hợp đồng snapshot

Snapshot được gameplay tạo sau khi giải quyết luật trong tick:

- `rev` tăng nghiêm ngặt trong một epoch.
- `tick` không lùi, nhưng hai revision có thể cùng tick nếu hệ thống đã quy định cách xuất bản.
- Dữ liệu phải có đơn vị và khoảng hợp lệ.
- Snapshot sai kiểu hoặc ngoài khoảng làm ví dụ ném lỗi trước khi mutation.
- Snapshot sai context, trùng revision hoặc lùi tick trả lý do từ chối.
- Bộ phản hồi sao chép snapshot; thay đổi đối tượng đầu vào sau đó không làm đổi HUD ngầm.

`rev` không phải `tick`. Tick mô tả thời gian mô phỏng; revision mô tả thứ tự xuất bản. Trong engine thực tế, nên giữ hợp đồng xuất bản đơn giản, chẳng hạn một revision cuối mỗi tick, trước khi cần đến các trường hợp nhiều revision.

### 4.3. Hợp đồng sự kiện một lần

Sự kiện mẫu có thêm `seq` tăng nghiêm ngặt và `kind`. Ta chọn luồng đã được sắp thứ tự trước bộ phản hồi:

- `seq` cũ hoặc bằng watermark bị từ chối.
- Sự kiện thuộc context cũ không tiêu thụ watermark của context hiện tại.
- Sự kiện tương lai so với snapshot mới nhất trả `future` và chưa tiêu thụ `seq`; caller có thể chuyển lại sau snapshot phù hợp.
- Sự kiện quá tuổi trả `expired` và có tiêu thụ watermark để không bị thử lại mãi.
- Không có snapshot thì trả `no-state`.
- Event không hợp lệ về cấu trúc ném lỗi trước khi đổi watermark.

Với hợp đồng này, nhận seq 12 rồi seq 11 sẽ bỏ seq 11. Đó là chủ ý, **không** phải thuật toán khôi phục luồng lệch thứ tự. Nếu sản phẩm có transport lệch thứ tự, thêm bộ đệm/reorder có giới hạn trước lớp này hoặc dùng cơ chế nhận diện khác. Không được đặt nhãn “exactly once toàn hệ thống” cho một watermark trong RAM.

### 4.4. Cùng một trục thời gian

`present(tick)` dùng tick của chính epoch mô phỏng, không dùng timestamp âm thanh, thời gian hệ điều hành hoặc số frame render. Trong ví dụ:

- Tuổi tối đa của notice là 30 tick, tương đương 0,5 giây ở 60 Hz.
- Khoảng cách tối thiểu giữa hai lệnh âm báo một lần là 12 tick, tương đương 0,2 giây.
- Khi tạm dừng mô phỏng, tick không tăng; việc render thêm frame không tự làm pin hoặc TTL thay đổi.
- Reset epoch cho phép tick của lượt mới bắt đầu lại từ 0.

Đây là số liệu học tập. Chúng không phải ngưỡng khả dụng phổ quát, thời lượng đọc tối thiểu, hay cam kết độ trễ nghe được. Adapter audio có đồng hồ và bộ đệm riêng; muốn nói về độ trễ tới loa phải đo ở tầng tương ứng.

## 5. Hysteresis, ưu tiên và chống lời nhắc lỗi thời

### 5.1. Không để pin 20–21 làm cảnh báo rung

Bài chọn ngưỡng:

- Khi chưa ở vùng thấp, vào vùng thấp nếu pin ≤ 20.
- Khi đang ở vùng thấp, chỉ ra khỏi vùng thấp khi pin ≥ 30.
- Vùng 21–29 giữ kết quả trước đó.
- Khi hydrate lần đầu, giá trị ≤ 20 tạo trạng thái thấp, nhưng không giả rằng cạnh vào vừa xảy ra.

Do đó dãy 20, 21, 20, 21 không phát chuỗi vào–ra. Dãy 20, 29, 30 thoát đúng tại 30. Đây là hysteresis theo giá trị, khác việc đợi một khoảng thời gian rồi mới đổi trạng thái. Có thể kết hợp hai cách trong sản phẩm, nhưng phải nêu cả độ trễ lẫn ý nghĩa.

Thanh pin có thể cập nhật chính xác mỗi snapshot trong khi badge giữ hysteresis. Người chơi thấy “Pin 25/100; Pin thấp” không phải mâu thuẫn nếu vùng thoát đã được thiết kế và giải thích nhất quán. Không nên làm tròn số trước khi tính ngưỡng nếu luật gốc dùng giá trị chính xác hơn.

### 5.2. Quy tắc pose và badge không giống nhau

Một pose chính cần một bên thắng:

1. Pin bằng 0: `stopped`.
2. Đang tưới, có nước và còn pin: `watering`.
3. Nếu đang di chuyển: `moving`.
4. Còn lại: `idle`.

Các badge có thể cùng tồn tại. Robot pin 0 và nước 0 được gắn “Đã dừng”, “Pin thấp”, “Hết nước”. Chọn pose dừng không có nghĩa xóa thông tin bình nước.

Một hiệu ứng trang trí không được thắng pose thiết yếu. Nếu clip tưới cần kết thúc phần hồi phục sau khi nước về 0, mô phỏng/animation phải có hợp đồng pha cụ thể hơn. Mẫu nhỏ chủ động ngừng ý định âm lặp khi không còn nước; nó không thay thế toàn bộ máy trạng thái hoạt ảnh.

### 5.3. Ngân sách phản hồi

Hàng đợi mẫu giữ tối đa 8 **loại ý nghĩa đang chờ**. Nhiều sự kiện cùng `kind` được gộp thành một notice có `count`. Mỗi lần present chọn tối đa 2 notice; tối đa 1 cue âm báo được phát lệnh nếu qua khoảng cách 12 tick.

Thứ tự ưu tiên cố định:

| Loại | Điểm ưu tiên |
|---|---:|
| Robot vừa dừng | 100 |
| Vừa vào vùng pin thấp | 80 |
| Bình vừa hết nước | 70 |
| Từ chối thao tác có nguyên nhân | 60 |
| Pin vừa ra khỏi vùng thấp | 50 |
| Châm đầy bình | 40 |
| Tưới thành công | 30 |

Điểm là chính sách thiết kế của khu vườn, không phải thước đo khoa học. Đưa “dừng” lên trước xác nhận tưới giúp giải thích việc robot không còn hoạt động; vẫn cần kiểm tra người chơi có hiểu hành động thành công trước đó hay không.

Notice bị bỏ không đổi gameplay. Quan trọng hơn, **trạng thái hiện tại vẫn tồn tại trong HUD và mô tả đọc lại**. Vì thế, mất một âm báo cạnh chuyển không làm pin thấp biến thành thông tin không thể truy cập.

### 5.4. Lọc tính còn đúng trước khi lấy hai suất

Giả sử giữa hai lần render, pin lần lượt qua 20 rồi lên 40. Queue có cả “Pin thấp” và “Pin đã ra khỏi vùng cảnh báo”. Nếu đọc cả hai ở hiện tại, thông tin đầu đã không còn đúng.

Mẫu loại notice trạng thái đã lỗi thời **trước** khi xếp hạng. Nếu loại sau khi đã lấy hai phần tử đầu, một notice sai có thể chiếm suất của notice hợp lệ thấp ưu tiên hơn. Đây là khác biệt quan trọng khi kiểm tra thuật toán.

Sự kiện lịch sử, chẳng hạn “Đã tưới luống cây”, vẫn có thể đúng dù hiện tại robot đã đứng yên. Ta chỉ lọc những kind đã định nghĩa là lời nhắc về trạng thái hiện hành. Khi mở rộng catalog, cần quyết định mỗi loại thuộc hiện tại hay lịch sử thay vì dùng một điều kiện chung mơ hồ.

## 6. Luồng tích hợp và quyền của người chơi

```mermaid
flowchart TD
  A["Mô phỏng chốt snapshot và event"] --> B["Kiểm tra context, revision, seq và tick"]
  B -->|"Sai hoặc quá cũ"| C["Bỏ có lý do; không đổi gameplay"]
  B -->|"Đúng"| D["Diễn giải pose, badge và cạnh chuyển"]
  D --> E["Lọc lời cũ, gộp kind, áp dụng ngân sách"]
  E --> F["Một mô hình phản hồi trong frame"]
  F --> G["HUD: hình, số, chữ và mô tả đọc lại"]
  F --> H["Adapter âm báo: gain, voice và loop"]
  F --> I["Adapter narration: ý nghĩa có cấu trúc"]
  J["Tùy chọn âm báo và giảm chuyển động"] --> F
  K["Đổi epoch hoặc bỏ scene"] --> L["Hủy handle cũ và reset bộ diễn giải"]
  L --> B
```

Đọc sơ đồ theo thứ tự dữ liệu, không theo thứ tự asset tải xong. Adapter tải âm chậm phải kiểm tra lại vé vòng đời trước khi dùng kết quả. Nếu không tìm được clip `battery-low`, snapshot vẫn có pin thấp; adapter báo chẩn đoán thiếu asset và giữ thông tin còn lại, không biến mất badge.

### 6.1. Chữ xác nhận không thay thế mọi caption

“Đã tưới luống cây” là xác nhận ý nghĩa trong mô hình. Nếu sản phẩm có một âm thanh ngoài màn hình mang thông tin khác, cần chú thích tương ứng với nguồn và ý nghĩa đó; không mặc định phụ đề hội thoại đã bao phủ âm báo trạng thái. XAG 104 phân biệt phụ đề lời nói và chú thích âm thanh rộng hơn. [Xbox: Subtitles and captions](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-104-subtitles-captions).

Trong bài, văn bản notice được tạo từ ý nghĩa ngay cả khi cue bị mute hoặc bị giới hạn bởi ngân sách. Không chờ “âm thanh đã bắt đầu” mới tạo thông tin thay thế. Ngược lại, một dòng chỉ ghi “[bíp]” thường chưa giải thích đủ vì sao robot không tưới.

### 6.2. Lời đọc có thể yêu cầu lại

Đầu ra `narration` là danh sách câu để adapter sử dụng. Nó không có nghĩa là bộ đọc màn hình đã nhận hoặc đã đọc thành tiếng. `describe()` trả trạng thái hiện tại mà không tiêu thụ notice, thuận tiện cho lệnh “Đọc trạng thái robot”.

Một hệ thống thật cần đường nhập có thể tiếp cận để bật lời đọc, dừng lời đọc và nghe lại trạng thái; cần kiểm tra hỗ trợ nền tảng, ngôn ngữ, thứ tự focus và cách ngắt câu. Thông tin chữ được vẽ bằng texture trong canvas không tự trở thành phần tử được công cụ đọc nhận biết. [Xbox: Screen narration](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-106-screen-narration).

### 6.3. Giảm chuyển động là một lựa chọn thật

Mẫu xuất `static-outline` khi giảm chuyển động bật và `single-emphasis` khi tắt. Cả hai chỉ là **yêu cầu trình bày**. Adapter cần hiện outline ổn định hoặc một nhấn mạnh nhẹ đã thiết kế, không rung camera hoặc nhấp nháy toàn màn để báo pin thấp.

Tùy chọn giảm chuyển động không được làm mất nhãn pin thấp. W3C giải thích việc cho phép vô hiệu hóa chuyển động không thiết yếu do tương tác; lấy nguyên tắc đó làm câu hỏi thiết kế, không suy ra rằng một boolean đã bảo đảm mọi trải nghiệm đều phù hợp. [W3C: Animation from Interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html).

### 6.4. Âm báo độc lập với narration và master mute

`sound` trong code nghĩa là **âm báo trạng thái của mẫu**, không phải toàn bộ âm thanh thiết bị. `cueGain` là hệ số biên độ tuyến tính từ 0 đến 1; nó không phải “phần trăm độ to cảm nhận”. `narration` là tùy chọn khác. Vì vậy, có thể tắt âm bíp nhưng vẫn yêu cầu lời đọc.

Trong engine, quy định rõ master mute có tác dụng lên bus nào. Khi master mute hoặc tắt âm báo, adapter phải dừng voice/loop đang phát, không chỉ ngăn lệnh mới. Việc tách bus là cơ chế định tuyến; đo headroom và thử nghe vẫn là việc khác. [Godot: Audio buses](https://docs.godotengine.org/en/stable/tutorials/audio/audio_buses.html).

## 7. Ví dụ hoàn chỉnh: bộ diễn giải phản hồi của Robot Vườn

### 7.1. Đầu vào và kết quả cần quan sát

Ca thực hành có một robot `robot`, generation 1 trong `garden`, epoch 1:

1. Tick 0, revision 1: pin 80/100, nước 5/10, đứng chờ.
2. Tick 60, revision 2: pin 18/100, nước 0/10, vẫn đứng chờ.
3. Người chơi tắt âm báo trạng thái, bật narration và giữ giảm chuyển động.
4. Bộ diễn giải được gọi đúng một lần cho tick 60.

Kết quả phải có số pin và nước hiện tại, hai badge độc lập, hai notice đúng nghĩa, không có lệnh cue audio và có hai câu cho adapter narration. Chạy lại present ở cùng tick không tạo lại notice đã tiêu thụ. Nếu người chơi hỏi trạng thái, `describe()` vẫn trả dữ liệu hiện tại.

Đây là ca thử logic; không có file âm thanh hay texture bắt buộc. Kết quả JSON ở cuối chương trình là bằng chứng của việc tính toán đầu ra, không phải bản ghi trải nghiệm nghe/nhìn.

### 7.2. Vì sao chọn các thiết kế này?

- **Snapshot làm nền:** một HUD gắn muộn vẫn dựng được pin, nước và pose mà không phát lại toàn bộ lịch sử.
- **Cạnh chuyển làm lời nhắc:** phát một lần khi vào vùng thấp thay vì trong mọi frame.
- **Hysteresis:** tránh đổi nghĩa liên tục trong vùng 20–21.
- **Context đầy đủ:** chặn callback của lượt trước dù scene cùng tên.
- **Ngân sách hữu hạn:** renderer chậm một lúc không phải phát một hàng dài lời nhắc đã cũ.
- **Tùy chọn độc lập:** mute âm báo không xóa thông tin chữ hoặc lời đọc đang được yêu cầu.
- **Ý định âm lặp:** tả “cần loop tưới” thay vì khởi động loop mới trên mỗi snapshot.

### 7.3. Cách chạy

Lưu chương trình dưới đây thành một file JavaScript riêng trong dự án thử nghiệm của bạn rồi chạy bằng Node.js. Chương trình không cần package ngoài, không tạo audio context và không có thao tác mạng. Dữ liệu kiểm tra được khai báo ngay trong cùng code.

Các hàm `ok`, `eq` và `throws` dừng bằng lỗi nếu một hợp đồng sai. Con số checks biểu thị số lần kiểm tra điều kiện đã chạy; nó không biểu thị số người chơi, số frame đã render hay mức độ bao phủ khả năng tiếp cận.

```javascript
"use strict";

// Mô hình thuần: không phát âm thanh, không vẽ, không ghi gameplay.
const TICK_HZ = 60;
const EVENT_TTL = 30;
const CAPACITY = 8;
const MAX_NOTICES = 2;
const SOUND_GAP = 12;

const defs = Object.freeze({
  shutdown: { rank: 100, text: "Robot đã dừng. Hãy về trạm sạc.", sound: "robot-stop" },
  low: { rank: 80, text: "Pin thấp. Hãy tìm trạm sạc.", sound: "battery-low" },
  empty: { rank: 70, text: "Bình đã hết nước. Hãy châm thêm.", sound: "water-empty" },
  recovered: { rank: 50, text: "Pin đã ra khỏi vùng cảnh báo.", sound: "battery-ok" },
  refill: { rank: 40, text: "Đã châm đầy bình.", sound: "refill-ok" },
  watered: { rank: 30, text: "Đã tưới luống cây.", sound: "water-ok" },
  "denied-water": { rank: 60, text: "Chưa thể tưới: bình hết nước.", sound: "cannot-water" },
  "denied-busy": { rank: 60, text: "Chưa thể tưới: robot đang bận.", sound: "cannot-water" }
});
const copy = value => JSON.parse(JSON.stringify(value));
const integer = (v, name, min = 0) => {
  if (!Number.isSafeInteger(v) || v < min) throw new Error("invalid " + name);
};
function context(scene, epoch, entity, generation) {
  if (typeof scene !== "string" || !scene || scene.length > 64) throw new Error("scene");
  if (typeof entity !== "string" || !entity || entity.length > 64) throw new Error("entity");
  integer(epoch, "epoch"); integer(generation, "generation");
  return { scene, epoch, entity, generation };
}
function sameContext(a, b) {
  return ["scene", "epoch", "entity", "generation"].every(k => a[k] === b[k]);
}
function validateState(s) {
  context(s.scene, s.epoch, s.entity, s.generation);
  integer(s.rev, "rev"); integer(s.tick, "tick");
  integer(s.battery, "battery"); integer(s.water, "water");
  if (s.battery > 100 || s.water > 10) throw new Error("meter range");
  if (!["idle", "moving"].includes(s.locomotion)) throw new Error("locomotion");
  if (!["none", "watering"].includes(s.action)) throw new Error("action");
}
function preferences(p = {}) {
  const o = {
    sound: true, cueGain: 0.5, narration: false,
    reducedMotion: true, ...p
  };
  for (const k of ["sound", "narration", "reducedMotion"])
    if (typeof o[k] !== "boolean") throw new Error("preference " + k);
  if (!Number.isFinite(o.cueGain) || o.cueGain < 0 || o.cueGain > 1)
    throw new Error("cueGain");
  return o;
}
class Feedback {
  constructor(c) {
    this.ctx = context(c.scene, c.epoch, c.entity, c.generation);
    this.state = null;
    this.low = false;
    this.queue = [];
    this.seq = -1;          // Watermark của luồng sự kiện tăng dần.
    this.order = 0;
    this.lastSoundTick = -Infinity;
    this.lastPresentTick = -1;
    this.dropped = 0;
  }
  reset(c) {
    const next = context(c.scene, c.epoch, c.entity, c.generation);
    // Epoch là vé vòng đời presentation, không phải tên màn chơi.
    if (next.epoch <= this.ctx.epoch) throw new Error("epoch must advance");
    this.ctx = next;
    this.state = null; this.low = false; this.queue = [];
    this.seq = -1; this.order = 0; this.dropped = 0;
    this.lastSoundTick = -Infinity; this.lastPresentTick = -1;
  }
  push(kind, tick) {
    const d = defs[kind];
    const old = this.queue.find(n => n.kind === kind);
    if (old) { old.count++; old.tick = tick; return; }
    const n = { kind, rank: d.rank, text: d.text, sound: d.sound,
                tick, order: this.order++, count: 1 };
    if (this.queue.length < CAPACITY) { this.queue.push(n); return; }
    const worst = this.queue.reduce((a, b) =>
      b.rank < a.rank || (b.rank === a.rank && b.order > a.order) ? b : a
    );
    this.dropped++;
    if (n.rank > worst.rank) {
      this.queue.splice(this.queue.indexOf(worst), 1);
      this.queue.push(n);
    }
  }
  update(s) {
    validateState(s);                 // Tất cả validation trước mutation.
    if (!sameContext(s, this.ctx)) return "wrong-context";
    if (this.state && (s.rev <= this.state.rev || s.tick < this.state.tick))
      return "stale-state";
    const old = this.state;
    const low = old
      ? (this.low ? s.battery < 30 : s.battery <= 20)
      : s.battery <= 20;
    const stopped = s.battery === 0;
    this.state = copy(s);
    const wasLow = this.low;
    this.low = low;
    // Hydrate lần đầu chỉ dựng trạng thái; không giả một sự kiện vừa xảy ra.
    if (old) {
      if (stopped && old.battery > 0) this.push("shutdown", s.tick);
      if (!stopped && low && !wasLow) this.push("low", s.tick);
      if (!low && wasLow) this.push("recovered", s.tick);
      if (s.water === 0 && old.water > 0) this.push("empty", s.tick);
    }
    return "accepted";
  }
  ingest(e) {
    context(e.scene, e.epoch, e.entity, e.generation);
    integer(e.seq, "seq"); integer(e.tick, "event tick");
    const kinds = ["refill", "watered", "denied-water", "denied-busy"];
    if (!kinds.includes(e.kind)) throw new Error("event kind");
    if (!sameContext(e, this.ctx)) return "wrong-context";
    if (!this.state) return "no-state";
    if (e.seq <= this.seq) return "old-sequence";
    if (e.tick > this.state.tick) return "future"; // Chưa tiêu thụ seq.
    this.seq = e.seq;
    if (this.state.tick - e.tick > EVENT_TTL) return "expired";
    this.push(e.kind, e.tick);
    return "accepted";
  }
  present(tick, p = {}) {
    integer(tick, "presentation tick");
    const pref = preferences(p);
    if (tick < this.lastPresentTick) throw new Error("presentation clock reversed");
    if (this.state && tick < this.state.tick) throw new Error("presentation before state");
    this.lastPresentTick = tick;
    if (!this.state) return {
      ready: false, ctx: copy(this.ctx), panel: "Đang đồng bộ trạng thái.",
      badges: [], pose: "neutral", loop: null, notices: [], audio: [],
      narration: [], accent: "static-outline", dropped: this.dropped
    };
    const s = this.state;
    const stopped = s.battery === 0;
    const watering = !stopped && s.action === "watering" && s.water > 0;
    const pose = stopped ? "stopped" : watering ? "watering"
      : s.locomotion === "moving" ? "moving" : "idle";
    const badges = [];
    if (stopped) badges.push({ id: "stopped", shape: "square", label: "Đã dừng" });
    if (this.low) badges.push({ id: "low", shape: "battery-bars", label: "Pin thấp" });
    if (s.water === 0) badges.push({ id: "empty", shape: "drop-slash", label: "Hết nước" });
    const panel = "Pin " + s.battery + "/100; Nước " + s.water +
      "/10; " + ({ stopped: "Đã dừng", watering: "Đang tưới",
                  moving: "Đang di chuyển", idle: "Đang chờ" })[pose];
    const current = n =>
      (n.kind !== "low" || this.low) &&
      (n.kind !== "empty" || s.water === 0) &&
      (n.kind !== "shutdown" || stopped) &&
      (n.kind !== "recovered" || !this.low);
    const live = this.queue.filter(n => tick - n.tick <= EVENT_TTL && current(n));
    this.dropped += this.queue.length - live.length;
    live.sort((a, b) => b.rank - a.rank || a.order - b.order);
    const chosen = live.slice(0, MAX_NOTICES);
    this.dropped += Math.max(0, live.length - chosen.length);
    this.queue = []; // Không tích lũy hàng đợi đến khi lời nhắc đã lỗi thời.
    // Lọc lời nhắc trạng thái cũ trước khi xếp hạng, không chiếm suất.
    const notices = chosen.map(n => ({
      kind: n.kind, text: n.text, count: n.count,
      sound: n.sound, tick: n.tick
    }));
    const soundOn = pref.sound && pref.cueGain > 0;
    const audio = [];
    if (soundOn && notices.length && tick - this.lastSoundTick >= SOUND_GAP) {
      audio.push({ cue: notices[0].sound, gain: pref.cueGain, startTick: tick });
      this.lastSoundTick = tick;
    }
    return {
      ready: true, ctx: copy(this.ctx), revision: s.rev,
      panel, badges, pose,
      loop: soundOn && watering ? { cue: "watering-loop", gain: pref.cueGain } : null,
      notices: notices.map(({ kind, text, count }) => ({ kind, text, count })),
      audio,
      // Dữ liệu để adapter đọc, không phải lời nói đã phát thành công.
      narration: pref.narration ? notices.map(n => n.text) : [],
      accent: pref.reducedMotion ? "static-outline" : "single-emphasis",
      dropped: this.dropped
    };
  }
  describe() {
    if (!this.state) return "Đang đồng bộ trạng thái.";
    // Read-on-demand không tiêu thụ notice, không sửa watermark.
    const s = this.state;
    return "Robot Vườn; pin " + s.battery + "/100; nước " + s.water + "/10" +
      (this.low ? "; pin thấp" : "") +
      (s.battery === 0 ? "; đã dừng, hãy về trạm sạc" : "");
  }
}

// Ca thử và kiểm tra hợp đồng, chạy bằng Node.js.
let checks = 0;
function ok(v, m) { checks++; if (!v) throw new Error("FAIL: " + m); }
function eq(a, b, m) { ok(JSON.stringify(a) === JSON.stringify(b), m); }
function throws(fn, m) { let did = false; try { fn(); } catch { did = true; } ok(did, m); }
const C = { scene: "garden", epoch: 1, entity: "robot", generation: 1 };
const snap = (rev, tick, patch = {}) => ({
  ...C, rev, tick, battery: 80, water: 5, locomotion: "idle", action: "none", ...patch
});
const event = (seq, tick, kind, patch = {}) => ({ ...C, seq, tick, kind, ...patch });

const f = new Feedback(C);
eq(f.present(0).ready, false, "pre-hydrate");
eq(f.update(snap(1, 0)), "accepted", "first snapshot");
let r = f.present(0);
eq(r.pose, "idle", "idle"); eq(r.notices.length, 0, "no fake initial enter");
eq(f.update(snap(2, 10, { battery: 20 })), "accepted", "enter threshold");
r = f.present(10, { sound: false, narration: true });
eq(r.badges.map(x => x.id), ["low"], "badge");
eq(r.notices.map(x => x.kind), ["low"], "enter once");
eq(r.audio, [], "mute"); eq(r.narration.length, 1, "narration independent");
eq(f.present(10).notices, [], "present not repeated");
f.update(snap(3, 11, { battery: 21 }));
ok(f.low, "hysteresis hold");
f.update(snap(4, 12, { battery: 29 }));
ok(f.low, "hold below 30");
f.update(snap(5, 13, { battery: 30 }));
ok(!f.low, "exit at 30");
r = f.present(13);
eq(r.notices.map(x => x.kind), ["recovered"], "recovery");
eq(f.update(snap(5, 14)), "stale-state", "same rev rejected");
eq(f.update(snap(6, 12)), "stale-state", "time reversal rejected");
eq(f.update(snap(6, 15, { epoch: 0 })), "wrong-context", "old context");
const before = JSON.stringify(f.state);
throws(() => f.update(snap(6, 15, { water: NaN })), "reject NaN");
eq(JSON.stringify(f.state), before, "invalid state leaves state intact");
f.update(snap(6, 20, { battery: 0, water: 0, action: "watering" }));
r = f.present(20);
eq(r.pose, "stopped", "stopped dominates"); eq(r.loop, null, "no loop while stopped");
eq(r.notices.map(x => x.kind), ["shutdown", "empty"], "rank");
eq(r.badges.map(x => x.id), ["stopped", "low", "empty"], "independent badges");
eq(f.ingest(event(1, 20, "watered")), "accepted", "semantic event");
eq(f.ingest(event(1, 20, "watered")), "old-sequence", "dedup watermark");
eq(f.ingest(event(2, 21, "refill")), "future", "future not consumed");
eq(f.seq, 1, "watermark unchanged");
f.update(snap(7, 21, { battery: 60, water: 10, action: "watering" }));
eq(f.ingest(event(2, 21, "refill")), "accepted", "future retry after state");
r = f.present(21, { cueGain: 0.25, reducedMotion: true });
eq(r.pose, "watering", "watering"); eq(r.loop, { cue: "watering-loop", gain: 0.25 }, "loop desired");
eq(r.audio, [], "sound global gap");
eq(r.accent, "static-outline", "reduced motion");
eq(f.present(21, { sound: false }).loop, null, "mute stops desired loop");
f.update(snap(8, 100));
eq(f.ingest(event(3, 60, "watered")), "expired", "stale event");
eq(f.ingest(event(3, 100, "refill")), "old-sequence", "expired seq consumed");
eq(f.ingest(event(4, 100, "refill", { epoch: 0 })), "wrong-context", "old scene event");
eq(f.seq, 3, "wrong context not consumed");
const seqBefore = f.seq;
throws(() => f.ingest(event(4, 100, "unknown")), "unknown type");
eq(f.seq, seqBefore, "invalid event no mutation");
throws(() => f.present(99), "render before simulation");
throws(() => f.present(100, { cueGain: 2 }), "invalid gain");
const oldDescription = f.describe();
f.describe();
eq(f.describe(), oldDescription, "on-demand stable");

const g = new Feedback(C);
g.update(snap(1, 0));
for (let i = 0; i < 5000; i++) {
  g.update(snap(i + 2, i + 1, { battery: i % 2 ? 21 : 20 }));
  ok(g.low, "no hysteresis chatter");
  eq(g.queue.length, 1, "bounded repeated state cue");
}
eq(g.ingest(event(1, 5000, "denied-water")), "accepted", "denial");
for (let i = 2; i <= 400; i++)
  eq(g.ingest(event(i, 5000, "denied-water")), "accepted", "increasing sequence");
ok(g.queue.length <= CAPACITY, "bounded queue");
r = g.present(5000);
eq(r.notices.length, 1, "expired low excluded");
eq(r.notices[0].count, 400, "coalesce");
eq(r.audio.length, 1, "one audio per presentation");
eq(g.present(5000).audio, [], "no new sound on extra frame");
g.reset({ ...C, epoch: 2 });
eq(g.describe(), "Đang đồng bộ trạng thái.", "reset state");
eq(g.seq, -1, "reset sequence");
eq(g.update(snap(1, 0)), "wrong-context", "stale snapshot after reset");
eq(g.ingest(event(500, 1, "refill")), "wrong-context", "stale event after reset");
eq(g.update(snap(1, 0, { epoch: 2, battery: 10 })), "accepted", "new epoch hydrate");
eq(g.present(0).notices.length, 0, "hydrate low no announcement replay");
ok(g.describe().includes("pin thấp"), "low readable on demand");
throws(() => g.reset({ ...C, epoch: 2 }), "same epoch invalid");
throws(() => g.reset({ ...C, epoch: -1 }), "negative epoch invalid");

// Không làm thay đổi snapshot của gameplay; không lộ tham chiếu mutable.
const h = new Feedback(C), input = snap(1, 0), frozen = JSON.stringify(input);
h.update(input);
eq(JSON.stringify(input), frozen, "input untouched");
input.battery = 1;
eq(h.state.battery, 80, "snapshot copied");
r = h.present(0);
r.ctx.epoch = 999;
eq(h.ctx.epoch, 1, "output context copied");

// Policy: đổi trạng thái rồi phục hồi trước lúc present không đọc lời cũ.
h.update(snap(2, 1, { battery: 20 }));
h.update(snap(3, 2, { battery: 40 }));
r = h.present(2, { narration: true });
eq(r.notices.map(n => n.kind), ["recovered"], "obsolete state notice filtered");

// Bất biến cho các tổ hợp hữu hạn, không phải kiểm tra khả dụng thực tế.
for (const battery of [0, 1, 20, 21, 29, 30, 100])
  for (const water of [0, 1, 10])
    for (const locomotion of ["idle", "moving"])
      for (const action of ["none", "watering"])
        for (const sound of [false, true])
          for (const reducedMotion of [false, true]) {
            const x = new Feedback(C);
            x.update(snap(1, 0, { battery, water, locomotion, action }));
            const out = x.present(0, { sound, reducedMotion });
            ok(out.panel.includes("Pin " + battery + "/100"), "exact persistent meter");
            eq(Boolean(out.loop), sound && battery > 0 && water > 0 && action === "watering", "loop iff");
            ok(out.badges.every(b => b.label && b.shape), "noncolor identity");
            eq(out.accent, reducedMotion ? "static-outline" : "single-emphasis", "preference honored");
            eq(out.notices.length, 0, "hydration quiet");
          }

// Trình diễn dữ liệu xác định.
const demo = new Feedback(C);
demo.update(snap(1, 0));
demo.present(0);
demo.update(snap(2, 60, { battery: 18, water: 0 }));
const shown = demo.present(60, { sound: false, narration: true });
console.log(JSON.stringify({
  panel: shown.panel, badges: shown.badges.map(b => b.label),
  notices: shown.notices.map(n => n.text), audio: shown.audio,
  narration: shown.narration, checks
}, null, 2));

```

Kết quả cuối chương trình:

```json
{
  "panel": "Pin 18/100; Nước 0/10; Đang chờ",
  "badges": [
    "Pin thấp",
    "Hết nước"
  ],
  "notices": [
    "Pin thấp. Hãy tìm trạm sạc.",
    "Bình đã hết nước. Hãy châm thêm."
  ],
  "audio": [],
  "narration": [
    "Pin thấp. Hãy tìm trạm sạc.",
    "Bình đã hết nước. Hãy châm thêm."
  ],
  "checks": 12140
}
```

Chạy thành công còn có nghĩa những assertion trước phần in kết quả không bị lỗi: snapshot cũ bị từ chối, dữ liệu NaN không làm đổi trạng thái, sự kiện tương lai chưa tiêu thụ watermark, queue có giới hạn, reset chặn context cũ và tổ hợp mute/giảm chuyển động không làm mất panel. Chương trình **chưa** thử kích thước chữ, tương phản thực tế, timing âm thanh trên thiết bị, bộ đọc màn hình, visual hierarchy hoặc mức dễ hiểu của cue.

## 8. Đọc chương trình theo từng hợp đồng

### 8.1. Validation trước mutation

`update` xác minh kiểu và miền giá trị trước khi sao chép snapshot, đổi cờ `low` hoặc thêm notice. `ingest` kiểm tra cấu trúc event trước khi cập nhật `seq`. Nếu mã bên ngoài gửi NaN hoặc kind không tồn tại, lỗi nổi lên thay vì âm thầm làm pin trở thành giá trị không xác định.

Đây là validation kỹ thuật của ranh giới presentation. Nó không xác nhận event “tưới thành công” có thật trong luật chơi. Chỉ mô phỏng sở hữu việc đó. Trình diễn giả định nguồn dữ liệu được tạo bởi module gameplay đang được tích hợp, không phải người chơi gửi lệnh trực tiếp để tự báo thành công.

Bộ kiểm tra chấp nhận field dư; nó không phải schema bảo mật chung. Khi cần lưu/nhận dữ liệu từ bên ngoài, định nghĩa schema và quyền hạn tại ranh giới phù hợp trước khi dữ liệu đến lớp này.

### 8.2. Hydration yên lặng không có nghĩa giấu thông tin

Nếu snapshot đầu tiên đã có pin 10, badge pin thấp xuất hiện và `describe()` nói pin thấp. Tuy nhiên, không có notice “vừa vào vùng pin thấp”, vì bộ diễn giải không quan sát được cạnh đó.

Trong game thật, lúc chuyển vào gameplay có thể cần một **thông báo ngữ cảnh mới**: “Robot Vườn, pin 10/100, bình còn 5/10”. Đó nên là chính sách giới thiệu context có chủ ý, không tái sử dụng giả một sự kiện pin vừa giảm. Ví dụ không triển khai lời giới thiệu tự động; caller có thể gọi đường đọc lại theo yêu cầu.

Nếu sản phẩm yêu cầu mọi trạng thái khẩn cấp phải được nhắc ngay khi tiếp quản nhân vật, thêm một sự kiện “context acquired” riêng với quy tắc dedup của nó và giữ nhãn nguồn. Đừng lén làm hydrate giống một thay đổi gameplay.

### 8.3. Watermark và gộp notice là hai chuyện khác nhau

Giả sử seq 4 và seq 5 đều là `denied-water`:

- Watermark ghi nhận hai sự kiện khác nhau hợp lệ.
- Queue gộp chúng thành một notice `count: 2` để tránh hai dòng trùng ý nghĩa.
- Điều này không biến hai input thành một input, không hoàn lại tài nguyên và không khẳng định hai thao tác cùng giao dịch.

Ngược lại, gửi lại seq 4 sau seq 5 là dữ liệu cũ, bị từ chối trước khi queue nhận thêm. Hệ thống không cần một Set lưu vô hạn mọi event ID, vì đã chọn hợp đồng luồng tăng dần.

Count trong mô hình giúp chẩn đoán việc gộp. Adapter không bắt buộc đọc “bốn trăm lần” vào tai người chơi. Một bản thực tế có thể hiển thị “Bình hết nước” một lần, giữ nguyên lý do trên prompt và dùng đếm tổng chỉ trong log giới hạn.

### 8.4. Present là một thao tác tiêu thụ

`present` lấy các notice, chọn ngân sách rồi xóa queue. Vì vậy:

- Gọi một lần để nhận `frameModel`.
- Phân phối cùng `frameModel` cho tất cả adapter.
- Không gọi một lần cho UI rồi gọi lần nữa cho audio, vì lần thứ hai không còn cùng các notice.
- `describe()` không tiêu thụ queue và thích hợp cho đọc lại.
- Đồng bộ nhiều nhân vật cần mỗi context có bộ diễn giải riêng hoặc một registry rõ ràng; không dùng chung một watermark cho tất cả robot.

Mô hình không giữ một nhật ký vô hạn. Nếu game cần lịch sử thông báo, thêm kho lịch sử có dung lượng, cách nhóm và quyền đọc riêng; đừng bắt queue thời gian thực làm cả hai vai trò.

### 8.5. “Đã phát lệnh” khác “đã phát âm”

`audio` chứa cue và gain dự kiến. Nó không xác nhận asset tồn tại, voice được cấp, thiết bị đang hoạt động hay người chơi nghe được.

Khi âm báo bị SOUND_GAP chặn, notice chữ vẫn tồn tại trong kết quả. Khi cả hai notice được chọn nhưng chỉ một cue được phát lệnh, nguồn dữ liệu narration vẫn có thể chứa hai câu. Trong sản phẩm, adapter narration cần chính sách ngắt, nhóm và giới hạn riêng để không biến nhiều câu thành tiếng nói chồng nhau.

Các câu trả về trong `narration` là đầu vào của chính sách ấy, không phải một speech scheduler đã hoàn chỉnh. Không khởi động hai lời đọc đồng thời chỉ vì mảng có hai phần tử.

### 8.6. Reset phải đi cùng thu hồi tài nguyên

`reset` xóa state, queue và watermark của bộ diễn giải. Nó không tự nắm những audio handle do backend tạo. Caller/adapter có trách nhiệm dừng chúng.

Một thứ tự tích hợp có thể là:

1. Đánh dấu vé context cũ không còn hợp lệ.
2. Hủy subscription, voice, loop và tween do vé cũ sở hữu.
3. Gọi `reset` với epoch mới.
4. Nhận snapshot đầu của context mới.
5. Dựng lại persistent HUD.
6. Nếu có chính sách giới thiệu, yêu cầu lời đọc context mới đúng một lần.

Hủy adapter trước rồi để callback cũ kiểm tra một biến local đã lỗi thời là chưa đủ. Callback cần so vé đã chụp khi bắt đầu với vé còn đang active tại thời điểm hoàn thành.

## 9. Chuyển từ mô hình sang engine mà không tạo luật chơi thứ hai

### 9.1. Vòng cập nhật gợi ý

Ở cuối tick:

- Gameplay chốt thay đổi và phát snapshot.
- Sau snapshot, truyền các event có `tick` không vượt snapshot ấy.
- Tại điểm tổng hợp presentation, gọi `present` một lần với tick phù hợp và tùy chọn đã chuẩn hóa.
- Chuyển kết quả sang renderer, audio và narration.
- Ghi một trace có giới hạn cho những kết quả từ chối quan trọng.

Điều kiện “sau snapshot” giúp một event hoàn thành ở tick 50 không đến trước snapshot mới nhất tick 49. Ví dụ trả `future` để lộ lỗi thứ tự; nó không có hàng đợi đợi vô hạn ở bên trong.

Với engine có nhiều pha, xác định rõ điểm đọc cuối cùng. Đừng cho animator, bộ đọc pin và audio mỗi bên tự chụp vào một thời điểm khác nhau rồi cùng gọi đó là “trạng thái hiện tại”.

### 9.2. Pose không phải chân lý về tài nguyên

Adapter pose có thể blend giữa đứng, đi và tưới. Nhưng pin và nước không lấy từ trọng số blend. Nếu clip đang blend từ tưới về idle, nó có thể vẫn có ảnh tưới trong vài frame dù gameplay đã kết thúc thao tác. Chuyện đó cần chính sách chuyển hình ảnh, không phải tiếp tục trừ nước để “khớp animation”.

Tương tự, pin thấp không nhất thiết thay toàn bộ pose locomotion. Dùng layer biểu cảm hoặc badge để tránh làm robot đi chậm về hình ảnh trong khi vận tốc gameplay không đổi, trừ khi đó là chủ ý đã truyền đạt rõ.

### 9.3. Áp dụng loop theo ý định, không theo số lần render

Adapter audio giữ một handle cho `watering-loop` trong context hiện tại:

| Ý định mới | Handle hiện tại | Hành vi |
|---|---|---|
| Cần loop | Không có | Tạo một voice loop |
| Cần loop cùng cue | Đang có | Cập nhật gain nếu cần; không phát lại |
| Không cần loop | Đang có | Dừng hoặc fade theo chính sách; thu hồi handle |
| Context đổi | Bất kỳ | Hủy handle cũ rồi bỏ mọi callback cũ |
| Cần loop nhưng asset chưa sẵn sàng | Không có | Giữ ý định; khi load xong kiểm tra lại context và ý định |

Nếu mất tham chiếu handle nhưng voice vẫn phát, việc gọi stop vào biến null không giải quyết được. Owner phải gắn voice với context hoặc nhóm tài nguyên có thể thu hồi. Fade tail cũng tiêu thụ voice thực tế; không được chỉ đếm “loop đang mong muốn”.

### 9.4. Không viết trực tiếp vào thuộc tính mà animator đang sở hữu

Một sprite có thể được animation track đặt tint, trong khi script pin thấp cũng đặt tint. Bên chạy sau thắng, gây nhấp nháy hoặc dấu hiệu không ổn định.

Chọn một trong các hướng có chủ ý:

- Badge/icon là node riêng, không nằm trên track locomotion.
- Một bộ tổng hợp nhận cả màu phong cách và tình trạng, rồi xuất giá trị cuối.
- Animation chỉ sở hữu pose; outline/material parameter riêng thuộc feedback adapter.
- Khi pooling, reset cả material instance và giá trị mặc định, không chỉ tắt node.

Không dùng shared material mutable cho từng robot nếu thay đổi của một robot vô tình lan sang các robot khác. Kiểm tra các instance trong cùng cảnh, không chỉ một robot đứng một mình.

### 9.5. UI và người điều khiển hiện tại

Nếu chuyển quyền điều khiển từ robot A sang B:

- HUD phải ghi rõ đang xem robot nào.
- Prompt, mô tả đọc lại và âm báo trạng thái theo đúng owner.
- Các cue của A có thể vẫn có vai trò âm môi trường nếu thiết kế cần, nhưng không mang danh nghĩa “robot của bạn”.
- Sử dụng context mới, không chỉ thay tên hiển thị ở label.
- Settings của người chơi có thể giữ, nhưng queue và watermark của robot cũ không đi theo.

Trong chơi nhiều người cục bộ, không gửi lời pin thấp của mọi robot tới một narrator duy nhất mà không có tên nguồn và chính sách ưu tiên. Vấn đề chính là thông tin thuộc về ai, không chỉ pan âm sang trái hay phải.

## 10. Những trường hợp dễ làm phản hồi sai ý nghĩa

### 10.1. Cập nhật số chính xác nhưng tiếng nói quá dày

Đọc “pin 58, 57, 56” ở mỗi snapshot gây quá tải. Giữ số hiện tại để xem/đọc theo yêu cầu, dùng lời nhắc tự động ở các mốc có ý nghĩa. Hysteresis giải quyết rung ngưỡng, còn lịch narration giải quyết mật độ lời. Hai cơ chế khác nhau.

### 10.2. Làm mượt thanh pin qua ngưỡng nhưng badge đổi ngay

Thanh trang trí có thể lerp từ 35 về 18 trong vài trăm mili giây, còn badge đã pin thấp. Điều đó không nhất thiết sai, nhưng thanh phải có giá trị đích hiện tại hoặc nhãn số chính xác. Không để phép nội suy của UI quyết định lúc nào được phát sự kiện pin thấp.

Nếu người chơi cần phản ứng tức thời, ưu tiên thể hiện giá trị mới rõ ràng trước rồi mới có phần “vệt lịch sử” trang trí. Tùy chọn giảm chuyển động có thể tắt vệt ấy mà vẫn giữ thông tin.

### 10.3. Trạng thái đảo trong khoảng không render

Ta không chắc người chơi đã thấy trạng thái trung gian. Mẫu bỏ lời nhắc hiện hành đã lỗi thời, giữ thông báo phục hồi nếu còn đúng. Đây là một lựa chọn. Với trạng thái trung gian có hậu quả cần giải thích, hãy sinh event lịch sử có nghĩa rõ, chẳng hạn “Robot đã tự ngắt thao tác do pin cạn”, thay vì giữ nhãn hiện tại sai.

Không suy ra “người chơi đã biết” từ việc một notice từng nằm trong queue. Kể cả command audio đã được nhận, vẫn chưa chứng minh người chơi cảm nhận được.

### 10.4. Tắt hiệu ứng nhưng không có phương án thay thế

Người chơi tắt chuyển động trang trí để dễ theo dõi. Nếu pin thấp chỉ được mô tả bằng rung icon, tắt rung làm mất nghĩa. Badge tĩnh, số và nhãn cần có trước. Tương tự, mute không được biến từ chối thao tác thành “bấm không thấy gì”.

Không ép người chơi bật lại một kênh mới được tiếp tục. Cần xét yêu cầu chức năng của toàn trò chơi, không chỉ riêng ví dụ có text.

### 10.5. Mọi thông báo đều “ưu tiên cao nhất”

Nếu refill, cảnh báo pin và xác nhận cài đặt đều cùng điểm 100, số ưu tiên không còn giúp lựa chọn. Ghi rõ lý do mỗi mức: liệu thông tin đó thay đổi hành động tiếp theo, còn đúng bao lâu, có thể xem lại không, có thể suy ra từ trạng thái không?

Một sự kiện không được hiện trước không nhất thiết mất: có thể chuyển vào lịch sử hoặc xem chi tiết. Tuy nhiên, phải có đường truy cập thật; không dùng câu “có trong log” để biện minh cho thông tin gameplay chỉ tồn tại trong log nhà phát triển.

## 11. Kiểm tra kỹ thuật và kiểm tra hiểu đúng

### 11.1. Những thuộc tính đã kiểm bằng chương trình

Chương trình số học kiểm các nhóm sau:

- Ngưỡng vào/ra pin thấp và không rung trước dãy 20–21.
- Snapshot có rev trùng, tick lùi, context cũ hoặc NaN.
- Event trùng seq, sai context, tương lai, hết tuổi và kind chưa biết.
- Snapshot được sao chép, đầu ra context không làm lộ tham chiếu mutable.
- Queue gộp cùng kind và không phát notice đã tiêu thụ ở render tiếp theo.
- Chặn âm báo khi mute hoặc chưa đủ khoảng cách.
- Âm lặp chỉ mong muốn khi có pin, có nước, action tưới và âm báo bật.
- Reset epoch hủy dữ liệu nội bộ cũ.
- Các tổ hợp hữu hạn của pin, nước, locomotion, action và tùy chọn.

`checks: 12140` không có nghĩa 12.140 tình huống người chơi độc lập. Một vòng kiểm tra hữu hạn có nhiều assertion liên quan. Đọc tên và điều kiện quan trọng hơn so một con số lớn.

### 11.2. Những gì phải kiểm trong bản chạy engine

Dùng một scene nhỏ có thể điều khiển snapshot bằng công cụ thử riêng, không bắt người thử chơi hàng giờ để đến pin 20:

| Câu hỏi | Cách tạo tình huống có kiểm soát | Bằng chứng cần thu |
|---|---|---|
| Badge có đọc được trên nền sáng/tối? | Đặt robot trước hai nền đại diện | Ảnh và cấu hình hiển thị, không chỉ tên màu |
| Có chồng text khi tăng cỡ chữ? | Dùng chuỗi dài và cỡ hỗ trợ | Bố cục, vùng che nhân vật, thứ tự focus |
| Mute có dừng loop đang chạy? | Tưới rồi tắt âm báo | Voice handle trước/sau và thử nghe |
| Cue có bị nhạc che? | Một cảnh âm thanh đại diện | Mức mixer và quan sát/ý kiến nghe thực tế |
| Scene cũ có để lại voice? | Tải lại nhiều lần lúc đang tưới | Owner/handle còn sống và âm thực tế |
| Narration có được công cụ tiếp cận? | Dùng công cụ nền tảng dự kiến | Nội dung đọc, thứ tự, ngắt và yêu cầu nghe lại |
| Giảm chuyển động có giữ ý nghĩa? | So hai chế độ trên cùng trace | Nội dung cùng nghĩa, không chỉ hai ảnh đẹp |
| Frame thấp có tạo hàng dài cue? | Giảm cadence presentation có kiểm soát | Queue, notice mất, persistent state hiện tại |

Không kết luận đáp ứng toàn bộ tiêu chuẩn khả năng tiếp cận từ bảng kiểm này. Nó là kế hoạch xác minh phạm vi hẹp của phản hồi nhân vật.

### 11.3. Thử hiểu thông tin, không kiểm tra khả năng chịu đựng

Có thể mời người thử tự nguyện thực hiện nhiệm vụ bình thường: “Hãy cho biết vì sao robot chưa tưới và bạn sẽ làm gì tiếp”. Họ có quyền chọn cài đặt quen thuộc, dừng hoặc bỏ tình huống. Không yêu cầu chịu đựng hiệu ứng khó chịu để “đo giới hạn”.

Ghi nhận:

- Họ gọi trạng thái bằng từ nào?
- Họ có phân biệt hết nước và đang bận không?
- Họ tìm được lệnh đọc trạng thái hoặc nhãn hiện tại không?
- Bật/tắt một kênh có làm họ mất thông tin cần thiết không?
- Khi cùng lúc pin thấp và hết nước, họ có hiểu cả hai không?
- Phản hồi có khiến họ tưởng thao tác đã thành công khi chưa commit không?

Thời gian phản ứng là một số đo có điều kiện, không phải thước đo giá trị của người chơi. Ghi cả lần bỏ qua, cần giải thích, dừng thử và thiếu dữ liệu; không chỉ tính trung bình những lượt thành công. Không chẩn đoán khả năng nghe, nhìn hoặc sức khỏe từ kết quả.

### 11.4. Trace vừa đủ để tìm lỗi

Một dòng trace hữu ích có thể chứa context rút gọn, rev, tick, event seq/kind, lý do từ chối, số notice trước/sau, loại đầu ra và quyết định throttle. Giữ dung lượng hữu hạn, hạn chế dữ liệu cá nhân và cho phép tắt log chi tiết ở bản phát hành.

Không cần ghi nội dung hội thoại riêng của người chơi để kiểm tra badge pin thấp. Không ghi clip âm thanh từ micro để suy đoán họ có nghe cue hay không. Nếu một nghiên cứu cần thu âm/ghi hình, đó là quy trình đồng thuận và lưu dữ liệu riêng, không phải hệ quả tự động của việc bật log.

## Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân cần kiểm | Hướng sửa cụ thể |
|---|---|---|
| Âm pin thấp lặp ở mọi frame | Dùng điều kiện mức làm lệnh one-shot | Phát ở cạnh vào; giữ badge theo trạng thái |
| HUD mở muộn không có cảnh báo | Chỉ nghe event, không dựng từ snapshot | Hydrate persistent state rồi mới nhận event |
| Pin 20–21 làm badge bật/tắt | Chỉ một ngưỡng hoặc làm tròn sớm | Dùng 20 vào, 30 ra trên giá trị quy định |
| Câu “Pin thấp” vang sau khi sạc | Chưa lọc tính còn đúng | Lọc notice trạng thái trước xếp hạng |
| UI hiện notice nhưng audio không có | Gọi present hai lần hoặc đang throttle | Fan-out cùng frameModel; log quyết định âm báo |
| Tắt âm báo nhưng loop cũ vẫn chạy | Chỉ chặn play mới | Reconcile handle hiện tại với ý định null |
| Tải lại vườn phát lời của lượt trước | Chỉ dùng tên scene | Gắn epoch/generation vào dữ liệu và callback |
| Badge mất khi tắt chuyển động | Ý nghĩa chỉ nằm trong tween | Giữ outline tĩnh, nhãn và số tương đương |
| Mọi từ chối đều phát một tiếng chung | Mất nguyên nhân khi phát event | Giữ kind/nguyên nhân từ mô phỏng; giải thích cụ thể |
| Hai robot cùng đổi màu khi một robot pin thấp | Sửa shared material | Tách parameter theo instance hoặc node badge |
| Tưới trừ nước hai lần | Adapter/animation cũng commit | Chỉ gameplay sở hữu giao dịch; presentation chỉ phản ánh |
| Lời đọc chen vào từng thay đổi số | Không có chính sách narration | Lọc mốc ý nghĩa; hỗ trợ đọc hiện trạng theo yêu cầu |
| Seq thấp bị mất sau seq cao | Nguồn không giữ thứ tự như hợp đồng | Reorder hữu hạn trước lớp này hoặc đổi giao thức |
| Debug pass nhưng chữ vẫn bị cắt | Chỉ thử mô hình thuần | Thử layout, chuỗi dài, scale và công cụ nền tảng thực |
| Mute làm hết cách biết vì sao chưa tưới | Tạo text sau khi audio bắt đầu | Tạo thông tin thay thế trực tiếp từ semantic cue |
| Queue không tăng nhưng voice tăng mãi | Đếm ý định thay vì handle backend | Thu hồi loop/fade tail theo owner và giới hạn thực |

Đừng sửa dấu hiệu ở cột đầu bằng cách tăng âm lượng hoặc thêm hiệu ứng trước khi kiểm tra ngữ nghĩa và vòng đời. Một cue của context sai không trở thành đúng khi nó dễ nghe hơn.

## Bài thực hành

Mỗi bài dưới đây là một tình huống độc lập. Bắt đầu với bộ `Feedback` mới trừ khi đề nêu chuỗi thao tác trong cùng bài. Dùng context C của chương trình; dữ liệu không nhắc tới giữ mặc định của `snap`. Đầu ra cần giải thích bằng hợp đồng, không chỉ dán JSON.

### Bài 1 — Theo dõi hysteresis và cạnh chuyển

Hydrate revision 1 tại tick 0 với pin 40. Sau đó lần lượt cập nhật/present một lần:

| Revision | Tick | Pin |
|---:|---:|---:|
| 2 | 10 | 20 |
| 3 | 11 | 21 |
| 4 | 12 | 29 |
| 5 | 13 | 30 |
| 6 | 14 | 25 |
| 7 | 15 | 20 |

Tắt sound trong tất cả lần present. Lập bảng cờ low và kind notice ở từng hàng. Nêu vì sao pin 25 có thể không ở vùng thấp trong hàng 6 nhưng một robot khác pin 25 có thể đang ở vùng thấp.

### Bài 2 — Ngân sách và lời nhắc đã hết đúng

Hydrate pin 80, nước 5 tại tick 0, rồi present tick 0. Trong cùng context:

1. Cập nhật rev 2, tick 1: pin 20, nước 0.
2. Chưa present, cập nhật rev 3, tick 2: pin 40, nước 10.
3. Ingest event seq 1, tick 2, kind `refill`.
4. Present tick 2 với narration bật.

Liệt kê notice còn lại theo thứ tự, cue âm được phát lệnh và số phần tử narration. Giải thích tại sao không đọc “Pin thấp” hoặc “Bình đã hết nước”.

### Bài 3 — Watermark không phải bộ đệm reorder

Hydrate rev 1, tick 100 và present tick 100. Lần lượt ingest các event:

| Seq | Event tick | Kind | Context |
|---:|---:|---|---|
| 10 | 101 | refill | hiện tại |
| 9 | 100 | watered | hiện tại |
| 10 | 100 | refill | hiện tại |
| 8 | 100 | denied-water | hiện tại |
| 11 | 60 | watered | hiện tại |
| 12 | 100 | refill | epoch 0 |

Sau mỗi hàng, ghi chuỗi kết quả trả về và watermark. Không tự tăng snapshot tick. Nêu event nào có thể thử lại sau khi snapshot tiến, và vì sao thứ tự thử lại còn phụ thuộc các event khác đã được chấp nhận.

### Bài 4 — Một trạng thái, bốn tổ hợp tùy chọn

Hydrate rev 1, tick 0: pin 80, nước 5, action `watering`. Không có event chuyển nào. Tại tick 0, so bốn cấu hình:

- A: sound true, cueGain 0.5, narration false, reducedMotion true.
- B: sound false, cueGain 0.5, narration true, reducedMotion false.
- C: sound true, cueGain 0, narration true, reducedMotion true.
- D: sound true, cueGain 0.25, narration false, reducedMotion false.

Với mỗi cấu hình, ghi pose, loop, số one-shot audio, số narration, accent và panel. Giải thích vì sao narration bật nhưng vẫn có thể là mảng rỗng, và không được gọi đó là lỗi bộ đọc màn hình.

### Bài 5 — Đổi epoch trong lúc asset đang tải

Ở epoch 1, adapter bắt đầu tải asset cho loop tưới, giữ vé `{scene:"garden", epoch:1, entity:"robot", generation:1}`. Trước khi tải xong, caller reset cùng scene sang epoch 2, snapshot mới pin 80/nước 5/action none tại tick 0.

a. Event refill seq 20/tick 0 của epoch 1 sẽ được xử lý thế nào?  
b. Snapshot mới hợp lệ có tự tạo notice “hồi phục” không?  
c. Callback load của epoch 1 có được phát loop không?  
d. Viết giả mã 5–10 dòng mô tả kiểm tra vé và ý định hiện tại trước khi tạo voice. Nêu rõ phần nào nằm ngoài code Feedback.

### Bài 6 — Bộ tiêu chí cho dấu hiệu “Hết nước”

Thiết kế một phương án thể hiện “Hết nước” cho Robot Vườn:

- Không dùng màu làm dấu phân biệt duy nhất.
- Người chơi tắt âm báo vẫn hiểu vì sao chưa thể tưới.
- Người chơi bật narration có thể yêu cầu đọc lại hiện trạng.
- Giảm chuyển động không làm mất nghĩa.
- Không chồng thêm một lỗi “đang bận” lên cùng nguyên nhân.
- Nếu scene đổi trước khi cue tải xong, không phát ở context mới.

Nộp bảng ánh xạ semantic → visual/text/audio/narration, một trace 4 bước và ít nhất 6 điều kiện kiểm thử. Phân biệt ba điều kiểm tự động được với ba điều cần kiểm engine/người dùng. Không kết luận tuân thủ tiêu chuẩn từ một bản mockup.

<details>
<summary>Gợi ý đối chiếu sáu bài tập</summary>

**Bài 1.** Tại các tick 10, 11, 12, 13, 14, 15, cờ low lần lượt là true, true, true, false, false, true. Kind notice lần lượt là [low], [], [], [recovered], [], [low]. Sound bị tắt nên không có lệnh âm báo; điều đó không làm mất notice. Pin 25 nằm giữa ngưỡng vào và ra, nên kết quả phụ thuộc lịch sử hợp lệ: từ trạng thái không thấp thì giữ không thấp, từ trạng thái thấp thì giữ thấp.

**Bài 2.** Queue từng có low, empty, recovered và refill. Lúc present, low không còn đúng và empty không còn đúng nên bị loại trước khi chọn. Kết quả là [recovered, refill] theo điểm 50 rồi 40. Vì chưa có cue trước đó và đủ điều kiện sound mặc định, audio có một lệnh battery-ok với gain 0.5. Narration có hai câu. “Đã châm đầy bình” là event lịch sử hợp lệ; khác với nhãn hiện tại “Hết nước” vốn đã sai.

**Bài 3.** Các cặp kết quả/watermark là: future/−1; accepted/9; accepted/10; old-sequence/10; expired/11; wrong-context/11. Event seq 10 tick 101 ở hàng đầu chưa được tiêu thụ, nhưng sau khi event seq 10 tick 100 được chấp nhận thì seq 10 không còn có thể phát lại, kể cả snapshot sau đó tới 101. Hai event khác nhau không nên chia sẻ cùng seq; ví dụ này cố ý cho thấy vì sao ID/thứ tự nguồn phải đúng. Event epoch 0 không đẩy watermark hiện tại lên 12.

**Bài 4.** Cả bốn đều có pose watering và panel “Pin 80/100; Nước 5/10; Đang tưới”. A có loop watering-loop/gain 0.5 và accent static-outline. B không loop, accent single-emphasis. C không loop do gain 0, accent static-outline. D có loop gain 0.25, accent single-emphasis. Cả bốn có audio [], narration [] vì hydrate không giả sự kiện cạnh; bật narration chỉ cho phép xuất câu notice, không tự tạo câu ở mỗi lần render. Đọc trạng thái hiện tại là đường describe riêng; việc tích hợp đọc thật chưa được thử.

**Bài 5.** Event cũ trả wrong-context, không tiêu thụ seq của epoch 2. Hydrate mới dựng state mà không tạo recovered giả. Callback cũ phải bỏ kết quả cho context đang active; không được phát loop dù asset đã tải thành công. Giả mã có thể là: chụp token khi request; await asset; so token với active context; đọc lại desired loop; nếu mismatch hoặc desired null thì bỏ; nếu cùng cue và đã có handle thì cập nhật; nếu không thì tạo voice và đăng ký owner. Hủy voice/context và thao tác backend nằm ngoài Feedback. Tránh dùng desired đã chụp từ trước await.

Một cách viết giả mã 8 dòng cho **adapter bên ngoài Feedback** là:

```text
ticket = copy(activeContext)
asset = await loadCue("watering-loop")
if ticket != activeContext: return
desired = readLatestFrameModel().loop
if desired is null or desired.cue != "watering-loop": return
if ownedHandle(ticket, desired.cue) exists: updateGain(desired.gain); return
voice = backend.startLoop(asset, desired.gain)
registerOwnedHandle(ticket, voice)
```

Từ lúc đọc lại ý định tới lúc đăng ký handle cần diễn ra trong cùng lượt xử lý không có `await` xen giữa; nếu backend bất đồng bộ, backend cũng phải nhận vé và hủy kết quả muộn. Chỉ kiểm context trước `await` là không đủ vì context có thể đổi khi asset đang tải.

**Bài 6.** Một phương án đạt hợp đồng gồm icon giọt gạch chéo có hình rõ, nhãn “Hết nước”, số 0/10 và lời nhắc “Hãy châm thêm”. Từ chối tưới phát semantic denied-water, không suy ra từ một tiếng bíp. Trace mẫu: hydrate nước 2 → snapshot nước 0 tạo empty → input tưới bị gameplay từ chối tạo denied-water → reset epoch hủy mọi đầu ra cũ. Tự động kiểm được kind/nguyên nhân, không phát lại cùng seq và mute/giảm chuyển động không xóa label. Cần kiểm thực tế bố cục với chữ lớn, cue có thể phân biệt trong bản mix và đường đọc lại với công cụ/người dùng dự kiến. Không dùng icon + đổi màu của chính icon để tuyên bố có hai kênh cảm nhận độc lập.

Bảng ánh xạ mẫu cho semantic `empty` và `denied-water`:

| Đầu ra | Sản phẩm cần có | Khi kênh bị tắt hoặc không sẵn sàng |
|---|---|---|
| Visual | Icon giọt gạch chéo, outline tĩnh khi giảm chuyển động | Nhãn và số vẫn thể hiện hết nước |
| Text | “Hết nước — 0/10; Hãy châm thêm”; từ chối ghi đúng nguyên nhân | Không chờ audio load xong mới dựng chữ |
| Audio | Cue vào trạng thái/từ chối theo ngân sách, không lặp mỗi frame | Mute không xóa text hoặc persistent state |
| Narration | Notice để đọc; lệnh đọc lại dùng describe hiện tại | Không gọi mảng narration là lời đọc đã thành công |

Sáu điều kiện nghiệm thu cụ thể: **tự động** kiểm `denied-water` không biến thành `denied-busy`, cùng `seq` không tạo notice thứ hai, và reset epoch chặn cue cũ; **thực tế** kiểm nhãn không bị cắt khi tăng chữ, cue phân biệt được trong mix đại diện, và lệnh đọc lại dùng được với công cụ/người thử dự kiến. Trace bốn bước ở trên phải đi qua cả nhánh hết nước lẫn reset, không chỉ chụp một ảnh đẹp.

</details>

## Câu hỏi tự kiểm tra

1. Nếu chỉ có event pin thấp mà không có snapshot, HUD gắn muộn sẽ mất điều gì?
2. Tại sao có hai hình ảnh cùng đổi màu chưa chắc là hai phương thức cảm nhận?
3. Nếu mỗi adapter gọi present riêng, notice biến mất ở adapter thứ hai như thế nào?
4. Vì sao TTL của ví dụ không phải thời gian hiển thị caption tối thiểu?
5. Một lời báo đã được queue có đồng nghĩa người chơi đã hiểu không?
6. Nếu event tới lệch thứ tự, watermark hiện tại bảo đảm điều gì và đánh đổi điều gì?
7. Reset bộ diễn giải có tự dừng audio voice đang ở backend không?
8. Những quan sát nào phải có trước khi nói phương án phản hồi thực tế dễ nhận biết hơn?

<details>
<summary>Gợi ý trả lời tám câu hỏi tự kiểm tra</summary>

1. **HUD gắn muộn mất hiện trạng nếu chỉ dựa vào event.** Nó không biết pin đang thấp từ trước hay đã hồi phục, nên không dựng được badge đáng tin cậy. Snapshot tự chứa phục hồi hiện trạng mà không cần phát giả một cạnh chuyển.
2. **Đổi màu hai vị trí vẫn phụ thuộc cùng khả năng nhìn màu.** Cần hình/nhãn để không chỉ dựa vào màu và cân nhắc đường khác như lời đọc có cấu trúc. Thêm nhiều phần tử thị giác không tự tạo kênh nghe.
3. **present tiêu thụ queue.** Lần gọi UI lấy notice rồi xóa hàng đợi; lần audio gọi sau có thể nhận mảng rỗng. Caller phải gọi một lần và fan-out cùng frameModel, không sửa bằng cách phát lại event.
4. **TTL đo tuổi hợp lệ trên tick mô phỏng, không đo tốc độ đọc.** Mốc 30 tick chỉ giúp bỏ lời cũ; thời lượng caption phụ thuộc nội dung, ngôn ngữ, tùy chọn và thử nghiệm của adapter. Không xóa caption sau 0,5 giây chỉ vì TTL bằng 30 ở 60 Hz.
5. **Không.** Được queue chưa chứng minh notice qua ngân sách, backend đã thực hiện hoặc người chơi đã nhận ra. Cần trace từng tầng và quan sát có đồng thuận khi đánh giá mức dễ hiểu; không suy ra sức khỏe từ kết quả.
6. **Watermark chặn seq cũ/trùng trong context và luồng tăng dần, nhưng bỏ dữ liệu lệch thứ tự.** Nhận 12 trước 11 khiến 11 bị từ chối; đây không phải reorder hay exactly-once toàn hệ thống. Muốn nhận lệch thứ tự cần bộ đệm hữu hạn hoặc hợp đồng khác trước lớp này.
7. **Không.** Feedback chỉ xóa dữ liệu riêng; backend voice/loop do adapter sở hữu. Adapter phải thu hồi handle theo context, chặn callback tải muộn và kiểm ý định mới; reset object JavaScript không tự tác động tới thiết bị âm thanh.
8. **Cần bằng chứng cả dữ liệu lẫn khả năng tiếp nhận trên bản chạy đại diện.** Kiểm trace đúng nghĩa/context/ngân sách, chữ/tương phản, mix/mute, giảm chuyển động, narration trên nền tảng, rồi quan sát người thử tự nguyện hiểu nguyên nhân và hành động tiếp theo. Báo cài đặt, tình huống bỏ qua/dừng và phạm vi; không suy từ assertion thành tuân thủ toàn bộ tiêu chuẩn.

</details>

Hãy tự trả lời bằng một trace nhỏ trước khi sửa catalog. Khi cần tìm nguyên nhân, hỏi theo thứ tự: **dữ liệu có đúng không → context/thời gian có đúng không → ý nghĩa có đúng không → ngân sách có bỏ gì không → adapter có thực hiện đúng không → người chơi có nhận ra không**. Bỏ qua các bước đầu dễ dẫn đến việc chỉnh hiệu ứng để che một lỗi dữ liệu.

Trước khi tích hợp vào prototype lớn hơn, bảo đảm bạn có snapshot tự chứa, đường đọc lại trạng thái, một chủ sở hữu cho loop, một nơi đặt ưu tiên và một kế hoạch thử nghiệm có thể lặp. Những phần này giúp tiết kiệm công sức hơn việc thêm một loại hạt sáng mới cho từng trường hợp đặc biệt.

## Checklist nghiệm thu

- [ ] Gameplay là chủ sở hữu duy nhất của pin, nước và kết quả tưới; adapter không commit lại giao dịch.
- [ ] Hydrate pin 10 dựng badge và describe đúng nhưng không giả sự kiện vừa vào vùng thấp.
- [ ] Trace pin 20 → 21 → 29 → 30 giữ rồi thoát hysteresis đúng; số HUD không lấy từ giá trị nội suy.
- [ ] Snapshot sai context, trùng rev hoặc lùi tick bị từ chối; NaN không mutation state hợp lệ.
- [ ] Event future, expired, seq trùng và epoch cũ cho đúng kết quả/watermark theo hợp đồng luồng tăng dần.
- [ ] Caller gọi present một lần mỗi điểm tổng hợp rồi phân phối cùng frameModel cho UI, audio và narration.
- [ ] Notice hiện hành lỗi thời bị lọc trước xếp hạng; ngân sách hai notice không che persistent state đang đúng.
- [ ] Mute hoặc cueGain 0 giữ text/badge và không tạo ý định loop; adapter thu hồi handle đã phát.
- [ ] Giảm chuyển động giữ hình tĩnh, nhãn và số; không có nghĩa thiết yếu chỉ nằm ở màu hay rung.
- [ ] Đổi epoch hủy subscription/voice/tween cũ; callback asset muộn kiểm lại vé và desired hiện tại.
- [ ] Đọc lại hiện trạng không tiêu thụ notice; narration có chính sách ngắt/ưu tiên và kiểm trên nền tảng dự kiến.
- [ ] Biên bản tách kết quả Node khỏi kiểm engine, nghe/nhìn và thử tự nguyện; không tuyên bố tuân thủ hay chẩn đoán từ mô hình.

## Tài liệu tham khảo

Các nguồn dưới đây được mở để đối chiếu nguyên tắc hoặc cơ chế liên quan. Mô hình Robot Vườn, ngưỡng 20/30, TTL 30 tick, ngân sách notice và chương trình là ví dụ giảng dạy tự xây dựng, không phải mã hay cấu hình được các nguồn này chứng nhận. Tài liệu engine trực tuyến có thể đổi; đối chiếu phiên bản dùng trong dự án trước khi áp dụng API.

1. [Xbox Accessibility Guideline 103 — Additional channels for visual and audio cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues): định hướng truyền thông tin quan trọng qua nhiều phương thức.
2. [Xbox Accessibility Guideline 104 — Subtitles and captions](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-104-subtitles-captions): phân biệt lời thoại và thông tin âm thanh cần được diễn đạt.
3. [Xbox Accessibility Guideline 106 — Screen narration](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-106-screen-narration): phạm vi, cách trình bày và các vấn đề tích hợp lời đọc trên nền tảng.
4. [W3C — Understanding Use of Color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html): không dùng màu là dấu hiệu thị giác duy nhất mang ý nghĩa.
5. [W3C — Understanding Animation from Interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html): quyền tắt chuyển động không thiết yếu do tương tác và các giới hạn của phạm vi web.
6. [Godot — Using signals](https://docs.godotengine.org/en/stable/getting_started/step_by_step/signals.html): cơ chế phát và nhận thông báo giữa node.
7. [Godot — Audio buses](https://docs.godotengine.org/en/stable/tutorials/audio/audio_buses.html): định tuyến âm thanh qua bus; không thay thế việc kiểm tra bản mix, thiết bị và headroom.

Đọc tài liệu để hiểu phạm vi của từng cơ chế, rồi kiểm chứng trên prototype của mình. Một mô hình logic đúng và một bảng ánh xạ có chủ ý là điểm xuất phát tốt; khả năng tiếp nhận của sản phẩm thực tế vẫn cần được kiểm tra bằng nội dung, thiết bị, cài đặt và người sử dụng dự kiến.
