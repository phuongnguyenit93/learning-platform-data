# Thiết kế cảm giác điều khiển và độ đáp ứng

> Cảm giác điều khiển hình thành từ quan hệ có thể học được giữa ý định, chuyển động và phản hồi, không chỉ từ tốc độ của nhân vật. Nguyên tắc cốt lõi là phân biệt độ trễ ngoài ý muốn với độ ì do luật chuyển động chủ đích tạo ra, rồi kiểm tra từng lớp bằng dữ kiện của đúng bản dựng.

## Mục tiêu học tập

- Phân biệt độ trễ đầu vào, thời gian tăng tốc, độ mượt hiển thị và khả năng kiểm soát vị trí.
- Đặc tả chính sách nhận lệnh theo cạnh nhấn, trạng thái giữ và tình huống mất tiêu điểm.
- Chọn tham số tăng tốc, hãm, đổi hướng và cửa sổ hỗ trợ theo mục tiêu trải nghiệm cụ thể.
- Dựng nguyên mẫu có bước mô phỏng cố định, vết nhận lệnh và hai cấu hình để so sánh.
- Thiết kế phép chơi thử tách được lỗi thời gian xử lý khỏi lỗi luật hoặc phản hồi.

## 1. “Điều khiển tốt” phải tốt cho một hành động cụ thể

Một nhân vật có thể bắt đầu di chuyển ngay nhưng vẫn khó điều khiển vì dừng quá xa vị trí mong muốn. Ngược lại, một phương tiện nặng có thể tăng tốc chậm mà vẫn dễ hiểu nếu phản hồi tức thời cho biết động cơ đã nhận lệnh và quãng hãm nhất quán. Vì vậy, câu “tăng độ đáp ứng” chưa đủ để giao việc.

Trước khi sửa mã, mô tả một vòng hành động ngắn:

1. Người chơi thấy đích và ước lượng khoảng cách.
2. Họ chọn hướng, thời điểm và cường độ thao tác.
3. Hệ thống diễn giải thành ý định được đặt tên, như `move_right` hoặc `jump_pressed`.
4. Luật kiểm tra trạng thái rồi thay đổi vận tốc, vị trí hoặc quyền hành động.
5. Hình ảnh, âm thanh và giao diện thể hiện điều đã xảy ra.
6. Người chơi điều chỉnh thao tác tiếp theo.

Với game đi cảnh, có thể chọn mục tiêu “dừng trong vùng rộng 40 đơn vị sau khi nhả hướng”. Với game lái xe, mục tiêu có thể là “nhận biết xe đang trượt và bù lái trước khi ra khỏi đường”. Không dùng cùng một bộ tham số rồi chỉ đổi tên nhân vật thành xe.

Một đặc tả nhỏ nên nói rõ hành vi mong muốn và giới hạn:

| Thành phần | Ví dụ cho nguyên mẫu đi cảnh |
| --- | --- |
| Hành động cần điều khiển | Chạy, nhả hướng để dừng, đổi hướng và nhảy |
| Thiết bị đích ban đầu | Bàn phím trên máy tính, chưa tuyên bố tương đương cảm ứng |
| Mục tiêu trải nghiệm | Dễ ước lượng điểm dừng, nhấn nhảy hơi sớm vẫn được ghi nhận trong cửa sổ đã chọn |
| Ràng buộc | Không nhảy hai lần trên không; mất tiêu điểm phải xóa trạng thái giữ |
| Bằng chứng chức năng | Vết thời gian và kiểm thử trạng thái |
| Bằng chứng trải nghiệm | Người thử thực hiện một nhiệm vụ vị trí mà không cần người hướng dẫn nhắc |

Các con số trong bài là **giả định thiết kế cho phòng thử**, không phải chuẩn bắt buộc cho mọi game, thiết bị hay nhóm người chơi.

## 2. Tách đường truyền độ trễ khỏi luật tạo độ ì

### 2.1. Đường đi từ thiết bị tới ảnh nhìn thấy

Độ trễ đầu-cuối có thể bao gồm thời gian thiết bị phát tín hiệu, hệ điều hành chuyển sự kiện, game nhận sự kiện, chờ lượt cập nhật, xử lý mô phỏng, dựng hình và màn hình hiển thị. Một dấu thời gian trong callback của game chỉ nhìn thấy một phần đường đi đó.

Có thể đặt các mốc trong ứng dụng:

- `received_at`: ứng dụng ghi nhận sự kiện.
- `accepted_at`: luật chấp nhận ý định trong một bước mô phỏng.
- `presented_at`: lớp trình bày chuẩn bị ảnh có thay đổi tương ứng.

Hiệu `accepted_at - received_at` giúp xem lệnh phải chờ bao lâu trong ứng dụng. Nó **không** đo thời gian từ khi ngón tay tác động lên nút đến khi điểm ảnh sáng. Tương tự, thời điểm gọi hàm vẽ không chứng minh màn hình đã hiển thị khung hình đó. Khi cần kết luận về độ trễ đầu-cuối, phải có cách đo phù hợp, chẳng hạn ghi hình đồng thời tín hiệu thao tác và phản hồi nhìn thấy với độ phân giải thời gian được nêu rõ.

Đừng đặt một bộ đếm “0 ms” trong callback rồi kết luận không có input lag. Bộ đếm có thể chưa bao gồm thời gian chờ mô phỏng và toàn bộ đường dựng hình.

```mermaid
flowchart LR
    A["Thiết bị phát đầu vào"] --> B["Ứng dụng nhận sự kiện"]
    B --> C["Chuẩn hóa ý định và lưu cạnh nhấn"]
    C --> D["Bước mô phỏng kiểm tra quyền hành động"]
    D --> E["Cập nhật trạng thái có thẩm quyền"]
    E --> F["Hình ảnh và âm thanh phản ánh kết quả"]
    F --> G["Người chơi quan sát và điều chỉnh"]
    G --> A
    B --> H["Ghi mốc received_at"]
    D --> I["Ghi mốc accepted_at"]
```

### 2.2. Bắt đầu phản ứng khác đạt tốc độ mong muốn

Nếu nhân vật nhận hướng phải trong tick kế tiếp và vận tốc tăng từ 0 lên 20 đơn vị/giây, hệ thống đã phản ứng. Việc mất thêm thời gian để đạt 240 đơn vị/giây có thể là tăng tốc chủ đích, không phải lệnh bị bỏ quên.

Cần hỏi riêng:

- **Khởi phát:** Sau khi nhận ý định, bước nào bắt đầu thay đổi trạng thái?
- **Tăng tốc:** Mất bao lâu để đạt tốc độ đích?
- **Hãm:** Nhả hướng rồi còn trượt bao xa?
- **Đổi hướng:** Có dừng vận tốc cũ trước khi đi ngược hay đổi ngay?
- **Trình bày:** Hình nhân vật, camera và hiệu ứng có làm thay đổi đó dễ nhận ra không?

