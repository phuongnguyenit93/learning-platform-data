# Phân biệt chơi mạng theo lượt và chơi mạng thời gian thực

> **Trọng tâm bài học:** Phân biệt chơi mạng theo lượt và thời gian thực bằng điều kiện làm tiến trạng thái có thẩm quyền, không bằng tên giao thức, hoạt ảnh hay số lần gửi. **Nguyên tắc cốt lõi:** Tách ý định, cửa sổ lượt/tick, kết quả đã chốt và biểu diễn; một lệnh được xếp hàng hoặc gửi lại không tự tạo thêm tác dụng và không chứng minh đã lưu bền.

## Mục tiêu học tập

- Phân loại một tình huống dựa trên lúc trạng thái được chốt, thay vì dựa vào đồ họa, số lần bấm hoặc tên giao thức truyền.
- Tách thời gian suy nghĩ, thời gian mô phỏng, nhịp gửi thông điệp, nhịp snapshot và nhịp vẽ.
- Viết hợp đồng cho một lượt: người đang được hành động, mã lượt, điều kiện chấp nhận, hết hạn và thử gửi lại.
- Viết hợp đồng cho một bước thời gian thực: ranh giới tick, đầu vào thiếu hoặc tới muộn, ưu tiên khi tranh tài nguyên và ý định được thay thế.
- Giải thích vì sao lệnh đã gửi, đã nhận, đã xếp hàng và đã thực thi không phải cùng một sự kiện.
- Chạy một lịch giao thông điệp có kiểm soát để tìm khác biệt hành vi, đồng thời nêu đúng giới hạn của bằng chứng.

## 1. Bối cảnh và kiến thức đầu vào

Hai robot cùng chăm một nhà kính. Mỗi robot có một luống riêng nhưng dùng chung bồn nước. Ở bản thứ nhất, A quyết định xong thì mới đến B; trong lúc B cân nhắc, luống của A không tự nhận thêm một lượt tưới. Ở bản thứ hai, cả hai gửi ý định trong khi thời gian của vòng chơi vẫn trôi; một thao tác tới sau ranh giới cập nhật có thể không còn thuộc bước mà người gửi đang nhìn.

Hình ảnh hai bản có thể giống nhau. Cả hai đều có nút Tưới, đồng hồ và hoạt ảnh nước. Điểm phân biệt nằm trong **quy tắc làm tiến trạng thái có thẩm quyền**: thế giới chờ một quyết định hợp lệ hay tiếp tục theo lịch mô phỏng? Trả lời câu này trước khi chọn thư viện mạng giúp tránh thiết kế một trò chơi theo lượt bằng cách “gửi ít gói”, hoặc một trò chơi thời gian thực bằng cách “gọi hàm mỗi khung hình”.

Bài thuộc chương Nền tảng game mạng. Ta so sánh hai hợp đồng thời gian trên cùng một mô hình nhỏ, chạy được bằng JavaScript trong bộ nhớ. Chưa mở socket, chưa nối dịch vụ, chưa đo Internet và chưa xây hệ thống dự đoán hay hoàn tác trạng thái. Các số tick, thời hạn, tài nguyên và lịch giao thông điệp dưới đây là dữ kiện giảng dạy tự xây dựng, không phải khuyến nghị tốc độ chung cho mọi thể loại.

Kiến thức cần có là đối tượng JavaScript, mảng, hàm, vòng lặp, kiểm tra điều kiện và khái niệm cập nhật trạng thái trò chơi. Không cần biết TCP, UDP hay một engine cụ thể để chạy ví dụ. Nếu chưa quen vòng lặp cố định, hãy hình dung tick là một lần trọng tài đọc đầu vào đã đủ điều kiện rồi cập nhật thế giới theo cùng quy tắc.

Ba từ xuyên suốt cần được giữ riêng:

- **Ý định**: người chơi muốn làm gì, chẳng hạn tưới ở bước kế tiếp.
- **Trạng thái đã xác nhận**: lượng nước, độ lớn cây, lượt hoặc tick mà nơi có thẩm quyền đã chốt.
- **Biểu diễn**: thanh nước, hoạt ảnh, nhãn chờ và các hình ảnh người chơi thấy.

Có thể phát một hiệu ứng nhẹ để xác nhận nút đã được bấm. Không vì vậy mà được cộng độ lớn cây trước khi luật trò chơi xác nhận. Nếu sau này có dự đoán hiển thị, dữ liệu dự đoán vẫn phải được nhận diện riêng.

## 2. Phân loại bằng điều kiện tiến trạng thái

### 2.1. Theo lượt tuần tự

Trong mô hình tuần tự, chỉ một chủ thể hoặc một phía được phép chốt hành động tại một thời điểm. Trạng thái chuyển từ lượt \(n\) sang \(n+1\) khi hành động được xử lý, khi thời hạn kết thúc hoặc khi một quy tắc rõ ràng khác yêu cầu chuyển lượt.

Điều này không có nghĩa tất cả tiến trình đều dừng. Giao diện vẫn vẽ, nhạc vẫn phát, máy chủ vẫn kiểm tra kết nối và đồng hồ lượt vẫn đếm. Điều bị giữ lại là phần luật đã tuyên bố phải chờ lượt: chẳng hạn không tự thêm hành động tưới chỉ vì thêm một giây trôi qua.

Một ván có thể yêu cầu hai người cùng trực tuyến, suy nghĩ trong vài chục giây, hoặc cho phép trả lời sau nhiều giờ. Hai lựa chọn này khác nhau ở vòng đời phiên, thông báo, thời hạn và lưu bền; đều có thể sử dụng luật theo lượt. “Không cần cùng online” không phải định nghĩa bắt buộc của theo lượt.

### 2.2. Theo lượt lập kế hoạch đồng thời

Cả A lẫn B có thể chọn lệnh trong một pha chuẩn bị chung. Khi đủ lệnh hoặc hết hạn, hệ thống giải quyết một lượt theo quy tắc đã định. Quy tắc có thể đồng thời về mặt kết quả hoặc có thứ tự ưu tiên được công bố.

Có hai người bấm cùng lúc không tự biến game thành thời gian thực. Câu hỏi là sau khi A bấm, thế giới tiếp tục vận hành độc lập theo thời gian hay vẫn đợi pha chốt? Nếu game khóa hai kế hoạch rồi mới thực thi một lượt, nó có thể là theo lượt đồng thời.

Trong một thiết kế có thông tin ẩn, gửi trước cũng không nhất thiết cho người khác được xem trước. Quyền quan sát và thời điểm công bố là một trục riêng; không suy ra từ thứ tự callback nhận lệnh.

### 2.3. Thời gian thực

Trong mô hình thời gian thực, vòng mô phỏng tiếp tục tiến theo lịch đã định, kể cả khi một người chưa gửi thao tác mới. Người chơi thường gửi chuỗi đầu vào; nơi có thẩm quyền chọn đầu vào có hiệu lực cho mỗi bước, chạy luật, rồi công bố kết quả.

“Liên tục” là cảm nhận của người chơi, không đòi hỏi máy tính cập nhật vô hạn lần. Mô phỏng có thể tiến bằng các bước rời rạc. Một game cập nhật 20 lần mỗi giây vẫn có thể là thời gian thực; một game theo lượt có vòng kiểm tra máy chủ 20 lần mỗi giây vẫn không vì vậy thành game thời gian thực.

Bản nhà kính trong bài chọn cửa sổ sáu tick và cố tình dùng nhịp chậm để nhìn rõ các ranh giới. Đó không phải mô hình nông nghiệp, vật lý chất lỏng hay đề xuất nhịp mạng sản phẩm.

### 2.4. Các trục độc lập

| Trục thiết kế | Những lựa chọn có thể có | Không được suy ra tự động |
|---|---|---|
| Tiến gameplay | Theo hành động/lượt; theo tick; lai giữa các pha | Tên giao thức truyền |
| Cùng hiện diện | Cùng trực tuyến; trả lời không đồng thời | Mọi game theo lượt đều offline được |
| Quyền quyết định | Trọng tài tập trung; máy chủ của người chơi; mô hình khác có quy tắc xác nhận | Thời gian thực luôn cần một topology duy nhất |
| Tiết lộ thông tin | Hiện ngay; hiện sau chốt; chỉ gửi cho người liên quan | Mọi snapshot đều gửi toàn bộ bí mật |
| Nhịp mô phỏng | Cố định; điều khiển bởi sự kiện; lịch chuyên biệt | Nhịp vẽ bằng nhịp mô phỏng |
| Truyền dữ liệu | Độ tin cậy/thứ tự/phạm vi kênh theo hợp đồng | UDP đồng nghĩa thời gian thực, TCP đồng nghĩa theo lượt |
| Lưu và tiếp tục | Chỉ trong phiên; snapshot bền; nhật ký phù hợp | Lệnh đã ACK nghĩa đã ghi bền |

Tài liệu Authoritative Multiplayer của Nakama minh họa rằng một nền tảng có thể phục vụ nhiều loại nhịp chơi và vẫn yêu cầu người phát triển tự định nghĩa luật phiên. Dùng cách phân loại của sản phẩm để hiểu API của sản phẩm, nhưng khi viết thiết kế của mình, hãy mô tả hành vi và ranh giới chính xác thay vì chỉ sao chép một nhãn thể loại.

## 3. Cùng một nhà kính, hai hợp đồng thời gian

### 3.1. Luật tài nguyên chung

Chỉ có hai người chơi đã được ánh xạ sẵn thành A và B trong mô hình. Mỗi người có một cây riêng. Trạng thái ban đầu mặc định:

- Bồn chung chứa 3 đơn vị nước, sức chứa tối đa 4.
- Cây A và cây B cùng có độ lớn 0, tối đa 3.
- Một bước có thể chọn một trong ba ý định: `water`, `refill`, `wait`.
- `water` tiêu thụ 1 nước và tăng cây của chính người đó thêm 1 nếu bồn còn nước và cây chưa đầy.
- `refill` thêm 1 nước nếu bồn chưa đầy.
- `wait` không đổi tài nguyên.
- Nếu ý định hợp lệ về loại nhưng lúc giải quyết không còn tác dụng, nó vẫn dùng cơ hội hành động đó và có lý do cụ thể như `TANK_EMPTY`.

Quy tắc cuối là lựa chọn thiết kế có chủ ý. Ở bản theo lượt, có thể thiết kế khác bằng cách từ chối thao tác vô ích trước khi tiêu lượt. Bản này giữ cùng một hàm giải quyết tài nguyên cho cả hai chế độ; vì vậy UI phải giải thích “hành động đã xử lý nhưng không có nước” chứ không gọi nó là lỗi mạng.

Nếu một bước có cả hai ý định, chúng dùng chung tài nguyên nên cần quy tắc ưu tiên. Không được để thứ tự gói tới vô tình thành luật tranh nước.

### 3.2. Hợp đồng bản theo lượt

