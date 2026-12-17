# Xử lý rebalance và thay đổi số lượng consumer

Một consumer group cần thay đổi phân công khi thêm consumer, khi một consumer rời nhóm hoặc khi thành viên bị xem là không còn hoạt động. Trong thời gian đó, các partition có thể chuyển từ tiến trình này sang tiến trình khác. Sự chuyển giao này thường được gọi là rebalance.

Với một pipeline dữ liệu, rebalance không chỉ là bài toán chia danh sách partition. Consumer cũ có thể còn bản ghi đang xử lý, lệnh ghi sink chưa hoàn tất, state trong bộ nhớ và offset chưa commit. Nếu consumer mới bắt đầu mà các phần này chưa được phối hợp, hệ thống có thể tạo tác động lặp, bỏ dữ liệu hoặc áp dụng cập nhật cũ sau cập nhật mới.

Bài học dùng mô hình broker có log chia partition và consumer group. Nó trình bày cách thiết kế vòng đời chuyển giao, xử lý tiến độ và state, rồi đánh giá hiệu quả khi tăng hoặc giảm số consumer. Các tên trạng thái và mã giả là mô hình học tập; API và quyền thao tác thực tế phụ thuộc broker, client và runtime sử dụng.

## 1. Rebalance thay đổi điều gì?

### 1.1. Quyền đọc trong một group

Trong mô hình của bài, mỗi partition có tối đa một consumer được phân công làm chủ sở hữu trong một group tại một thời điểm. Một consumer có thể được giao nhiều partition.

Khi phân công thay đổi:

- Consumer cũ ngừng nhận thêm công việc cho các partition bị thu hồi.
- Phần xử lý đang chạy phải được hoàn tất hoặc dừng theo một giao thức có giới hạn.
- Tiến độ bền vững được ghi nhận theo quyền và cơ chế mà hệ thống cho phép.
- Consumer mới xác định điểm đọc, khôi phục state cần thiết rồi tiếp tục.

Các group khác nhau có thể đọc cùng log với tiến độ riêng. Thêm một group mới tạo một bên đọc độc lập, không phải thêm năng lực xử lý vào group đang có. Nếu cả hai group cùng ghi một đích mà không có thiết kế phù hợp, chúng có thể tạo tác động lặp.

### 1.2. Phân công không tự hủy tác vụ bên ngoài

Coordinator có thể thu hồi quyền của consumer C1 và giao partition cho C2. Tuy nhiên, một HTTP request hoặc lệnh ghi cơ sở dữ liệu mà C1 đã khởi chạy có thể vẫn hoàn tất sau đó.

Vì vậy, “một chủ sở hữu được phân công” không tự có nghĩa chỉ một tiến trình vật lý còn khả năng tạo tác động. Các tác vụ cũ cần được chặn hoặc sink phải nhận diện được tác động không còn hợp lệ.

Một token quyền ghi, epoch hoặc generation chỉ có tác dụng bảo vệ sink nếu sink thực sự kiểm tra nó theo giao thức thiết kế. Chỉ gắn số generation vào log không ngăn được một lệnh ghi cũ.

### 1.3. Rebalance không mặc định là lỗi

Rebalance có thể là kết quả bình thường của mở rộng, thu hẹp hoặc triển khai phiên bản mới. Điều đáng quan sát là nó có hoàn tất, có gây tác động sai và có xảy ra thường xuyên bất thường hay không.

Nếu nhóm liên tục thay phân công trước khi xử lý ổn định, có thể xuất hiện vòng lặp khôi phục state, giảm throughput và tăng lag. Khi đó, thêm consumer chưa chắc giải quyết được nguyên nhân.

## 2. Các nguyên nhân và tín hiệu cần phân biệt

| Nguyên nhân | Điều đang thay đổi | Thông tin hữu ích |
|---|---|---|
| Tăng số consumer | Thêm thành viên cần được phân công | Kế hoạch scale, số partition, chính sách assignment |
| Giảm số consumer hoặc dừng có chủ đích | Một thành viên rời nhóm | Thời gian drain, partition đang giữ, điểm tiến độ |
| Tiến trình chết hoặc mất kết nối | Coordinator có thể không còn thấy thành viên | Heartbeat, mạng, trạng thái tiến trình |
| Xử lý kéo dài hoặc luồng điều khiển bị chặn | Thành viên có thể không đáp ứng điều kiện hoạt động | Thời gian xử lý, poll/control loop, timeout |
| Thay topology nguồn | Tập partition hoặc đăng ký đầu vào thay đổi | Phiên bản cấu hình, partition mới |
| Thay phiên bản ứng dụng liên tục | Thành viên vào ra nhiều lần | Lịch triển khai, readiness, lỗi khởi động |

Heartbeat cho biết một phần tình trạng liên lạc với nhóm. Nó không tự chứng minh mọi bản ghi đang xử lý đều có tiến độ. Ngược lại, một tác vụ nghiệp vụ đang chạy không có nghĩa luồng điều khiển vẫn duy trì được yêu cầu hoạt động của client.

Một số client có cơ chế heartbeat riêng, một số yêu cầu vòng gọi ứng dụng tuân thủ các giới hạn thời gian khác. Vì vậy, cần phân biệt timeout phiên, giới hạn khoảng gọi điều khiển và timeout của tác vụ sink thay vì tăng tất cả lên cùng một giá trị.

Timeout ngắn có thể phát hiện lỗi nhanh nhưng dễ kích hoạt chuyển giao khi tải biến động. Timeout dài có thể giảm một số lần thu hồi giả, đồng thời kéo dài thời gian chờ khi consumer thực sự chết. Cần chọn theo hành vi runtime và mục tiêu phục hồi, không dùng timeout để che một lệnh gọi sink bị treo vô hạn.

## 3. Hai kiểu chuyển giao cần hiểu

### 3.1. Thu hồi rộng rồi phân công lại

Một cơ chế có thể yêu cầu các thành viên ngừng xử lý tập partition rộng, sau đó mới nhận phân công mới. Cách này dễ hình dung như một ranh giới chuyển pha, nhưng có thể làm gián đoạn cả những partition cuối cùng vẫn ở cùng consumer.

