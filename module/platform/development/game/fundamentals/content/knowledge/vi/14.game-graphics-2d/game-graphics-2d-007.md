# Tạo hiệu ứng hạt, vệt chuyển động và phản hồi trúng đòn

> **Trọng tâm bài học:** tạo hạt có vòng đời, vệt lưu đường đi và tín hiệu phản hồi giúp người chơi đọc đúng một tương tác hư cấu đã được xác nhận. **Nguyên tắc cốt lõi:** luật chơi quyết định kết quả, còn hiệu ứng chỉ tiêu thụ sự kiện trong ngân sách hữu hạn; tắt hoặc giảm phần trang trí không được làm thay đổi kết quả ấy.

## Mục tiêu học tập

- Phân biệt dữ liệu và vai trò của hạt, vệt chuyển động và phản hồi tương tác.
- Tính tuổi, vận tốc, độ trong suốt và kích thước theo giây trong cùng hệ tọa độ.
- Thiết kế luồng sự kiện phát burst một lần và cửa sổ chống trùng có giới hạn rõ ràng.
- Cài đặt vệt lấy mẫu theo khoảng cách, giữ phần dư, tự hết tuổi và ngắt khi teleport.
- Áp dụng giới hạn pool, số điểm vệt và số bước bù mà vẫn giữ tín hiệu xác nhận khi giảm chuyển động.
- Kiểm chứng tính độc lập của luật chơi và hiệu ứng bằng kiểm thử dữ liệu, đồng thời chỉ ra phần cần kiểm tra trực quan trên thiết bị.

## 1. Bối cảnh và phạm vi

Một chuyển động đúng về mặt số học chưa chắc đã dễ đọc khi chơi. Một quả bóng đồ chơi vừa chạm tấm đệm có thể đã đổi hướng, nhưng người chơi không nhận ra khoảnh khắc tiếp xúc. Một nhân vật lướt nhanh có thể tới vị trí mới mà không để lại dấu hiệu nào cho biết hướng đi. Hiệu ứng đồ họa 2D giúp nối **hành động, kết quả và sự chú ý** của người chơi.

Trong bài này, “trúng đòn” là tên một nhóm **phản hồi tương tác trong trò chơi hư cấu**. Ví dụ xuyên suốt là bóng tròn, tấm đệm, chấm sáng và vòng xác nhận; không mô phỏng tổn thương hay sự kiện ngoài đời. Kỹ thuật cũng áp dụng cho thu thập vật phẩm, đáp đất, chạm nút và hoàn thành câu đố.

Bài thuộc chương **Đồ họa 2D** của lộ trình phát triển game: hiệu ứng nhận đầu ra từ vòng lặp cập nhật, điều khiển và vật lý; kết quả phải phục vụ khả năng đọc tình huống, không thay đổi luật hay che mất trải nghiệm chơi. Cần biết JavaScript căn bản, vector hai chiều, `delta time`, Canvas và khái niệm sự kiện. Không cần ảnh, thư viện ngoài hoặc tài sản mua sẵn.

## 2. Ba công cụ, ba loại thông tin

| Công cụ | Dữ liệu cốt lõi | Hữu ích khi cần nói | Không nên dùng thay cho |
|---|---|---|---|
| Hệ hạt | Nhiều phần tử có vị trí, vận tốc, tuổi và thời gian sống riêng | “Có một sự kiện ngắn tại đây” hoặc “vùng này đang hoạt động” | Collider, phép tính điểm hoặc kết quả xác nhận tương tác |
| Vệt chuyển động | Chuỗi vị trí của một đối tượng theo thời gian | “Đối tượng vừa đi theo hướng này” | Vận tốc thật của đối tượng hoặc lịch sử va chạm chính xác |
| Phản hồi tương tác | Ánh xạ từ loại sự kiện sang một gói tín hiệu | “Tương tác đã được chấp nhận, với loại kết quả này” | Nguồn quyết định tương tác có hợp lệ hay không |

Một hạt rời khỏi điểm phát có thể tiếp tục bay sau khi bóng đổi hướng. Một điểm vệt giữ lại nơi bóng **đã đi qua**, vì thế không được gắn cứng toàn bộ vệt vào bóng. Một vòng xác nhận có thể xuất hiện dù đã hết ngân sách hạt: thông tin chính không nên phụ thuộc vào đồ trang trí còn chỗ hay không.

### 2.1. Bắt đầu từ câu hỏi người chơi cần trả lời

Trước khi thêm số lượng hạt, viết một câu mô tả mục đích. Ví dụ: “Khi bóng chạm đệm, người chơi nhận ra điểm chạm và hướng bật lại trong một lần liếc.” Từ đó chọn:

1. Một vòng nhỏ tại điểm chạm để định vị.
2. Một chùm chấm sáng nghiêng về phía bật lại để nhấn hướng.
3. Một vệt ngắn sau bóng để đọc đường đi.
4. Bộ đếm tiếp xúc bằng chữ để có kênh đối chiếu ngoài hoạt ảnh.

Không cần đồng thời làm rung màn hình, đổi toàn bộ bảng màu, phát hàng trăm hạt và kéo dài vệt. Mỗi lớp thêm vào phải trả lời một câu hỏi mới. Nếu hai lớp chỉ cạnh tranh sự chú ý, bỏ một lớp thường hiệu quả hơn tăng cả hai.

### 2.2. Tách cường độ khỏi độ lớn kết quả luật chơi

“Hiệu ứng mạnh hơn” không có nghĩa “luật chơi gây kết quả lớn hơn”. Có thể ánh xạ một mức trình bày đã chuẩn hóa `s ∈ [0, 1]` sang số hạt, kích thước hoặc thời gian sống; nhưng không đọc ngược số hạt để suy ra điểm, sát thương ảo hay chiến thắng. Với game nhiều người, máy khách chỉ hiện phản hồi xác nhận khi nhận đúng loại kết quả từ nguồn có thẩm quyền; phản hồi dự đoán, nếu có, cần một phong cách khác và chính sách sửa sai riêng.

## 3. Kiến trúc: luật chơi phát sự kiện, đồ họa tiêu thụ

```mermaid
flowchart LR
    A[Input và mô phỏng] --> B[Luật chơi xác nhận tương tác]
    B --> C[Sự kiện bất biến với ID và vị trí]
    C --> D[Bộ phản hồi kiểm tra trùng]
    D --> E[Chùm hạt có ngân sách]
    D --> F[Vòng xác nhận và thông tin chữ]
    A --> G[Lấy mẫu đường đi]
    G --> H[Vệt ngắn có tuổi]
    E --> I[Bộ vẽ]
    F --> I
    H --> I
```

Mũi tên không đi từ bộ vẽ về bước tính luật. Việc tắt hạt, bỏ bớt điểm vệt hoặc hạ chất lượng không được làm bóng đổi hướng khác, nhận nhiều điểm hơn hay bỏ qua một tiếp xúc.

Một sự kiện ví dụ:

```json
{
  "kind": "contact-confirmed",
  "id": "round-4:contact-18",
  "x": 690,
  "y": 180,
  "nx": -1,
  "ny": 0
}
```

- `kind` diễn đạt **ý nghĩa**, không phải tên một hàm đồ họa như `drawSpark()`.
- `id` định danh một lần tương tác, nên có phạm vi phiên/lượt chơi để tránh trùng giữa các lần khởi động lại.
- `x`, `y` là ảnh chụp tọa độ lúc sự kiện xảy ra, không phải tham chiếu tới vị trí tiếp tục di chuyển.
- `nx`, `ny` biểu diễn hướng muốn chùm hạt tỏa ra; ví dụ này dùng hướng từ đệm trở lại vùng chơi.

Với va chạm kéo dài, một callback có thể chạy ở nhiều bước mô phỏng. Quy tắc “chỉ phát ở lúc bắt đầu tiếp xúc” phải nằm ở nơi hiểu vòng đời tiếp xúc. Chống trùng ID ở tầng hiệu ứng là hàng rào phụ, không sửa được việc tầng luật tạo ID mới ở mọi bước khi hai vật vẫn áp vào nhau.

### 3.1. Không phát trong `render()`

`render()` có thể được gọi nhiều hoặc ít hơn số bước mô phỏng. Nếu mỗi lần vẽ kiểm tra `isTouching` rồi phát 12 hạt, màn hình tần số quét cao sẽ tạo nhiều hạt hơn. Cũng không đặt việc trừ tài nguyên hoặc cộng điểm trong callback “hoạt ảnh đã chạy xong”: hiệu ứng có thể bị bỏ qua, dừng, bị tái sử dụng từ pool hoặc vô hiệu hóa trong cài đặt.

Luồng thích hợp là: cập nhật trạng thái → xác nhận kết quả → phát sự kiện → cập nhật hiệu ứng → vẽ trạng thái hiện có. Thứ tự cụ thể cần nhất quán. Trong mẫu thực hành, hạt cũ được cập nhật trước; sự kiện mới sinh hạt ở cuối bước để chúng xuất hiện với tuổi bằng không.