- Có tối đa 8 lượt, đánh số 0 đến 7.
- Lượt chẵn thuộc A, lượt lẻ thuộc B.
- Mỗi lượt được 2.000 ms theo đồng hồ có thẩm quyền trong mô hình.
- Một lệnh đúng epoch, đúng lượt, đúng chủ thể và hợp lệ về hình thức được xử lý ngay.
- Hết hạn tự xử lý `wait`, rồi chuyển lượt.
- Lượt mới có hạn chót bằng thời điểm chuyển lượt cộng 2.000 ms.
- Đến đúng hạn chót, timeout được xử lý trước lệnh tới sau thao tác tiến đồng hồ.
- Không có thao tác tưới tự lặp trong lúc chờ.

Thời hạn ngắn giúp test nhanh; nó không được quảng cáo là dễ tiếp cận hoặc phù hợp suy nghĩ. Sản phẩm cần cho người chơi hiểu thời hạn, các tùy chọn hỗ trợ và hậu quả, rồi kiểm thử với đối tượng phù hợp.

### 3.3. Hợp đồng bản thời gian thực

- Có tối đa 6 tick, tick đầu tiên chốt ở 100 ms; các tick sau ở 200, 300, 400, 500, 600 ms.
- Mỗi tick cách nhau 100 ms trong lịch mô hình: \(f_s=10\ \mathrm{Hz}\).
- Ý định phải nhắm đúng tick kế tiếp chưa chốt.
- Cửa sổ nhận cho tick 1 là \([0,100)\) ms; đúng 100 ms đã sang cửa sổ tick 2.
- Mỗi người có tối đa một ô đầu vào chờ. Mẫu có sequence cao hơn thay thế mẫu chờ trước.
- Nếu thiếu đầu vào, tick đó dùng `wait`; không sao chép thao tác tưới của tick cũ.
- Tick lẻ xử lý A rồi B; tick chẵn xử lý B rồi A.
- Thế giới vẫn tiêu tick khi cả hai đều không gửi.
- `QUEUED` chỉ nghĩa đã xếp hàng cho tick, không nghĩa đã nhận nước hay đã tưới thành công.

Đòi đúng tick kế tiếp là chính sách **nghiêm ngặt và dễ quan sát**, không phải giải pháp chống trễ tối ưu cho sản phẩm. Một hệ thống thực tế có thể dùng cửa sổ đầu vào, bộ đệm, dự đoán hoặc phương án khác. Bài chỉ yêu cầu hiểu mỗi phương án phải nói rõ lệnh thuộc bước nào và lệnh cũ bị xử lý ra sao.

### 3.4. Bất biến có thể kiểm tra

Gọi \(W\) là nước, \(G_A,G_B\) là độ lớn cây, \(R\) là tổng lần nạp có tác dụng và \(C\) là tổng lần tưới có tác dụng:

\[
0\le W\le4,\qquad0\le G_A,G_B\le3
\]

\[
W = W_0+R-C,\qquad G_A+G_B=C
\]

Đếm theo hành động **có tác dụng**, không đếm theo số callback nhận được hay số thông điệp `water`. Nếu bồn đầy, nạp không tăng \(R\); nếu bồn cạn, tưới không tăng \(C\). Bất biến này bắt lỗi nhân đôi kết quả mà không cần một máy chủ thật.

## 4. Năm đồng hồ không được gộp làm một

### 4.1. Đồng hồ giao diện và đồng hồ quyết định

Giao diện có thể cập nhật đếm ngược nhiều lần trước khi xảy ra một lượt mới. Một dòng chữ đổi từ “còn 5 giây” sang “còn 4 giây” không tự tăng revision của bàn chơi.

Đồng hồ quyết định trả lời “thời hạn này đã hết chưa?”. Nơi có thẩm quyền phải áp dụng một quy tắc ranh giới; client vẽ con số dự kiến để giúp người chơi, không tự là bằng chứng lệnh đã tới kịp.

Trong ví dụ, đồng hồ là số nguyên do test truyền vào và chỉ được tăng. Không có ánh xạ đồng hồ giữa hai máy. Với một ứng dụng Web, API thời gian đơn điệu có ích khi đo khoảng cách giữa hai mốc trong cùng miền thời gian; không có nghĩa gọi `performance.now()` ở hai máy rồi trừ trực tiếp sẽ cho độ trễ một chiều. High Resolution Time là tài liệu W3C về nguồn thời gian; bản được dẫn cuối bài là tài liệu đang trong quá trình phát triển, không phải lời bảo đảm đồng bộ các máy.

### 4.2. Nhịp mô phỏng

Nhịp mô phỏng quy định số lần thế giới thực sự tiến. Với bước cố định:

\[
\Delta t_s=\frac{1}{f_s}
\]

Tại 10 Hz, \(\Delta t_s=0{,}1\) giây. Tại 20 Hz, bước là 50 ms. Tăng nhịp có thể giảm phần chờ ranh giới nhưng tăng lượng công việc. Nếu mỗi tick không hoàn thành kịp, đặt một con số Hz cao hơn không làm hệ thống tự nhanh hơn.

Không dùng số frame trên client làm số lượt của máy chủ. Tài liệu Godot phân biệt xử lý theo frame và xử lý vật lý có nhịp; sự khác nhau đó là lời nhắc về ranh giới vòng lặp, không phải cam kết hai máy chạy cùng kết quả vật lý.

### 4.3. Nhịp đầu vào và nhịp gửi

Client có thể lấy mẫu thiết bị 60 lần mỗi giây nhưng gộp dữ liệu để gửi 20 lần. Cũng có thể gửi ngay một lệnh rời rạc của lượt. Hai kiểu dữ liệu không thể luôn bị nén theo cùng quy tắc.

- Mẫu “hướng hiện tại” có thể được mẫu mới thay thế nếu hợp đồng cho phép.
- Lệnh “xác nhận đổi 1 hạt giống” thường không được mất chỉ vì sau đó có một lệnh khác.
- “Bắt đầu giữ” và “thả ra” là các cạnh; nếu chỉ gửi một cạnh rồi làm mất cạnh còn lại, hành động có thể mắc kẹt.
- Mô hình trong bài tránh vấn đề giữ liên tục bằng cách cho mỗi ý định chỉ sống một tick. Đây là quy tắc của ví dụ, không giải quyết hết nhập liệu sản phẩm.

### 4.4. Nhịp snapshot và nhịp vẽ

Máy chủ có thể mô phỏng 20 Hz nhưng phát snapshot 10 Hz. Client có thể vẽ 60 FPS. Một snapshot có thể chứa kết quả của nhiều tick, và nhiều frame có thể vẽ giữa hai snapshot.

Dữ liệu để dựng chuyển động mượt không phải luôn là dữ liệu để chốt luật. Nếu nội suy giữa hai vị trí đã xác nhận, phải biết mình đang vẽ một thời điểm biểu diễn có độ trễ so với mô phỏng. Nếu dự đoán, phải biết phần nào chỉ là dự đoán. Không dùng vị trí đã nội suy trên màn hình để tự tính một giao dịch tài nguyên có thẩm quyền.

Tài liệu Unity về tick và update rate mô tả hai tần số này riêng. Trong sản phẩm của mình, hãy đặt tên rõ như `simulationHz`, `snapshotHz`, `inputSendHz`, `renderFPS`, thay vì một biến `networkSpeed` không có đơn vị.

### 4.5. Đồng hồ lịch và lưu tiếp tục

Một game theo lượt cho phép trả lời ngày mai còn cần thời gian lịch, lịch hết hạn khi tiến trình không chạy, lưu bền và cách mở lại phiên. Một giá trị thời gian đơn điệu trong RAM của tiến trình cũ không tự tiếp tục đúng sau khi máy khởi động lại.

Ví dụ hiện tại không giải quyết bài toán này. `nowMs` bắt đầu lại từ 0 cho mỗi instance; epoch phân biệt instance, không lưu tiến trình. Nếu cần game không đồng thời qua nhiều ngày, đó là một hợp đồng lưu và thực thi khác phải được triển khai, không phải đổi hạn lượt thành một số lớn.

## 5. Thứ tự hợp lệ, quyền hành động và bằng chứng thực thi

### 5.1. Một thông điệp không tự có quyền

Trong chương trình, `receive(actor, message)` nhận `actor` như một đầu vào đã được adapter đáng tin cậy ánh xạ. Payload chỉ chứa epoch, sequence, lượt hoặc tick, và thao tác.

Không có xác thực thật trong ví dụ. Gửi `actor:"A"` từ một máy lạ không trở thành A chỉ vì chuỗi đó giống. Khi tích hợp, adapter phải lấy danh tính từ phiên/kết nối đã được xác minh và chỉ chuyển hành động trong phạm vi cho phép. Kiểm tra hình dạng dữ liệu và kiểm tra quyền là hai lớp khác nhau.

Một trường epoch giúp nhận biết thông điệp của instance cũ. Nó không phải mật khẩu, không chứng minh người gửi là ai và không thay thế bảo vệ phiên.

### 5.2. Mã lượt và mã tick

Mã lượt trả lời “hành động này được đưa ra trên cơ hội quyết định nào?”. A đang xem lượt 0 không được làm thay đổi lượt 2 bằng cách gửi lại cùng một quyết định mà không xác nhận lại bối cảnh.

Mã tick trả lời “mẫu đầu vào này định tác động vào bước nào?”. Trong bản nghiêm ngặt, input cho tick 1 tới khi tick 1 đã chốt bị từ chối. Nó không được tự chuyển thành input tick 2 vì điều đó có thể biến ý định cũ thành một hành động mới không còn phù hợp.

Sản phẩm có thể cho phép ánh xạ khác; phải công bố rõ và test. Chỉ bỏ trường tick khỏi payload không xóa vấn đề lệnh tới muộn, mà làm vấn đề khó quan sát hơn.

### 5.3. Sequence không phải revision

- `seq`: thứ tự ý định theo từng người trong một epoch.
- `revision`: phiên bản trạng thái đã chốt.
- `turn` hoặc `tick`: vị trí trong luật thời gian.
- `epoch`: đời instance của trận.

Một gói có sequence mới không nhất thiết tạo revision mới ngay. Ở thời gian thực, nó có thể chỉ thay đầu vào chờ. Ngược lại, một timeout hoặc tick thiếu input vẫn có thể tăng revision mà không có sequence mới.

Không so sánh sequence của A với sequence của B để xác định ai được nước trước. Chúng là hai dãy riêng, không phải một đồng hồ chung.

### 5.4. Năm nhãn trạng thái cho cùng một cú bấm

| Nhãn | Bằng chứng đủ để dùng nhãn | Chưa chứng minh |
|---|---|---|
| Đã bấm | Client nhận được thao tác thiết bị | Đã gửi hoặc đã tới trọng tài |
| Đã gửi | Adapter nhận việc gửi theo API | Đã tới, đã hợp lệ hoặc đã ghi bền |
| Đã xếp hàng | Trọng tài chấp nhận mẫu cho một tick tương lai | Mẫu đó không bị thay hoặc có tác dụng |
| Đã thực thi | Tick/lượt đã xử lý ý định | Cây tăng; có thể bồn cạn |
| Đã xác nhận kết quả | Snapshot/sự kiện xác nhận có phiên bản và lý do | Đã lưu bền hay đã được con người nhìn thấy |

UI nên hiển thị một kết quả có lý do. “Không tưới: bồn cạn ở tick 3” hữu ích hơn “lỗi kết nối” khi đường nhận lệnh hoàn toàn hoạt động đúng.