Chi phí tăng nếu mỗi lần chuyển pha đều nạp lại nhiều state hoặc mở lại kết nối đắt tiền. Cần đo thời gian thực từ lúc ngừng nhận đến lúc xử lý ổn định.

### 3.2. Chuyển giao từng phần

Một cơ chế chuyển giao tăng dần có thể chỉ thu hồi các partition thực sự cần đổi chủ, để các partition khác tiếp tục. Điều này giảm phạm vi gián đoạn trong những điều kiện được hỗ trợ.

Ứng dụng vẫn phải xử lý đúng phần bị thu hồi. Không được thấy một callback thay đổi assignment rồi đóng toàn bộ state hoặc ngừng mọi worker nếu chỉ một tập con cần chuyển.

Ngược lại, cũng không nên giả định mọi framework đều hỗ trợ xử lý tăng dần theo cùng cách. Client, coordinator và runtime phải tương thích với chiến lược được dùng. Một chiến lược assignment không tự thay thế checkpoint hoặc cơ chế sink.

### 3.3. Thu hồi có kiểm soát khác với đã mất quyền

Khi được báo sắp thu hồi, ứng dụng có thể còn một khoảng có giới hạn để hoàn tất và ghi nhận tiến độ theo giao thức cho phép. Khi đã mất quyền vì lỗi hoặc quá hạn, nó không được mặc định vẫn có thể commit hoặc tiếp tục tạo tác động.

Cần thiết kế hai đường xử lý:

- **Chuyển giao có kiểm soát:** dừng nhận mới, drain có giới hạn, ghi nhận ranh giới hợp lệ rồi trả quyền.
- **Mất quyền:** ngừng tác vụ của phạm vi đó, chặn tác động cũ, giữ bằng chứng và để chủ mới khôi phục từ ranh giới bền vững đã biết.

Không gọi một vòng retry commit vô hạn trong khi quyền đã mất. Nó có thể làm chậm quá trình phục hồi mà không tạo ra một tiến độ có thẩm quyền.

## 4. Bộ dữ liệu thực hành về thay số consumer

Nguồn có sáu partition P0–P5. Lưu lượng sau đây là **lần giao mỗi giây**, gồm mọi bản ghi cần đi qua đường xử lý. Đây là dữ liệu giả định học tập, không phải kết quả đo công cụ.

| Partition | Đầu vào/giây |
|---|---:|
| P0 | 180 |
| P1 | 120 |
| P2 | 150 |
| P3 | 90 |
| P4 | 100 |
| P5 | 80 |
| **Tổng** | **720** |

Giả sử mỗi consumer xử lý bền vững tối đa 300 lần giao/giây, chi phí bản ghi bằng nhau và một partition không được chia cho hai consumer trong cùng group.

### 4.1. Trước scale: hai consumer

Phân công ban đầu A0:

| Consumer | Partition | Đầu vào/giây | Năng lực/giây |
|---|---|---:|---:|
| C1 | P0, P1, P2 | 450 | 300 |
| C2 | P3, P4, P5 | 270 | 300 |

C1 thiếu 150 lần giao/giây, trong khi C2 dư 30. Năng lực dư của C2 không tự xử lý dữ liệu được giao cho C1.

Theo mô hình này, C1 xử lý 300 và C2 chỉ có 270 để xử lý, nên throughput tổng tối đa đang sử dụng là 570. Backlog tăng 150 lần giao/giây, không phải chỉ 120 là chênh lệch giữa đầu vào 720 và năng lực danh nghĩa 600. Phân công không cân tải làm một phần năng lực còn trống.

### 4.2. Sau scale: ba consumer

Một phân công A1 dùng trong bài:

| Consumer | Partition | Đầu vào/giây | Năng lực dư/giây |
|---|---|---:|---:|
| C1 | P0, P5 | 260 | 40 |
| C2 | P1, P4 | 220 | 80 |
| C3 | P2, P3 | 240 | 60 |

Mỗi consumer đều có hai partition, nhưng tải lần lượt là 260, 220 và 240. Cân số partition không đồng nghĩa cân chính xác tải; ở đây dữ liệu được chọn để phân công vẫn nằm dưới năng lực.

Các partition đổi chủ giữa A0 và A1:

```text
P1: C1 -> C2
P2: C1 -> C3
P3: C2 -> C3
P5: C2 -> C1
```

P0 vẫn thuộc C1, P4 vẫn thuộc C2. Trong một cơ chế chuyển giao từng phần, đây là các phạm vi có thể tiếp tục được giữ thay vì bị thu hồi cùng mọi partition khác, nếu runtime hỗ trợ.

### 4.3. Có năng lực dư chưa chắc bắt kịp cùng lúc

Giả sử trước scale, C1 đã chạy quá tải năm phút và năng lực 300 được chia theo tỷ lệ đầu vào của P0, P1, P2. Backlog tại lúc bắt đầu bài toán bắt kịp là:

| Partition | Backlog giả định |
|---|---:|
| P0 | 18.000 |
| P1 | 12.000 |
| P2 | 15.000 |
| P3, P4, P5 | 0 |
| **Tổng** | **45.000** |

Sau khi A1 đã hoạt động ổn định, giả sử mỗi consumer dùng toàn bộ năng lực dư để xử lý backlog được giao, lưu lượng mới không đổi và bỏ qua chi phí khôi phục:

```text
C1: 18.000 / 40 = 450 giây
C2: 12.000 / 80 = 150 giây
C3: 15.000 / 60 = 250 giây
```

Cả nhóm bắt kịp sau khoảng 450 giây, tức 7 phút 30 giây trong mô hình. Chia `45.000 / 180 = 250 giây` chỉ cho một phép ước lượng gộp không phản ánh giới hạn phân công. Năng lực dư ở C2 sau khi hết backlog không tự chuyển được sang P0 đang ở C1.

Thời gian thực còn phải cộng giai đoạn chuyển giao, nạp state, làm nóng cache và các biến động đầu vào/sink. Vì vậy, không coi việc C3 đã gia nhập nhóm là bằng chứng phục hồi đã hoàn tất.

