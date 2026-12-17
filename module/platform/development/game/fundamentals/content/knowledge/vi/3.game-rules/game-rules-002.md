# Thiết kế tập hành động và giới hạn của người chơi

> **Trọng tâm bài học:** thiết kế tập hành động như ngôn ngữ để người chơi tác động vào thế giới game, với giới hạn xác định khi nào ý định có thể trở thành kết quả. **Nguyên tắc cốt lõi:** kiểm tra điều kiện trước khi áp dụng chi phí và hệ quả; cùng một luật phải chi phối thực thi lẫn gợi ý giao diện, để người chơi có thể dự đoán và học được cách hành động.

## Mục tiêu học tập

- Chuyển mục tiêu trải nghiệm thành một tập hành động có ý nghĩa, không nhầm hành động với nút điều khiển.
- Đặc tả điều kiện thực hiện, chi phí, phạm vi tác động và kết quả khi hành động không hợp lệ.
- Phân biệt giới hạn cứng, chi phí tài nguyên, thời gian chờ và hạn chế phát sinh từ trạng thái.
- Xây dựng một lõi luật dùng chung cho thực thi hành động, gợi ý giao diện và kiểm tra trường hợp biên.
- Đánh giá một tập hành động bằng các tình huống lựa chọn, thay vì chỉ đếm số kỹ năng hoặc số nút.

## 1. Hành động là ý định, không phải thiết bị đầu vào

Người chơi muốn **đi đến một ô**, **nghỉ để hồi năng lượng**, **kích hoạt công tắc** hoặc **chọn một lời đáp**. Bàn phím, tay cầm và màn hình cảm ứng chỉ là các cách gửi ý định đó. Nếu luật được viết trực tiếp quanh tên phím, một thay đổi điều khiển có thể vô tình trở thành thay đổi lối chơi.

Tách ít nhất ba lớp:

| Lớp | Ví dụ | Câu hỏi cần trả lời |
| :--- | :--- | :--- |
| Tín hiệu thiết bị | Nhấn phím phải, gạt cần, chạm nút mũi tên | Có nhận được đầu vào không? |
| Lệnh hành động | `MOVE` với hướng `(1, 0)` | Người chơi đang yêu cầu điều gì? |
| Kết quả luật | Đi từ `(0, 1)` sang `(1, 1)`, mất một năng lượng | Điều gì thật sự đã được chấp nhận? |

Cùng lệnh `MOVE` có thể đến từ nhiều thiết bị. Ngược lại, cùng một nút có thể là xác nhận trong menu nhưng là tương tác trong màn chơi. Vì vậy phải xác định **ngữ cảnh nhận đầu vào**, không chỉ thiết lập ánh xạ.