## 6. Nhánh theo lượt: chờ được, nhưng không chờ mơ hồ

### 6.1. Chốt lượt như một giao dịch nhỏ

Một xử lý theo lượt trong ví dụ đi qua các câu hỏi:

1. Payload có đúng hình dạng và miền số không?
2. Epoch có đúng trận hiện tại không?
3. Đây có phải lần gửi lại đã biết hoặc một sequence cũ không?
4. Ván đã kết thúc chưa?
5. Mã lượt còn đúng không?
6. Chủ thể có đang tới lượt không?
7. Chạy luật tài nguyên, tăng lượt, đặt thời hạn mới và trả kết quả.

Thứ tự kiểm tra lần gửi lại trước kiểm tra mã lượt có chủ ý: một lệnh đã chốt ở lượt 0 được thử lại khi màn hình đang ở lượt 1 vẫn có thể nhận `DUPLICATE` thay vì bị hiểu là hành động mới.

Chương trình chỉ lưu receipt gần nhất của mỗi người. Nó không hứa tìm lại mọi receipt trong suốt lịch sử, và `DUPLICATE` chỉ là nhận diện lần gửi gần nhất trong bộ nhớ. Một sequence cũ hơn trả `OLD_SEQ`, không trả lại toàn bộ kết quả gốc.

### 6.2. Hết hạn là hành vi của luật

Giả sử A chốt lúc 1.999 ms. Lượt B bắt đầu khi đó, nên hạn B là 3.999 ms. Nếu trọng tài tiến tới đúng 3.999 ms trước khi nhận lệnh B, nó tự chốt `wait` cho B. Một thông điệp còn ghi lượt 1 sau đó là sai bối cảnh.

Không cộng một khoảng thời gian tùy ý từ đồng hồ client để “bù cho người chơi” trong ví dụ. Muốn hỗ trợ độ trễ, cần chính sách được định nghĩa, được phân tích về công bằng và có bằng chứng đo phù hợp. Một con số RTT đơn lẻ không cho biết chính xác lúc người chơi thấy thông tin hoặc lúc gói rời thiết bị.

Với game suy nghĩ dài, timeout có thể chọn bỏ lượt, dùng hành động mặc định, chuyển sang trạng thái tạm hoãn hoặc kết thúc trận. Không dùng `wait` làm mặc định cho mọi thể loại. Giá trị mặc định phải hợp luật, không phát sinh tài nguyên ngoài ý muốn và phải có giải thích.

### 6.3. Tại sao retry cần danh tính hành động

Nếu client không thấy phản hồi, có ít nhất ba khả năng: lệnh chưa tới; lệnh tới nhưng chưa xử lý; lệnh đã xử lý nhưng phản hồi chưa tới. Gửi một hành động mới mà không liên hệ tới hành động cũ có thể tạo hai lần tác động.

Bản này cho lần retry giữ nguyên epoch, sequence, lượt và thao tác. Cùng sequence nhưng đổi thao tác là `SEQ_CONFLICT`. Khi muốn quyết định mới sau khi xem trạng thái hiện tại, client phải dùng bối cảnh và sequence mới phù hợp.

Đây không phải bảo đảm truyền “đúng một lần” qua mạng. Nó là một phần hợp đồng ngăn lặp tác dụng trong bộ nhớ của một instance cụ thể; khởi động lại, lưu bền, nhiều tiến trình và hết hạn lịch sử chưa được triển khai.

## 7. Nhánh thời gian thực: bước vẫn trôi khi input chưa tới

### 7.1. Ranh giới nửa mở

Tick 1 chốt ở 100 ms. Mọi input của tick 1 phải tới trước đó:

\[
0\le t_{\text{nhận}}<100
\]

Nếu `receive(...,100)` được gọi, hàm tiến đồng hồ chốt tick 1 trước rồi mới xét thông điệp. Vì vậy cùng payload có thể được xếp hàng ở 99 ms nhưng bị `WRONG_TICK` ở 100 ms.

Đây là khác biệt về luật phân bổ bước, không phải một lỗi ngẫu nhiên để thêm `<=` cho qua. Đổi quy tắc ranh giới thì phải đổi cả nơi lấy thời gian, thứ tự giải quyết và ca kiểm thử.

`receivedAtMs` trong chương trình do harness hoặc adapter có thẩm quyền cung cấp. Nó không nằm trong payload. Không lấy con số client tự gửi rồi coi là thời điểm server nhận.

### 7.2. Mẫu đầy đủ sống một tick

Bản thời gian thực dùng một ô chờ cho mỗi người. Trong cùng cửa sổ:

- A gửi seq 1, `water`: nhận `QUEUED`.
- A gửi seq 2, `refill`: nhận `REPLACED`.
- Seq 1 tới lại: `OLD_SEQ`.
- Đến tick, chỉ `refill` được giải quyết.

`applied.A=2` cho biết mẫu nào đã được đưa vào giải quyết, không hứa kết quả có tác dụng. Khi hết tick, ô chờ bị xóa. Không có “giữ tưới” qua nhiều tick.

Chính sách này hợp với mục tiêu so sánh trong bài, nhưng nếu ý định là giao dịch không thể bỏ như mua một vật phẩm bằng tài nguyên, cơ chế thay mẫu có thể không phù hợp. Phải phân loại dữ liệu trước khi chọn hàng đợi. Không nhét mọi loại RPC vào cùng “lấy mới nhất”.

### 7.3. Tranh tài nguyên không được phụ thuộc callback

Khi bồn còn 1 nước và cả hai đều tưới trong tick lẻ, A có tác dụng trước, B nhận lý do bồn cạn. Trong tick chẵn, B được ưu tiên trước.

Luân phiên không chứng minh công bằng cảm nhận, cân bằng về mọi chiến lược hoặc không có lợi thế thời gian. Nó chỉ là một quy tắc rõ ràng, quyết định được và có thể kiểm tra bằng cách đảo thứ tự callback nhận A/B. Một thiết kế khác có thể chia tài nguyên, từ chối cả hai hoặc dùng một quy tắc đặt chỗ có thông báo. Không được tự nhận mọi lựa chọn cho cùng trải nghiệm.

Nếu A chọn nạp và B chọn tưới, thứ tự còn ảnh hưởng việc nước mới có được dùng trong cùng tick hay không. Quy tắc trong bài cho phép hành động trước thay đổi trạng thái mà hành động sau nhìn thấy. Đây là **giải quyết theo thứ tự trong một bước**, không phải kết quả đồng thời toán học. Sơ đồ tick chung không xóa sự tuần tự bên trong.

### 7.4. Không có input và mất kết nối là hai câu hỏi khác nhau

Thiếu input một tick dùng `wait`; không tự kết luận người chơi đã rời trận. Ngắt kết nối tạm thời, chủ động rời, treo client và mạng tới muộn cần vòng đời riêng.

Bản sáu tick vẫn chốt đủ sáu bước. Nó không có vote pause, thay người, AI thế chỗ hay hỗ trợ nối lại. Nếu sản phẩm cần một trong số đó, phải xác định dữ liệu nào giữ lại, đầu vào cũ bị vô hiệu hóa thế nào và nhãn UI nào phản ánh đúng tình trạng.

## 8. Độ trễ là một ngân sách, không phải nhãn thể loại

### 8.1. Một phép tính có đơn vị

Giả sử một bản thiết kế khác có các thành phần sau, đều là giả định lý tưởng cho một lần phản hồi:

- Chờ lấy mẫu đầu vào: từ 0 đến 8 ms.
- Truyền một chiều lên trọng tài: 35 ms.
- Chờ ranh giới mô phỏng 20 Hz: từ 0 đến 50 ms.
- Xử lý tick: 3 ms.
- Truyền một chiều về client: 40 ms.
- Chờ frame vẽ 60 FPS: từ 0 đến khoảng 16,7 ms.

Nếu dữ liệu kết quả được phát ngay sau tick, bỏ qua các hàng đợi và bộ đệm khác, tổng nằm trong khoảng:

\[
T_{\min}=0+35+0+3+40+0=78\text{ ms}
\]

\[
T_{\max}\approx8+35+50+3+40+16{,}7=152{,}7\text{ ms}
\]

Các cận chờ theo pha là cận bảo thủ; tại ranh giới nửa mở có thể dùng dấu nhỏ hơn cho phần pha. Không cần giả vờ cận trên là một phép đo chính xác tới phần mười ms.

Nếu chỉ phát snapshot mỗi 100 ms, có thêm phần chờ phát tối đa gần 100 ms trong giả định đó. Không được gọi nhịp mô phỏng 20 Hz là bằng chứng mọi thay đổi sẽ xuất hiện sau 50 ms.

Đây là phép cộng các khoảng có điều kiện, **không** phải cộng các percentile đo riêng để suy ra percentile toàn tuyến. Trong dữ liệu thật, đo dấu mốc, hàng đợi và tương quan; không suy độ trễ một chiều bằng một nửa RTT nếu chưa có giả định phù hợp.

### 8.2. Ảnh hưởng tới lựa chọn theo lượt

Với lượt đủ dài, phần truyền có thể nhỏ so với thời gian suy nghĩ. Tuy vậy, người chơi vẫn cần biết lệnh của mình có đang chờ hay đã chốt. Gần hạn chót, vài chục ms có thể thay đổi kết quả, và mất phản hồi vẫn gây lo lắng hoặc gửi lại.

Một thiết kế chấp nhận phản hồi chậm hơn có thể giảm yêu cầu mô phỏng liên tục. Nó không tự miễn nhu cầu xác nhận, xử lý lặp, bảo toàn phiên hoặc giao diện tải lại đúng.

### 8.3. Ảnh hưởng tới lựa chọn thời gian thực

Nhịp phản ứng ngắn làm phần chờ dễ lộ. Có thể giảm chi phí cập nhật, điều chỉnh buffer, thay cách biểu diễn hoặc thay cơ chế chơi để giảm nhạy cảm. Không mặc định tăng tick vô hạn hoặc tự viết lại transport.

Ở mức nhập môn, kết quả tốt là một bảng ngân sách và một quyết định có lý do: “trò chơi này dùng nhịp quyết định như thế nào; phần chờ nào có thể chấp nhận; UI cần thể hiện điều gì; phương pháp đo nào sẽ xác minh”. Chưa cần xây mọi kỹ thuật mạng nâng cao.

## 9. Ví dụ hoàn chỉnh: hai trọng tài trong bộ nhớ

**Đầu vào và sản phẩm cần nghiệm thu.** Dùng cùng hai robot A/B, bồn mặc định 3/4 nước, cây ban đầu 0/3 và ba ý định đã nêu ở mục 3. Sản phẩm là một chương trình Node.js tự chứa: hai factory có thẩm quyền, lịch nhận có kiểm soát, assertion và JSON kết quả đầy đủ ở mục 9.2; không có bước cài dịch vụ hay thông điệp mạng thật. Đạt khi bản theo lượt chưa tiến trước điều kiện chốt, bản thời gian thực vẫn tiến khi thiếu input, retry không nhân tác dụng, mẫu mới thay đúng ô chờ và mọi vết giữ bất biến tài nguyên.

**Bốn quyết định thiết kế để đối chiếu khi chạy:**