### 4.4. Tăng lên tám consumer có ý nghĩa gì?

Với sáu partition và mô hình một chủ sở hữu mỗi partition, tối đa sáu consumer có thể trực tiếp được giao partition cùng lúc. Nếu có tám consumer, ít nhất hai consumer không có partition trong phân công này.

Một consumer có thể có song song nội bộ tùy thiết kế, nhưng thêm thành viên không chia một partition thành hai miền đọc độc lập. Nếu một partition đơn lẻ cần 400 lần giao/giây trong khi consumer chỉ xử lý được 300, tăng group lên tám vẫn không tự giải quyết được nó.

Thay số partition là một thay đổi khác: nó có thể tác động routing khóa và phạm vi thứ tự. Không thực hiện như một thao tác thay thế đơn giản cho scale consumer mà chưa xem xét dữ liệu và state.
## 5. Chốt tiến độ khi còn bản ghi đang xử lý

### 5.1. Phân biệt vị trí đã đọc và phần đã bền vững

Consumer có thể đã lấy bản ghi từ broker nhưng chưa hoàn tất biến đổi hoặc ghi sink. Vì thế, vị trí đọc trong bộ nhớ thường đi trước ranh giới có thể dùng để khôi phục.

Bài dùng quy ước:

```text
committed_next_offset = offset tiếp theo cần đọc khi khôi phục
```

Nếu commit 502, lần khôi phục bắt đầu từ 502. Điều đó có nghĩa mọi tác động cần thiết của phần trước 502 đã được bảo vệ theo hợp đồng, không chỉ được đưa vào hàng đợi xử lý.

Trong dữ liệu thật, offset là vị trí nguồn và không nhất thiết là dãy liên tiếp nhìn thấy được. Ví dụ dưới đây cố ý dùng dãy liên tiếp để phân tích frontier hoàn tất.

### 5.2. Ví dụ thu hồi P2

Giả sử C1 sắp chuyển P2 cho C3. Điểm commit hiện có của P2 là 500. C1 đã đọc các offset 500–505, có tình trạng:

| Offset | Tình trạng tại lúc bắt đầu thu hồi |
|---:|---|
| 500 | Đã tạo tác động bền vững |
| 501 | Đã tạo tác động bền vững |
| 502 | Đang xử lý, chưa bền vững |
| 503 | Đã tạo tác động bền vững |
| 504 | Đang chờ, chưa tạo tác động bền vững |
| 505 | Đang xử lý, chưa bền vững |

Nếu mọi dữ liệu trước 500 đã được bảo vệ, frontier hoàn tất liên tiếp hiện tại là 502. Không thể commit 504 chỉ vì 503 đã xong; offset 502 vẫn còn một khoảng chưa hoàn tất. Cũng không thể commit 506 chỉ vì đã đọc tới 505.

Khi C3 bắt đầu ở 502, nó có thể xử lý lại 503 dù tác động của 503 đã tồn tại. Sink cần cơ chế nhận diện hoặc áp dụng lại an toàn. Đây là đặc tính quan trọng của xử lý ít nhất một lần khi hoàn tất ngoài thứ tự.

Nếu C1 còn quyền và đủ thời hạn để hoàn tất 502, frontier có thể tiến tới 504 vì 503 đã bền vững. Nếu 504 và 505 vẫn chưa hoàn tất, không được vượt qua chúng. Khi đó, commit 504 chỉ được thực hiện theo cơ chế mà giao thức thu hồi cho phép.

### 5.3. Vì sao chỉ commit offset chưa đủ cho stateful processing?

Với một consumer ghi từng sự kiện vào sink lũy đẳng, quản lý frontier và danh tính sự kiện có thể là phần lớn bài toán. Với tổng hợp hoặc join có state, còn cần biết state tương ứng với tập bản ghi nào.

Nếu snapshot chứa tác động của 503 nhưng vị trí đọc lại là 502, việc đọc lại 503 có thể cộng trùng nếu state không có danh tính hay thông tin xử lý thích hợp. Nếu snapshot chưa có tác động của 502 nhưng offset lại vượt 502, kết quả có thể thiếu.

Runtime stateful cần checkpoint nhất quán giữa tiến độ nguồn, state và trạng thái đầu ra. Không tự tạo một snapshot của map trong bộ nhớ rồi ghép với offset lấy ở một thời điểm khác nếu chưa có giao thức bảo đảm chúng khớp nhau.

Khi sử dụng engine quản lý checkpoint, hãy để cơ chế đó điều phối tiến độ theo mô hình của engine. Commit offset thủ công song song với checkpoint có thể tạo hai nguồn tiến độ mâu thuẫn nếu không được hỗ trợ.

## 6. Thiết kế vòng đời thu hồi có kiểm soát

Một vòng đời minh họa cho mỗi partition:

```text
ACTIVE -> QUIESCING -> DRAINING -> CHECKPOINTING -> RELEASED
   \-------------------------------------------> LOST
```

Đây là mô hình ứng dụng, không phải tên trạng thái tiêu chuẩn của mọi client.

### 6.1. ACTIVE: nhận và xử lý bình thường

Consumer nhận bản ghi, điều tiết lượng đang chạy, cập nhật state và ghi đích. Cần có danh sách partition đang sở hữu và phiên bản quyền tương ứng để tác vụ bất đồng bộ biết mình còn được phép hoàn tất theo giao thức hay không.

Giới hạn công việc đang chạy làm thời gian drain có thể dự đoán được. Một hàng đợi vô hạn tích lũy trước worker sẽ khiến thu hồi kéo dài và làm tăng lượng phải xử lý lại.

### 6.2. QUIESCING: ngừng nhận công việc mới cho tập bị thu hồi

Ngay khi bắt đầu thu hồi, đánh dấu các partition liên quan không nhận thêm tác vụ nghiệp vụ mới. Trong cơ chế chuyển giao từng phần, các partition vẫn giữ có thể tiếp tục nếu runtime cho phép.