### 3.2. Cửa sổ chống trùng phải có hợp đồng

Giữ mọi ID mãi mãi gây tăng bộ nhớ. Giữ 128 ID gần nhất thì hữu hạn, nhưng không bảo đảm loại trùng cho một sự kiện rất cũ đã bị loại khỏi cửa sổ. Bản mẫu dùng phương án thứ hai cho hàng đợi nội bộ ngắn, không phải giao thức mạng hay hệ thống lưu giao dịch. Trong dự án thật, chọn cửa sổ theo thời gian giao lại, phạm vi phiên và chính sách replay; đừng hứa “exactly once” chỉ vì có một `Set`.

## 4. Mô hình hạt tối thiểu

Mỗi hạt có thể lưu:

| Trường | Ý nghĩa | Đơn vị trong bài |
|---|---|---|
| `x`, `y` | Tọa độ trong thế giới logic | pixel logic |
| `vx`, `vy` | Vận tốc | pixel logic/giây |
| `age`, `life` | Tuổi hiện tại và tổng thời gian sống | giây |
| `radius` | Bán kính lúc sinh | pixel logic |
| `active` | Slot đang được dùng hay rảnh | boolean |

Mô hình trình diễn đặt trục X sang phải, Y xuống dưới. Gia tốc Y dương làm chấm sáng cong xuống; đó là lựa chọn hình thức, không phải mô phỏng vật liệu thật.

### 4.1. Tuổi chuẩn hóa điều khiển hình thức

Đặt `u = clamp(age / life, 0, 1)`. Một bộ đường cong đơn giản:

- Độ trong suốt: `alpha(u) = (1 - u)²`.
- Bán kính hiển thị: `r(u) = r0 × (1 - 0,7u)`.
- Tồn tại: hạt hết hiệu lực khi `age >= life`.

Cách này tách “sống bao lâu” khỏi “trông như thế nào ở một phần của cuộc đời”. Hai hạt có `life` khác nhau vẫn dùng cùng đường cong. Không liên tục trừ `alpha -= 0.04` theo frame vì kết quả sẽ đổi theo số lần vẽ.

Đường cong không cần phức tạp để rõ ý. Cho mọi thuộc tính dao động ngẫu nhiên cùng lúc thường làm mất phong cách. Hãy giữ một màu chủ đạo, một khoảng tuổi hẹp và một quy luật chuyển động trước; sau đó thêm biến thiên có kiểm soát.

### 4.2. Cập nhật theo thời gian, không theo frame

Với gia tốc không đổi `g`, khoảng cập nhật `dt` giây:

`x' = x + vx × dt`

`y' = y + vy × dt + 0,5 × g × dt²`

`vy' = vy + g × dt`

Đây là nghiệm chuyển động gia tốc không đổi cho hạt trang trí, không phải bộ giải va chạm tổng quát. Nếu hạt sẽ hết đời giữa bước, chỉ tích phân trong `min(dt, life - age)`, rồi trả slot về trạng thái rảnh. Không để tuổi âm, thời gian sống bằng không hoặc `NaN` đi vào phép tính.

Nếu thêm lực cản theo dạng `v *= 0.95` mỗi frame, mức cản thay đổi theo tần số cập nhật. Có thể dùng `v *= exp(-k × dt)` với `k` theo giây, hoặc dùng bước cố định và chấp nhận sai số tích phân đã đo. Không trộn tùy tiện nghiệm gia tốc bên trên với lực biến thiên rồi gọi toàn bộ là nghiệm chính xác.

### 4.3. Hướng phát và ngẫu nhiên

Từ pháp tuyến đã chuẩn hóa `n`, tính `baseAngle = atan2(ny, nx)`. Cho góc phát lệch trong một khoảng quanh hướng đó và chọn tốc độ từ khoảng hẹp. Ví dụ góc lệch tối đa 90° tạo một nửa hình tròn hướng vào vùng chơi; đây chỉ là phong cách cho chấm sáng.

Bộ sinh giả ngẫu nhiên có seed giúp tái hiện một ca lỗi. Hai lần chạy cùng seed, cùng thứ tự yêu cầu và cùng ngân sách slot phải cho cùng dữ liệu hạt. Điều đó **không** đồng nghĩa toàn bộ game đã xác định trên mọi nền tảng. Không dùng chung luồng ngẫu nhiên này với sinh bản đồ hay kết quả luật chơi: hạ chất lượng hiệu ứng không được làm thay đổi diễn biến game.

### 4.4. Phát theo chùm và phát liên tục

- **Burst:** một sự kiện tạo số lượng yêu cầu cụ thể, ví dụ 14 hạt.
- **Rate:** một emitter hoạt động tạo trung bình `rate` hạt/giây.

Với phát liên tục, giữ phần dư:

```text
carry += rate * dt
requested = floor(carry)
carry -= requested
spawn(min(requested, remainingBudget))
```

Nếu `rate = 24` hạt/giây và `dt = 1/60`, phần dư tăng 0,4 mỗi bước; không làm tròn riêng từng bước thành 0. Khi đã hết ngân sách, phần hạt bị bỏ không nên tích lại thành “nợ” rồi tràn ra trong một frame sau đó. Phần dư số lẻ và số lượng bị từ chối là hai khái niệm khác nhau.

Với emitter di chuyển nhanh, phát toàn bộ hạt ở vị trí cuối bước có thể tạo các cụm cách nhau. Có thể phân bố điểm sinh dọc đoạn di chuyển hoặc phát theo khoảng cách. Trước khi tăng số lượng, kiểm tra cách lấy mẫu.

## 5. Pool, ngân sách và chất lượng suy giảm có kiểm soát

Pool là tập slot tạo trước rồi tái sử dụng. Nó giảm việc tạo/hủy đối tượng hạt thường xuyên, nhưng không tự giải quyết mọi chi phí CPU hay GPU. Cần giới hạn ít nhất:

- Số slot hạt đang tồn tại và tổng dung lượng pool.
- Số hạt được yêu cầu bởi một sự kiện.
- Số điểm và số emitter của vệt.
- Thời gian sống tối đa.
- Số bước bù mô phỏng trong một frame.
- Kích thước và vùng phủ của sprite trong phiên bản dùng texture.

Ở trạng thái phát ổn định, ước lượng ban đầu là `N ≈ rate × meanLife`. Emitter 120 hạt/giây, tuổi trung bình 0,4 giây có khoảng 48 hạt cùng sống. Đây không phải giới hạn đỉnh: nhiều burst xảy ra gần nhau có thể làm số lượng tăng nhanh. Với burst 14 hạt mỗi 0,25 giây và tuổi tối đa 0,4 giây, có thể có hai chùm chồng nhau, tức 28 hạt, trước khi xét các emitter khác.

Bản mẫu dùng **drop-new**: hết chỗ thì không nhận hạt trang trí mới, tăng bộ đếm `dropped`, nhưng vẫn xác nhận sự kiện bằng vòng và bộ đếm. Trong dự án lớn hơn có thể dành riêng ngân sách cho phản hồi quan trọng, hoặc thu hồi hạt trang trí ít ưu tiên. Không thu hồi tùy tiện tín hiệu mà người chơi cần để ra quyết định.

Khi tái sử dụng slot, đặt lại mọi trường có ảnh hưởng đến cập nhật và vẽ. Một màu, tuổi hoặc scale còn sót từ lần dùng trước là lỗi rất khó thấy nếu chỉ kiểm thử một sự kiện đơn lẻ. Không giữ tham chiếu tới slot như một thực thể có danh tính lâu dài: slot cũ có thể đã thuộc một hạt khác.

### 5.1. Số hạt không phải thước đo duy nhất

Một nghìn chấm nhỏ có thể khác xa một nghìn sprite trong suốt lớn phủ kín màn hình. Các lớp trong suốt chồng nhau gây vẽ nhiều lần trên cùng vùng điểm ảnh, thường gọi là overdraw. Vì thế hãy đo trên thiết bị mục tiêu, thử giảm kích thước sprite và thời gian sống chứ không chỉ giảm số lượng. Nếu bottleneck nằm ở GPU fill rate thì pool ở CPU chưa chắc cải thiện frame time.