1. Dùng chung hàm luật tài nguyên để khác biệt quan sát được đến từ lịch chốt, thay vì thay đồng thời cả cơ chế tưới.
2. Để trọng tài/harness cấp thời gian nhận và chốt biên trước khi xét payload đúng biên, nhờ vậy ca 99/100 ms có kết quả tái lập và dễ giải thích.
3. Phân biệt lệnh theo lượt xử lý ngay với mẫu đầy đủ trong một ô chờ có thể thay; `QUEUED` vì thế không bị diễn giải nhầm thành đã tưới.
4. Dùng thứ tự giải quyết tài nguyên công bố trước và snapshot chỉ đọc để callback hoặc renderer không âm thầm thành nơi quyết định luật. Mục 10 phân tích riêng chi phí và giới hạn của từng lựa chọn.

**Nhánh biên bắt buộc:** lệnh sai epoch không áp sang trận mới; lệnh realtime nhắm tick đã chốt bị từ chối; cùng sequence đổi nội dung nhận `SEQ_CONFLICT`; bồn cạn tạo lý do không có tác dụng chứ không tự gọi là lỗi kết nối. Các nhánh này nằm ngay trong chương trình và bộ bài tập, không phải lời hứa về xác thực hay khôi phục qua restart.

### 9.1. Chuẩn bị và đầu ra mong đợi

Dùng một bản Node.js hỗ trợ các cấu trúc JavaScript trong ví dụ. Không cài package ngoài; chương trình chỉ sử dụng `node:assert/strict`. Lưu khối dưới thành một tệp thực hành do bạn tạo, chẳng hạn `greenhouse-timing.cjs`, rồi chạy `node greenhouse-timing.cjs`.

Chương trình chỉ dùng đồng hồ số nguyên và lời gọi hàm để mô phỏng giao thông điệp. Việc gọi `advanceTo(100)` không chờ 100 ms ngoài đời. Nó cho trọng tài giả lập tiến tới mốc 100 trong miền thời gian của ca test. Không lấy tốc độ chạy test làm độ trễ mạng hoặc hiệu năng máy chủ.

Một snapshot được sao chép và đóng băng để người đọc không sửa nhầm trạng thái nội bộ. Một phản hồi có mã không tự mang trạng thái đầy đủ: hãy đọc snapshot để quan sát kết quả hiện tại. Không có thiết bị thật, phiên xác thực, parser mạng, giao thức gửi lại, lưu bền hay lớp UI.

Sản phẩm đầu ra gồm: bản theo lượt vẫn ở lượt 0 trước hạn; retry không tưới hai lần; input tới trước và đúng ranh giới tick cho kết quả khác; ưu tiên tranh nước không đổi khi đảo callback; cùng lịch input tái lập được trên hai instance.


```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
const eq = (a, b) => { assert.deepEqual(a, b); checks++; };
const ok = x => { assert.ok(x); checks++; };
const IDS = ["A", "B"], OPS = ["water", "refill", "wait"];
const LIMIT = 1000000;
const clone = x => JSON.parse(JSON.stringify(x));
function freeze(x) {
  if (x && typeof x === "object") {
    Object.values(x).forEach(freeze); Object.freeze(x);
  }
  return x;
}
const view = x => freeze(clone(x));
function initial(tank) {
  if (!Number.isInteger(tank) || tank < 0 || tank > 4)
    throw Error("tank must be 0..4");
  return { tank, growth: { A: 0, B: 0 } };
}
function valid(actor, m, key) {
  return IDS.includes(actor) && m !== null &&
    typeof m === "object" && !Array.isArray(m) &&
    Object.getPrototypeOf(m) === Object.prototype &&
    Object.keys(m).sort().join(",") === ["epoch","op","seq",key].sort().join(",") &&
    Number.isSafeInteger(m.epoch) && m.epoch >= 1 &&
    Number.isSafeInteger(m.seq) && m.seq >= 1 && m.seq <= LIMIT &&
    Number.isSafeInteger(m[key]) && m[key] >= 0 && m[key] <= LIMIT &&
    OPS.includes(m.op);
}
function identity(epoch) {
  if (!Number.isSafeInteger(epoch) || epoch < 1) throw Error("bad epoch");
}
function apply(garden, actions, order) {
  const next = clone(garden), outcomes = [];
  for (const actor of order) {
    const op = actions[actor] ?? "wait";
    let reason = "WAIT", tankDelta = 0, growthDelta = 0;
    if (op === "water") {
      if (next.growth[actor] >= 3) reason = "PLANT_FULL";
      else if (next.tank === 0) reason = "TANK_EMPTY";
      else { next.tank--; next.growth[actor]++; tankDelta = -1;
        growthDelta = 1; reason = "WATERED"; }
    } else if (op === "refill") {
      if (next.tank === 4) reason = "TANK_FULL";
      else { next.tank++; tankDelta = 1; reason = "REFILLED"; }
    }
    outcomes.push({actor, op, reason, tankDelta, growthDelta});
  }
  return {garden: next, outcomes};
}
function fingerprint(m, key) { return JSON.stringify([m.epoch,m.seq,m[key],m.op]); }
function replay(receipts, actor, m, key) {
  const r = receipts[actor];
  if (!r) return null;
  if (m.seq < r.seq) return {code:"OLD_SEQ"};
  if (m.seq === r.seq) return {
    code: r.fp === fingerprint(m,key) ? "DUPLICATE" : "SEQ_CONFLICT"
  };
  return null;
}
function clock(now, to) {
  if (!Number.isSafeInteger(to) || to < now || to > 1000000000)
    throw Error("bad monotonic test clock");
}
function turnGame(epoch = 1, tank = 3) {
  identity(epoch);
  let garden=initial(tank), nowMs=0, turn=0, deadlineMs=2000, last=null;
  const receipts={};
  function active() { return IDS[turn % 2]; }
  function commit(actor, op, cause, seq=null) {
    const r=apply(garden,{[actor]:op},[actor]);
    garden=r.garden; last={turn,actor,cause,seq,outcomes:r.outcomes};
    turn++; deadlineMs=turn < 8 ? nowMs + 2000 : null;
  }
  function advanceTo(to) {
    clock(nowMs,to);
    while (turn < 8 && deadlineMs <= to) {
      nowMs=deadlineMs; commit(active(),"wait","TIMEOUT");
    }
    nowMs=to;
    return snapshot();
  }
  function snapshot() {
    return view({mode:"turn",epoch,revision:turn,turn,nowMs,deadlineMs,
      active:turn < 8 ? active() : null, done:turn===8,garden,last});
  }
  function receive(actor,m) {
    if (!valid(actor,m,"turn")) return {code:"BAD_MESSAGE"};
    if (m.epoch !== epoch) return {code:"WRONG_EPOCH"};
    const seen=replay(receipts,actor,m,"turn"); if (seen) return seen;
    if (turn===8) return {code:"FINISHED"};
    if (m.turn !== turn) return {code:"WRONG_TURN"};
    if (actor !== active()) return {code:"NOT_ACTIVE"};
    receipts[actor]={seq:m.seq,fp:fingerprint(m,"turn")};
    commit(actor,m.op,"COMMAND",m.seq);
    return {code:"COMMITTED",revision:turn};
  }
  return Object.freeze({advanceTo,receive,snapshot});
}
function realTimeGame(epoch = 1, tank = 3) {
  identity(epoch);
  let garden=initial(tank), nowMs=0, tick=0, pending={}, last=null;
  const receipts={}, applied={A:0,B:0};
  function snapshot() {
    return view({mode:"realtime",epoch,revision:tick,tick,nowMs,
      nextBoundaryMs:tick < 6 ? (tick+1)*100 : null,done:tick===6,
      garden,applied,pendingCount:Object.keys(pending).length,last});
  }
  function step() {
    const nextTick=tick+1;
    const order=nextTick % 2 === 1 ? ["A","B"] : ["B","A"];
    const actions={};
    for (const actor of IDS) {
      if (pending[actor]) {
        actions[actor]=pending[actor].op; applied[actor]=pending[actor].seq;
      }
    }
    const r=apply(garden,actions,order);
    garden=r.garden; tick=nextTick;
    last={tick,order,inputs:clone(pending),outcomes:r.outcomes};
    pending={};
  }
  function advanceTo(to) {
    clock(nowMs,to);
    while (tick < 6 && (tick+1)*100 <= to) step();
    nowMs=to; return snapshot();
  }
  function receive(actor,m,receivedAtMs) {
    // receivedAtMs belongs to the authority/harness, NOT to the client payload.
    advanceTo(receivedAtMs);
    if (!valid(actor,m,"tick")) return {code:"BAD_MESSAGE"};
    if (m.epoch !== epoch) return {code:"WRONG_EPOCH"};
    const seen=replay(receipts,actor,m,"tick"); if (seen) return seen;
    if (tick===6) return {code:"FINISHED"};
    if (m.tick !== tick+1) return {code:"WRONG_TICK"};
    const replaced=Boolean(pending[actor]);
    receipts[actor]={seq:m.seq,fp:fingerprint(m,"tick")};
    pending[actor]={seq:m.seq,op:m.op};
    return {code:replaced ? "REPLACED" : "QUEUED",applyTick:tick+1};
  }
  return Object.freeze({advanceTo,receive,snapshot});
}
const tm=(turn,seq,op="water",epoch=1)=>({epoch,turn,seq,op});
const rm=(tick,seq,op="water",epoch=1)=>({epoch,tick,seq,op});

// 1. A turn deadline is not a simulation tick.
const t=turnGame();
eq(t.advanceTo(1999).garden,{tank:3,growth:{A:0,B:0}});
eq(t.snapshot().turn,0);
eq(t.receive("B",tm(0,1)).code,"NOT_ACTIVE");
eq(t.receive("A",tm(0,1)),{code:"COMMITTED",revision:1});
eq(t.receive("A",tm(0,1)).code,"DUPLICATE");
eq(t.receive("A",tm(0,1,"refill")).code,"SEQ_CONFLICT");
eq(t.snapshot().deadlineMs,3999);
t.advanceTo(3999); // Boundary first: B loses turn 1 through a WAIT timeout.
eq(t.snapshot().turn,2);
eq(t.snapshot().last.cause,"TIMEOUT");
eq(t.receive("B",tm(1,1)).code,"WRONG_TURN");
eq(t.snapshot().garden,{tank:2,growth:{A:1,B:0}});

// 2. Real-time advances without input and has half-open arrival windows.
const early=realTimeGame(), late=realTimeGame();
eq(early.receive("A",rm(1,1),99).code,"QUEUED");
eq(early.receive("A",rm(1,1),99).code,"DUPLICATE");
eq(early.snapshot().garden.growth.A,0); // queued is not executed
early.advanceTo(100);
eq(early.snapshot().garden.growth.A,1);
early.advanceTo(200);
eq(early.snapshot().garden.growth.A,1); // no carry-forward
eq(late.receive("A",rm(1,1),100).code,"WRONG_TICK");
eq(late.snapshot().tick,1);
eq(late.snapshot().garden.growth.A,0);
const lateFirstTickGrowth=late.snapshot().garden.growth.A;
eq(late.receive("A",rm(2,1),100).code,"QUEUED");
late.advanceTo(200);
eq(late.snapshot().garden.growth.A,1);

// 3. Last accepted complete intent wins within a player's pending slot.
const replaced=realTimeGame();
eq(replaced.receive("A",rm(1,1),20).code,"QUEUED");
eq(replaced.receive("A",rm(1,2,"refill"),30).code,"REPLACED");
eq(replaced.receive("A",rm(1,1),40).code,"OLD_SEQ");
replaced.advanceTo(100);
eq(replaced.snapshot().garden,{tank:4,growth:{A:0,B:0}});
eq(replaced.snapshot().applied.A,2);
eq(replaced.receive("A",rm(1,2,"refill"),110).code,"DUPLICATE");

// 4. Scarcity is resolved by the declared alternating order, not callback order.
const first=realTimeGame(1,1), second=realTimeGame(1,1);
first.receive("B",rm(1,1),10); first.receive("A",rm(1,1),10);
first.advanceTo(100);
eq(first.snapshot().garden.growth,{A:1,B:0});
second.advanceTo(100);
second.receive("A",rm(2,1),110); second.receive("B",rm(2,1),110);
second.advanceTo(200);
eq(second.snapshot().garden.growth,{A:0,B:1});

// 5. Message rejection does not silently authenticate payload identities.
const bad=realTimeGame(2);
eq(bad.receive("A",rm(1,1),0).code,"WRONG_EPOCH");
eq(bad.receive("C",rm(1,1,"water",2),0).code,"BAD_MESSAGE");
eq(bad.receive("A",{...rm(1,1,"water",2),actor:"B"},0).code,"BAD_MESSAGE");
eq(bad.receive("A",rm(1,NaN,"water",2),0).code,"BAD_MESSAGE");
eq(bad.receive("A",rm(1,1,"unknown",2),0).code,"BAD_MESSAGE");
eq(bad.snapshot().pendingCount,0);
const copied=bad.snapshot();
assert.throws(()=>{copied.garden.tank=999;}); checks++;
eq(bad.snapshot().garden.tank,3);
assert.throws(()=>bad.advanceTo(-1)); checks++;
eq(bad.snapshot().tick,0);

// 6. Same schedule, different callback order: 256 six-tick scripts.
for (let seed=0;seed<256;seed++) {
  const a=realTimeGame(1,seed%5), b=realTimeGame(1,seed%5);
  let created=0, consumed=0;
  for (let k=1;k<=6;k++) {
    const opA=OPS[(seed+k)%3],opB=OPS[(Math.floor(seed/3)+k*2)%3];
    const at=(k-1)*100+50;
    a.receive("A",rm(k,k,opA),at); a.receive("B",rm(k,k,opB),at);
    b.receive("B",rm(k,k,opB),at); b.receive("A",rm(k,k,opA),at);
    a.advanceTo(k*100); b.advanceTo(k*100);
    eq(a.snapshot(),b.snapshot());
    const s=a.snapshot();
    for (const o of s.last.outcomes) {
      if (o.reason==="REFILLED") created++;
      if (o.reason==="WATERED") consumed++;
    }
    ok(s.garden.tank>=0 && s.garden.tank<=4);
    ok(IDS.every(p=>s.garden.growth[p]>=0 && s.garden.growth[p]<=3));
    eq(s.garden.tank,seed%5+created-consumed);
    eq(s.garden.growth.A+s.garden.growth.B,consumed);
    eq(s.pendingCount,0);
  }
}
// 7. A large trusted time jump is bounded by the finite round.
const long=turnGame(); long.advanceTo(100000);
eq(long.snapshot().turn,8); eq(long.snapshot().deadlineMs,null);
eq(long.receive("A",tm(8,1)).code,"FINISHED");
const rtLong=realTimeGame();rtLong.advanceTo(100000);
eq(rtLong.snapshot().tick,6);eq(rtLong.snapshot().pendingCount,0);
eq(rtLong.receive("A",rm(7,1),100000).code,"FINISHED");

// 8. Reject old match commands, and show the before/after boundary fixture.
const fresh=turnGame(2);
eq(fresh.receive("A",tm(0,1)).code,"WRONG_EPOCH");
eq(fresh.snapshot().turn,0);
const showcase=realTimeGame(1,1);
showcase.receive("B",rm(1,1),40);
showcase.receive("A",rm(1,1),90);
showcase.advanceTo(100);
console.log(JSON.stringify({
  checks,
  turn:{turn:t.snapshot().turn,garden:t.snapshot().garden,
    nextDeadlineMs:t.snapshot().deadlineMs},
  earlyGrowth:early.snapshot().garden.growth.A,
  lateFirstTickGrowth,
  scarcity:showcase.snapshot().garden,
  scarcityOrder:showcase.snapshot().last.order
},null,2));

```