Ngừng nhận nghiệp vụ không đồng nghĩa được phép chặn toàn bộ vòng điều khiển của client. Cần duy trì các yêu cầu giao thức trong phạm vi thời gian cho phép, theo mô hình thread và API thực tế.

Các bản ghi đã fetch nhưng chưa chạy vẫn là công việc chưa hoàn tất. Chúng không được xem là đã xử lý chỉ vì nằm trong bộ đệm của client.

### 6.3. DRAINING: hoàn tất hoặc dừng có giới hạn

Chờ phần đang chạy trong một ngân sách thời gian đã xác định. Ngân sách cần nằm trong giới hạn chuyển giao của runtime và đủ chỗ cho bước ghi nhận tiến độ, giải phóng tài nguyên.

Có thể ưu tiên hoàn tất những bản ghi giúp frontier tiến lên, nhưng không phá quan hệ thứ tự cùng khóa. Nếu hết thời gian, dừng hoặc hủy tác vụ theo khả năng thật; phần chưa được bảo vệ sẽ được đọc lại bởi chủ mới.

Một lệnh gọi `cancel` có thể chỉ dừng phần chờ ở client mà không hủy tác động bên ngoài. Do đó, không đánh dấu chắc chắn “chưa có tác động” nếu yêu cầu đã tới sink nhưng kết quả trả về chưa rõ.

### 6.4. CHECKPOINTING: ghi nhận một ranh giới hợp lệ

Ghi checkpoint hoặc tiến độ theo cơ chế hỗ trợ, với đúng partition và quyền còn hiệu lực. Đầu ra, state và offset phải có quan hệ phục hồi phù hợp.

Nếu commit thất bại hoặc kết quả chưa rõ, lưu đủ ngữ cảnh và để cơ chế phục hồi xử lý khả năng đọc lại. Không tự chọn offset lớn hơn để tránh xử lý trùng.

Có thể cần hủy giao dịch đầu ra đang mở hoặc hoàn tất nó theo giao thức checkpoint. Việc này phụ thuộc hệ thống; không commit độc lập từng phần nếu chúng vốn phải nằm trong cùng ranh giới nhất quán.

### 6.5. RELEASED: trả quyền và dọn tài nguyên đúng phạm vi

Sau khi hoàn tất phần chuyển giao được phép, dọn hàng đợi, kết nối hoặc state cục bộ của tập đã mất quyền. Không xóa dữ liệu checkpoint dùng chung hoặc state của các partition vẫn thuộc consumer này.

Đảm bảo callback hoàn tất muộn không tái tạo state hoặc tiếp tục phát đầu ra cho partition đã nhường. Có thể cần kiểm tra token quyền của tác vụ khi hoàn tất, cùng hàng rào tại sink để bảo vệ khi tác động đã ra khỏi tiến trình.

## 7. Xử lý đường mất quyền đột ngột

Khi bị xem là đã mất quyền, consumer không còn một quy trình drain đầy đủ có thể tin cậy. Nó cần dừng tiếp nhận và vô hiệu hóa các tác vụ gắn với quyền cũ.

Các hành động phù hợp gồm:

- Đánh dấu phạm vi đã mất quyền để callback không tiếp tục cập nhật state sống.
- Ngừng hoặc hủy công việc cục bộ trong khả năng hỗ trợ.
- Không giả định có quyền commit tiến độ mới cho partition đã mất.
- Áp dụng hàng rào hoặc cơ chế sink để từ chối tác động từ chủ cũ khi thiết kế yêu cầu.
- Giữ thông tin để đối soát các tác động có kết quả chưa rõ.

Chủ mới bắt đầu từ checkpoint hoặc tiến độ bền vững có thẩm quyền, không từ lời báo không xác nhận của tiến trình cũ.

### 7.1. Epoch và fencing phải có nguồn thẩm quyền

Một số thiết kế gắn mỗi quyền sở hữu với một epoch hoặc token. Khi chuyển quyền, sink chỉ nhận thao tác theo quyền hợp lệ hiện tại.

Token cần do cơ chế điều phối có thẩm quyền cấp hoặc kiểm tra. Một biến đếm tự tăng trong bộ nhớ từng consumer có thể trùng sau khởi động lại và không chứng minh tiến trình nào là chủ mới.

Cũng cần xác định phạm vi token: theo group, partition, shard hay tài nguyên đích. Token quá rộng có thể chặn nhầm partition vẫn đang hợp lệ; token quá hẹp có thể không bảo vệ được trạng thái chung mà hai task cùng tác động.

### 7.2. Fencing không thay khử trùng

Fencing ngăn tác vụ thuộc quyền cũ tiếp tục ghi sau khi quyền đã chuyển. Khử trùng ngăn một sự kiện hoặc thao tác được áp dụng lại nhiều lần trong phạm vi hợp lệ.

Chủ mới vẫn có thể đọc lại bản ghi đã tạo tác động trước checkpoint cuối. Nếu không có bảo vệ tác động lặp, một token mới hợp lệ vẫn có thể ghi thêm cùng sự kiện.

Ngược lại, khử trùng một event ID không tự ngăn mọi cập nhật trạng thái cũ ghi đè trạng thái mới khi hai sự kiện khác nhau hoàn tất đảo nhau. Có thể còn cần revision hoặc điều kiện cập nhật ở sink.

## 8. Khởi động partition vừa được giao

Một trình tự minh họa cho chủ mới:

1. Xác nhận tập partition được giao và định danh quyền sở hữu hiện tại.
2. Xác định checkpoint, offset đọc tiếp và trạng thái đầu ra có liên quan.
3. Kiểm tra dữ liệu nguồn cần đọc vẫn còn trong thời hạn lưu.
4. Nạp state tương ứng hoặc tái dựng theo quy trình có định nghĩa.
5. Khởi tạo bộ đệm, timer, tài nguyên sink và các hàng rào ghi cần thiết.
6. Chỉ nhận công việc nghiệp vụ khi các điều kiện sẵn sàng đã đạt.
7. Theo dõi tốc độ đọc lại, bản sao và thời gian bắt kịp.

