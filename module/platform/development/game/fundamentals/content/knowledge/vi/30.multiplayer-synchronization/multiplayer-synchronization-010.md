# Kiểm tra luật chơi tại phía có thẩm quyền để hạn chế gian lận

> **Trọng tâm:** phía có thẩm quyền nhận **ý định**, đối chiếu ý định với luật và trạng thái hiện hành, rồi tự tính thay đổi được phép. **Nguyên tắc cốt lõi:** một hành động bị từ chối không được để lại thay đổi dở dang trong trạng thái trò chơi. Người chơi vẫn cần nhận được phản hồi rõ ràng để tiếp tục chơi.

## Mục tiêu học tập

- Phân biệt dữ liệu mà người chơi **đề nghị** với dữ liệu mà phía có thẩm quyền **quyết định**.
- Viết một hợp đồng ý định nhỏ, có kiểu, miền giá trị và trường bắt buộc rõ ràng.
- Tách kiểm tra hình dạng dữ liệu, tư cách thành viên, quyền thao tác và tiền điều kiện luật chơi.
- Chọn thứ tự xử lý xác định cho các ý định đến gần nhau.
- Giữ tài nguyên không âm và bảo toàn tổng lượng nước, tổng hạt trong một mô hình khép kín.
- Chứng minh hành động bị từ chối không làm đổi trạng thái miền trò chơi.
- Giải thích vì sao mã hành động, phiên bản trạng thái và số lượt giải quyết các vấn đề khác nhau.
- Thiết kế phản hồi từ chối và bản ghi đối soát mà không vội kết luận người chơi có ý xấu.

## 1. Bài học này giải quyết điều gì?

Trong trò chơi nhiều người, hai màn hình có thể cùng hiển thị một nhà kính nhưng chưa cùng nhìn thấy một phiên bản trạng thái. Lan vừa tưới cây; Minh vẫn đang xem ảnh chụp trước đó. Một nút bấm hợp lý trên màn hình cũ chưa chắc còn hợp lệ khi được xử lý. Ngoài sai khác tự nhiên ấy, trò chơi còn cần giữ các quy tắc về lượt, quyền chăm sóc và số tài nguyên được tiêu dùng. Nếu mỗi màn hình tự quyết định kết quả cuối cùng, nhóm khó có một câu trả lời thống nhất cho câu hỏi: “Trong phiên chơi này, chuyện gì đã thực sự xảy ra?”

Bài học xây dựng một bộ quyết định luật chơi cho **nhà kính theo lượt**, hoàn toàn trong bộ nhớ. Các hành động chỉ gồm tưới nước, gieo hạt và kết thúc lượt. Ta quan sát cách tiếp nhận một ý định, xác định người thực hiện từ ngữ cảnh đã được tin cậy, kiểm tra tiền điều kiện, thực hiện một chuyển trạng thái nguyên vẹn, ghi dấu quyết định và trả lời. Đây là bài tập lập trình luật chơi có tính phòng vệ, không phải bài thực hành trên một trò chơi hay dịch vụ đang hoạt động.

Trong phạm vi **GAME_DEVELOPMENT_FUNDAMENTALS**, kỹ năng này nối thiết kế luật với vòng lặp cập nhật và đồng bộ nhiều người: luật cần thành hàm kiểm tra được, còn kết quả cần đủ rõ để giao diện và các bản sao cùng hiểu. Việc kiểm tra không chỉ phục vụ công bằng. Nó cũng phát hiện nhầm lượt, thao tác trên giao diện cũ, cấu hình luật thiếu nhất quán và lỗi sửa trạng thái nửa chừng.

**Giới hạn thực hành:** không kết nối mạng, không tạo máy chủ thật, không dùng gói tin thật, không sửa chương trình của bên khác, không xây dựng hay tái hiện hành vi vượt luật. Toàn bộ dữ kiện là trạng thái nhà kính giả lập do chính chương trình tạo. Các ca không hợp lệ là những sai sót nghiệp vụ thông thường trên mô hình đó.

### 1.1. Kiến thức nên có

Bạn nên biết object, `Map`, hàm, điều kiện, vòng lặp và kiểm thử bằng assertion trong JavaScript. Bạn cũng cần hiểu ảnh chụp trạng thái là một bản sao ở một thời điểm và máy trạng thái chuyển từ một trạng thái hợp lệ sang trạng thái hợp lệ khác. Không cần tài khoản dịch vụ, engine game hay thư viện ngoài.

## 2. Thẩm quyền là quyền quyết định kết quả

### 2.1. Ba vai trò khác nhau

| Vai trò | Câu hỏi được trả lời | Ví dụ trong nhà kính |
|---|---|---|
| Giao diện người chơi | Người chơi đang muốn làm gì? | “Tưới ô bắc 2 đơn vị nước” |
| Phía có thẩm quyền | Ý định có được phép ở trạng thái hiện tại không? | Lan đúng lượt, sở hữu ô, còn hành động và đủ nước |
| Bản sao hiển thị | Nên biểu diễn kết quả đã được chấp nhận thế nào? | Hiện độ ẩm mới và giảm lượng nước trong bể |

Tài liệu Unreal Engine mô tả mô hình client–server với trạng thái có thẩm quyền ở server và các thế giới trên client là các bản biểu diễn tương ứng. Đây là nền tảng khái niệm, không phải cam kết rằng mọi luật trò chơi đã được engine kiểm tra thay bạn. [Unreal Engine: Networking Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/networking-overview-for-unreal-engine)

Một hệ thống có thể phân quyền theo đối tượng hoặc loại dữ liệu. Vì vậy, “server-authoritative” phải được cụ thể hóa thành danh sách: ai quyết định kho nước, ai quyết định lượt, ai quyết định cây đã gieo. Trong bài này, **một bộ quyết định duy nhất** sở hữu toàn bộ trạng thái miền nhà kính. Không có chuyển giao thẩm quyền giữa phiên.

### 2.2. Ý định cần nhỏ hơn kết quả

Ý định tưới của bài học có dạng:

```json
{
  "commandId": "c1",
  "expectedRevision": 0,
  "turnNumber": 1,
  "action": "water",
  "plotId": "north",
  "units": 2
}
```

Ý định nói việc muốn làm, ô nào và lượng nước đề nghị. Bộ quyết định tự tra kho nước, độ ẩm, sức chứa, chủ ô và số hành động còn lại. Ý định không chứa trạng thái kho sau hành động, không chứa kết quả gieo và không tự xác nhận quyền thao tác.

Ngữ cảnh người thực hiện, chẳng hạn `{ playerId: "lan" }`, được đưa vào **tham số riêng** của bộ quyết định. Trong bài thực hành, chương trình kiểm thử tự tạo ngữ cảnh đáng tin ấy. Trong sản phẩm, ngữ cảnh phải đến từ lớp xác thực/kết nối đã kiểm tra; một chuỗi `playerId` trong hàm không tự tạo ra danh tính đáng tin. Bài này không triển khai xác thực.

