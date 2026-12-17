# Khái quát lockstep, rollback và yêu cầu tính xác định

> **Trọng tâm bài học:** Phân biệt lockstep chờ đủ input với rollback dự đoán có giới hạn, rồi khôi phục và chạy lại khi dữ liệu thật khác dự đoán. **Nguyên tắc cốt lõi:** cùng trạng thái trước tick, cùng input canonical và cùng phiên bản luật phải tạo cùng kết quả; snapshot, RNG và thứ tự xử lý đều thuộc hợp đồng ấy.

## Mục tiêu học tập

- Phân biệt lockstep chờ đủ input với rollback chạy trước trên input dự đoán.
- Định nghĩa chính xác trạng thái trước tick, input của tick và trạng thái sau tick.
- Giải thích vì sao cùng tick rate hoặc cùng seed ban đầu vẫn chưa đủ cho replay xác định.
- Thiết kế lịch sử hữu hạn, xử lý input trùng và giữ tiền tố đã xác nhận không bị viết lại.
- Tách trạng thái luật chơi khỏi hiển thị và hiệu ứng chỉ được phát một lần.
- Chạy mô hình JavaScript trong bộ nhớ, đối chiếu với một lượt chạy tham chiếu không dự đoán.

## 1. Bối cảnh và phạm vi

Hai người cùng chăm một khu vườn. Mỗi người di chuyển giữa các luống, dùng chung một bình nước và tưới để cây nở hoa. Nếu một thao tác của người kia được biết muộn, ta nên chờ trước khi cập nhật hay tạm dự đoán rồi sửa lại? Đó là lựa chọn trung tâm của bài này.

**Phạm vi thực hành:** một mô hình giáo dục hai người, hai chế độ lập lịch, không mở kết nối và không sử dụng game engine. Những lần “đến muộn” trong bài là lời gọi hàm được sắp lịch trong cùng tiến trình. Bài không triển khai dịch vụ nhiều người chơi, không đánh giá đường truyền và không chứng minh khả năng tương thích giữa engine hay nền tảng.

Bạn nên biết hàm thuần, mảng, object, vòng lặp, `Map`, tick cố định và khái niệm tách update khỏi render. Không cần thư viện ngoài Node.js để chạy chương trình chính.

## 2. Hợp đồng chung: cùng trạng thái, cùng input, cùng luật

Gọi:

- \(S_t\): trạng thái ngay trước khi xử lý tick \(t\).
- \(I_t = [I_{t,0}, I_{t,1}]\): hai input đầy đủ được gán cho tick \(t\), theo thứ tự actor cố định.
- \(F\): hàm chuyển trạng thái theo một phiên bản luật cụ thể.
- \(E_t\): danh sách sự kiện luật chơi sinh ra trong tick \(t\).

Hợp đồng của mô hình là:

\[
(S_{t+1}, E_t) = F(S_t, I_t)
\]

Nếu hai lượt chạy có cùng \(S_0\), cùng phiên bản \(F\) và cùng chuỗi input canonical theo tick thì chúng phải tạo cùng chuỗi trạng thái và sự kiện. “Nhìn gần giống” chưa đủ: hai bình nước lệch một đơn vị có thể dẫn đến hai kết quả khác nhau nhiều tick sau.

Một phép chứng minh ngắn theo quy nạp:

1. Tại tick 0, hai trạng thái đầu giống nhau theo giả thiết.
2. Giả sử hai trạng thái trước tick \(t\) giống nhau.
3. Nếu \(F\) không đọc thêm dữ liệu ẩn và hai input của tick giống nhau, đầu ra phải giống nhau.
4. Trạng thái đầu ra trở thành trạng thái đầu vào của tick tiếp theo.

Vì vậy, muốn tìm nguyên nhân lệch, hãy tìm giả thiết nào bị phá vỡ: khác trạng thái đầu, khác input, khác luật, hoặc có dữ liệu bên ngoài hợp đồng.