### 9.2. Kết quả của lịch kiểm thử

Với nguyên khối chương trình trên, đầu ra là:

```json
{
  "checks": 9263,
  "turn": {
    "turn": 2,
    "garden": {
      "tank": 2,
      "growth": {
        "A": 1,
        "B": 0
      }
    },
    "nextDeadlineMs": 5999
  },
  "earlyGrowth": 1,
  "lateFirstTickGrowth": 0,
  "scarcity": {
    "tank": 0,
    "growth": {
      "A": 1,
      "B": 0
    }
  },
  "scarcityOrder": [
    "A",
    "B"
  ]
}
```

`earlyGrowth` được đọc sau khi instance nhận sớm đã tiến qua tick 2; nó vẫn là 1 vì input tick 1 không tự kéo dài sang tick 2. `lateFirstTickGrowth` được chụp ngay sau lần nhận đúng 100 ms, trước khi gửi lại cho tick 2; vì vậy nó là 0. Hai trường này minh họa các mốc đọc khác nhau, không phải hai snapshot đồng thời của một trận.

Số 9.263 đếm số assertion trong chương trình, không phải số người, packet thật, tình huống Internet độc lập hay bằng chứng về khả năng phục vụ đồng thời. Phần lặp 256 script cố ý kiểm tra nhiều chuỗi thao tác có giới hạn, không phủ mọi lịch giao thông điệp có thể có.

### 9.3. Đọc vết theo lượt

Instance `t` tiến tới 1.999 ms trước khi A hành động:

1. Chưa qua hạn đầu tiên nên turn vẫn bằng 0.
2. B gửi lúc chưa tới lượt bị `NOT_ACTIVE`, không tiêu lượt hay sequence đã chấp nhận.
3. A tưới: bồn 3→2, cây A 0→1, turn 0→1.
4. Retry cùng payload của A nhận `DUPLICATE`, không tưới lần nữa.
5. Cùng sequence nhưng đổi sang nạp nhận `SEQ_CONFLICT`.
6. Hạn lượt B là 1.999+2.000=3.999 ms.
7. Tiến tới 3.999 ms tự chốt `wait` của B và mở turn 2.
8. Hạn tiếp theo là 5.999 ms; lệnh còn ghi turn 1 không được áp dụng lên turn 2.

Không có thao tác nạp hoặc tưới tự sinh trong đoạn chờ. Chỉ timeout `wait` làm thay đổi con trỏ lượt.

### 9.4. Đọc vết thời gian thực

Instance `early` nhận `water` cho tick 1 ở 99 ms. Cây vẫn 0 ngay sau `QUEUED`. Đến 100 ms, tick 1 mới chốt cây thành 1. Đến 200 ms, không có input mới nên A chờ.

Instance `late` nhận cùng loại payload ở 100 ms. Nó chốt tick 1 với input thiếu trước, rồi từ chối gói còn ghi tick 1. Gửi một mẫu cho tick 2 có thể được xếp hàng ngay ở mốc đó. Việc tái sử dụng seq 1 trong fixture này hợp lệ vì lần bị `WRONG_TICK` chưa được chấp nhận vào receipt; không suy ra mọi API sản phẩm đều xử lý sequence như vậy.

Instance `showcase` có một nước, B gửi trước A nhưng cả hai đều hợp lệ trước tick 1. Tick lẻ dùng thứ tự A, B, nên A nhận nước. Đảo thứ tự giao callback của hai chủ thể không đổi kết quả. Nếu muốn ưu tiên người đặt chỗ trước, phải viết luật khác và kiểm thử luật đó; đừng để người đọc đoán từ thứ tự gọi hàm.

## 10. Vì sao mô hình được tách thành những phần này?

### 10.1. Giữ nguyên luật tài nguyên, thay bộ điều phối thời gian

Hàm `apply` không biết socket, deadline hay cửa sổ nhận input. Nó nhận trạng thái, tập ý định và thứ tự giải quyết. Hai factory giữ các con trỏ thời gian khác nhau và gọi cùng luật.

Sự tách biệt giúp tìm đúng nguồn khác biệt. Nếu bồn tăng sai, kiểm tra luật tài nguyên. Nếu một hành động áp vào nhầm lượt, kiểm tra bộ điều phối và điều kiện nhận. Nếu màn hình bị cũ, kiểm tra cách đọc snapshot chứ không thay luật để bù lỗi hiển thị.

Không phải mọi game đều có một hàm áp dụng giống hệt cho hai chế độ. Đây là dụng cụ so sánh: giữ càng nhiều biến không đổi càng dễ hiểu tác động của lịch thời gian.

### 10.2. Không để vòng vẽ quyết định gameplay

Mọi lần tiến trạng thái đi qua `advanceTo` và `receive`. Một renderer giả có thể đọc snapshot mười lần mà không thêm nước. Trong game thật, renderer có thể làm hoạt ảnh mượt nhưng không tự gọi tưới vì một frame được vẽ.

Nếu dùng một bộ tích lũy thời gian cho vòng cố định, cần định nghĩa công việc tối đa và chính sách quá tải. Chương trình có vòng hữu hạn 8 lượt hoặc 6 tick nên bước nhảy đồng hồ rất lớn vẫn chỉ xử lý số cơ hội còn lại. Điều đó không chứng minh một server chạy nhiều giờ có ngân sách xử lý an toàn.

### 10.3. Nhận diện lặp có giới hạn và ý nghĩa rõ ràng

Mỗi người chỉ có một receipt gần nhất. Bộ nhớ receipt cố định theo số người. Nếu seq 10 đã được chấp nhận, seq 9 bị cũ ngay cả khi lúc trước seq 9 chưa tới. Điều này phù hợp với mẫu đầy đủ “lấy mới nhất” của bản tick.

Với lệnh theo lượt có ý nghĩa giao dịch, nếu muốn mọi lệnh chưa nhận vẫn phải được phục hồi, cần chính sách lịch sử khác. Không được suy từ một bảng receipt nhỏ thành hệ thống đảm bảo xử lý mọi giao dịch qua khởi động lại. Cũng không nên lưu một Set mã lệnh tăng vô hạn mà không có vòng đời/giới hạn đã phân tích.

### 10.4. Đóng băng snapshot để người quan sát không đổi trạng thái

Các snapshot được sao chép rồi đóng băng đệ quy. Lệnh sửa `snapshot.garden.tank` trong strict mode ném lỗi. Test xác nhận trạng thái nội bộ vẫn giữ nguyên.

Đây là một biện pháp chống sửa nhầm trong mô hình, không phải biên bảo mật giữa client và server. Dữ liệu qua mạng sẽ cần mã hóa/giải mã và kiểm tra theo hợp đồng riêng; `Object.freeze` trên một máy không khóa dữ liệu trên máy khác.