Trong Godot, InputMap cho phép gắn các sự kiện đầu vào vào hành động được đặt tên. Đây là công cụ cho lớp ánh xạ; nó không thay người thiết kế quyết định rằng nhân vật có được di chuyển khi hết năng lượng hay không. Xem [Godot — InputMap](https://docs.godotengine.org/en/stable/classes/class_inputmap.html).

Một chuỗi xử lý hợp lý là:

```mermaid
flowchart LR
    A["Tín hiệu thiết bị"] --> B["Ngữ cảnh điều khiển"]
    B --> C["Lệnh có tên và tham số"]
    C --> D["Kiểm tra điều kiện theo trạng thái"]
    D -->|"Không hợp lệ"| E["Lý do từ chối, không đổi trạng thái"]
    D -->|"Hợp lệ"| F["Áp dụng chi phí và hệ quả"]
    F --> G["Trạng thái và sự kiện kết quả"]
    G --> H["Hình ảnh, âm thanh, giao diện"]
    E --> H
```

Sơ đồ không buộc mọi game phải có tám lớp mã riêng. Một nguyên mẫu nhỏ có thể dùng vài hàm. Điều cần giữ là ranh giới giữa **yêu cầu**, **quyết định của luật** và **phản hồi cho người chơi**.

## 2. Chọn tập hành động từ trải nghiệm cần tạo ra

### 2.1. Bắt đầu bằng động từ của người chơi

Giả sử mục tiêu là tạo cảm giác **lập kế hoạch đường đi và quản lý sức lực**. Các động từ ứng viên có thể là đi, lướt, nghỉ và mở đường. Chưa cần thêm chế tạo, thu thập trang bị hay hàng chục kiểu tương tác nếu chúng không giúp kiểm chứng trải nghiệm này.

Với mỗi động từ, hỏi:

1. Hành động phục vụ quyết định nào trong vòng chơi?
2. Nó tạo kết quả gì khác so với những hành động đã có?
3. Người chơi biết khi nào nên dùng bằng thông tin nào?
4. Đổi lại, họ phải chấp nhận mất gì hoặc bỏ qua cơ hội nào?
5. Có thể tạo một tình huống nhỏ mà lựa chọn đó ảnh hưởng kết quả không?

Không phải hành động nào cũng cần gây ra một đánh đổi lớn. Mở bảng trợ giúp hoặc thay đổi âm lượng phục vụ khả năng sử dụng chứ không cần trở thành thử thách. Phải phân biệt **hành động trong luật chơi** với **thao tác quản lý ứng dụng**; không trừ một lượt trong game chỉ vì người chơi mở phần hướng dẫn nếu thiết kế không chủ đích như vậy.

### 2.2. Ít tên gọi không đồng nghĩa với ít lựa chọn

Một hành động `MOVE(direction)` chỉ có một tên nhưng nhiều lựa chọn vị trí. Hai hành động có hai tên khác nhau nhưng luôn dẫn tới cùng kết quả với cùng chi phí có thể chưa tạo khác biệt đáng kể.

Cũng không nên vội xóa mọi hành động có vẻ yếu hơn. Một phương án có thể hữu ích vì dễ thực hiện, ít rủi ro, có lợi trên loại địa hình khác hoặc phù hợp với nhu cầu tiếp cận khác. Chỉ kết luận một hành động bị phương án khác lấn át sau khi đã xác định **những trạng thái đang so sánh** và các tiêu chí như lượt, năng lượng, độ chính xác, thông tin hoặc rủi ro.

Ví dụ trong game theo lượt:

- Đi hai lần: qua hai ô, tốn hai lượt và hai năng lượng.
- Lướt một lần: qua hai ô, tốn một lượt và ba năng lượng.

Lướt tiết kiệm lượt nhưng tốn thêm năng lượng. Nó chưa chắc tốt hơn đi, nhất là khi gần cạn sức hoặc còn phải kích hoạt một công tắc. Nếu đổi lướt thành hai ô, một lượt, một năng lượng, không có điều kiện nào khác, việc đi có thể mất vai trò trên các đoạn thẳng cho phép cả hai cách. Đó là câu hỏi cần kiểm tra bằng bố trí màn và tình huống lựa chọn, không phải kết luận rằng mọi game đều phải dùng một tỷ lệ chi phí cố định.

### 2.3. Tập hành động có thể thay đổi theo trạng thái

Gọi `A` là toàn bộ các lệnh cụ thể mà hệ thống hiểu. Với trạng thái `s`, tập thực hiện được là:

`A_hợp_lệ(s) = {a thuộc A | điều_kiện(s, a) đạt}`

`MOVE` chưa phải một lệnh đầy đủ nếu chưa có hướng. Trong game lưới bốn hướng, mỗi hướng là một ứng viên cần kiểm tra riêng. Hướng phải có thể bị tường chặn trong khi hướng lên vẫn dùng được.

Một hành động có thể thuộc tập đã học nhưng tạm thời không hợp lệ. Phân biệt ít nhất:

- **Chưa được giới thiệu hoặc chưa mở khóa:** người chơi chưa có khả năng đó trong phạm vi hiện tại.
- **Đã có nhưng chưa đủ điều kiện:** thiếu năng lượng, sai vị trí hoặc đang ở trạng thái không cho phép.
- **Không tồn tại trong luật:** lệnh không được hỗ trợ, như `FLY` trong nguyên mẫu chỉ có đi bộ.
- **Hợp lệ nhưng không nên chọn lúc này:** luật cho phép, nhưng lựa chọn có thể làm mất cơ hội hoàn thành mục tiêu.

Giao diện có thể hỗ trợ đánh giá, nhưng không nên biến mọi lựa chọn kém thành lệnh bị cấm. Nếu không, phần lập kế hoạch có thể bị thay bằng việc làm theo nút sáng duy nhất.

## 3. Viết hợp đồng cho từng hành động

Một mô tả như “nhấn Shift để lướt nhanh” để lại nhiều khoảng trống: lướt được khi nào, đi bao xa, có vượt tường không, có tiêu hao sức khi bị chặn không? Hãy chuyển nó thành hợp đồng rõ ràng.

| Thành phần | Nội dung cần ghi |
| :--- | :--- |
| Tên và ý nghĩa | `DASH`: dịch chuyển hai ô theo một hướng thẳng trong một lượt |
| Tham số | Một trong bốn hướng đơn vị, không nhận đường chéo |
| Điều kiện trạng thái | Phiên còn đang chơi; nhân vật được phép hành động |
| Điều kiện tài nguyên | Có ít nhất ba năng lượng |
| Điều kiện không gian | Cả ô trung gian và ô cuối nằm trong bản đồ, không bị chặn |
| Thời điểm áp dụng | Toàn bộ lệnh được kiểm tra trước; sau đó ghi kết quả trong một bước luật |
| Chi phí khi thành công | Trừ ba năng lượng, tăng một lượt |
| Hệ quả | Cập nhật vị trí, xét điều kiện kết thúc và tạo sự kiện kết quả |
| Khi thất bại | Không đổi vị trí, năng lượng hoặc lượt; trả lý do cụ thể |
| Phản hồi | Báo thiếu sức, đường bị chặn hoặc phiên đã kết thúc |

Trong game khác, lướt có thể dừng trước chướng ngại thay vì bị từ chối toàn bộ. Cả hai đều là thiết kế có thể dùng, nhưng phải chọn rõ. Không để phiên bản đầu vô tình đi một ô và trừ đủ sức chỉ vì chương trình kiểm tra từng đoạn sau khi đã sửa trạng thái.

### 3.1. Tiền điều kiện, hậu điều kiện và bất biến

- **Tiền điều kiện:** điều phải đúng trước khi thực hiện, chẳng hạn năng lượng ít nhất bằng chi phí.
- **Hậu điều kiện:** điều được bảo đảm sau khi thực hiện, chẳng hạn vị trí bằng ô đích đã kiểm tra và lượt tăng đúng một.
- **Bất biến:** điều phải đúng ở mọi trạng thái hợp lệ, chẳng hạn năng lượng luôn từ 0 đến 4 và nhân vật không nằm trong tường.

Ba nhóm này giúp phân biệt lỗi thiết kế với lỗi triển khai. Nếu hợp đồng nói lệnh bị chặn không mất sức nhưng chương trình đã trừ sức, đó là vi phạm hợp đồng. Nếu chương trình đúng hợp đồng mà người chơi không hiểu tại sao phải chờ, cần xem lại phản hồi hoặc chính thiết kế giới hạn.

### 3.2. Lý do từ chối cũng là một phần của luật

Nhiều điều kiện có thể cùng không đạt. Một lệnh vừa thiếu sức vừa hướng vào tường cần có thứ tự ưu tiên để phản hồi không đổi thất thường.

Nguyên mẫu có thể chọn:

1. Phiên đã kết thúc.
2. Lệnh không đúng cấu trúc hoặc không được hỗ trợ.
3. Tham số hướng không hợp lệ.
4. Không đủ năng lượng.
5. Đường đi không hợp lệ.

Thứ tự đó là một quy ước của ví dụ, không phải chuẩn chung. Nếu muốn giao diện nêu nhiều lý do cùng lúc, có thể trả một danh sách. Dù chọn cách nào, không hiển thị “đã lướt” trước khi luật chấp nhận lệnh.

## 4. Thiết kế giới hạn để tạo quyết định, không chỉ cản trở

| Loại giới hạn | Ví dụ | Cần đặc tả thêm |
| :--- | :--- | :--- |
| Giới hạn cứng | Không ra ngoài bản đồ, không đi qua tường | Kiểm tra ô cuối hay toàn bộ đường đi? |
| Chi phí tiêu hao | Đi mất một năng lượng | Trừ khi yêu cầu được gửi hay khi luật chấp nhận? |
| Sức chứa | Năng lượng tối đa bốn | Phần hồi vượt trần bị bỏ hay chuyển đổi? |
| Điều kiện ngữ cảnh | Chỉ kích hoạt công tắc khi đứng trên đúng ô | Đứng gần có được không, dùng khoảng cách nào? |
| Giới hạn thời gian | Hoàn thành trong mười hai lượt | Lượt cuối có thể thắng không, lệnh bị từ chối có mất lượt không? |
| Thời gian chờ | Chỉ dùng lại sau một khoảng hoặc một số lượt | Bắt đầu đếm khi nào, có chạy khi tạm dừng không? |
| Cam kết hành động | Không đổi lựa chọn khi động tác đã bước vào giai đoạn cam kết | Giai đoạn nào cho phép hủy và hoàn lại gì? |

Đừng dùng một từ “khóa” cho tất cả các trường hợp này. Người chơi không đủ sức cần cách khắc phục khác với đang dùng sai hướng hoặc chưa mở được cổng.

### 4.1. Cân nhắc chi phí cơ hội

Nghỉ có thể không tiêu hao tài nguyên nhưng vẫn tốn một lượt. Vì vậy nó không miễn phí trong một bài toán có hạn lượt. Nếu không có giới hạn lượt, không có nguy cơ phát sinh khi chờ và nghỉ luôn hồi đầy, phần quản lý sức lực có thể trở thành việc bấm nghỉ lặp lại thay vì một quyết định đáng cân nhắc.

Không nên tự động khắc phục bằng cách phạt mọi hành vi chờ. Có thể giới hạn lượt, thay đổi vị trí hồi sức hoặc bỏ hệ năng lượng nếu nó không phục vụ trải nghiệm. Giới hạn cần có lý do gắn với vòng chơi, không chỉ nhằm làm người chơi bận hơn.

### 4.2. Kiểm tra khả năng thoát khỏi trạng thái bất lợi

Nếu tất cả hành động di chuyển cần năng lượng, trạng thái bằng 0 phải có cách xử lý rõ:

- Có hành động phục hồi hợp lệ.
- Có thể kết thúc/thử lại nếu bế tắc là kết quả chủ đích.
- Hoặc hệ thống ngăn tạo trạng thái đó bằng một quy tắc đã công bố.

Có một hành động hợp lệ không bảo đảm còn đường thắng. Ví dụ người chơi có thể nghỉ ở lượt cuối rồi thua vì hết lượt. Nếu muốn game tự phát hiện “không còn lời giải”, đó là một tính năng khác cần định nghĩa và kiểm chứng, không thể suy ra chỉ từ số nút đang sáng.

### 4.3. Số giới hạn không thay thế chất lượng thông tin

Một giới hạn có thể hợp lý về số học nhưng vẫn gây khó chịu nếu người chơi không biết nó tồn tại. Trước khi xác nhận lệnh có chi phí lớn, nên cho thấy chi phí và điều kiện liên quan. Với một đường lướt, có thể làm nổi cả ô trung gian lẫn ô cuối, tránh để người chơi tưởng chỉ cần ô cuối trống.

Phản hồi cần chỉ ra cách khắc phục phù hợp: “Cần 3 năng lượng, hiện có 2” hữu ích hơn “Không thể thực hiện”. Không nhất thiết báo mọi thông tin ẩn của game; nếu việc tìm hiểu quy tắc là một phần trải nghiệm, vẫn phải giữ phản hồi nhất quán với mức thông tin đã chủ đích cung cấp.

## 5. Trạng thái và thời điểm nhận hành động

### 5.1. Trạng thái không phải chỉ một lá cờ có thể đi hay không

Một nhân vật có thể đang chọn lệnh, đang thực hiện, tạm dừng hoặc đã kết thúc phiên. Lệnh hợp lệ trong trạng thái này có thể không có nghĩa ở trạng thái khác. Việc tổ chức các chuyển trạng thái giúp tránh những tổ hợp trái luật do nhiều biến Boolean độc lập. Đây là một ý tưởng được trình bày trong [Robert Nystrom — State](https://github.com/munificent/game-programming-patterns/blob/master/book/state.markdown).

Tuy nhiên không cần biến mọi con số thành một trạng thái riêng. Năng lượng 0, 1, 2, 3, 4 có thể vẫn là dữ liệu số; điều kiện của từng hành động dùng giá trị đó. Đừng tạo hàng loạt trạng thái có tên như “đứng-khi-có-ba-sức-cổng-đóng” nếu các chiều dữ liệu có thể được kiểm tra rõ ràng bằng những điều kiện độc lập.

### 5.2. Nhấn, giữ và thả không có cùng ý nghĩa

Một game theo lượt có thể muốn một lần nhấn tương ứng một lệnh. Nếu hệ điều hành gửi lặp phím mà mỗi tín hiệu đều tiêu lượt, người chơi có thể đi ba ô ngoài ý muốn. Trong game thời gian thực, giữ hướng để đi liên tục lại thường là điều cần có.

Tài liệu [Godot — Input examples](https://docs.godotengine.org/en/stable/tutorials/inputs/input_examples.html) phân biệt xử lý sự kiện đầu vào với việc đọc trạng thái đang giữ. Khi triển khai, chọn cách nhận phù hợp với hành động, rồi quy định rõ tín hiệu lặp có tạo thêm lệnh hay không.

Nếu cho phép **đệm lệnh** khi nhân vật chưa sẵn sàng, phải trả lời:

- Hàng đợi giữ một lệnh hay nhiều lệnh?
- Lệnh tồn tại bao lâu?
- Khi chuyển màn, tạm dừng hoặc kết thúc phiên có xóa lệnh đang đệm không?
- Khi đến lượt thực hiện, có kiểm tra lại điều kiện theo trạng thái mới không?

Đệm lệnh là một sự thuận tiện điều khiển, không phải quyền bỏ qua điều kiện. Một yêu cầu hợp lệ lúc được gửi có thể không còn hợp lệ lúc được xử lý.

### 5.3. Chốt ý nghĩa của thao tác đồng thời

Với bản theo lượt, có thể quy định mỗi lần xử lý chỉ nhận một lệnh; người chơi chưa được gửi lệnh tiếp cho tới khi giao diện cập nhật. Với bản thời gian thực, đi và nhìn có thể cùng thực hiện, trong khi tương tác và một thao tác khác có thể loại trừ nhau.

Đừng giải quyết bằng việc tùy tiện viết lệnh nào trước trong một loạt `if`. Cần quyết định hành động nào kết hợp được, hành động nào có ưu tiên và trường hợp nào bị từ chối. Nếu đổi nền tảng hoặc thiết bị, giữ nguyên ngữ nghĩa đó trừ khi đã chủ đích thay luật.

## 6. Ví dụ hoàn chỉnh: tập lệnh cho nguyên mẫu “Trạm Gió”

### 6.1. Bối cảnh và bản đồ

Đây là nguyên mẫu học tập tự đặt dữ kiện, dùng để kiểm chứng quan hệ giữa đi, lướt, nghỉ và kích hoạt. Không phải một màn đã được cân bằng qua nghiên cứu người chơi.

Người chơi cần mở cổng rồi đến ô thoát. Bản đồ có 5 cột và 3 hàng; tọa độ `(0, 0)` ở góc trên trái. Hướng lên giảm `y`, hướng phải tăng `x`.

```text
       x=0  1  2  3  4
y=0     .   S  .  .  .
y=1     P   .  #  .  E
y=2     .   .  .  .  .

P: điểm bắt đầu (0,1)
S: công tắc (1,0)
#: tường (2,1)
E: ô thoát (4,1), bị chặn khi cổng chưa mở
```

Trạng thái ban đầu: năng lượng 4/4, đã dùng 0/12 lượt, cổng đóng, phiên `PLAYING`. Người chơi đứng trên ô công tắc mới kích hoạt được; cổng sau khi mở sẽ giữ nguyên trạng thái mở trong phiên.

| Lệnh | Điều kiện riêng | Hiệu quả khi được chấp nhận |
| :--- | :--- | :--- |
| `MOVE(dx,dy)` | Hướng là một trong bốn hướng đơn vị; đủ 1 sức; ô đến hợp lệ | Đi 1 ô, mất 1 sức và 1 lượt |
| `DASH(dx,dy)` | Hướng hợp lệ; đủ 3 sức; cả hai ô trên đường đều hợp lệ | Đi 2 ô, mất 3 sức và 1 lượt |
| `REST` | Năng lượng chưa đầy | Hồi 2 sức nhưng không vượt 4, mất 1 lượt |
| `ACTIVATE` | Đang ở `(1,0)`, cổng chưa mở, đủ 1 sức | Mở cổng, mất 1 sức và 1 lượt |

Mọi lệnh bị từ chối đều không mất sức và không mất lượt. Nếu một lệnh có thể đưa đến ô thoát đúng lượt 12, **thắng được xét trước thua do hết lượt**. Đứng yên chờ bên ngoài các lệnh không làm tăng lượt trong nguyên mẫu này.

Đây là lõi luật đơn luồng, nhận một lệnh tại một thời điểm. Nó chưa bao gồm giao diện, hoạt ảnh, đồng bộ mạng, lưu game hay cơ chế chống xử lý trùng mã yêu cầu. Hai lần gửi một lệnh hợp lệ vẫn là hai yêu cầu riêng; lớp điều khiển phải tránh tạo thừa lệnh do lặp phím nếu không muốn hành vi đó.

### 6.2. Mã JavaScript tự chứa

Để tự chạy, lưu toàn bộ khối dưới thành một tệp `.js` rồi chạy bằng Node.js. Không cần thư viện ngoài. Trong bài học này, tên tệp chỉ là gợi ý cho người đọc; không yêu cầu sửa cấu trúc dự án hiện có.

```javascript
"use strict";

const MAX_ENERGY = 4;
const MAX_TURNS = 12;
const TYPES = ["MOVE", "DASH", "REST", "ACTIVATE"];
const DIRECTIONS = [
  { dx: 1, dy: 0 }, { dx: -1, dy: 0 },
  { dx: 0, dy: -1 }, { dx: 0, dy: 1 }
];

function initialState() {
  return { x: 0, y: 1, energy: 4, turns: 0,
           gateOpen: false, phase: "PLAYING" };
}

function reject(code) {
  return { ok: false, code };
}

function isDirection(c) {
  return Number.isInteger(c.dx) && Number.isInteger(c.dy) &&
    Math.abs(c.dx) + Math.abs(c.dy) === 1;
}

function blockedReason(x, y, s) {
  if (x < 0 || x >= 5 || y < 0 || y >= 3) return "OUTSIDE";
  if (x === 2 && y === 1) return "WALL";
  if (x === 4 && y === 1 && !s.gateOpen) return "GATE_CLOSED";
  return null;
}

// Chỉ lập kế hoạch: không ghi vào trạng thái đầu vào.
function plan(s, c) {
  if (s.phase !== "PLAYING") return reject("FINISHED");
  if (c === null || typeof c !== "object" || Array.isArray(c) ||
      !TYPES.includes(c.type)) return reject("UNKNOWN_COMMAND");

  if (c.type === "MOVE" || c.type === "DASH") {
    if (!isDirection(c)) return reject("INVALID_DIRECTION");
    const steps = c.type === "MOVE" ? 1 : 2;
    const cost = c.type === "MOVE" ? 1 : 3;
    if (s.energy < cost) return reject("NO_ENERGY");
    for (let i = 1; i <= steps; i++) {
      const reason = blockedReason(s.x + c.dx * i, s.y + c.dy * i, s);
      if (reason) return reject(reason);
    }
    return { ok: true, code: c.type, cost,
             x: s.x + c.dx * steps, y: s.y + c.dy * steps };
  }

  if (c.type === "REST") {
    if (s.energy === MAX_ENERGY) return reject("ENERGY_FULL");
    return { ok: true, code: "REST", gain: 2 };
  }

  if (s.x !== 1 || s.y !== 0) return reject("NOT_AT_SWITCH");
  if (s.gateOpen) return reject("ALREADY_OPEN");
  if (s.energy < 1) return reject("NO_ENERGY");
  return { ok: true, code: "ACTIVATE", cost: 1 };
}

function apply(s, c) {
  const p = plan(s, c); // Luôn kiểm tra lại trên trạng thái hiện tại.
  if (!p.ok) {
    return { state: s, accepted: false,
             events: [{ type: "REJECTED", reason: p.code }] };
  }

  const next = { ...s, turns: s.turns + 1 };
  if (p.code === "REST") {
    next.energy = Math.min(MAX_ENERGY, s.energy + p.gain);
  } else {
    next.energy = s.energy - p.cost;
    if (p.code === "ACTIVATE") next.gateOpen = true;
    else { next.x = p.x; next.y = p.y; }
  }

  if (next.gateOpen && next.x === 4 && next.y === 1) {
    next.phase = "WON";
  } else if (next.turns >= MAX_TURNS) {
    next.phase = "LOST";
  }

  const events = [{ type: "APPLIED", action: p.code }];
  if (next.phase !== "PLAYING") {
    events.push({ type: "SESSION_ENDED", result: next.phase });
  }
  return { state: next, accepted: true, events };
}

function availableCommands(s) {
  const candidates = [
    ...DIRECTIONS.map(d => ({ type: "MOVE", ...d })),
    ...DIRECTIONS.map(d => ({ type: "DASH", ...d })),
    { type: "REST" }, { type: "ACTIVATE" }
  ];
  return candidates.filter(c => plan(s, c).ok);
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

// Một đường đi hợp lệ dùng DASH; có nhánh bị chặn ở lượt 1.
let s = initialState();
const first = apply(s, { type: "MOVE", dx: 1, dy: 0 });
assert(first.accepted, "Phải đi được sang (1,1)");
s = first.state;
const snapshot = JSON.stringify(s);
const blocked = apply(s, { type: "DASH", dx: 1, dy: 0 });
assert(!blocked.accepted && blocked.events[0].reason === "WALL",
       "Lướt qua tường phải bị từ chối");
assert(JSON.stringify(blocked.state) === snapshot,
       "Lệnh bị chặn không được đổi trạng thái");

const route = [
  { type: "MOVE", dx: 0, dy: -1 },
  { type: "ACTIVATE" },
  { type: "REST" },
  { type: "DASH", dx: 1, dy: 0 },
  { type: "REST" },
  { type: "MOVE", dx: 1, dy: 0 },
  { type: "MOVE", dx: 0, dy: 1 }
];
for (const c of route) {
  const result = apply(s, c);
  assert(result.accepted, "Đường đi mẫu có lệnh bị từ chối");
  s = result.state;
}
assert(s.phase === "WON" && s.turns === 8 && s.energy === 0,
       "Kết quả đường đi mẫu không khớp");
const afterWin = apply(s, { type: "REST" });
assert(!afterWin.accepted && afterWin.events[0].reason === "FINISHED",
       "Không được dùng REST để sửa phiên đã thắng");
assert(availableCommands(s).length === 0,
       "Phiên kết thúc không còn lệnh chơi hợp lệ");
console.log("PASS", s);
```

`plan` tin rằng trạng thái đầu vào do chính lõi luật tạo ra và còn hợp lệ. Nếu nhận trạng thái từ tệp lưu hoặc nguồn bên ngoài, cần một bước kiểm tra cấu trúc và bất biến trước khi đưa vào các hàm này. Việc kiểm tra lệnh không tự chứng minh một bản lưu tùy ý là hợp lệ.

### 6.3. Dấu vết đầu-cuối

Lệnh lướt bị chặn ở giữa bảng dưới không tăng lượt; vì vậy hai hàng có cùng số lượt là có chủ đích.

| Sau yêu cầu | Vị trí | Sức | Lượt đã dùng | Cổng | Kết quả |
| :--- | :--- | :---: | :---: | :---: | :--- |
| Bắt đầu | `(0,1)` | 4 | 0 | Đóng | Đang chơi |
| Đi phải | `(1,1)` | 3 | 1 | Đóng | Chấp nhận |
| Lướt phải | `(1,1)` | 3 | 1 | Đóng | Từ chối: ô `(2,1)` là tường |
| Đi lên | `(1,0)` | 2 | 2 | Đóng | Chấp nhận |
| Kích hoạt | `(1,0)` | 1 | 3 | Mở | Chấp nhận |
| Nghỉ | `(1,0)` | 3 | 4 | Mở | Chấp nhận |
| Lướt phải | `(3,0)` | 0 | 5 | Mở | Đi qua `(2,0)`, đến `(3,0)` |
| Nghỉ | `(3,0)` | 2 | 6 | Mở | Chấp nhận |
| Đi phải | `(4,0)` | 1 | 7 | Mở | Chấp nhận |
| Đi xuống | `(4,1)` | 0 | 8 | Mở | Thắng |

Năng lượng cuối là **0**: sau lần nghỉ thứ hai có 2 sức, rồi hai lần đi mỗi lần trừ 1. Kiểm tra cả dấu vết và mã để xác nhận cùng một kết quả; số lần yêu cầu không bằng số lượt đã tiêu hao vì có một lệnh lướt bị từ chối.

### 6.4. Vì sao chọn cấu trúc này?

**Cùng một nguồn quyết định khả dụng.** `availableCommands` gọi `plan` cho từng lệnh ứng viên thay vì viết một bộ điều kiện khác trong giao diện. Khi đổi chi phí lướt, phần liệt kê khả dụng và phần thực thi không cần duy trì hai bản luật riêng. Khi người chơi thực sự chọn, `apply` vẫn gọi lại `plan`; một kết quả xem trước không phải lời hứa cho mọi trạng thái tương lai.

**Kiểm tra xong rồi mới đổi trạng thái.** Toàn bộ đường lướt được duyệt trước khi tạo vị trí mới. Lệnh thất bại trả lại trạng thái cũ và một sự kiện từ chối; nó không tiêu hao tài nguyên ngầm.

**Tách phần trình bày khỏi luật.** Mã trả sự kiện để giao diện diễn giải, không phát âm thanh trực tiếp hoặc chờ animation xong mới tăng lượt. Một nút bị mờ chỉ là biểu diễn trạng thái, không phải nơi duy nhất ngăn lệnh trái luật.

**Chi phí có thể tạo lựa chọn.** Hai bước đi tốn hai lượt và hai sức; một lần lướt tốn một lượt và ba sức. Bản đồ, nguồn hồi và hạn lượt mới quyết định lúc nào lựa chọn này có ích. Đường mẫu minh họa luật, chưa phải chứng minh đó là đường tối ưu.

**Giới hạn phạm vi rõ.** Nguyên mẫu kiểm tra các ô rời rạc, không mô phỏng chuyển động liên tục. Nó không giải quyết va chạm theo thời gian, người chơi khác thay đổi thế giới giữa lệnh, hoặc việc gửi lại cùng một yêu cầu qua mạng. Nếu bổ sung các yếu tố đó, phải đặc tả lại thời điểm chốt điều kiện và hệ quả.

## 7. Kiểm tra các biên mà đường đi bình thường không bộc lộ

Một bảng hành động đầy đủ cần cả ca thành công và ca từ chối. Mỗi ca độc lập nên bắt đầu từ trạng thái đã ghi rõ, không lấy kết quả của ca trước nếu đề không yêu cầu một chuỗi.

| Ca độc lập | Trạng thái và yêu cầu | Kết quả cần có |
| :--- | :--- | :--- |
| Thiếu sức | Đang chơi, ở `(0,0)`, sức 2; lướt phải | Từ chối `NO_ENERGY`; vị trí, sức và lượt không đổi |
| Tường ở giữa | Ở `(1,1)`, sức 3; lướt phải | Không được tới `(3,1)` dù ô cuối trống |
| Ra ngoài | Ở `(0,1)`, sức 1; đi trái | Từ chối `OUTSIDE`, không mất lượt |
| Hồi chạm trần | Sức 3, lượt 4; nghỉ | Sức thành 4, lượt thành 5, không thành 5 sức |
| Nghỉ khi đầy | Sức 4; nghỉ | Từ chối `ENERGY_FULL`; không tự dùng lượt |
| Hướng chéo | Đi `(1,1)` | Từ chối `INVALID_DIRECTION` |
| Kích hoạt sai chỗ | Ở `(0,1)`, sức 4; kích hoạt | Từ chối `NOT_AT_SWITCH` |
| Đến cửa khi khóa | Ở `(3,1)`, sức 1, cổng đóng; đi phải | Từ chối `GATE_CLOSED` |
| Thắng lượt cuối | Ở `(3,1)`, sức 1, cổng mở, đã dùng 11 lượt; đi phải | Đến cửa, sức 0, lượt 12, `WON` |
| Hết lượt chưa thắng | Ở `(0,1)`, sức 1, đã dùng 11 lượt; nghỉ | Sức 3, lượt 12, `LOST` |
| Lệnh sau kết thúc | Bất kỳ trạng thái `WON` hoặc `LOST`; gửi lệnh chơi | Từ chối `FINISHED`, không đổi kết quả |

Trong mã minh họa, thứ tự ưu tiên còn ảnh hưởng lý do trả về: nếu vừa hết sức vừa hướng ra ngoài, `NO_ENERGY` được trả trước. Nếu thay thứ tự ưu tiên, phải cập nhật mong đợi của ca kiểm tra và phản hồi tương ứng.

## 8. Từ đặc tả đến trải nghiệm điều khiển

Khi luật nhất quán, vẫn cần kiểm tra người chơi có thực hiện được lựa chọn mong muốn không. Một tập hành động ít nút vẫn có thể khó dùng nếu buộc giữ hai nút lâu hoặc liên tục bấm nhanh.

Tách cách tiếp cận thao tác khỏi luật: thay ánh xạ phím, thêm nút trên màn hình hoặc dùng chế độ bật/tắt thay cho giữ là những quyết định cần cân nhắc theo hành động. Nhãn hướng dẫn phải phản ánh ánh xạ hiện tại. [Game Accessibility Guidelines — Allow controls to be remapped / reconfigured](https://gameaccessibilityguidelines.com/allow-controls-to-be-remapped-reconfigured/) trình bày lợi ích của khả năng cấu hình điều khiển cho nhiều nhu cầu vận động và bố trí thiết bị.

Trong một lượt chơi thử ngắn, có thể quan sát:

- Người chơi nói được lướt khác đi ở chi phí nào hay chỉ thấy “đi nhanh hơn”.
- Họ có thấy cả đường lướt bị kiểm tra, không chỉ ô cuối.
- Khi lệnh bị từ chối, họ biết lý do và tìm được một cách tiếp tục.
- Có lệnh bị gửi hai lần ngoài ý muốn do giữ nút, chạm hoặc thao tác giao diện hay không.
- Có hành động luôn bị bỏ qua; nguyên nhân là chưa hiểu, khó thực hiện hay thực sự không có vai trò trong các tình huống đang thử.

Đây là các câu hỏi để thu bằng chứng, không phải kết quả đã quan sát. Đừng gán một hành vi duy nhất cho “thiếu kỹ năng” trước khi kiểm tra thông tin và cách điều khiển.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Chỉ kiểm tra ô đích của lệnh lướt | Ô trung gian bị bỏ qua nên nhân vật xuyên tường dù ô cuối trống | Kiểm tra mọi ô trên đường trước khi ghi vị trí; nếu muốn dừng ngắn, đặc tả riêng đó là luật mới |
| Trừ sức trước khi kiểm tra đường đi | Lệnh bị từ chối vẫn lấy tài nguyên, trái cam kết và khiến thử lại có kết quả bất ngờ | Dùng bước lập kế hoạch không có tác dụng phụ; chỉ áp dụng chi phí sau khi mọi tiền điều kiện đạt |
| Dựa vào màu nút để ngăn lệnh không hợp lệ | Phím tắt hoặc đường gọi khác bỏ qua giao diện có thể thực hiện hành động trái luật | Kiểm tra ở điểm chấp nhận lệnh; giao diện chỉ dùng cùng nguồn điều kiện để thể hiện khả dụng |
| Chỉ tăng lượt khi hoạt ảnh kết thúc | Bỏ qua, ngắt hoặc đổi tốc độ hoạt ảnh có thể làm thay đổi kết quả luật | Ghi lượt và trạng thái khi luật chấp nhận; hoạt ảnh chỉ thể hiện sự kiện đã xác nhận |
| Giữ nguyên kết quả xem trước sau khi trạng thái đổi | Năng lượng hoặc thế giới mới không còn đáp ứng điều kiện, nhưng lệnh cũ vẫn được áp dụng | Làm mới xem trước khi trạng thái đổi và luôn kiểm tra lại khi thực thi; không dùng kết quả cũ như giấy phép |
| Không chốt chi phí của lệnh thất bại | Thiết kế, mã và hướng dẫn đưa ra ba cách hiểu, làm sai dự toán lượt và phản hồi | Ghi rõ dữ liệu nào phải giữ nguyên khi từ chối; có ca kiểm tra chụp trước–sau cho vị trí, sức và lượt |

## Bài thực hành

### Bài 1. So sánh hai cách qua một hành lang

Ở hành lang thẳng không có chướng ngại, nhân vật đang có 4 sức và còn ít nhất 4 lượt. Lấy vị trí đầu làm mốc 0 dọc hành lang; cần đi tới mốc 2. Dùng quy tắc đi, lướt và nghỉ của “Trạm Gió”, nhưng không có công tắc hay cửa trong đoạn này.

Ghi vị trí, sức và lượt tiêu hao sau hai lần đi, sau một lần lướt, rồi sau khi mỗi phương án nghỉ một lần. Chỉ ra việc thêm nghỉ có làm hai phương án tương đương về mọi mặt không. Đầu ra là bảng và một đoạn giải thích về đánh đổi.

### Bài 2. Đặc tả một hành động mới

Thêm `PUSH(direction)` cho một game lưới có thùng. Bài này dùng bản đồ riêng, không dùng ô tường của “Trạm Gió”. Dữ kiện: nhân vật ở `(0,1)`, thùng ở `(1,1)`, ô `(2,1)` trống, một lần đẩy giá 2 sức và 1 lượt; người chơi có 2 sức. Bản mở rộng chỉ đẩy một thùng sang ô kế tiếp, không đẩy chuỗi và không kéo thùng.

Viết tiền điều kiện, hậu điều kiện và kết quả từ chối. Sau đó xét ba ca độc lập: ô sau thùng trống; ô sau thùng là tường; người chơi chỉ có 1 sức. Không cần viết code, nhưng phải nêu vị trí cả người lẫn thùng khi thành công và xác nhận dữ liệu nào giữ nguyên khi thất bại.

### Bài 3. Rà soát một ánh xạ điều khiển

Một game theo lượt hiện gửi `MOVE_RIGHT` mỗi khung hình khi phím phải đang được giữ. Người thử báo đã nhấn một lần nhưng dùng ba lượt. Đề xuất chính sách nhận lệnh cho bàn phím và nút cảm ứng: thế nào là một lần kích hoạt, lúc nào nhận thêm, lệnh khi đang tạm dừng xử lý ra sao. Giữ nguyên luật di chuyển và chi phí; không giải quyết bằng cách tăng số lượt cho phép.

### Bài 4. Kiểm chứng xem trước và chốt lượt cuối

Dùng lõi luật “Trạm Gió”, xét hai ca **độc lập** sau; cả hai bắt đầu ở `phase: PLAYING` và mọi tọa độ, năng lượng đều hợp lệ:

- **Ca A:** ở `(1,0)`, sức 3, đã dùng 10 lượt, cổng đóng. Giao diện xem trước `DASH(1,0)` và nhận kết quả hợp lệ. Trước khi lệnh đó được xử lý, `ACTIVATE` được áp dụng thành công. Sau đó gửi lệnh lướt đã xem trước.
- **Ca B:** ở `(3,1)`, sức 1, đã dùng 11 lượt, cổng mở. Gửi `MOVE(1,0)`.

Lập bảng trạng thái trước–sau và lý do chấp nhận/từ chối cho mỗi bước. Ở ca A, nêu một lệnh còn hợp lệ sau khi lướt bị từ chối, tính kết quả nếu chọn lệnh đó và giải thích vì sao “còn lệnh hợp lệ” không đồng nghĩa với “còn đường thắng”. Ở ca B, ghi rõ kết quả khi điều kiện đến cửa và hết lượt cùng xuất hiện. Cuối cùng viết ba tiêu chí nghiệm thu cho việc kiểm tra lại trạng thái, bảo toàn dữ liệu khi từ chối và ưu tiên kết thúc.

<details>
<summary>Gợi ý đối chiếu Bài 1–4</summary>

**Bài 1.** Các nhánh đều bắt đầu tại mốc 0, sức 4 và chưa tiêu lượt nào của đoạn đang so sánh:

| Chuỗi đã thực hiện | Vị trí theo mốc | Sức còn | Lượt tiêu hao |
| :--- | :---: | :---: | :---: |
| Đi, đi | 2 | 2 | 2 |
| Lướt | 2 | 1 | 1 |
| Đi, đi, nghỉ | 2 | 4 | 3 |
| Lướt, nghỉ | 2 | 3 | 2 |
| Lướt, nghỉ, nghỉ | 2 | 4 | 3 |

Lướt tiết kiệm một lượt nhưng tiêu thêm một sức so với hai lần đi. Nếu mỗi cách nghỉ một lần, phương án đi còn 4 sức và dùng tổng 3 lượt; phương án lướt còn 3 sức và dùng tổng 2 lượt, nên chúng vẫn khác nhau. Nếu sau lướt nghỉ lần thứ hai, sức lên 4 và tổng lượt là 3, khi đó vị trí, sức và lượt mới khớp với phương án đi rồi nghỉ trong đoạn hành lang đã cho. Không từ đó kết luận hai hành động luôn tương đương trên bản đồ khác hoặc khi có sự kiện theo lượt.

**Bài 2.** Cần phiên đang chơi, hướng hợp lệ, đủ 2 sức, có đúng một thùng ở ô kề và ô sau thùng nằm trong bản đồ, không có tường hay thùng khác. Khi được chấp nhận, thùng đi từ `(1,1)` sang `(2,1)`, nhân vật tới `(1,1)`, sức từ 2 xuống 0 và lượt tăng 1. Nếu ô sau là tường hoặc chỉ có 1 sức, không di chuyển bất kỳ đối tượng nào và không đổi sức/lượt. Không di chuyển thùng trước rồi phát hiện nhân vật không thể hoàn tất phần còn lại.

**Bài 3.** Một chính sách có thể dùng là nhận lệnh ở cạnh nhấn, bỏ qua tín hiệu tự lặp, chỉ cho nhận lần nhấn mới sau khi có thả tương ứng. Nút cảm ứng cũng tạo một yêu cầu cho mỗi lần kích hoạt, không gửi lại trong từng khung hình đang chạm. Khi tạm dừng, lớp ngữ cảnh không tạo lệnh chơi; lệnh đệm, nếu có, bị xóa theo quy ước đã chọn. Nếu sau này muốn giữ để lặp di chuyển, phải xác định thời gian lặp và phản hồi rõ đó là chế độ mới. Các chính sách khác vẫn có thể đúng nếu nhất quán và đã được thử trên thiết bị mục tiêu.

**Bài 4.** Kết quả xem trước ở ca A đúng với trạng thái cũ: có đủ 3 sức và hai ô `(2,0)`, `(3,0)` đều trống. Nó không còn đúng sau khi kích hoạt đã tiêu 1 sức và 1 lượt.

| Ca và bước | Vị trí sau bước | Sức | Lượt đã dùng | Cổng | Kết quả |
| :--- | :--- | :---: | :---: | :---: | :--- |
| A: trước thao tác | `(1,0)` | 3 | 10 | Đóng | Đang chơi |
| A: xem trước lướt | `(1,0)` | 3 | 10 | Đóng | Hợp lệ; xem trước không sửa trạng thái |
| A: kích hoạt | `(1,0)` | 2 | 11 | Mở | Chấp nhận, `PLAYING` |
| A: thực thi lướt | `(1,0)` | 2 | 11 | Mở | Từ chối `NO_ENERGY`, giữ nguyên toàn bộ trạng thái |
| A: chọn nghỉ | `(1,0)` | 4 | 12 | Mở | Chấp nhận `REST`, rồi `LOST` vì chưa đến cửa |
| B: trước thao tác | `(3,1)` | 1 | 11 | Mở | Đang chơi |
| B: đi phải | `(4,1)` | 0 | 12 | Mở | Chấp nhận, `WON`; xét đến cửa trước hết lượt |

`REST` hợp lệ ở ca A vì năng lượng chưa đầy, nhưng nó không đưa nhân vật đến ô thoát trước hạn. Bất kỳ hành động được chấp nhận tiếp theo cũng là lượt 12; từ `(1,0)` không thể tới `(4,1)` bằng một lệnh đi hoặc lướt trong luật này. Lệnh từ chối không làm tăng lượt nhưng cũng không mở thêm đường thắng. Ba tiêu chí có thể viết: (1) sau `ACTIVATE`, lệnh lướt cũ phải được đánh giá trên sức 2 và trả `NO_ENERGY`; (2) mọi trường trạng thái ca A trước–sau lần từ chối bằng nhau; (3) ca B phải trả `WON`, không trả `LOST`, và từ đó không nhận thêm lệnh chơi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đổi phím kích hoạt không nhất thiết là thay đổi tập hành động của người chơi?
2. Chi phí năng lượng và thời gian chờ khác nhau ở điểm nào? Chỉ ghi “kỹ năng đang khóa” có đủ để đặc tả hai loại giới hạn này không?
3. Vì sao `REST` vẫn có chi phí cơ hội dù nó làm tăng năng lượng?
4. Một hành động hợp lệ nhưng thường kém lợi có nhất thiết phải bị giao diện cấm không? Cần bằng chứng gì trước khi bỏ hành động đó?
5. Tại sao một sơ đồ có ít trạng thái mang tên rõ ràng vẫn có thể cần các biến số như năng lượng và lượt?
6. Khi cho phép cấu hình lại điều khiển, vì sao chỉ thay ánh xạ mà không đổi nhãn hướng dẫn có thể làm người chơi hiểu sai luật?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Phím thuộc lớp tín hiệu/ánh xạ, còn hành động mô tả ý định cùng tiền điều kiện và hệ quả. Nếu phím mới vẫn tạo đúng lệnh đó trong cùng ngữ cảnh, luật hành động không đổi; cần kiểm tra cách kích hoạt không vô tình gửi lặp lệnh.
2. Năng lượng là nguồn tiêu hao và cần quy tắc hồi/trần, còn thời gian chờ là điều kiện được sử dụng lại sau khoảng hoặc số lượt xác định. “Khóa” không cho biết cách khắc phục: phải ghi rõ lúc tiêu hao, lúc bắt đầu/giảm bộ đếm và có chạy khi tạm dừng hay không.
3. Trong ví dụ, nghỉ dùng một lượt của ngân sách 12 lượt. Người chơi lấy thêm sức nhưng bỏ cơ hội dùng lượt đó để tiến về cửa; vì thế nghỉ có thể hợp lệ mà làm phiên kết thúc thua.
4. Không nhất thiết. Lựa chọn hợp lệ có thể là một phần của bài toán lập kế hoạch hoặc có ưu điểm về khả năng thực hiện. Cần so sánh trong các trạng thái, bản đồ và nhu cầu điều khiển đại diện, rồi phân biệt người chơi chưa hiểu với hành động thực sự không có vai trò.
5. Trạng thái mang tên xác định ngữ cảnh như đang chơi hay đã kết thúc; các biến số ghi mức tài nguyên và tiến độ trong ngữ cảnh ấy. Tạo một tên trạng thái cho mọi tổ hợp số sẽ làm sơ đồ phình ra, trong khi điều kiện của từng lệnh có thể kiểm tra dữ liệu rõ ràng.
6. Nhãn cũ khiến người chơi làm đúng hướng dẫn nhưng tạo sai lệnh hoặc không tạo lệnh, dễ tưởng rằng hành động bị luật cấm. Hiển thị ánh xạ hiện tại và thử các đường thao tác giúp giữ nhất quán giữa lời hướng dẫn, yêu cầu và kết quả.

</details>

## Checklist nghiệm thu tập hành động

- [ ] Mỗi lệnh có tên, tham số và ý định được mô tả riêng với phím/nút tạo lệnh.
- [ ] Tiền điều kiện, chi phí, hậu điều kiện và lý do từ chối của từng lệnh đều xác định được.
- [ ] Phạm vi kiểm tra lướt bao gồm ô trung gian, không chỉ ô đích.
- [ ] Lệnh không hợp lệ giữ nguyên vị trí, năng lượng và lượt theo hợp đồng.
- [ ] Xem trước không sửa trạng thái; thực thi luôn đánh giá lại trên trạng thái hiện tại.
- [ ] Năng lượng sau hồi/tiêu hao nằm trong khoảng 0–4 của nguyên mẫu.
- [ ] Ca tới cửa ở lượt 12 được xác nhận thắng trước điều kiện thua vì hết lượt.
- [ ] Trạng thái đã thắng/thua không nhận lệnh để thay đổi kết quả phiên.
- [ ] Chính sách nhấn, giữ, thả, đệm và tạm dừng không tạo lệnh thừa ngoài ý định.
- [ ] Phản hồi giải thích điều kiện không đạt mà không hiển thị thành công trước khi luật chấp nhận.
- [ ] Ánh xạ và nhãn hướng dẫn được đối chiếu trên các thiết bị đầu vào đã chọn.

## Ghi nhớ

Tập hành động tốt là một tập lời hứa rõ ràng: người chơi biết mình có thể yêu cầu gì, điều kiện nào cần thỏa và kết quả nào sẽ xuất hiện. Giới hạn có ích khi tạo ra quyết định có thể hiểu được, không phải khi làm cho mọi thao tác đều khó khăn.

Hãy bắt đầu từ một tập động từ nhỏ, viết hợp đồng và tình huống kiểm chứng cho từng động từ. Dùng cùng logic kiểm tra cho xem trước và thực thi, nhưng luôn kiểm tra lại theo trạng thái thực. Khi một thao tác không được chấp nhận, phản hồi lý do mà không lén thay đổi chi phí hoặc kết quả.

## Tài liệu tham khảo

- [Godot Engine — InputMap](https://docs.godotengine.org/en/stable/classes/class_inputmap.html): tra cách quản lý hành động đầu vào được đặt tên và các sự kiện liên kết; không nhầm lớp ánh xạ với luật hợp lệ của game.
- [Godot Engine — Input examples](https://docs.godotengine.org/en/stable/tutorials/inputs/input_examples.html): tra cách phân biệt sự kiện nhấn/thả với việc đọc trạng thái giữ, làm cơ sở chọn chính sách nhận lệnh.
- [Robert Nystrom — State, Game Programming Patterns](https://github.com/munificent/game-programming-patterns/blob/master/book/state.markdown): nguồn gốc của phần tham khảo về tổ chức hành vi và chuyển trạng thái, cùng giới hạn của việc dồn nhiều tổ hợp vào một máy trạng thái.
- [Game Accessibility Guidelines — Allow controls to be remapped / reconfigured](https://gameaccessibilityguidelines.com/allow-controls-to-be-remapped-reconfigured/): tham khảo thiết kế cấu hình điều khiển và hướng dẫn phản ánh ánh xạ hiện tại.