Glenn Fiedler định nghĩa deterministic lockstep quanh việc đồng bộ input thay vì gửi toàn bộ trạng thái, với yêu cầu kết quả chính xác khi chạy cùng điều kiện. Đây là nền tảng khái niệm, không phải cam kết rằng mọi engine dùng số thực đều đáp ứng được yêu cầu đó. [Deterministic Lockstep](https://gafferongames.com/post/deterministic_lockstep/)

### 2.1. Tick mô phỏng không phải frame hiển thị

Ví dụ chọn 20 tick mỗi giây cho một nguyên mẫu làm vườn, mỗi tick đại diện 50 ms thời gian luật chơi. Trong bài, con số này chỉ giúp hình dung; chương trình không đợi 50 ms và không dùng đồng hồ thật.

- Mô phỏng tiến bằng các số nguyên 0, 1, 2, ...
- Một frame hiển thị có thể không chạy tick nào, chạy một tick hoặc chạy nhiều tick.
- Rollback có thể chạy lại nhiều tick rồi chỉ hiển thị kết quả cuối.
- Hai máy không cần đọc cùng giá trị `Date.now()` để thống nhất tick.
- Việc điều phối tốc độ chạy là trách nhiệm của lớp lập lịch, không được bí mật thay đổi \(F\).

Nếu một lượt render 24 lần và lượt khác render 8 lần, nhưng cả hai áp dụng đúng 24 cặp input theo cùng thứ tự, trạng thái cuối trong mô hình vẫn phải bằng nhau.

### 2.2. Những gì phải có trong trạng thái

| Dữ liệu | Có thuộc trạng thái mô phỏng không? | Lý do |
|---|---|---|
| Tick tiếp theo cần chạy | Có | Quyết định thứ tự ưu tiên tưới |
| Vị trí hai người | Có | Quyết định luống được tưới |
| Nước còn trong bình | Có | Thay đổi khả năng thực hiện thao tác |
| Độ ẩm mỗi luống | Có | Quyết định cây đã đạt mức nở hoa chưa |
| Trạng thái bộ sinh số giả ngẫu nhiên | Có | Quyết định lần bổ sung nước sau |
| Phiên bản luật, định danh phiên vườn | Có trong hợp đồng bài | Tránh trộn kết quả khác luật hoặc khác phiên |
| Vị trí camera, độ mờ của chữ | Không, nếu chỉ để vẽ | Không ảnh hưởng luật |
| Danh sách âm thanh đang phát | Không đưa vào reducer của bài | Được xử lý riêng từ sự kiện đã xác nhận |
| Bộ đếm toàn cục tạo ID của vật thể luật chơi | Có, nếu bổ sung tính năng ấy | Nếu bỏ sót, replay có thể tạo ID khác |

Không nên quyết định chỉ dựa vào tên thành phần. Một hoạt ảnh thuần trang trí có thể đứng ngoài trạng thái; một hoạt ảnh mà thời điểm kết thúc cho phép tưới tiếp thì bộ đếm liên quan đã ảnh hưởng luật và phải được mô hình hóa.

## 3. Lockstep: chỉ tiến khi đủ input của tick

Lockstep trong bài vận hành như sau:

1. Thu thập đúng một input bất biến cho mỗi actor tại tick \(t\).
2. Chỉ khi cả hai input đã có, gọi \(F(S_t, I_t)\).
3. Tăng tick và lặp lại.

Input đến cho tick 12 không cho phép bỏ qua tick 11. Thứ tự nhận được không thay thế thứ tự luật chơi.

| Thời điểm điều phối | Input đã biết | Hành động |
|---|---|---|
| A | Actor 0, tick 0 | Chờ |
| B | Actor 0, tick 1 | Vẫn chờ tick 0 |
| C | Actor 1, tick 0 | Chạy tick 0 |
| D | Actor 1, tick 1 | Chạy tick 1 |

Trong ví dụ này, việc chờ ở A và B không phải lỗi mô phỏng. Đó là chính sách chọn tính nhất quán trước tính phản hồi tức thời.

### 3.1. Điểm mạnh và chi phí

- Không có trạng thái luật chơi dự đoán phải sửa lại.
- Có thể ghi lại chuỗi input để phát lại, nếu hợp đồng xác định được giữ nguyên.
- Mỗi tick thường chỉ phải tính một lần, thay vì nhiều lần do replay.
- Trải nghiệm có thể phải chờ khi input của một người chưa sẵn sàng.
- Có thể thêm độ trễ input có chủ đích để bớt biến động, nhưng không làm thời gian chờ biến mất.
- Chi phí thu thập input, điều phối người tham gia và mô phỏng vẫn phải được tính riêng; “chỉ chia sẻ input” không có nghĩa tổng chi phí bằng không.

Lockstep là lựa chọn hợp lý cho nguyên mẫu có các bước quyết định chậm, thế giới tính lại đắt hoặc khi nhóm muốn xây dựng nền tảng replay trước. Không nên chọn chỉ vì tên kỹ thuật nghe đơn giản. Cần thử cảm giác chờ trong đúng kiểu trò chơi mình làm.

## 4. Rollback: đoán có giới hạn, sửa đúng quá khứ

Rollback giữ cùng mô hình \(F\), nhưng thay đổi điều kiện được phép tiến:

1. Input thật đã biết thì dùng input thật.
2. Input còn thiếu thì dùng một dự đoán được quy định rõ.
3. Lưu \(S_t\), cặp input thực sự đã dùng và sự kiện tạm của tick.
4. Khi input thật đến, so với input từng dùng.
5. Nếu giống, không cần chạy lại.
6. Nếu khác, khôi phục \(S_t\), thay input và chạy lại đến đầu hiện tại.

**Trong bài, dự đoán luôn là `dx = 0, water = false`.** Đây là lựa chọn sư phạm giúp tách nguồn dữ liệu, không phải kết luận rằng dự đoán trung tính luôn cho trải nghiệm tốt nhất.

Một số hệ thống giữ lại input gần nhất để dự đoán. Nếu áp dụng chính sách đó, bộ dự đoán cũng phải xét input theo thứ tự tick khi replay, không được lấy “input cuối cùng vừa đến” theo thứ tự gọi hàm. Hành động nhấn một lần và trạng thái nút đang giữ cần được phân biệt; lặp mù một lệnh một lần có thể tạo thao tác không có thật.

SnapNet mô tả kiến trúc rollback cổ điển bằng chu trình dự đoán, khôi phục trạng thái và mô phỏng lại, đồng thời lưu ý tính không nhất quán do dự đoán sai. Bài này dùng cùng ý tưởng nhưng tự giới hạn ở khu vườn số nguyên và lịch gọi hàm trong bộ nhớ. [Netcode Architectures Part 2: Rollback](https://www.snapnet.dev/blog/netcode-architectures-part-2-rollback/)

### 4.1. Quy ước trước tick để tránh lệch một bước

Nếu input thật của tick 5 khác dự đoán:

- Cần lấy **\(S_5\)**, là trạng thái trước tick 5.
- Chạy lại tick 5 bằng input đã sửa.
- Sau đó chạy lại tick 6, 7, ... đến tick cuối đã từng xử lý.
- Không lấy \(S_6\) rồi chỉ thay input tick 5; tác động sai của tick 5 đã nằm trong \(S_6\).
- Không lấy \(S_4\) rồi bỏ quên chạy tick 4; mỗi bước phải khớp định nghĩa snapshot.

Giả sử `head = 8`, nghĩa là hệ thống đang giữ \(S_8\), đã xử lý tick 0 đến 7 và tick tiếp theo là 8. Sửa tick 5 cần chạy lại đúng ba bước: 5, 6, 7. Sau đó `head` vẫn bằng 8.

```mermaid
flowchart TD
    A["Nhận input thật gắn với tick t"] --> B{"Tick đã được giải phóng?"}
    B -->|Có| C["Không viết lại lịch sử đã xác nhận"]
    B -->|Không| D{"Tick t đã từng mô phỏng?"}
    D -->|Chưa| E["Lưu input chờ đến lượt"]
    D -->|Rồi| F{"Input khác giá trị từng dùng?"}
    F -->|Không| G["Xét tiền tố có thể xác nhận"]
    F -->|Có| H["Khôi phục S_t"]
    H --> I["Bỏ kết quả tạm từ tick t"]
    I --> J["Chạy lại đến head cũ"]
    J --> G
    E --> G
```

Sơ đồ mô tả luồng khái niệm; chương trình JavaScript ở phần sau mới là ví dụ thực thi. Việc hiển thị Mermaid phụ thuộc trình đọc Markdown.

### 4.2. Ví dụ hai lần sửa với dữ liệu đến không theo thứ tự

Khởi đầu: vị trí `[1, 3]`, bình có 3 đơn vị nước, các luống đều có độ ẩm 0. Actor 0 đứng yên. Với seed quy định của mô hình, hai tick đầu không bổ sung nước.

| Bước | Điều đã biết | Trạng thái hoặc hệ quả |
|---|---|---|
| Chạy tick 0 | Actor 1 còn thiếu, đoán đứng yên | Không tưới |
| Chạy tick 1 | Actor 1 còn thiếu, đoán đứng yên | Không tưới |
| Nhận input thật tick 1 | Actor 1 đứng yên và tưới | Replay tick 1, tạm tưới luống 3 |
| Nhận input thật tick 0 | Actor 1 đi trái rồi tưới | Khôi phục trước tick 0, chạy lại tick 0 và 1 |

Kết quả đúng sau hai tick:

- Actor 1 ở luống 2.
- Luống 2 có độ ẩm 2.
- Bình còn 1 đơn vị nước.
- Hai sự kiện tưới đều chỉ đến luống 2.
- Sự kiện tạm tưới luống 3 không được giữ lại.
- Có hai lần rollback, tổng cộng ba tick được replay.
- Input tick 1 đến trước không đủ để xác nhận tick 1 khi tick 0 vẫn còn thiếu.

Điểm dễ bỏ sót là **input tick 1 không đổi nhưng kết quả tick 1 đổi**, vì vị trí đầu tick 1 đã được sửa bởi tick 0.

## 5. Tính xác định là hợp đồng toàn hệ thống

### 5.1. Tick cố định chỉ loại bỏ một nguồn sai khác

Dùng cùng bước thời gian là điều cần thiết cho nhiều thiết kế, nhưng chưa kiểm soát được:

- Thứ tự duyệt các thực thể hoặc xử lý thao tác đồng thời.
- Số lần gọi bộ sinh ngẫu nhiên.
- Dữ liệu cache ảnh hưởng luật nhưng không được lưu.
- Bộ đếm ID đặt ngoài snapshot.
- Thời gian hệ thống, dữ liệu tải bất đồng bộ hay cấu hình khác phiên bản.
- Thứ tự phép toán và cách làm tròn của thư viện toán, engine hoặc bản biên dịch.

Không nên diễn giải bài viết cũ thành quy tắc “số thực không bao giờ xác định”. Vấn đề là phạm vi bảo đảm và các điều kiện cụ thể. Fiedler trình bày những điều kiện khiến tính xác định số thực trở thành bài toán cần kiểm soát, thay vì một tính chất mặc nhiên có giữa mọi bản dựng. [Floating Point Determinism](https://gafferongames.com/post/floating_point_determinism/)

Ngược lại, tài liệu Box2D hiện hành mô tả các biện pháp xác định của chính engine và nhấn mạnh điều đó không tự làm ứng dụng sử dụng engine trở nên xác định. Do đó phải đọc đúng tài liệu của phiên bản thực dùng, không suy diễn từ engine này sang engine khác. Bài không tích hợp hay kiểm thử Box2D. [Box2D: Determinism](https://box2d.org/documentation/md_simulation.html)

### 5.2. Quy tắc đồng thời phải được viết ra

Trong khu vườn:

1. Cả hai người di chuyển trên vị trí của mình.
2. Hai người được phép đứng chung luống.
3. Một lần bổ sung nước được tính trước thao tác tưới.
4. Tick chẵn ưu tiên actor 0, tick lẻ ưu tiên actor 1.
5. Một actor chỉ tưới tối đa một đơn vị mỗi tick.
6. Luống đã đạt độ ẩm 3 không nhận thêm nước.

Nếu bình chỉ còn một đơn vị và cả hai người đều tưới, thứ tự ưu tiên ảnh hưởng kết quả. “Ai được xử lý trước thì tưới trước” chỉ hợp lệ khi “trước” là quy tắc thống nhất, không phải thứ tự callback tình cờ xảy ra.

Luân phiên ưu tiên là luật riêng của mô hình. Nó không bảo đảm mọi khía cạnh công bằng cho mọi trò chơi. Điều quan trọng ở đây là luật rõ, hữu hạn và được tái hiện giống nhau.

### 5.3. Ngẫu nhiên phải có trạng thái có thể khôi phục

Mô hình dùng một bộ sinh số giả ngẫu nhiên 32-bit nhỏ để quyết định lúc bình nhận thêm nước:

- Seed đầu cố định.
- Mỗi tick tiến bộ sinh đúng một lần.
- Trạng thái hiện tại của bộ sinh nằm trong snapshot.
- Replay không lấy seed từ đồng hồ hay dùng `Math.random()`.
- Đây chỉ là nguồn biến thiên luật chơi có thể lặp lại, không phải nguồn ngẫu nhiên cho mục đích bảo mật.

Chỉ lưu seed lúc bắt đầu chưa đủ nếu khi khôi phục \(S_5\) lại để bộ sinh ở trạng thái của tick 12. Các lượt sau sẽ dùng dãy khác. Tương tự, gọi bộ sinh thêm một lần trong render sẽ làm kết quả phụ thuộc số frame được vẽ.

GGPO yêu cầu tách trạng thái, input và phần hiển thị; hướng dẫn của dự án cũng lưu ý đưa trạng thái bộ sinh ngẫu nhiên vào dữ liệu có thể lưu/khôi phục và tránh phụ thuộc đồng hồ ngoài mô phỏng. [GGPO Developer Guide](https://github.com/pond3r/ggpo/blob/master/doc/DeveloperGuide.md)

### 5.4. Chuẩn hóa input trước khi dùng

Input của một actor tại một tick là một mẫu đầy đủ:

```text
dx: -1, 0 hoặc 1
water: true hoặc false
```

Đây là mẫu trạng thái điều khiển cho tick, không phải một chuỗi sự kiện bàn phím rời rạc.

Quy tắc canonical của bài:

- `dx` phải là số nguyên trong đoạn `[-1, 1]`.
- `-0` được đưa về `0`.
- `water` phải thật sự là boolean; số `1` không tự thành `true`.
- Chỉ hai trường có nghĩa được chép sang object mới.
- Trường phụ không ảnh hưởng mô phỏng.
- Một mẫu thật đã nhận cho cặp `(tick, actor)` không được đổi sang giá trị khác.

Việc gán mẫu phần cứng cho tick phải xảy ra một lần ở lớp thu input. Khi replay, dùng lại input lịch sử, không hỏi người chơi đang giữ nút nào vào lúc chạy lại.

### 5.5. So sánh có cấu trúc trước, checksum để hỗ trợ chẩn đoán

Bài dùng một mảng tuần tự hóa có thứ tự trường cố định. Hai trạng thái logic giống nhau được biểu diễn giống nhau mà không phụ thuộc thứ tự thêm thuộc tính vào object.

Checksum 32-bit giúp hiển thị khác biệt ngắn gọn, nhưng:

- Khác checksum là dấu hiệu cần điều tra.
- Trùng checksum không chứng minh trạng thái bằng nhau vì có thể va chạm.
- Chỉ so sánh trạng thái ở cùng tick, cùng phiên vườn và cùng phiên bản luật.
- Khi tìm lỗi, so từng trường tại tick lệch đầu tiên có ích hơn chỉ nhìn một chuỗi số cuối.

Mã dùng `Math.imul` cho phép nhân 32-bit của checksum. Đặc tả ECMAScript mô tả phép nhân modulo \(2^{32}\) của hàm này; còn thuật toán `Math.random()` do triển khai quyết định. Điều đó giải thích lựa chọn phép toán tường minh trong mô hình, không phải chứng nhận cho toàn bộ phần mềm bất kỳ viết bằng JavaScript. [ECMAScript: Math.imul](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-math.imul), [Math.random](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-math.random)

## 6. Đồng hồ, xác nhận và lịch sử hữu hạn

### 6.1. Ba mốc không được đánh đồng

Trong chương trình:

| Ký hiệu | Ý nghĩa |
|---|---|
| `head = state.tick` | Tick tiếp theo sẽ mô phỏng; trạng thái đang có là \(S_{head}\) |
| `confirmed` | Tick cuối của tiền tố đã mô phỏng và có đủ cả hai input thật |
| `head - (confirmed + 1)` | Số tick đã mô phỏng nhưng chưa nằm trong tiền tố xác nhận |

Ban đầu `head = 0`, `confirmed = -1`, nên chưa có tick nào chờ xác nhận.

Nếu `head = 8`, `confirmed = 4`, các tick 5, 6, 7 còn có thể bị ảnh hưởng bởi dữ liệu thiếu. Có đủ input riêng tick 7 không có nghĩa kết quả tick 7 chắc chắn đúng: trạng thái đầu của nó còn có thể thay đổi do tick 5.

**Confirmed ở đây là khái niệm nội bộ của mô hình**, dựa trên giả thiết mỗi actor cung cấp một input thật bất biến cho mỗi tick. Nó không có nghĩa đã ghi bền vững, đã được mọi thiết bị xác nhận hay đã được một dịch vụ bên ngoài chấp nhận.

### 6.2. Không chạy vượt sức chứa lịch sử

Chọn cửa sổ `W = 8`. Nếu đã có 8 tick chưa xác nhận, `advance()` trả `WAIT_HISTORY` và không thay đổi trạng thái.

Không được:

- Ghi đè snapshot của tick cũ nhất trong khi tick đó còn có thể cần sửa.
- Cắt bỏ input chưa xác nhận chỉ để tiếp tục chạy.
- Xem dự đoán cũ thành input thật vì đợi quá lâu.
- Lặng lẽ giảm số bước replay rồi tuyên bố đã hội tụ.

Trong bài, chính sách khi đầy là chờ. Một sản phẩm có thể cần một quy trình tái lập trạng thái đã được thỏa thuận hoặc kết thúc phiên; đó là một tính năng khác, không được giả vờ đã có trong demo này.

### 6.3. Biên cũ và biên tương lai

Một lần nhận input có thể rơi vào các trường hợp:

| Trường hợp | Chính sách của chương trình |
|---|---|
| Tick chưa mô phỏng nhưng trong giới hạn | Lưu input thật |
| Tick đã mô phỏng, còn snapshot, khác giá trị từng dùng | Khôi phục và replay |
| Tick đã mô phỏng, đúng giá trị từng dùng | Không replay, xét xác nhận |
| Cùng mẫu đã lưu trong lịch sử đang giữ | `DUPLICATE`, không thêm tác động |
| Cùng địa chỉ nhưng khác mẫu thật đang giữ | Báo `CONFLICTING_INPUT`, không thay mẫu cũ |
| Tick thuộc tiền tố đã giải phóng | `RETIRED`, không sửa lịch sử |
| Tick quá xa tương lai | `FUTURE_LIMIT`, không lưu |
| Tick hoặc actor sai miền | Báo lỗi đầu vào |

Sau khi giải phóng một tick, chương trình không còn giữ mẫu thật cũ để xác minh một bản nhận lại có giống nó không. Vì thế `RETIRED` **không phải** lời khẳng định “đây là bản trùng đã được so sánh”. Nó chỉ nói địa chỉ này không còn được phép thay đổi trong phiên hiện tại.

Nếu yêu cầu nghiệp vụ cho phép sửa input đã confirmed, phải định nghĩa cơ chế khác và phạm vi dữ liệu khác. Không gọi `receive()` với một giá trị mới rồi mong nó viết lại quá khứ đã giải phóng.

### 6.4. Giới hạn bộ nhớ được tính cả input tương lai

Demo giới hạn input tương lai ở `head + W`. Với bất biến độ sâu chưa xác nhận không vượt `W`:

- Mỗi bảng snapshot, input đã dùng, sự kiện tạm giữ tối đa `W` mục sau khi một lời gọi hoàn tất.
- Bảng input thật có tối đa `2W + 1` địa chỉ tick trong miền giữ lại.
- Trạng thái hiện tại là một bản riêng.
- Một lời gọi có thể trả về nhiều sự kiện vừa confirmed; caller phải tiêu thụ hoặc giới hạn nơi lưu chúng.

Đây là giới hạn số **mục**, không phải phép đo số byte thực của `Map` trên mọi JavaScript runtime. Nếu một snapshot lớn \(B\) byte, phần snapshot và trạng thái hiện tại có quy mô khoảng \((W+1)B\), chưa tính bảng input, sự kiện, object overhead, vùng tạm và chi phí sao chép.

## 7. Hiệu ứng: chạy lại luật không có nghĩa phát lại âm thanh

Hãy tưởng tượng reducer vừa tưới một luống và đồng thời gọi hàm phát tiếng nước. Replay tick đó ba lần sẽ có nguy cơ phát ba tiếng, dù chỉ có một hành động cuối cùng.

Demo giải quyết bằng hai lớp:

1. **Reducer:** chỉ trả về trạng thái và mô tả sự kiện dữ liệu.
2. **Lớp sử dụng kết quả:** chỉ nhận sự kiện qua trường `committed` khi tiền tố tiến lên.

Mỗi sự kiện có ID:

```text
epoch / tick / actor / kind
```

Trong luật hiện tại, mỗi actor chỉ có tối đa một sự kiện `water` và một sự kiện `bloom` mỗi tick. Nếu mở rộng sang nhiều thao tác cùng loại trong một tick, ID phải có thêm số thứ tự ổn định, không lấy số tăng từ một bộ đếm ngoài snapshot.

Trong lúc dự đoán, giao diện có thể đọc trạng thái tạm để vẽ người đứng ở đâu. Khi sửa, vị trí hiển thị có thể đổi. Âm thanh và thông báo hoàn tất ở demo được trì hoãn đến khi confirmed.

### 7.1. Vì sao không cần giữ tập ID mãi mãi trong demo?

`confirmed` chỉ tăng, không giảm. `_confirm()` trả sự kiện của một tick rồi xóa dữ liệu tick ấy. Tick đã giải phóng không được xử lý lại. Vì thế một lời gọi đúng chuỗi trong cùng đối tượng `Session` không trả lại cùng sự kiện đã commit.

Đây không phải bảo đảm “đúng một lần” cho lưu trữ, tiền thưởng hay các hệ thống bên ngoài:

- Tiến trình có thể dừng trước khi caller xử lý giá trị trả về.
- Caller có thể tự gọi hiệu ứng hai lần.
- Một phiên mới dùng lại epoch cũ có thể trùng ID.
- Demo không có lưu trữ bền vững hay cơ chế khôi phục sau khi tiến trình dừng.

Trong sản phẩm thật, một tác động không thể đảo ngược cần một hợp đồng xác nhận và định danh phù hợp với nơi thực hiện nó. Trong bài, ta chỉ ghi sự kiện vào mảng kiểm thử hữu hạn.

### 7.2. Làm mượt hình ảnh không được làm mềm sự thật

Có thể nội suy hoặc làm mượt hình vẽ từ vị trí cũ sang vị trí vừa sửa để người xem đỡ thấy giật. Nhưng tọa độ vẽ đã làm mượt không được quay ngược vào trạng thái luật chơi.

Tương tự:

- Độ rung camera không được đổi vị trí tưới.
- Số frame của hoạt ảnh không quyết định số lần giảm nước.
- Một frame không vẽ không có nghĩa một tick không được mô phỏng.
- Replay không lấy input trực tiếp từ bàn phím.
- Render chỉ đọc một bản trạng thái hoặc dữ liệu trình bày thích hợp; không sửa các mảng do `Session` đang sở hữu.

## 8. Ví dụ hoàn chỉnh: mô hình JavaScript khu vườn

### 8.1. Luật khu vườn và các giới hạn cố ý

- Có 5 luống, đánh số 0 đến 4.
- Actor 0 bắt đầu ở luống 1, actor 1 ở luống 3.
- Bình chứa tối đa 3 đơn vị nước, ban đầu đầy.
- Mỗi luống có độ ẩm nguyên từ 0 đến 3; đạt 3 thì sinh sự kiện nở hoa.
- Bộ sinh số giả ngẫu nhiên tiến một lần mỗi tick. Khi ba bit thấp đều bằng 0, bình nhận thêm một đơn vị nhưng không vượt sức chứa.
- Di chuyển diễn ra trước khi tưới, không có cản nhau.
- Ưu tiên tưới luân phiên theo tick.
- Tick hợp lệ để áp dụng input là 0 đến 9999; trạng thái ở tick 10000 là điểm kết thúc.
- Cửa sổ được phép cấu hình từ 1 đến 120 tick chỉ để giữ quy mô thực hành có giới hạn.
- Tên phiên `garden-demo-1` cố định phục vụ các so sánh trong bài, không phải cơ chế cấp định danh cho sản phẩm thật.

Toàn bộ trạng thái do chương trình tự tạo. `step()` kiểm tra input và tick, nhưng không phải bộ kiểm tra mọi trường của một snapshot tùy ý từ bên ngoài. `Session` dùng thuộc tính công khai để dễ quan sát; caller trong ví dụ tuân thủ quyền sở hữu và không sửa trực tiếp các bảng hay trạng thái. Nếu đóng gói thành thư viện, cần giao diện chỉ đọc hoặc trả bản sao thích hợp.

### 8.2. Cách chạy

Chép **toàn bộ khối JavaScript kế tiếp** vào một tệp `.mjs` và chạy bằng Node.js hỗ trợ ES modules. Không cài gói ngoài, không yêu cầu game engine. Nếu chạy qua stdin, dùng chế độ module. Những khối `text` và sơ đồ trong bài không phải mã cần nối vào chương trình.

Phần `runDelayed` dùng một biến số nguyên tên `clock` chỉ để chọn thứ tự gọi hàm. Nó không mô phỏng đầy đủ hành vi của một hệ thống thực và không đọc thời gian hệ thống.

```javascript
import assert from "node:assert/strict";

const RULES = "garden-lockstep-v1";
const MAX_TICK = 10000;
const NEUTRAL = Object.freeze({ dx: 0, water: false });

function input(raw) {
  if (raw === null || typeof raw !== "object" ||
      !Number.isInteger(raw.dx) || raw.dx < -1 || raw.dx > 1 ||
      typeof raw.water !== "boolean") {
    throw new Error("INVALID_INPUT");
  }
  return { dx: raw.dx === 0 ? 0 : raw.dx, water: raw.water };
}
function sameInput(a, b) {
  return a.dx === b.dx && a.water === b.water;
}
function initial(epoch = "garden-demo-1") {
  return {
    rules: RULES, epoch, tick: 0, positions: [1, 3],
    tank: 3, moisture: [0, 0, 0, 0, 0], rng: 123456789
  };
}
function cloneState(s) {
  return { ...s, positions: [...s.positions], moisture: [...s.moisture] };
}
function nextRandom(x) {
  x ^= x << 13;
  x ^= x >>> 17;
  x ^= x << 5;
  return x >>> 0;
}
function serialize(s) {
  return JSON.stringify([
    s.rules, s.epoch, s.tick, s.positions,
    s.tank, s.moisture, s.rng
  ]);
}
function checksum(s) {
  const text = serialize(s);
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) {
    h = Math.imul(h ^ text.charCodeAt(i), 16777619) >>> 0;
  }
  return h.toString(16).padStart(8, "0");
}
function step(before, rawPair) {
  if (before.rules !== RULES ||
      !Number.isInteger(before.tick) ||
      before.tick < 0 || before.tick >= MAX_TICK) {
    throw new Error("RULES_OR_TICK");
  }
  if (!Array.isArray(rawPair) || rawPair.length !== 2) {
    throw new Error("PAIR_REQUIRED");
  }
  const pair = rawPair.map(input);
  const s = cloneState(before);
  const events = [];
  // Một lần tiến RNG cho mỗi tick, kể cả khi không ai tưới.
  s.rng = nextRandom(s.rng);
  if ((s.rng & 7) === 0) s.tank = Math.min(3, s.tank + 1);
  // Di chuyển đồng thời; hai người được đứng chung một ô.
  for (let actor = 0; actor < 2; actor++) {
    s.positions[actor] = Math.max(
      0, Math.min(4, s.positions[actor] + pair[actor].dx)
    );
  }
  // Khi nước ít, thứ tự ưu tiên luân phiên theo tick.
  for (const actor of [s.tick % 2, (s.tick + 1) % 2]) {
    const plot = s.positions[actor];
    if (!pair[actor].water || s.tank === 0 || s.moisture[plot] === 3) {
      continue;
    }
    s.tank--;
    s.moisture[plot]++;
    events.push({
      id: s.epoch + "/" + s.tick + "/" + actor + "/water",
      tick: s.tick, actor, kind: "water", plot
    });
    if (s.moisture[plot] === 3) {
      events.push({
        id: s.epoch + "/" + s.tick + "/" + actor + "/bloom",
        tick: s.tick, actor, kind: "bloom", plot
      });
    }
  }
  s.tick++;
  return { state: s, events };
}

class Session {
  constructor(mode = "rollback", window = 8) {
    if (!["lockstep", "rollback"].includes(mode) ||
        !Number.isInteger(window) || window < 1 || window > 120) {
      throw new Error("INVALID_CONFIGURATION");
    }
    this.mode = mode;
    this.window = window;
    this.state = initial();
    this.confirmed = -1; // Tick cuối của tiền tố đủ input thật.
    this.actual = new Map();
    this.before = new Map(); // before[t] chính là S_t.
    this.used = new Map();
    this.events = new Map();
    this.rollbacks = 0;
    this.replayedTicks = 0;
  }
  receive(tick, actor, raw) {
    if (!Number.isInteger(tick) || tick < 0 || tick >= MAX_TICK ||
        ![0, 1].includes(actor)) throw new Error("INVALID_ADDRESS");
    const value = input(raw); // Chép, không giữ object của caller.
    if (tick <= this.confirmed) {
      return { kind: "RETIRED", committed: [] };
    }
    if (tick > this.state.tick + this.window) {
      return { kind: "FUTURE_LIMIT", committed: [] };
    }
    const row = this.actual.get(tick) ?? [null, null];
    if (row[actor] !== null) {
      if (!sameInput(row[actor], value)) throw new Error("CONFLICTING_INPUT");
      return { kind: "DUPLICATE", committed: [] };
    }
    row[actor] = value;
    this.actual.set(tick, row);
    const previous = this.used.get(tick);
    if (previous && !sameInput(previous[actor], value)) {
      // tick chưa confirmed và đã mô phỏng nên phải còn S_tick.
      const saved = this.before.get(tick);
      if (!saved) throw new Error("MISSING_HISTORY");
      const head = this.state.tick;
      this.state = cloneState(saved);
      for (const map of [this.before, this.used, this.events]) {
        for (const key of map.keys()) if (key >= tick) map.delete(key);
      }
      this.rollbacks++;
      this.replayedTicks += head - tick;
      while (this.state.tick < head) this._step();
    }
    return { kind: "ACCEPTED", committed: this._confirm() };
  }
  advance() {
    const head = this.state.tick;
    if (head === MAX_TICK) return { kind: "END", committed: [] };
    const row = this.actual.get(head);
    if (this.mode === "lockstep" && (!row || row.includes(null))) {
      return { kind: "WAIT_INPUT", committed: [] };
    }
    if (head - (this.confirmed + 1) >= this.window) {
      return { kind: "WAIT_HISTORY", committed: [] };
    }
    this._step();
    return { kind: "STEPPED", committed: this._confirm() };
  }
  _step() {
    const tick = this.state.tick;
    const row = this.actual.get(tick) ?? [null, null];
    const pair = row.map(value => input(value ?? NEUTRAL));
    this.before.set(tick, cloneState(this.state));
    this.used.set(tick, pair);
    const result = step(this.state, pair);
    this.state = result.state;
    this.events.set(tick, result.events);
  }
  _confirm() {
    const committed = [];
    while (this.confirmed + 1 < this.state.tick) {
      const tick = this.confirmed + 1;
      const row = this.actual.get(tick);
      if (!row || row.includes(null)) break;
      committed.push(...this.events.get(tick));
      this.confirmed = tick;
      for (const map of [this.actual, this.before, this.used, this.events]) {
        map.delete(tick);
      }
    }
    return committed;
  }
  sizes() {
    return {
      actual: this.actual.size, before: this.before.size,
      used: this.used.size, events: this.events.size
    };
  }
}

// Kiểm thử độc lập, không mở kết nối, không dùng engine hoặc thời gian thật.
let checks = 0;
function equal(a, b) { checks++; assert.deepStrictEqual(a, b); }
function truth(value) { checks++; assert.ok(value); }
function raises(fn, message) {
  checks++;
  assert.throws(fn, { message });
}
function withinBounds(session) {
  const n = session.sizes(), w = session.window;
  truth(n.before <= w && n.used <= w && n.events <= w);
  truth(n.actual <= 2 * w + 1);
}
function transcript(length) {
  return Array.from({ length }, (_, tick) => [
    { dx: tick % 3 - 1, water: tick % 2 === 0 },
    { dx: (tick + 1) % 3 - 1, water: tick % 3 !== 0 }
  ]);
}
function reference(rows) {
  let state = initial();
  const events = [];
  for (const row of rows) {
    const result = step(state, row);
    state = result.state;
    events.push(...result.events);
  }
  return { state, events };
}
function collect(log, result) {
  log.push(...result.committed);
  return result.kind;
}
function runDelayed(rows, variant, mode = "rollback") {
  const session = new Session(mode, 8);
  const log = [];
  const due = rows.map((pair, tick) => ({
    tick, at: tick + (tick * 7 + variant) % 4, value: pair[1]
  }));
  for (let clock = 0; clock < rows.length + 4; clock++) {
    if (clock < rows.length) {
      collect(log, session.receive(clock, 0, rows[clock][0]));
    }
    // Ties có thứ tự đảo để không nhầm thứ tự nhận với thứ tự tick.
    const ready = due.filter(item => item.at === clock).reverse();
    for (const item of ready) {
      collect(log, session.receive(item.tick, 1, item.value));
      withinBounds(session);
    }
    if (clock < rows.length && mode === "rollback") {
      equal(collect(log, session.advance()), "STEPPED");
      withinBounds(session);
    }
    if (mode === "lockstep") {
      while (session.state.tick < rows.length) {
        const kind = collect(log, session.advance());
        withinBounds(session);
        if (kind !== "STEPPED") break;
      }
    }
  }
  return { session, log };
}

// 1. Reducer thuần và snapshot tách biệt.
const s0 = initial();
const encoded0 = serialize(s0);
const pair0 = [{ dx: 1, water: true }, { dx: -1, water: true }];
const one = step(s0, pair0);
equal(serialize(s0), encoded0);
equal(one, step(s0, pair0));
equal(one.state.positions, [2, 2]);
equal(one.state.moisture, [0, 0, 2, 0, 0]);
equal(one.state.tank, 1);
const saved = cloneState(one.state);
one.state.moisture[0] = 3;
equal(saved.moisture[0], 0);

// 2. Lockstep không tự đoán dữ liệu còn thiếu.
const lock = new Session("lockstep", 3);
equal(lock.advance().kind, "WAIT_INPUT");
lock.receive(0, 0, NEUTRAL);
equal(lock.advance().kind, "WAIT_INPUT");
equal(lock.state.tick, 0);
lock.receive(0, 1, NEUTRAL);
equal(lock.advance().kind, "STEPPED");
equal(lock.confirmed, 0);

// 3. Input đến muộn nhưng đúng dự đoán không cần replay.
const matches = new Session();
matches.receive(0, 0, NEUTRAL);
matches.advance();
const seedAfter = matches.state.rng;
matches.receive(0, 1, NEUTRAL);
equal(matches.rollbacks, 0);
equal(matches.state.rng, seedAfter);
equal(matches.confirmed, 0);

// 4. Sai dự đoán, dữ liệu tick 1 đến trước tick 0.
const repair = new Session();
const repairLog = [];
for (let tick = 0; tick < 2; tick++) {
  repair.receive(tick, 0, NEUTRAL);
  collect(repairLog, repair.advance());
}
equal(repairLog.length, 0);
collect(repairLog, repair.receive(1, 1, { dx: 0, water: true }));
equal(repair.confirmed, -1);
collect(repairLog, repair.receive(0, 1, { dx: -1, water: true }));
const repairTruth = reference([
  [NEUTRAL, { dx: -1, water: true }],
  [NEUTRAL, { dx: 0, water: true }]
]);
equal(repair.state, repairTruth.state);
equal(repairLog, repairTruth.events);
equal(repair.rollbacks, 2);
equal(repair.replayedTicks, 3);
equal(new Set(repairLog.map(e => e.id)).size, repairLog.length);
equal(repair.receive(0, 1, NEUTRAL).kind, "RETIRED");

// 5. Cửa sổ hữu hạn: không ghi đè snapshot chưa confirmed.
const bounded = new Session("rollback", 3);
for (let tick = 0; tick < 3; tick++) {
  bounded.receive(tick, 0, NEUTRAL);
  equal(bounded.advance().kind, "STEPPED");
}
bounded.receive(3, 0, NEUTRAL);
const atLimit = serialize(bounded.state);
equal(bounded.advance().kind, "WAIT_HISTORY");
equal(serialize(bounded.state), atLimit);
equal(bounded.before.has(0), true);
bounded.receive(2, 1, NEUTRAL);
equal(bounded.confirmed, -1);
bounded.receive(0, 1, NEUTRAL); // Đúng ở biên lịch sử cũ nhất.
equal(bounded.confirmed, 0);
bounded.receive(1, 1, NEUTRAL);
equal(bounded.confirmed, 2);
equal(bounded.before.size, 0);
equal(bounded.advance().kind, "STEPPED");
withinBounds(bounded);

// 6. Input canonical được chép; trùng/xung đột được phân biệt.
const immutable = new Session();
const caller = { dx: 1, water: false };
immutable.receive(0, 0, caller);
caller.dx = -1;
equal(immutable.actual.get(0)[0].dx, 1);
equal(immutable.receive(0, 0, { dx: 1, water: false }).kind, "DUPLICATE");
raises(() => immutable.receive(0, 0, NEUTRAL), "CONFLICTING_INPUT");
raises(() => immutable.receive(0, 1, { dx: 0.5, water: false }),
  "INVALID_INPUT");
raises(() => immutable.receive(-1, 0, NEUTRAL), "INVALID_ADDRESS");
equal(immutable.receive(9, 1, NEUTRAL).kind, "FUTURE_LIMIT");
equal(immutable.actual.size, 1);

// 7. Nhiều lịch nhận trung thực phải hội tụ về cùng oracle.
for (const length of [1, 2, 24, 240]) {
  const rows = transcript(length);
  const oracle = reference(rows);
  for (let variant = 0; variant < 4; variant++) {
    for (const mode of ["lockstep", "rollback"]) {
      const { session, log } = runDelayed(rows, variant, mode);
      equal(session.state, oracle.state);
      equal(session.confirmed, length - 1);
      equal(log, oracle.events);
      equal(new Set(log.map(e => e.id)).size, log.length);
      equal(session.sizes(), { actual: 0, before: 0, used: 0, events: 0 });
      equal(checksum(session.state), checksum(oracle.state));
    }
  }
}

// 8. Nhóm render không thay đổi chuỗi bước simulation.
const rows24 = transcript(24);
function grouped(groups) {
  let state = initial(), cursor = 0, renders = 0;
  for (const count of groups) {
    for (let i = 0; i < count; i++) {
      state = step(state, rows24[cursor++]).state;
    }
    renders++;
  }
  equal(cursor, rows24.length);
  return { state, renders };
}
const g1 = grouped(Array(24).fill(1));
const g2 = grouped(Array(8).fill(3));
const g3 = grouped([5, 0, 7, 12]);
equal(g1.state, g2.state);
equal(g2.state, g3.state);
equal([g1.renders, g2.renders, g3.renders], [24, 8, 4]);

// 9. Seed hiện tại không thay được seed của snapshot.
let later = initial();
for (let i = 0; i < 5; i++) later = step(later, [NEUTRAL, NEUTRAL]).state;
const wrong = { ...initial(), rng: later.rng };
truth(serialize(step(wrong, pair0).state) !== serialize(step(initial(), pair0).state));
raises(() => step({ ...initial(), tick: MAX_TICK }, [NEUTRAL, NEUTRAL]),
  "RULES_OR_TICK");
console.log("PASS", checks, "in-memory assertions");
console.log("oracle24", serialize(reference(rows24).state));
console.log("checksum24", checksum(reference(rows24).state));
```

### 8.3. Đầu ra dự kiến

```text
PASS 12006 in-memory assertions
oracle24 ["garden-lockstep-v1","garden-demo-1",24,[1,3],0,[3,1,0,1,1],4162840742]
checksum24 889e4dab
```

Số assertion trên tính cả các lần kiểm tra giới hạn bảng trong mỗi lượt nhận và chạy tick. Không nên diễn giải con số này thành mức bao phủ tuyệt đối. Các kiểm tra có mục tiêu hữu hạn và đều ở trong bộ nhớ của một tiến trình.

### 8.4. Đọc cấu trúc chương trình

| Thành phần | Trách nhiệm | Không được làm |
|---|---|---|
| `input` | Xác minh miền điều khiển, tạo bản canonical | Đọc input phần cứng |
| `initial` | Tạo cùng trạng thái đầu cho các lượt so sánh | Lấy seed từ đồng hồ |
| `cloneState` | Chép đủ các trường của schema hiện tại | Chia sẻ mảng mutable với snapshot |
| `step` | Áp dụng đúng một tick luật chơi | Vẽ, phát âm thanh, chờ hay chạy bất đồng bộ |
| `serialize` | Chọn trường và thứ tự biểu diễn trạng thái | Bỏ trường ảnh hưởng tương lai |
| `Session.receive` | Lưu input thật, phát hiện sai dự đoán | Thay mẫu thật cũ bằng mẫu mới |
| `Session.advance` | Chọn có được chạy tick kế tiếp không | Vượt giới hạn lịch sử |
| `Session._confirm` | Tiến tiền tố đủ input thật, trả sự kiện một lần | Xác nhận riêng một tick đang đứng sau lỗ hổng |
| `reference` | Chạy input hoàn toàn biết trước | Dùng dự đoán giống hệ thống đang kiểm thử |

`reference` là oracle theo **luật của chính bài**: nó cho biết đầu ra khi áp dụng đủ input thật từ đầu, không phải chứng minh độc lập rằng thiết kế trò chơi đã đúng với mọi yêu cầu. Muốn kiểm tra luật bình nước, còn cần các ví dụ tay và kỳ vọng cụ thể như mục đầu của bộ kiểm thử.

### 8.5. Vì sao xóa các kết quả từ tick bị sửa?

Khi sửa tick \(t\), những thứ sau có thể sai từ \(t\) trở đi:

- Vị trí đầu các tick sau.
- Lượng nước còn lại.
- Luống được tưới.
- Sự kiện nở hoa.
- Cặp input dự đoán đã từng dùng nếu thay chính sách dự đoán.
- Snapshot dùng làm đầu vào cho các lần sửa tiếp.

Vì vậy, chương trình xóa `before`, `used`, `events` của đoạn cần chạy lại, nhưng giữ `actual`. Input thật đã nhận không bị xóa chỉ vì một suy đoán trước đó sai.

Dự đoán trung tính trong bài không phụ thuộc lịch sử nên đơn giản. Nếu dùng dự đoán theo mẫu đã biết trước đó, việc tái tạo `used` theo thứ tự tick càng quan trọng: không được giữ một kết quả dự đoán đã dựa vào lịch sử cũ.

### 8.6. Vì sao phải xác nhận sau khi replay xong?

Khi input thật đến, bảng `actual` có thể đã đủ cho một đoạn tiền tố mới. Tuy nhiên, sự kiện và trạng thái đang giữ có thể còn là kết quả từ input dự đoán sai.

Thứ tự đúng trong `receive()` là:

1. Chuẩn hóa và lưu input thật.
2. Sửa trạng thái và sự kiện tạm nếu cần.
3. Sau đó mới xét tiến `confirmed`.
4. Trả ra những sự kiện của kết quả đã sửa.

Đảo bước 2 và 3 có thể phát một thông báo từ tương lai tạm rồi mới nhận ra nó không còn tồn tại. Đây là lỗi ranh giới giữa mô phỏng và trình bày, không được chữa bằng cách chỉ đổi hình vẽ cuối.

### 8.7. Bốn quyết định thiết kế và nhánh ngoại lệ

1. **Một reducer dùng chung cho hai chế độ:** `step` không biết đang lockstep hay rollback. Vì thế đổi chính sách chờ không được làm đổi luật tưới; cùng transcript đầy đủ phải về cùng oracle.
2. **Snapshot trước tick và input thật bất biến:** lưu `before[t] = S_t` để sửa đúng bước đầu bị ảnh hưởng. Giữ `actual` qua replay để một input thật đã biết ở tick sau không vô tình trở về dự đoán.
3. **Giới hạn cả quá khứ lẫn tương lai:** `W` chặn số tick chưa xác nhận, còn `head + W` chặn địa chỉ nhận trước. Chỉ chặn snapshot sẽ chưa đủ nếu input tương lai cứ được lưu mãi.
4. **Commit sau sửa, trình bày ở ngoài reducer:** sự kiện tạm bị thay cùng trạng thái; chỉ sự kiện của tiền tố đủ input mới rời `Session`. Cách này tránh vừa phát thông báo cuối sai vừa cố chữa bằng tập ID chống trùng.

Các nhánh dưới đây là một phần của đầu ra giao diện, không phải ngoại lệ có thể bỏ qua để giữ hình ảnh tiếp tục chạy:

| Dữ kiện ở đầu lời gọi | Đầu ra cần thấy | Việc caller làm trong phạm vi demo |
|---|---|---|
| Lockstep thiếu một input tại `head` | `WAIT_INPUT`, tick không đổi | Giữ nguyên mô phỏng, bổ sung đúng mẫu còn thiếu rồi thử tiến lại |
| Rollback đã có `W` tick chưa confirmed | `WAIT_HISTORY`, snapshot cũ vẫn còn | Chờ input thật làm tiến tiền tố, không ghi đè lịch sử |
| Input mới quá `head + W` | `FUTURE_LIMIT`, không lưu mẫu ấy | Không tiến dựa vào mẫu bị từ chối; caller quyết định đưa lại khi thuộc miền hợp lệ |
| Input cùng địa chỉ đang giữ nhưng khác mẫu thật | Ném lỗi `CONFLICTING_INPUT`, giữ mẫu cũ | Dừng lời gọi này để chẩn đoán bên cung cấp dữ liệu, không âm thầm chọn mẫu đến sau |
| Đã mô phỏng đến trạng thái tick 10000 | `END`, không chạy tick 10000 | Kết thúc lượt chạy hữu hạn; không coi đây là một tick cần dự đoán thêm |

Nhánh `RETIRED` vẫn chỉ là từ chối viết lại tick đã giải phóng như phần 6.3; demo không có cơ chế tái lập phiên hay sửa lịch sử đã confirmed.

## 9. Các kiểm tra chứng minh điều gì?

### 9.1. Reducer và quyền sở hữu dữ liệu

Các kiểm tra đầu xác nhận:

- Gọi `step` không sửa trạng thái đầu vào.
- Gọi lại với cùng trạng thái và cùng input tạo cùng đầu ra trong lượt chạy này.
- Hai người cùng đến luống 2, tưới hai đơn vị, bình còn một đơn vị.
- Sửa mảng độ ẩm của một kết quả không làm đổi bản snapshot đã chép.

Việc chép nông toàn bộ object là chưa đủ nếu vẫn dùng chung mảng bên trong. Schema hiện tại chỉ chứa hai mảng cần chép riêng. Khi thêm object lồng sâu, `cloneState` phải được sửa tương ứng hoặc thay bằng một cơ chế sao lưu đã được kiểm chứng.

### 9.2. Chờ và dự đoán là hai trạng thái hợp lệ

Lockstep không có input của người thứ hai thì trả `WAIT_INPUT`, giữ nguyên tick. Rollback có thể chạy với neutral, nhưng nếu neutral sau đó đúng với input thật thì không tăng bộ đếm rollback.

Điều cần kiểm tra không chỉ là “có chạy lại được” mà còn là “không chạy lại khi không cần”. Replay thừa làm mất ngân sách tính toán và có thể làm lộ lỗi tác động phụ.

### 9.3. Sai dự đoán và hội tụ

Ví dụ sửa tick 1 trước rồi tick 0 cho thấy:

- Một tick đã có input thật vẫn chưa chắc được confirmed.
- Replay phải dùng lại toàn bộ input thật từng nhận.
- Các sự kiện tạm cũ phải bị thay, không cộng dồn.
- Kết quả cuối phải bằng oracle cả về trạng thái lẫn danh sách sự kiện.

Các lịch nhận tiếp theo thử bốn biến thể độ trễ 0 đến 3 bước điều phối, với số tick 1, 2, 24 và 240 cho cả lockstep và rollback. Đây là một tập lịch có chủ đích, **không phải** liệt kê mọi cách sắp xếp có thể xảy ra.

### 9.4. Hữu hạn không chỉ ở snapshot

Bộ kiểm thử kiểm tra kích thước cả bốn bảng. Nếu snapshot đã xóa nhưng bảng input thật hoặc sự kiện tạm vẫn tăng mãi, thiết kế vẫn chưa hữu hạn.

Mảng `log` trong bài được giữ để đối chiếu một lượt kiểm thử hữu hạn. Nó không phải hàng đợi sự kiện cho một phiên chạy vô hạn. Caller ngoài bài phải tiêu thụ kết quả trả về thay vì tích lũy không giới hạn.

### 9.5. Bất biến so với tác động quan sát được

Một kiểm tra tốt có thể phát hiện hai nhóm lỗi khác nhau:

| Nhóm | Ví dụ bất biến hoặc kỳ vọng |
|---|---|
| Miền trạng thái | Vị trí trong `[0,4]`, nước trong `[0,3]`, độ ẩm trong `[0,3]` |
| Lịch sử | Không có hơn `W` snapshot chưa confirmed sau một lời gọi |
| Đồng bộ | Trạng thái cuối của lịch nhận bằng trạng thái oracle |
| Trình bày | ID sự kiện commit không lặp trong cùng phiên kiểm thử |
| Cực biên | Tick 10000 không được xử lý tiếp |
| Tính thuần | Trạng thái trước bước không bị sửa |

Mã có chặn miền theo luật và kiểm tra nhiều kỳ vọng cụ thể, nhưng không tự liệt kê mọi trạng thái giả tạo có thể đưa vào `step`. Nếu muốn kiểm thử miền trạng thái theo mọi tick, hãy thêm các assertion tương ứng vào một harness riêng, không coi nội dung bảng này là kết quả đã chạy thêm.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể, rồi kiểm tra lại |
|---|---|---|
| Hai lượt giống nhau một lúc rồi lệch | RNG, bộ đếm hoặc cache ảnh hưởng luật bị bỏ khỏi snapshot; các tick sau đọc dữ liệu ẩn khác nhau | Tìm tick lệch đầu, đưa đủ trường ấy vào trạng thái và `cloneState`; replay cùng input phải bằng cả trạng thái lẫn sự kiện |
| Đúng khi render mỗi tick, sai khi render ít | Render sửa luật hoặc tiến RNG; số frame làm đổi tương lai | Bỏ thao tác sửa trạng thái khỏi render, chỉ tiến RNG trong `step`; chạy lại nhóm 24 × 1 và 8 × 3 tick phải bằng nhau |
| Cây nở hoặc âm thanh phát nhiều lần sau sửa | Phát hiệu ứng trực tiếp trong reducer; replay lặp tác động bên ngoài | Reducer chỉ tạo dữ liệu sự kiện, caller tiêu thụ `committed`; đối chiếu ID không lặp trong một phiên và không phát sự kiện tạm đã bị loại |
| Nước tổng còn đúng nhưng luống sai | Khôi phục sau tick sai hoặc bỏ sót một tick; lịch sử vẫn chứa tác động dự đoán cũ | Khôi phục `before[t]`, xóa kết quả tạm từ `t`, chạy đoạn `[t, oldHead)`; ghi restoreTick và tick replay để so oracle |
| Input đến sau ghi đè “input thật” trước đó | Giữ object của caller hoặc nhận xung đột như mẫu mới; transcript không còn bất biến | Chép bản canonical lúc nhận; trùng thì `DUPLICATE`, khác mẫu thật đang giữ thì `CONFLICTING_INPUT`; sửa object caller không được đổi bản đã lưu |
| Chờ mãi dù đã có input tick cao hơn | Còn lỗ hổng ở tick thấp; nhầm “tick lớn nhất nhận” với tiền tố đủ điều kiện | Tìm tick `confirmed + 1` đang thiếu actor nào và cung cấp đúng input đó; không nhảy confirmed qua lỗ hổng hay tự biến neutral thành dữ liệu thật |
| Bộ nhớ tăng theo thời gian chơi | Chỉ xóa snapshot, quên input/sự kiện hoặc nhận trước vô hạn | Khi confirmed, giải phóng cả bốn bảng; giữ chặn `head + W`, tiêu thụ log bên ngoài và kiểm kích thước sau mỗi lời gọi |
| Đổi máy hoặc bản dựng mới mới lệch | Giả định phạm vi determinism rộng hơn đã kiểm chứng; cùng thuật toán chưa chắc cùng hệ tích hợp | Cố định luật, trạng thái đầu, transcript và ghi runtime/bản dựng; chạy đối chiếu từng tick trên từng mục tiêu, chỉ công bố phạm vi đã đạt |
| Thêm một object mới rồi replay sai | Sao chép nông làm snapshot chia sẻ dữ liệu mutable; sửa hiện tại đổi cả quá khứ | Bổ sung sao chép cho schema mới hoặc cơ chế save/restore đã kiểm thử; thử sửa bản hiện tại và xác nhận snapshot cũ không đổi |
| Chậm theo từng đợt dù trạng thái đúng | Nhiều tick replay hoặc sao chép tốn chi phí; vượt ngân sách frame | Đếm R, đo update/copy/restore trên mục tiêu thật, giảm chi phí hoặc giới hạn ngân sách có chính sách chờ rõ; không bỏ bớt tick replay rồi tuyên bố hội tụ |

Không nên sửa lỗi lệch bằng cách chỉ gửi hoặc gán một vài tọa độ cuối mà vẫn giữ lịch sử sai. Nếu mục tiêu là deterministic replay, cần tìm tick lệch đầu tiên và dữ liệu đã làm \(F\) nhận đầu vào khác.

### Bản ghi chẩn đoán nhỏ nhưng đủ nghĩa

Một bản ghi trong công cụ phát triển có thể gồm:

```text
rules, epoch
tick bắt đầu cần xem
head trước sửa
confirmed trước và sau
actor của input mới
input thật và input từng dùng
checksum trạng thái trước tick
số tick replay
kích thước các bảng
```

Không ghi mọi khung hình vô hạn. Dùng một vùng lưu hữu hạn hoặc xuất riêng một đoạn tái hiện đã chọn. Với khu vườn, input và trạng thái là dữ liệu thử vô hại; trong sản phẩm có dữ liệu cá nhân, còn phải thiết kế phạm vi ghi phù hợp.

### Kiểm tra theo thứ tự để tránh đoán mò

1. Xác nhận cùng phiên luật và cùng trạng thái đầu.
2. Tìm tick đầu có trạng thái khác.
3. So input canonical của tick đó.
4. Nếu input giống, so tất cả trường của snapshot trước tick.
5. Nếu snapshot cũng giống, tìm dữ liệu ẩn trong \(F\).
6. Sau khi sửa nguyên nhân, chạy lại lịch đã tái hiện được lỗi.
7. Bổ sung trường hợp ấy vào bộ kiểm thử hữu hạn.

Đừng bắt đầu bằng việc tăng cửa sổ. Nếu reducer không xác định, giữ thêm lịch sử chỉ giúp replay sai nhiều bước hơn.

## 10. Đánh đổi khi chọn kiến trúc

| Câu hỏi | Lockstep của bài | Rollback của bài |
|---|---|---|
| Khi thiếu input thật | Chờ | Dự đoán neutral trong giới hạn |
| Trạng thái tạm có thể đổi không? | Không do dự đoán input | Có |
| Cần lưu snapshot để sửa input muộn? | Không cho chính sách chờ thuần | Có |
| Chi phí chạy lại | Không do dự đoán | Có, tùy đoạn bị sửa |
| Phản hồi khi đủ điều kiện chạy trước | Chịu chờ input thiếu | Có thể phản hồi sớm hơn |
| Hiệu ứng cuối cùng | Sau tick đủ input thật | Sau tiền tố đã xác nhận |
| Yêu cầu deterministic replay | Có | Có, đồng thời cần save/restore đúng |
| Khi vượt ngân sách lịch sử | Không tiến vì thiếu input | Không tiến vì `WAIT_HISTORY` |

Không có lựa chọn luôn thắng. Với một khu vườn có hành động chậm, lockstep có thể đủ dễ chịu và giảm độ phức tạp. Với thao tác di chuyển cần phản hồi nhanh, rollback có thể đáng giá nếu số tick cần chạy lại và cách sửa hình ảnh nằm trong ngân sách.

### 10.1. Ngân sách CPU và bộ nhớ

Gọi:

- \(C_{step}\): thời gian chạy một tick.
- \(C_{copy}\): chi phí chụp hoặc phục hồi các dữ liệu cần thiết.
- \(R\): số tick chạy lại do một lần sửa.

Một ước lượng sơ bộ cho đợt sửa là:

\[
C_{repair} \approx C_{restore} + R(C_{step} + C_{copy})
\]

Ước lượng này chưa bao gồm mọi thao tác bảng, thu gom bộ nhớ, dựng dữ liệu trình bày và các đợt sửa khác trong cùng frame. Không dùng thời gian chạy chương trình console nhỏ để khẳng định một thế giới lớn sẽ đáp ứng cùng ngân sách.

Một cửa sổ lớn hơn có thể chứa được lịch sử sâu hơn nhưng cũng tăng bộ nhớ và lượng công việc replay tệ nhất. Giảm cửa sổ làm ngân sách chặt hơn nhưng có thể phải chờ sớm hơn. Cần chọn bằng đo đạc của nguyên mẫu thật, không bằng một giá trị truyền miệng.

### 10.2. Tách ba câu hỏi đánh giá

1. **Đúng không?** So với oracle trên cùng input thật.
2. **Đủ nhanh không?** Đo chi phí update, sao chép và replay trên nền tảng mục tiêu.
3. **Có dễ chịu không?** Quan sát chờ, sửa vị trí, hoạt ảnh và âm thanh trong trải nghiệm người chơi.

Bộ mã trong bài chủ yếu trả lời câu đầu trong phạm vi một tiến trình. Nó chưa trả lời hai câu sau cho một sản phẩm dùng engine.

## Bài thực hành

Mỗi bài dưới đây nêu đủ dữ liệu để giải riêng. Có thể làm trên giấy trước, rồi mới đối chiếu lời giải. Không cần dùng trạng thái còn lại từ bài tập khác.

### Bài 1. Chọn snapshot và đếm replay

Một phiên đang giữ \(S_{12}\), nghĩa là đã xử lý tick 0 đến 11. Tick cuối confirmed là 6. Input thật mới của tick 8 khác input đã dùng; snapshot các tick 7 đến 11 còn đầy đủ.

1. Phải khôi phục snapshot nào?
2. Chạy lại những tick nào, tổng cộng bao nhiêu?
3. Sau sửa, `head` là bao nhiêu?
4. Có thể tự kết luận tick 11 đã confirmed không?

<details>
<summary>Lời giải bài 1</summary>

Khôi phục \(S_8\), chạy lại tick 8, 9, 10, 11: tổng cộng bốn tick. Sau sửa, trạng thái lại là \(S_{12}\), nên `head` vẫn bằng 12.

Không thể suy ra tick 11 đã confirmed. Cần đủ input thật liên tục cho tick 7 trở đi; đề chưa nói input của tick 7 đã đủ. Biết một input muộn của tick 8 không đồng nghĩa biết mọi input của toàn đoạn.

Lấy \(S_9\) sẽ giữ lại tác động sai của tick 8. Lấy đúng \(S_8\) nhưng chỉ chạy đến tick 10 lại để phiên ở \(S_{11}\), chậm hơn đầu cũ một bước.

</details>

### Bài 2. Chuẩn hóa và tính bất biến của input

Một hệ thống dùng đúng hàm `input()` trong bài. Xét độc lập các mẫu:

```text
A = { dx: -0, water: false }
B = { dx: 1.2, water: false }
C = { dx: 0, water: 1 }
D = { dx: 1, water: true, note: "trang trí" }
```

1. Mẫu nào hợp lệ? Giá trị canonical là gì?
2. Một caller gửi D, sau đó sửa `D.dx = -1`. Mẫu hệ thống đã lưu có nên đổi không?
3. Nếu tick chưa giải phóng và caller gửi lại cùng địa chỉ với `dx = -1`, `water = true`, kết quả là gì?

<details>
<summary>Lời giải bài 2</summary>

A hợp lệ và thành `{ dx: 0, water: false }`. B không hợp lệ vì `dx` không phải số nguyên. C không hợp lệ vì `water` không phải boolean. D hợp lệ, canonical chỉ còn `{ dx: 1, water: true }`.

Mẫu đã lưu không đổi vì hệ thống chép các trường có nghĩa sang object mới. Giá trị `note` không tham gia luật và không được giữ trong bản canonical.

Nếu mẫu thật D vẫn đang được giữ, giá trị mới khác mẫu cũ nên báo `CONFLICTING_INPUT`. Không tự sửa input thật cũ. Tính bất biến này khác với việc sửa một dự đoán: dự đoán chưa bao giờ là input thật đã được actor cung cấp.

</details>

### Bài 3. Cửa sổ và điều kiện chờ

Đặt `W = 6`, `head = 20`, `confirmed = 14`. Phiên ở chế độ rollback và chưa chạm giới hạn kết thúc.

1. Có bao nhiêu tick đã mô phỏng nhưng chưa confirmed?
2. Có được chạy thêm một tick không?
3. Sau bước ấy nếu chưa nhận thêm input, lời gọi tiếp theo trả gì?
4. Snapshot cũ nhất còn có thể cần để sửa là \(S_t\) nào?
5. Input thật mới cho tick 14 có được viết lại lịch sử không?

<details>
<summary>Lời giải bài 3</summary>

Độ sâu chưa confirmed là `20 - (14 + 1) = 5`, tương ứng tick 15 đến 19. Vì 5 nhỏ hơn 6 nên còn được chạy tick 20. Sau đó `head = 21`, độ sâu bằng 6; nếu confirmed chưa tiến, `advance()` tiếp theo trả `WAIT_HISTORY`.

Snapshot cũ nhất cần giữ là \(S_{15}\). Input cho tick 14 rơi vào miền đã giải phóng và nhận kết quả `RETIRED`, không được viết lại quá khứ.

Nếu sản phẩm cần cho phép sửa tick 14, phải có một quy trình khác với hợp đồng giữ lịch sử và xác nhận mới. Không thể vừa bỏ snapshot vừa hứa hỗ trợ rollback tùy ý về trước.

</details>

### Bài 4. Thứ tự tưới đồng thời

Xét một tick độc lập với trạng thái:

```text
tick = 0
positions = [1, 3]
tank = 1
moisture = [0, 0, 0, 0, 0]
rng = 123456789
actor 0: dx = 1, water = true
actor 1: dx = -1, water = true
```

Với bộ sinh của bài, lần tiến RNG đầu không thêm nước.

1. Hai người đứng ở đâu sau phần di chuyển?
2. Ai tưới được? Bình và luống thay đổi thế nào?
3. Nếu chỉ đổi tick thành 1, còn toàn bộ dữ liệu khác như trên, ai được tưới?
4. Dùng thứ tự nhận input để chọn người tưới sẽ gây vấn đề gì?

<details>
<summary>Lời giải bài 4</summary>

Cả hai đến luống 2. Ở tick 0, thứ tự là `[0, 1]`, nên actor 0 tưới, bình về 0 và độ ẩm luống 2 thành 1. Actor 1 không tưới được vì bình đã hết.

Nếu chỉ đổi tick thành 1, thứ tự thành `[1, 0]`, actor 1 tưới được trước. Kết quả nước và độ ẩm tổng cộng giống trường hợp trên, nhưng actor trong sự kiện khác.

Dùng thứ tự nhận input có thể làm hai lượt chạy chọn actor khác nhau dù tập input giống nhau. Khi actor liên quan nhiệm vụ hoặc thành tích, khác biệt không chỉ là phần hiển thị. Vì vậy phải kiểm tra cả sự kiện, không chỉ một vài giá trị tổng.

</details>

### Bài 5. Sự kiện tạm và confirmed

Trong một phiên riêng, tick 3 vẫn thiếu input thật. Tick 4 có đủ input nhưng trạng thái đầu tick 4 còn dựa trên dự đoán của tick 3. Một lần mô phỏng tạm tạo sự kiện:

```text
garden-X/4/1/bloom
```

Input thật tick 3 đến muộn khiến replay không còn tạo sự kiện ấy.

1. Có nên phát thông báo hoàn tất không thể rút lại ngay khi tick 4 chạy lần đầu không?
2. Chỉ dùng tập ID “đã phát” có giải quyết được sự kiện vốn không nên tồn tại không?
3. Theo chính sách của bài, xử lý dữ liệu sự kiện ra sao?
4. Khi chuyển sang phiên `garden-Y`, vì sao không dùng lại nguyên ID cũ?

<details>
<summary>Lời giải bài 5</summary>

Không nên phát thông báo cuối cùng ngay lần chạy tạm. Tick 4 chưa thuộc tiền tố confirmed vì tick 3 còn thiếu input.

Tập ID chỉ giúp tránh phát lặp một ID; nó không làm một thông báo đã phát nhưng sai biến mất. Đây là hai vấn đề khác nhau: trùng lặp và tính hợp lệ.

Theo bài, xóa sự kiện tạm từ tick 3 trở đi, chạy lại rồi chỉ trả các sự kiện của kết quả đúng qua `committed` khi tiền tố đủ điều kiện. Sự kiện nở hoa đã bị loại sẽ không được phát thành thông báo cuối cùng.

Epoch nằm trong ID để phân biệt các phiên. Dùng lại nguyên ID có thể khiến nơi nhận nhầm sự kiện mới thành sự kiện cũ. Demo không triển khai bộ cấp epoch hay nơi lưu bền vững.

</details>

### Bài 6. Tính ngân sách và chỉ ra phần chưa được chứng minh

Một nguyên mẫu đo được:

```text
snapshot trạng thái: 2 KiB
W: 12 tick
một tick update: 0,4 ms
một đợt sửa chạy lại: 8 tick
```

Bỏ qua mọi overhead khi tính hai câu đầu.

1. Snapshot lịch sử cùng một bản trạng thái hiện tại cần khoảng bao nhiêu KiB?
2. Riêng tám lần update chiếm bao nhiêu ms?
3. Những phần nào chưa nằm trong hai con số đó?
4. Một lần chạy in `PASS` trên Node.js có đủ chứng minh bản engine trên mọi thiết bị vừa xác định vừa mượt không?

<details>
<summary>Lời giải bài 6</summary>

Với tối đa 12 snapshot lịch sử và một trạng thái hiện tại, phần này khoảng `(12 + 1) × 2 = 26 KiB`.

Tám lần update là `8 × 0,4 = 3,2 ms`.

Chưa tính input, sự kiện, overhead của cấu trúc dữ liệu, vùng sao chép tạm, khôi phục snapshot, dựng dữ liệu hiển thị, thu gom bộ nhớ và các công việc khác trong cùng frame. Nếu có nhiều đợt sửa trong một frame, tổng chi phí còn lớn hơn.

Không. Lần chạy console chỉ kiểm tra mô hình cụ thể trong môi trường đã chạy. Bản engine cần kiểm tra save/restore, luật dùng thư viện thật, bản dựng mục tiêu, lịch input, hiệu ứng, hiệu năng và cảm nhận người chơi trên các nền tảng được tuyên bố hỗ trợ.

</details>

## Câu hỏi tự kiểm tra

Trả lời trước khi mở phần đáp án.

1. Vì sao cùng tick rate chưa đủ bảo đảm hai lượt mô phỏng cho kết quả giống nhau?
2. `head = 9` nghĩa là tick 9 đã chạy chưa?
3. Input thật đến muộn nhưng bằng input từng dự đoán có nhất thiết phải replay không?
4. Tick 10 đủ input, tick 9 còn thiếu: có thể phát kết quả cuối của tick 10 theo chính sách tiền tố trong bài không?
5. Vì sao snapshot phải chứa trạng thái RNG hiện tại chứ không chỉ seed lúc bắt đầu?
6. Vì sao kiểm tra checksum bằng nhau không thay thế so sánh đầy đủ trong bộ kiểm thử?
7. `RETIRED` có chứng minh mẫu mới là bản trùng hợp lệ không?
8. Khi đầy lịch sử, vì sao chờ tốt hơn ghi đè snapshot rồi tiếp tục đoán?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Vẫn có thể khác thứ tự xử lý, input, RNG, dữ liệu ẩn, phiên bản luật hoặc phép toán ngoài phạm vi đã kiểm soát.
2. Chưa. Trạng thái là \(S_9\); đã xử lý đến tick 8 và tick tiếp theo cần chạy là 9.
3. Không. Nếu các trường canonical bằng nhau, tác động đã dùng là đúng; chỉ cần xét có tiến được tiền tố confirmed không.
4. Không theo chính sách bài này. Kết quả tick 10 vẫn có thể thay đổi khi trạng thái từ tick 9 được sửa.
5. Replay phải tiếp tục đúng vị trí trong dãy giả ngẫu nhiên của snapshot, không dùng vị trí hiện tại ở tương lai.
6. Checksum hữu hạn có thể va chạm. So trạng thái và sự kiện còn giúp chỉ rõ trường bị lệch.
7. Không. Dữ liệu cũ đã bị giải phóng; kết quả chỉ mô tả chính sách không nhận thay đổi ở tick ấy.
8. Vì chờ giữ khả năng sửa đúng đoạn chưa xác nhận. Ghi đè sẽ phá điều kiện cần cho replay và khiến phiên chạy trước mà không còn cách bảo đảm hội tụ.

</details>

## Checklist nghiệm thu

- [ ] Định nghĩa duy nhất `S_t`, input của tick và `head`; mọi lượt đối chiếu cùng phiên luật, epoch và trạng thái đầu.
- [ ] Miền input được kiểm tra, canonical được chép một lần và giữ bất biến; trùng và xung đột trả kết quả khác nhau.
- [ ] Thứ tự thao tác đồng thời được viết thành luật, không phụ thuộc lịch nhận; reducer không đọc đồng hồ, phần cứng, tải bất đồng bộ hay RNG toàn cục.
- [ ] Snapshot chứa đủ RNG và dữ liệu mutable ảnh hưởng tương lai; sửa bản hiện tại không làm đổi snapshot cũ.
- [ ] Có thể chạy một tick mà không render/phát âm thanh; đổi nhóm số tick mỗi lần vẽ không đổi kết quả luật.
- [ ] So input thật mới với đúng input từng dùng; khôi phục trước tick sai, giữ input thật và chạy đến đúng head cũ.
- [ ] Thay toàn bộ kết quả tạm của đoạn replay, không cộng dồn; sự kiện đã loại không lọt vào kết quả commit.
- [ ] Giới hạn snapshot, input thật, input đã dùng và sự kiện; kiểm cửa sổ đầy, miền tương lai, tick retired, xung đột và biên kết thúc.
- [ ] Tiền tố confirmed không nhảy qua tick thiếu input; hiệu ứng không thể rút lại chỉ tiêu thụ từ `committed`, ID phân biệt phiên/tick/actor/thao tác theo luật.
- [ ] Làm mượt chỉ thay dữ liệu vẽ; có chính sách rõ cho quá cửa sổ và yêu cầu sửa lịch sử đã giải phóng, không ngầm tuyên bố demo hỗ trợ chúng.
- [ ] So cả trạng thái và sự kiện với oracle đầy đủ input; bao gồm đúng dự đoán, sai dự đoán và nhận không theo thứ tự tick, không dùng checksum trùng làm bằng chứng duy nhất.
- [ ] Đánh giá riêng CPU, bộ nhớ và cảm nhận sửa hình ảnh; mỗi tuyên bố engine/nền tảng dựa trên phép kiểm thực tế của bản dựng mục tiêu, không suy từ console.

Checklist là công cụ tự đánh giá khi phát triển nguyên mẫu, không phải lời khẳng định rằng các bước tích hợp ngoài bài đã được thực hiện.


## Kết luận

Lockstep và rollback chia sẻ một nền tảng: trạng thái, input và quy tắc chuyển tick phải đủ rõ để lặp lại. Chúng khác ở quyết định khi thiếu input: chờ trước, hay dự đoán có giới hạn rồi sửa.

Với rollback, ba ranh giới quan trọng nhất là **trước tick so với sau tick**, **input thật so với input dự đoán**, và **kết quả tạm so với kết quả đã xác nhận**. Giữ đúng các ranh giới ấy giúp replay trở thành một phép tính kiểm chứng được, thay vì một thao tác vá vị trí bằng cảm giác.

Mô hình khu vườn minh họa điều đó bằng số nguyên, lịch sử hữu hạn và các kiểm tra vô hại trong bộ nhớ. Khi chuyển sang engine hoặc sản phẩm thật, phải kiểm chứng lại đúng hệ thống và phạm vi nền tảng mình định hỗ trợ.

## Tài liệu tham khảo

Các trang dưới đây được dùng để đối chiếu khái niệm và phạm vi kỹ thuật khi biên soạn. Chúng không thay thế hợp đồng cụ thể của khu vườn trong bài.

1. [Glenn Fiedler: Deterministic Lockstep](https://gafferongames.com/post/deterministic_lockstep/)  
   Đọc về đồng bộ input và lý do phải tái hiện chính xác mô phỏng. Phân biệt lập luận khái niệm với các điều kiện của ví dụ engine trong bài gốc.

2. [Glenn Fiedler: Floating Point Determinism](https://gafferongames.com/post/floating_point_determinism/)  
   Đọc để thấy phạm vi bản dựng và phép toán là một phần của bài toán. Đây là bài viết theo bối cảnh thời điểm xuất bản, không phải bảng bảo đảm hiện hành của mọi engine.

3. [GGPO: Developer Guide](https://github.com/pond3r/ggpo/blob/master/doc/DeveloperGuide.md)  
   Chú ý các phần trạng thái/input, lưu/khôi phục, bước thời gian cố định, RNG và tách render. Bài học không gọi API GGPO.

4. [Jay Mattis, SnapNet: Netcode Architectures Part 2: Rollback](https://www.snapnet.dev/blog/netcode-architectures-part-2-rollback/)  
   Tham khảo vòng đời dự đoán và các đánh đổi của rollback cổ điển. Không suy rằng mọi sản phẩm mang tên rollback dùng đúng cùng mô hình.

5. [Box2D: Simulation, phần Determinism](https://box2d.org/documentation/md_simulation.html)  
   Ví dụ tài liệu engine phân định bảo đảm bên trong với trách nhiệm của ứng dụng. Không có kiểm thử tích hợp Box2D trong bài.

6. [ECMAScript: Math.imul](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-math.imul) và [Math.random](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-math.random)  
   Đối chiếu ý nghĩa phép toán dùng trong checksum và lý do không dựa vào RNG mặc định cho chuỗi có thể lưu/khôi phục.