Tài liệu Godot giới thiệu cả hệ hạt CPU và GPU, cùng cách điều khiển bằng material hoặc thuộc tính node. Đó là các lựa chọn triển khai, không phải lời bảo đảm rằng GPU luôn nhanh hơn ở mọi tải và thiết bị. [Godot: 2D particle systems](https://docs.godotengine.org/en/stable/tutorials/2d/particle_systems_2d.html).

## 6. Vệt chuyển động là lịch sử, không phải bản sao của vận tốc

Vệt lưu những điểm mà đối tượng đã đi qua, kèm thời điểm lấy mẫu. Bộ vẽ nối các điểm còn trong thời gian sống. Đầu vệt đi theo đối tượng; đuôi vệt tự mất khi điểm cũ hết tuổi.

### 6.1. Chọn cách lấy mẫu

| Chiến lược | Ưu điểm | Vấn đề cần xử lý |
|---|---|---|
| Mỗi lần render thêm một điểm | Dễ làm bản thử | Mật độ phụ thuộc tần số vẽ; đứng yên vẫn tạo điểm trùng |
| Mỗi khoảng thời gian cố định | Dễ ghép vòng lặp mô phỏng | Chuyển động nhanh tạo đoạn dài hơn |
| Mỗi khoảng cách cố định | Mật độ dọc đường tương đối đều | Cần nội suy và xử lý teleport; góc cong giữa hai mẫu đầu vào vẫn có thể bị mất |
| Kết hợp thời gian và khoảng cách | Dễ kiểm soát nhiều loại chuyển động | Logic và giới hạn phức tạp hơn |

Mẫu trong bài nhận vị trí ở bước mô phỏng cố định, rồi nội suy thêm điểm cách nhau 4 pixel dọc từng đoạn đầu vào. Nó không khôi phục được đường cong mà đầu vào chưa từng ghi nhận. Nếu đối tượng đổi hướng giữa hai tick, cần đưa điểm đổi hướng vào lịch sử hoặc dùng dữ liệu có độ phân giải phù hợp.

### 6.2. Giữ phần dư khoảng cách

Giả sử đã đi 3 pixel từ điểm vệt cuối, khoảng cách mẫu là 4 pixel. Bước tiếp theo đi 5 pixel thì cần lấy điểm sau 1 pixel đầu và thêm điểm sau 4 pixel nữa. Nếu chỉ kiểm tra “đã đi hơn 4 chưa” rồi lấy vị trí cuối, vệt sẽ bị dồn cục và phụ thuộc cách chia bước.

Với đoạn từ `A` đến `B`, độ dài `d`, một điểm cách `s` từ A có:

`P = A + (B - A) × (s / d)`

Thời điểm cũng nội suy theo cùng tỷ lệ để điểm ở đầu đoạn cũ hơn điểm ở cuối. Không gán thời gian cuối bước cho tất cả điểm vừa nội suy, nếu muốn đuôi phai nhất quán khi đối tượng chạy nhanh.

### 6.3. Ngắt vệt đúng chỗ

Phải xóa hoặc mở một đoạn vệt mới khi:

- Đối tượng được dịch chuyển tức thời, hồi về điểm xuất phát hoặc thay cảnh.
- Hệ tọa độ đầu vào thay đổi đột ngột.
- Có cờ discontinuity từ mô phỏng.
- Khoảng nhảy vượt ngưỡng an toàn của phong cách hiển thị.

Một ngưỡng khoảng cách chỉ là hàng rào. Chuyển động hợp lệ rất nhanh có thể vượt ngưỡng; teleport ngắn có thể không vượt. Cờ teleport tường minh đáng tin hơn. Bản mẫu kết hợp cả hai và chọn xóa vệt, không cố nối một đường dài xuyên màn hình.

### 6.4. Vệt phải tiếp tục già đi khi đứng yên

Nếu chỉ loại điểm cũ khi thêm được điểm mới, vệt của vật đã dừng sẽ tồn tại mãi. Mọi bước cập nhật vẫn gọi lấy mẫu, dù vị trí không đổi; hàm luôn loại điểm quá tuổi trước khi xét khoảng cách. Khi pause, đồng hồ hiệu ứng cũng dừng theo chủ ý của bản mẫu. Game có thể chọn một đồng hồ giao diện riêng, nhưng phải nói rõ loại hiệu ứng nào còn chạy trong menu tạm dừng.

Bản mẫu dùng bộ đệm vòng với số điểm cố định. Khi đầy, điểm cũ nhất bị thay thế. Vì vậy thời lượng nhìn thấy của vệt còn chịu giới hạn dung lượng: chạy quá nhanh có thể khiến đuôi ngắn hơn tuổi đặt ra. Muốn giữ đủ đuôi, ước lượng `capacity >= speedMax × trailLife / spacing + 1` rồi cộng phần dự phòng và kiểm tra số liệu thực tế.

## 7. Tọa độ, lớp vẽ và trạng thái render

### 7.1. Thống nhất không gian tọa độ

Trong demo, vị trí bóng, hạt, điểm vệt và điểm sự kiện đều dùng không gian logic 720 × 360. Canvas có thể được CSS thu nhỏ mà không đổi hệ tọa độ logic. Không có camera hay đầu vào con trỏ, nên không cần biến đổi ngược tọa độ chuột.

Trong game có camera, lưu hiệu ứng tại tọa độ world rồi áp dụng cùng phép biến đổi camera lúc vẽ. Hiệu ứng bám vào nhân vật có thể dùng local space; hiệu ứng để lại phía sau thường dùng world space. Không biến đổi world sang screen lúc sinh rồi lại áp dụng camera lần nữa lúc vẽ. Không trộn tọa độ UI với tọa độ game chỉ vì cả hai đều biểu diễn bằng hai số.

### 7.2. Thứ tự vẽ đề xuất

1. Nền được xóa/vẽ lại hoàn toàn.
2. Vệt ở phía sau đối tượng.
3. Hạt trang trí.
4. Bóng hoặc nhân vật chính.
5. Vòng xác nhận ở lớp dễ thấy.
6. Chữ và giao diện ở lớp riêng.

Một nhóm hạt nền có thể cần vẽ trước nhân vật; nhóm hạt nhấn tương tác có thể vẽ sau. Hãy chọn theo khả năng đọc, không mặc định mọi hạt đều nằm trên cùng.

Trong Canvas, `source-over` vẽ chồng thông thường; `lighter` cộng giá trị màu ở vùng chồng nhau. Có thể dùng cộng sáng cho một số phong cách, nhưng nhiều lớp sẽ làm mất chi tiết. Luôn đóng phạm vi bằng `save()`/`restore()` hoặc đặt lại trạng thái rõ ràng để blend mode và alpha không rò sang UI. [MDN: globalCompositeOperation](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/globalCompositeOperation).

Không tạo vệt bằng cách cố tình không xóa Canvas nếu bạn cần kiểm soát tuổi, pause, reset và camera. Kỹ thuật phủ nền bán trong suốt có thể phù hợp cho một hiệu ứng màn hình riêng, nhưng lịch sử khi đó nằm trong framebuffer, khó xóa theo từng đối tượng và dễ phụ thuộc số lần render.

## 8. Ví dụ hoàn chỉnh: phòng thử bóng và chấm sáng

Ví dụ gồm hai tệp người học tự lưu trong cùng một thư mục: `effects.js` chứa dữ liệu thuần; `index.html` nối dữ liệu với Canvas. Không cần cài package. Mở `index.html` bằng trình duyệt để quan sát; có thể chạy phần kiểm thử bằng Node.js. Tất cả hình đều được vẽ bằng code.

**Hợp đồng của bản mẫu:** đồng hồ mô phỏng tính bằng giây và không đi lùi; tọa độ đầu vào hữu hạn; sự kiện có ID duy nhất trong phiên; hàng đợi giao lại không vượt cửa sổ 128 ID. Pool và vệt có dung lượng hữu hạn. Đây là ví dụ học tập cho một vật thể, không phải framework hiệu ứng hoặc giao thức mạng hoàn chỉnh.

### 8.1. Tệp `effects.js`: lõi không phụ thuộc trình duyệt

```js
"use strict";

const Effects = (() => {
  const finite = (...values) => values.every(Number.isFinite);
  const clamp01 = value => Math.max(0, Math.min(1, value));
  function validDt(dt) {
    if (!Number.isFinite(dt) || dt < 0) throw new RangeError("dt >= 0");
  }
  function rngFromSeed(seed) {
    let state = seed >>> 0;
    return () => {
      state = (state + 0x6D2B79F5) >>> 0;
      let z = state;
      z = Math.imul(z ^ (z >>> 15), z | 1);
      z ^= z + Math.imul(z ^ (z >>> 7), z | 61);
      return ((z ^ (z >>> 14)) >>> 0) / 4294967296;
    };
  }

  class ParticlePool {
    constructor(capacity = 160, seed = 1234) {
      if (!Number.isInteger(capacity) || capacity < 1 || capacity > 10000) {
        throw new RangeError("capacity: integer 1..10000");
      }
      this.items = Array.from({ length: capacity }, () => ({
        active: false, x: 0, y: 0, vx: 0, vy: 0,
        age: 0, life: 1, radius: 1
      }));
      this.random = rngFromSeed(seed);
      this.dropped = 0;
    }
    emit(x, y, nx, ny, count = 14) {
      if (!finite(x, y, nx, ny) || !Number.isInteger(count) || count < 0) {
        throw new TypeError("invalid burst");
      }
      // Giới hạn cả yêu cầu, không chỉ số slot được chấp nhận.
      const requested = Math.min(count, this.items.length);
      const length = Math.hypot(nx, ny);
      if (length < 1e-8) throw new RangeError("normal must be nonzero");
      const base = Math.atan2(ny / length, nx / length);
      let spawned = 0;
      for (const p of this.items) {
        if (spawned === requested) break;
        if (p.active) continue;
        const angle = base + (this.random() - 0.5) * Math.PI;
        const speed = 50 + 80 * this.random();
        p.x = x; p.y = y;
        p.vx = Math.cos(angle) * speed;
        p.vy = Math.sin(angle) * speed;
        p.age = 0;
        p.life = 0.18 + 0.22 * this.random();
        p.radius = 2 + 2 * this.random();
        p.active = true;
        spawned++;
      }
      this.dropped += count - spawned;
      return spawned;
    }
    step(dt) {
      validDt(dt);
      const gravity = 100;
      for (const p of this.items) {
        if (!p.active) continue;
        const remaining = p.life - p.age;
        const h = Math.min(dt, remaining);
        p.x += p.vx * h;
        p.y += p.vy * h + 0.5 * gravity * h * h;
        p.vy += gravity * h;
        // Chạm cuối đời thì gán đúng life, tránh sai số cộng số thực.
        p.age = dt >= remaining ? p.life : p.age + h;
        if (p.age >= p.life) p.active = false;
      }
    }
    clear() {
      for (const p of this.items) p.active = false;
    }
    get activeCount() {
      let count = 0;
      for (const p of this.items) if (p.active) count++;
      return count;
    }
  }

  class Trail {
    constructor(capacity = 64, life = 0.32, spacing = 4, breakDistance = 90) {
      if (!Number.isInteger(capacity) || capacity < 2 || capacity > 4096 ||
          !finite(life, spacing, breakDistance) || life <= 0 ||
          spacing <= 0 || breakDistance < spacing ||
          breakDistance / spacing > 1024) {
        throw new RangeError("invalid trail configuration");
      }
      this.points = Array.from({ length: capacity }, () => ({ x: 0, y: 0, t: 0 }));
      this.life = life;
      this.spacing = spacing;
      this.breakDistance = breakDistance;
      this.previous = { x: 0, y: 0, t: 0 };
      this.clear();
    }
    clear() {
      this.head = 0;
      this.size = 0;
      this.carry = 0;
      this.hasPrevious = false;
    }
    push(x, y, t) {
      const index = (this.head + this.size) % this.points.length;
      const p = this.points[index];
      p.x = x; p.y = y; p.t = t;
      if (this.size < this.points.length) this.size++;
      else this.head = (this.head + 1) % this.points.length;
    }
    expire(t) {
      while (this.size > 0 && t - this.points[this.head].t > this.life) {
        this.head = (this.head + 1) % this.points.length;
        this.size--;
      }
    }
    sample(x, y, t, teleport = false) {
      if (!finite(x, y, t) || t < 0) throw new TypeError("invalid sample");
      if (this.hasPrevious && t < this.previous.t) {
        throw new RangeError("trail time must not go backward");
      }
      this.expire(t);
      const old = this.previous;
      const dx = x - old.x, dy = y - old.y;
      const distance = Math.hypot(dx, dy);
      if (!this.hasPrevious || teleport || distance > this.breakDistance) {
        this.clear();
        this.push(x, y, t);
      } else if (distance > 0) {
        for (let s = this.spacing - this.carry; s <= distance; s += this.spacing) {
          const u = s / distance;
          const stamp = old.t + (t - old.t) * u;
          if (t - stamp <= this.life) this.push(old.x + dx * u, old.y + dy * u, stamp);
        }
        this.carry = (this.carry + distance) % this.spacing;
      }
      old.x = x; old.y = y; old.t = t;
      this.hasPrevious = true;
    }
    visit(callback) {
      for (let i = 0; i < this.size; i++) {
        callback(this.points[(this.head + i) % this.points.length], i);
      }
    }
  }

  class Feedback {
    constructor(capacity = 160, seed = 1234) {
      this.pool = new ParticlePool(capacity, seed);
      this.seen = new Set();
      this.reduced = false;
      this.accepted = 0;
      this.marker = { x: 0, y: 0, remaining: 0, duration: 0.18 };
    }
    setReduced(value) {
      this.reduced = Boolean(value);
      if (this.reduced) this.pool.clear();
    }
    accept(event) {
      if (!event || event.kind !== "contact-confirmed" ||
          typeof event.id !== "string" || event.id.length === 0 ||
          !finite(event.x, event.y, event.nx, event.ny) ||
          Math.hypot(event.nx, event.ny) < 1e-8) return false;
      if (this.seen.has(event.id)) return false;
      this.seen.add(event.id);
      if (this.seen.size > 128) this.seen.delete(this.seen.values().next().value);
      this.accepted++;
      this.marker.x = event.x;
      this.marker.y = event.y;
      this.marker.duration = this.reduced ? 0.3 : 0.18;
      this.marker.remaining = this.marker.duration;
      if (!this.reduced) this.pool.emit(event.x, event.y, event.nx, event.ny, 14);
      return true;
    }
    step(dt) {
      validDt(dt);
      this.pool.step(dt);
      this.marker.remaining = Math.max(0, this.marker.remaining - dt);
    }
  }

  return Object.freeze({ ParticlePool, Trail, Feedback, clamp01 });
})();

if (typeof module !== "undefined" && module.exports) module.exports = Effects;
```

Pool duyệt tối đa `capacity` slot khi phát và khi cập nhật; cấu hình nhỏ giúp cách cài đặt dễ đọc. Với tải lớn, có thể quản lý danh sách slot rảnh và danh sách active để tránh quét toàn pool, nhưng cần đo trước khi thay đổi. Pool này tránh cấp phát **đối tượng hạt** trong vòng lặp phát; không tuyên bố toàn ứng dụng không cấp phát, vì `Set`, hàm callback và hệ trình duyệt vẫn có chi phí riêng.

`Trail.push()` ghi đè điểm cũ nhất khi đầy. Vòng `for` lấy mẫu được chặn gián tiếp bởi tỷ lệ `breakDistance / spacing`; khoảng nhảy quá xa không được chia thành hàng triệu điểm. Các giá trị mặc định chỉ tạo tối đa khoảng 23 điểm trên một đoạn hợp lệ.

`Feedback` có một marker: nếu nhiều sự kiện tới rất gần nhau, vị trí mới nhất thay marker trước. Đó là chính sách giảm chi phí công khai của demo, không phải bảo đảm mỗi sự kiện đều có một vòng riêng. Mọi sự kiện hợp lệ chưa trùng vẫn tăng `accepted`, kể cả khi pool đã đầy.

### 8.2. Tệp `index.html`: cập nhật và vẽ

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Phòng thử hiệu ứng 2D</title>
<style>
  body { margin: 24px; background: #101827; color: #e5edf7;
         font: 16px/1.5 system-ui, sans-serif; }
  canvas { width: min(100%, 720px); height: auto; display: block;
           border: 1px solid #61738b; margin-block: 16px; }
  button, label { margin: 0 12px 8px 0; }
  button { font: inherit; padding: 6px 12px; }
  output { display: block; font-variant-numeric: tabular-nums; }
</style>
<h1>Phòng thử bóng đồ chơi</h1>
<p>Quan sát bóng chạm hai đệm. Nút mẫu chỉ tạo một sự kiện trình diễn,
không thay đổi hướng hoặc tốc độ bóng.</p>
<button id="sample">Phản hồi mẫu</button>
<button id="pause" aria-pressed="false">Tạm dừng</button>
<label><input id="reduce" type="checkbox"> Giảm chuyển động hiệu ứng</label>
<canvas id="view" width="720" height="360"
 aria-label="Bóng tròn di chuyển qua lại giữa hai đệm, có vệt và chấm sáng.">
Trình duyệt cần hỗ trợ Canvas để xem hình. Bộ đếm bên dưới vẫn nằm ngoài Canvas.
</canvas>
<output id="metrics" aria-live="off"></output>
<p id="state" role="status" aria-live="polite">Đang chạy.</p>
<script src="effects.js"></script>
<script>
"use strict";
const canvas = document.querySelector("#view");
const ctx = canvas.getContext("2d");
if (!ctx) throw new Error("Canvas 2D không khả dụng");
const metrics = document.querySelector("#metrics");
const state = document.querySelector("#state");
const reduce = document.querySelector("#reduce");
const pause = document.querySelector("#pause");
const preference = matchMedia("(prefers-reduced-motion: reduce)");
const fx = new Effects.Feedback(160, 7);
const trail = new Effects.Trail();
const ball = { x: 80, y: 180, vx: 160, radius: 14 };
const left = 30, right = 690;
const fixed = 1 / 120;
let paused = false, simTime = 0, sequence = 0;
let last = null, accumulator = 0;

function applyReduced() {
  fx.setReduced(reduce.checked);
  trail.clear();
  state.textContent = reduce.checked ? "Đã giảm chuyển động hiệu ứng." : "Hiệu ứng thường.";
}
reduce.checked = preference.matches;
applyReduced();
reduce.addEventListener("change", applyReduced);
preference.addEventListener("change", () => {
  reduce.checked = preference.matches;
  applyReduced();
});
pause.addEventListener("click", () => {
  paused = !paused;
  accumulator = 0;
  pause.setAttribute("aria-pressed", String(paused));
  pause.textContent = paused ? "Chạy tiếp" : "Tạm dừng";
  state.textContent = paused ? "Đã tạm dừng cả bóng và hiệu ứng." : "Đang chạy.";
});
function confirmContact(x, y, nx, ny) {
  fx.accept({ kind: "contact-confirmed", id: `lab-session:${++sequence}`, x, y, nx, ny });
}
document.querySelector("#sample").addEventListener("click", () => {
  if (!paused) confirmContact(ball.x, ball.y, 0, -1);
});
document.addEventListener("visibilitychange", () => {
  // Không bù toàn bộ khoảng thời gian tab bị ẩn.
  last = null;
  accumulator = 0;
  trail.clear();
});
function update(dt) {
  simTime += dt;
  fx.step(dt);
  ball.x += ball.vx * dt;
  ball.y = 180 + 50 * Math.sin(simTime * 1.5);
  if (ball.x >= right - ball.radius && ball.vx > 0) {
    ball.x = right - ball.radius;
    ball.vx = -Math.abs(ball.vx);
    confirmContact(right, ball.y, -1, 0);
  } else if (ball.x <= left + ball.radius && ball.vx < 0) {
    ball.x = left + ball.radius;
    ball.vx = Math.abs(ball.vx);
    confirmContact(left, ball.y, 1, 0);
  }
  if (!fx.reduced) trail.sample(ball.x, ball.y, simTime);
}
function draw() {
  ctx.fillStyle = "#101827";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.fillStyle = "#61738b";
  ctx.fillRect(left - 5, 90, 5, 180);
  ctx.fillRect(right, 90, 5, 180);
  ctx.save();
  ctx.strokeStyle = "#79d6ed";
  ctx.lineCap = "round";
  let previous = null;
  trail.visit(p => {
    const freshness = Effects.clamp01(1 - (simTime - p.t) / trail.life);
    if (previous) {
      ctx.globalAlpha = 0.5 * freshness;
      ctx.lineWidth = 2 + 5 * freshness;
      ctx.beginPath();
      ctx.moveTo(previous.x, previous.y);
      ctx.lineTo(p.x, p.y);
      ctx.stroke();
    }
    previous = p;
  });
  ctx.restore();
  ctx.save();
  ctx.globalCompositeOperation = "source-over";
  ctx.fillStyle = "#f8d875";
  for (const p of fx.pool.items) {
    if (!p.active) continue;
    const u = Effects.clamp01(p.age / p.life);
    ctx.globalAlpha = (1 - u) ** 2;
    ctx.beginPath();
    ctx.arc(p.x, p.y, p.radius * (1 - 0.7 * u), 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
  ctx.fillStyle = "#79d6ed";
  ctx.beginPath();
  ctx.arc(ball.x, ball.y, ball.radius, 0, Math.PI * 2);
  ctx.fill();
  const marker = fx.marker;
  if (marker.remaining > 0) {
    const progress = 1 - marker.remaining / marker.duration;
    ctx.save();
    ctx.strokeStyle = "#f8d875";
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.arc(marker.x, marker.y, fx.reduced ? 18 : 18 + 8 * progress, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();
  }
  metrics.textContent = `Đã xác nhận: ${fx.accepted} | Hạt: ${fx.pool.activeCount}/160` +
    ` | Hạt bị bỏ: ${fx.pool.dropped} | Điểm vệt: ${trail.size}/64`;
}
function frame(ms) {
  const elapsed = last === null ? 0 : Math.max(0, Math.min(0.05, (ms - last) / 1000));
  last = ms;
  if (!paused && !document.hidden) {
    accumulator += elapsed;
    let steps = 0;
    while (accumulator >= fixed && steps < 8) {
      update(fixed);
      accumulator -= fixed;
      steps++;
    }
    if (accumulator >= fixed) accumulator %= fixed;
  }
  draw();
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
</script>
</html>
```

`requestAnimationFrame()` đặt lịch callback trước lần vẽ tiếp theo, không bảo đảm một tần số cố định. Cần dùng timestamp để tính khoảng trôi qua, và tự đặt lịch callback tiếp. Tab nền còn có thể bị tạm ngưng callback; vì vậy ví dụ bỏ thời gian tab bị ẩn thay vì tạo một đợt hiệu ứng bù dài. [MDN: requestAnimationFrame](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame).

Ở đây bước mô phỏng là `1/120` giây, còn vẽ diễn ra theo lịch trình duyệt. Demo không nội suy vị trí render giữa hai bước; đây là sự đơn giản hóa có chủ đích. Khi frame chậm, khoảng thời gian nhận vào bị chặn 0,05 giây và mỗi frame có tối đa 8 bước. Phần thời gian bị bỏ làm mô phỏng chạy chậm so với đồng hồ thật, đổi lại không tạo vòng bù vô hạn. Không sao chép chính sách này vào game thi đấu đồng bộ thời gian mà chưa thiết kế riêng cơ chế tick và đồng bộ.

Bóng chuyển động ngang với dao động Y được đặt bằng hàm sin; nó không phải hệ va chạm tổng quát. Với tốc độ và bước mặc định, đoạn di chuyển nhỏ hơn nhiều bề rộng sân. Game có tốc độ lớn hoặc nhiều collider cần giải pháp va chạm phù hợp, không dùng hiệu ứng để che hiện tượng xuyên vật.

### 8.3. Điều cần quan sát

- Khi bóng chạm đệm, một chùm hạt hướng vào sân và một vòng nhỏ xuất hiện đúng điểm tiếp xúc; bộ đếm tăng một lần.
- Vệt nằm sau bóng, tự phai dù bóng có thể đổi hướng; không kéo toàn bộ vệt theo vị trí hiện tại.
- Nút mẫu tạo phản hồi mà không đổi hướng bóng, minh họa việc hai tầng độc lập.
- Tạm dừng giữ nguyên tuổi hạt và vệt. Chạy tiếp không tự sinh một chùm bù.
- Chuyển sang tab khác rồi quay lại không tạo đường nối vệt dài do thời gian bị bỏ.
- Chọn giảm chuyển động xóa ngay hạt đang có, bỏ vệt, giữ vòng tĩnh ngắn và bộ đếm.

Canvas trong mẫu dùng độ phân giải cố định, chưa tự tăng backing store theo mật độ điểm ảnh thiết bị. Trên màn hình mật độ cao, hình có thể mềm hơn. Nếu bổ sung hỗ trợ `devicePixelRatio`, vẫn giữ tọa độ logic nhất quán và chỉ áp dụng scale tại bộ vẽ; không nhân đôi cả dữ liệu world lẫn transform.

### 8.4. Phân tích thiết kế và nhánh biên

1. **Lõi dữ liệu tách khỏi Canvas:** hai tệp dùng chung một API nhưng chỉ bộ nối trình duyệt biết DOM. Nhờ vậy có thể kiểm tra vòng đời, giới hạn và giao lại sự kiện bằng Node.js mà không lẫn lỗi vẽ.
2. **Đồng hồ giây và bước cố định:** bóng, hạt, marker và vệt dùng một đồng hồ mô phỏng. Pause giữ nguyên tuổi; giới hạn công việc bù ngăn một frame chậm chiếm vòng lặp vô hạn, với đánh đổi mất thời gian thực đã nêu.
3. **Bộ nhớ hữu hạn, thông tin độc lập:** pool 160 hạt, vệt 64 điểm và cửa sổ 128 ID chặn tăng trưởng dữ liệu. Khi hạt bị bỏ, marker và bộ đếm vẫn nhận kết quả; đây là suy giảm trang trí, không phải mất sự kiện luật chơi.
4. **Quyền giảm chuyển động:** chế độ giảm bỏ hạt/vệt và độ nở vòng, nhưng không bỏ ý nghĩa xác nhận. Nút pause riêng cho phép dừng cả chuyển động bóng thay vì giả định giảm trang trí đã đáp ứng mọi nhu cầu.

**Nhánh biên đầu-cuối:** khi pool đã đầy mà nhận một ID mới hợp lệ, bộ phản hồi vẫn ghi nhận ID, tăng bộ đếm và cập nhật marker; yêu cầu hạt không còn chỗ được cộng vào `dropped`. Nếu ngay sau đó cùng ID được giao lại trong cửa sổ, hàm trả `false` trước các thay đổi này. Nếu người chơi bật giảm chuyển động giữa chùm, hạt hiện có bị xóa và xác nhận tiếp theo dùng vòng tĩnh; hướng/tốc độ bóng không đổi bởi cả ba tình huống.

## 9. Kiểm thử lõi bằng dữ liệu

Lưu khối sau thành `effects.test.cjs` cạnh `effects.js`, chạy `node effects.test.cjs`. Không cần DOM. Kiểm thử này xác minh vòng đời, giới hạn, tính lặp lại với seed và hợp đồng thời gian; nó không chứng minh hình đã đẹp hoặc đủ nhanh trên thiết bị thật.

```js
"use strict";
const assert = require("node:assert/strict");
const { ParticlePool, Trail, Feedback } = require("./effects.js");
const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-9, `${a} != ${b}`);
const pointsOf = trail => {
  const points = [];
  trail.visit(p => points.push({ ...p }));
  return points;
};

// Seed và chuỗi yêu cầu giống nhau cho dữ liệu giống nhau.
const seededA = new ParticlePool(16, 9);
const seededB = new ParticlePool(16, 9);
seededA.emit(10, 20, 0, -1, 12);
seededB.emit(10, 20, 0, -1, 12);
assert.deepEqual(seededA.items, seededB.items);

// Pool không nở và slot được tái sử dụng sau khi hết đời.
const pool = new ParticlePool(8, 3);
assert.equal(pool.emit(0, 0, 1, 0, 12), 8);
assert.equal(pool.activeCount, 8);
assert.equal(pool.dropped, 4);
assert.equal(pool.emit(0, 0, 1, 0, 3), 0);
assert.equal(pool.dropped, 7);
pool.step(1);
assert.equal(pool.activeCount, 0);
assert.equal(pool.items.length, 8);
assert.equal(pool.emit(5, 6, 1, 0, 1), 1);
assert.equal(pool.items[0].age, 0);
assert.equal(pool.items[0].x, 5);
assert.throws(() => pool.step(-1), RangeError);
assert.throws(() => pool.step(NaN), RangeError);
assert.throws(() => pool.emit(0, 0, 0, 0, 1), RangeError);

// Biên số thực: age + (life - age) có thể nhỏ hơn life một lượng rất nhỏ.
const ending = new ParticlePool(1, 2);
ending.emit(0, 0, 1, 0, 1);
ending.items[0].life = 0.24173131734132766;
ending.items[0].age = 0.113;
ending.step(1);
assert.equal(ending.activeCount, 0);
assert.equal(ending.items[0].age, ending.items[0].life);

// Gia tốc không đổi: chia dt khác nhau vẫn cùng kết quả trước lúc hết đời.
const whole = new ParticlePool(1, 17), pieces = new ParticlePool(1, 17);
whole.emit(0, 0, 0, -1, 1);
pieces.emit(0, 0, 0, -1, 1);
whole.step(0.1);
for (let i = 0; i < 10; i++) pieces.step(0.01);
for (const key of ["x", "y", "vx", "vy", "age"]) {
  near(whole.items[0][key], pieces.items[0][key]);
}

// Vệt lấy mẫu đều, giữ phần dư, ngắt teleport và tự già khi đứng yên.
const trail = new Trail(8, 0.32, 4, 90);
trail.sample(0, 0, 0);
trail.sample(3, 0, 0.03);
trail.sample(12, 0, 0.12);
assert.deepEqual(pointsOf(trail).map(p => p.x), [0, 4, 8, 12]);
near(pointsOf(trail)[1].t, 0.04);
trail.sample(14, 0, 0.13, true);
assert.deepEqual(pointsOf(trail).map(p => p.x), [14]);
trail.sample(14, 0, 0.6);
assert.equal(trail.size, 0);
assert.throws(() => trail.sample(14, 0, 0.5), RangeError);
trail.sample(400, 0, 0.7);
assert.deepEqual(pointsOf(trail).map(p => p.x), [400]);
const small = new Trail(3, 1, 4, 90);
small.sample(0, 0, 0);
small.sample(20, 0, 0.1);
assert.deepEqual(pointsOf(small).map(p => p.x), [12, 16, 20]);

// Sự kiện trùng không tạo hiệu ứng lần hai; reduced vẫn xác nhận.
const feedback = new Feedback(8, 5);
const event = { kind: "contact-confirmed", id: "round-1:1", x: 4, y: 9, nx: 0, ny: -1 };
assert.equal(feedback.accept(event), true);
assert.equal(feedback.accept(event), false);
assert.equal(feedback.accepted, 1);
assert.equal(feedback.pool.activeCount, 8);
feedback.setReduced(true);
assert.equal(feedback.pool.activeCount, 0);
assert.equal(feedback.accept({ ...event, id: "round-1:2" }), true);
assert.equal(feedback.accepted, 2);
assert.equal(feedback.pool.activeCount, 0);
assert.ok(feedback.marker.remaining > 0);
assert.equal(feedback.accept({ ...event, id: "bad", x: Infinity }), false);
assert.equal(feedback.accept({ ...event, id: "bad", kind: "contact-predicted" }), false);
feedback.step(1);
assert.equal(feedback.marker.remaining, 0);
console.log("PASS: particle, trail, feedback contracts");
```

Ca biên số thực cố ý đặt tuổi và thời gian sống để phép cộng `age + (life - age)` có thể làm tròn thấp hơn `life`. Vì vậy lõi kiểm tra `dt >= remaining` trước, rồi gán chính xác `age = life` khi bước đã đi hết phần đời còn lại; không để slot tồn tại thêm một tick chỉ vì sai số làm tròn. Đây là xử lý điểm kết thúc vòng đời, không phải thêm một epsilon tùy ý vào mọi phép tích phân.

Một kiểm thử hữu ích hơn ảnh chụp đơn lẻ là chạy vài nghìn bước với chuỗi `dt` khác nhau, kiểm tra số hạt không vượt dung lượng, mọi số còn hữu hạn và mọi hạt tự hết đời khi không có phát mới. Tuy nhiên, chỉ so sánh kết quả chia `dt` ở mô hình gia tốc không đổi trước lúc hạt chết; với va chạm, lực biến thiên hoặc khác thứ tự sự kiện, cần tiêu chí sai số riêng chứ không đòi mọi kết quả giống hệt từng bit.

### 9.1. Ma trận thử thủ công

| Ca | Thao tác | Kết quả mong đợi |
|---|---|---|
| Cơ bản | Chờ bóng chạm hai đệm | Mỗi lần đổi hướng có một xác nhận; không phát liên tục khi còn ở gần đệm |
| Hết ngân sách | Gọi nhiều sự kiện khác ID trong một tick thử nghiệm | `activeCount <= capacity`; `dropped` tăng; số xác nhận vẫn đúng |
| Giao lại | Gọi cùng một ID hai lần trong cửa sổ nhớ | Lần hai không thay marker, số xác nhận hay số hạt |
| Dừng | Pause giữa một chùm | Tuổi và vị trí hiệu ứng không tăng; resume tiếp tục từ đó |
| Tab nền | Ẩn tab vài giây rồi quay lại | Không phát bù lịch sử và không nối vệt cũ qua đoạn gián đoạn |
| Giảm chuyển động | Bật khi hạt còn sống | Hạt/vệt bị xóa; xác nhận sau đó vẫn có vòng tĩnh và chữ |
| Không chuyển động | Cho tốc độ bằng 0 trong bản thử | Không thêm đám điểm trùng; điểm cũ vẫn hết tuổi |
| Teleport | Gọi `trail.sample(x, y, t, true)` | Vệt bắt đầu đoạn mới dù khoảng nhảy nhỏ |
| Chạy lâu | Duy trì nhiều phút rồi ghi số liệu | Dung lượng pool/vệt không tăng; cửa sổ ID không vượt 128 |

Nếu hình không xuất hiện nhưng kiểm thử lõi qua, kiểm tra đường dẫn `effects.js`, lỗi console, context Canvas và thứ tự vẽ. Nếu hạt xuất hiện sai điểm, kiểm tra không gian tọa độ trước khi chỉnh vận tốc. Nếu hiệu ứng bị lặp, ghi log ID và số lần nhận ở tầng sự kiện thay vì chỉ nhìn màn hình.

## 10. Khả năng tiếp cận và quyền kiểm soát của người chơi

Hiệu ứng tốt không bắt mọi người chịu cùng một mức chuyển động. Ưu tiên phát hiện cài đặt giảm chuyển động của hệ điều hành, đồng thời có công tắc trong game. Media feature `prefers-reduced-motion` báo người dùng muốn giảm chuyển động không thiết yếu; với Canvas, code JavaScript vẫn phải chủ động đổi cách vẽ, CSS không tự dừng các hạt bạn đã cập nhật. [MDN: prefers-reduced-motion](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media/prefers-reduced-motion).

Trong ví dụ, chuyển động bóng vẫn là nội dung cốt lõi của bài thử; công tắc giảm phần hạt, vệt và độ nở vòng, còn nút pause dừng tất cả. Không tuyên bố bản mẫu thay thế đầy đủ các chế độ hỗ trợ tiếp cận cho mọi game.

Các nguyên tắc thực hành:

- Không dùng màu làm kênh duy nhất để phân biệt tương tác được chấp nhận với bị từ chối; bổ sung hình dạng, nhãn hoặc biểu tượng phù hợp.
- Không dùng rung camera hoặc chớp sáng toàn màn hình làm điều kiện duy nhất để hiểu kết quả.
- Khi giảm hiệu ứng, giữ thông tin luật chơi cần thiết. “Không có hạt” phải là một cấu hình hợp lệ, không phải trạng thái hỏng.
- Cho phép tắt rung, giảm cường độ và dừng hiệu ứng trang trí. Nếu thêm phản hồi rung tay cầm hay âm thanh, cần tùy chọn riêng và không mặc định phần cứng luôn tồn tại.
- Đừng cập nhật vùng thông báo cho trình đọc màn hình ở mỗi frame. Dữ liệu đang thay đổi liên tục cần chiến lược công bố theo sự kiện và theo mục đích sử dụng.
- Không gọi một tổ hợp hiệu ứng là an toàn cho mọi người chỉ vì đã giảm số hạt. Cần đánh giá trực tiếp phong cách, độ tương phản, tần suất biến đổi và phản hồi từ người dùng.

## Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân dễ gặp | Cách kiểm tra và sửa |
|---|---|---|
| Máy tần số quét cao có nhiều hạt hơn | Phát trong vòng vẽ | Đếm số sự kiện với ID; chuyển phát sang lúc tiếp nhận sự kiện |
| Burst nổ nhiều lần tại một tiếp xúc | Callback tiếp xúc lặp hoặc ID mới mỗi tick | Tách begin-contact khỏi stay-contact; chỉ tạo ID cho tương tác mới |
| Hạt bay theo bóng dù đã rời điểm phát | Dùng local transform của bóng | Lưu vị trí world hoặc chuyển hệ tọa độ đúng một lần |
| Hạt hiện ở vị trí hiện tại thay vì điểm chạm | Giữ tham chiếu tới vị trí entity | Sao chụp tọa độ trong payload bất biến |
| Hạt sống lại với hình dạng lạ | Slot chưa reset đầy đủ | Đặt lại toàn bộ dữ liệu khi cấp slot; thử tái sử dụng liên tục |
| Vệt thành đường dài khi hồi sinh | Không có ngắt đoạn | Truyền cờ teleport/respawn và clear lịch sử |
| Vệt không biến mất khi vật đứng yên | Chỉ expire khi có điểm mới | Gọi cập nhật tuổi mọi tick, kể cả khi khoảng cách bằng 0 |
| Vệt có mật độ thất thường | Làm tròn từng bước, mất phần dư | Giữ `carry`, nội suy vị trí và thời gian |
| UI mờ hoặc cộng sáng ngoài ý muốn | Alpha/blend mode rò từ nhóm hạt | Cô lập trạng thái render bằng save/restore |
| Hình kéo bóng mờ mãi sau pause | Dùng framebuffer như lịch sử không có vòng đời | Vẽ lại nền và lưu dữ liệu vệt tường minh |
| Tụt frame dù pool nhỏ | Sprite lớn/overdraw hoặc chi phí khác | Đo CPU/GPU, thử tắt riêng từng lớp, giảm vùng phủ |
| Sau tab nền xuất hiện một đợt hiệu ứng lớn | Bù mọi thời gian bị ẩn | Chọn chính sách visibility và giới hạn công việc mỗi frame |
| Tắt hiệu ứng làm đổi luật chơi | RNG, timer hoặc callback dùng chung sai tầng | Tách dữ liệu trình bày; so sánh diễn biến game khi hiệu ứng bật/tắt |

Khi tối ưu, thay một biến mỗi lần. Ghi trước và sau: số sự kiện, hạt active/peak, số bị bỏ, số điểm vệt, thời gian cập nhật và thời gian vẽ. Dùng một kịch bản lặp lại với seed cố định để so sánh. FPS trung bình một mình có thể giấu vài frame rất chậm; xem thêm phân bố frame time và các đỉnh trong cảnh nhiều sự kiện.

## Bài thực hành

### Bài 1. Lập ngân sách cho hai loại phát

Một emitter trang trí phát 90 hạt/giây, tuổi trung bình 0,3 giây, tối đa 0,5 giây. Ngoài ra có burst 12 hạt, mỗi hạt burst cũng sống tối đa 0,5 giây, nhiều nhất 3 burst trong bất kỳ khoảng 0,5 giây nào. Không có emitter khác.

**Đầu ra:** bảng tính ngân sách trung bình/đỉnh, quy ước ở ranh giới tuổi và một chính sách khi vượt 64 slot.

1. Ước lượng số hạt trang trí trung bình cùng sống.
2. Dùng tuổi tối đa để tìm một giới hạn bảo thủ cho tổng số cùng sống khi tốc độ phát được phân bố đều; nêu cách xử lý hạt đúng ranh giới thời gian.
3. Nếu pool chỉ có 64 slot, nên thay đổi thành phần nào trước khi để thông tin xác nhận bị mất?

<details>
<summary>Đáp án gợi ý bài 1</summary>

1. Trung bình khoảng `90 × 0,3 = 27` hạt trang trí.
2. Với phát đều và quy ước nửa mở cho thời gian sống, phần trang trí tối đa khoảng `ceil(90 × 0,5) = 45`; ba burst có 36 hạt, tổng khoảng 81. Nếu lịch phát hoặc thứ tự expire/spawn có thể giữ đồng thời mẫu ở cả hai đầu mốc, cần thêm slot dự phòng và kiểm tra thứ tự xử lý. Đây là phép tính lập ngân sách theo giả định đã nêu, không thay cho đo đỉnh thực tế.
3. 64 nhỏ hơn 81. Có thể giảm rate/tuổi của lớp trang trí, dành ngân sách riêng cho burst quan trọng và bỏ bớt hạt mới khi đầy. Vẫn giữ vòng hoặc nhãn xác nhận độc lập. Không giảm số lần xác nhận hợp lệ để làm bộ đếm hạt đẹp hơn.

</details>

### Bài 2. Cửa sổ chống trùng

Bộ phản hồi giữ 128 ID gần nhất. Bạn phát 129 sự kiện khác ID, rồi giao lại sự kiện đầu tiên. Dự đoán kết quả với cài đặt trong bài. Nếu yêu cầu sản phẩm không cho phép phản hồi lại sự kiện đó, cần thay hợp đồng ở đâu? **Đầu ra:** bảng truy vết số ID được nhớ, số lần nhận và kết quả ở lần giao lại, kèm đề xuất hợp đồng hữu hạn mới.

<details>
<summary>Đáp án gợi ý bài 2</summary>

ID đầu đã bị loại nên sự kiện được nhận như mới. Không thể suy ra bảo đảm chống trùng vô hạn từ bộ nhớ hữu hạn này. Cần thiết kế phạm vi phiên, số thứ tự hoặc mốc xác nhận, thời hạn giao lại và xử lý replay ở tầng sự kiện có hiểu ngữ nghĩa; bộ hiệu ứng chỉ giữ cửa sổ phù hợp hợp đồng ấy. Không nhất thiết giữ mọi ID suốt đời ứng dụng.

| Mốc | Số ID đang nhớ | Tổng lần nhận | ID đầu còn trong cửa sổ? |
|---|---|---|---|
| Sau 128 ID khác nhau | 128 | 128 | Có |
| Sau ID thứ 129 | 128 | 129 | Không |
| Giao lại ID đầu | 128 | 130 | Có, vừa được thêm lại |

Một hợp đồng hữu hạn có thể là: mỗi phiên có số thứ tự tăng dần, tầng giao nhận bảo đảm giao theo thứ tự, và bộ nhận chỉ chấp nhận số lớn hơn `lastAccepted`. Chỉ cần nhớ phiên và một mốc, nhưng sự kiện đến muộn có số nhỏ hơn mốc cũng bị từ chối dù chưa từng nhận. Vì thế chỉ dùng chính sách này khi sản phẩm chấp nhận giả định giao đúng thứ tự; nếu cần giao lệch thứ tự, phải thiết kế cửa sổ và mốc xác nhận tương ứng ở tầng sự kiện.

</details>

### Bài 3. Sửa một vệt sai

Một lập trình viên thêm đúng một điểm ở mỗi lần render, chỉ xóa điểm cũ trong nhánh “vật đã di chuyển”, và giữ toàn bộ mảng vệt khi nhân vật hồi về điểm xuất phát.

**Đầu ra:** bảng ba lỗi, phác thảo dữ liệu/cập nhật và ít nhất ba ca kiểm thử có kết quả mong đợi.

1. Nêu ba hiện tượng người chơi có thể thấy.
2. Thiết kế dữ liệu và điều kiện cập nhật để sửa từng hiện tượng.
3. Viết các ca kiểm thử không cần nhìn hình.

<details>
<summary>Đáp án gợi ý bài 3</summary>

Ba hiện tượng là mật độ vệt đổi theo tần số vẽ, đuôi vệt không hết khi vật đứng yên và đường nối dài sau hồi vị trí. Dùng điểm có tọa độ/thời gian trong bộ đệm hữu hạn; lấy mẫu từ cập nhật mô phỏng và/hoặc theo khoảng cách với phần dư; expire ở mọi tick; reset bằng cờ teleport tường minh. Kiểm thử đường thẳng qua các cách chia đoạn khác nhau, đứng yên lâu hơn `life`, dung lượng tối đa và teleport ngắn lẫn dài. Với đường gấp khúc, phải giữ cùng dữ liệu góc nếu muốn so sánh hai cách chia mẫu một cách công bằng.

</details>

### Bài 4. Chứng minh hiệu ứng không điều khiển luật

Thiết kế một phép thử A/B chạy cùng input mô phỏng và cùng seed luật chơi: A bật đầy đủ hiệu ứng, B đặt ngân sách hạt bằng không ở tầng adapter hoặc bỏ việc phát hạt, tắt vệt và bật giảm chuyển động. Không đổi constructor pool thành dung lượng 0 vì bản mẫu chủ ý không nhận cấu hình đó.

Nêu các dữ liệu phải giống nhau, các dữ liệu được khác và một lỗi dùng chung RNG mà phép thử có thể phát hiện. **Đầu ra:** đặc tả phép thử A/B gồm đầu vào cố định, nhóm trường so sánh ở mỗi tick, tiêu chí đạt và ví dụ phân kỳ do RNG.

<details>
<summary>Đáp án gợi ý bài 4</summary>

Vị trí, vận tốc, số tương tác hợp lệ, điểm và kết quả vòng chơi phải giống nhau theo cùng tiêu chí so sánh của mô phỏng. Hạt, điểm vệt, số hạt bị bỏ và chi phí render được khác. Nếu bước chọn phần thưởng dùng tiếp cùng luồng RNG mà hiệu ứng đã lấy số ngẫu nhiên, việc tắt hạt có thể làm phần thưởng khác; phải tách luồng RNG hoặc tách hoàn toàn nguồn quyết định trình bày khỏi luật chơi. Kiểm tra trạng thái luật sau mỗi tick giúp tìm tick đầu tiên phân kỳ.

</details>

## Câu hỏi tự kiểm tra

1. Hạt đã rời điểm phát khác điểm vệt ở dữ liệu chuyển động như thế nào?
2. Vì sao cùng một trạng thái mô phỏng được vẽ hai lần không nên sinh thêm burst?
3. Tại sao dùng cùng seed hiệu ứng chưa đủ để khẳng định toàn bộ game xác định?
4. Giảm thời gian sống và giảm kích thước sprite tác động tới hai loại chi phí nào khác nhau?
5. Khi một điểm mới không được tạo vì vật đứng yên, thao tác nào vẫn phải chạy cho vệt? Khi pause thì lựa chọn đồng hồ của demo khác gì?
6. Vì sao chế độ giảm chuyển động không nên chỉ xóa toàn bộ tín hiệu xác nhận?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. **Hạt có trạng thái chuyển động riêng:** vị trí tiếp tục đổi theo vận tốc/gia tốc và tuổi của nó. Điểm vệt giữ tọa độ lịch sử cùng timestamp, chỉ già rồi bị bỏ; kéo mọi điểm theo vật sẽ làm mất lịch sử đường đi.
2. **Vẽ là đọc trạng thái:** burst thuộc sự kiện được chấp nhận, không thuộc số lần hiển thị. Phát trong render nhân số hạt theo tần số quét hoặc số lần vẽ lại, làm cùng một tương tác có biểu hiện khác nhau.
3. **Seed chỉ ràng buộc một chuỗi lấy số:** thứ tự yêu cầu, ngân sách slot và các nguồn ngẫu nhiên khác còn ảnh hưởng dữ liệu. Vật lý, mạng và thứ tự cập nhật cũng có hợp đồng riêng; không thể suy tính xác định toàn game từ pool hạt.
4. **Tuổi ảnh hưởng số cùng sống, diện tích ảnh hưởng lượng vẽ phủ:** giảm tuổi thường giảm số slot active trong tải ổn định; giảm kích thước giảm vùng điểm ảnh phải ghép, hữu ích khi overdraw cao. Cả hai còn cần đo vì chi phí CPU/GPU thực tế không suy ra chỉ bằng số lượng.
5. **Expire vẫn chạy khi mô phỏng chạy:** không di chuyển không có nghĩa thời gian ngừng trôi, nên đuôi cũ phải hết tuổi. Pause của demo dừng đồng hồ mô phỏng, vì vậy tuổi không đổi trong lúc dừng; đây là chính sách khác với đứng yên khi đồng hồ vẫn chạy.
6. **Thông tin và trang trí là hai lớp:** người chơi vẫn cần biết tương tác đã được nhận. Vòng tĩnh, nhãn hoặc bộ đếm giữ ý nghĩa mà không đòi nhiều chuyển động; xóa mọi kênh khiến chế độ giảm hiệu ứng khó chơi hoặc không đọc được kết quả.

</details>

## Checklist nghiệm thu

- [ ] Tôi mô tả được thông tin mà từng lớp hạt, vệt và vòng xác nhận mang lại.
- [ ] Chỉ sự kiện đã được tầng luật chấp nhận mới tạo phản hồi xác nhận.
- [ ] Vẽ lại một frame không phát thêm hạt hoặc sửa trạng thái luật chơi.
- [ ] Sự kiện chứa tọa độ chụp tại thời điểm tương tác và ID có phạm vi rõ ràng.
- [ ] Hạt, vệt và đối tượng dùng cùng hệ tọa độ hoặc có chuyển đổi tường minh.
- [ ] Tuổi và vận tốc dùng giây nhất quán, không dùng số frame ngầm định.
- [ ] Pool, số điểm vệt, yêu cầu burst và số bước bù đều có giới hạn.
- [ ] Hết ngân sách chỉ giảm đồ trang trí, không làm sai kết quả tương tác.
- [ ] Vệt già đi khi đứng yên và ngắt khi teleport/thay cảnh.
- [ ] Khi tái dùng slot, mọi trường cần thiết được reset.
- [ ] Pause, tab nền và giảm chuyển động có chính sách riêng đã thử.
- [ ] Chữ và tín hiệu hình dạng giữ được ý nghĩa khi tắt hạt hoặc không phân biệt màu.
- [ ] Tôi đã thử nhiều mức tải và đo trên nền tảng mục tiêu, không suy hiệu năng từ số hạt đơn thuần.
- [ ] Tôi phân biệt kiểm thử logic với kiểm tra hình ảnh, thiết bị và hiệu năng thật.

## Tổng kết

Hạt là những phần tử có vòng đời; vệt là lịch sử được lấy mẫu; phản hồi tương tác là ánh xạ từ kết quả đã xác nhận sang tín hiệu dễ đọc. Kết hợp ba thứ bằng một luồng sự kiện một chiều, thời gian nhất quán và ngân sách hữu hạn. Khi cần giảm chất lượng, giảm phần trang trí trước, giữ ý nghĩa sau cùng. Một hiệu ứng đúng không chỉ trông hấp dẫn ở một frame mà còn hoạt động hợp lý khi lặp, khi dừng, khi hết chỗ và khi người chơi không muốn nhiều chuyển động.

Các con số tuổi, tốc độ, dung lượng và khoảng cách trong bài là cấu hình minh họa có chủ đích, không phải ngưỡng chất lượng hoặc hiệu năng chung cho mọi trò chơi.

## Tài liệu tham khảo

Tài liệu gốc để đọc sâu và đối chiếu API:

1. [MDN: Window.requestAnimationFrame()](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame) — lịch callback và timestamp cho hoạt ảnh trình duyệt.
2. [MDN: CanvasRenderingContext2D.globalCompositeOperation](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/globalCompositeOperation) — các phép ghép hình trong Canvas.
3. [MDN: prefers-reduced-motion](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media/prefers-reduced-motion) — nhận biết lựa chọn giảm chuyển động của người dùng.
4. [Godot Engine: 2D particle systems](https://docs.godotengine.org/en/stable/tutorials/2d/particle_systems_2d.html) — khái niệm và các nhóm tham số hệ hạt tích hợp. Tài liệu `stable` có thể đổi phiên bản; khi áp dụng trong engine hãy chọn đúng bản tài liệu trùng với dự án.