Tài liệu Godot cũng lưu ý API nhiều người không tự bảo đảm tính đúng đắn của luật chơi; logic có thẩm quyền vẫn cần kiểm tra ý định và áp dụng kết quả phù hợp. [Godot: High-level multiplayer](https://docs.godotengine.org/en/stable/tutorials/networking/high_level_multiplayer.html)

### 2.3. Chặn ở giao diện để tiện dùng, kiểm tra ở thẩm quyền để giữ luật

Nút “Gieo” có thể bị làm mờ khi người chơi hết hạt. Điều đó giúp tránh thao tác vô ích. Nhưng ảnh chụp giao diện có thể cũ hoặc một màn hình khác vừa tiêu dùng tài nguyên chung. Vì vậy, bộ quyết định vẫn phải đọc kho hạt hiện hành trước khi chấp nhận.

Đừng để hai bản mô tả luật âm thầm khác nhau. Có thể chia sẻ một số hàm thuần cho dự báo và kiểm tra giao diện, nhưng quyết định cuối cùng vẫn dùng trạng thái và cấu hình do phía có thẩm quyền quản lý. Nếu giao diện dự báo khác kết quả, bản ghi đối soát cần giúp tìm nguyên nhân thay vì tự động quy lỗi cho người chơi.

## 3. Đặc tả nhà kính trước khi viết mã

### 3.1. Dữ kiện của phiên mẫu

- Có hai người chơi theo thứ tự `lan`, `minh`.
- Có hai ô: `north` thuộc Lan, `south` thuộc Minh.
- Bể nước chung ban đầu có **6 đơn vị**; mỗi ô có sức chứa **4 đơn vị**.
- Ban đầu hai ô có độ ẩm 0 và chưa gieo cây.
- Lan có 2 hạt, Minh có 1 hạt.
- Phiên bắt đầu ở pha `CARE`, lượt số 1, Lan đang chơi.
- Mỗi lượt có 2 hành động chăm sóc; tưới và gieo đều tiêu dùng 1 hành động.
- Kết thúc lượt được phép cả khi còn 0, 1 hoặc 2 hành động. Nó chuyển sang người kế tiếp, tăng số lượt và cấp lại 2 hành động.
- Một lần tưới đề nghị số nguyên từ 1 đến 3, không vượt nước trong bể và không vượt sức chứa ô.
- Gieo cần ô chưa có cây, độ ẩm ít nhất 1 và người thực hiện có ít nhất 1 hạt. Gieo không tiêu nước trong mô hình này.

Đây là luật do bài học chọn, không phải quy luật trồng cây ngoài đời. Không có bốc hơi, mưa, tăng trưởng, thu hoạch, giao dịch, tài khoản hay vật phẩm có giá trị thật. Các bài kiểm thử có thể khởi tạo kho nhỏ hơn hoặc độ ẩm khác để kiểm tra biên; tổng tài nguyên chuẩn của mỗi ca được lấy từ chính trạng thái khởi tạo của ca đó.

### 3.2. Những trường do thẩm quyền quản lý

| Trường | Ý nghĩa | Vì sao không lấy kết quả từ giao diện? |
|---|---|---|
| `revision` | Số chuyển trạng thái đã chấp nhận | Dùng để nhận biết màn hình cũ |
| `phase` | Pha hiện hành, ở đây là `CARE` hoặc fixture `CLOSED` | Hành động phải phù hợp vòng đời phiên |
| `turnIndex`, `turnNumber` | Người đang chơi và lượt hiện tại | Quyền theo lượt phải nhất quán |
| `actionsLeft` | Hành động chăm sóc còn lại trong lượt | Một hành động chấp nhận chỉ trừ một lần |
| `reservoir` | Nước chưa phân phối | Không được âm |
| `players[id].seeds` | Hạt chưa gieo của từng người | Gieo tiêu dùng đúng một hạt |
| `plots[id]` | Chủ ô, sức chứa, độ ẩm, cây đã gieo | Kiểm tra quyền và tính hợp lệ theo ô |

`revision` tăng đúng 1 cho **mọi** hành động được chấp nhận, kể cả kết thúc lượt. Nó không tăng khi trả lại một kết quả đã biết hoặc khi từ chối. `turnNumber` chỉ tăng khi kết thúc lượt. Hai số này không thay thế nhau.

### 3.3. Bất biến là tiêu chuẩn xuyên suốt

Gọi `R` là nước trong bể, `M_i` là độ ẩm ô thứ `i`, `C_i` là sức chứa ô đó:

\[
R \ge 0, \qquad 0 \le M_i \le C_i
\]

Vì mô hình khép kín không sinh hoặc mất nước:

\[
R + \sum_i M_i = W_0
\]

Trong đó `W_0` là tổng nước của trạng thái khởi tạo. Khi tưới `u` đơn vị:

\[
R' = R-u, \qquad M_p' = M_p+u
\]

Suy ra tổng mới bằng tổng cũ. Một phép kiểm đơn lẻ như `R' >= 0` chưa đủ chứng minh phương trình bảo toàn. Chương trình phải kiểm cả giá trị đích và quan hệ giữa các giá trị.

Tương tự, nếu `S_j` là hạt trong kho người `j` và `P` là số ô đã gieo:

\[
\sum_j S_j + P = H_0
\]

Gieo chuyển 1 hạt từ kho thành 1 cây, không tạo hạt mới. Khi thêm thu hoạch hoặc thưởng ở một thiết kế khác, cần bổ sung sổ nguồn–đích thay vì giữ nguyên phương trình rồi coi mọi thay đổi là lỗi.

Các bất biến khác:

1. Mọi lượng đếm là số nguyên an toàn, không âm, trong miền thiết kế.
2. `actionsLeft` nằm từ 0 đến 2.
3. Chủ ô và người gieo thuộc danh sách người chơi đã biết.
4. Một hành động từ chối giữ nguyên **toàn bộ trạng thái miền**, không chỉ kho nước.
5. Mỗi ý định được chấp nhận tạo một mã sự kiện và tăng phiên bản đúng một lần.
6. Việc hỏi lại cùng một quyết định không tiêu dùng thêm nước, hạt hoặc hành động.

## 4. Một chuỗi kiểm tra có thể giải thích được

### 4.1. Tách các lớp kiểm tra

| Lớp | Kiểm tra | Ca thông thường không đạt |
|---|---|---|
| Hợp đồng | Object thuần, đủ trường, không thừa trường, action đã biết | Giao diện cũ dùng tên action chưa được hỗ trợ |
| Kiểu và miền | Số nguyên an toàn, lượng tưới 1–3, mã ngắn đúng dạng | Người dùng nhập `1.5` hoặc chuỗi `"2"` |
| Ngữ cảnh | Người thực hiện thuộc phiên | Cửa sổ cũ giữ ngữ cảnh sau khi rời phiên |
| Quyết định đã biết | Mã đã có cùng nội dung hay chưa | Giao diện hỏi lại vì chưa hiển thị phản hồi |
| Pha | Phiên đang cho phép chăm sóc | Nút bấm tới sau khi phiên đã đóng |
| Lượt | Đúng số lượt và đúng người hiện hành | Màn hình vẫn đang hiển thị lượt trước |
| Phiên bản | `expectedRevision` bằng bản hiện hành | Người chơi thao tác trên ảnh chụp cũ |
| Ngân sách hành động | Tưới/gieo còn lượt thao tác | Hai thao tác trước đã tiêu hết hành động |
| Đối tượng và quyền | Ô tồn tại, thuộc người thực hiện | Chọn nhầm ô của bạn cùng chơi |
| Luật riêng | Đủ nước/hạt, không quá đầy, chưa có cây | Chọn tưới nhiều hơn phần sức chứa còn lại |
| Hậu điều kiện | Bất biến đúng sau chuyển trạng thái nháp | Lỗi lập trình trong hàm chuyển trạng thái |

OWASP phân biệt kiểm tra cú pháp/kiểu dữ liệu với kiểm tra ngữ nghĩa trong nghiệp vụ. Bài học áp dụng sự phân biệt ấy vào luật nhà kính; hợp đồng đúng hình dạng chưa đủ để kết luận đúng lượt hoặc đủ tài nguyên. [OWASP: Input Validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html)

### 4.2. Vì sao thứ tự quan trọng?

Một ý định có thể đồng thời cũ phiên bản và chọn ô chưa đủ điều kiện. Bộ quyết định cần một thứ tự ổn định để các lần kiểm thử cho cùng đầu vào nhận cùng mã kết quả. Trong bài, lượt được kiểm trước phiên bản; sau đó mới kiểm ngân sách hành động và ô. Vì thế, một ý định thuộc người chưa đến lượt nhận `NOT_YOUR_TURN`, dù thông tin ô cũng chưa phù hợp.

Thứ tự này là lựa chọn thiết kế được công khai trong bài, không phải chuẩn bắt buộc cho mọi game. Ở sản phẩm có thông tin kín, mức chi tiết phản hồi còn phải tránh tiết lộ trạng thái mà người nhận chưa có quyền xem. Nhà kính mẫu cố ý dùng dữ liệu công khai, không có ô hay vật phẩm bí mật.

### 4.3. Không âm thầm sửa ý nghĩa thao tác

Nếu còn sức chứa 1 mà đề nghị tưới 3, bài học **từ chối toàn bộ**. Không tự giảm còn 1, vì người chơi đang đề nghị một thao tác có ý nghĩa cụ thể và có thể phải trả 1 hành động cho nó. Một game khác có thể chọn “tưới tối đa phần còn thiếu”, nhưng khi ấy đó nên là một action riêng hoặc quy tắc được mô tả rõ. Kết quả cần báo lượng thực tế.

Tương tự, chuỗi `"2"` không được tự ép thành số 2. Hợp đồng đã quy định kiểu số. Việc chuyển nội dung trường nhập của giao diện thành số hợp lệ nên xảy ra trong bộ thích nghi đầu vào, trước khi tạo ý định. Bộ quyết định vẫn kiểm tra lại hợp đồng.

## 5. Từ kiểm tra đến một lần thay đổi nguyên vẹn

### 5.1. Mẫu chuyển trạng thái

Cho trạng thái hiện hành `S`, ngữ cảnh `C`, ý định `I`:

\[
D = validate(S,C,I)
\]

Nếu `D` không đạt, trả kết quả từ chối và giữ nguyên `S`. Nếu đạt, tạo nháp `S_d`, áp dụng thay đổi rồi kiểm tra bất biến:

\[
S_d = apply(copy(S),C,I)
\]

Chỉ sau khi `S_d` hợp lệ mới thay `S` bằng `S_d`. Điều quan trọng là **tất cả** quyết định dùng cùng một trạng thái hiện hành mà thao tác sẽ sửa. Kiểm kho ở một bản rồi ghi ở bản khác không tạo được sự nguyên vẹn chỉ vì có hàm `validate`.

```mermaid
flowchart TD
    A["Ý định và ngữ cảnh đã tin cậy"] --> B{"Hợp đồng hợp lệ?"}
    B -- Không --> R["Trả mã từ chối"]
    B -- Có --> C{"Đã có quyết định cho mã này?"}
    C -- Cùng nội dung --> D["Trả lại quyết định gốc"]
    C -- Khác nội dung --> R
    C -- Chưa --> E{"Pha, lượt, phiên bản, quyền, tài nguyên đúng?"}
    E -- Không --> F["Ghi quyết định từ chối"]
    F --> R
    E -- Có --> G["Tạo trạng thái nháp và áp dụng"]
    G --> H{"Bất biến còn đúng?"}
    H -- Không --> X["Báo lỗi nội bộ, không thay trạng thái gốc"]
    H -- Có --> J["Chốt trạng thái và quyết định"]
    J --> K["Ghi bản đối soát tối thiểu"]
    K --> L["Trả kết quả đã chấp nhận"]
```

Sơ đồ là mô tả logic. Nó không chứng minh tính nguyên vẹn của cơ sở dữ liệu hay của một hệ thống phân tán. Ví dụ JavaScript bên dưới xử lý tuần tự, đồng bộ trong một tiến trình, không có `await` giữa kiểm tra và chốt trạng thái.

### 5.2. Hai hành động đến gần nhau

Giả sử bể còn 2 nước, hai người đều đang xem số 2. Hệ thống không thể kết luận “mỗi người đều thấy đủ” rồi chấp nhận hai lần tiêu 2 trên cùng một trạng thái. Cần một trật tự quyết định hoặc một cơ chế giao dịch phù hợp.

Trong mô hình theo lượt, chỉ người hiện hành được thao tác. Ngay cả với hai ý định hợp lệ của cùng người, lần đầu tăng `revision`; ý định thứ hai mang `expectedRevision` cũ sẽ bị từ chối. Giao diện đọc trạng thái mới, rồi người chơi quyết định có tạo ý định mới không. Bài học chọn cách bảo thủ ấy để lý do chấp nhận/từ chối dễ quan sát.

Không nên sao chép cách kiểm phiên bản toàn cục này sang mọi game thời gian thực mà không cân nhắc. Với cảnh lớn, thay đổi không liên quan cũng có thể làm ý định bị cũ. Các thiết kế khác có thể dùng phiên bản theo đối tượng hoặc xử lý input theo tick, nhưng vẫn cần định nghĩa rõ phạm vi xung đột và nguồn trạng thái dùng để quyết định.

### 5.3. Lỗi lập trình khác từ chối nghiệp vụ

`WATER_SHORTAGE` là kết quả dự kiến: người chơi cần thông tin để chọn hành động khác. Ngược lại, bất biến sai sau khi áp dụng một chuyển trạng thái đã được chấp nhận là dấu hiệu lỗi nội bộ. Không nên nuốt lỗi đó rồi báo “bạn hết nước”.

Trong ví dụ, assertion hậu điều kiện được thực hiện trên bản nháp **trước khi** gán lại trạng thái. Nếu assertion thất bại, chương trình kiểm thử dừng và trạng thái gốc chưa bị thay. Đây là cơ chế phát hiện lỗi lập trình trong bài tập, không phải chiến lược khôi phục hoàn chỉnh cho sản phẩm.

## 6. Mã ý định, số lượt và phiên bản không trùng vai trò

| Thành phần | Trả lời câu hỏi | Không tự giải quyết điều gì? |
|---|---|---|
| `commandId` | Đây có phải ý định đã được quyết định trong phiên của người này? | Không chứng minh người gửi là ai |
| `turnNumber` | Ý định thuộc lượt nào? | Không cho biết toàn bộ trạng thái đã thay đổi ra sao |
| `expectedRevision` | Người chơi dựa trên phiên bản nào? | Không cấp quyền chăm sóc một ô |
| Ngữ cảnh người thực hiện | Luật đang xét cho thành viên nào? | Không làm một thao tác sai luật thành hợp lệ |
| `eventId` | Quyết định chấp nhận nào đã tạo thay đổi? | Không thay thế nhật ký hay lưu trữ bền vững |

### 6.1. Hỏi lại một quyết định đã biết

Nếu kết quả tưới đã được xử lý nhưng giao diện chưa cập nhật, ứng dụng có thể hỏi lại cùng `commandId` và cùng nội dung. Bài học trả quyết định gốc với `duplicate: true`, không áp dụng chuyển trạng thái lần nữa. Việc đối chiếu quyết định đã biết diễn ra trước kiểm tra phiên bản và lượt: kết quả cũ vẫn là kết quả của ý định cũ, kể cả trạng thái hiện tại đã tiến lên.

Để không nhầm hai việc khác nhau, cùng một mã nhưng nội dung khác trả `COMMAND_ID_CONFLICT`. Đây chỉ là kiểm tra nhất quán của hợp đồng mô hình. Không có cơ chế mạng hay công cụ giao tiếp nào trong ví dụ.

### 6.2. Giữ cả quyết định từ chối có nghĩa gì?

Mô hình lưu các quyết định nghiệp vụ sau khi hợp đồng và thành viên hợp lệ. Ví dụ một ý định nhận `STALE_REVISION`. Hỏi lại đúng ý định đó sẽ vẫn nhận quyết định gốc, kèm phiên bản hiện tại riêng. Muốn đề nghị một thao tác dựa trên trạng thái mới, giao diện cần tạo `commandId` mới.

Đó là lựa chọn cố ý để một mã luôn có một quyết định ổn định. Nếu nhóm chỉ lưu kết quả thành công, phải giải thích rõ một yêu cầu từng bị từ chối có được đánh giá lại sau này không. Dù chọn cách nào, kiểm thử cần bao phủ chính sách đã chọn.

### 6.3. Quyết định gốc khác trạng thái hiện tại

Phản hồi có `decisionRevision` của thời điểm quyết định, và `currentRevision` tại thời điểm trả lời. Hai số có thể khác nhau khi hỏi lại. Phản hồi không gắn một ảnh chụp cũ vào nhãn “trạng thái mới nhất”. Giao diện lấy ảnh chụp hiện tại qua `view()` của mô hình nếu cần.

Việc lưu quyết định trong ví dụ chỉ tồn tại trong bộ nhớ và phiên hữu hạn của bài tập. Không có bảo đảm qua khởi động lại. Trong sản phẩm, phạm vi phiên, thời gian giữ mã, giới hạn bộ nhớ và tính nguyên vẹn giữa lưu trạng thái với lưu quyết định đều phải được thiết kế, không thể suy ra từ một `Map`.

## 7. Phản hồi từ chối cũng là một phần của trải nghiệm

Một người chơi chọn nhầm ô cần biết “Ô này không thuộc quyền chăm sóc của bạn”, không cần bị buộc tội. Một thao tác cũ cần thông tin “Nhà kính đã thay đổi, hãy xem trạng thái mới”. Tần suất từ chối là dữ kiện để tìm vấn đề, không tự tạo thành bằng chứng về động cơ.

| Mã mô hình | Ý nghĩa cho giao diện | Gợi ý trình bày |
|---|---|---|
| `INVALID_COMMAND` | Hợp đồng ý định chưa đúng | Thông báo thao tác chưa được hỗ trợ, ghi chẩn đoán phiên bản giao diện |
| `NOT_MEMBER` | Không có thành viên phù hợp trong ngữ cảnh | Đưa về trạng thái chờ tham gia hợp lệ |
| `PHASE_CLOSED` | Không còn ở pha chăm sóc | Tắt thao tác và hiện trạng thái phiên |
| `STALE_TURN` | Số lượt không khớp | Làm mới thông tin lượt |
| `NOT_YOUR_TURN` | Người này chưa đến lượt | Hiện người đang chơi |
| `STALE_REVISION` | Ảnh chụp dùng để đề nghị đã cũ | Cập nhật trạng thái; không âm thầm tạo ý định khác |
| `NO_ACTIONS` | Hết hành động chăm sóc | Cho phép kết thúc lượt |
| `UNKNOWN_PLOT` | Ô không nằm trong mô hình phiên | Bỏ lựa chọn ô cũ |
| `NOT_OWNER` | Không có quyền chăm sóc ô đó | Giữ lựa chọn hoặc gợi ý ô của chính mình |
| `CAPACITY` | Lượng tưới vượt phần sức chứa còn lại | Hiện sức chứa còn lại |
| `WATER_SHORTAGE` | Bể không đủ nước | Hiện số nước hiện có |
| `OCCUPIED` | Ô đã gieo | Cập nhật biểu tượng cây |
| `SOIL_DRY` | Ô chưa đủ ẩm để gieo | Gợi ý hành động tưới nếu còn được phép |
| `SEED_SHORTAGE` | Người thực hiện hết hạt | Hiện kho hạt của người đó |
| `COMMAND_ID_CONFLICT` | Mã ý định bị dùng không nhất quán | Giữ trạng thái, kiểm tra lỗi quản lý mã trong ứng dụng |

Trong trò chơi có dữ liệu riêng tư, đừng bê nguyên bảng chi tiết này thành phản hồi công khai. Phản hồi cho người chơi và chẩn đoán nội bộ có thể có mức chi tiết khác nhau. Ở đây mọi dữ kiện mô phỏng đều công khai và tên người chơi là nhãn giả.

## 8. Bản ghi đối soát: biết quyết định nào đã xảy ra

Bản ghi trong bài chỉ gồm: số thứ tự bản ghi, nhãn người chơi giả lập, mã ý định nếu hợp lệ về dạng, loại hành động nếu đã biết, chấp nhận/từ chối, mã lý do, phiên bản lúc quyết định và mã sự kiện nếu có. Không lưu toàn bộ object đầu vào hay chuỗi nội dung tùy ý. Các trường dạng mã đều bị giới hạn độ dài và bảng ký tự trong hợp đồng.

Đây là nhật ký tối thiểu để đọc lại một ca kiểm thử, không phải kho dữ liệu điều tra. Theo hướng dẫn logging của OWASP, cần chọn dữ liệu có ích cho mục đích cụ thể, tránh ghi bí mật và dữ liệu nhạy cảm không cần thiết. [OWASP: Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)

Một quyết định đã biết được trả lại sẽ **không tạo thêm bản ghi quyết định** trong ví dụ. Nếu sản phẩm muốn đếm số lần hỏi lại, nên tách metric vận hành khỏi bản ghi “đã áp dụng hành động”. Nếu không, người đọc có thể tưởng một lần tưới đã được áp dụng nhiều lần chỉ vì có nhiều lần nhận phản hồi.

Bản ghi đối soát không thuộc trạng thái miền trò chơi. Khi từ chối, nhật ký có thể thêm một dòng trong khi `view()` vẫn bằng trước đó. Câu “từ chối không thay đổi gì” phải nói rõ phạm vi: không thay đổi lượt, tài nguyên, ô và phiên bản trò chơi; không có nghĩa hệ thống không được ghi nhận rằng đã từ chối.

## 9. Ví dụ hoàn chỉnh: bộ quyết định luật nhà kính

**Hợp đồng của sản phẩm mẫu:** đầu vào là trạng thái phiên chuẩn ở mục 3, ngữ cảnh Lan/Minh do harness tin cậy cung cấp và sáu ý định mới theo bảng dưới. Mỗi ý định lấy phiên bản và số lượt hiện hành ngay trước bước của nó. Đầu ra gồm trạng thái miền qua `view()`, quyết định trả về từ `handle()` và bản ghi đối soát qua `audit()`; không có dữ liệu hay tác động ngoài bộ nhớ.

| Bước | Ý định hợp lệ | `revision` sau bước | Bể nước | Ẩm bắc / nam | Hành động còn lại / người hiện hành |
|---|---|---:|---:|---|---|
| 1 | Lan tưới bắc 2 | 1 | 4 | 2 / 0 | 1 / Lan |
| 2 | Lan gieo bắc | 2 | 4 | 2 / 0 | 0 / Lan |
| 3 | Lan kết thúc lượt | 3 | 4 | 2 / 0 | 2 / Minh |
| 4 | Minh tưới nam 1 | 4 | 3 | 2 / 1 | 1 / Minh |
| 5 | Minh gieo nam | 5 | 3 | 2 / 1 | 0 / Minh |
| 6 | Minh kết thúc lượt | 6 | 3 | 2 / 1 | 2 / Lan |

Cuối chuỗi: lượt 3 bắt đầu; Lan còn 1 hạt, Minh còn 0, mỗi ô có một cây và có sáu bản ghi quyết định được chấp nhận. Quyết định cuối là `APPLIED`, sự kiện `e6`, `decisionRevision = currentRevision = 6`, `duplicate = false`. Hai tổng kiểm chứng được là nước `3 + 2 + 1 = 6` và hạt/cây `1 + 0 + 2 = 3`. Kịch bản đầu tiên trong mã kiểm tra chuỗi này; ma trận sau đó kiểm các fixture độc lập, không nối tài nguyên vào chuỗi chuẩn.

**Bốn lựa chọn thiết kế có chủ đích:**

1. **Ý định nhỏ, ngữ cảnh riêng:** người chơi chỉ đề nghị tưới/gieo; kho và quyền lấy từ trạng thái hiện hành. Nhờ vậy, kiểm hợp đồng không bị nhầm với quyết định tài nguyên hoặc danh tính.
2. **Tạo nháp rồi chốt:** so sánh tổng bảo toàn trên nháp trước khi thay trạng thái gốc. Một từ chối nghiệp vụ không tiêu nước, hạt hay hành động, còn lỗi hậu điều kiện dừng kiểm thử thay vì giả làm một kết quả bình thường.
3. **Bản hiện hành và quyết định lịch sử tách nhau:** `revision` nhận biết trạng thái cũ; bảng quyết định giữ ý nghĩa của mã ý định. Hỏi lại bước 1 sau bước 6 trả quyết định ở bản 1 và báo bản hiện tại 6, không tưới lần nữa.
4. **Kiểm đầu ra lẫn bất biến:** một tổng đúng vẫn có thể đi kèm tưới nhầm ô. Vì vậy harness kiểm cả ô đích, kho nguồn, lượt, hạt, sự kiện và tính độc lập của bản sao.

**Nhánh ngoại lệ đầu-cuối:** ngay sau bước 1, nếu một ý định gieo mới của Lan còn dựa trên bản 0, kết quả là `STALE_REVISION`; bể vẫn 4, bắc vẫn ẩm 2, Lan vẫn 2 hạt, còn 1 hành động và bản vẫn 1. Giao diện đọc lại trạng thái, cho người chơi xem rồi mới tạo ý định mã mới nếu vẫn muốn gieo. Đây là nhánh riêng minh họa màn hình cũ ở mục 11.2, không thay đổi bảng sáu bước thành công. Ca vừa đủ sức chứa và các ca thiếu nước được kiểm trong ma trận bằng trạng thái đầu riêng.

### 9.1. Cách chạy và phạm vi

Lưu **toàn bộ khối JavaScript duy nhất** dưới đây thành `greenhouse-authority.cjs`, rồi chạy `node greenhouse-authority.cjs` trong môi trường Node.js có `structuredClone` và hỗ trợ private field của class. Không cần cài gói. Chương trình chỉ tạo object, thực hiện chuyển trạng thái và kiểm thử trong bộ nhớ; không mở kết nối, không đọc tệp, không ghi tệp, không dùng đồng hồ hay ngẫu nhiên.

Tên file là hướng dẫn cho người học tự chạy, không phải một thành phần phải triển khai lên dịch vụ. `assert` ở chế độ strict giúp các so sánh không tự ép kiểu; API này được mô tả trong tài liệu chính thức Node.js. [Node.js: Assert](https://nodejs.org/api/assert.html)

`Number.isSafeInteger` được dùng cho số lượt, phiên bản và lượng đếm. Đặc tả ECMAScript định nghĩa phép kiểm này trên miền số nguyên có thể phân biệt chính xác bằng kiểu `Number`; nó không tự áp đặt luật “tưới từ 1 đến 3”, nên mã vẫn cần kiểm tra giới hạn nghiệp vụ riêng. [ECMAScript: Number.isSafeInteger](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.issafeinteger)

### 9.2. Mã nguồn đầy đủ

```javascript
"use strict";
const assert = require("node:assert/strict");

const clone = value => structuredClone(value);
const isCount = (value, min = 0, max = Number.MAX_SAFE_INTEGER) =>
  Number.isSafeInteger(value) && value >= min && value <= max;
const isCode = value =>
  typeof value === "string" && /^[a-z][a-z0-9_]{0,23}$/.test(value);
const SHAPES = Object.freeze({
  water: ["action", "commandId", "expectedRevision", "plotId", "turnNumber", "units"],
  plant: ["action", "commandId", "expectedRevision", "plotId", "turnNumber"],
  end_turn: ["action", "commandId", "expectedRevision", "turnNumber"]
});

function validCommand(command) {
  // Đầu vào của mô hình là object dữ liệu thuần do chính harness tạo.
  if (!command || Object.getPrototypeOf(command) !== Object.prototype) return false;
  if (typeof command.action !== "string" ||
      !Object.hasOwn(SHAPES, command.action)) return false;
  const actual = Object.keys(command).sort();
  const expected = SHAPES[command.action];
  if (actual.length !== expected.length ||
      actual.some((key, index) => key !== expected[index])) return false;
  if (!isCode(command.commandId) || !isCount(command.expectedRevision) ||
      !isCount(command.turnNumber, 1)) return false;
  if (command.action !== "end_turn" && !isCode(command.plotId)) return false;
  if (command.action === "water" && !isCount(command.units, 1, 3)) return false;
  return true;
}

function signature(command) {
  // Chỉ gọi sau validCommand; mảng có thứ tự trường cố định.
  return JSON.stringify([
    command.action, command.expectedRevision, command.turnNumber,
    command.plotId ?? null, command.units ?? null
  ]);
}

function initialState() {
  return {
    revision: 0,
    phase: "CARE",
    order: ["lan", "minh"],
    turnIndex: 0,
    turnNumber: 1,
    actionsLeft: 2,
    reservoir: 6,
    players: { lan: { seeds: 2 }, minh: { seeds: 1 } },
    plots: {
      north: { owner: "lan", capacity: 4, moisture: 0, plant: null },
      south: { owner: "minh", capacity: 4, moisture: 0, plant: null }
    }
  };
}

function totals(state) {
  const plots = Object.values(state.plots);
  return {
    water: state.reservoir + plots.reduce((sum, plot) => sum + plot.moisture, 0),
    seeds: Object.values(state.players).reduce((sum, player) => sum + player.seeds, 0)
      + plots.filter(plot => plot.plant !== null).length
  };
}

class GreenhouseAuthority {
  #state;
  #baseline;
  #receipts = new Map();
  #audit = [];
  #auditSequence = 0;

  constructor(start = initialState()) {
    this.#state = clone(start);
    this.#baseline = totals(this.#state);
    this.#assertState(this.#state);
  }

  view() { return clone(this.#state); }
  audit() { return clone(this.#audit); }

  #assertState(state) {
    assert.deepEqual(state.order, ["lan", "minh"]);
    assert.deepEqual(Object.keys(state.players).sort(), ["lan", "minh"]);
    assert.deepEqual(Object.keys(state.plots).sort(), ["north", "south"]);
    assert.ok(state.phase === "CARE" || state.phase === "CLOSED");
    assert.ok(isCount(state.revision));
    assert.ok(isCount(state.turnNumber, 1));
    assert.ok(isCount(state.turnIndex, 0, state.order.length - 1));
    assert.ok(isCount(state.actionsLeft, 0, 2));
    assert.ok(isCount(state.reservoir, 0, 1_000_000));
    for (const player of Object.values(state.players)) {
      assert.ok(isCount(player.seeds, 0, 1_000_000));
    }
    for (const plot of Object.values(state.plots)) {
      assert.ok(state.order.includes(plot.owner));
      assert.ok(isCount(plot.capacity, 1, 1_000_000));
      assert.ok(isCount(plot.moisture, 0, plot.capacity));
      assert.ok(plot.plant === null || plot.plant.by === plot.owner);
    }
    assert.deepEqual(totals(state), this.#baseline);
    assert.ok(isCount(this.#baseline.water));
    assert.ok(isCount(this.#baseline.seeds));
  }

  #finish(actor, command, ok, code, eventId = null, remember = false) {
    const decision = {
      commandId: command?.commandId ?? null,
      ok,
      code,
      decisionRevision: this.#state.revision,
      eventId
    };
    if (remember) {
      this.#receipts.set(`${actor}/${command.commandId}`, {
        signature: signature(command),
        decision: clone(decision)
      });
    }
    this.#audit.push({
      sequence: ++this.#auditSequence,
      actor,
      commandId: decision.commandId,
      action: command?.action ?? null,
      ok,
      code,
      revision: this.#state.revision,
      eventId
    });
    // Chỉ giữ 64 quyết định gần nhất để đọc trong bài tập.
    if (this.#audit.length > 64) this.#audit.shift();
    return { ...clone(decision), duplicate: false, currentRevision: this.#state.revision };
  }

  handle(context, command) {
    const playerId = context?.playerId;
    const actor = typeof playerId === "string" && this.#state.order.includes(playerId)
      ? playerId : null;
    if (!validCommand(command)) {
      // Không đưa trường tùy ý từ đầu vào sai hợp đồng vào audit.
      return this.#finish(actor, null, false, "INVALID_COMMAND");
    }
    if (actor === null) {
      return this.#finish(null, command, false, "NOT_MEMBER");
    }
    const key = `${actor}/${command.commandId}`;
    const known = this.#receipts.get(key);
    if (known) {
      if (known.signature !== signature(command)) {
        return this.#finish(actor, command, false, "COMMAND_ID_CONFLICT");
      }
      return {
        ...clone(known.decision),
        duplicate: true,
        currentRevision: this.#state.revision
      };
    }

    const state = this.#state;
    const refuse = code => this.#finish(actor, command, false, code, null, true);
    if (state.phase !== "CARE") return refuse("PHASE_CLOSED");
    if (command.turnNumber !== state.turnNumber) return refuse("STALE_TURN");
    if (state.order[state.turnIndex] !== actor) return refuse("NOT_YOUR_TURN");
    if (command.expectedRevision !== state.revision) return refuse("STALE_REVISION");

    if (command.action !== "end_turn") {
      if (state.actionsLeft === 0) return refuse("NO_ACTIONS");
      if (!Object.hasOwn(state.plots, command.plotId)) return refuse("UNKNOWN_PLOT");
      const plot = state.plots[command.plotId];
      if (plot.owner !== actor) return refuse("NOT_OWNER");
      if (command.action === "water") {
        if (plot.moisture + command.units > plot.capacity) return refuse("CAPACITY");
        if (state.reservoir < command.units) return refuse("WATER_SHORTAGE");
      } else {
        if (plot.plant !== null) return refuse("OCCUPIED");
        if (plot.moisture < 1) return refuse("SOIL_DRY");
        if (state.players[actor].seeds < 1) return refuse("SEED_SHORTAGE");
      }
    }

    const next = clone(state);
    if (command.action === "end_turn") {
      next.turnIndex = (next.turnIndex + 1) % next.order.length;
      next.turnNumber += 1;
      next.actionsLeft = 2;
    } else if (command.action === "water") {
      next.reservoir -= command.units;
      next.plots[command.plotId].moisture += command.units;
      next.actionsLeft -= 1;
    } else {
      next.players[actor].seeds -= 1;
      next.plots[command.plotId].plant = { by: actor };
      next.actionsLeft -= 1;
    }
    next.revision += 1;
    this.#assertState(next); // Sai hậu điều kiện: dừng trước khi thay trạng thái gốc.
    this.#state = next;
    return this.#finish(actor, command, true, "APPLIED", `e${next.revision}`, true);
  }
}

// Harness cục bộ: ngữ cảnh là dữ kiện tin cậy do chính bài kiểm thử tạo.
const LAN = Object.freeze({ playerId: "lan" });
const MINH = Object.freeze({ playerId: "minh" });
let nextCommand = 0;
let scenarios = 0;
function intent(game, action, fields = {}, commandId = `c${++nextCommand}`) {
  const state = game.view();
  return {
    commandId,
    expectedRevision: state.revision,
    turnNumber: state.turnNumber,
    action,
    ...fields
  };
}
function scenario(name, run) {
  try { run(); scenarios += 1; }
  catch (error) { error.message = `${name}: ${error.message}`; throw error; }
}
function accepted(game, context, command) {
  const result = game.handle(context, command);
  assert.equal(result.ok, true);
  assert.equal(result.code, "APPLIED");
  assert.equal(result.duplicate, false);
  return result;
}
function refusedUnchanged(game, context, command, code) {
  const before = game.view();
  const result = game.handle(context, command);
  assert.equal(result.ok, false);
  assert.equal(result.code, code);
  assert.deepEqual(game.view(), before);
  return result;
}

scenario("hai lượt chăm sóc hoàn chỉnh", () => {
  const game = new GreenhouseAuthority();
  accepted(game, LAN, intent(game, "water", { plotId: "north", units: 2 }));
  accepted(game, LAN, intent(game, "plant", { plotId: "north" }));
  accepted(game, LAN, intent(game, "end_turn"));
  accepted(game, MINH, intent(game, "water", { plotId: "south", units: 1 }));
  accepted(game, MINH, intent(game, "plant", { plotId: "south" }));
  const final = accepted(game, MINH, intent(game, "end_turn"));
  const state = game.view();
  assert.equal(final.eventId, "e6");
  assert.equal(state.revision, 6);
  assert.equal(state.turnNumber, 3);
  assert.equal(state.turnIndex, 0);
  assert.equal(state.actionsLeft, 2);
  assert.equal(state.reservoir, 3);
  assert.equal(state.players.lan.seeds, 1);
  assert.equal(state.players.minh.seeds, 0);
  assert.deepEqual(totals(state), { water: 6, seeds: 3 });
  assert.equal(game.audit().length, 6);
});

scenario("giá trị và hợp đồng chưa đúng", () => {
  const game = new GreenhouseAuthority();
  for (const units of [0, -1, 4, 1.5, NaN, Infinity, "2"]) {
    refusedUnchanged(game, LAN,
      intent(game, "water", { plotId: "north", units }), "INVALID_COMMAND");
  }
  const missing = intent(game, "water", { units: 1 });
  refusedUnchanged(game, LAN, missing, "INVALID_COMMAND");
  refusedUnchanged(game, LAN, intent(game, "waters", { plotId: "north", units: 1 }),
    "INVALID_COMMAND");
  refusedUnchanged(game, LAN, intent(game, "end_turn", { plotId: "north" }),
    "INVALID_COMMAND");
  const oldFormat = intent(game, "water", { plotId: "north", units: 1, label: "north" });
  refusedUnchanged(game, LAN, oldFormat, "INVALID_COMMAND");
  assert.ok(game.audit().every(row => row.commandId === null && row.action === null));
});

scenario("ngữ cảnh chưa là thành viên", () => {
  const game = new GreenhouseAuthority();
  refusedUnchanged(game, { playerId: "visitor" }, intent(game, "end_turn"), "NOT_MEMBER");
  refusedUnchanged(game, undefined, intent(game, "end_turn"), "NOT_MEMBER");
});
scenario("chưa tới lượt", () => {
  const game = new GreenhouseAuthority();
  refusedUnchanged(game, MINH,
    intent(game, "water", { plotId: "south", units: 1 }), "NOT_YOUR_TURN");
});
scenario("số lượt không khớp", () => {
  const game = new GreenhouseAuthority();
  const command = intent(game, "end_turn");
  command.turnNumber = 2;
  refusedUnchanged(game, LAN, command, "STALE_TURN");
});
scenario("phiên bản không khớp", () => {
  const game = new GreenhouseAuthority();
  const command = intent(game, "end_turn");
  command.expectedRevision = 1;
  refusedUnchanged(game, LAN, command, "STALE_REVISION");
});
scenario("ô không có trong phiên", () => {
  const game = new GreenhouseAuthority();
  refusedUnchanged(game, LAN,
    intent(game, "water", { plotId: "east", units: 1 }), "UNKNOWN_PLOT");
});
scenario("chọn nhầm ô người khác", () => {
  const game = new GreenhouseAuthority();
  refusedUnchanged(game, LAN,
    intent(game, "water", { plotId: "south", units: 1 }), "NOT_OWNER");
});
scenario("hết hành động nhưng được kết thúc lượt", () => {
  const game = new GreenhouseAuthority();
  accepted(game, LAN, intent(game, "water", { plotId: "north", units: 1 }));
  accepted(game, LAN, intent(game, "water", { plotId: "north", units: 1 }));
  refusedUnchanged(game, LAN,
    intent(game, "water", { plotId: "north", units: 1 }), "NO_ACTIONS");
  accepted(game, LAN, intent(game, "end_turn"));
  assert.equal(game.view().actionsLeft, 2);
  assert.equal(game.view().turnIndex, 1);
});
scenario("đất khô chưa gieo được", () => {
  const game = new GreenhouseAuthority();
  refusedUnchanged(game, LAN, intent(game, "plant", { plotId: "north" }), "SOIL_DRY");
});
scenario("hết hạt", () => {
  const start = initialState();
  start.plots.north.moisture = 1;
  start.players.lan.seeds = 0;
  const game = new GreenhouseAuthority(start);
  refusedUnchanged(game, LAN, intent(game, "plant", { plotId: "north" }), "SEED_SHORTAGE");
});
scenario("ô đã gieo", () => {
  const start = initialState();
  start.plots.north.moisture = 1;
  start.plots.north.plant = { by: "lan" };
  const game = new GreenhouseAuthority(start);
  refusedUnchanged(game, LAN, intent(game, "plant", { plotId: "north" }), "OCCUPIED");
});
scenario("pha đã đóng", () => {
  const start = initialState();
  start.phase = "CLOSED";
  const game = new GreenhouseAuthority(start);
  refusedUnchanged(game, LAN, intent(game, "end_turn"), "PHASE_CLOSED");
});
scenario("tưới vừa đầy", () => {
  const start = initialState();
  start.plots.north.moisture = 1;
  const game = new GreenhouseAuthority(start);
  accepted(game, LAN, intent(game, "water", { plotId: "north", units: 3 }));
  assert.equal(game.view().plots.north.moisture, 4);
  assert.deepEqual(totals(game.view()), { water: 7, seeds: 3 });
});

scenario("hỏi lại kết quả thành công ở trạng thái mới", () => {
  const game = new GreenhouseAuthority();
  const command = intent(game, "water", { plotId: "north", units: 1 }, "water1");
  const first = accepted(game, LAN, command);
  accepted(game, LAN, intent(game, "end_turn"));
  const before = game.view();
  const again = game.handle(LAN, command);
  assert.equal(again.ok, true);
  assert.equal(again.duplicate, true);
  assert.equal(again.eventId, first.eventId);
  assert.equal(again.decisionRevision, 1);
  assert.equal(again.currentRevision, 2);
  assert.deepEqual(game.view(), before);
  assert.equal(game.audit().length, 2);
  again.code = "local_note";
  assert.equal(game.handle(LAN, command).code, "APPLIED");
});
scenario("hỏi lại quyết định từ chối vẫn giữ nghĩa gốc", () => {
  const game = new GreenhouseAuthority();
  const command = intent(game, "plant", { plotId: "north" }, "plant1");
  refusedUnchanged(game, LAN, command, "SOIL_DRY");
  accepted(game, LAN, intent(game, "water", { plotId: "north", units: 1 }));
  const again = refusedUnchanged(game, LAN, command, "SOIL_DRY");
  assert.equal(again.duplicate, true);
  assert.equal(again.decisionRevision, 0);
  assert.equal(again.currentRevision, 1);
  accepted(game, LAN, intent(game, "plant", { plotId: "north" }, "plant2"));
});
scenario("mã ý định không nhất quán nội dung", () => {
  const game = new GreenhouseAuthority();
  const command = intent(game, "water", { plotId: "north", units: 1 }, "water1");
  accepted(game, LAN, command);
  const changed = { ...command, units: 2 };
  refusedUnchanged(game, LAN, changed, "COMMAND_ID_CONFLICT");
  assert.equal(game.view().reservoir, 5);
});
scenario("không để tham chiếu bên ngoài sửa trạng thái nội bộ", () => {
  const start = initialState();
  const game = new GreenhouseAuthority(start);
  start.reservoir = 0;
  const copy = game.view();
  copy.players.lan.seeds = 0;
  assert.equal(game.view().reservoir, 6);
  assert.equal(game.view().players.lan.seeds, 2);
  accepted(game, LAN, intent(game, "water", { plotId: "north", units: 1 }));
  const auditCopy = game.audit();
  auditCopy[0].code = "local_note";
  assert.equal(game.audit()[0].code, "APPLIED");
});
scenario("phạm vi mã riêng cho từng thành viên", () => {
  const game = new GreenhouseAuthority();
  accepted(game, LAN, intent(game, "water", { plotId: "north", units: 1 }, "shared1"));
  accepted(game, LAN, intent(game, "end_turn"));
  const result = accepted(game, MINH,
    intent(game, "water", { plotId: "south", units: 1 }, "shared1"));
  assert.equal(result.eventId, "e3");
  assert.equal(result.duplicate, false);
});
scenario("hai ý định cùng dựa trên một ảnh chụp", () => {
  const game = new GreenhouseAuthority();
  const first = intent(game, "water", { plotId: "north", units: 1 });
  const second = intent(game, "water", { plotId: "north", units: 1 });
  accepted(game, LAN, first);
  refusedUnchanged(game, LAN, second, "STALE_REVISION");
  accepted(game, LAN, intent(game, "water", { plotId: "north", units: 1 }));
  assert.equal(game.view().reservoir, 4);
  assert.equal(game.view().actionsLeft, 0);
});
scenario("được kết thúc lượt sớm và quay lại đúng người", () => {
  const game = new GreenhouseAuthority();
  for (let i = 0; i < 4; i += 1) {
    accepted(game, i % 2 === 0 ? LAN : MINH, intent(game, "end_turn"));
  }
  const state = game.view();
  assert.equal(state.turnIndex, 0);
  assert.equal(state.turnNumber, 5);
  assert.equal(state.revision, 4);
  assert.equal(state.actionsLeft, 2);
  assert.deepEqual(totals(state), { water: 6, seeds: 3 });
});

// Ma trận biên nghiệp vụ: 7 mức nước x 5 mức ẩm x 3 lượng tưới = 105 ca.
for (let water = 0; water <= 6; water += 1) {
  for (let moisture = 0; moisture <= 4; moisture += 1) {
    for (let units = 1; units <= 3; units += 1) {
      scenario(`water_${water}_${moisture}_${units}`, () => {
        const start = initialState();
        start.reservoir = water;
        start.plots.north.moisture = moisture;
        const game = new GreenhouseAuthority(start);
        const before = game.view();
        const command = intent(game, "water", { plotId: "north", units });
        const expected = moisture + units > 4 ? "CAPACITY"
          : water < units ? "WATER_SHORTAGE" : "APPLIED";
        if (expected === "APPLIED") {
          accepted(game, LAN, command);
          assert.equal(game.view().reservoir, water - units);
          assert.equal(game.view().plots.north.moisture, moisture + units);
          assert.equal(game.view().actionsLeft, 1);
        } else {
          refusedUnchanged(game, LAN, command, expected);
        }
        assert.deepEqual(totals(game.view()), totals(before));
      });
    }
  }
}

// Ma trận gieo: 3 mức hạt x 5 mức ẩm x 2 trạng thái ô = 30 ca.
for (let seeds = 0; seeds <= 2; seeds += 1) {
  for (let moisture = 0; moisture <= 4; moisture += 1) {
    for (const occupied of [false, true]) {
      scenario(`plant_${seeds}_${moisture}_${occupied}`, () => {
        const start = initialState();
        start.players.lan.seeds = seeds;
        start.plots.north.moisture = moisture;
        start.plots.north.plant = occupied ? { by: "lan" } : null;
        const game = new GreenhouseAuthority(start);
        const before = game.view();
        const command = intent(game, "plant", { plotId: "north" });
        const expected = occupied ? "OCCUPIED" : moisture < 1 ? "SOIL_DRY"
          : seeds < 1 ? "SEED_SHORTAGE" : "APPLIED";
        if (expected === "APPLIED") {
          accepted(game, LAN, command);
          assert.equal(game.view().players.lan.seeds, seeds - 1);
          assert.deepEqual(game.view().plots.north.plant, { by: "lan" });
          assert.equal(game.view().plots.north.moisture, moisture);
          assert.equal(game.view().actionsLeft, 1);
        } else {
          refusedUnchanged(game, LAN, command, expected);
        }
        assert.deepEqual(totals(game.view()), totals(before));
      });
    }
  }
}
console.log(`PASS ${scenarios} scenarios`);
```

### 9.3. Đọc kết quả đúng mức

Kết quả mong đợi khi chạy nguyên khối mã:

```text
PASS 156 scenarios
```

Dòng kết thúc cho biết số **nhóm kịch bản** đã chạy thành công, không phải số assertion và cũng không phải bằng chứng hệ thống trực tuyến đã an toàn. Trong đó có 105 tổ hợp tưới và 30 tổ hợp gieo, cộng các kịch bản về lượt, pha, phiên bản, phản hồi và tính độc lập của bản sao. Một số nhóm chạy nhiều assertion hoặc nhiều đầu vào.

Khi một assertion sai, chương trình dừng với tên kịch bản. Không tiếp tục dùng kết quả “đã chạy phần lớn” như một lần kiểm thử đạt. Mã dùng cùng một quy tắc thứ tự ở cả quyết định và kỳ vọng: tưới kiểm sức chứa trước nước; gieo kiểm ô đã có cây, rồi độ ẩm, rồi hạt.

Phần fixture “tưới vừa đầy” bắt đầu với 6 nước trong bể và 1 nước trong ô, nên tổng ban đầu là **7**, không phải 6. Điều này minh họa cách xác định bất biến từ dữ kiện của từng ca. Kịch bản hai lượt chuẩn mới có tổng nước 6. Trộn tổng của hai ca độc lập sẽ tạo một assertion sai dù chuyển trạng thái đúng.

## 10. Giải thích các quyết định trong mã

### 10.1. Hợp đồng nghiêm ngặt nhưng không giả làm bộ giải mã vạn năng

`validCommand` chỉ nhận các trường đúng với action đã chọn. `end_turn` không có `plotId`; `plant` không có `units`. Các mã ngắn có bảng ký tự hữu hạn, còn số lượng phải qua cả kiểm kiểu lẫn miền giá trị. Việc này giúp người học quan sát rõ sai hợp đồng và sai luật thuộc các nhánh khác nhau.

Đầu vào bài tập là object dữ liệu thuần được tạo trong cùng chương trình. Ví dụ **không** triển khai bộ phân tích dữ liệu nhận từ mạng, giới hạn kích thước thông điệp, xử lý đối tượng có hành vi tùy biến, xác thực định dạng của mọi cấu trúc JavaScript hay lớp bảo vệ dịch vụ. Không dùng hàm này như một bộ giải mã cho dữ liệu tùy ý chỉ vì nó có tên `validCommand`.

### 10.2. Trạng thái gốc không bị sửa trong quá trình xét

Các nhánh từ chối chỉ gọi `#finish`; chúng không trừ tài nguyên. Nhánh thành công tạo `next`, sửa `next`, kiểm bất biến rồi mới gán `this.#state = next`. Constructor, `view()` và `audit()` cũng trả hoặc giữ bản sao để code bên ngoài không vô tình sửa dữ liệu nội bộ qua cùng một tham chiếu.

Sao chép toàn bộ trạng thái là lựa chọn dễ đọc cho mô hình nhỏ. Nó không tối ưu sẵn cho cảnh game lớn. Một thiết kế dùng cấu trúc bất biến, bản ghi thay đổi hoặc giao dịch vẫn phải giữ cùng ý nghĩa: thay đổi đã chấp nhận có một điểm chốt rõ, còn thay đổi bị từ chối không để lại phần tài nguyên đã bị trừ.

### 10.3. Không có chờ đợi giữa kiểm tra và chốt

Trong `handle`, không có `await`, gọi mạng, hẹn giờ hoặc callback ở giữa tiền điều kiện và gán trạng thái. Với một lời gọi đồng bộ trên một đối tượng trong tiến trình, lời gọi tiếp theo thấy trạng thái sau khi lời gọi trước đã xong.

Điều đó **không** chứng minh rằng hai tiến trình cùng ghi một cơ sở dữ liệu sẽ an toàn. Nếu đưa mô hình ra sản phẩm, cần một chủ sở hữu xử lý tuần tự cho cùng phiên, hoặc một cơ chế giao dịch/điều kiện ghi có tính chất tương đương. Việc ghi trạng thái, ghi quyết định đã biết và phát sự kiện còn phải thống nhất khi có lỗi lưu trữ hoặc tiến trình dừng. Bài này không triển khai các cơ chế ấy.

### 10.4. `eventId` chỉ thuộc phiên mô phỏng

`e1`, `e2` được suy từ `revision`. Chúng đủ phân biệt các chuyển trạng thái trong **một đối tượng phiên** của bài tập. Hai phiên khác nhau đều có thể có `e1`. Trong sản phẩm, muốn tham chiếu sự kiện qua nhiều phiên cần khóa bao gồm phạm vi phiên và một quy tắc duy nhất thích hợp.

Không gán ý nghĩa bảo mật cho chuỗi này. Nó không phải chữ ký, chứng nhận danh tính hay bằng chứng bền vững. Nó chỉ giúp kiểm tra rằng hỏi lại quyết định không tạo thêm sự kiện miền.

### 10.5. Tại sao bảng quyết định và audit có tuổi thọ khác nhau?

Ví dụ giữ mọi quyết định đã biết trong `Map` của phiên kiểm thử hữu hạn nhưng chỉ giữ 64 bản ghi đối soát gần nhất. Đó là hai mục đích khác nhau: bảng quyết định giữ ý nghĩa một `commandId`, còn audit giúp xem diễn biến gần đây. Cắt audit cũ không làm quên quyết định trong `Map`.

Không để phiên thật tăng `Map` vô hạn. Cần định nghĩa tuổi thọ phiên, giới hạn số ý định, chính sách lưu trữ và cách thông báo khi không thể nhận thêm. Nếu xóa mã cũ, phải bảo đảm hợp đồng không còn cho phép đánh giá lại mã đó như một ý định mới trong cùng phạm vi. Bài học chỉ chỉ ra yêu cầu thiết kế này, không tuyên bố đã giải quyết việc lưu trữ lâu dài.

### 10.6. Sự cố sau chốt không xuất hiện trong mô hình hiện tại

Mã bài tập không có lỗi mạng hay ổ lưu trữ. Một sản phẩm có thể chốt trạng thái nhưng chưa gửi được phản hồi. Cơ chế hỏi lại quyết định giúp trải nghiệm trong tình huống ấy **nếu** trạng thái và quyết định được lưu nhất quán. Một `Map` chỉ trong bộ nhớ không đủ bảo đảm sau khi tiến trình khởi động lại.

Vì vậy, nên tách ba lời khẳng định: “các quy tắc và chuyển trạng thái của mô hình cho kết quả đúng”, “tiến trình đơn lẻ áp dụng đúng một lần trong tuổi thọ phiên”, và “toàn hệ thống bền vững qua lỗi”. Ví dụ chỉ minh họa hai ý đầu trong giới hạn đồng bộ đã nêu.

## 11. Một diễn biến từ màn hình đến kết quả

### 11.1. Trường hợp được chấp nhận

Lan nhìn thấy phiên bản 0, lượt 1, bể 6 nước, ô bắc khô và 2 hành động. Giao diện tạo ý định tưới 2 đơn vị. Trong lúc chờ kết quả, giao diện có thể hiện dấu “đang xử lý”; nó không cần tự trừ kho như thể kết quả đã chốt.

Bộ quyết định thấy đủ điều kiện, tạo nháp với bể 4, độ ẩm bắc 2, còn 1 hành động và phiên bản 1. Bất biến nước vẫn là `4 + 2 + 0 = 6`. Nó chốt một lần và trả sự kiện `e1`. Giao diện hiển thị trạng thái phiên bản 1 rồi phát âm thanh tưới một lần cho sự kiện đó.

Nếu giao diện hỏi lại đúng ý định, kết quả có `duplicate: true` và cùng `eventId`. Nó có thể đóng dấu chờ, nhưng không phát lại một lần thành công mới chỉ vì nhận thêm một phản hồi. Sổ các hiệu ứng đã hiển thị cần có phạm vi phiên vì `e1` chỉ duy nhất trong phiên mẫu.

### 11.2. Trường hợp màn hình cũ

Lan tạo tiếp ý định gieo nhưng bộ tạo ý định còn dùng `expectedRevision: 0`. Hình dạng đúng, đúng người và đúng lượt; tuy vậy, trạng thái hiện hành đã là phiên bản 1. Bộ quyết định trả `STALE_REVISION`, không trừ hạt hay hành động.

Giao diện nên bỏ dự báo chưa chốt, đọc trạng thái mới và hiện lý do ngắn. Nó không nên tự thay trường phiên bản trong ý định cũ rồi gửi như một thao tác mà Lan chưa được xem lại. Với bài tập này, sau khi người chơi xác nhận tiếp tục, giao diện tạo một ý định mới, mã mới, dựa trên phiên bản mới.

### 11.3. Trường hợp thao tác đã không còn cần thiết

Minh chọn lại ô nam thuộc mình trong khi màn hình cũ vẫn vẽ là chưa gieo; trạng thái hiện hành đã có cây. Nếu ý định còn dùng phiên bản cũ, nó bị từ chối ở kiểm tra phiên bản trước khi xét ô. Sau khi cập nhật trạng thái, giao diện nên bỏ lựa chọn gieo không còn phù hợp. Nếu một ý định mới có đủ điều kiện chung (đúng pha, lượt, phiên bản và còn hành động) vẫn đề nghị gieo ô nam đã có cây, bộ quyết định trả `OCCUPIED`. Không tự chuyển yêu cầu ấy thành một hành động khác.

Từ chối là một đường đi bình thường của ứng dụng đồng bộ. Kiểm thử chỉ các đường thành công thường để sót trường hợp người chơi bị kẹt trong trạng thái “đang xử lý”, nút không mở lại, kho hiển thị đã trừ nhưng không được khôi phục, hoặc âm thanh thành công vẫn phát khi kết quả là từ chối.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả trong mô hình | Cách sửa cụ thể |
|---|---|---|
| Chỉ tắt nút ở màn hình | Ảnh chụp cũ vẫn tạo ý định không còn phù hợp | Kiểm lại mọi tiền điều kiện tại bộ quyết định |
| Gộp danh tính vào trường dữ liệu của action | Không còn phân biệt ngữ cảnh đáng tin với nội dung đề nghị | Truyền ngữ cảnh riêng, lấy từ lớp đã xác thực trong sản phẩm |
| Kiểm kiểu nhưng bỏ kiểm lượt | Một object đúng dạng vẫn có thể không đúng người đang chơi | Kiểm pha, lượt và quyền theo trạng thái hiện hành |
| Đúng chủ ô nhưng không kiểm tài nguyên | Người có quyền vẫn có thể đề nghị lượng không đủ | Quyền thao tác và khả năng thực hiện là hai kiểm tra riêng |
| Trừ nước trước rồi mới xét sức chứa | Từ chối có thể để lại bể đã bị trừ | Kiểm trước, áp dụng trên nháp, chốt sau hậu điều kiện |
| Tự ép kiểu và tự giảm lượng tưới | Ý định thực hiện khác ý định người chơi đề nghị | Hợp đồng rõ; nếu có làm tròn hoặc “tối đa” thì đặc tả riêng |
| Tăng phiên bản khi từ chối | Trạng thái liên tục bị cũ dù không có chuyển trạng thái miền | Tách quyết định từ chối khỏi thay đổi miền |
| Dùng mỗi số lượt thay cho phiên bản | Không nhận ra nhiều thay đổi trong cùng lượt | Định nghĩa rõ từng bộ đếm |
| Kiểm phiên bản trước quyết định đã biết | Ý định đã thành công có thể bị báo cũ khi hỏi lại | Trả quyết định gốc trước khi xét tiền điều kiện hiện tại |
| Dùng lại mã cho nội dung khác | Không biết kết quả thuộc đề nghị nào | Cùng mã phải giữ cùng nội dung trong phạm vi đã định |
| Cho bên ngoài giữ tham chiếu trạng thái | Code giao diện có thể vô tình sửa kho nội bộ | Sao chép/giới hạn quyền truy cập trạng thái |
| Gọi `await` giữa kiểm và sửa mà không có thiết kế đồng thời | Các bước không còn là một đoạn quyết định tuần tự | Định nghĩa chủ sở hữu hoặc giao dịch phù hợp |
| Ghi toàn bộ đầu vào vào nhật ký | Dư thừa, khó đọc, có thể chứa dữ liệu không cần thiết | Chỉ ghi trường đã chuẩn hóa và phục vụ mục đích đối soát |
| Gắn mọi từ chối với “gian lận” | Làm người chơi hiểu sai và che khuất lỗi giao diện | Phân loại nguyên nhân, tìm bằng chứng theo quy trình phù hợp |
| Thấy kiểm thử mô hình đạt rồi bỏ kiểm thử tích hợp | Không phát hiện khác biệt vòng đời engine, lưu trữ và giao diện | Giữ ranh giới bằng chứng, kiểm thêm từng lớp khi tích hợp |

Một lớp kiểm tra không thể giải quyết mọi dạng thiếu công bằng. Nhà kính mẫu không xét người chơi thông đồng, quyết định của người chủ phiên, lỗi cấu hình luật hay sai lệch do thiết kế kinh tế. Giữ luật đúng trên trạng thái được tin cậy chỉ là một phần của kiến trúc trò chơi nhiều người.

## 12. Kiểm thử đúng mục tiêu và đọc số liệu có trách nhiệm

### 12.1. Từ bảng luật đến bảng ca

Mỗi quy tắc nên có ít nhất một ca được phép và một ca không được phép trong cùng bối cảnh rõ ràng. Ví dụ:

| Quy tắc | Ca được phép | Ca không được phép | Điều phải so sánh |
|---|---|---|---|
| Giới hạn lượng tưới | `units = 1`, `units = 3` | `units = 0`, `units = 4` | Mã hợp đồng và trạng thái không đổi khi sai |
| Sức chứa | Ẩm 1, tưới 3, sức chứa 4 | Ẩm 2, tưới 3 | Độ ẩm đích và bảo toàn nước |
| Kho nước | Bể 2, tưới 2 | Bể 1, tưới 2 | Bể không âm, không tiêu hành động khi từ chối |
| Gieo | Ô trống, ẩm 1, có 1 hạt | Ô trống, ẩm 0, có 1 hạt | Có cây đúng người và hạt chỉ trừ khi chấp nhận |
| Lượt | Lan thao tác trong lượt Lan | Minh thao tác trong lượt Lan | Toàn trạng thái miền giữ nguyên khi sai lượt |
| Phiên bản | Ý định dựa trên bản hiện hành | Ý định dựa trên ảnh chụp trước đó | Chỉ một quyết định thay đổi phiên bản |
| Quyết định đã biết | Hỏi lại cùng mã, cùng nội dung | Cùng mã, nội dung không nhất quán | Không phát sinh sự kiện miền mới |

Các ca sai trong bảng là bài tập trên mô hình tự tạo. Không cần tương tác với người chơi hay hệ thống thật để học cách viết và kiểm tra các quy tắc ấy.

### 12.2. Không chỉ kiểm giá trị bị từ chối

Sau một từ chối, `reservoir` không đổi nhưng `actionsLeft` bị giảm vẫn là lỗi. Vì vậy helper `refusedUnchanged` so sánh toàn bộ ảnh chụp miền trước/sau. Bản ghi đối soát được kiểm riêng, vì nó được phép tăng khi ghi nhận một quyết định mới.

Sau một thành công, cũng không chỉ kiểm `ok: true`. Cần kiểm lượng đích, lượng nguồn, số hành động, phiên bản, cây đã gieo và tổng bảo toàn. Hàm hậu điều kiện trong bộ quyết định và các assertion ở ngoài đóng vai trò bổ sung: một bên giữ bất biến nội bộ, bên kia kiểm đầu ra có đúng luật kỳ vọng không.

### 12.3. Giới hạn của ma trận biên

105 ca tưới bao phủ các giá trị nhỏ đã liệt kê, không bao phủ mọi giá trị JavaScript, mọi chuỗi thao tác dài hay mọi lỗi tích hợp. 30 ca gieo kiểm các tổ hợp hạt/độ ẩm/ô đã có cây trong miền nhỏ, không kiểm mô phỏng sinh học.

21 nhóm còn lại kiểm một số chuyển tiếp nhiều bước và phản hồi. Chúng không đo độ trễ mạng, khả năng phục vụ nhiều phiên, mức dùng bộ nhớ dài hạn, xác thực, phân quyền trong engine hoặc độ bền khi tiến trình dừng. Số lượng ca không được dùng thay cho danh sách yêu cầu và giới hạn đã kiểm chứng.

### 12.4. Những tín hiệu đáng xem khi sau này tích hợp

Có thể theo dõi tỷ lệ chấp nhận, tỷ lệ từ chối theo mã, số ý định cũ phiên bản, tỷ lệ hỏi lại quyết định và thời gian xử lý. Cần nhóm theo phiên bản giao diện/luật và bối cảnh phiên phù hợp. Ví dụ, nhiều `STALE_REVISION` có thể gợi ý giao diện tạo ý định từ ảnh chụp cũ hoặc chính sách phiên bản toàn cục quá chặt.

Không tự động suy từ tỷ lệ đó ra hành vi của cá nhân. Trước tiên hãy kiểm lỗi sản phẩm, hướng dẫn người chơi và sự thay đổi luật. Chỉ thu thập thông tin đủ để giải quyết câu hỏi đã đặt ra, có thời hạn giữ và quyền đọc phù hợp với hệ thống. Ví dụ hiện tại không thu thập bất kỳ metric từ người thật nào.

## 13. Đưa nguyên tắc vào engine mà không nhầm với mã tích hợp

Phần này là một bản đồ khái niệm, **không** phải hướng dẫn cài đặt mạng. Khi triển khai một nguyên mẫu được phép trong engine của bạn:

1. Chọn nơi sở hữu kho nước, lượt và dữ liệu ô. Viết rõ các trường đó chỉ được thay đổi sau quyết định luật.
2. Chuyển một thao tác giao diện thành ý định nhỏ, không chuyển toàn bộ trạng thái kết quả.
3. Lấy người thực hiện từ ngữ cảnh phiên/kết nối đáng tin của hệ thống, không từ một trường tùy ý trong action.
4. Đặt kiểm tra nghiệp vụ ở nơi có thẩm quyền với trạng thái hiện hành và cấu hình luật cùng phiên bản.
5. Sau khi chốt, đồng bộ kết quả đủ cho các màn hình cần biết. Phần hiển thị không tự trở thành nguồn quyết định tài nguyên.
6. Xử lý cả từ chối lẫn thành công ở giao diện, âm thanh và trạng thái “đang xử lý”.
7. Viết kiểm thử tích hợp riêng cho vòng đời đối tượng, đổi cảnh, rời phiên và khả năng lưu trữ mà sản phẩm thực sự sử dụng.

Không thể chỉ đổi tên `handle` thành một phương thức được gọi từ xa rồi tuyên bố xong. Quyền gọi một phương thức, quyền sở hữu đối tượng và điều kiện được thực hiện một luật cụ thể là các khái niệm cần kiểm tra riêng. Cấu hình engine giúp xác lập bối cảnh, còn quy tắc “ô đã có cây thì không được gieo thêm” vẫn là luật của game.

Godot và Unreal có mô hình thẩm quyền và vòng đời riêng. Hãy đọc tài liệu đúng phiên bản engine khi tích hợp. Ví dụ thuần JavaScript không kiểm chứng cấu hình, API hay hành vi chạy thật của hai engine đó. Các liên kết chính thức ở cuối bài là điểm tra cứu khái niệm, không phải bằng chứng đã chạy một bản nhiều người trong engine.

## Bài thực hành

Mỗi bài dưới đây có dữ kiện riêng. Không cộng tài nguyên của bài này sang bài khác. Phần tự đối chiếu được ẩn để bạn làm trước khi xem.

### Bài 1. Phân loại nguồn dữ liệu

Bạn thiết kế ý định tưới cho nhà kính. Có các dữ kiện: `plotId`, `units`, số nước còn lại trong bể sau tưới, chủ ô, người thực hiện đã được xác định bởi phiên, `commandId`, `expectedRevision`, và số hành động còn lại sau tưới.

1. Chọn dữ kiện thuộc nội dung ý định của người chơi.
2. Chọn dữ kiện lấy từ ngữ cảnh đáng tin hoặc trạng thái có thẩm quyền.
3. Giải thích vì sao hợp đồng dữ liệu đúng kiểu chưa đủ để chấp nhận hành động.

<details>
<summary>Tự đối chiếu bài 1</summary>

Nội dung ý định gồm `plotId`, `units`, `commandId`, `expectedRevision`; hợp đồng hoàn chỉnh của bài còn có `action` và `turnNumber`. Người thực hiện đến từ ngữ cảnh phiên đáng tin. Chủ ô lấy từ trạng thái hiện hành. Nước còn lại và hành động còn lại sau tưới do bộ quyết định tự tính sau khi kiểm luật.

Đúng kiểu chỉ chứng minh ý định có hình dạng phù hợp. Vẫn phải xét pha, lượt, phiên bản, quyền, sức chứa, kho nước và ngân sách hành động. Ví dụ lượng tưới 2 là số nguyên hợp lệ nhưng không thực hiện được khi bể chỉ còn 1.

</details>

### Bài 2. Điền bảng chuyển trạng thái

Một phiên mới có bể 6, hai ô ẩm 0, sức chứa 4; Lan có 2 hạt, Minh có 1; chưa ô nào có cây. Bắt đầu `revision = 0`, lượt 1 của Lan, 2 hành động. Mọi mã ý định dưới đây khác nhau. Dùng đúng thứ tự kiểm tra của mã nguồn.

| Bước | Người | Ý định | Phiên bản đề nghị | Số lượt đề nghị |
|---|---|---|---:|---:|
| A | Lan | Tưới bắc 2 | 0 | 1 |
| B | Lan | Gieo bắc | 0 | 1 |
| C | Lan | Gieo bắc | 1 | 1 |
| D | Lan | Kết thúc lượt | 2 | 1 |
| E | Lan | Tưới bắc 1 | 3 | 2 |
| F | Minh | Tưới nam 1 | 3 | 2 |
| G | Minh | Gieo nam | 4 | 2 |
| H | Minh | Kết thúc lượt | 5 | 2 |

Hãy điền mã kết quả và phiên bản sau từng bước, rồi tính bể nước, độ ẩm hai ô, số hạt mỗi người và người đang chơi sau H. Kiểm tra hai phương trình bảo toàn.

<details>
<summary>Tự đối chiếu bài 2</summary>

| Bước | Kết quả | Phiên bản sau bước |
|---|---|---:|
| A | `APPLIED` | 1 |
| B | `STALE_REVISION` | 1 |
| C | `APPLIED` | 2 |
| D | `APPLIED` | 3 |
| E | `NOT_YOUR_TURN` | 3 |
| F | `APPLIED` | 4 |
| G | `APPLIED` | 5 |
| H | `APPLIED` | 6 |

Sau H: bể 3, bắc ẩm 2, nam ẩm 1. Mỗi ô có một cây; Lan còn 1 hạt, Minh còn 0. Lượt 3 của Lan bắt đầu với 2 hành động. Nước: `3 + 2 + 1 = 6`. Hạt và cây: `1 + 0 + 2 = 3`. B và E không làm đổi trạng thái miền hay tiêu hành động.

</details>

### Bài 3. Hai điều kiện cùng không đạt

Dùng một fixture độc lập: Lan đang chơi lượt 7, phiên bản 12, còn 1 hành động; ô bắc thuộc Lan, độ ẩm 3, sức chứa 4; bể có 1 nước. Một ý định mới đúng hợp đồng đề nghị tưới bắc 2, đúng số lượt và phiên bản.

1. Kết quả theo thứ tự của ví dụ là gì?
2. Sau từ chối, những trường nào cần giữ nguyên?
3. Sau khi xem trạng thái, Lan tạo ý định **mã mới** tưới bắc 1, vẫn dựa trên phiên bản 12. Tính kết quả.

<details>
<summary>Tự đối chiếu bài 3</summary>

Đề nghị tưới 2 vừa vượt sức chứa, vừa vượt lượng nước hiện có. Mã kiểm sức chứa trước nên trả `CAPACITY`. Trạng thái miền vẫn có bể 1, độ ẩm 3, hành động 1, phiên bản 12, lượt 7 và cùng người đang chơi; các trường còn lại cũng không đổi. Audit được phép thêm bản ghi từ chối.

Đề nghị mã mới tưới 1 vừa đầy ô và vừa hết bể, nên được chấp nhận. Sau đó bể 0, độ ẩm bắc 4, hành động 0, phiên bản 13; chưa kết thúc lượt nên vẫn lượt 7 của Lan. Tổng nước phần bể và ô bắc giữ nguyên 4. Nếu có ô khác, lượng nước của ô đó không đổi và cũng phải tính trong tổng toàn phiên.

</details>

### Bài 4. Bổ sung một luật mới mà không làm mất dấu tài nguyên

Thiết kế trên giấy action `clear_plot` để dọn cây đã gieo. Nó chỉ được dùng trong lượt của chủ ô, tại pha chăm sóc, khi còn ít nhất 1 hành động và ô có cây. Dọn cây tiêu dùng 1 hành động, **không trả hạt**, không đổi độ ẩm, tăng phiên bản một lần. Thêm bộ đếm `retiredSeeds` do thẩm quyền quản lý, bắt đầu 0, để ghi số cây đã dọn. Chưa cần viết mã hay đổi ví dụ gốc.

Fixture riêng: bể 3, bắc ẩm 2 có cây của Lan, nam ẩm 1 có cây của Minh; Lan còn 1 hạt, Minh 0 hạt, `retiredSeeds = 0`. Lan đúng lượt, còn 1 hành động, phiên bản 9. Hãy nêu:

1. Phương trình bảo toàn hạt mới.
2. Trạng thái sau khi Lan dọn ô bắc hợp lệ.
3. Bốn ca kiểm thử thiết yếu cho action mới.

<details>
<summary>Tự đối chiếu bài 4</summary>

Phương trình là `hạt trong kho + số cây đang có + retiredSeeds = tổng hạt gốc`. Fixture có tổng 3: `1 + 0 + 2 + 0`. Sau dọn bắc: ô bắc không còn cây, độ ẩm bắc vẫn 2; nam không đổi, bể vẫn 3; Lan vẫn 1 hạt, Minh vẫn 0; `retiredSeeds = 1`; còn 0 hành động; phiên bản 10. Tổng hạt mới: `1 + 0 + 1 + 1 = 3`. Tổng nước vẫn 6.

Bốn ca tối thiểu có thể là: dọn ô của mình đang có cây được chấp nhận; ô trống bị từ chối; ô người khác bị từ chối; hết hành động bị từ chối. Mỗi ca từ chối so sánh toàn trạng thái. Nên thêm đúng phiên bản, sai phiên bản, hỏi lại cùng mã và kiểm không trả hạt. Khi thật sự mở rộng mã cần cập nhật hợp đồng, chuyển trạng thái, bất biến, phản hồi, tài liệu và kiểm thử cùng nhau.

</details>

### Bài 5. Hiểu phạm vi của một phản hồi

Giao diện nhận kết quả sau trong một phiên giả lập: `ok = true`, `duplicate = true`, `eventId = e1`, `decisionRevision = 1`, `currentRevision = 4`. Nó đã hiển thị hiệu ứng tưới của `e1` trước đó. Trong một tình huống độc lập, giao diện nhận `ok = false`, `code = STALE_REVISION` cho một ý định chưa được chấp nhận.

Với từng tình huống, hãy mô tả hành vi giao diện và việc có cần tạo ý định mới hay không. Không giả định rằng phản hồi chứa ảnh chụp trạng thái hiện tại.

<details>
<summary>Tự đối chiếu bài 5</summary>

Tình huống đầu là trả lại quyết định thành công đã biết. Giao diện có thể kết thúc trạng thái chờ cho ý định đó, không phát lại hiệu ứng `e1`, không tiêu dùng lại tài nguyên và không tự tạo ý định mới. Vì phiên hiện đã tới bản 4, giao diện cần lấy trạng thái phù hợp nếu bản đang hiển thị chưa đủ mới. `decisionRevision = 1` không phải nhãn cho trạng thái hiện tại.

Tình huống thứ hai là ý định bị từ chối vì dựa trên phiên bản không còn hiện hành. Giao diện bỏ phần dự báo chưa chốt, cập nhật trạng thái và cho người chơi xem lại. Nếu người chơi vẫn muốn thực hiện sau khi thấy trạng thái mới, tạo ý định mới với mã mới và phiên bản mới theo hợp đồng. Không đổi ý nghĩa của ý định cũ chỉ bằng cách sửa số phiên bản.

</details>

### Bài 6. Viết đặc tả kiểm thử, không đếm assertion thay yêu cầu

Bạn cần thêm ba ca vào một bộ kiểm thử cho nhà kính:

- Từ chối không tiêu dùng hành động dù bể đủ nước.
- Hỏi lại quyết định thành công sau khi đã sang lượt khác không áp dụng lần nữa.
- Đúng phiên bản và đúng lượt vẫn chưa đủ nếu chọn ô người khác.

Với mỗi ca, ghi trạng thái đầu tối thiểu, ý định/ngữ cảnh, kết quả kỳ vọng và ít nhất hai thuộc tính cần so sánh sau xử lý. Chỉ dùng mô hình bộ nhớ của mình.

<details>
<summary>Tự đối chiếu bài 6</summary>

Một cách đặc tả:

1. Lan đúng lượt, bản 0, 2 hành động, bể 6; bắc ẩm 4/sức chứa 4. Đề nghị mới tưới bắc 1 nhận `CAPACITY`. So sánh cả ảnh chụp trước/sau; nhấn mạnh hành động vẫn 2, bể vẫn 6, độ ẩm vẫn 4, bản vẫn 0.
2. Phiên chuẩn: Lan tưới bắc 1 với mã `water1` được chấp nhận ở bản 1, rồi kết thúc lượt lên bản 2. Hỏi lại cùng mã và cùng nội dung từ ngữ cảnh Lan trả `APPLIED`, `duplicate = true`, sự kiện gốc. So sánh trạng thái giữ nguyên, bản vẫn 2, bể không giảm nữa, người hiện hành vẫn Minh, audit quyết định không thêm vì lần hỏi lại này.
3. Phiên chuẩn bản 0/lượt 1 của Lan. Ý định tưới nam 1 của Lan có bản 0/lượt 1 đúng nhưng nhận `NOT_OWNER`. So sánh toàn ảnh chụp, đặc biệt nam vẫn ẩm 0, bể 6 và hành động Lan vẫn 2.

Các ca là đặc tả hành vi; một ca có thể cần nhiều assertion. Không dùng số assertion lớn để thay cho việc bao phủ đúng ba yêu cầu.

</details>

### Bài 7. Chọn nội dung đối soát tối thiểu

Nhóm muốn ghi một dòng cho mỗi quyết định mới. Có các trường ứng viên: nhãn thành viên giả lập trong phiên, mã ý định đã kiểm định, action đã biết, mã kết quả, phiên bản quyết định, mã sự kiện, toàn bộ đầu vào gốc, toàn bộ ảnh chụp trước/sau, thông tin liên hệ thật và bí mật đăng nhập.

Hãy chọn bộ trường đủ cho bài tập và giải thích vì sao các trường còn lại không cần có. Nêu thêm vì sao số lần từ chối cao không tự chứng minh động cơ người chơi.

<details>
<summary>Tự đối chiếu bài 7</summary>

Bộ trường tối thiểu của bài gồm nhãn giả lập, mã ý định đã hợp lệ, action đã biết, kết quả, phiên bản, mã sự kiện nếu có và số thứ tự bản ghi. Không cần đầu vào gốc, ảnh chụp toàn bộ, thông tin liên hệ thật hoặc bí mật đăng nhập. Nếu cần nghiên cứu một lỗi trạng thái trong một thử nghiệm riêng, phải xác định trước dữ liệu bổ sung thật sự cần và phạm vi giữ; không mặc định ghi mọi thứ.

Nhiều từ chối có thể đến từ giao diện cũ, sai phiên bản cấu hình, nút chưa tắt đúng lúc, lựa chọn nhầm hoặc chính sách phiên bản quá chặt. Cần phân loại và kiểm tra nguyên nhân; một chỉ số không đủ để kết luận ý định của một người.

</details>

### Bài 8. Nêu đúng điều đã và chưa được bảo đảm

Một bạn nói: “Ví dụ có `Map` nhớ mã và đã qua 156 nhóm kịch bản, vậy dùng nhiều tiến trình và khởi động lại vẫn áp dụng đúng một lần.” Hãy sửa phát biểu đó thành một kết luận đúng. Nêu ba việc phải thiết kế/kiểm chứng thêm trước một sản phẩm có lưu trữ thật.

<details>
<summary>Tự đối chiếu bài 8</summary>

Kết luận đúng: trong một đối tượng phiên bộ nhớ, với xử lý đồng bộ theo thứ tự và tuổi thọ dữ liệu hiện tại, các ca đã viết cho thấy hỏi lại cùng ý định không áp dụng chuyển trạng thái lần nữa. Bài không chứng minh bảo đảm qua nhiều tiến trình hoặc khởi động lại.

Ba việc cần thêm có thể là: (1) chủ sở hữu hoặc cơ chế giao dịch cho các thao tác cùng phiên; (2) lưu trạng thái và quyết định đã biết nhất quán, bao gồm tình huống đã chốt nhưng chưa trả phản hồi; (3) phạm vi và tuổi thọ mã cùng giới hạn lưu trữ, khôi phục phiên và kiểm thử sự cố. Còn cần kiểm tích hợp engine/giao diện nếu sản phẩm sử dụng chúng.

</details>

## Câu hỏi tự kiểm tra

Hãy trả lời trước khi mở đáp án:

1. Tại sao đủ nước chưa đủ để chấp nhận một lần tưới?
2. Sự khác nhau giữa kiểm kiểu `units` và kiểm luật sức chứa là gì?
3. `playerId` trong ngữ cảnh ví dụ có tự triển khai xác thực không?
4. Vì sao từ chối không được tăng `revision` của mô hình này?
5. Kết thúc lượt khi còn 2 hành động có hợp lệ không?
6. Một ý định bị từ chối có được hỏi lại và đánh giá theo trạng thái mới trong cùng mã không?
7. Vì sao quyết định đã biết được tra trước lượt/phiên bản?
8. Hỏi lại một thành công có tạo thêm audit quyết định trong bài không?
9. Một lần tưới bị từ chối có được phép thêm dòng audit không?
10. Tổng nước có luôn là 6 trong mọi fixture không?
11. Ma trận 105 ca có chứng minh mọi tình huống đồng bộ đều đúng không?
12. Điều gì còn thiếu khi biến hàm bộ nhớ thành một hệ thống bền vững?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Còn cần hợp đồng, thành viên, pha, đúng lượt, bản hiện hành, hành động còn lại, ô tồn tại, quyền trên ô và sức chứa. Đủ nước chỉ thỏa một tiền điều kiện; chẳng hạn ô đã đầy thì tưới vẫn phải bị từ chối dù bể còn nhiều nước.
2. Kiểm kiểu xác nhận số nguyên trong miền hợp đồng 1–3; kiểm sức chứa đối chiếu số đó với độ ẩm và sức chứa của ô trong trạng thái hiện hành.
3. Không. Harness tự cung cấp ngữ cảnh giả lập đáng tin. Sản phẩm phải có lớp xác thực/kết nối phù hợp, ngoài phạm vi ví dụ.
4. `revision` đếm chuyển trạng thái miền được chấp nhận, không đếm số lần gọi hàm hoặc số dòng audit. Từ chối giữ nguyên trạng thái miền.
5. Có. Luật cho phép kết thúc sớm; người kế tiếp nhận 2 hành động và số lượt tăng 1.
6. Không theo chính sách bài này. Cùng mã/cùng nội dung trả quyết định gốc; một đề nghị dựa trên trạng thái mới cần mã mới.
7. Vì một ý định đã được quyết định vẫn có quyết định lịch sử của nó, dù phiên hiện tại đã tiến sang bản/lượt khác. Tra sau có thể nhầm thành một ý định mới bị cũ.
8. Không. Nó trả quyết định gốc với `duplicate = true`; nếu cần đếm lần hỏi lại thì dùng đo lường riêng.
9. Có. Audit ghi nhận việc quyết định, còn trạng thái miền không đổi. Hai phạm vi phải được phân biệt.
10. Không. Tổng là `W_0` của từng trạng thái đầu. Phiên chuẩn là 6, fixture có thêm độ ẩm ban đầu có thể có tổng khác.
11. Không. Nó bao phủ một miền giá trị nhỏ cho luật tưới, không bao phủ mạng, engine, lưu trữ, xác thực hay mọi chuỗi thao tác.
12. Cần thiết kế và kiểm chứng quyền sở hữu xử lý, lưu trạng thái/định danh quyết định nhất quán, khôi phục, giới hạn tài nguyên, tích hợp và xử lý lỗi thật. Ví dụ không cung cấp sẵn các bảo đảm đó.

</details>

## Checklist nghiệm thu

- [ ] Tên từng luật đã được viết thành tiền điều kiện có thể kiểm thử.
- [ ] Mỗi trường nhạy với luật có một nơi sở hữu và quyết định rõ ràng.
- [ ] Ý định mô tả hành động; kết quả kho, lượt và cây do thẩm quyền tự tính.
- [ ] Ngữ cảnh người thực hiện tách khỏi nội dung ý định.
- [ ] Hợp đồng kiểm trường, kiểu và miền số trước khi xét nghiệp vụ.
- [ ] Thứ tự pha, lượt, phiên bản, quyền và tài nguyên được mô tả rõ.
- [ ] Có ca cho đúng lượt, sai lượt, đúng bản và bản cũ.
- [ ] Có ca cho sức chứa vừa đủ, nước vừa đủ, thiếu nước, đất khô và hết hạt.
- [ ] Từ chối được so sánh toàn trạng thái miền trước/sau.
- [ ] Thành công được kiểm cả nguồn, đích, hành động, phiên bản và tổng bảo toàn.
- [ ] Cùng mã/cùng nội dung có kết quả ổn định; không tạo thêm sự kiện miền.
- [ ] Cùng mã/nội dung khác không được hiểu thành một ý định mới.
- [ ] Bản sao hiển thị không vô tình giữ tham chiếu sửa được trạng thái nội bộ.
- [ ] Giao diện xử lý cả thành công, từ chối và kết quả đã biết, không phát hiệu ứng trùng.
- [ ] Bản ghi đối soát chỉ có dữ liệu cần thiết, không chứa bí mật hay thông tin liên hệ thật.
- [ ] Không gắn một lần từ chối hoặc một chỉ số đơn lẻ với kết luận về động cơ người chơi.
- [ ] Giới hạn mô hình bộ nhớ, xử lý tuần tự và phạm vi phiên được công bố rõ.
- [ ] Không dùng kết quả kiểm thử mô hình thay cho bằng chứng chạy tích hợp engine hoặc hệ thống lưu trữ.

**Ghi nhớ:** tính đúng đắn của luật nằm ở quyết định trên trạng thái hiện hành và một chuyển trạng thái có điểm chốt rõ. Hãy giữ hành động thành công kiểm chứng được, hành động bị từ chối không làm hỏng phiên chơi, và phản hồi đủ dễ hiểu để người chơi tiếp tục.

## Tài liệu tham khảo

Các trang dưới đây được dùng để đối chiếu khái niệm và API; luật nhà kính, số liệu, mô hình và bài tập là thiết kế riêng của bài học. Tài liệu trực tuyến có thể thay đổi, nên khi tích hợp hãy kiểm tra đúng phiên bản công cụ đang dùng.

1. [Unreal Engine: Networking Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/networking-overview-for-unreal-engine). Tham khảo mô hình trạng thái có thẩm quyền và bản biểu diễn trên client; không sao chép cấu hình engine vào ví dụ JavaScript.
2. [Godot Engine: High-level multiplayer](https://docs.godotengine.org/en/stable/tutorials/networking/high_level_multiplayer.html). Tham khảo ranh giới giữa API nhiều người, thẩm quyền và phần luật do ứng dụng tự kiểm tra.
3. [OWASP: Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html). Tham khảo phân biệt kiểm hợp đồng dữ liệu với ý nghĩa nghiệp vụ. Bài học chỉ áp dụng tư duy kiểm tra cho mô hình vô hại tự tạo.
4. [OWASP: Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html). Tham khảo lựa chọn sự kiện và dữ liệu ghi nhận theo mục đích, cùng nguyên tắc tránh dữ liệu nhạy cảm không cần thiết.
5. [ECMAScript: Number.isSafeInteger](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.issafeinteger). Tra định nghĩa phép kiểm số nguyên an toàn; vẫn cần giới hạn nghiệp vụ của game.
6. [Node.js: Assert](https://nodejs.org/api/assert.html). Tra assertion strict và so sánh sâu dùng trong harness kiểm thử.
