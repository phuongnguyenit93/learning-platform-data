# Thiết kế trạng thái đứng, di chuyển, nhảy và tương tác

> **Trọng tâm bài học:** Thiết kế luật đứng, đi, nhảy và tương tác bằng trạng thái có thẩm quyền, điều kiện chuyển và thứ tự cập nhật kiểm thử được, thay vì để tên clip quyết định kết quả thế giới. **Nguyên tắc cốt lõi:** Một motor sở hữu chuyển động, một bộ luật sở hữu quyền nhảy và điểm xác nhận tương tác; hoạt ảnh chỉ đọc snapshot, còn input là yêu cầu phải được kiểm tra lại.

## Mục tiêu học tập

- Phân biệt trạng thái có thẩm quyền, trạng thái suy ra, ý định đầu vào và trạng thái trình bày.
- Mô tả điều kiện vào/ra của đứng, di chuyển, trên không và tương tác mà không tạo những tổ hợp cờ mâu thuẫn.
- Đặt thứ tự ưu tiên cho nút nhảy, nút tương tác, hủy và giao diện.
- Tính rõ cửa sổ nhảy trễ sau khi rời mép và cửa sổ nhớ nút nhảy trước khi chạm đất.
- Tách bắt đầu, xác nhận kết quả, hủy và hồi phục của một lần tương tác.
- Viết log và kiểm thử các ranh giới bằng cùng một chuỗi lệnh, thay vì chỉ chạy thử bằng mắt.


## 1. Nhân vật là một hệ luật, không chỉ là bốn hoạt ảnh

Trong một trò chơi chăm vườn đi cảnh ngang, người chơi điều khiển một người làm vườn đi đến van nước, nhảy qua một bậc thấp rồi thao tác trên bảng chỉ dẫn. Cùng một nhân vật phải trả lời nhiều câu hỏi khác nhau: người chơi muốn làm gì; thân đang thực sự ở đâu; chân có còn được đỡ hay không; thao tác vừa bắt đầu đã tạo kết quả chưa; hình nào nên được phát để người chơi hiểu tình hình.

Nếu chỉ tạo bốn tên `Idle`, `Walk`, `Jump`, `Interact` trong trình phát hoạt ảnh rồi để từng clip sửa vị trí, lỗi sẽ xuất hiện ở các ranh giới: nhân vật đứng giữa không trung khi clip nhảy kết thúc; giữ nút khiến nhảy liên tục; van nước tăng số lần dùng hai lần; hoặc phím đóng cửa sổ cũng kích hoạt tương tác với vật ở phía sau cửa sổ. Đó là lỗi hợp đồng trạng thái, không thể chữa dứt điểm bằng cách đổi tên clip.

Bài này xây dựng một bộ điều khiển số học nhỏ, độc lập với engine. Phạm vi là đi cảnh ngang, một mặt đất phẳng, hai biên ngang, một lần nhảy trước khi tiếp đất, và một thao tác tương tác có giai đoạn chuẩn bị rồi xác nhận. Ví dụ không có chiến đấu. Mục tiêu là nhìn rõ luật và thứ tự cập nhật trước khi thay motor giả lập bằng hệ va chạm của engine.


Kiến thức nên có: biến và hàm, vector hoặc tọa độ 2D, vận tốc/gia tốc, vòng lặp cố định và cách đọc một assertion. Không cần sở hữu bộ hình nhân vật để chạy ví dụ. Khi gắn vào engine, vẫn phải kiểm tra hình va chạm, bậc thang, dốc, nền chuyển động và cảm giác điều khiển trên thiết bị thật.

## 2. Chia đúng trục trạng thái và quyền ghi dữ liệu

### 2.1. Không phải điều gì có tên cũng là một state độc lập

Có bốn lớp dữ liệu cần tách:

| Lớp | Ví dụ | Ai tạo hoặc quyết định? | Có được ghi vị trí thân không? |
|---|---|---|---|
| Mẫu đầu vào | Trục ngang, nút đang giữ, giao diện đang chặn | Bộ tiếp nhận input | Không |
| Luật hành động | Có thể nhảy, đang chuẩn bị dùng van, đã commit | Bộ điều khiển gameplay | Chỉ gửi đề xuất cho motor |
| Trạng thái vật lý | Vị trí chân, vận tốc, tiếp đất, dịch chuyển thực | Motor và phản hồi va chạm | Có, một chủ sở hữu duy nhất |
| Trình bày | Idle, walk, rise, fall, interact; hướng nhìn | Bộ chọn hoạt ảnh đọc snapshot | Không, trong thiết kế code-driven của bài |

Một giá trị `jumpDown=true` không có nghĩa là nhân vật đang nhảy. Nó chỉ là trạng thái một nút. Ngược lại, khi người chơi đã thả nút, thân có thể vẫn đang ở trên không. Tương tự, `axis=1` không bảo đảm nhân vật có dịch sang phải: biên màn chơi hoặc vật cản có thể chặn chuyển động.

Ví dụ lưu `grounded` do motor quyết định. Trường `locomotion` là nhãn suy ra sau bước motor: `idle` nếu được đỡ và không có dịch chuyển ngang đáng kể; `move` nếu được đỡ và đã dịch chuyển; `air` nếu không được đỡ. Chương trình không cho một đoạn mã khác tùy ý đặt `locomotion="idle"` để ép thân xuống đất.

Các nhãn `rise` và `fall` chỉ giúp chọn hình trên không. Chúng không cấp thêm một lần nhảy. Việc cấp quyền nhảy được quản lý riêng bằng tiếp đất, lần tiếp xúc gần nhất và cờ `jumpSpent`.

### 2.2. Tại sao tương tác không chỉ là phần tử thứ tư trong một enum?

Một enum duy nhất `Idle/Move/Jump/Interact` có thể đủ cho nguyên mẫu rất nhỏ, nhưng dễ buộc người viết giấu dữ liệu vật lý khi vào `Interact`. Trong ví dụ này:

- Trục vận động gồm trạng thái có nền đỡ và chuyển động thực.
- Một bản ghi hành động tùy chọn `action` mô tả lần tương tác đang diễn ra.
- Quy tắc loại trừ nói rõ: tương tác chỉ được bắt đầu trên đất; khi tương tác, khóa di chuyển ngang; mất nền thì hủy; nhảy được chấp nhận thì kết thúc tương tác.
- Trọng lực không bị vô hiệu hóa chỉ vì tay đang vặn van.

Hai trục không có nghĩa là mọi tổ hợp đều hợp lệ. Chúng chỉ giúp trình bày sự thật: hành động có thể bị hủy nhưng thân vẫn tiếp tục bước motor. Nếu game sau này cho nhân vật trò chuyện khi đang đi, ta đổi chính sách khóa chuyển động của loại tương tác đó, thay vì tạo một loạt tên `WalkTalk`, `IdleTalk`, `RunTalk` rồi lặp lại mã.

Đây là một lựa chọn thiết kế của bài, không phải quy tắc bắt buộc của mọi engine. State pattern và máy trạng thái hữu hạn giúp gom luật chuyển; chúng không tự quyết định gameplay nào là đúng. Cách tổ chức cần làm cho các bất biến dễ kiểm tra, không chỉ làm sơ đồ trông nhiều màu.

### 2.3. Những bất biến phải tồn tại sau mỗi tick

Các bất biến của mô hình:

1. Mỗi tick có đúng một đường cập nhật vị trí và vận tốc của thân.
2. Nếu `grounded=true` thì `y=0` và `vy=0` trong thế giới phẳng của bài.
3. Khi `action` còn tồn tại sau tick thì nhân vật vẫn được đỡ.
4. Một lần nhấn/giữ nút không tự sinh vô hạn cạnh nhấn.
5. Một yêu cầu nhảy đã tiêu thụ không thể tái sử dụng ở tick sau.
6. Một bản ghi tương tác chỉ tăng `uses` tối đa một lần.
7. Một clip trình bày kết thúc không đồng nghĩa với đã tiếp đất hoặc giao dịch thành công.
8. Dữ liệu scene cũ không được âm thầm chạy tiếp trong scene mới.

Nếu thêm dốc, nền động hoặc bơi, bất biến số 2 phải được tổng quát hóa. Không nên giữ nó rồi “vá” bằng các ngoại lệ rải rác. Chẳng hạn, tiếp đất có thể là một quan hệ tiếp xúc theo pháp tuyến, còn vận tốc thế giới của thân vẫn khác không do nền mang đi.

## 3. Hợp đồng đầu vào: mức giữ, cạnh nhấn và thời gian

### 3.1. Ba loại tín hiệu không thay thế nhau

- **Mức giữ** phù hợp với trục đi bộ hoặc nút đang giữ.
- **Cạnh nhấn** chỉ xuất hiện khi chuyển từ không giữ sang giữ. Nó phù hợp với yêu cầu nhảy hoặc bắt đầu tương tác một lần.
- **Sự kiện kết quả** như `commit`, `land` chỉ xuất hiện khi luật/motor đã xác nhận. Chúng không phải input.

Ví dụ nhận `jumpDown` và tự so sánh với mức của tick trước. Nếu chuỗi là `false, true, true, true, false`, chỉ tick `true` đầu tiên tạo cạnh nhấn. Nếu cứ kiểm tra mức giữ để đặt `vy=JUMP_SPEED`, người chơi có thể bị đẩy lên mỗi tick. Nếu cứ thấy mức giữ sau khi tiếp đất để nhảy, game sẽ tự nhảy liên tiếp, dù thiết kế không có auto-hop.

Cặp nhấn rồi thả rất nhanh giữa hai tick cũng cần được nghĩ đến. Mã số học không đọc sự kiện hệ điều hành. Bộ nối input thật phải lưu cạnh nhấn đến khi một tick mô phỏng tiêu thụ; không được chỉ lấy ảnh chụp bàn phím quá thưa rồi tuyên bố không mất nút. Nếu chuyển một cú chạm ngắn thành xung giữ một tick cho ví dụ này, bộ nối cũng phải phát mức thả sau đó, và không được tái phát cùng xung cho nhiều tick bù.

### 3.2. Một tick là bao nhiêu?

Mô hình dùng:

- `H = 0.02 s`, tức 50 tick mô phỏng mỗi giây.
- Trục `x` hướng sang phải, `y` hướng lên; điểm thân dùng trong phép tính là điểm chân.
- Độ dài đo bằng mét quy ước của ví dụ, vận tốc bằng m/s và gia tốc bằng m/s².
- Input của tick `t` được xét ở đầu khoảng thời gian từ `tH` đến `(t+1)H`.
- Sự kiện input, bắt đầu và commit mang nhãn `t`. Sự kiện tiếp đất phát hiện ở cuối khoảng mang nhãn `t+1`.

50 Hz chỉ là cấu hình minh họa. Không gắn `COYOTE=4` vào game 100 Hz rồi vẫn gọi nó là 80 ms. Nếu muốn giữ số giây khi đổi tần số, phải chuyển lại số tick và ghi chính sách làm tròn. Ví dụ một cửa sổ 75 ms ở 50 Hz không biểu diễn chính xác bằng số tick nguyên; làm tròn xuống, lên hoặc dùng timestamp đều là lựa chọn có hệ quả.

Vòng render có thể chạy khác nhịp. Nếu một frame cần chạy ba tick mô phỏng để đuổi kịp, nút mới nhấn không được biến thành ba sự kiện nhấn riêng. Ngược lại, nếu chưa có tick nào đến hạn, cạnh nhấn phải được giữ lại. Nội suy hình ảnh chỉ làm mượt cách nhìn, không được viết ngược vị trí nội suy vào thân vật lý.

### 3.3. Giao diện và việc lấy lại quyền điều khiển

`uiBlocked=true` trong mẫu lệnh của bài làm ba việc: trục gameplay có hiệu lực bằng 0, xóa buffer nhảy, hủy hành động đang chạy. Kết quả đã commit không bị hoàn tác. Các mức nút thô vẫn được cập nhật để một nút đang giữ không bất ngờ trở thành cạnh nhấn mới khi đóng giao diện.

Nếu pause làm toàn bộ mô phỏng ngừng tick, đoạn cập nhật mức trước đó cũng không chạy. Bộ nối thật phải xóa hàng đợi gameplay và đồng bộ lại mức nút lúc lấy lại focus; hoặc cho tick đầu sau resume là một tick input bị chặn để thu nhận mức hiện tại. Không âm thầm phát toàn bộ nút đã tích lũy trong menu. Nếu người chơi muốn nhảy sau khi resume theo chính sách này, họ nhả rồi nhấn lại.