Nếu offset cần đọc đã hết hạn, không tự chuyển sang cuối log để job trông hoạt động bình thường. Điều đó có thể bỏ mất dữ liệu. Cần xử lý theo hợp đồng nguồn: đọc từ kho raw, dùng snapshot có thẩm quyền hoặc báo khoảng dữ liệu không thể khôi phục.

Nếu state không tương thích với phiên bản job, không xóa state rồi đọc tiếp ở offset hiện tại. Có thể cần phiên bản tương thích, chuyển đổi state hoặc replay từ phạm vi đủ để tái tạo.

### 8.1. State cục bộ là tăng tốc, không luôn là nguồn phục hồi

Một cache cục bộ có thể giúp khởi động nhanh khi partition vẫn ở cùng máy. Khi partition chuyển sang consumer khác, máy mới có thể phải nạp từ kho checkpoint hoặc changelog.

Cần biết đâu là state có thẩm quyền và đâu là bản sao phục vụ hiệu năng. File còn trên đĩa của tiến trình cũ chưa chắc đúng với checkpoint được chọn hoặc đúng epoch hiện tại.

Readiness nên phản ánh khả năng xử lý thật. Nếu một consumer báo sẵn sàng trước khi nạp state rồi liên tục lỗi hoặc bị timeout, nó có thể gây thêm rebalance thay vì bổ sung năng lực.

### 8.2. Khôi phục watermark và timer

Một operator event time có thể còn cửa sổ chưa hoàn tất và timer chờ tiến độ. Phần này cần được khôi phục theo cơ chế state của runtime, không khởi tạo mọi timer bằng thời điểm đồng hồ mới rồi coi như tương đương.

Thứ tự, watermark và dữ liệu đến muộn có thể bị ảnh hưởng trong giai đoạn bắt kịp. Cần giữ nguyên hợp đồng cửa sổ và xử lý phần vượt thời hạn thay vì gán event time mới cho dữ liệu đọc lại.

## 9. Mã giả cho trách nhiệm ứng dụng

Mã dưới đây chỉ làm rõ các bước. Nó không thể được dùng trực tiếp thay callback của một client cụ thể.

```text
on_partitions_revoked(partitions, deadline):
    stop_new_work(partitions)
    drain_with_budget(partitions, deadline)

    if still_authorized_for_handoff(partitions):
        persist_consistent_progress_using_supported_protocol(partitions)

    detach_callbacks_for_old_ownership(partitions)
    release_local_resources(partitions)

on_partitions_lost(partitions):
    invalidate_ownership(partitions)
    stop_and_cancel_local_work_where_possible(partitions)
    prevent_stale_effects_using_sink_protocol(partitions)
    record_uncertain_operations_for_reconciliation(partitions)
    release_local_resources(partitions)

on_partitions_assigned(partitions, ownership):
    register_ownership(partitions, ownership)
    restore_consistent_state_and_positions(partitions)
    verify_source_and_sink_readiness(partitions)
    enable_new_work(partitions)
```

Các bước cần tuân thủ mô hình thread của thư viện. Không gọi API client từ thread bất kỳ hoặc chặn callback quá thời hạn nếu thư viện không cho phép.

Việc chặn callback cũ ở ứng dụng giảm tác động trong tiến trình. Với lệnh ghi đã gửi ra ngoài, cơ chế sink vẫn phải bảo vệ được retry, quyền cũ và trạng thái kết quả chưa rõ.
## 10. Thiết kế scale-out và scale-in

### 10.1. Scale-out theo nút thắt thực tế

Trước khi thêm consumer, xác định giới hạn đang nằm ở đâu:

| Nút thắt | Thêm consumer có thể giúp không? | Điều cần xem thêm |
|---|---|---|
| Nhiều partition được dồn vào ít consumer | Có thể giúp phân tán công việc | Assignment sau scale, chi phí state |
| Một partition đơn lẻ vượt năng lực một consumer | Không tự chia được partition đó | Đường xử lý một partition, khóa nóng, thiết kế nguồn |
| Sink dùng chung đã bão hòa | Có thể làm lỗi và retry tăng | Hạn mức ghi, batch, giao dịch, connection pool |
| Runtime dành nhiều thời gian nạp state | Năng lực mới chưa sẵn sàng ngay | Dung lượng checkpoint, mạng, tốc độ restore |
| Một bản ghi lỗi lặp lại liên tục | Không tự sửa được lỗi dữ liệu hoặc logic | Quy trình cách ly có kiểm soát |
| Vòng điều khiển bị chặn | Có thể tạo thêm thành viên không ổn định | Timeout tác vụ, giới hạn concurrency, mô hình thread |

Trong bộ dữ liệu, từ A0 sang A1 có cơ sở về năng lực và phân công. Tuy nhiên, cần xác nhận chính sách assignment thực tế có tạo phân bố tương đương hay không. Không dùng bảng A1 như lời hứa tự động của mọi assignor.

Một kế hoạch scale-out nên dự báo cả khoảng gián đoạn ngắn hạn. Khi restore state lớn, việc thêm nhiều consumer đồng thời có thể làm tăng lưu lượng đọc checkpoint và tranh tài nguyên với job đang hoạt động.

### 10.2. Scale-in cần chừa năng lực xử lý và phục hồi

Giảm consumer không chỉ là bài toán còn đủ thành viên để giữ mọi partition. Các consumer còn lại phải đủ năng lực cho đầu vào, phần backlog và chi phí khi có lỗi tiếp theo.

Với 720 lần giao/giây và mỗi consumer tối đa 300 trong bài tập, hai consumer chỉ có năng lực danh nghĩa 600. Không có phân công nào làm chúng xử lý ổn định toàn bộ 720 theo các giả định đó.

Do đó, scale-in từ ba xuống hai ở mức tải này không phù hợp. Nếu lưu lượng giảm, cần đánh giá tải từng partition và assignment sau giảm, không chỉ trung bình tổng chia số consumer.