### 10.5. Tách thời gian nhận khỏi dữ liệu người gửi

`receivedAtMs` do harness cung cấp cho bản tick. Trước khi xét lệnh, server tiến tới mốc đó, nên ranh giới đúng 100 ms có kết quả quyết định được.

Trong tích hợp thật, chọn một nơi đóng dấu nhận và một miền clock phù hợp, rồi gắn xử lý vào vòng có thẩm quyền. Không trộn timestamp ứng dụng sau một hàng đợi dài với timestamp thiết bị mà không ghi rõ. Nếu timestamp đo ở hai tầng khác nhau, tên trường phải phản ánh tầng đó.

### 10.6. Các biên cố ý chưa triển khai

| Biên còn thiếu | Ví dụ này thực sự làm | Muốn kết luận thêm cần gì |
|---|---|---|
| Mạng thật | Gọi hàm theo mốc số nguyên | Adapter, serialization, điều kiện mạng được phép và dấu mốc đo |
| Danh tính | A/B là đầu vào đã giả định đáng tin | Ánh xạ phiên có xác minh, phân quyền theo trận |
| Chậm/mất/trùng gói | Chủ động gọi hoặc không gọi một thông điệp | Chính sách kênh, retry, thứ tự và giới hạn phù hợp |
| Nối lại | Tạo epoch khác để từ chối lệnh cũ | Snapshot, quyền tái gia nhập, giữ/chuyển ownership và vòng đời đầy đủ |
| Pause | Không có pause trận trong hai factory | Quyền xin pause, clock nào dừng, deadline nào giữ, cách trung hòa input |
| Đồng thời nhiều luồng | JavaScript chạy tuần tự trong một tiến trình | Cơ chế tuần tự hóa/transaction của backend thực |
| Vật lý | Chỉ số nguyên của cây và bồn | Engine, bước vật lý, kiểm thử tái lập ở môi trường đích |
| Lưu bền | Không có | Ghi bền, ACK đúng nghĩa, khôi phục và chống lặp qua restart |
| Trải nghiệm người chơi | Hành vi luật có thể kiểm tra | Build có UI, kiểm thử nhiệm vụ tự nguyện và điều kiện thiết bị thực |

## 11. Từ mô hình sang engine: chọn hợp đồng trước khi chọn transport

### 11.1. Đường đi tối thiểu của một ý định

Một kiến trúc thử nghiệm có thể chia thành bốn vùng:

```mermaid
flowchart TD
    A["Thiết bị và lựa chọn của người chơi"] --> B["Adapter tạo ý định có bối cảnh"]
    B --> C["Kênh truyền phù hợp với loại dữ liệu"]
    C --> D["Trọng tài lấy danh tính và thời gian nhận"]
    D --> E{"Lượt hoặc tick còn hợp lệ?"}
    E -- "Không" --> F["Từ chối có lý do hoặc trả receipt"]
    E -- "Có" --> G["Giải quyết luật và chốt revision"]
    G --> H["Snapshot hoặc sự kiện xác nhận"]
    H --> I["Client áp phiên bản hiện tại"]
    I --> J["Hiển thị kết quả và trạng thái chờ"]
    F --> J
    J --> A
```

Sơ đồ không yêu cầu mọi luồng đều dùng một kênh truyền hoặc một loại thông điệp. Nó yêu cầu dữ liệu có bối cảnh, có nơi xác nhận và có cách diễn giải kết quả.

### 11.2. Với Godot hoặc Unity

Trong Godot, tách hàm nhận dữ liệu khỏi nơi thực sự áp luật; đặt authority và phạm vi RPC theo thiết kế, không để một hàm nhận ở client tự thay trạng thái được coi là chung. Tài liệu high-level multiplayer giải thích các lớp peer, RPC và quyền gọi; ví dụ bài này không dùng hay xác minh một cấu hình RPC nào.

Trong Unity, dùng các khái niệm tick/update theo đúng phiên bản package đang khóa. Một callback cập nhật hình ảnh không tự là network tick. Tần số đầu vào, mô phỏng, công bố và vẽ nên quan sát được riêng khi bạn đo.

Ở cả hai, kiểm tra callback nối/đứt, đổi cảnh và phát lại khi một snapshot cũ tới sau cảnh mới. Epoch của demo chỉ minh họa một ranh giới, chưa phải thiết kế vòng đời hoàn chỉnh cho engine.

### 11.3. Đừng rút gọn thành TCP chậm, UDP nhanh

Phương tiện truyền không thay định nghĩa luật chơi. Hệ thống cần dữ liệu tin cậy, có thứ tự hay ưu tiên bỏ dữ liệu cũ phải chọn tính chất tương ứng và kiểm tra trên nền tảng đích.

RFC 8085 lưu ý các ứng dụng dùng UDP phải tự xét những vấn đề như mất, trùng, đảo thứ tự và kiểm soát tắc nghẽn khi chúng không được transport cung cấp. Nó cũng khuyến khích dùng giao thức sẵn có đáp ứng yêu cầu khi thích hợp, thay vì mặc định tự xây cơ chế phức tạp. Không diễn giải tài liệu đó thành hướng dẫn gửi vô hạn gói để giảm độ trễ.

Một lệnh chốt lượt có thể cần xác nhận/khôi phục rõ ràng. Một mẫu hướng cũ có thể không còn đáng chờ. Cùng một game có thể có nhiều nhu cầu. Bài này không quyết định transport, cổng mạng, topology triển khai hay cách mở dịch vụ ra Internet.

### 11.4. Client hiển thị một trạng thái trễ phải làm gì?

Với theo lượt, nên cho thấy mã lượt hiện tại, ai đang được hành động, hạn còn lại theo ước lượng và tình trạng lệnh chờ. Nếu đã gửi mà chưa có kết quả, không mở thêm một quyết định không liên quan rồi vô tình dùng cùng mã lệnh.

Với thời gian thực, một hành động phản hồi chậm có thể cần biểu diễn tạm, nhưng phải tránh làm UI như thể tài nguyên đã được xác nhận. Khi snapshot mới hơn tới, áp theo phiên bản phù hợp. Một thông báo “đã xếp hàng tick 4” không phải một điểm thưởng.

Đặc biệt, người xem lại một snapshot sau khi mở HUD không được cộng hiệu ứng tài nguyên lần nữa. Snapshot biểu diễn giá trị tuyệt đối hiện tại. Sự kiện có thể dùng để thông báo một thay đổi một lần; nó cần danh tính/phạm vi và chính sách lặp riêng.

## 12. Thiết kế một bộ kiểm thử thời gian có thể giải thích

### 12.1. Bắt đầu bằng lịch nhận, không bằng một nhãn “lag”

Ghi ít nhất các dữ kiện sau cho mỗi ca:

- Epoch và trạng thái ban đầu.
- Chủ thể có thẩm quyền tương ứng với lời gọi nhận.
- Payload nguyên nghĩa: sequence, lượt/tick và thao tác.
- Thời điểm trọng tài nhận trong miền clock đã định.
- Mốc chốt tick hoặc deadline.
- Kết quả nhận, kết quả giải quyết và snapshot cuối.
- Điều gì được coi là so sánh bằng nhau: bỏ hay giữ timestamp quan sát, có so cả lý do không.
- Giới hạn mẫu, số bước và điều kiện kết thúc.

Một lỗi “đôi khi tưới hai lần” khó chẩn đoán. Một lịch “seq 7 gửi lại sau khi turn đã tăng nhưng epoch giữ nguyên” là một ca tái hiện.

### 12.2. Ma trận nhỏ nhưng có phản chứng

| Ca | Đầu vào kiểm soát | Kết quả cần nhìn thấy |
|---|---|---|
| Theo lượt chưa hết hạn | Không lệnh, tiến tới 1.999 ms | Turn 0, tài nguyên giữ nguyên |
| Đúng deadline | Tiến tới 2.000 ms từ đầu | Turn 1, timeout wait của A |
| Không tới lượt | B gửi cho turn 0 | Không đổi lượt vì lệnh đó, mã NOT_ACTIVE |
| Retry gần nhất | Gửi lại payload đã chốt | Không thêm một tác dụng |
| Cùng seq khác thao tác | Đổi water thành refill | SEQ_CONFLICT, không sửa nghĩa lệnh cũ |
| Tick thiếu input | Không gửi, tiến tới 100 ms | Tick 1 vẫn chốt với wait |
| Trước ranh giới | Input tick 1 nhận ở 99 ms | Xếp cho tick 1 |
| Đúng ranh giới | Input tick 1 nhận ở 100 ms | Tick 1 đã chốt, không áp ngược |
| Mẫu mới thay cũ | Hai seq của A trong một cửa sổ | Chỉ mẫu mới nhất được giải quyết |
| Tranh một nước | A/B cùng tưới, đảo callback | Kết quả theo ưu tiên đã định |
| Epoch cũ | Dùng payload trận 1 cho instance 2 | Không đổi trận mới |
| Bước nhảy thời gian | Tiến tới 100.000 ms | Không vượt số lượt/tick tối đa |
| Sửa snapshot | Gán nước qua snapshot đóng băng | Bị chặn, nội bộ không đổi |
| Sai hình dạng | Thiếu/thừa trường hoặc NaN | Không tạo ý định chờ hợp lệ |

Với bản realtime, một lần `receive` ở thời gian muộn có thể làm tick hợp lệ tự tiến **trước khi payload bị từ chối**. Vì vậy không viết test sai rằng “thông điệp lỗi thì toàn bộ snapshot phải y hệt trước” nếu snapshot còn chứa thời gian và tick. Điều phải giữ là payload lỗi không tạo tác dụng hoặc chiếm ô input trái hợp đồng; thời gian vẫn có thể làm thế giới tiến.

### 12.3. Hai phép so sánh cần tách

**Tái lập:** cùng trạng thái và cùng lịch giao thông điệp đủ nghĩa phải cho cùng kết quả trong phạm vi mô hình. Test 256 script chứng minh các trường hợp đã xét, không chứng minh mọi máy vật lý sẽ tái lập.

**Độc lập callback:** thay thứ tự callback giữa A và B trong cùng cửa sổ không đổi kết quả vì luật dùng thứ tự giải quyết riêng. Điều này không có nghĩa thay thời điểm từ 99 thành 100 ms vẫn phải cho cùng kết quả; thay thời điểm có thể đổi cửa sổ hợp lệ.

Một input đổi thứ tự với input khác của cùng chủ thể cũng cần hợp đồng. Mô hình lấy seq lớn hơn làm mẫu mới nhất, nên seq 2 tới trước seq 1 không bị seq 1 ghi đè. Với giao dịch cần giữ đủ thứ tự, quy tắc phải khác.

### 12.4. Từ test số học sang test sản phẩm

Sau khi mô hình qua test, một build thật còn cần ít nhất:

1. Gắn dấu mốc đầu vào/nhận/chốt/phát/hiển thị bằng công cụ thích hợp.
2. Xác nhận timestamp có cùng miền hoặc có cách ánh xạ đã phân tích.
3. Đo kích thước dữ liệu, hàng đợi và thời gian xử lý trong bối cảnh mục tiêu.
4. Kiểm tra thiết bị chậm, mất focus, đổi cảnh và gián đoạn kết nối theo điều kiện được phép.
5. Cho người chơi thực hiện một nhiệm vụ rõ ràng với quyền dừng, không cố ý gây khó chịu.
6. Phân biệt lỗi luật, lỗi biểu diễn, lỗi dữ liệu đầu vào và sự thiếu bằng chứng.
7. Không thu dữ liệu cá nhân không cần cho câu hỏi đánh giá.

Chưa thực hiện các bước đó trong bài. Không được dùng một log unit test để quảng cáo “mạng mượt”, “công bằng tuyệt đối” hoặc “hỗ trợ mọi thiết bị”.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể kiểm tra | Cách sửa theo hợp đồng |
|---|---|---|
| Ván theo lượt tự tưới trong lúc người chơi suy nghĩ | Hàm gameplay được gọi từ vòng vẽ | Chuyển tác dụng vào commit lượt; renderer chỉ đọc |
| Hai người cùng gửi nên tác giả gọi game là realtime | Nhầm thời điểm nhập với thời điểm chốt | Viết rõ pha chuẩn bị/chốt; kiểm tra thế giới có tự tiến không |
| Input cũ tưới ở bước mới | Không mang bối cảnh hoặc tự dời tick | Quy định target step và nhánh từ chối/ánh xạ, test biên |
| Nút báo thành công nhưng cây không tăng | UI hiểu QUEUED là thực thi | Giữ nhãn chờ, đọc outcome/snapshot sau chốt |
| Gửi lại làm tiêu nước lần nữa | Retry tạo mã mới hoặc không nhận diện lặp | Giữ danh tính retry; phân biệt quyết định mới |
| Cùng sequence nhưng nội dung bị đổi | Không kiểm tra fingerprint | Từ chối xung đột, không sửa nghĩa receipt |
| Người gửi callback trước luôn thắng nước | Thứ tự xử lý dựa vào callback | Dùng quy tắc giải quyết đã công bố và test đảo thứ tự |
| Cây tưới mãi sau khi thiếu một thông điệp | Input giữ không có hạn sống | Chọn hạn sống/neutralization cụ thể; demo chỉ sống một tick |
| Đúng 100 ms lúc qua lúc không | Hai nơi dùng quy tắc ranh giới khác nhau | Một miền thời gian, một thứ tự chốt, một ca exact-boundary |
| Client đặt epoch A nên được sửa cây A | Nhầm metadata với quyền | Adapter lấy chủ thể từ phiên xác minh; không tin payload identity |
| Tăng Hz nhưng UI vẫn chậm | Bỏ qua nhịp snapshot hoặc hàng đợi vẽ | Đo từng tầng có đơn vị trước khi đổi nhịp |
| Retry sau restart nhận kết quả sai | Receipt chỉ tồn tại trong RAM | Thiết kế lưu/kết quả/epoch qua restart; không hứa khi chưa có |
| Một payload sai làm test cho rằng game phải dừng | Test nhầm payload rejection với dừng clock | So tác dụng của lệnh riêng với tiến thời gian hợp lệ |
| Mỗi lần poll snapshot lại tăng điểm | Dùng snapshot như sự kiện cộng dồn | Project giá trị tuyệt đối, thông báo thay đổi đi kênh riêng |
| Log test nhanh được gọi là ping thấp | Không chạy một đường mạng nào | Gắn đúng nhãn mô phỏng và đo adapter thực khi cần |
| Chặn game chờ một người vô hạn | Không có thời hạn hoặc vòng đời tạm hoãn | Chọn timeout/đóng băng/kết thúc có giải thích và kiểm thử |

Không sửa bằng cách bỏ mọi kiểm tra sequence hoặc chấp nhận tất cả tick cũ. Một bản sửa phải giữ được câu trả lời “hành động nào đã có tác dụng, vào lúc nào, thuộc trận nào và vì sao”.

## Bài thực hành

Mỗi bài dưới đây bắt đầu bằng instance mới trừ khi đề nói khác. Không cộng kết quả của bài trước vào bài sau. Có thể dùng các factory và hàm tạo payload trong chương trình; mọi thời gian tính bằng ms trong clock mô hình.

### Bài 1 — Phân loại bốn thiết kế

Phân loại và giải thích mỗi trường hợp bằng một câu nêu điều kiện tiến gameplay:

1. A và B chọn kế hoạch trong 30 giây, hết pha mới giải quyết một lượt; cảnh vật trang trí vẫn chuyển động.
2. Máy chủ chạy tick đều kể cả khi không có input; chỉ phát snapshot mỗi 500 ms.
3. Một người chốt nước đi, người còn lại có thể phản hồi ngày mai; ván được lưu sau mỗi hành động.
4. Hai người đều online; server kiểm tra hộp thư 20 Hz nhưng bàn chỉ đổi sau quyết định đúng lượt hoặc timeout.

Nêu thêm một trục chưa đủ dữ kiện để kết luận ở từng trường hợp. Đầu ra là bảng bốn dòng, không dùng TCP/UDP làm lý do phân loại.

### Bài 2 — Tính chính xác hai thời hạn

Tạo `turnGame()`. Tiến tới 1.499 ms; A gửi `tm(0,1,"water")`. Sau đó:

- Đọc turn và hạn mới.
- Tiến tới 3.498 ms.
- Tiến tới 3.499 ms.
- B gửi `tm(1,1,"water")`.
- A gửi `tm(2,2,"refill")` ngay tại mốc hiện tại.

Ghi mã phản hồi cho ba lệnh, active/turn/deadline cuối, và trạng thái bồn/cây. Nêu vì sao lệnh B bị từ chối không khiến đồng hồ hoặc turn quay lại.

### Bài 3 — Xếp hàng không đồng nghĩa tưới

Tạo `realTimeGame()` với bồn mặc định 3:

1. Ở 99 ms, A gửi `rm(1,1,"water")`.
2. Vẫn 99 ms, A gửi `rm(1,2,"refill")`.
3. Vẫn 99 ms, gửi lại lệnh đầu của A.
4. Ở 100 ms, B gửi `rm(1,1,"water")`.
5. Vẫn 100 ms, B gửi `rm(2,1,"water")`.
6. Tiến tới 200 ms.

Lập bảng các mã phản hồi; ghi bồn/cây sau tick 1 và tick 2, `applied` cuối và số ô chờ. Giải thích tại sao lần gửi thứ tư không làm mất quyền dùng seq 1 trong lần thứ năm của mô hình.

### Bài 4 — Một đơn vị nước và một lần gửi lại

Tạo `realTimeGame(1,1)`. Không gửi tick 1, tiến tới 100 ms. Ở 110 ms, giao hai input tưới cho tick 2, cùng seq 1 theo từng chủ thể, thử hai thứ tự A–B và B–A trên hai instance riêng. Tiến tới 200 ms.

Sau đó trên một instance, tại 200 ms:

- B gửi lại đúng payload đã dùng.
- B gửi cùng seq/tick nhưng đổi thành `refill`.

Ghi snapshot tài nguyên và hai mã phản hồi. Nêu assertion bảo vệ “không tưới thêm lần hai”, và vì sao không thể kết luận quy tắc ưu tiên này công bằng cho mọi người chơi.

### Bài 5 — Ngân sách phản hồi có điều kiện

Dùng đúng các giả định của mục 8: lấy mẫu 0–8, đi lên 35, chờ tick 20 Hz 0–50, tính 3, đi về 40, chờ vẽ 0–16,7 ms. Không có hàng đợi khác.

1. Tính khoảng tổng khi phát kết quả ngay sau tick.
2. Nếu thêm chờ snapshot 0–100 ms, cận trên bảo thủ mới là bao nhiêu?
3. Nếu chỉ đổi mô phỏng từ 20 lên 40 Hz, vẫn phát ngay, mọi thành phần khác giữ nguyên, cận trên giảm bao nhiêu?
4. Có thể gọi các số này là p95 đo thực hoặc thời gian cảm nhận của người chơi không? Nêu một dấu mốc cần đo thêm.

### Bài 6 — Chọn chế độ và viết một điều kiện từ chối

Thiết kế hai biến thể, không cần dựng mạng thật:

- **Vườn thư tay**: mỗi người có một quyết định đầy đủ; muốn suy nghĩ lâu và tiếp tục ngày mai; tài nguyên không tự biến đổi trong lúc chờ.
- **Ca tưới chung**: vòng có thời lượng cố định; mỗi khoảng ngắn đều chốt tiến độ dù không có input; cả hai gửi ý định trong cùng khoảng.

Với mỗi biến thể, cung cấp đủ bốn mục: chế độ tiến gameplay, dữ liệu tối thiểu của ý định, chính sách input thiếu/hết hạn, và điều gì cần triển khai thêm ngoài demo. Viết một assertion hoặc pseudocode điều kiện ngăn áp hành động của bối cảnh cũ. Không tuyên bố `turnGame` đã lưu được qua ngày mai.

<details>
<summary>Đáp án và cách giải thích sáu bài</summary>

**Bài 1**

| Trường hợp | Phân loại theo luật đã cho | Còn thiếu để kết luận |
|---|---|---|
| 1 | Theo lượt lập kế hoạch đồng thời: chờ pha chốt mới giải quyết bàn | Ai có thẩm quyền và cách giải quyết xung đột |
| 2 | Thời gian thực: tick tiến không phụ thuộc input mới | Nhịp vẽ, độ trễ thực, topology và chính sách input cũ |
| 3 | Theo lượt không đồng thời theo mô tả: chốt từng quyết định và lưu tiếp tục | Cách xác nhận ghi bền, deadline và quyền nối lại |
| 4 | Theo lượt có vòng kiểm tra thường xuyên: nhịp poll không phải nhịp thay đổi bàn | Cụ thể timeout mặc định, cách truyền và khôi phục |

Hoạt ảnh trang trí, nhịp snapshot hoặc việc cùng online không thay điều kiện tiến gameplay đã nêu.

**Bài 2**

Lệnh A đầu nhận `COMMITTED`, turn thành 1, active B, hạn 3.499 ms. Ở 3.498 ms chưa timeout nên vẫn turn 1. Đúng 3.499 ms, B tự wait và turn thành 2, active A, hạn mới 5.499 ms.

Lệnh B còn ghi turn 1 nhận `WRONG_TURN`. A gửi cho turn 2 với seq 2 được `COMMITTED`: bồn từ 2 lên 3; cây A 1, B 0; turn cuối 3, active B, hạn vẫn là 3.499+2.000=5.499 ms. Hai lần mở lượt diễn ra cùng mốc hiện tại trong đoạn cuối nên có cùng giá trị deadline, không phải lỗi cộng thiếu thời gian.

Không rollback timeout chỉ vì sau đó có một payload cũ. Đồng hồ được tiến bằng lời gọi có thẩm quyền, không bởi timestamp người gửi yêu cầu.

**Bài 3**

Mã lần lượt: `QUEUED`, `REPLACED`, `OLD_SEQ`, `WRONG_TICK`, `QUEUED`.

Sau tick 1: chỉ mẫu `refill` của A được giải quyết; bồn 4, cây A 0, B 0, `applied.A=2`. Mẫu B cho tick 1 tới ở đúng biên nên không vào receipt và không tạo tác dụng.