Nếu đo ở collider thấy nhân vật đã đổi hướng nhưng sprite vẫn quay theo hoạt ảnh dài, sửa nhịp hoạt ảnh có thể đúng hơn tăng lực di chuyển. Nếu collider thật sự chờ hoạt ảnh kết thúc mới đổi hướng, đó là luật khóa hành động cần được xác định có chủ đích, không phải lỗi hình ảnh đơn thuần.

### 2.3. FPS cao không tự bảo đảm phản hồi sớm

Tần số dựng hình và tần số mô phỏng là hai đại lượng khác nhau. Một game có thể vẽ nhiều khung nhưng chỉ cập nhật nhân vật ở các tick cách nhau xa hơn. Hàng đợi đầu vào, xử lý sự kiện muộn hoặc nội suy hình ảnh cũng có thể làm phản hồi nhìn thấy chậm.

Tài liệu chính thức của Godot phân biệt xử lý mỗi khung với xử lý vật lý cố định. Khi dùng engine, cần theo đúng mô hình cập nhật của engine và loại đối tượng, thay vì tự cộng vị trí từ hai callback độc lập. Xem [Idle and Physics Processing](https://docs.godotengine.org/en/stable/tutorials/scripting/idle_and_physics_processing.html) để đối chiếu hai nhịp xử lý. Đây là căn cứ tổ chức thời gian; không phải lời khuyên tăng tick vô hạn.

## 3. Chuẩn hóa đầu vào trước khi chỉnh cảm giác

### 3.1. Trạng thái giữ và cạnh nhấn phục vụ hai mục đích

Di chuyển thường dùng trạng thái hướng đang giữ. Nhảy, xác nhận và đổi vật phẩm thường cần biết cạnh chuyển từ chưa nhấn sang nhấn. Nếu chỉ kiểm tra “nút đang được giữ” rồi gọi nhảy mỗi tick, nhân vật có thể tự nhảy lại khi vừa chạm đất. Nếu chỉ đọc hướng ở sự kiện `keydown` mà không lưu trạng thái, chuyển động có thể phụ thuộc tốc độ lặp phím của hệ điều hành.

Một lớp nhận đầu vào cần trả lời:

| Câu hỏi | Chính sách minh họa |
| --- | --- |
| Trái và phải cùng giữ | Triệt tiêu thành hướng 0 |
| Giữ nút nhảy | Chỉ cạnh nhấn đầu tiên tạo yêu cầu; sự kiện lặp không tạo yêu cầu mới |
| Nhả nút nhảy | Cho phép lần nhấn sau tạo cạnh mới |
| Mở menu hoặc đổi tiêu điểm | Xóa trạng thái giữ và yêu cầu nhảy chưa tiêu |
| Hai nguồn cùng gán một hành động | Chuẩn hóa ở lớp ý định, không để mỗi nguồn tự cộng lực |

Các chính sách khác vẫn có thể hợp lý, như ưu tiên hướng nhấn gần nhất. Điều quan trọng là viết rõ, kiểm thử cả hai thứ tự và giữ thống nhất giữa thiết bị.

Tài liệu [Godot: Input examples](https://docs.godotengine.org/en/stable/tutorials/inputs/input_examples.html) minh họa khác biệt giữa nhận sự kiện riêng lẻ và hỏi trạng thái đầu vào. Từ đó, phần luật vẫn phải quyết định lệnh có hợp lệ hay không; một `jump_pressed` không đồng nghĩa nhân vật chắc chắn được nhảy.

### 3.2. Cường độ analog không phải lúc nào cũng cần chuẩn hóa thành 1

Với bàn phím, hai trục được cộng trực tiếp có thể tạo vector chéo dài hơn vector ngang. Nếu mục tiêu là tốc độ tối đa bằng nhau theo mọi hướng, giới hạn độ dài vector là hợp lý. Nhưng với cần analog, chuẩn hóa mọi vector khác 0 thành vector đơn vị sẽ làm mất khả năng đi chậm bằng cách đẩy nhẹ.

Một cách đặc tả là:

1. Bỏ dao động nhỏ quanh tâm bằng dead zone được chọn cho thiết bị.
2. Ánh xạ phần còn lại thành cường độ có ý nghĩa.
3. Giữ cường độ khi tính tốc độ đích, chỉ giới hạn tối đa nếu cần.
4. Thử độ chính xác gần tâm, ở rìa và khi đổi hướng.

Không suy ra dead zone “đúng” chỉ từ vài lần thử một tay cầm. Cũng không âm thầm dùng cùng đường cong cho xoay camera, lái xe và di chuyển nhân vật.

### 3.3. Không biến đầu vào cũ thành hành động ngoài ý muốn

Lưu cạnh nhấn có thể tránh bỏ lỡ thao tác ngắn giữa hai tick. Tuy nhiên, yêu cầu phải có thời hạn và điều kiện xóa. Một lệnh nhảy được lưu trước khi mở menu không nên bất ngờ phát ra sau khi đóng menu, trừ khi thiết kế thực sự muốn điều đó.

Khi mất tiêu điểm, nên có chính sách dừng hoặc tạm dừng rõ ràng. Chỉ chờ `keyup` là không đủ vì ứng dụng có thể không nhận được sự kiện nhả phím khi người chơi chuyển cửa sổ. Nguyên mẫu ở phần sau xóa đầu vào và vận tốc khi mất tiêu điểm hoặc gặp khoảng ngắt dài; người chơi phải nhấn lại để tiếp tục chuyển động.

## 4. Chọn mô hình chuyển động và các cửa sổ hỗ trợ

### 4.1. Tăng tốc, hãm và đổi hướng cần tham số riêng khi mục đích khác nhau

Với trục ngang đơn giản, có thể đặt tốc độ đích `target = direction × maxSpeed` rồi tiến vận tốc hiện tại về đích theo một tốc độ thay đổi có giới hạn:

```text
maxChange = acceleration × dt
velocity = moveToward(velocity, target, maxChange)
position = position + velocity × dt
```

Đơn vị phải khớp: vị trí tính bằng đơn vị thế giới, vận tốc bằng đơn vị/giây, gia tốc bằng đơn vị/giây², `dt` bằng giây. Thiếu `dt` trong một phép cập nhật có thể làm hành vi thay đổi theo số lần gọi.

Có thể chọn:

- `accel`: tăng tốc khi bắt đầu hoặc giữ cùng hướng.
- `brake`: hãm khi không còn hướng.
- `turn`: thay đổi vận tốc khi người chơi yêu cầu hướng đối nghịch.

Dùng một tham số cho cả ba không sai về nguyên tắc, nhưng sẽ hạn chế khả năng tạo cảm giác “khởi động mềm, dừng chắc” hoặc “đổi hướng nhanh nhưng giữ tốc độ khi thả”. Tham số chỉ có nghĩa khi đi cùng tốc độ tối đa, kích thước nhân vật và khoảng cách màn chơi.

Trong mô hình hãm liên tục với gia tốc hãm không đổi, từ tốc độ `v` về 0:

- Thời gian dừng xấp xỉ `|v| / brake`.
- Quãng dừng xấp xỉ `v² / (2 × brake)`.

Đó là dự đoán từ mô hình lý tưởng để bắt đầu chọn tham số. Mô phỏng rời rạc và thứ tự cập nhật có thể cho kết quả hơi khác; va chạm còn thay đổi kết quả. Đo lại vết vị trí thực thay vì lấy công thức làm bằng chứng cuối.

### 4.2. Input buffer và coyote time giải quyết hai vấn đề khác nhau

**Input buffer** giữ một yêu cầu trong một cửa sổ ngắn để nó được tiêu khi hành động trở nên hợp lệ. Ví dụ người chơi nhấn nhảy ngay trước khi tiếp đất; lệnh được chấp nhận ở tick đầu tiên sau khi đã xác nhận đứng đất, nếu chưa hết hạn.

**Coyote time** cho phép nhảy trong một khoảng ngắn sau lần cuối nhân vật được xác nhận đứng đất. Nó giúp những thao tác sát mép phù hợp hơn với cách người chơi cảm nhận hình ảnh. Đây là chính sách nới điều kiện nhảy, không phải cách giảm thời gian truyền đầu vào.

Trong phòng thử ở phần sau, bộ đệm chỉ giữ **một yêu cầu nhảy mới nhất**. Nếu nhận một cạnh nhấn mới trước khi yêu cầu cũ được tiêu, mốc mới thay mốc cũ; đây không phải hàng đợi nhiều lần nhảy. Lớp bàn phím chịu trách nhiệm loại sự kiện lặp và chỉ gửi cạnh mới sau khi đã nhả.

Cả hai đều cần ràng buộc:

- Một cạnh nhấn chỉ được tiêu tối đa một lần.
- Khi đã nhảy, phải tiêu quyền nhảy khỏi mặt đất cũ để không thành nhảy đôi.
- Yêu cầu hết hạn phải bị xóa, không tích lũy qua nhiều lần tiếp đất.
- Menu, chơi lại và đổi cảnh phải xử lý lệnh đang chờ theo hợp đồng.
- Cửa sổ tính bằng thời gian phải dùng cùng một miền đồng hồ với mốc được so sánh.

Không cần thêm mọi hỗ trợ vào mọi game. Có thể bắt đầu không hỗ trợ rồi thử từng yếu tố trong một phép so sánh có kiểm soát. Với trò chơi mô phỏng, nhịp hoặc cạnh tranh, cửa sổ hỗ trợ cũng là một phần luật phải được cân nhắc và truyền đạt phù hợp.

### 4.3. Làm mượt có giá phải trả

Làm mượt đầu vào, vận tốc, hình nhân vật và camera là những lớp khác nhau. Khi xếp nhiều lớp lọc nối tiếp, người chơi có thể thấy phản hồi rất trễ dù từng lớp nhìn riêng đều “êm”. Hãy chọn nơi cần mượt thay vì áp dụng cùng một `lerp` khắp hệ thống.

Nội suy hình ảnh giữa hai trạng thái mô phỏng đã biết có thể giảm chuyển động bậc thang nhưng hiển thị một trạng thái lùi trong thời gian. Godot giải thích rõ đánh đổi này trong [Physics interpolation: Introduction](https://docs.godotengine.org/en/stable/tutorials/physics/interpolation/physics_interpolation_introduction.html). Vì vậy cần kiểm tra cả độ ổn định hình ảnh lẫn độ phản hồi nhìn thấy khi bật hoặc tắt, đặc biệt với nhân vật người chơi và camera.

Không dùng vị trí đã làm mượt để ghi đè ngược lại vị trí có thẩm quyền nếu phép kiểm tra luật đang dựa trên mô phỏng. Hình ảnh có thể được nội suy; điều kiện chạm đất và quyền nhảy phải có nguồn xác nhận rõ.

## 5. Ví dụ hoàn chỉnh: phòng thử chạy và nhảy “Hai bờ”

### 5.1. Mục đích, dữ kiện và giới hạn

Ta cần một phòng thử nhỏ để so sánh **hai cấu hình**, không phải một màn game đã cân bằng. Người chơi chạy qua lại trên hai mặt đất, nhảy qua khoảng trống và thử nhả hướng tại một vị trí họ tự chọn.

- Thế giới ngang từ 0 tới 700 đơn vị; chân nhân vật ở độ cao `y = 0` khi đứng mặt đất.
- Hai mặt đất là các đoạn `0–260` và `360–700`; giữa chúng là khoảng trống.
- Mô phỏng dùng bước 0,01 giây. Đó là lựa chọn cho phòng thử này, không phải khuyến cáo bắt buộc 100 tick/giây cho sản phẩm.
- Trái/phải hoặc A/D điều khiển hướng; Space tạo cạnh nhảy; thả Space rồi nhấn lại mới tạo cạnh tiếp theo.
- Trái và phải cùng giữ cho hướng 0.
- Một yêu cầu nhảy giữ tối đa 0,12 giây. Quyền nhảy sau mép giữ tối đa 0,08 giây kể từ lần xác nhận đứng đất gần nhất.
- Chạm đất được xác nhận ở cuối bước; yêu cầu chờ được tiêu ở bước sau, nếu còn hạn. Không giả vờ nó đã được tiêu trước thời điểm chạm đất.
- Rơi thấp hơn −160 đơn vị thì đặt lại nhân vật và đầu vào, không tạo lệnh nhảy tự động.

| Cấu hình | Tốc độ tối đa | Tăng tốc | Hãm | Đổi hướng | Mục đích so sánh |
| --- | ---: | ---: | ---: | ---: | --- |
| Gọn | 240 | 2.400 | 3.200 | 4.000 | Nhanh đạt tốc độ và dễ dừng gần vị trí mong muốn |
| Có đà | 240 | 800 | 600 | 1.000 | Giữ cùng tốc độ tối đa nhưng thay thời gian đạt tốc độ và quãng hãm |

Đơn vị gia tốc trong bảng là đơn vị/giây². Với cấu hình Gọn, thời gian tăng từ 0 tới 240 theo mô hình liên tục là 0,1 giây; cấu hình Có đà là 0,3 giây. Quãng hãm lý tưởng từ tốc độ tối đa lần lượt khoảng 9 và 48 đơn vị. Hai cấu hình **không** khác nhau ở thời hạn input buffer hay coyote time, để tránh trộn nhiều nguyên nhân trong phép so sánh này.

Mẫu va chạm bên dưới chỉ xét chân ở mặt phẳng ngang và điểm tâm theo trục X khi đáp đất. Không có tường, dốc, trần, nền di động hay quét va chạm liên tục. Nó đủ cho phòng thử đã nêu nhưng không phải bộ điều khiển va chạm dùng ngay cho mọi màn chơi. Với game thật, thay phần dò tiếp xúc bằng cơ chế collider của engine và giữ lại hợp đồng nhận lệnh.

### 5.2. Mã HTML tự chứa

Lưu toàn bộ khối thành `hai-bo.html` rồi mở bằng trình duyệt trên máy tính. Bấm vào vùng thử để lấy tiêu điểm trước khi dùng bàn phím. Có nút đổi cấu hình và đặt lại; đổi cấu hình luôn đặt lại để hai lượt bắt đầu cùng trạng thái. Mã không cần mạng, thư viện hay ảnh ngoài.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Hai bờ: phòng thử điều khiển</title>
<style>
  body { font: 16px/1.5 system-ui,sans-serif; max-width: 760px;
         margin: 20px auto; padding: 0 12px; }
  canvas { display: block; width: 100%; border: 2px solid #182a39;
           background: #eef5fa; }
  canvas:focus { outline: 3px solid #b95100; outline-offset: 3px; }
  button { font: inherit; padding: 8px 12px; margin: 5px 8px 5px 0; }
  pre { white-space: pre-wrap; background: #f4f4f4; padding: 10px; }
</style>
<h1>Hai bờ</h1>
<p>Chọn vùng thử. Trái/phải hoặc A/D để chạy; Space để nhảy.
   Rơi xuống hố sẽ đặt lại. Không có mục tiêu thắng trong phòng thử này.</p>
<button id="profile" type="button">Đổi cấu hình</button>
<button id="reset" type="button">Đặt lại</button>
<canvas id="view" width="700" height="280" tabindex="0"
        aria-label="Phòng thử điều khiển bằng bàn phím"></canvas>
<pre id="readout" aria-live="off"></pre>
<p id="notice" role="status">Sẵn sàng. Bấm vùng thử để nhận điều khiển.</p>
<script>
"use strict";
const DT = 0.01;
const PROFILES = [
  { name: "Gọn", max: 240, accel: 2400, brake: 3200, turn: 4000 },
  { name: "Có đà", max: 240, accel: 800, brake: 600, turn: 1000 }
];
const SUPPORT = [[0, 260], [360, 700]];
const BUFFER = 0.12;
const COYOTE = 0.08;
const EPS = 1e-9;
const approach = (v, target, change) =>
  v < target ? Math.min(target, v + change) : Math.max(target, v - change);
const supported = x => SUPPORT.some(([a, b]) => x >= a && x <= b);

class Controller {
  constructor(profile = PROFILES[0], now = 0) {
    this.profile = profile;
    this.reset(now);
  }
  reset(now) {
    this.t = now;
    this.x = 70; this.y = 0; this.vx = 0; this.vy = 0;
    this.grounded = true;
    this.lastGround = now;
    this.jumpAt = -Infinity;
    this.left = false; this.right = false;
    this.queue = [];
    this.lastJump = null;
    this.resets = 0;
  }
  clearInput() {
    this.left = false; this.right = false;
    this.jumpAt = -Infinity;
    this.queue = [];
  }
  receive(action, pressed, at) {
    if (!["left", "right", "jump"].includes(action) ||
        typeof pressed !== "boolean" || !Number.isFinite(at) || at < this.t) {
      throw new Error("Invalid input event");
    }
    this.queue.push({ action, pressed, at });
    this.queue.sort((a, b) => a.at - b.at);
  }
  tick(end) {
    if (!Number.isFinite(end) || Math.abs(end - this.t - DT) > 1e-6) {
      throw new Error("Use one fixed step");
    }
    const before = this.t;
    while (this.queue.length && this.queue[0].at <= end + EPS) {
      const e = this.queue.shift();
      if (e.action === "jump") {
        if (e.pressed) this.jumpAt = e.at;
      } else this[e.action] = e.pressed;
    }
    if (this.grounded) this.lastGround = before;
    const direction = Number(this.right) - Number(this.left);
    const target = direction * this.profile.max;
    const reversing = direction !== 0 && this.vx * direction < 0;
    const rate = direction === 0 ? this.profile.brake :
      reversing ? this.profile.turn : this.profile.accel;
    this.vx = approach(this.vx, target, rate * DT);
    const pending = end - this.jumpAt <= BUFFER + EPS;
    const allowed = this.grounded || end - this.lastGround <= COYOTE + EPS;
    if (pending && allowed) {
      this.vy = 400;
      this.grounded = false;
      this.lastGround = -Infinity;
      this.lastJump = { received: this.jumpAt, accepted: end,
                        waited: end - this.jumpAt };
      this.jumpAt = -Infinity;
    } else if (!pending) this.jumpAt = -Infinity;
    const oldY = this.y;
    this.x += this.vx * DT;
    if (this.x < 0 || this.x > 700) {
      this.x = Math.max(0, Math.min(700, this.x));
      this.vx = 0;
    }
    this.vy -= 1100 * DT;
    this.y += this.vy * DT;
    this.grounded = false;
    if (oldY >= 0 && this.y <= 0 && this.vy < 0 && supported(this.x)) {
      this.y = 0; this.vy = 0;
      this.grounded = true;
      this.lastGround = end;
    }
    this.t = end;
    if (this.y < -160) {
      const count = this.resets + 1;
      this.reset(end);
      this.resets = count;
    }
  }
}

globalThis.HaiBo = { Controller, PROFILES, DT, BUFFER, COYOTE };
if (typeof document !== "undefined") {
  const canvas = document.getElementById("view");
  const ctx = canvas.getContext("2d");
  const readout = document.getElementById("readout");
  const notice = document.getElementById("notice");
  const keys = new Set();
  let profileIndex = 0;
  let world = new Controller(PROFILES[0], performance.now() / 1000);
  let previous = world.t;
  let accumulator = 0;
  let focused = false;
  const actions = { ArrowLeft: "left", KeyA: "left",
                    ArrowRight: "right", KeyD: "right", Space: "jump" };
  const actionHeld = action => [...keys].some(k => actions[k] === action);
  function releaseAll(message) {
    keys.clear(); world.clearInput(); world.vx = 0; world.vy = 0;
    notice.textContent = message;
  }
  function restart() {
    keys.clear();
    const now = performance.now() / 1000;
    world = new Controller(PROFILES[profileIndex], now);
    previous = now; accumulator = 0;
    notice.textContent = "Đã đặt lại với cấu hình " + world.profile.name;
    canvas.focus();
  }
  canvas.addEventListener("pointerdown", () => canvas.focus());
  canvas.addEventListener("focus", () => { focused = true; });
  canvas.addEventListener("blur", () => {
    focused = false;
    releaseAll("Mất tiêu điểm: xóa đầu vào. Chọn vùng thử và nhấn lại.");
  });
  canvas.addEventListener("keydown", e => {
    const action = actions[e.code];
    if (!action) return;
    e.preventDefault();
    if (e.repeat || keys.has(e.code)) return;
    const wasHeld = actionHeld(action);
    keys.add(e.code);
    if (!wasHeld) world.receive(action, true, performance.now() / 1000);
  });
  canvas.addEventListener("keyup", e => {
    const action = actions[e.code];
    if (!action) return;
    e.preventDefault(); keys.delete(e.code);
    if (!actionHeld(action)) world.receive(action, false, performance.now() / 1000);
  });
  document.getElementById("reset").addEventListener("click", restart);
  document.getElementById("profile").addEventListener("click", () => {
    profileIndex = 1 - profileIndex; restart();
  });
  function draw() {
    ctx.clearRect(0, 0, 700, 280);
    ctx.fillStyle = "#496d46";
    for (const [a, b] of SUPPORT) ctx.fillRect(a, 220, b - a, 60);
    ctx.fillStyle = "#123e60";
    ctx.fillRect(world.x - 10, 220 - world.y - 28, 20, 28);
    ctx.fillStyle = "#182a39";
    ctx.font = "16px system-ui";
    ctx.fillText("Khoảng trống 260–360", 260, 255);
    const log = world.lastJump;
    const wait = log ? (log.waited * 1000).toFixed(2) + " ms" : "chưa có";
    readout.textContent = `Cấu hình: ${world.profile.name}\n` +
      `x=${world.x.toFixed(2)}  y=${world.y.toFixed(2)}  ` +
      `vx=${world.vx.toFixed(2)}  trên đất=${world.grounded}\n` +
      `Chờ từ sự kiện tới lần chấp nhận nhảy gần nhất: ${wait}\n` +
      "Đây là thời gian trong ứng dụng, không phải độ trễ đầu-cuối.";
  }
  function frame(ms) {
    const now = ms / 1000;
    const elapsed = now - previous;
    previous = now;
    if (!focused || elapsed < 0 || elapsed > 0.15) {
      if (elapsed > 0.15) {
        releaseAll("Khoảng ngắt dài: xóa đầu vào, không mô phỏng bù toàn bộ.");
      }
      world.t = now; accumulator = 0;
      if (world.grounded) world.lastGround = now;
    } else {
      accumulator += elapsed;
      while (accumulator + EPS >= DT) {
        const resets = world.resets;
        world.tick(world.t + DT);
        accumulator = Math.max(0, accumulator - DT);
        if (world.resets !== resets) keys.clear();
      }
    }
    draw(); requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
}
</script>
</html>
```

### 5.3. Cách đọc cấu trúc và các lựa chọn thiết kế

**Tách nhận sự kiện khỏi cập nhật chuyển động.** Lớp trình duyệt gắn dấu thời gian khi nhận lệnh; `Controller` chỉ tiêu sự kiện khi tới bước phù hợp. Một cạnh nhấn không phụ thuộc số khung được vẽ, và sự kiện lặp bàn phím không tạo nhiều cạnh. Hàng đợi được sắp theo mốc nhận; nếu hai sự kiện cùng mốc thì thứ tự đã nhận được giữ trong môi trường JavaScript này.

**Cùng mô hình luật, khác bộ tham số.** Hai cấu hình giữ nguyên tốc độ tối đa, trọng lực, vận tốc nhảy và cửa sổ hỗ trợ. Như vậy một khác biệt về quãng dừng có thể được đối chiếu với hãm và đà ngang, thay vì bị trộn với độ cao nhảy. Đây vẫn chưa phải phép thử người dùng có đối chứng đầy đủ; nó chỉ làm đối tượng so sánh rõ hơn.

**Tiêu yêu cầu và tiêu quyền nhảy là hai việc riêng.** Khi nhảy thành công, `jumpAt` và `lastGround` đều được đặt về không còn hiệu lực. Cạnh nhấn cũ không phát lại, và coyote time của mặt đất cũ không cho nhảy thêm lần nữa. Khi tiếp đất, quyền từ mặt đất mới được xác nhận lại.

**Lớp trình bày không sửa kết quả.** `draw()` đọc trạng thái và vẽ trực tiếp; không cấp quyền nhảy khi hoạt ảnh hoàn tất. Nguyên mẫu không nội suy vị trí giữa tick. Vì vậy có thể xuất hiện bậc thang nhỏ tùy nhịp dựng hình; đừng coi đó là bằng chứng bộ nhận lệnh đã bỏ lỡ thao tác. Thêm nội suy cần được thử như một thay đổi riêng với đánh đổi đã nêu.

**Xử lý khoảng ngắt có chủ đích.** Nếu khoảng cách giữa hai khung vượt 0,15 giây, mẫu xóa đầu vào và dịch mốc mô phỏng tới hiện tại thay vì chạy hàng trăm bước bù. Quy ước này tránh chuyển động bất ngờ khi quay lại tab; đồng thời nó làm thời gian mô phỏng không còn liên tục qua khoảng ngắt. Không dùng phòng thử này làm hệ thống replay chuẩn cho các khoảng ngắt, và không báo số liệu trước/sau khoảng ngắt như một phép đo liên tục.

Khi mất tiêu điểm, nhân vật có thể đang trên không: mẫu xóa vận tốc, giữ vị trí rồi tiếp tục chịu trọng lực khi trở lại. Đó là chính sách đơn giản cho phòng thử, không phải cách “pause” bảo toàn động lượng. Nếu sản phẩm cần tạm dừng rồi giữ nguyên chuyển động, hãy lưu và khôi phục trạng thái thay vì dùng quy tắc xóa vận tốc này.

### 5.4. Vết thử có thể kiểm chứng

Bắt đầu ở trạng thái mới với cấu hình Gọn. Giữ phải đủ lâu để đạt vận tốc 240 rồi nhả. Vết đo trong mô phỏng sẽ cho vận tốc giảm theo từng bước tới 0; vị trí vẫn tăng một đoạn sau lần nhả. Với cấu hình Có đà, quãng này dài hơn dù tốc độ tối đa bằng nhau.

Các ca sau cần kiểm tra độc lập, mỗi ca đặt lại trừ khi đã mô tả đầy đủ trạng thái đầu:

| Ca | Trạng thái hoặc thao tác | Điều cần kiểm chứng |
| --- | --- | --- |
| Khởi phát | Đứng đất, nhận hướng phải trước tick kế tiếp | Vận tốc bắt đầu dương ở tick tiêu sự kiện, không đợi chu kỳ lặp phím |
| Giữ hai phím | Giữ phải rồi thêm trái, sau đó chỉ nhả phải | Hướng là 0 khi giữ cả hai; sau khi nhả phải chuyển thành trái |
| Nhảy trên đất | Cạnh nhảy hợp lệ khi đứng đất | Đổi vận tốc dọc một lần và ghi đúng hai mốc của lệnh |
| Không nhảy đôi | Nhảy rồi tạo cạnh nhảy khác khi còn trên không và không còn quyền mặt đất | Không được nhảy tiếp từ quyền của lần đứng đất cũ |
| Coyote còn hạn | Đã rời mép, không còn grounded, lệnh tới trong cửa sổ | Có thể nhảy đúng một lần |
| Coyote hết hạn | Lệnh chỉ được xét sau khi hết cửa sổ | Không được dùng quyền mặt đất cũ |
| Buffer còn hạn | Nhấn khi sắp đáp; tick sau đáp còn trong thời hạn | Lệnh được tiêu tại tick đó, không tiêu thêm lần nữa |
| Buffer hết hạn | Tiếp đất sau khi yêu cầu hết hạn | Không tự nhảy khi vừa đứng đất |
| Mất tiêu điểm | Giữ hướng, chuyển tiêu điểm ra ngoài rồi quay lại | Không tự chạy vì thiếu `keyup`; phải nhấn lại |
| Khoảng ngắt dài | Khung bị ngắt vượt ngưỡng của mẫu | Xóa đầu vào, không dịch nhân vật xuyên cả đoạn thời gian bị bỏ |

Kết quả của bảng là tiêu chí dự kiến cho việc kiểm thử. Nó không thay thế việc chạy mã và quan sát trên trình duyệt, bàn phím, mức tải và màn hình đích. Vết `waited` của nhảy có thể lớn vì **buffer đang cố ý chờ tiếp đất**; không được cộng mọi trường hợp đó vào một thống kê rồi gọi tất cả là lỗi xử lý đầu vào.

## 6. Thử cảm giác bằng nhiệm vụ, không bằng lời khen chung

Một phép thử nhỏ nên giữ màn chơi, luật và chỉ dẫn ổn định. Ví dụ đặt một vạch đích trên mặt đất rồi yêu cầu người thử chạy tới và dừng sao cho tâm nhân vật nằm trong vùng quanh vạch. Lưu vị trí dừng, số lần bù hướng và nhận xét của họ về nguyên nhân bị trượt. Đổi thứ tự hai cấu hình giữa các người thử hoặc các lượt để giảm việc cấu hình sau được lợi chỉ vì họ đã thuộc màn.

Có thể tách ba loại dấu vết:

- **Chức năng:** Lệnh nào tới, được tiêu ở tick nào, có bị tiêu lại hay không?
- **Kết quả thao tác:** Dừng lệch bao xa, nhảy thành công bao nhiêu trên số cơ hội đã xác định?
- **Cách hiểu:** Người chơi nghĩ nhân vật bị trễ, có đà, bị khóa hay không nhận phím?

Không suy ra sự hài lòng từ thời gian hoàn thành một mình. Cũng không kết luận cửa sổ hỗ trợ cần tăng chỉ vì một người bỏ lỡ mép. Có thể họ không nhìn rõ mép, không hiểu vùng tiếp xúc của nhân vật hoặc bị camera gây khó ước lượng. Kiểm tra dấu vết trước, rồi chọn giả thuyết cần thử tiếp.

Để so sánh độ chờ xử lý đầu vào, loại riêng hoặc gắn nhãn các lệnh chờ luật hợp lệ, các khoảng ngắt, reset và thời gian mất tiêu điểm. Ghi cả trường hợp không được chấp nhận với lý do; chỉ thống kê lệnh thành công có thể che mất lỗi bỏ lệnh. Nếu dùng trung vị hoặc phân vị cao, giữ số mẫu và cách chọn mẫu đi kèm. Không công bố số “tốt nhất” mà bỏ điều kiện chạy.

Với nhiều người chơi qua mạng, cần tách phản hồi cục bộ khỏi kết quả được máy chủ xác nhận. Phản hồi thao tác nhanh không tự chứng minh kết quả chung đã chốt; nhưng chờ mọi tín hiệu trình bày tới khi nhận xác nhận từ xa cũng không phải lựa chọn mặc định cho mọi thể loại. Phần này cần một thiết kế mạng riêng, không thể giải quyết bằng cách tăng tốc nhân vật trong phòng thử cục bộ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Hệ quả | Cách sửa theo đúng lớp |
| --- | --- | --- |
| Tăng tốc độ tối đa khi người chơi nói “bị chậm” | Khó dừng và vượt khoảng cách màn, trong khi lệnh vẫn được xử lý muộn | Đo mốc nhận/tiêu và thời gian khởi phát; chỉ đổi tốc độ nếu chính tốc độ là vấn đề |
| Giữ nút nhảy thì gọi nhảy mỗi tick | Tự nhảy lại khi chạm đất hoặc nhảy nhiều lần | Tách cạnh nhấn khỏi trạng thái giữ; tiêu lệnh một lần |
| Cộng vị trí từ cả callback khung hình lẫn callback vật lý | Chuyển động bị tính hai lần hoặc phụ thuộc thứ tự | Chọn một nguồn cập nhật trạng thái có thẩm quyền |
| Làm mượt cả input, vận tốc, sprite và camera mà không đo | Độ trễ nhìn thấy tích lũy; khó xác định lớp gây ra | Thử lần lượt từng lớp và lưu cấu hình trước/sau |
| Không xóa phím khi mất tiêu điểm | Nhân vật tiếp tục chạy khi người chơi đã nhả ngoài cửa sổ | Quy định clear hoặc pause đầu vào khi đổi tiêu điểm và thử ca quay lại |
| Giữ lệnh chờ không có thời hạn | Hành động xảy ra sau menu hoặc sau một lần đáp rất muộn | Gắn mốc, thời hạn, điều kiện tiêu và điều kiện hủy rõ ràng |
| Gọi mọi lần nhảy muộn là input lag | Nhầm chờ điều kiện luật với chờ xử lý ngoài ý muốn | Ghi lý do chờ và thời điểm trở nên hợp lệ |
| Tăng tần số tick để che mọi vấn đề | Tăng chi phí CPU mà animation, hàng đợi hoặc hình ảnh vẫn trễ | Khoanh lớp gây chậm; kiểm tra tải và tính nhất quán sau mỗi thay đổi |

## Bài thực hành

### Bài 1. Phân loại nguyên nhân chậm

Một log có ba lệnh, thời gian đều tính bằng mili giây trong cùng đồng hồ của ứng dụng:

| Lệnh | Nhận | Luật đủ điều kiện từ | Chấp nhận |
| --- | ---: | ---: | ---: |
| A: di chuyển | 100 | 100 | 110 |
| B: nhảy đệm trước khi đáp | 200 | 250 | 260 |
| C: nhảy trên đất | 300 | 300 | 340 |

Tính độ chờ từ nhận tới chấp nhận của từng lệnh. Với B, tách phần chờ điều kiện luật và phần chờ sau khi luật đã cho phép. Giải thích vì sao chỉ bảng này chưa đủ kết luận C có lỗi và chưa đo được độ trễ đầu-cuối.

### Bài 2. Ước lượng quãng hãm

Nhân vật đang chạy 180 đơn vị/giây trên mặt đất trống. Hai cấu hình hãm lần lượt là 900 và 1.800 đơn vị/giây². Dùng mô hình liên tục gia tốc hãm không đổi để tính thời gian và quãng dừng. Sau đó nêu hai lý do kết quả mô phỏng thực có thể khác dự đoán và một loại vết cần lưu để kiểm tra.

### Bài 3. Đặc tả cửa sổ nhảy

Một nhân vật không còn grounded; lần cuối được xác nhận đứng đất ở 1,000 giây, coyote time 0,080 giây. Bước xét lệnh ở 1,080 giây có một yêu cầu nhảy chưa tiêu, nhận ở 1,075 giây. Buffer là 0,120 giây; quy ước so sánh bao gồm đúng điểm biên.

1. Lệnh có được chấp nhận không? Khi chấp nhận, phải tiêu những quyền nào?
2. Trên một trạng thái đầu độc lập với cùng lần đứng đất cũ, xét ở 1,090 giây một yêu cầu nhận lúc 1,085 giây: có được nhảy không?
3. Một trạng thái độc lập khác chỉ vừa tiếp đất ở cuối tick 2,100 giây; đã nhấn lúc 2,000 giây, tick tiếp theo ở 2,110 giây: yêu cầu còn hợp lệ để tiêu không? Không giả sử nhân vật được nhảy từ trước khi tiếp đất.

### Bài 4. Kiểm chứng bàn giao đầu vào khi đổi tiêu điểm

Một phòng thử dùng hai phím cùng gán hành động phải: `KeyD` và `ArrowRight`; `ArrowLeft` gán trái. Bộ nhận giữ tập **phím vật lý**, chỉ gửi cạnh nhấn của hành động khi chưa có phím khác giữ cùng hành động; chỉ gửi cạnh nhả khi không còn phím nào giữ hành động đó. Sự kiện lặp bàn phím bị bỏ qua. Hướng tại mỗi dòng là `Number(right) - Number(left)`. Khi mất tiêu điểm, gọi `clearInput()`, xóa tập phím, hàng đợi và yêu cầu nhảy; lấy lại tiêu điểm không tự tái tạo phím đang giữ ngoài cửa sổ.

Đây là một ca độc lập, ban đầu không phím nào giữ và không yêu cầu nhảy. Các dòng là thời điểm lớp nhận đã xử lý xong sự kiện; **không yêu cầu tính vận tốc hay kết quả nhảy**.

| Thời điểm (giây) | Sự kiện |
| --- | --- |
| 1,000 | `keydown KeyD`, không lặp |
| 1,010 | `keydown ArrowRight`, không lặp |
| 1,015 | `keydown KeyD`, `repeat=true` |
| 1,020 | `keyup KeyD` |
| 1,025 | Có một yêu cầu nhảy chưa tiêu trong hàng đợi |
| 1,030 | Mất tiêu điểm |
| 1,040 | Lấy lại tiêu điểm, chưa có lần nhấn mới |
| 1,050 | `keydown KeyD`, không lặp |
| 1,060 | `keydown ArrowLeft`, không lặp |
| 1,070 | `keyup KeyD` |

Nộp bảng gồm tập phím, trái/phải, hướng và cạnh hành động gửi thêm sau mỗi dòng. Nêu trạng thái yêu cầu nhảy sau 1,030 và viết hai tiêu chí nghiệm thu có thể kiểm tra để ngăn chạy dính phím hoặc phát lại nhảy cũ. Không suy ra vị trí nhân vật từ bảng đầu vào này.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** A chờ 10 ms; B chờ 60 ms, gồm 50 ms trước khi luật đủ điều kiện và 10 ms sau đó; C chờ 40 ms. Phần 50 ms của B là hành vi buffer được mô tả, không tự là lỗi input. Với C cần biết lịch tick, khoảng ngắt, khóa hành động khác và độ chính xác của các mốc để xem 40 ms có vượt hợp đồng hay không. Mốc nhận bắt đầu sau đường truyền thiết bị/hệ điều hành; mốc chấp nhận kết thúc trước việc dựng và hiển thị ảnh, nên không đo đầu-cuối.

**Bài 2.** Với 900: thời gian 0,2 giây, quãng dừng 18 đơn vị. Với 1.800: thời gian 0,1 giây, quãng dừng 9 đơn vị. Tích phân rời rạc và thứ tự giảm vận tốc/cộng vị trí có thể tạo khác biệt; tiếp xúc tường hoặc độ dốc cũng làm mô hình lý tưởng không còn đúng. Lưu thời điểm nhả hướng, `dt`, vận tốc và vị trí từng bước để đối chiếu, không chỉ chụp một ảnh cuối.

**Bài 3.** Tại 1,080, thời gian từ lần đứng đất là đúng 0,080, yêu cầu mới 0,005 giây nên cả hai điều kiện đạt. Phải tiêu yêu cầu và quyền nhảy từ lần đứng đất cũ; một cạnh tiếp theo trên không không được tái dùng nó. Tại 1,090, coyote đã hết hạn dù yêu cầu còn mới, nên không nhảy nếu không có quyền khác. Ở ca tiếp đất, tick 2,110 cách lần nhấn 0,110 giây, còn trong buffer 0,120; đã có grounded từ cuối tick trước nên có thể chấp nhận ở tick này. Ba ca độc lập, không cộng chúng thành lịch sử một phiên.

**Bài 4.** Dấu “không” trong cột cạnh nghĩa là không tạo thêm lệnh hành động, không phải xóa lệnh đang chờ.

| Mốc | Tập phím sau xử lý | Trái | Phải | Hướng | Cạnh gửi thêm hoặc thao tác xóa |
| --- | --- | --- | --- | ---: | --- |
| 1,000 | D | false | true | 1 | `right=true` |
| 1,010 | D, ArrowRight | false | true | 1 | Không: hành động phải đã được giữ |
| 1,015 | D, ArrowRight | false | true | 1 | Không: sự kiện lặp bị bỏ qua |
| 1,020 | ArrowRight | false | true | 1 | Không: vẫn còn một phím giữ phải |
| 1,025 | ArrowRight | false | true | 1 | Không có cạnh hướng; đang có một yêu cầu nhảy chưa tiêu |
| 1,030 | Rỗng | false | false | 0 | `clearInput()`, xóa toàn bộ yêu cầu đang chờ |
| 1,040 | Rỗng | false | false | 0 | Không tự tạo lại cạnh |
| 1,050 | D | false | true | 1 | `right=true` |
| 1,060 | D, ArrowLeft | true | true | 0 | `left=true`; hai hướng triệt tiêu |
| 1,070 | ArrowLeft | true | false | −1 | `right=false` |

Yêu cầu nhảy cũ không còn sau 1,030, dù trước đó chưa hết cửa sổ buffer. Đổi ngữ cảnh đã hủy nó theo hợp đồng. Hai tiêu chí nghiệm thu: (a) sau mất rồi lấy lại tiêu điểm mà chưa có lần nhấn mới, cả trạng thái giữ lẫn hàng đợi đều trống; tick tiếp không tiếp tục gia tốc do phím cũ; (b) cho nhân vật đủ quyền nhảy sau khi quay lại nhưng không nhấn Space mới, không được xuất hiện lần chấp nhận nhảy từ yêu cầu 1,025. Cần kiểm tra cả trạng thái và vết lệnh; chỉ nhìn nhân vật đứng yên trong một ảnh không đủ phân biệt xóa input với va chạm giữ nó lại.

</details>

## Câu hỏi tự kiểm tra

1. Người chơi nói “nhân vật bị chậm”: vì sao tăng tốc độ tối đa ngay có thể làm vấn đề nặng hơn?
2. Game dựng 120 khung/giây nhưng mô phỏng 50 tick/giây. Có thể kết luận mọi lệnh được áp dụng trong 1/120 giây không? Vì sao?
3. Khi một lần nhảy được chấp nhận nhờ coyote time, vì sao chỉ xóa yêu cầu nhảy mà không tiêu quyền mặt đất cũ là chưa đủ?
4. Chuẩn hóa mọi vector analog khác 0 thành độ dài 1 làm mất loại điều khiển nào, và bước dead zone phục vụ mục đích gì khác?
5. Một thống kê trộn thời gian `waited` của nhảy trên đất với nhảy đệm trước khi đáp có thể khiến nhóm chọn sai thay đổi nào?
6. Vì sao xóa vận tốc khi mất tiêu điểm trong “Hai bờ” không tương đương với tạm dừng rồi tiếp tục nguyên động lượng?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. “Chậm” có thể là khởi phát muộn, hãm dài, hoạt ảnh muộn hoặc tốc độ thật sự thấp. Tăng tốc độ không giảm thời gian lệnh chờ xử lý, còn làm quãng di chuyển và quãng hãm tăng. Trước hết đối chiếu mốc nhận/tiêu, vận tốc và phản hồi với nhiệm vụ đích.
2. Không. Khung hình và tick có lịch khác nhau; ở 50 tick/giây, các bước mô phỏng danh nghĩa cách nhau 20 ms. Còn phải biết lúc nhận, lúc xét lệnh, điều kiện luật và các khoảng ngắt. Tần số 120 FPS chỉ mô tả nhịp dựng ảnh, không bảo đảm hạn chấp nhận lệnh hay độ trễ đầu-cuối.
3. Nếu quyền từ mặt đất cũ vẫn còn hạn, một cạnh nhấn mới trên không có thể dùng lại quyền ấy và tạo nhảy bổ sung trái luật. Thành công phải tiêu cả yêu cầu một lần lẫn quyền từ lần đứng đất cũ; lần chạm đất mới mới tạo quyền tiếp theo.
4. Nó làm mất khả năng chọn tốc độ nhỏ bằng cách đẩy nhẹ cần, vì mọi cường độ đều thành tối đa. Dead zone nhằm loại dao động nhỏ quanh tâm; sau đó vẫn cần ánh xạ và giữ cường độ có ý nghĩa. Hai việc không đồng nghĩa.
5. Nhóm có thể coi thời gian cố ý chờ điều kiện chạm đất là lỗi hàng đợi, rồi bỏ buffer hoặc tăng tick dù phần chờ xử lý đã đúng. Cần gắn lý do chờ, tách mốc nhận–đủ điều kiện–chấp nhận và ghi cả lệnh không được nhận để không che mất lỗi thật.
6. Xóa vận tốc đã thay đổi trạng thái chuyển động; khi quay lại, trọng lực tác động từ vận tốc dọc bằng 0 chứ không từ vận tốc trước đó. Đó là chính sách an toàn đơn giản của phòng thử. Tạm dừng bảo toàn động lượng cần lưu trạng thái và xác định rõ cách khôi phục, đồng thời xử lý input cũ riêng.

</details>

## Checklist nghiệm thu cảm giác điều khiển

- [ ] Ghi hành động đích, thiết bị và nhiệm vụ vị trí dùng để đánh giá cấu hình.
- [ ] Tách mốc nhận lệnh, đủ điều kiện luật và chấp nhận; không gọi mốc vẽ là bằng chứng đã hiển thị.
- [ ] Đơn vị vị trí, vận tốc, gia tốc và thời gian khớp với bước cập nhật đã chọn.
- [ ] Chỉ một nguồn cập nhật trạng thái chuyển động; callback hình ảnh không cấp quyền nhảy.
- [ ] Thử cạnh nhấn, trạng thái giữ, sự kiện lặp và hai phím cùng gán một hành động.
- [ ] Thử cả hai thứ tự nhấn/nhả trái–phải và đối chiếu chính sách triệt tiêu.
- [ ] Kiểm tra buffer/coyote đúng biên, vừa hết hạn và sau một lần nhảy đã tiêu quyền.
- [ ] Xác nhận mất tiêu điểm, đặt lại và khoảng ngắt dài hủy input cũ đúng hợp đồng.
- [ ] So sánh tăng tốc, hãm và đổi hướng riêng; giữ nguyên tham số ngoài giả thuyết đang thử.
- [ ] Ghi cấu hình, mẫu số, thứ tự thử và ca không chấp nhận lệnh khi đối chiếu kết quả.
- [ ] Chạy phòng thử trên trình duyệt, bàn phím và màn hình đích trước khi kết luận về hiển thị hoặc trải nghiệm thực.

## Ghi nhớ khi chỉnh một bộ điều khiển

- Viết hành động đích và đầu ra cần quan sát trước khi thay tham số.
- Tách dấu thời gian xử lý khỏi đặc tính chuyển động và khỏi độ trễ hiển thị.
- Nhận đúng cạnh nhấn, giữ đúng trạng thái hướng và có chính sách xóa khi đổi ngữ cảnh.
- Để một nguồn trạng thái quyết định quyền hành động; trình bày không cấp quyền lần nữa.
- Thử cả bắt đầu, nhả, đổi hướng, chạm biên, mất tiêu điểm và khoảng ngắt dài.
- Dùng nhiệm vụ có thể quan sát cùng dữ kiện lặp lại, không chỉ hỏi “thấy mượt hơn chưa?”.

## Tài liệu tham khảo

- [Godot Engine — Input examples](https://docs.godotengine.org/en/stable/tutorials/inputs/input_examples.html): đối chiếu nhận sự kiện, hỏi trạng thái giữ và ánh xạ hành động; không dùng ví dụ đầu vào thay cho kiểm tra quyền của luật chơi.
- [Godot Engine — Idle and Physics Processing](https://docs.godotengine.org/en/stable/tutorials/scripting/idle_and_physics_processing.html): tra sự khác nhau giữa nhịp khung hình và nhịp vật lý cùng vai trò của thời gian bước trong cập nhật.
- [Godot Engine — Physics interpolation: Introduction](https://docs.godotengine.org/en/stable/tutorials/physics/interpolation/physics_interpolation_introduction.html): tra cách nội suy trạng thái trước/hiện tại và đánh đổi giữa chuyển động hình ảnh mượt với độ lùi thời gian hiển thị.