Một consumer rời có chủ đích nên đi qua đường dừng nhận, drain và chuyển giao có giới hạn. Dừng cưỡng bức bỏ qua bước đó vẫn có thể được hệ thống phục hồi, nhưng thường tăng lượng đọc lại và số tác động cần nhận diện.

### 10.3. Tránh chính sách tự mở rộng dao động

Nếu autoscaler phản ứng với lag tức thời, rebalance và nạp state có thể làm lag tăng tạm thời. Autoscaler lại thêm consumer, gây một đợt chuyển giao mới trước khi đợt trước ổn định.

Nên kết hợp xu hướng đầu vào, năng lực xử lý, số partition, thời gian restore, tốc độ giảm backlog và tình trạng sink. Các khoảng quan sát hoặc giới hạn nhịp thay đổi cần phản ánh thời gian hệ thống thực sự đạt ổn định.

Scale-in nên xem năng lực dự phòng và rủi ro tạo backlog trở lại, thay vì giảm ngay khi lag vừa bằng 0. Lag thấp tại một thời điểm không chứng minh tải sắp tới thấp hoặc state đã được khôi phục xong ở mọi thành viên.

### 10.4. Triển khai phiên bản mới cũng là một quá trình chuyển giao

Một lần rolling deployment có thể làm thành viên cũ rời và thành viên mới vào liên tục. Cần phối hợp readiness, giới hạn số thành viên thay cùng lúc và thời gian đủ để nhóm ổn định.

Nếu phiên bản mới thay cấu trúc state hoặc ngữ nghĩa xử lý, vấn đề lớn hơn một rebalance thông thường. Cần kế hoạch tương thích/chuyển đổi hoặc một job có phạm vi riêng, cùng cách công bố đầu ra.

Một số cơ chế cho phép danh tính thành viên ổn định qua khởi động lại để giảm thay đổi không cần thiết. Nếu sử dụng, mỗi thành viên phải có danh tính đúng phạm vi và duy nhất; nhân bản cùng một định danh cho nhiều tiến trình có thể tạo xung đột quyền. Cần hiểu cả tác động lên phát hiện thành viên đã chết.

## 11. Kiểm soát lỗi gây rebalance lặp lại

### 11.1. Tác vụ lâu hơn thời hạn

Nếu một bản ghi có thể gọi dịch vụ ngoài rất lâu, không nên để nó chặn vòng điều khiển không giới hạn. Cần timeout tác vụ, giới hạn lượng đang chạy, điều tiết đầu vào và đường xử lý kết quả chưa rõ.

Pause việc nhận dữ liệu nghiệp vụ có thể giúp giảm hàng đợi, nhưng ứng dụng vẫn phải đáp ứng yêu cầu giao thức của client. Không coi pause là được phép dừng heartbeat hoặc vòng gọi điều khiển vô hạn.

Điều chỉnh timeout nên đi cùng bằng chứng thời gian xử lý và mục tiêu phát hiện lỗi. Nếu sink đang treo, tăng timeout có thể chỉ khiến chủ mới phải chờ lâu hơn trước khi được giao việc.

### 11.2. Bản ghi lỗi làm tiến trình chết liên tục

Một bản ghi sai schema hoặc dữ liệu không hợp lệ có thể làm consumer dừng ở cùng vị trí sau mỗi lần khởi động. Các consumer khác lần lượt nhận partition đó rồi gặp cùng lỗi, tạo ra nhiều rebalance nhưng không có tiến độ nghiệp vụ.

Cần phân biệt lỗi có thể retry, lỗi dữ liệu cần cách ly và lỗi logic cần sửa. Nếu chọn cách ly, việc lưu bản ghi cùng lý do phải có quan hệ bền vững với tiến độ nguồn. Không commit vượt bản ghi rồi mới cố lưu vào nơi cách ly không bảo đảm, vì có thể mất cả dữ liệu lẫn bằng chứng.

Nhánh cách ly cũng cần danh tính và khả năng xử lý lặp. Một lần đọc lại không nên tạo vô hạn bản sao khó đối chiếu ở đích lỗi.

### 11.3. State quá lớn hoặc restore quá chậm

Consumer có thể gia nhập rồi mất quyền trước khi sẵn sàng xử lý nếu quá trình khởi tạo không phù hợp với vòng điều khiển hoặc timeout. Cần xem thời gian đọc checkpoint, giải nén, dựng chỉ mục, khởi tạo timer và làm nóng cache.

Tối ưu có thể gồm giảm state không còn cần, điều chỉnh backend, tận dụng cache đúng phiên bản hoặc giới hạn số restore đồng thời. Mọi thay đổi dọn state phải giữ nguyên hợp đồng dữ liệu; không xóa state cần thiết chỉ để consumer khởi động nhanh.

### 11.4. Công việc cũ chưa kết thúc sau rebalance

Một dấu hiệu là cùng partition có lệnh ghi từ hai consumer ở gần cùng thời điểm, hoặc sink nhận các revision lùi sau khi assignment mới đã ổn định.

Cần xem token quyền của từng tác vụ, trạng thái callback, các request chưa rõ kết quả và khả năng fencing ở đích. Chỉ so danh sách assignment hiện tại không đủ để biết mọi request cũ đã ngừng.

## 12. Theo dõi rebalance như một chuỗi thời gian

Thời gian một lần chuyển giao có thể tách thành:

```text
phát hiện/khởi động thay đổi
    -> ngừng nhận
    -> drain
    -> checkpoint/ghi tiến độ
    -> phân công và xác nhận quyền mới
    -> restore
    -> xử lý lại và bắt kịp
```

Các giai đoạn có thể chồng lấp hoặc do runtime phối hợp khác nhau. Tách thời gian giúp biết chậm ở điều phối, tác vụ đang chạy, state hay sink.