Sau tick 2: B tưới trước, bồn 3, cây A 0, B 1. A thiếu input nên wait. `applied={A:2,B:1}`, `pendingCount=0`.

Seq của B không bị lần từ chối `WRONG_TICK` ghi nhận là đã chấp nhận; lần kế tiếp có bối cảnh mới hợp lệ nên có thể dùng seq 1 trong mô hình. Một API khác có thể yêu cầu seq mới cho mọi lần thử; điều đó cần hợp đồng riêng chứ không suy ra từ tên sequence.

**Bài 4**

Tick 1 không tiêu nước. Tick 2 là tick chẵn nên thứ tự B, A. Cả hai thứ tự callback cùng cho bồn 0, cây A 0, B 1. Gửi lại payload B nhận `DUPLICATE`; đổi nội dung cùng danh tính nhận `SEQ_CONFLICT`.

Assertion có thể là so sánh `snapshot().garden` trước/sau hai lần đó bằng giá trị tuyệt đối. Cả hai không đưa một mẫu mới vào pending; không có tác dụng tưới thêm. Luân phiên chỉ xác định được luật tranh nước, chưa đo lợi thế vị trí, timing, chiến lược, thiết bị hay hiểu biết con người.

**Bài 5**

1. Tối thiểu \(78\) ms, cận trên bảo thủ khoảng \(152{,}7\) ms.
2. Thêm tối đa gần 100 ms chờ snapshot: khoảng \(252{,}7\) ms.
3. 40 Hz có bước 25 ms; cận trên khoảng \(127{,}7\) ms, giảm 25 ms so với bản phát ngay 20 Hz, nếu giả định xử lý và các tầng khác không đổi.
4. Không: đây là khoảng từ các giả định. Cần đo ít nhất mốc server nhận/chốt/phát và client nhận/frame thực sự trình bày; đánh giá con người còn cần nhiệm vụ và bằng chứng người chơi nhận biết, không chỉ ACK phần mềm.

Không cộng các p95 thành một p95 toàn tuyến; bài không cung cấp phân phối hay tương quan để làm phép đó.

**Bài 6**

| Mục | Vườn thư tay | Ca tưới chung |
|---|---|---|
| Tiến gameplay | Theo lượt; chỉ chốt hành động/timeout có luật | Thời gian thực; tick vẫn chốt khi thiếu input |
| Ý định | Epoch/instance, sequence hoặc mã hành động, turn, loại và tham số đủ nghĩa; chủ thể lấy từ phiên xác minh | Epoch, sequence, bối cảnh tick/cửa sổ theo chính sách, mẫu đầy đủ; thời gian nhận do trọng tài đóng dấu |
| Thiếu/hết hạn | Nếu không giới hạn thì chờ; nếu có hạn, mặc định an toàn đã công bố. Không tự giả định mọi lượt vô hạn | Chọn wait/neutral hoặc hạn sống cụ thể; không kéo đầu vào cũ vô hạn |
| Ngoài demo | Snapshot/receipt lưu bền, thời gian lịch, quyền nối lại, tương thích dữ liệu, UI chờ và khôi phục | Adapter thực, lịch nhận/công bố, chính sách trễ/mất, đo tải và độ trễ, nối lại/đổi cảnh |

Điều kiện minh họa:

`if (message.epoch !== currentEpoch) return WRONG_EPOCH;`

Với theo lượt còn phải so `message.turn === currentTurn` và đúng active actor; với bản realtime nghiêm ngặt phải so `message.tick === currentTick + 1` sau khi trọng tài đã chốt các biên tới thời gian nhận. Những kiểm tra đó không thay cho xác thực, lưu bền hoặc chính sách retry.

</details>

## Câu hỏi tự kiểm tra

1. Một game có tick máy chủ 30 Hz có nhất thiết là thời gian thực không?
2. Theo lượt có nghĩa là không cần kiểm tra thời hạn hoặc không phải lưu bền không?
3. Snapshot 10 Hz và renderer 60 FPS có phải mâu thuẫn không?
4. Vì sao `QUEUED` có thể đúng mà `applied` cuối không ghi sequence đó?
5. Khi input tick 1 tới đúng 100 ms trong demo, thứ tự xử lý là gì?
6. `DUPLICATE` có chứng minh thao tác đã ghi bền và người chơi đã thấy kết quả không?
7. Vì sao không dùng payload actor hoặc epoch làm bằng chứng danh tính?
8. Thử đảo callback A/B kiểm tra được gì và chưa kiểm tra được gì?

<details>
<summary>Đối chiếu lập luận</summary>

1. Không. Vòng máy chủ có thể kiểm tra đều nhưng luật bàn vẫn chờ một hành động đúng lượt. Cần nhìn điều kiện tiến gameplay.
2. Không. Theo lượt có thể có deadline, chờ dài, tạm hoãn và lưu tiếp tục; mỗi yêu cầu phải có hợp đồng. Demo chỉ có RAM và clock giả lập.
3. Không. Nhiều frame có thể được dựng giữa hai snapshot; cần nói rõ phần nội suy/dự đoán và không biến hiển thị thành authority.
4. Mẫu sequence cao hơn có thể thay ô chờ trước tick. Xếp hàng không cam kết thực thi mẫu cũ. Trạng thái sau chốt cho biết mẫu cuối đã được giải quyết.
5. `advanceTo(100)` chốt tick 1 trước; payload nhắm tick 1 được kiểm tra sau và bị từ chối. Không áp ngược tick đã chốt.
6. Không. Nó chỉ phản ánh receipt gần nhất trong RAM của instance theo code. Không có storage hoặc bằng chứng con người đã nhận biết.
7. Actor do adapter xác minh ánh xạ; epoch chỉ phân biệt đời trận. Dữ liệu trong payload không tự có quyền vì giống một tên hợp lệ.
8. Nó kiểm tra kết quả theo quy tắc giải quyết riêng thay vì thứ tự callback, cho các lịch đã xét. Không chứng minh mọi thời điểm nhận tương đương, mọi transport đúng hay công bằng cảm nhận.

</details>

## Checklist nghiệm thu

- [ ] Phân loại được bốn thiết kế ở Bài 1 bằng điều kiện tiến gameplay; không dùng hoạt ảnh, nhịp poll hoặc tên transport làm tiêu chí thay thế.
- [ ] Đối chiếu riêng mã lượt/tick, sequence, revision và epoch với tình huống ví dụ; không dùng một mã thay cho mọi mục đích.
- [ ] Chạy ca 99/100 ms và 1.999/2.000 ms để xác nhận quy tắc đúng biên; ghi đơn vị và miền clock cho từng mốc nhận.
- [ ] Xác nhận adapter/harness lấy danh tính và thời gian nhận có thẩm quyền; payload không tự cấp quyền hoặc tự dời thời điểm nhận.
- [ ] Kiểm tra input thiếu thành wait và mẫu realtime chỉ sống một tick; thiếu một mẫu không tự bị diễn giải thành mất kết nối.
- [ ] Chạy retry, cùng sequence đổi nội dung và mẫu mới thay ô chờ; kiểm chứng lần lượt DUPLICATE, SEQ_CONFLICT, REPLACED cùng trạng thái cuối.
- [ ] Đảo hai thứ tự callback A/B khi tranh một đơn vị nước; xác nhận kết quả vẫn theo thứ tự giải quyết của tick, không theo callback.
- [ ] Phân biệt trên vết đọc QUEUED, sequence đã applied và lý do không có tác dụng; không báo tưới thành công chỉ vì được xếp hàng.
- [ ] Đọc snapshot nhiều lần mà tài nguyên không đổi và thử sửa snapshot không làm đổi nội bộ; biểu diễn dùng giá trị tuyệt đối thay vì cộng lặp.
- [ ] Chạy ca sai epoch, payload sai và nhảy thời gian tới giới hạn phiên; phân biệt từ chối lệnh với clock hợp lệ vẫn tiến.
- [ ] Ghi rõ receipt chỉ là bản gần nhất trong RAM; liệt kê lưu bền, epoch và kết quả qua restart còn phải thiết kế trước khi hứa retry bền.
- [ ] Tính lại ngân sách có đơn vị ở Bài 5; ghi đó là cận có điều kiện, không đổi nhãn thành p95 thực, ping đo được hoặc cảm nhận người chơi.
- [ ] Đặt giới hạn cho ô chờ, lịch sử và lượng việc xử lý theo hợp đồng; không suy tốc độ unit test thành năng lực phục vụ thật.
- [ ] Nêu nhu cầu tin cậy, thứ tự, độ mới và vòng đời trước khi chọn kênh; tách các kiểm tra engine, transport, danh tính, lưu trữ, thiết bị và con người chưa thực hiện.

## Tài liệu tham khảo

Các liên kết sau đã được kiểm tra khi biên soạn. Khóa phiên bản engine/package trong dự án thực; các trang `stable`, “latest” và bản dự thảo có thể thay đổi. Mô hình nhà kính, số tick, lịch nhận, code và bài tập là ví dụ độc lập của bài, không phải mã sản phẩm trích lại hay kết quả benchmark từ các nguồn này.

1. [Heroic Labs — Authoritative Multiplayer](https://heroiclabs.com/docs/nakama/concepts/multiplayer/authoritative/): ví dụ một nền tảng dùng match handler, nhịp loop và luật xác nhận tự định nghĩa cho nhiều nhịp chơi. Không coi các ví dụ phân loại sản phẩm là định nghĩa duy nhất cho mọi game.
2. [Unity Netcode for GameObjects 2.4 — Tick and update rates](https://docs.unity3d.com/Packages/com.unity.netcode.gameobjects@2.4/manual/learn/ticks-and-update-rates.html): phân biệt nhịp mô phỏng và nhịp trao đổi cập nhật, cùng đánh đổi chi phí/phản hồi. Không suy tần số trong tài liệu thành tốc độ phù hợp cho demo hoặc dự án của bạn.
3. [Godot — Idle and Physics Processing](https://docs.godotengine.org/en/stable/tutorials/scripting/idle_and_physics_processing.html): phân biệt xử lý theo frame và xử lý theo bước vật lý; hỗ trợ việc tách biểu diễn khỏi tiến mô phỏng.
4. [Godot — High-level multiplayer](https://docs.godotengine.org/en/stable/tutorials/networking/high_level_multiplayer.html): điểm bắt đầu cho peer, authority, RPC và các lựa chọn truyền của engine. Bài hiện tại không triển khai các API này.
5. [IETF RFC 8085 — UDP Usage Guidelines, mục 3.3](https://www.rfc-editor.org/rfc/rfc8085#section-3.3): giới hạn về độ tin cậy, trùng và thứ tự khi ứng dụng chọn UDP, cùng trách nhiệm thiết kế phù hợp. Không dùng tài liệu này để mặc định tự viết transport hoặc bỏ qua kiểm soát tải.
6. [W3C — High Resolution Time Level 3](https://www.w3.org/TR/hr-time-3/): nguồn về time origin và clock đơn điệu; tại thời điểm tra cứu, trang đang công bố Working Draft ngày 6-11-2026. Dẫn như tài liệu đang phát triển, không như bảo đảm đồng bộ thời gian giữa thiết bị.