Trong Godot 4.5, luồng `_unhandled_input` cho phép GUI chặn sự kiện trước gameplay; `InputMap` giúp đặt tên hành động. Tuy nhiên, đọc trạng thái toàn cục từ singleton `Input` không tự bị vô hiệu chỉ vì một Control đã nhận sự kiện. Vì vậy bộ điều khiển vẫn cần cổng quyền gameplay rõ ràng. [Using InputEvent](https://docs.godotengine.org/en/4.5/tutorials/inputs/inputevent.html), [Input](https://docs.godotengine.org/en/4.5/classes/class_input.html).

## 4. Thứ tự xử lý quan trọng hơn thứ tự các ô trên sơ đồ

Một tick của ví dụ có thứ tự cố định:

1. Kiểm tra dạng input, đồng hồ và scene trước khi sửa state.
2. Tạo cạnh nhấn; ghi lại mức nút của tick.
3. Cập nhật việc nền còn đỡ thân ở đầu tick hay không.
4. Xử lý UI/hủy; ghi hoặc làm hết hạn buffer nhảy.
5. Hủy tương tác khi mất nền hoặc mục tiêu trước commit không còn hợp lệ.
6. Nếu yêu cầu nhảy hợp lệ, nhảy thắng việc bắt đầu tương tác.
7. Xét bắt đầu tương tác nếu còn cạnh nhấn tương tác.
8. Xét mốc commit và mốc kết thúc hành động.
9. Chạy motor ngang, trọng lực, tích phân và phản hồi nền/biên.
10. Suy ra locomotion, chọn nhãn trình bày, tăng tick.

```mermaid
flowchart TD
    A["Mẫu lệnh của tick t"] --> B["Kiểm tra dữ liệu và scene"]
    B --> C["Tạo cạnh nhấn và xác nhận nền"]
    C --> D{"UI hoặc cạnh hủy?"}
    D -- "Có" --> E["Hủy action, xóa buffer"]
    D -- "Không" --> F["Cập nhật buffer nhảy"]
    E --> G["Kiểm tra action còn hợp lệ"]
    F --> G
    G --> H{"Nhảy được chấp nhận?"}
    H -- "Có" --> I["Tiêu thụ buffer, hủy action, đặt vận tốc lên"]
    H -- "Không" --> J["Xét bắt đầu tương tác"]
    I --> K["Xét commit và kết thúc"]
    J --> K
    K --> L["Motor duy nhất và phản hồi tiếp xúc"]
    L --> M["Snapshot trình bày và sự kiện"]
```

Sơ đồ này là pipeline quyết định, không phải sơ đồ cho biết toàn bộ trạng thái hình học của thế giới. Các mũi tên không yêu cầu engine phải tạo một class cho từng ô.

Ưu tiên được chọn có ý nghĩa cụ thể. Nếu vừa nhấn nhảy vừa nhấn tương tác khi đứng gần van, nhảy thắng. Nếu cạnh hủy đến đúng tick commit, hủy thắng vì được xét trước. Nếu nhân vật đã commit ở tick trước rồi nhảy, động tác dừng nhưng kết quả dùng van vẫn tồn tại. Không có kết luận nào trong ba kết luận này có thể suy ra chỉ từ tên `Interact`; chúng là luật phải được ghi thành hợp đồng.

Thứ tự quyết định trước motor cũng tạo một độ trễ được công bố: nhấn nhảy ngay trước tiếp đất được buffer; motor báo tiếp đất cuối tick; yêu cầu được thực hiện đầu tick kế tiếp. Với H của bài, phần chờ sau phản hồi tiếp đất tối đa một tick, tức 20 ms, khi vẫn còn buffer. Có thể thiết kế bước tiêu thụ buffer sau motor để đáp ứng khác, nhưng phải tránh chạy motor hai lần hoặc phát hai xung nhảy trong một tick.

## 5. Đứng, di chuyển và trên không

### 5.1. Đứng không đồng nghĩa với không có input

Nhân vật có thể:

- Không có input và đã dừng: đứng.
- Không có input nhưng vẫn đang hãm: còn dịch chuyển.
- Có input sang phải nhưng đang chạm biên: không dịch chuyển.
- Có input ngang, thân trên không: đang bay/rơi, không phải đi bộ trên đất.
- Đang tương tác và có input ngang: ý định có nhưng chính sách đang khóa motor ngang.

Bởi vậy, bộ chọn hình đi bộ trong bài dùng `actualVx = (x_sau - x_trước)/H`. Đây là vận tốc trung bình ngang của khoảng vừa mô phỏng, không phải toàn bộ vận tốc vector và không phải tốc độ mong muốn. Khi chỉ còn đi được 3 mm trước một biên, khoảng đó vẫn có dịch chuyển dù vận tốc lưu sau va chạm bằng 0.

Nếu game muốn hiện “đẩy tường” khi giữ hướng nhưng không dịch chuyển, hãy dùng thêm ý định và loại tiếp xúc để chọn hình đẩy. Không nên giả bộ rằng thân đã đi xuyên tường để giữ hoạt ảnh walk.

### 5.2. Tăng tốc và hãm có giới hạn

Bài dùng vận tốc đích `axis × 3 m/s`. Mỗi tick:

- Khi có trục ngang, vận tốc tiến về đích nhiều nhất `15 × 0.02 = 0.3 m/s`.
- Khi trục bằng 0, hãm về 0 nhiều nhất `20 × 0.02 = 0.4 m/s`.
- Hàm `toward` không vượt qua đích, nên không rung trái/phải quanh 0 vì hãm quá tay.

Đây là điều khiển arcade có gia tốc, không phải mô phỏng chân người. Khi bắt đầu tương tác, ví dụ chủ ý đặt vx về 0 để “trồng chân” ngay. Nếu game cần dừng có quán tính, hãy thêm giai đoạn approaching/braking hoặc yêu cầu tốc độ nhỏ mới được bắt đầu. Không được vừa giữ nguyên vx vừa coi thân đã đứng yên để xác nhận khoảng cách tương tác.

Đổi hướng cũng cần chính sách. Ví dụ dùng cùng gia tốc 15 m/s² để đi qua 0 rồi tăng về hướng mới. Có game muốn phản ứng nhanh hơn lúc đảo hướng; đó là thay tham số có kiểm thử, không phải lý do tạo hai nguồn sửa vx.

### 5.3. Bảng chuyển trạng thái vận động

| Tình huống | Điều kiện xác nhận | Kết quả | Điều không được làm |
|---|---|---|---|
| Đứng sang di chuyển | Có dịch chuyển ngang thực trên đất | `locomotion=move` | Chỉ dựa vào phím đang giữ |
| Di chuyển sang đứng | Motor cho vận tốc trung bình đủ nhỏ trên đất | `locomotion=idle` | Xóa vận tốc vì clip walk kết thúc |
| Trên đất sang trên không do nhảy | Có yêu cầu còn hạn và quyền nhảy | Đặt vy lên, tiêu thụ yêu cầu | Cho nhảy lại mỗi tick đang giữ nút |
| Trên đất sang trên không do mất nền | Motor không còn hỗ trợ | Bật trọng lực; còn grace nếu có | Giữ cờ grounded do tick cũ |
| Đang đi lên sang đi xuống | vy qua 0 trong khi không được đỡ | Nhãn visual đổi từ rise sang fall | Cấp lại quyền nhảy ở đỉnh |
| Trên không sang trên đất | Phản hồi nền chặn chuyển động xuống | y/vy được motor sửa; đặt lại quyền nhảy | Dùng timer của clip để “tiếp đất” |

Trong thế giới mẫu, nền là mặt phẳng y=0 và cờ `floor` cho biết mặt phẳng có tồn tại hay không. Nó không phải một engine collision tổng quát. Bật nền trở lại khi thân đã rơi dưới mặt phẳng sẽ làm mẫu sửa thân về nền; đó không phải xử lý xuyên nền đáng tin cậy. Trong ứng dụng thật, đổi nền, respawn và giải quyết chồng lấn phải có quy trình riêng.

## 6. Nhảy: một quyền, một yêu cầu và hai cửa sổ khác nhau

### 6.1. Quyền nhảy không phải trạng thái nút

Có ba thứ độc lập:

- Yêu cầu: người chơi vừa nhấn nhảy và yêu cầu còn trong buffer.
- Điều kiện nền: đang được đỡ hoặc mới rời nền trong cửa sổ grace.
- Ngân sách: chưa tiêu thụ lần nhảy của đợt ở trên không hiện tại.

`jumpSpent` ngăn người chơi dùng grace như nhảy đôi. Ngay khi nhảy được chấp nhận, ví dụ đặt cờ đã dùng, xóa last-ground và xóa buffer. Khi motor thực sự tiếp đất, quyền được đặt lại. Đạt đỉnh không đặt lại quyền. Một cạnh nhấn mới giữa không trung chỉ có thể chờ tiếp đất trong cửa sổ buffer, không tự cấp năng lực mới.

Trong mẫu này không có nhảy cao/thấp theo thời gian giữ nút, nhảy tường hay nhảy đôi. Nếu thêm chúng, mỗi năng lực phải có điều kiện và ngân sách riêng; đừng bỏ cờ bảo vệ rồi hy vọng animator kiểm soát giúp.

### 6.2. Coyote time: chấp nhận nút hơi muộn sau khi rời mép

Tên thường dùng “coyote time” chỉ khoảng dung sai cho phép nhảy ngay sau khi mất nền. Bài đặt `COYOTE=4` tick. Tại tick t, nếu tick nền gần nhất là g, quyền grace hợp lệ khi:

\[
0 \le t-g \le 4
\]

Tức là tuổi 80 ms vẫn hợp lệ; tuổi 100 ms không còn hợp lệ. Biên phải là đóng hay mở cần được ghi rõ. Không chỉ viết “khoảng 0.1 giây” rồi dùng các phép so sánh khác nhau ở từng hàm.

Điều này không có nghĩa là mọi game nên dùng 80 ms. Cần thử nghiệm khả năng đọc mép, tốc độ nhân vật, độ rộng bậc và thiết bị điều khiển. Các con số ở đây là dữ liệu giảng dạy, không phải tiêu chuẩn trải nghiệm.

### 6.3. Jump buffer: nhớ nút hơi sớm trước khi đáp

Khi có cạnh nhấn tại b, bài lưu `jumpUntil=b+5`. Yêu cầu còn hợp lệ ở tick t nếu `t≤jumpUntil`. Tuổi 100 ms vẫn được nhận; sau đó hết hạn. Buffer không tự tiếp tục vô hạn do đang giữ nút. Một cạnh nhấn khác có thể thay yêu cầu cũ bằng yêu cầu mới, nhưng một yêu cầu chỉ được thực hiện một lần.

Hai cửa sổ giải hai lỗi khác nhau:

| Cửa sổ | Người chơi nhấn ở đâu so với tiếp xúc? | Thông tin ghi nhớ | Điều nó không cho phép |
|---|---|---|---|
| Grace sau mép | Hơi muộn sau khi rời nền | Tick được đỡ gần nhất | Nhảy đôi sau khi đã dùng quyền |
| Buffer trước đáp | Hơi sớm trước khi chạm nền | Hạn của yêu cầu mới nhất | Giữ nút để nhảy mãi sau nhiều lần đáp |

Có thể cùng một tick yêu cầu buffer còn hạn và grace còn hiệu lực. Khi đó chỉ phát một sự kiện jump, không phải mỗi cơ chế một lần.

### 6.4. Đừng trộn quỹ đạo liên tục với tích phân rời rạc

Với vy ban đầu 4.5 m/s và g=15 m/s², mô hình liên tục lý tưởng có thời gian lên 0.3 s và độ cao 0.675 m. Ví dụ chạy vận tốc trước vị trí theo bước cố định:

\[
v_n=4.5-0.3n,\qquad
y_n=0.02\sum_{i=1}^{n}(4.5-0.3i)
=0.087n-0.003n^2
\]

Đây là công thức trước khi phản hồi nền sửa y/vy. Tại n=14 và n=15, độ cao bằng 0.63 m. Tại n=29, công thức trả về 0; chương trình dùng một epsilon tiếp xúc rất nhỏ để tránh một lượng dư dấu phẩy động khiến đáp đất chậm thêm một tick. Những con số của mô hình rời rạc không phải bằng chứng rằng công thức liên tục sai.

Nếu đổi H, kết quả số học có thể đổi. Cố định timestep giúp tái hiện cùng một mô phỏng; nó không tự làm mọi thuật toán vật lý chính xác theo nghiệm liên tục hoặc giống bit trên mọi nền tảng.

## 7. Tương tác là một lần thực thi có ranh giới xác nhận

### 7.1. Đầu vào hợp lệ chưa chắc đã tạo kết quả

Ở đầu tick, bộ phát hiện tương tác bên ngoài cung cấp một targetId. Bài không triển khai tìm vật gần nhất, raycast hay xếp ưu tiên gợi ý; đó là một trách nhiệm tách biệt. Bộ điều khiển vẫn tự kiểm tra lại:

- Target còn tồn tại trong scene hiện tại.
- Target đang active.
- Tọa độ mục tiêu hợp lệ.
- Khoảng cách từ điểm chân đến điểm thao tác không quá 0.75 m.
- Nhân vật đang được đỡ.
- Không có action khác đang chiếm quyền.

Target có thể từng hợp lệ khi gợi ý được vẽ nhưng đã bị vô hiệu ở tick hiện tại. Dòng chữ “Nhấn để dùng” là thông tin trình bày, không phải giấy phép vĩnh viễn để thay đổi thế giới.

Ví dụ dùng mục tiêu ở y=0 để phép tính minh bạch. Dự án thật nên có interaction anchor riêng, khoảng cách thích hợp với tầm tay, điều kiện nhìn thấy và chính sách hướng quay nếu gameplay cần. Không thay vùng va chạm của thân bằng một vòng tròn khoảng cách rồi gọi nó là toàn bộ hệ tương tác.

### 7.2. Bản ghi action

Một action chứa:

- id cục bộ gồm scene và số thứ tự.
- targetId chốt ở lúc bắt đầu.
- startTick, commitTick, endTick.
- committed để biết kết quả đã được tạo hay chưa.

Bắt đầu tại s thì commit dự kiến ở `s+6`, kết thúc ở `s+15`. Giai đoạn chuẩn bị 120 ms giúp người chơi đọc động tác; toàn chu kỳ dài 300 ms theo dữ liệu bài. Việc tăng `uses` diễn ra duy nhất ở hàm gameplay tại commit, không diễn ra ở cả animation event lẫn script tương tác.

Đổi targetId trong input giữa chừng không làm action nhảy sang vật mới. Khi action đã chọn van A, nó kiểm tra lại chính van A tại commit. Nếu cần cho người chơi retarget, phải thiết kế một bước hủy/khởi động hoặc một chính sách chuyển rõ ràng.

### 7.3. Hủy trước và sau commit có ý nghĩa khác nhau

| Sự kiện | Trước commit | Sau commit |
|---|---|---|
| Nhấn hủy | Kết thúc action, không tăng uses | Kết thúc hồi phục, giữ uses đã tăng |
| Nhảy được chấp nhận | Hủy chuẩn bị rồi nhảy | Kết thúc động tác, không hoàn tác kết quả |
| Mất nền | Hủy action, tiếp tục rơi | Dừng action, kết quả cũ vẫn tồn tại |
| Mục tiêu mất hiệu lực | Hủy trước khi tạo kết quả | Không tự hoàn tác giao dịch đã xong |
| UI chiếm input | Hủy và xóa lệnh chờ | Hủy hồi phục, không hoàn tác thế giới |

Một callback hoạt ảnh đến muộn chỉ được dùng làm tín hiệu trình bày hoặc phải được kiểm tra bằng token action hiện hành. Nó không có quyền tạo lại kết quả sau khi action cũ bị hủy. Ví dụ không dùng callback bất đồng bộ nên tránh được nhiều đường đua, nhưng khi gắn engine phải giữ nguyên ranh giới này.

`committed` bảo vệ đúng một bản ghi trong mô hình một actor, chạy đồng bộ. Nó không cung cấp giao dịch mạng, chống gói tin lặp, lưu game đúng-một-lần sau crash, hay id duy nhất cho nhiều người chơi. Khi có những yêu cầu đó, khóa giao dịch và bộ thẩm quyền thế giới phải được thiết kế ở tầng tương ứng.

## 8. Ví dụ hoàn chỉnh — dùng van nước trong khu vườn

### 8.1. Dữ kiện và kết quả cần có

Thế giới một chiều ngang có hai biên x=0 và x=12 m; nền y=0. Nhân vật bắt đầu ở (2,0), đứng yên, nhìn sang phải. Van A ở (2.5,0), đang active, uses=0. Bảng B ở (8,0) là mục tiêu xa hơn. Các đại lượng chuyển động và thời gian đúng như phần 5–7.

Chuỗi điều khiển minh họa:

1. Từ tick 0 đến hết tick 15, giữ interact với van A.
2. Từ tick 16, giữ jump trong 100 tick.
3. Trục ngang bằng 0 trong toàn bộ ca.

Kết quả phải có đúng một start tại 0, một commit tại 6, một end tại 15; sau đó một jump tại 16 và một land tại 45 theo motor rời rạc của bài. Giữ nút không khởi động action lần hai và không auto-hop. Kết thúc 116 tick, nhân vật vẫn ở x=2, y=0, van uses=1, locomotion idle. Sản phẩm bàn giao là toàn bộ chương trình ở mục 9, kèm event trace và snapshot này; chạy một tệp duy nhất phải tái tạo bảng đầu ra ở mục 9.1, không cần engine hay dữ liệu bên ngoài.

### 8.2. Lý do thiết kế

**Chọn code-driven làm nguồn chuyển động.** Nhờ vậy cùng command log có thể chạy không cần hình. Khi thay animation, luật nhảy và số lần dùng van không đổi. Chi phí là phải làm chân khớp tốc độ thực bằng công cụ trình bày thích hợp; bài không giải quyết trượt chân bằng cách cho clip ghi lại thân.

**Khóa target khi bắt đầu.** Điều này ngăn một target gần hơn xuất hiện giữa chừng khiến bàn tay đang hướng van A lại tác động bảng B. Mặt khác, mục tiêu bị xóa sẽ làm action hủy thay vì tự tìm vật khác; UI cần cho người chơi hiểu lý do.

**Chốt kết quả ở gameplay tick.** Không phụ thuộc frame có được vẽ hay một clip có bị cắt. Nếu game muốn thời điểm commit khớp một marker nhập từ animation, có thể dùng marker làm dữ liệu thời gian của hành động, nhưng một tầng vẫn phải có quyền quyết định duy nhất và kiểm tra token.

**Cho hủy trước commit thắng ngay tick biên.** Điều này tạo hợp đồng kiểm thử rõ: cancel ở tick 6 vẫn không dùng van. Đổi sang commit-thắng là một thiết kế khác, không phải đổi vị trí một câu lệnh không đáng kể.

**Dùng ngưỡng/epsilon đúng chỗ.** Deadzone chống nhiễu cần điều chỉnh theo cảm giác input; epsilon nền chỉ sửa sai số số học rất nhỏ. Hai số phục vụ hai mục đích, không thể dùng một epsilon cực lớn để che lỗi va chạm.

### 8.3. Những nhánh ngoại lệ phải quan sát được

- Mục tiêu hết active ở tick 5: phát cancel, không commit.
- Nền biến mất: action hủy và thân rơi; không đứng treo vì đang phát clip.
- Jump và interact đến cùng tick: chỉ jump được chấp nhận.
- Cancel đến đúng tick commit: không tăng uses.
- Cancel sau commit: uses giữ nguyên, chỉ action kết thúc.
- Scene đổi mà state cũ còn bị gọi: từ chối trước khi sửa state; caller phải tạo vòng đời mới.

Với mỗi nhánh, log nên có tick, id hành động, lý do và trạng thái đã commit hay chưa. Log không cần chứa toàn bộ dữ liệu tài khoản hoặc thông tin riêng của người chơi. Một ring buffer hữu hạn là lựa chọn tốt hơn ghi từng frame mãi vào bộ nhớ.

## 9. Chương trình JavaScript tự chứa và kiểm thử

Sao chép toàn bộ block dưới vào một tệp JavaScript UTF-8, chạy bằng Node.js có hỗ trợ các cú pháp JavaScript hiện đại đang dùng. Không cần package ngoài, engine, mạng hoặc tài nguyên âm thanh/hình ảnh. Kết quả là mô hình luật và số học, không phải màn chơi được render.

`makeState` tạo state nội bộ; không đưa snapshot không tin cậy từ mạng hoặc file save trực tiếp vào `step`. Thế giới phải ổn định trong suốt một lần gọi; những thay đổi từ hệ khác cần được xếp thứ tự tại ranh giới tick. Các fixture kiểm thử buffer có chủ ý gán trạng thái đáp đất giả lập để cô lập luật, và được chú thích ngay trong code.

```js
"use strict";

const C = Object.freeze({
  H: 0.02, MAX_SPEED: 3, ACCEL: 15, BRAKE: 20,
  GRAVITY: 15, JUMP_SPEED: 4.5, X_MIN: 0, X_MAX: 12,
  DEADZONE: 0.1, MOVING_EPS: 0.02,
  COYOTE: 4, BUFFER: 5, WINDUP: 6, TOTAL: 15, RANGE: 0.75,
  FLOOR_EPS: 1e-10
});
const finite = Number.isFinite;
const clamp = (n, lo, hi) => Math.min(hi, Math.max(lo, n));
function toward(n, goal, amount) {
  return n < goal ? Math.min(n + amount, goal) : Math.max(n - amount, goal);
}
function makeWorld(scene = "garden-1") {
  if (typeof scene !== "string" || !scene) throw new Error("scene");
  return {scene, floor: true, targets: new Map([
    ["valve-A", {x: 2.5, y: 0, active: true, uses: 0}],
    ["board-B", {x: 8, y: 0, active: true, uses: 0}]
  ])};
}
function makeState(world, options = {}) {
  const o = {x: 2, y: 0, vx: 0, vy: 0, grounded: true, ...options};
  if (![o.x, o.y, o.vx, o.vy].every(finite)
      || o.x < C.X_MIN || o.x > C.X_MAX
      || typeof o.grounded !== "boolean"
      || (o.grounded && (o.y !== 0 || o.vy !== 0 || !world.floor))) {
    throw new Error("initial state");
  }
  return {
    scene: world.scene, tick: 0, x: o.x, y: o.y, vx: o.vx, vy: o.vy,
    grounded: o.grounded, facing: 1,
    lastGroundTick: o.grounded ? 0 : null,
    jumpUntil: null, jumpSpent: false,
    action: null, nextAction: 1,
    prev: {jumpDown: false, interactDown: false, cancelDown: false},
    locomotion: o.grounded ? "idle" : "air",
    visual: o.grounded ? "idle" : "fall", actualVx: 0
  };
}
function command(raw = {}) {
  const r = {
    axis: 0, jumpDown: false, interactDown: false,
    cancelDown: false, uiBlocked: false, targetId: null, ...raw
  };
  if (!finite(r.axis)
      || !["jumpDown", "interactDown", "cancelDown", "uiBlocked"]
        .every(k => typeof r[k] === "boolean")
      || !(r.targetId === null || typeof r.targetId === "string")) {
    throw new Error("input");
  }
  r.axis = Math.abs(r.axis) < C.DEADZONE ? 0 : clamp(r.axis, -1, 1);
  return r;
}
function eligible(s, world, id) {
  const q = typeof id === "string" ? world.targets.get(id) : null;
  return Boolean(q && q.active === true && finite(q.x) && finite(q.y)
    && Math.hypot(s.x - q.x, s.y - q.y) <= C.RANGE + 1e-12);
}
function step(s, world, raw = {}) {
  // Lỗi input, clock và scene được phát hiện trước mutation.
  // State nội bộ chỉ do controller tạo/sửa; không nhận snapshot tùy ý từ bên ngoài.
  const r = command(raw);
  if (s.scene !== world.scene || typeof world.floor !== "boolean"
      || !(world.targets instanceof Map)
      || !Number.isSafeInteger(s.tick) || s.tick < 0
      || s.tick > Number.MAX_SAFE_INTEGER - 100) {
    throw new Error("world or clock");
  }
  const t = s.tick;
  const events = [];
  const emit = (type, extra = {}) => events.push({tick: t, type, ...extra});
  const cancel = reason => {
    if (s.action) {
      emit("cancel", {id: s.action.id, committed: s.action.committed, reason});
      s.action = null;
    }
  };
  const edges = {
    jump: r.jumpDown && !s.prev.jumpDown,
    interact: r.interactDown && !s.prev.interactDown,
    cancel: r.cancelDown && !s.prev.cancelDown
  };
  s.prev = {
    jumpDown: r.jumpDown, interactDown: r.interactDown, cancelDown: r.cancelDown
  };
  const blocked = r.uiBlocked;
  const axis = blocked ? 0 : r.axis;

  // Phản hồi tiếp xúc từ tick trước không được coi là nền còn tồn tại mãi.
  if (s.grounded && !world.floor) s.grounded = false;
  if (s.grounded) {
    s.lastGroundTick = t;
    s.jumpSpent = false;
  }
  if (blocked || edges.cancel) {
    cancel(blocked ? "ui" : "button");
    s.jumpUntil = null;
  }
  if (!blocked && !edges.cancel && edges.jump) s.jumpUntil = t + C.BUFFER;
  if (s.jumpUntil !== null && t > s.jumpUntil) s.jumpUntil = null;
  if (s.action && !s.grounded) cancel("lost-ground");
  if (s.action && !s.action.committed
      && !eligible(s, world, s.action.targetId)) cancel("target-invalid");

  const grace = s.lastGroundTick !== null
    && t - s.lastGroundTick >= 0 && t - s.lastGroundTick <= C.COYOTE;
  const jumpAllowed = !s.jumpSpent && (s.grounded || grace);
  let jumped = false;
  if (!blocked && !edges.cancel && s.jumpUntil !== null && jumpAllowed) {
    cancel("jump");
    s.vy = C.JUMP_SPEED;
    s.grounded = false;
    s.jumpSpent = true;
    s.lastGroundTick = null;
    s.jumpUntil = null;
    jumped = true;
    emit("jump");
  }

  if (!blocked && !edges.cancel && edges.interact && !jumped) {
    if (s.action) emit("reject-interact", {reason: "busy"});
    else if (!s.grounded) emit("reject-interact", {reason: "air"});
    else if (!eligible(s, world, r.targetId)) {
      emit("reject-interact", {reason: "target"});
    } else {
      if (!Number.isSafeInteger(s.nextAction)
          || s.nextAction >= Number.MAX_SAFE_INTEGER) {
        throw new Error("action counter");
      }
      s.action = {
        id: s.scene + ":" + s.nextAction++,
        targetId: r.targetId, startTick: t,
        commitTick: t + C.WINDUP, endTick: t + C.TOTAL,
        committed: false
      };
      s.vx = 0; // Chính sách arcade: trồng chân khi bắt đầu tương tác.
      emit("start", {id: s.action.id, target: r.targetId});
    }
  }
  const a = s.action;
  if (a && !a.committed && t >= a.commitTick) {
    if (s.grounded && eligible(s, world, a.targetId)) {
      const q = world.targets.get(a.targetId);
      if (!Number.isSafeInteger(q.uses) || q.uses < 0
          || q.uses === Number.MAX_SAFE_INTEGER) {
        cancel("target-data");
      } else {
        q.uses += 1; // Giao dịch đồng bộ duy nhất trong mô hình một actor.
        a.committed = true;
        emit("commit", {id: a.id, target: a.targetId, uses: q.uses});
      }
    } else cancel("commit-invalid");
  }
  if (s.action && t >= s.action.endTick) {
    emit("end", {id: s.action.id});
    s.action = null;
  }

  const oldX = s.x;
  const beforePhysicsGrounded = s.grounded;
  if (s.action) s.vx = 0;
  else {
    const rate = axis === 0 ? C.BRAKE : C.ACCEL;
    s.vx = toward(s.vx, axis * C.MAX_SPEED, rate * C.H);
    if (axis !== 0) s.facing = axis > 0 ? 1 : -1;
  }
  if (!s.grounded) s.vy -= C.GRAVITY * C.H;
  else s.vy = 0;
  const requestedX = s.x + s.vx * C.H;
  s.x = clamp(requestedX, C.X_MIN, C.X_MAX);
  if (s.x !== requestedX) s.vx = 0;
  s.actualVx = (s.x - oldX) / C.H;
  s.y += s.vy * C.H;
  if (world.floor && s.y <= C.FLOOR_EPS && s.vy <= 0) {
    s.y = 0;
    s.vy = 0;
    s.grounded = true;
    s.jumpSpent = false;
    s.lastGroundTick = t + 1;
    if (!beforePhysicsGrounded) {
      events.push({tick: t + 1, type: "land"});
    }
  } else s.grounded = false;

  const moving = Math.abs(s.actualVx) > C.MOVING_EPS;
  s.locomotion = s.grounded ? (moving ? "move" : "idle") : "air";
  s.visual = s.action ? "interact"
    : !s.grounded ? (s.vy > 0 ? "rise" : "fall")
    : moving ? "walk" : "idle";
  s.tick = t + 1;
  return events;
}

let checks = 0;
function ok(value, label = "") {
  checks++;
  if (!value) throw new Error("FAIL " + label);
}
function near(a, b, label = "") {
  ok(Math.abs(a - b) < 1e-9, label + " " + a + " vs " + b);
}
function rejects(f, label = "") {
  let threw = false;
  try { f(); } catch (_) { threw = true; }
  ok(threw, label);
}
const count = (events, type) => events.filter(e => e.type === type).length;
function run(s, w, n, raw = {}) {
  const result = [];
  for (let i = 0; i < n; i++) {
    result.push(...step(s, w, typeof raw === "function" ? raw(i) : raw));
  }
  return result;
}
function snapshot(s, w) {
  return JSON.stringify({s, targets: [...w.targets]});
}

// Gia tốc 10 tick: 0.3, 0.6, ... 3 m/s.
{
  const w = makeWorld(), s = makeState(w);
  run(s, w, 10, {axis: 1});
  near(s.vx, 3); near(s.x, 2.33); ok(s.locomotion === "move");
  run(s, w, 8);
  near(s.vx, 0); near(s.x, 2.526); ok(s.visual === "idle");
}
// Giữ nút không tạo auto-hop; một xung nhảy chỉ được dùng một lần.
{
  const w = makeWorld(), s = makeState(w);
  const ev = run(s, w, 100, {jumpDown: true});
  ok(count(ev, "jump") === 1); ok(count(ev, "land") === 1);
  ok(s.grounded); near(s.y, 0);
  step(s, w, {});
  ok(count(step(s, w, {jumpDown: true}), "jump") === 1);
}
// Buffer trước tiếp đất: đáp đất cuối tick 0, nhảy đầu tick 1.
{
  const w = makeWorld(), s = makeState(w, {y: 0.01, vy: -1, grounded: false});
  const ev0 = step(s, w, {jumpDown: true});
  ok(count(ev0, "jump") === 0); ok(count(ev0, "land") === 1);
  const ev1 = step(s, w, {jumpDown: true});
  ok(count(ev1, "jump") === 1); near(s.y, 0.084);
}
// Coyote bao gồm biên 4 tick nhưng không bao gồm tick 5.
for (const delay of [4, 5]) {
  const w = makeWorld(), s = makeState(w);
  w.floor = false;
  run(s, w, delay);
  const ev = step(s, w, {jumpDown: true});
  ok(count(ev, "jump") === (delay === 4 ? 1 : 0), "coyote");
}
// Buffer biên 5 tick; chỉ fixture mới dùng trực tiếp dữ liệu tạm.
for (const landedAt of [5, 6]) {
  const w = makeWorld(), s = makeState(w, {y: 10, grounded: false});
  step(s, w, {jumpDown: true});
  while (s.tick < landedAt) step(s, w, {jumpDown: true});
  s.y = 0; s.vy = 0; s.grounded = true; // Giả lập motor đã báo tiếp đất.
  const ev = step(s, w, {jumpDown: true});
  ok(count(ev, "jump") === (landedAt === 5 ? 1 : 0), "buffer age");
}
// Jump thắng interact ở cùng tick.
{
  const w = makeWorld(), s = makeState(w);
  const ev = step(s, w, {jumpDown: true, interactDown: true, targetId: "valve-A"});
  ok(count(ev, "jump") === 1); ok(count(ev, "start") === 0);
}
// Mốc commit và kết thúc; giữ interact không tự khởi động lần hai.
{
  const w = makeWorld(), s = makeState(w);
  const ev = run(s, w, 30, {interactDown: true, targetId: "valve-A", axis: 1});
  ok(count(ev, "start") === 1);
  ok(count(ev, "commit") === 1); ok(count(ev, "end") === 1);
  ok(ev.find(e => e.type === "commit").tick === 6);
  ok(ev.find(e => e.type === "end").tick === 15);
  ok(w.targets.get("valve-A").uses === 1);
  ok(s.action === null);
}
// Hủy trước commit, đúng tick commit và sau commit.
for (const at of [5, 6, 7]) {
  const w = makeWorld(), s = makeState(w);
  run(s, w, at, {interactDown: true, targetId: "valve-A"});
  const ev = step(s, w, {cancelDown: true});
  ok(count(ev, "cancel") === 1);
  ok(w.targets.get("valve-A").uses === (at > 6 ? 1 : 0));
  ok(s.action === null);
}
// Mất mục tiêu/nền; UI không để lệnh đang giữ nổ lại khi đóng.
{
  const w = makeWorld(), s = makeState(w);
  step(s, w, {interactDown: true, targetId: "valve-A"});
  w.targets.get("valve-A").active = false;
  ok(count(step(s, w), "cancel") === 1);
  ok(w.targets.get("valve-A").uses === 0);
}
{
  const w = makeWorld(), s = makeState(w);
  step(s, w, {interactDown: true, targetId: "valve-A"});
  w.floor = false;
  ok(count(step(s, w), "cancel") === 1);
  ok(!s.grounded); ok(s.y < 0);
}
{
  const w = makeWorld(), s = makeState(w);
  step(s, w, {uiBlocked: true, jumpDown: true});
  ok(count(step(s, w, {jumpDown: true}), "jump") === 0);
  step(s, w);
  ok(count(step(s, w, {jumpDown: true}), "jump") === 1);
}
// Hướng chặn ở biên: ý định khác tốc độ dịch chuyển thực.
{
  const w = makeWorld(), s = makeState(w, {x: 12});
  step(s, w, {axis: 1});
  near(s.actualVx, 0); ok(s.visual === "idle");
}
// Dữ liệu lỗi/scene cũ bị từ chối; state không dùng tiếp sau lỗi clock/scene.
{
  const w = makeWorld(), s = makeState(w);
  const before = snapshot(s, w);
  rejects(() => step(s, w, {axis: NaN}), "nan");
  ok(snapshot(s, w) === before);
  rejects(() => step(s, w, {jumpDown: 1}), "boolean");
  ok(snapshot(s, w) === before);
  w.scene = "garden-2";
  const old = snapshot(s, w);
  rejects(() => step(s, w), "scene");
  ok(snapshot(s, w) === old);
}
// Hai lần phát cùng command log cho cùng kết quả.
function replay() {
  const w = makeWorld(), s = makeState(w);
  const all = [];
  for (let i = 0; i < 240; i++) {
    all.push(...step(s, w, {
      axis: i < 10 ? 1 : i < 20 ? 0 : i < 90 ? -1 : 0,
      jumpDown: i >= 30 && i < 36,
      interactDown: i >= 200, targetId: "valve-A"
    }));
    ok(finite(s.x) && finite(s.y) && finite(s.vx) && finite(s.vy));
    ok(s.x >= C.X_MIN && s.x <= C.X_MAX);
    ok(["idle", "move", "air"].includes(s.locomotion));
    ok(!s.grounded || (s.y === 0 && s.vy === 0));
    ok(!(s.action && !s.grounded));
  }
  return JSON.stringify({state: s, targets: [...w.targets], events: all});
}
ok(replay() === replay(), "same command log");

// Ca minh họa: tương tác, sau đó nhảy, giữ nút và đáp đất.
const demoWorld = makeWorld(), demoState = makeState(demoWorld);
const demoEvents = [];
demoEvents.push(...run(demoState, demoWorld, 16,
  {interactDown: true, targetId: "valve-A"}));
demoEvents.push(...run(demoState, demoWorld, 100, {jumpDown: true}));
console.log(JSON.stringify({
  checks,
  events: demoEvents,
  targetUses: demoWorld.targets.get("valve-A").uses,
  final: {tick: demoState.tick, x: demoState.x, y: demoState.y,
    locomotion: demoState.locomotion, visual: demoState.visual}
}, null, 2));

```

### 9.1. Đọc đầu ra thay vì chỉ nhìn chữ PASS

Ở môi trường Node.js dùng để kiểm tra bài, bộ test trong block hoàn tất với `checks=2453`. Ca minh họa sau bộ test cho chuỗi sự kiện:

| Tick | Thời điểm mô phỏng | Sự kiện | Ý nghĩa |
|---|---:|---|---|
| 0 | 0 s | start, id garden-1:1 | Bắt đầu thao tác van A |
| 6 | 0.12 s | commit, uses=1 | Kết quả thế giới được xác nhận |
| 15 | 0.30 s | end | Hết khóa hành động |
| 16 | 0.32 s | jump | Một lần nhảy được nhận |
| 45 | 0.90 s | land | Motor phẳng xác nhận tiếp đất |
| 116 | 2.32 s | snapshot cuối | x=2, y=0, idle, uses=1 |

`checks` là số lần gọi assertion trong bộ test, không phải số người đã chơi thử, số ca tiếp xúc của engine hay điểm chất lượng tuyệt đối. Các vòng lặp replay kiểm tra nhiều bất biến lặp lại theo tick. Việc có nhiều checks không thay thế việc chọn đúng những ranh giới cần kiểm tra.

Hai lần chạy command log giống nhau trong cùng mô hình cho cùng kết quả đã được kiểm tra. Điều đó chưa chứng minh đồng bộ bit giữa hai kiến trúc CPU, một engine khác, hay rollback mạng. Chương trình không gọi engine physics và không đo độ trễ từ thiết bị input đến hình hiển thị.

### 9.2. Các quyết định đáng chú ý trong code

`command` chặn NaN và dạng nút sai trước khi thay state. Clamp trục đầu vào hữu hạn về khoảng [-1,1] là chính sách chấp nhận input analog quá biên; NaN không được clamp thành “một hướng nào đó”. Các field state nội bộ và dữ liệu va chạm thật vẫn cần được quản lý bằng hợp đồng riêng khi phát triển sản phẩm.

`prev` được cập nhật bằng mức thô, kể cả khi UI chặn. Vì thế đóng giao diện không tự biến một mức giữ thành cạnh nhấn. Tuy nhiên điều này chỉ đúng khi tick thực sự được gọi; trường hợp pause hoàn toàn phải xử lý ở bộ nối như phần 3 đã nêu.

`action.targetId` không bị thay bởi targetId mới trong input. Nhánh kiểm tra target-invalid trước commit sẽ hủy sớm nếu vật không còn hợp lệ. Sau commit, việc vật hết active không tự “hoàn tiền” hoặc lùi thế giới về trước, vì rollback kết quả không thuộc trách nhiệm của một clip.

`s.actualVx` được tính từ quãng đường thực. Khi biên cắt một phần bước, nhãn walk có thể còn một tick với tốc độ trung bình nhỏ. Đây là dữ liệu đúng của khoảng vừa mô phỏng. Nếu muốn bộ chọn hình không nhấp nháy, có thể thêm hysteresis ở tầng trình bày, nhưng không được sửa dữ liệu motor để hợp thức hóa hình.

`FLOOR_EPS` là một dung sai số học có đơn vị độ dài. Nó rất nhỏ so với kích thước khu vườn, và chỉ áp dụng lúc đang đi xuống. Không biến nó thành khoảng snap lớn để che việc tốc độ quá cao xuyên qua nhiều vật thể. Mô hình không có trần hay nền một chiều, nên không cung cấp bảo đảm liên quan đến chúng.

Mảng events được tạo mới cho từng tick. Vòng demo chỉ thu một chuỗi ngắn có giới hạn. Nếu một trò chơi lưu mọi sự kiện của cả buổi chạy, phần lưu trữ đó phải có giới hạn hoặc cơ chế ghi ra ngoài hợp lý; code mẫu không phải giấy phép tăng bộ nhớ không ngừng.

## 10. Chuyển từ mô hình sang engine mà không tạo hai motor

### 10.1. Giữ hợp đồng, thay cơ chế di chuyển

Không gắn nguyên hàm `step` vào một CharacterBody rồi đồng thời gọi motor của engine. Hàm hiện tại đã tự tích phân vị trí và sửa tiếp xúc nền. Dùng cả hai sẽ di chuyển thân hai lần hoặc khiến một hệ xóa kết quả của hệ kia.

Một cách tách khi tích hợp:

1. **Thu nhận input:** đổi sự kiện thiết bị thành command theo tick; xử lý quyền GUI/focus và lưu cạnh ngắn.
2. **Quyết định:** dùng snapshot tiếp xúc hợp lệ để kiểm tra yêu cầu nhảy và action; tính vận tốc/ý định.
3. **Motor engine:** thực hiện một lần chuyển động, giải tiếp xúc.
4. **Hoàn tất tick:** ghi grounded, vận tốc thực, land và các nhãn suy ra; lưu snapshot cho tick kế tiếp.
5. **Trình bày:** nhận snapshot/sự kiện, chọn clip, âm thanh và gợi ý. Không lén ghi lại thân.

Nếu thay thứ tự commit sang sau motor, hãy cập nhật cả bảng ưu tiên, event tick, kỳ vọng test và cách hủy khi rời nền. Không thể khẳng định “không đổi gameplay” chỉ vì các tên hàm vẫn giống nhau.

### 10.2. Đơn vị và dấu trục phải được đổi một lần

Bài dùng y hướng lên, còn một hệ 2D màn hình thường dùng y hướng xuống. Nếu chọn q=100 pixel/m cho ví dụ, bản đồ tọa độ là:

\[
x_\mathrm{pixel}=q\,x_\mathrm{model},\qquad
y_\mathrm{pixel}=-q\,y_\mathrm{model}
\]

Vận tốc cũng đổi cùng tỷ lệ và dấu. Nhảy 4.5 m/s lên tương ứng -450 pixel/s theo quy ước đó; gia tốc xuống có dấu dương trên trục y màn hình. Không chỉ đổi position mà quên đổi velocity, range, epsilon hoặc anchor tương tác. Điểm gốc thế giới và vị trí spawn có thể thêm một offset riêng.

Trong Godot 4.5, `CharacterBody2D` cung cấp `velocity`, `move_and_slide()` và truy vấn tiếp xúc như `is_on_floor()`; phản hồi sàn liên quan đến lần chạy motor gần nhất. `move_and_slide()` đã xử lý timestep cho vận tốc, nên không nhân vận tốc với delta thêm lần nữa khi truyền theo API này. Chọn đúng đơn vị và cách dùng API, không sao chép công thức tích phân vị trí của mẫu vào bên cạnh motor. [CharacterBody2D](https://docs.godotengine.org/en/4.5/classes/class_characterbody2d.html), [Physics introduction](https://docs.godotengine.org/en/4.5/tutorials/physics/physics_introduction.html).

Khi chuyển từ 50 Hz của bài sang tần số khác, giữ số giây hay giữ số tick là quyết định cần công bố. Trong Godot, `_process` và `_physics_process` có nhịp khác nhau; phần gắn với tương tác vật lý nên được bố trí theo nhịp physics phù hợp. Việc render chậm không được tự đổi một buffer nhảy 100 ms thành 100 frame hiển thị. [Idle and Physics Processing](https://docs.godotengine.org/en/4.5/tutorials/scripting/idle_and_physics_processing.html).

### 10.3. Query mục tiêu và hoạt ảnh chỉ là các bộ nối

Một vùng như `Area2D` có thể giúp quản lý danh sách vật trong vùng, nhưng overlap chỉ là ứng viên. Trước khi commit vẫn cần kiểm tra hiệu lực, khoảng cách/điều kiện gameplay và vòng đời đối tượng. Phải chọn collision layer/mask và theo dõi đối tượng ra khỏi vùng hoặc bị xóa; không giữ một con trỏ đã hết hiệu lực chỉ vì từng có tín hiệu enter. [Area2D](https://docs.godotengine.org/en/4.5/classes/class_area2d.html).

Ở tầng hoạt ảnh, một animation tree có thể pha trộn và chuyển giữa các clip. Trong Godot 4.5, `AnimationTree` sử dụng animation từ `AnimationPlayer` và có các cấu trúc chuyển/pha trộn. Nó phù hợp để trình bày snapshot điều khiển; điều đó không làm nó tự trở thành thẩm quyền của giao dịch dùng van. Chọn một đường gửi kết quả, tránh đồng thời để animation method track và controller đều tăng uses. [Using AnimationTree](https://docs.godotengine.org/en/4.5/tutorials/animation/animation_tree.html).

Nếu cần root motion, bài toán thay đổi: animation có thể đề xuất một delta chuyển động, nhưng motor vẫn phải giải va chạm và một bộ điều phối vẫn quyết định quyền ghi. Không giữ nguyên motor code-driven rồi cộng root delta thêm vào như “một chút cho đẹp”.

### 10.4. Pause, scene và thiết bị khác

Tạo state mới khi đổi scene hoặc respawn là một phần của vòng đời, không chỉ là đặt x/y. Cần xử lý action cũ, buffer, mức nút trước đó, quyền nhảy, references mục tiêu và feedback đang chờ. Với callback bất đồng bộ, id scene/actor-incarnation giúp bỏ kết quả thuộc vòng đời cũ; một số thứ tự bắt đầu lại từ 1 không đủ cho cả thế giới nhiều actor.

Ví dụ chỉ dùng id `scene:counter` cục bộ. Nếu respawn trong cùng scene và còn tác vụ cũ chưa dọn, phải thêm generation cho lần spawn hoặc cấp id duy nhất ở tầng quản lý. Không coi id mẫu là khóa cơ sở dữ liệu toàn cục.

Với tay cầm, bàn phím hoặc cảm ứng, cần thử lại deadzone, tốc độ đảo hướng, thời gian giữ và cách remap. Một lựa chọn hỗ trợ như auto-hop phải là tính năng có chính sách và cài đặt rõ, không phải lỗi vì dùng mức giữ thay cạnh. Nếu thay nhấn lặp bằng chế độ giữ để hỗ trợ người chơi, hãy thêm test bảo đảm chỉ phát hành động theo chu kỳ được thiết kế và không vượt ranh giới commit.

## 11. Lỗi thường gặp và cách sửa

Khi gặp lỗi, ghi một trace ngắn gồm:

- Tick, input thô, input đã qua cổng UI, cạnh nhấn đã tạo.
- Grounded trước/sau motor và tick nền gần nhất.
- Buffer còn hạn đến đâu, jumpSpent có đang chặn hay không.
- Action id, targetId, tick commit/end, committed và lý do hủy.
- Vận tốc yêu cầu, dịch chuyển thực và visual được chọn.

Một dòng `state=idle` là quá ít để giải thích vì sao không nhảy. Có thể buffer hết hạn, không có quyền, input bị UI nhận, hoặc motor thật chưa báo nền. Cần xác định lớp nào không giữ hợp đồng trước khi tăng cửa sổ nhảy lên một giá trị rất lớn.

| Triệu chứng | Nguyên nhân có thể kiểm chứng | Cách xử lý trong phạm vi thiết kế |
|---|---|---|
| Giữ nút bay lên hoặc tự nhảy liên tục | Mỗi tick dùng mức giữ như một cạnh mới | Tạo cạnh hoặc tiêu thụ yêu cầu có id; kiểm tra 100 tick giữ |
| Nhấn trước lúc đáp không có tác dụng | Không có buffer hoặc input ngắn đã mất ở adapter | Lưu cạnh đến tick nhận; ghi hạn theo tick/giây |
| Rời mép không bao giờ nhảy được | Grounded cũ bị xóa nhưng không lưu thời điểm được đỡ | Lưu lastGroundTick; kiểm tra đúng hai phía biên |
| Có thể nhảy đôi sau khi vừa nhảy | Grace còn hiệu lực và không tiêu thụ ngân sách | Đặt jumpSpent, xóa grace/yêu cầu ngay lúc nhận nhảy |
| Clip idle hiện giữa không trung | Animator tự đặt state theo timer | Dùng phản hồi motor cho grounded; clip chỉ trình bày |
| Nhân vật đi bộ tại chỗ ở biên | Dùng axis hoặc vx đích chọn walk | Xem actual displacement; thêm hình đẩy riêng nếu muốn |
| Nhân vật đứng treo khi tương tác | Nhánh action bỏ qua toàn bộ physics | Chỉ khóa phần được phép; vẫn xác nhận nền và trọng lực |
| Van được dùng hai lần | Hai nơi cùng tạo kết quả hoặc commit không có cờ | Một thẩm quyền commit; bảo vệ bản ghi action |
| Hủy nhưng van vẫn đổi trước commit | Xét commit trước cancel hoặc callback cũ còn chạy | Công bố thứ tự; kiểm tra token và test đúng tick biên |
| UI đóng xong nhân vật tự nhảy | Input tích lũy hoặc prev không đồng bộ lúc pause | Xóa hàng đợi gameplay, thu lại mức nút khi resume |
| Dùng nhầm vật bên cạnh | Target live trong input ghi đè target action | Chốt targetId; revalidate đúng mục tiêu đã chốt |
| Sau đổi scene vẫn có feedback cũ | Thiếu vòng đời/cancel hoặc nhận callback cũ | Dọn owner, gắn generation và bỏ kết quả cũ |
| Vận tốc lạ khi đổi FPS | Trộn delta render và fixed hoặc nhân delta hai lần | Kiểm tra đơn vị và tần số; chỉ một motor |
| Rơi rồi đáp chậm một tick rất nhỏ | Sai số gần y=0 hoặc phân loại tiếp xúc | Dùng dung sai có đơn vị và test n=29; không nới snap tùy tiện |

Không phải mọi triệu chứng đều do đúng một nguyên nhân trong bảng. Mục “có thể kiểm chứng” nghĩa là phải nhìn trace hoặc viết ca tái hiện để xác nhận trước khi sửa. Với engine thật, cấu hình collider, nền một chiều, thứ tự callback và scale cũng có thể làm phản hồi khác mô hình.

## 12. Bài thực hành

Các bài độc lập, không mang state cuối bài trước sang bài sau. Dùng đúng H, tham số và thứ tự của code ở mục 9, trừ khi đề yêu cầu thay đổi. Dữ kiện sau đây là giả lập của bài, không phải số đo engine.

### Bài 1 — Tăng tốc rồi hãm

Tạo world và state mặc định. Chạy 10 tick với axis=1, không nhấn nút nào; sau đó chạy 8 tick axis=0. Tính vx và x ở hai mốc, trạng thái locomotion/visual ở mốc cuối. Nêu vì sao nhân vật vẫn đi thêm khi đã thả trục.

Đầu ra cần có hai hàng số và tổng quãng đường hãm. Viết assertion có dung sai cho số thực.

### Bài 2 — Quỹ đạo nhảy rời rạc

Bắt đầu tại y=0, vy=0, grounded=true; nhấn jump ở tick 0 rồi giữ. Không có input ngang hoặc action. Tính vy/y sau 5 bước motor đầu của lần nhảy, độ cao cực đại theo dãy rời rạc và bước tiếp đất. So sánh với độ cao của nghiệm liên tục dùng cùng tốc độ nhảy và trọng lực.

Đầu ra cần giải thích vì sao hai độ cao khác nhau, và vì sao giữ nút 100 tick không tạo thêm một lần nhảy.

### Bài 3 — Hai cửa sổ, hai biên

Dùng các fixture độc lập:

- A: lastGroundTick=0, tick hiện tại=4, đang trên không, jumpSpent=false, có một yêu cầu mới.
- B: như A nhưng tick=5.
- C: đang trên đất tại tick=5; yêu cầu được ghi từ tick 0, không có cạnh mới.
- D: như C nhưng tick=6.
- E: như A nhưng jumpSpent=true.

Cho biết trường hợp nào được nhảy. Giả sử dữ liệu nội bộ khác hợp lệ và không có UI, cancel hoặc action. Chỉ mô tả luật ở đầu tick, không cần dựng một nền hình học mới.

### Bài 4 — Hủy tại ranh giới xác nhận

Mỗi ca tạo world/state mới và bắt đầu dùng valve-A ở tick 0. Sau đó giữ interact, không di chuyển. Ca A hủy ở tick 5, B hủy ở tick 6, C hủy ở tick 7. Với mỗi ca, xác định uses cuối tick hủy và committed trong sự kiện cancel.

Làm thêm hai ca độc lập: target hết active ở đầu tick 6; và nhảy được chấp nhận ở đầu tick 6. Nêu kết quả có khác cancel ở tick 6 hay không.

### Bài 5 — Biên ngang và hoạt ảnh

Ca A bắt đầu x=12, vx=0, đang trên đất; chạy một tick axis=1. Ca B bắt đầu x=11.997, vx=3, đang trên đất; cũng chạy một tick axis=1, rồi thêm một tick giống vậy. Các giá trị khác mặc định.

Tính x, vx lưu sau motor, actualVx và visual của từng tick. Nêu tại sao không được dùng vx lưu sau va chạm thay cho toàn bộ quãng đường tick vừa qua.

### Bài 6 — UI, cạnh nhấn và scene cũ

Bắt đầu world/state mặc định. Gửi lần lượt:

| Tick | uiBlocked | jumpDown | Các nút khác |
|---|---|---|---|
| 0 | true | true | false |
| 1 | false | true | false |
| 2 | false | false | false |
| 3 | false | true | false |

Tìm tick có jump và snapshot y/visual cuối tick 3. Sau đó, trong một fixture mới, thử axis=NaN và kiểm tra state không đổi. Tiếp tục đổi world.scene sang một giá trị mới rồi gọi state cũ; mô tả caller cần làm gì thay vì ép chạy tiếp.

Đầu ra cần có trace ngắn và các assertions cho cả lỗi dữ liệu và vòng đời. Không biến việc từ chối scene cũ thành thao tác “tự sửa tên scene” trên state cũ.

## 13. Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án và cách lập luận sau khi đã tự làm</summary>

### Bài 1

Sau 10 tick, vx=3 m/s, x=2.33 m. Tổng vận tốc dùng để dịch chuyển là 0.3+0.6+...+3=16.5 m/s qua các mẫu; nhân H cho quãng đường 0.33 m.

Khi thả trục, dãy vận tốc sau hãm là 2.6, 2.2, 1.8, 1.4, 1.0, 0.6, 0.2, 0. Tổng bằng 9.8; quãng đường hãm là 0.196 m. Sau 8 tick hãm, x=2.526 m, vx=0, grounded=true, locomotion idle và visual idle.

Lý do vẫn đi thêm là hãm có gia tốc hữu hạn. Nếu muốn dừng tức thì, phải thay chính sách chứ không sửa câu trả lời của tích phân.

### Bài 2

Sau bước n=5, vy=4.5−0.3×5=3 m/s; y=0.087×5−0.003×25=0.36 m. Cực đại rời rạc tại n=14 và n=15, y=0.63 m. Với epsilon nền của code, tiếp đất cuối bước thứ 29, tức 0.58 s sau lúc nhận nhảy ở tick 0.

Nghiệm liên tục có độ cao 4.5²/(2×15)=0.675 m. Mẫu giảm vận tốc trước khi cập nhật vị trí trong từng bước nên không có đúng quỹ đạo liên tục. Đây là sai khác phương pháp/tham số bước, không phải lỗi cần chữa bằng animator.

Giữ jumpDown=true chỉ có cạnh lúc tick 0. Sau khi tiêu thụ, buffer hết; tiếp đất không tự tạo cạnh nhấn. Nếu không nhả rồi nhấn lại, không có jump thứ hai.

### Bài 3

- A được nhảy: tuổi grace=4, nằm trên biên hợp lệ.
- B không được nhảy ở đầu tick đó: tuổi grace=5, quá 4.
- C được nhảy: yêu cầu tuổi 5 còn trong buffer và thân được đỡ.
- D không được nhảy: yêu cầu tuổi 6 đã hết hạn.
- E không được nhảy: ngân sách đã dùng, dù grace có vẻ còn.

Nếu B hoặc E vừa nhận một cạnh mới, yêu cầu của họ có thể được buffer để chờ một lần tiếp đất rất gần. “Không nhảy ở đầu tick này” khác với “hủy bỏ mọi yêu cầu tương lai”.

### Bài 4

| Ca hủy | uses | committed trong cancel | Lập luận |
|---|---:|---|---|
| Tick 5 | 0 | false | Chưa đến commit |
| Tick 6 | 0 | false | Cancel được xử lý trước nhánh commit cùng tick |
| Tick 7 | 1 | true | Commit đã xảy ra ở tick 6 |

Target hết active đầu tick 6 làm nhánh target-invalid hủy trước commit; uses=0. Jump được chấp nhận ở tick 6 cũng hủy action trước commit và dùng quyền nhảy; uses=0. Các ca cùng không tạo kết quả nhưng reason khác nhau, điều quan trọng khi đọc log.

Không hoàn tác uses=1 của ca hủy tick 7. Nếu thiết kế thật cần một hành vi đảo ngược, nó phải là giao dịch gameplay riêng có điều kiện, không phải việc xóa cờ committed.

### Bài 5

Ca A: x vẫn 12, vx được sửa về 0, actualVx=0, visual idle.

Ca B, tick đầu: bước yêu cầu muốn vượt biên; x được chặn ở 12, vx lưu=0. Dịch chuyển thực là 0.003 m nên actualVx=0.15 m/s, lớn hơn MOVING_EPS=0.02; visual walk.

Tick tiếp theo của B: tăng tốc đề xuất lại nhưng không còn khoảng trống; x=12, vx=0, actualVx=0, visual idle. Một tick walk trước đó không sai dữ liệu vì thực sự có dịch chuyển. Hysteresis trình bày có thể làm chuyển clip dịu hơn nếu cần.

### Bài 6

Tick 0 ghi mức jumpDown=true nhưng UI chặn nên không tạo yêu cầu. Tick 1 không có cạnh mới vì mức vẫn true. Tick 2 ghi mức false. Tick 3 mới có cạnh false→true và phát jump. Sau motor tick 3, vy=4.2 m/s, y=0.084 m, visual rise; tick state bằng 4.

axis=NaN bị từ chối trước mutation; snapshot bằng trước lời gọi lỗi. Sau khi đổi world.scene, state cũ không được chạy; tạo state/vòng đời mới từ spawn hợp lệ, dọn callback và input cũ. Không chỉ đổi một chuỗi scene để đi qua guard trong khi mang theo action/buffer cũ.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao axis khác 0 không đủ để kết luận nhân vật đang di chuyển?
2. Có thể dùng visual rise/fall để cấp lại quyền nhảy ở đỉnh không?
3. Buffer và grace lưu hai dữ kiện khác nhau nào?
4. Cancel đúng tick commit thắng hay thua trong bài, và dòng thứ tự nào tạo ra điều đó?
5. Vì sao targetId của action cần tách khỏi targetId đang được gợi ý?
6. Điều gì phải được dọn khi pause hoàn toàn hoặc thay scene?
7. Cần thay phần nào của code khi dùng motor va chạm của engine?
8. Các assertions và replay hiện tại chưa chứng minh được điều gì?

Một cách tự kiểm tra tốt là tự giải thích mỗi câu bằng một ca lỗi cụ thể, sau đó chỉ vào một dòng code hoặc một test có thể phân biệt đúng/sai. Nếu chỉ nhớ “nên dùng state machine” nhưng không giải thích được hủy ở tick 6, phần hợp đồng vẫn chưa rõ.

<details>
<summary>Mở đáp án tám câu hỏi tự kiểm tra</summary>

1. **Axis là ý định, không phải kết quả.** Biên ngang có thể chặn thân, hoặc action đang khóa di chuyển; dùng dịch chuyển thực sau motor để phân loại idle/move, và giữ input riêng nếu cần hình đẩy tường.
2. **Không cấp quyền từ hình rise/fall.** Đổi hình ở đỉnh chỉ phản ánh dấu vận tốc; quyền nhảy thuộc grounded/grace cùng jumpSpent. Nếu animator cấp lại quyền, một lần nhảy có thể thành nhảy đôi ngoài thiết kế.
3. **Buffer nhớ yêu cầu, grace nhớ tiếp xúc.** Buffer lưu hạn của cạnh nhấn gần nhất; grace lưu tick nền đỡ gần nhất. Có cả hai không có nghĩa được nhảy hai lần, vì một lần nhận nhảy tiêu thụ yêu cầu và ngân sách.
4. **Cancel thắng tại tick commit trong bài.** Nhánh blocked/cancel gọi cancel và xóa action trước khi chương trình lấy bản ghi action để xét commit. Đảo thứ tự sẽ đổi kết quả gameplay ở biên; phải sửa cả hợp đồng lẫn test nếu chủ ý đổi.
5. **Action cần giữ mục tiêu đã chốt.** Gợi ý có thể đổi theo vật mới đến gần, nhưng hành động đang chuẩn bị cho van A không được tự tác động bảng B. Kiểm tra lại hiệu lực/khoảng cách của chính target đã chốt trước khi commit.
6. **Dọn yêu cầu và quyền thuộc vòng đời cũ.** Khi pause hoàn toàn, xóa hàng đợi gameplay và đồng bộ mức nút lúc resume để không phát cạnh giả; khi thay scene/respawn, kết thúc action và callback cũ, bỏ references, buffer và quyền không còn hợp lệ rồi tạo state mới. Kết quả đã commit chỉ được đảo bằng một giao dịch gameplay được thiết kế riêng.
7. **Thay phần tích phân và phản hồi nền bằng motor engine.** Giữ luật input/ưu tiên nhưng đổi đoạn cập nhật x/y, vận tốc và grounded sang API va chạm thích hợp, chỉ chạy một motor. Chuyển đơn vị, dấu trục và kỳ vọng tiếp xúc rồi chạy lại test tích hợp, không cộng cả hai chuyển động.
8. **Assertions chỉ chứng minh những trường hợp của mô hình đã chạy.** Chúng chưa chứng minh xử lý dốc/nền động/trần thấp, độ trễ thiết bị, cảm giác điều khiển, hoạt ảnh đúng hình, replay giống bit giữa mọi máy hay giao dịch mạng đúng-một-lần. Cần test engine và thử nghiệm người chơi có mục tiêu cho các kết luận đó.

</details>

## 15. Phạm vi kiểm chứng và bước đưa vào nguyên mẫu

Ví dụ đã được chạy như chương trình Node.js và kiểm tra các bất biến số học, biên thời gian, hủy trước/sau xác nhận, input UI và replay trong mô hình. Nó không được render thành màn chơi, không tích hợp collider của engine, không chạy animator, và không có bài thử người chơi.

Trước khi áp dụng vào một nguyên mẫu thật, cần ghi lại tối thiểu:

- Chủ sở hữu duy nhất của thân và cách lấy phản hồi tiếp xúc.
- Tần số physics, đơn vị và quy ước trục, cùng cách chuyển thời gian cửa sổ.
- Luật chặn input khi UI/focus/pause và cách không mất cú nhấn ngắn.
- Điểm commit, cơ chế hủy và hành vi khi mục tiêu hoặc scene biến mất.
- Những test cũ còn giữ nguyên và những kỳ vọng phải đổi vì motor thật.
- Kết quả thử đi, nhảy, đổi hướng và tương tác trên thiết bị dự kiến.

Đối với dốc, nền chuyển động, trần thấp và bậc thang, hãy viết ca kiểm tra mới bằng engine. Không tuyên bố chúng đã đúng vì mặt đất phẳng của bài đã vượt qua hàng nghìn assertions. Đối với cảm giác điều khiển, thử nghiệm có mục tiêu cùng người chơi vẫn cần thiết; con số 80/100 ms chỉ là điểm bắt đầu có thể tái hiện của bài.

## 16. Checklist nghiệm thu

- [ ] Ghi rõ H, đơn vị mét/giây, dấu trục và quy tắc gắn tick cho input, commit và tiếp đất.
- [ ] Xác nhận chỉ một motor ghi vị trí/vận tốc; animator và nội suy không ghi ngược vào thân.
- [ ] Kiểm tra chuỗi nhấn–giữ–thả tạo đúng cạnh, kể cả khi UI chặn và sau resume.
- [ ] Thử jump và interact cùng tick; kết quả chỉ có jump theo ưu tiên đã công bố.
- [ ] Kiểm tra hai phía biên grace 4/5 tick và buffer 5/6 tick, cùng trường hợp jumpSpent đã dùng.
- [ ] Giữ nút nhảy 100 tick và xác nhận chỉ một jump, một land trong ca mặc định.
- [ ] Thử đứng sát biên và bước bị cắt một phần; visual đọc actualVx chứ không đọc axis hay chỉ vx cuối.
- [ ] Chốt targetId ở start, kiểm tra lại đúng target khi commit và hủy khi mục tiêu mất hiệu lực trước đó.
- [ ] Chạy cancel tại tick 5, 6 và 7; xác nhận uses lần lượt 0, 0 và 1, không hoàn tác kết quả đã commit.
- [ ] Thử mất nền, UI chặn và scene đổi; action cũ không đứng treo hoặc tạo thêm kết quả.
- [ ] Từ chối input NaN/dạng nút sai trước mutation, giữ log hữu hạn và không ghi dữ liệu riêng không cần thiết.
- [ ] Khi tích hợp engine, chạy ca dốc/nền động/trần thấp trên thiết bị dự kiến và ghi giới hạn còn chưa kiểm chứng.

## 17. Tài liệu tham khảo

Các nguồn sau được đối chiếu khi viết bài. Chúng hỗ trợ cách dùng API hoặc khái niệm, không xác nhận các tham số khu vườn, mô hình motor tự xây dựng hay kết quả kiểm thử của bài. Khóa phiên bản engine/package trước khi áp dụng.

1. [Godot 4.5 — CharacterBody2D](https://docs.godotengine.org/en/4.5/classes/class_characterbody2d.html): vận tốc, chuyển động và phản hồi tiếp xúc của body điều khiển bằng script.
2. [Godot 4.5 — Physics introduction](https://docs.godotengine.org/en/4.5/tutorials/physics/physics_introduction.html): phân biệt cách truyền vận tốc/chuyển động và timestep theo API.
3. [Godot 4.5 — Using InputEvent](https://docs.godotengine.org/en/4.5/tutorials/inputs/inputevent.html): InputMap và luồng nhận input qua GUI/gameplay.
4. [Godot 4.5 — Input](https://docs.godotengine.org/en/4.5/classes/class_input.html): trạng thái input toàn cục, mức giữ và cạnh hành động.
5. [Godot 4.5 — Idle and Physics Processing](https://docs.godotengine.org/en/4.5/tutorials/scripting/idle_and_physics_processing.html): nhịp render và physics.
6. [Godot 4.5 — Area2D](https://docs.godotengine.org/en/4.5/classes/class_area2d.html): vùng phát hiện đối tượng và các tín hiệu vào/ra.
7. [Godot 4.5 — Using AnimationTree](https://docs.godotengine.org/en/4.5/tutorials/animation/animation_tree.html): công cụ pha trộn/chuyển animation ở tầng trình bày.
8. [Robert Nystrom — mã nguồn chương State, Game Programming Patterns](https://github.com/munificent/game-programming-patterns/blob/master/book/state.markdown): thảo luận nguyên gốc của tác giả về tổ chức hành vi theo trạng thái.