| Nhóm theo dõi | Dữ liệu ví dụ | Ý nghĩa |
|---|---|---|
| Thành viên và assignment | Thành viên vào/ra, partition trước/sau, định danh quyền | Biết phạm vi và nguyên nhân chuyển giao |
| Tần suất và thời lượng | Số lần rebalance, thời gian từng pha, thời gian giữa hai lần | Phát hiện nhóm chưa kịp ổn định |
| Công việc đang chạy | Số bản ghi, tuổi request, độ dài hàng đợi | Dự báo drain và xử lý kết quả chưa rõ |
| Tiến độ | Vị trí đã fetch, frontier bền vững, checkpoint cuối | Phát hiện commit vượt hoặc restore từ điểm cũ |
| State | Dung lượng, tốc độ restore, thời gian checkpoint | Định lượng chi phí chuyển partition |
| Backlog và độ mới | Lag theo partition, tuổi dữ liệu, tốc độ giảm lag | Xác nhận bắt kịp thay vì chỉ khởi động lại |
| Sink | Retry, bản sao, từ chối token cũ, xung đột revision | Kiểm tra tác động thực sau chuyển giao |
| Tài nguyên | CPU, bộ nhớ, mạng và năng lực ghi đích | Phân biệt thiếu năng lực với điều phối lỗi |

Nếu lag được đo bằng chênh lệch vị trí đã commit với đầu nguồn, nó có thể gồm cả phần đã tạo tác động nhưng chưa commit. Nếu đo theo vị trí đã fetch, nó có thể trông thấp dù nhiều tác vụ vẫn chưa hoàn tất. Cần đưa định nghĩa chỉ số vào tài liệu vận hành.

Không dùng metric có nhãn vô hạn cho mọi Event ID. Có thể ghi log truy vết có kiểm soát với group, partition, khoảng offset, checkpoint và mã thao tác; giữ đủ tham chiếu để đối soát mà không sao chép toàn bộ payload vào mọi bản log.

### 12.1. Đo kết quả phục vụ người dùng

Một lần rebalance có thể hoàn tất ở coordinator nhưng dashboard vẫn hiển thị dữ liệu cũ vì group chưa bắt kịp. Với luồng ghi vào kho dữ liệu hoặc lakehouse, còn cần xem độ mới của bảng đích và trạng thái commit/snapshot.

Các kiểm tra DataOps có thể so số sự kiện duy nhất, khóa trạng thái và tổng theo khoảng dữ liệu trước/sau chuyển giao. Với các mô hình biến đổi tiếp theo bằng Spark, SQL hoặc dbt, nên giữ danh tính và metadata nguồn để phân biệt bản giao lại với sự kiện mới.

Không yêu cầu số lần giao sau rebalance phải bằng đúng số sự kiện logic. Đọc lại có thể là hành vi hợp lệ; điều cần bảo vệ là tập sự kiện và tác động cuối cùng theo hợp đồng.

## 13. Runbook cho một lần thay số consumer

1. **Đánh giá trước thay đổi.** Xem đầu vào, tải từng partition, sink, state và năng lực sau scale. Xác định mục tiêu giảm lag hay bổ sung dự phòng.
2. **Kiểm tra điểm khôi phục.** Xác nhận checkpoint, thời hạn lưu nguồn và cơ chế chống tác động lặp đủ dùng khi đọc lại.
3. **Thay đổi có kiểm soát.** Giới hạn nhịp thêm/rời thành viên và theo dõi assignment thực tế. Với scale-in, kích hoạt đường dừng có chủ đích của runtime.
4. **Quan sát chuyển giao.** Xem drain có vượt ngân sách, commit có lỗi, token cũ có bị từ chối và state mới có nạp xong không.
5. **Xác nhận ổn định.** Kiểm tra tần suất rebalance giảm, throughput phục hồi, backlog từng partition giảm như dự tính và sink không quá tải.
6. **Đối soát phần nhạy cảm.** Kiểm tra khoảng nguồn, danh tính, phiên bản trạng thái hoặc tổng hợp có rủi ro khi tác vụ hoàn tất muộn.
7. **Lưu bằng chứng.** Ghi phân công trước/sau, mốc thời gian, checkpoint và các thao tác có kết quả chưa rõ để xử lý tiếp.

Nếu sau scale-out tốc độ giảm lag không tăng, hãy xem giới hạn assignment và sink trước khi tiếp tục thêm thành viên. Nếu xuất hiện vòng rebalance, cần xử lý nguyên nhân ổn định thành viên thay vì chỉ thay số lượng lặp đi lặp lại.

Một phương án quay lại cấu hình trước cũng phải đi qua chuyển giao. Giảm consumer trở lại không tự đảo ngược những tác động đã ghi hoặc khôi phục state của một phiên bản không tương thích.
## 14. Bài tập tự thực hành

Dùng mô hình sáu partition ở mục 4 và tình trạng P2 ở mục 5. Các tình huống thay đổi là độc lập, không cộng dồn.

### Bài 1: Nhận diện partition chuyển giao

Từ A0 sang A1, liệt kê các partition đổi chủ và các partition giữ nguyên. Vì sao một cơ chế chuyển giao từng phần có thể giảm gián đoạn so với thu hồi toàn bộ trong tình huống này?

### Bài 2: Tính backlog trước scale

C1 nhận 450 và xử lý tối đa 300 lần giao/giây. C2 nhận 270 và có năng lực 300. Tính throughput thực dùng tối đa, mức tăng backlog mỗi giây và backlog sau năm phút theo giả định không có backlog ban đầu.

### Bài 3: Ước lượng bắt kịp sau scale

Dùng backlog P0 là 18.000, P1 là 12.000 và P2 là 15.000. Theo A1, tính thời gian bắt kịp của từng consumer khi dùng toàn bộ năng lực dư. Vì sao phép chia tổng backlog cho tổng năng lực dư không cho thời gian hoàn thành của cả nhóm?

### Bài 4: Commit khi hoàn tất ngoài thứ tự

Trong bảng P2, 500, 501 và 503 đã bền vững, 502 chưa xong. Có thể commit 504 không? Nếu 502 hoàn tất, còn 504 và 505 chưa xong, frontier có thể đạt đến đâu theo quy ước bài học?

### Bài 5: Chủ cũ còn request đang chạy

P2 đã được giao cho C3 nhưng một request của C1 tới sink vẫn có thể thành công. Một cờ `revoked=true` trong bộ nhớ C1 có đủ bảo vệ không? Phân biệt vai trò của fencing và khử trùng trong trường hợp này.

### Bài 6: Scale-in và số consumer vượt số partition

Ở tải 720 lần giao/giây, có thể giảm xuống hai consumer năng lực 300 mỗi consumer mà vẫn giữ ổn định theo mô hình không? Nếu tăng lên tám consumer với sáu partition, có bao nhiêu consumer tối đa được giao partition cùng lúc?

### Bài 7: Offset không còn trong nguồn

Consumer mới được giao một partition nhưng offset checkpoint cần đọc đã hết thời hạn lưu. Vì sao tự chuyển sang cuối log là một quyết định nguy hiểm? Nêu hai hướng xử lý có thể cần xem xét.

### Bài 8: Phân biệt hoàn tất rebalance với hoàn tất phục hồi

Coordinator đã phân công xong nhưng consumer mới còn nạp state và backlog chưa giảm. Có thể coi dịch vụ dữ liệu đã phục hồi đầy đủ không? Nêu những dấu hiệu cần xem thêm.

### Bài 9: Thiết kế một lần diễn tập

Chọn tình huống “sink đã ghi nhưng checkpoint chưa xác nhận” hoặc “tác vụ cũ hoàn tất sau khi mất quyền”. Mô tả ranh giới lỗi cần tạo trong môi trường phát triển và bằng chứng để kết luận không mất dữ liệu hoặc tạo tác động thừa.

## 15. Tự đối chiếu

**Bài 1.** P1 chuyển C1 sang C2; P2 chuyển C1 sang C3; P3 chuyển C2 sang C3; P5 chuyển C2 sang C1. P0 ở lại C1 và P4 ở lại C2. Cơ chế chuyển giao từng phần có thể giữ xử lý trên hai partition không đổi, giảm phần phải dừng/nạp lại, nếu runtime hỗ trợ đúng hành vi đó.

**Bài 2.** Throughput dùng tối đa là `300 + 270 = 570`, nên backlog tăng `720 - 570 = 150` mỗi giây. Sau 300 giây, backlog tăng 45.000. Dư 30 ở C2 chưa được dùng cho dữ liệu thuộc C1 theo assignment A0.

**Bài 3.** C1 dư 40 nên cần 450 giây; C2 dư 80 nên cần 150 giây; C3 dư 60 nên cần 250 giây. Cả nhóm cần khoảng 450 giây sau khi ổn định trong mô hình. Phép chia gộp ra 250 giây bỏ qua việc P0 không được chuyển sang dùng năng lực còn trống của consumer khác.

**Bài 4.** Không commit 504 khi 502 chưa bền vững. Frontier là 502. Sau khi 502 hoàn tất, phần liên tiếp tới hết 503 đã bền vững nên frontier có thể là 504. Với stateful processing, đây còn phải là điểm tiến độ khớp state và đầu ra theo cơ chế checkpoint.

**Bài 5.** Không đủ, vì request đã ra khỏi tiến trình có thể hoàn tất dù cờ đã đổi. Fencing tại nơi có thẩm quyền ngăn quyền cũ ghi ngoài phạm vi được phép; khử trùng ngăn cùng sự kiện/thao tác được áp dụng thêm khi chủ mới đọc lại. Có thể cần cả điều kiện revision để ngăn hai sự kiện khác nhau làm lùi trạng thái.

**Bài 6.** Không đủ năng lực: hai consumer chỉ có 600, thấp hơn 720. Với tám consumer và sáu partition, tối đa sáu consumer được giao partition trong mô hình bài học; ít nhất hai không có partition. Điều này không chia một partition đơn lẻ thành hai miền đọc.

**Bài 7.** Chuyển tới cuối log bỏ qua khoảng dữ liệu chưa được khôi phục và có thể khiến kết quả thiếu mà pipeline vẫn trông khỏe. Có thể cần đọc từ kho raw để tái tạo, dùng snapshot có thẩm quyền kèm điểm tiếp tục phù hợp, hoặc xác nhận và xử lý khoảng không thể phục hồi theo hợp đồng. Không tự che khoảng thiếu bằng tiến độ mới.

**Bài 8.** Chưa thể kết luận. Cần xem state đã sẵn sàng, checkpoint/đầu ra đã ổn định, throughput phục hồi, backlog giảm và độ mới của bảng đích đạt mục tiêu. Hoàn tất assignment chỉ là một mốc điều phối.

**Bài 9.** Với lỗi sau ghi sink trước checkpoint, giữ lại bằng chứng một event ID đã tạo tác động, gây lỗi trước checkpoint tiếp theo rồi khôi phục và đọc lại. Đối chiếu tập sự kiện và tác động đích để xác nhận không mất hoặc nhân đôi. Với tác vụ cũ hoàn tất muộn, chuyển quyền trong lúc request đang treo rồi cho nó tiếp tục; xác nhận cơ chế sink xử lý quyền cũ theo giao thức và chủ mới vẫn tạo kết quả đúng. Cần kiểm tra cả trường hợp request đã thành công nhưng client chưa nhận được xác nhận.

## 16. Những điều cần giữ nhất quán khi consumer thay đổi

Thay số consumer là thay phân công công việc, không phải xóa lịch sử xử lý. Một lần chuyển giao đúng cần biết partition nào đang chuyển, tác vụ nào còn chạy, tiến độ nào đã bền vững và state nào đi cùng tiến độ đó.

Trong ví dụ, thêm C3 tạo năng lực bắt kịp nhưng thời gian phục hồi vẫn bị giới hạn bởi backlog P0. Với P2, offset đã fetch không được dùng thay frontier hoàn tất; tác vụ cũ và phần đọc lại cần các bảo vệ ở sink phù hợp.

Thiết kế vận hành nên có đường thu hồi có kiểm soát, đường mất quyền, cơ chế khôi phục state và chỉ số chứng minh dữ liệu thực sự bắt kịp. Khi những phần này được phối hợp, rebalance trở thành một quá trình chuyển giao có thể giải thích và kiểm chứng trong vòng đời pipeline dữ liệu.