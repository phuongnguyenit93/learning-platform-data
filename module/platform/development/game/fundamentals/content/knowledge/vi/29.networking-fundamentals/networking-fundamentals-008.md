# Mô phỏng điều kiện mạng kém trong môi trường phát triển

> **Trọng tâm bài học:** thiết kế một bộ thử trong bộ nhớ có thể tái hiện độ trễ, thiếu cập nhật, bản sao và đảo thứ tự để kiểm chứng bảng điểm nhiều người qua đổi phiên và phục hồi. **Nguyên tắc cốt lõi:** mỗi tác động phải có định nghĩa, mỗi kết luận phải dùng đúng tập dữ liệu và mốc quan sát; số liệu của lịch ảo không thay thế phép đo transport, engine hay trải nghiệm thực tế.

## Mục tiêu học tập

1. Phân biệt độ trễ, dao động độ trễ, rơi thông điệp, bản sao và đảo thứ tự thành những biến thử khác nhau.
2. Lập lịch thông điệp bằng đồng hồ ảo và tái tạo cùng tình huống bằng dữ liệu đầu vào, phiên bản mô hình và seed.
3. Kiểm chứng rằng ảnh chụp cũ, bản sao và dữ liệu của phiên trước không ghi đè trạng thái mới.
4. Tính riêng số đã đến, số chưa đến hạn quan sát, số không đến trong hạn và số bị bộ mô phỏng chủ động loại.
5. Viết ca kiểm thử cho mất cập nhật ngắn hạn, phục hồi, đổi phiên và giới hạn bộ thử.
6. Phân định bằng chứng từ mô hình với các kiểm tra còn cần thực hiện trong engine và bản dựng thực tế.

## 1. Bối cảnh và phạm vi bài học

Một nguyên mẫu nhiều người có thể chạy trơn tru trên cùng máy nhưng cập nhật sai khi dữ liệu đến muộn, thiếu một lần, lặp lại hoặc đến khác thứ tự. Bài này xây dựng một phòng thử nhỏ để phát hiện các lỗi ấy trước khi gắn vào trò chơi thật. Tình huống là bảng điểm của một khu vườn hợp tác: phía nguồn phát những **ảnh chụp toàn bộ điểm đã xác nhận**, còn màn hình người chơi hiển thị bản mới nhất được chấp nhận.

Bạn nên biết đối tượng JavaScript, mảng, sắp xếp, thời gian mô phỏng và ý nghĩa của số thứ tự phiên bản. Mọi thời gian trong ví dụ tính bằng **mili giây (ms)**, xác suất cấu hình tính bằng **phần nghìn (‰)**. Không cần máy chủ, tài khoản hay kết nối Internet để chạy chương trình.

**Phạm vi an toàn:** chương trình chỉ đưa các đối tượng JavaScript vô hại qua một hàng đợi trong bộ nhớ. Không mở socket, không gửi dữ liệu ra mạng, không thay đổi giao diện mạng, không mô phỏng hành vi tấn công. Các tham số là dữ liệu giảng dạy, không đại diện cho một nhà mạng hay khu vực địa lý cụ thể.

### Vì sao không chỉ thử trên đường truyền hoàn hảo?

Nếu hai lần cập nhật liên tiếp luôn đến đúng thứ tự, phép gán thiếu kiểm tra số thứ tự cũng có vẻ đúng. Nếu mọi thông điệp chỉ đến một lần, phép cộng lại điểm từ bản sao chưa lộ lỗi. Nếu chưa từng đổi phiên khi thông điệp cũ còn chờ, một callback muộn có thể âm thầm ghi điểm của ván trước vào ván mới.

Một bộ thử có ích không chỉ làm chuyển động “giật hơn”. Nó biến những giả định đó thành các ca có kết quả mong đợi:

- Điểm đã xác nhận không lùi vì ảnh chụp có số thứ tự nhỏ hơn.
- Nhận hai bản của cùng ảnh chụp không nhân đôi tác dụng.
- Đổi phiên không giữ điểm cũ như thể đó là dữ liệu hợp lệ của phiên mới.
- Giao diện báo dữ liệu cũ khi quá hạn và tự hồi phục khi ảnh chụp mới đến.
- Bộ thử quá giới hạn phải báo lỗi rõ ràng, không âm thầm loại việc rồi tuyên bố ứng dụng vượt qua.

Các thuộc tính này phù hợp với nguyên mẫu gameplay và kiểm thử tính đúng. Chúng chưa đủ để kết luận trải nghiệm điều khiển tốt hoặc một bản dựng đã sẵn sàng phát hành.

## 2. Mô phỏng ở đâu, và đang đo cái gì?

### 2.1. Phân biệt ba lớp

| Lớp | Đối tượng được xử lý | Câu hỏi có thể trả lời |
|---|---|---|
| Logic ứng dụng | Ảnh chụp điểm, số phiên, số thứ tự | Ứng dụng xử lý dữ liệu cũ, thiếu hoặc lặp có đúng không? |
| Transport hoặc công cụ engine | Dữ liệu tại điểm mà engine cho phép giả lập | Cơ chế truyền, đồng bộ và timeout của bản dựng phản ứng thế nào? |
| Môi trường chạy thực tế | Bản dựng, thiết bị, mạng được phép thử | Độ trễ xử lý, hiệu năng và trải nghiệm người chơi thực tế ra sao? |

Ví dụ của bài ở **lớp logic ứng dụng**. Tên hàm `readPacket` chỉ là tên ngắn cho phong bì dữ liệu trong bài, không có nghĩa nó đọc gói IP hay datagram thực. Nó cũng không giả lập ngăn xếp TCP, UDP, điều khiển tắc nghẽn hoặc băng thông.

Điều này đặc biệt quan trọng khi chuyển sang engine. TCP cung cấp một luồng byte tin cậy, có thứ tự, chứ không tự tạo ranh giới ảnh chụp gameplay. Tự loại hoặc đảo các ảnh chụp **sau** khi transport tin cậy đã chuyển chúng cho ứng dụng không tương đương với mất gói TCP bên dưới. Tương tự, UDP không tự cung cấp đầy đủ các chính sách tin cậy, thứ tự và điều khiển tắc nghẽn mà game có thể cần. Xác định tầng chèn giả lập trước khi diễn giải kết quả. [RFC 9293](https://www.rfc-editor.org/rfc/rfc9293.html), [RFC 8085](https://www.rfc-editor.org/rfc/rfc8085.html).

### 2.2. Từ vựng và đơn vị

| Khái niệm | Định nghĩa trong bộ thử này | Điều không được suy diễn |
|---|---|---|
| Delay | Thời gian từ `sentMs` đến hạn giao một bản | Không phải RTT của cả lượt yêu cầu và phản hồi |
| Jitter cấu hình | Biên độ dao động nguyên quanh delay cơ sở | Không phải tên duy nhất cho mọi thống kê biến thiên độ trễ |
| Drop | Bộ thử không lập sự kiện giao cho bản gốc | Không phải mọi thông điệp “chưa thấy” đều đã rơi vĩnh viễn |
| Duplicate | Thêm một lần giao cùng nội dung, cùng định danh | Không phải một phiên bản dữ liệu mới |
| Reorder | Một bản gốc lần đầu đến sau bản có seq lớn hơn cùng phiên | Không đồng nghĩa mọi lần ứng dụng từ chối là do đảo thứ tự |
| Blackout | Không lập giao cho các lần gửi nằm trong khoảng quy định | Không phải đóng kết nối hay hủy mọi thông điệp đang bay |
| Deadline | Hạn hữu ích tính từ lúc nguồn phát | Không phải thời điểm chắc chắn biết nguyên nhân thất lạc |
| Horizon | Mốc cắt quan sát của báo cáo | Không mặc nhiên là thời điểm mọi sự kiện tương lai đã chạy |

Một phép đo trễ một chiều trong mạng thật phải quan tâm sai lệch đồng hồ. Ở đây nguồn và bộ nhận dùng chung một đồng hồ ảo nên `arrival - sentMs` có nghĩa chính xác trong mô hình; không được lấy cách trừ ấy sang hai máy độc lập rồi coi như đã xử lý đồng bộ thời gian. [RFC 7679](https://www.rfc-editor.org/info/rfc7679/).

### 2.3. Profile, kịch bản và tiêu chí đạt là ba thứ khác nhau

- **Profile** là tập tham số: delay cơ sở, biên jitter, tỷ lệ drop/duplicate, khoảng blackout, giới hạn sự kiện.
- **Kịch bản** xác định nguồn phát, phiên nào đang hoạt động, lúc lấy mẫu và các ghi đè có chủ ý cho từng thông điệp.
- **Tiêu chí đạt** là quan hệ cần giữ: không lùi phiên bản, không cộng đôi điểm, không dùng dữ liệu khác phiên, hạch toán số lượng đầy đủ và phục hồi được sau khoảng thiếu cập nhật.

Cùng profile không có nghĩa cùng kịch bản. Cùng seed cũng chưa đủ tái hiện nếu bạn đổi nguồn phát, phiên bản thuật toán lấy mẫu, quy tắc sắp xếp hoặc thời điểm cắt báo cáo.

## 3. Thiết kế một ma trận thử vừa đủ phân biệt nguyên nhân

Không bắt đầu bằng cách bật mọi loại nhiễu rồi chỉ nhìn màn hình. Hãy dựng đường cơ sở, thay từng biến và cuối cùng mới dùng ca kết hợp. Bảng dưới là đề xuất cho phòng thử của bài, **không phải ngưỡng chất lượng chung của mọi trò chơi**.

| Ca | Delay cơ sở / jitter | Drop / duplicate | Điều cần nhìn |
|---|---:|---:|---|
| Đường cơ sở | 0 / 0 ms | 0 / 0‰ | Kết quả gameplay đúng khi không có nhiễu |
| Trễ cố định | 80 / 0 ms | 0 / 0‰ | Tuổi dữ liệu tăng nhưng thứ tự được giữ với nguồn đều |
| Dao động riêng | 40 / 35 ms | 0 / 0‰ | Thông điệp mới có thể vượt thông điệp cũ |
| Thiếu cập nhật riêng | 30 / 0 ms | 180 / 0‰ | Ảnh chụp toàn phần tiếp theo có thể phục hồi |
| Lặp riêng | 30 / 0 ms | 0 / 1000‰ | Một bản gốc tạo hai lần giao, tác dụng không nhân đôi |
| Thiếu theo cụm | 30 / 0 ms | 0 / 0‰, thêm blackout | Giao diện cũ đi rồi phục hồi, không tự bịa điểm |
| Đổi phiên | Dùng ghi đè xác định | Theo fixture | Dữ liệu ván cũ đến muộn vẫn bị từ chối |
| Kết hợp nhiều seed | 40 / 35 ms | 180 / 270‰ | Bất biến vẫn đúng trên nhiều thứ tự giao |

Với một bản gốc không rơi, gọi:

- `B`: độ trễ cơ sở.
- `J`: biên jitter, với `0 <= J <= B`.
- `u`: mẫu nằm trong `[0,1)` của lane jitter.

Bộ thử chọn số nguyên `j = floor(u * (2 * J + 1)) - J`, rồi đặt hạn giao bản đầu là `sentMs + B + j`. Với `B=40, J=35`, độ trễ bản đầu nằm trong **5–75 ms**. Bản sao, nếu có, đến sau bản đầu 7 ms, nên miền của bản sao là **12–82 ms**.

Ràng buộc `J <= B` tránh độ trễ âm. Không dùng cách sinh giá trị âm rồi cắt tất cả về 0 mà không công bố, vì việc cắt thay đổi phân bố. Các lane có khóa riêng cho drop, jitter và duplicate giúp thay một yếu tố không làm tiêu thụ lệch chuỗi lấy mẫu của yếu tố khác. Hàm băm nhỏ ở dưới chỉ phục vụ tái lập bài thử; không phải nguồn ngẫu nhiên mật mã, không phải chứng minh các mẫu độc lập thống kê.

Tỷ lệ 180‰ không có nghĩa cứ 100 thông điệp phải mất đúng 18. Với một tập hữu hạn, số quan sát phụ thuộc seed và dữ liệu. Blackout lại là mất **tương quan theo khoảng thời gian**, khác với các quyết định drop lấy mẫu riêng lẻ. Chạy nhiều seed giúp mở rộng tình huống kiểm thử nhưng không biến mô hình thành mô tả chính xác một mạng thật.

Nếu cần mô phỏng hai chiều, hãy đặt tên và đo riêng chiều gửi lệnh và chiều trả ảnh chụp, với nguồn và cấu hình riêng. Đừng gọi delay một chiều là RTT; cũng đừng cộng thêm một lần profile trên mỗi lớp rồi quên mình đã nhân đôi tác động. Chương trình chính chỉ mô phỏng một chiều để việc hạch toán có thể kiểm tra bằng tay.

## 4. Kiến trúc: biến “mạng kém” thành một lịch sự kiện hữu hạn

```mermaid
flowchart TD
    A["Nguồn ảnh chụp và profile"] --> B["Kiểm tra miền giá trị và sao chép dữ liệu"]
    B --> C["Khóa phiên + seq; lane lấy mẫu có seed"]
    C --> D{"Gửi trong blackout hoặc bị drop?"}
    D -->|Có| E["Ghi sổ nguyên nhân; không tạo lịch giao"]
    D -->|Không| F["Tính due; có thể thêm bản sao"]
    F --> G{"Vượt trần sự kiện?"}
    G -->|Có| H["Dừng ca: HARNESS_EVENT_CAP"]
    G -->|Không| I["Sắp xếp hàng đợi theo due và khóa"]
    I --> J["Đồng hồ ảo: đổi phiên, giao dữ liệu, lấy mẫu"]
    J --> K["Bộ nhận kiểm tra epoch và seq"]
    K --> L["Trạng thái hiển thị, trace, bộ đếm"]
    E --> M["Báo cáo cùng cohort và deadline"]
    L --> M
    M --> N["Khẳng định bất biến và lưu fixture hồi quy"]
```

### 4.1. Định danh và trạng thái được phép thay đổi

Một bản gốc có bốn trường:

| Trường | Ví dụ | Vai trò |
|---|---|---|
| `epoch` | `e1` | Định danh lần chơi; không tái sử dụng trong cùng một lần chạy |
| `seq` | `4` | Phiên bản tăng trong lần chơi ấy |
| `sentMs` | `120` | Mốc phát trên đồng hồ ảo |
| `score` | `4` | Toàn bộ điểm đã xác nhận tại phiên bản đó |

`score` là **giá trị toàn phần**, không phải “cộng thêm 4”. Khi chấp nhận một ảnh chụp mới, bộ nhận gán điểm. Do đó một ảnh chụp bị thiếu không làm mất vĩnh viễn các phép cộng trước đó nếu ảnh tiếp theo đã chứa trạng thái đầy đủ. Chính sách này chỉ phù hợp với dữ liệu toàn phần; không được bỏ tùy tiện một sự kiện “thu hoạch một lần” rồi mong logic gán điểm giải quyết thay.

Khóa `epoch:seq` duy nhất ở nguồn. Hai bản sao cùng khóa có cùng dữ liệu. Nếu bộ nhận thấy cùng seq nhưng nội dung khác, nó ghi `conflict` và giữ bản đã nhận, không tùy tiện ghi đè. Đây là xử lý nhất quán dữ liệu trong fixture, **không phải cơ chế xác thực hay chống gian lận**.

### 4.2. Thứ tự khi cùng mốc thời gian

Lịch tổng hợp dùng ba mức ưu tiên tại cùng một ms:

1. Chuyển sang phiên mới.
2. Giao thông điệp đến hạn, sắp theo khóa và số bản sao nếu còn trùng mốc.
3. Lấy mẫu trạng thái hiển thị.

Nhờ vậy, một thông điệp của phiên cũ đến đúng lúc đổi phiên bị từ chối. Kết quả không phụ thuộc thứ tự ngẫu nhiên của callback trong lần chạy. Quy tắc này là **quyết định thiết kế được công bố**, không phải khẳng định mọi engine xử lý sự kiện cùng mốc như vậy.

### 4.3. Đồng hồ ảo không phải hiệu năng luồng chính

`polls` cho biết những lần bộ thử được phục vụ. Khi được gọi tại 421 ms, nó vẫn xử lý các sự kiện quá hạn theo **mốc due ảo**, không gán tất cả thời gian nhận thành 421. Nhờ đó thay cách chia frame không làm đổi trace, một tính chất thuận tiện cho kiểm thử logic.

Đổi lại, mô hình này **không đo được một frame bị treo hoặc event loop bị nghẽn**. Trong tích hợp thật, hãy ghi riêng hạn giao dự kiến, thời điểm hàng đợi được phục vụ và thời điểm gameplay xử lý. Không kết luận “không có ảnh hưởng của hitch” chỉ vì các ca virtual-time giống nhau.

### 4.4. Giới hạn để bộ thử tự bảo vệ

Mỗi ca nhận tối đa 256 bản gốc, tối đa 512 sự kiện giao theo cấu hình, 16 khoảng blackout và timeline hữu hạn. `maxEvents` là **trần tổng số bản giao được lập lịch cho cả ca**, không phải dung lượng hàng đợi đang hoạt động theo thời gian. Vượt trần sẽ ném lỗi trước khi trả một plan; không có kết quả một phần được coi là ca đạt.

Nếu muốn nghiên cứu hàng đợi có dung lượng tức thời hoặc áp lực băng thông, bạn cần một mô hình khác với hàng chờ phục vụ và chính sách tràn được định nghĩa. Không đổi tên trần của harness thành “packet loss” để che việc thử sai tải.

## 5. Sản phẩm mẫu: bảng điểm khu vườn qua suy giảm và phục hồi

Ca xác định dùng seed 17, delay mặc định 30 ms, không jitter hay drop ngẫu nhiên, bản sao cách nhau 7 ms, blackout gửi `[150,230)` và ngưỡng cũ 120 ms. Dấu ngoặc có nghĩa **150 thuộc khoảng, 230 không thuộc khoảng**.

| Khóa | Gửi lúc | Điểm toàn phần | Ghi đè hoặc kết quả lập lịch |
|---|---:|---:|---|
| e1:1 | 0 | 1 | Trễ 90 → đến 90 |
| e1:2 | 40 | 2 | Trễ 10 → đến 50 |
| e1:3 | 80 | 3 | Drop có chủ ý |
| e1:4 | 120 | 4 | Trễ 160 → đến 280 |
| e1:5 | 160 | 5 | Blackout → không giao |
| e1:6 | 200 | 6 | Blackout → không giao |
| e2:1 | 240 | 10 | Trễ 30, thêm bản sao → đến 270 và 277 |
| e2:2 | 280 | 11 | Trễ 5 → đến 285 |
| e2:3 | 320 | 12 | Trễ 180 → đến 500 |
| e2:4 | 440 | 13 | Trễ 10 → đến 450 |

Chuyển từ `e1` sang `e2` tại 240 ms. Khi ấy hàng đợi vẫn có `e1:4`, vì blackout chỉ xét lúc phát chứ không xóa dữ liệu đang chờ. Ghi đè `drop:false`, nếu được đặt cho một lần gửi nằm trong blackout, cũng không thắng blackout: quy tắc ưu tiên đã được định nghĩa trong `build`.

Trước khi chạy, dự đoán:

- Lúc 50, chấp nhận e1:2; lúc 90, e1:1 đến sau nhưng không làm điểm lùi từ 2 về 1.
- Lúc 240, màn hình phiên mới chưa có dữ liệu, không mang điểm phiên cũ sang.
- Lúc 270, điểm phiên mới là 10; bản sao lúc 277 không cộng thêm.
- Lúc 280, e1:4 là dữ liệu khác phiên, mặc dù seq của nó lớn.
- Lúc 420, bản e2:2 đã 140 ms tuổi nguồn, nên hiển thị `STALE` và giữ điểm 11.
- Lúc 450, e2:4 phục hồi hiển thị với điểm 13; lúc 500, e2:3 không được kéo điểm lùi về 12.

Đây là fallback tối thiểu: hiển thị trạng thái cũ rõ ràng và giữ giá trị đã xác nhận, không tự dự đoán thu hoạch. Với gameplay nhạy cảm thời gian, bạn cần thiết kế riêng cách giảm điều khiển, yêu cầu đồng bộ lại hoặc thông báo chờ. Không khóa mọi thao tác chỉ vì một timeout chung mà chưa xét mục tiêu của trò chơi.

**Sản phẩm bàn giao của ca này:** chương trình tự chứa ở mục 6 nhận đủ mười ảnh chụp và profile phía trên, tạo lịch hữu hạn, chạy bộ nhận rồi in JSON gồm hai báo cáo, bốn mẫu hiển thị và bộ đếm quyết định. Đầu ra hoàn chỉnh ở mục 7 phải có điểm cuối e2 bằng 13, chuỗi trạng thái NO_DATA → STALE → FRESH và hai đẳng thức hạch toán đúng ở từng mốc cắt. Chương trình sai bất kỳ assertion nào không được coi là sản phẩm đạt.

Ba lựa chọn thiết kế cần giải thích khi nghiệm thu:

1. **Ảnh chụp toàn phần thay cho cộng dồn:** một cập nhật bị thiếu có thể được bản mới thay thế, còn bản sao không được nhân đôi điểm. Đây là lý do không dùng cùng bộ nhận cho sự kiện thu hoạch có tác dụng một lần.
2. **Epoch đi cùng seq:** seq chỉ so sánh trong đúng lần chơi; đổi epoch xóa view, nên ảnh chụp ván trước còn trong hàng đợi không được lấn dữ liệu ván mới. Quy tắc switch trước packet giải quyết cả trường hợp cùng mốc.
3. **Tách lịch giao, quyết định nhận và phép đo:** harness biết bản bị loại nhưng client không biết; đếm riêng các góc nhìn ngăn kết luận nhầm từ pending hoặc từ một p95 chỉ tính bản đã đến. Đầu vào cố định và lane theo khóa giúp thu nhỏ lỗi rồi chạy lại.

**Nhánh ngoại lệ phải giữ:** tại 240 ms phiên e2 chưa nhận ảnh chụp nên hiển thị NO_DATA, không bịa điểm 0; tại 420 ms giữ điểm 11 nhưng báo STALE, rồi phục hồi về điểm 13 khi bản mới tới. Nếu số lần giao cần lập vượt maxEvents thì build phải ném HARNESS_EVENT_CAP và hủy ca, không âm thầm tạo kết quả một phần. Đó là giới hạn của bộ thử, không phải bằng chứng mất thông điệp của ứng dụng.

## 6. Chương trình JavaScript tự chứa

Lưu khối dưới thành `network-sandbox.cjs` trên máy học tập có Node.js hỗ trợ `node:assert/strict`, rồi chạy `node network-sandbox.cjs`. Tên tệp chỉ là gợi ý cho người học; chương trình không tự tạo tệp hay truy cập mạng. Không cần cài thư viện bên thứ ba.

Chương trình gồm mô hình, fixture, kiểm thử biên và 128 ca seed. Bất kỳ khẳng định sai nào sẽ làm tiến trình thất bại. Số lượng assertion lớn không đồng nghĩa đã phủ hết mọi tình huống thực tế; đó chỉ là kiểm tra thực thi của đúng mô hình này.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function ok(value, note) { checks++; assert.ok(value, note); }
function eq(a, b, note) { checks++; assert.deepEqual(a, b, note); }
function bad(fn) { checks++; assert.throws(fn); }
function integer(v, lo, hi, name) {
  if (!Number.isSafeInteger(v) || v < lo || v > hi) throw Error(name);
  return v;
}
function epoch(v) {
  if (typeof v !== "string" || !/^[a-z][a-z0-9-]{0,15}$/.test(v))
    throw Error("epoch");
  return v;
}
function readPacket(p) {
  if (!p || typeof p !== "object" || Array.isArray(p) ||
      Object.keys(p).sort().join(",") !== "epoch,score,sentMs,seq")
    throw Error("packet shape");
  return Object.freeze({
    epoch: epoch(p.epoch),
    seq: integer(p.seq, 1, 1000000, "seq"),
    sentMs: integer(p.sentMs, 0, 1000000, "sentMs"),
    score: integer(p.score, 0, 1000000, "score")
  });
}
const keyOf = p => p.epoch + ":" + p.seq;
function cmp(a, b) { return a < b ? -1 : a > b ? 1 : 0; }
// Hash/keyed noise for reproducible toy tests, NOT security/statistical proof.
function noise(seed, key, lane) {
  const text = JSON.stringify([seed, key, lane]);
  let x = 2166136261;
  for (let i = 0; i < text.length; i++)
    x = Math.imul(x ^ text.charCodeAt(i), 16777619) >>> 0;
  x ^= x >>> 16;
  x = Math.imul(x, 0x7feb352d) >>> 0;
  x ^= x >>> 15;
  return (x >>> 0) / 4294967296;
}
function readProfile(p) {
  if (!p || typeof p !== "object") throw Error("profile");
  const delayMs = integer(p.delayMs, 0, 10000, "delay");
  const jitterMs = integer(p.jitterMs, 0, delayMs, "jitter<=delay");
  const dropPermille = integer(p.dropPermille, 0, 1000, "drop");
  const duplicatePermille = integer(p.duplicatePermille, 0, 1000, "dup");
  const duplicateGapMs = integer(p.duplicateGapMs, 1, 1000, "dup gap");
  const maxEvents = integer(p.maxEvents, 1, 512, "event cap");
  const cuts = p.blackouts ?? [];
  if (!Array.isArray(cuts) || cuts.length > 16) throw Error("blackouts");
  const blackouts = cuts.map(x => {
    if (!Array.isArray(x) || x.length !== 2) throw Error("blackout shape");
    const a = integer(x[0], 0, 1000000, "blackout start");
    const b = integer(x[1], a + 1, 1000001, "blackout end");
    return Object.freeze([a, b]);
  });
  blackouts.sort((a, b) => a[0] - b[0]);
  for (let i = 1; i < blackouts.length; i++)
    if (blackouts[i][0] < blackouts[i - 1][1]) throw Error("overlap");
  return Object.freeze({
    delayMs, jitterMs, dropPermille, duplicatePermille,
    duplicateGapMs, maxEvents, blackouts: Object.freeze(blackouts)
  });
}
function build(packets, profile, seed, script = {}) {
  integer(seed, 0, 0xffffffff, "seed");
  const cfg = readProfile(profile);
  if (!Array.isArray(packets) || packets.length > 256) throw Error("source cap");
  const source = packets.map(readPacket).sort(
    (a, b) => a.sentMs - b.sentMs || cmp(keyOf(a), keyOf(b))
  );
  const keys = new Set(source.map(keyOf));
  if (keys.size !== source.length) throw Error("duplicate source identity");
  if (!script || typeof script !== "object" || Array.isArray(script))
    throw Error("script");
  const overrides = new Map();
  for (const [key, o] of Object.entries(script)) {
    if (!keys.has(key) || !o || typeof o !== "object" || Array.isArray(o))
      throw Error("script key");
    if (Object.keys(o).some(k => !["delayMs", "drop", "duplicate"].includes(k)))
      throw Error("script field");
    if (o.drop !== undefined && typeof o.drop !== "boolean") throw Error("drop");
    if (o.duplicate !== undefined && typeof o.duplicate !== "boolean")
      throw Error("duplicate");
    if (o.delayMs !== undefined) integer(o.delayMs, 0, 20000, "script delay");
    overrides.set(key, { ...o });
  }
  const rows = [], events = [];
  for (const p of source) {
    const key = keyOf(p), o = overrides.get(key) ?? {};
    const inBlackout = cfg.blackouts.some(([a, b]) => a <= p.sentMs && p.sentMs < b);
    const sampledDrop = noise(seed, key, "drop") * 1000 < cfg.dropPermille;
    const reason = inBlackout ? "blackout" :
      (o.drop ?? sampledDrop) ? "drop" : null;
    if (reason) {
      rows.push(Object.freeze({ p, reason, copies: 0 }));
      continue;
    }
    const jitter = Math.floor(noise(seed, key, "jitter") *
      (2 * cfg.jitterMs + 1)) - cfg.jitterMs;
    const delay = o.delayMs ?? cfg.delayMs + jitter;
    const duplicate = o.duplicate ??
      (noise(seed, key, "duplicate") * 1000 < cfg.duplicatePermille);
    const copies = duplicate ? 2 : 1;
    if (events.length + copies > cfg.maxEvents) throw Error("HARNESS_EVENT_CAP");
    rows.push(Object.freeze({ p, reason: null, copies }));
    for (let copy = 0; copy < copies; copy++) {
      events.push(Object.freeze({
        at: p.sentMs + delay + copy * cfg.duplicateGapMs, copy, key, p
      }));
    }
  }
  events.sort((a, b) => a.at - b.at || cmp(a.key, b.key) || a.copy - b.copy);
  return Object.freeze({
    version: "garden-impairment-v1", seed, cfg,
    rows: Object.freeze(rows), events: Object.freeze(events)
  });
}
class Receiver {
  constructor(activeEpoch, staleAfterMs) {
    this.activeEpoch = epoch(activeEpoch);
    this.staleAfterMs = integer(staleAfterMs, 1, 10000, "stale threshold");
    this.last = null;
    this.count = { accepted: 0, duplicate: 0, stale: 0, oldEpoch: 0, conflict: 0 };
  }
  switchEpoch(next) { this.activeEpoch = epoch(next); this.last = null; }
  ingest(raw, at) {
    const p = readPacket(raw);
    integer(at, p.sentMs, 1021000, "arrival");
    let verdict;
    if (p.epoch !== this.activeEpoch) verdict = "oldEpoch";
    else if (this.last && p.seq < this.last.seq) verdict = "stale";
    else if (this.last && p.seq === this.last.seq) {
      verdict = p.score === this.last.score && p.sentMs === this.last.sentMs
        ? "duplicate" : "conflict";
    } else {
      verdict = "accepted";
      this.last = p;
    }
    this.count[verdict]++;
    return verdict;
  }
  view(now) {
    if (!this.last) return { epoch: this.activeEpoch, seq: 0, score: null,
      ageMs: null, status: "NO_DATA" };
    integer(now, this.last.sentMs, 1021000, "view time");
    const ageMs = now - this.last.sentMs;
    return { epoch: this.activeEpoch, seq: this.last.seq, score: this.last.score,
      ageMs, status: ageMs >= this.staleAfterMs ? "STALE" : "FRESH" };
  }
}
function nearestRank95(values) {
  if (!values.length) return null;
  const v = [...values].sort((a, b) => a - b);
  return v[Math.ceil(0.95 * v.length) - 1];
}
function measure(plan, horizon, deadlineMs) {
  integer(horizon, 0, 1021000, "horizon");
  integer(deadlineMs, 0, 10000, "deadline");
  const rows = plan.rows.filter(r => r.p.sentMs <= horizon);
  const eligibleKeys = new Set(rows.map(r => keyOf(r.p)));
  const arrivals = plan.events.filter(e => e.at <= horizon && eligibleKeys.has(e.key));
  const first = new Map();
  let reorderFirst = 0;
  const high = new Map();
  for (const e of arrivals) {
    if (first.has(e.key)) continue;
    first.set(e.key, e);
    const prev = high.get(e.p.epoch) ?? 0;
    if (e.p.seq < prev) reorderFirst++;
    high.set(e.p.epoch, Math.max(prev, e.p.seq));
  }
  const mature = rows.filter(r => r.p.sentMs + deadlineMs <= horizon);
  const timely = mature.filter(r => {
    const e = first.get(keyOf(r.p));
    return e && e.at <= r.p.sentMs + deadlineMs;
  }).length;
  const delays = [...first.values()].map(e => e.at - e.p.sentMs);
  const injectedDrops = rows.filter(r => r.reason !== null).length;
  const pending = rows.filter(r => !r.reason && !first.has(keyOf(r.p))).length;
  return {
    originalsSent: rows.length, injectedDrops,
    uniqueArrived: first.size, copiesArrived: arrivals.length,
    duplicateCopies: arrivals.length - first.size, pending,
    mature: mature.length, timely, notWithinDeadline: mature.length - timely,
    reorderFirst, p95FirstDelayMs: nearestRank95(delays)
  };
}
function run(plan, { horizon, probes = [], switches = [], polls = [],
                     initialEpoch = "e1", staleAfterMs = 120 }) {
  integer(horizon, 0, 1021000, "horizon");
  if (probes.length > 64 || switches.length > 16 || polls.length > 2048)
    throw Error("timeline cap");
  const receiver = new Receiver(initialEpoch, staleAfterMs);
  const known = new Set([initialEpoch]);
  const timeline = plan.events.filter(e => e.at <= horizon)
    .map(e => ({ at: e.at, priority: 1, key: e.key, copy: e.copy, kind: "packet", e }));
  let priorSwitch = -1;
  for (const x of switches) {
    integer(x.at, 0, horizon, "switch at");
    epoch(x.epoch);
    if (x.at <= priorSwitch || known.has(x.epoch)) throw Error("switch order/identity");
    priorSwitch = x.at;
    known.add(x.epoch);
    timeline.push({ at: x.at, priority: 0, key: "", copy: 0, kind: "switch", x });
  }
  const distinctProbes = new Set();
  for (const at of probes) {
    integer(at, 0, horizon, "probe");
    if (distinctProbes.has(at)) throw Error("duplicate probe");
    distinctProbes.add(at);
    timeline.push({ at, priority: 2, key: "", copy: 0, kind: "probe" });
  }
  timeline.sort((a, b) => a.at - b.at || a.priority - b.priority ||
    cmp(a.key, b.key) || a.copy - b.copy);
  let priorPoll = -1;
  for (const at of polls) {
    integer(at, 0, horizon, "poll");
    if (at <= priorPoll) throw Error("poll order");
    priorPoll = at;
  }
  const samples = [], decisions = [];
  let index = 0;
  function pump(now) {
    while (index < timeline.length && timeline[index].at <= now) {
      const item = timeline[index++];
      if (item.kind === "switch") receiver.switchEpoch(item.x.epoch);
      if (item.kind === "packet") decisions.push({
        at: item.at, key: item.key,
        verdict: receiver.ingest(item.e.p, item.at)
      });
      if (item.kind === "probe") samples.push({ at: item.at, ...receiver.view(item.at) });
    }
  }
  // All events execute at VIRTUAL due time, not at the service-frame wall time.
  for (const at of [...polls, horizon]) pump(at);
  return { final: receiver.view(horizon), samples, decisions, count: { ...receiver.count } };
}
const base = { delayMs: 30, jitterMs: 0, dropPermille: 0,
  duplicatePermille: 0, duplicateGapMs: 7, maxEvents: 128, blackouts: [] };
const packet = (e, s, t, score) => ({ epoch: e, seq: s, sentMs: t, score });
const source = [
  packet("e1",1,0,1), packet("e1",2,40,2), packet("e1",3,80,3),
  packet("e1",4,120,4), packet("e1",5,160,5), packet("e1",6,200,6),
  packet("e2",1,240,10), packet("e2",2,280,11), packet("e2",3,320,12),
  packet("e2",4,440,13)
];
const script = {
  "e1:1": { delayMs: 90 }, "e1:2": { delayMs: 10 },
  "e1:3": { drop: true }, "e1:4": { delayMs: 160 },
  "e2:1": { delayMs: 30, duplicate: true },
  "e2:2": { delayMs: 5 }, "e2:3": { delayMs: 180 }, "e2:4": { delayMs: 10 }
};
const mainPlan = build(source, { ...base, blackouts: [[150,230]] }, 17, script);
const options = { horizon: 520, switches: [{ at: 240, epoch: "e2" }],
  probes: [240,420,460,520], polls: [60,245,421,490] };
const result = run(mainPlan, options);
eq(result.samples.map(x => [x.at,x.seq,x.score,x.status]), [
  [240,0,null,"NO_DATA"], [420,2,11,"STALE"],
  [460,4,13,"FRESH"], [520,4,13,"FRESH"]
]);
eq(result.count, { accepted:4, duplicate:1, stale:2, oldEpoch:1, conflict:0 });
eq(measure(mainPlan,420,100), {
  originalsSent:9, injectedDrops:3, uniqueArrived:5, copiesArrived:6,
  duplicateCopies:1, pending:1, mature:9, timely:4, notWithinDeadline:5,
  reorderFirst:1, p95FirstDelayMs:160
});
eq(measure(mainPlan,520,100), {
  originalsSent:10, injectedDrops:3, uniqueArrived:7, copiesArrived:8,
  duplicateCopies:1, pending:0, mature:9, timely:4, notWithinDeadline:5,
  reorderFirst:2, p95FirstDelayMs:180
});
eq(run(mainPlan,{...options,polls:[]}),result);
eq(build([...source].reverse(),{...base,blackouts:[[150,230]]},17,script),mainPlan);
const perfect = build([packet("e1",1,0,2),packet("e1",2,20,4)], {...base,delayMs:0},0);
eq(run(perfect,{horizon:20}).final.score,4);
const allDrop = build(source,{...base,dropPermille:1000},0);
eq(allDrop.events.length,0);
eq(run(allDrop,{horizon:520}).final.status,"NO_DATA");
eq(measure(allDrop,520,100).p95FirstDelayMs,null);
const exact = build([packet("e1",1,0,1)],{...base,delayMs:100},0);
eq(measure(exact,99,100).mature,0);
eq(measure(exact,100,100).timely,1);
eq(run(exact,{horizon:120}).final.status,"STALE");
const boundary = build([packet("e1",1,149,1),packet("e1",2,150,2),
  packet("e1",3,229,3),packet("e1",4,230,4)],
  {...base,blackouts:[[150,230]]},0);
eq(boundary.rows.map(x=>x.reason),[null,"blackout","blackout",null]);
const sameTime = build([packet("e1",1,0,1),packet("e2",1,0,10)],
  {...base,delayMs:10},0);
eq(run(sameTime,{horizon:10,switches:[{at:10,epoch:"e2"}]}).count.oldEpoch,1);
const dup = build([packet("e1",1,0,5)],{...base,duplicatePermille:1000},0);
eq(run(dup,{horizon:40}).count,{accepted:1,duplicate:1,stale:0,oldEpoch:0,conflict:0});
const r = new Receiver("e1",120);
eq(r.ingest(packet("e1",1,0,3),0),"accepted");
eq(r.ingest(packet("e1",1,0,4),0),"conflict");
eq(r.view(0).score,3);
const mutable = [packet("e1",1,0,7)];
const captured = build(mutable,base,0);
mutable[0].score = 999;
eq(run(captured,{horizon:40}).final.score,7);
bad(()=>build([packet("e1",1,0,1),packet("e1",1,1,2)],base,0));
bad(()=>build(source,{...base,jitterMs:31},0));
bad(()=>build(source,{...base,maxEvents:1},0));
bad(()=>build(source,base,0,{"unknown:1":{drop:true}}));
bad(()=>build(source,base,0,{"e1:1":{drop:"yes"}}));
bad(()=>build(source,{...base,blackouts:[[0,10],[9,20]]},0));
bad(()=>run(perfect,{horizon:30,polls:[20,10]}));
bad(()=>run(perfect,{horizon:30,switches:[{at:10,epoch:"e1"}]}));
bad(()=>readPacket({...packet("e1",1,0,1),extra:3}));
for (let seed = 0; seed < 128; seed++) {
  const src = Array.from({length:32},(_,i)=>packet("e1",i+1,i*10,i+1));
  const profile = {...base,delayMs:40,jitterMs:35,dropPermille:180,
    duplicatePermille:270,blackouts:[[100,140]]};
  const plan = build(src,profile,seed);
  eq(plan,build(src,profile,seed));
  eq(plan,build([...src].reverse(),profile,seed));
  const a = run(plan,{horizon:500,probes:[90,200,500],polls:[]});
  const b = run(plan,{horizon:500,probes:[90,200,500],polls:[33,97,201,499]});
  eq(a,b);
  let maxSeq=0;
  for (const d of a.decisions) {
    const seq=Number(d.key.split(":")[1]);
    if(d.verdict==="accepted") { ok(seq>maxSeq); maxSeq=seq; }
  }
  eq(a.final.seq,maxSeq);
  const m=measure(plan,500,100);
  eq(m.injectedDrops+m.uniqueArrived+m.pending,m.originalsSent);
  eq(m.uniqueArrived+m.duplicateCopies,m.copiesArrived);
  ok(m.timely<=m.mature && m.mature<=m.originalsSent);
  for(const e of plan.events) {
    ok(e.at>=e.p.sentMs);
    ok(e.at-e.p.sentMs<=82); // 40+35+one duplicate gap 7
  }
}
const tests = checks;
console.log(JSON.stringify({ tests, at420:measure(mainPlan,420,100),
  at520:measure(mainPlan,520,100), samples:result.samples,
  receiver:result.count },null,2));

```

## 7. Đọc kết quả mà không nhầm “rơi”, “muộn” và “bị từ chối”

### 7.1. Kết quả mong đợi

Chương trình in `tests: 10199`, hai báo cáo, bốn mẫu giao diện và bộ đếm nhận. Các giá trị quan trọng:

| Trường | Cắt tại 420 ms | Cắt tại 520 ms |
|---|---:|---:|
| originalsSent | 9 | 10 |
| injectedDrops | 3 | 3 |
| uniqueArrived | 5 | 7 |
| copiesArrived | 6 | 8 |
| duplicateCopies | 1 | 1 |
| pending | 1 | 0 |
| mature, với hạn 100 ms | 9 | 9 |
| timely | 4 | 4 |
| notWithinDeadline | 5 | 5 |
| reorderFirst | 1 | 2 |
| p95FirstDelayMs | 160 | 180 |

Bốn mẫu trạng thái:

| Lấy mẫu lúc | Phiên / seq | Điểm | Tuổi nguồn | Trạng thái |
|---|---|---:|---:|---|
| 240 | e2 / 0 | null | null | NO_DATA |
| 420 | e2 / 2 | 11 | 140 ms | STALE |
| 460 | e2 / 4 | 13 | 20 ms | FRESH |
| 520 | e2 / 4 | 13 | 80 ms | FRESH |

`NO_DATA` khác điểm 0. Nó nói chưa có ảnh chụp được chấp nhận cho phiên hiện tại, chứ không kết luận phiên mới có điểm bằng không. Tương tự, `STALE` là trạng thái tuổi dữ liệu theo quy tắc bài học, **không chứng minh transport đã ngắt**. Nếu dữ liệu mới tới nhưng bản thân đã quá cũ tại thời điểm xử lý, nó vẫn có thể được chấp nhận theo seq và ngay lập tức hiển thị `STALE`.

### 7.2. Cohort phải nhất quán với mốc cắt

Tại 420 ms, bản e2:4 chưa được phát vì `sentMs=440`; không đưa nó vào mẫu số 9 bản gốc đã phát. Trong 9 bản ấy:

- 3 bản được bộ thử chủ động loại: e1:3, e1:5, e1:6.
- 5 bản đã đến ít nhất một lần: e1:1, e1:2, e1:4, e2:1, e2:2.
- 1 bản chưa đến: e2:3 đã phát tại 320 nhưng dự kiến đến 500.

Vì thế **9 = 3 + 5 + 1**. Có 6 lần giao vì e2:1 tới hai lần: **6 = 5 + 1 bản sao**. Đây là hai đẳng thức khác nhau, một theo bản gốc, một theo lần giao. Không chia số bản sao cho số gói nguồn rồi gọi kết quả là xác suất delivery độc lập.

`pending` trong báo cáo là số bản gốc chưa có lần đến đầu tiên và chưa bị plan loại, không phải số sự kiện còn trong hàng đợi. Một bản đã đến lần đầu nhưng bản sao còn chờ không nằm trong `pending`.

Tại 520 ms, cả 10 bản đã phát; không còn bản đã lập lịch nào chờ lần đến đầu tiên. Tuy nhiên `pending=0` **không** có nghĩa tất cả bản gốc đều được giao. Ba bản bị loại vẫn không được giao: **10 = 3 + 7 + 0**.

### 7.3. Tại sao 520 ms vẫn chỉ có 9 bản đủ hạn?

Hạn hữu ích là 100 ms. Chỉ những bản có `sentMs + 100 <= horizon` mới đủ thời gian để kết luận về hạn:

- Tại 420 ms, e2:3 gửi 320 vừa đủ hạn; nó chưa tới nên tính là không đến trong hạn.
- Tại 520 ms, e2:4 đã đến lúc 450 nhưng hạn của nó là 540; nó **chưa nằm trong cohort mature**. Không đưa nó vào tử số timely trong khi mẫu số lại bỏ nó.
- Cả hai báo cáo có 9 bản mature, trong đó 4 bản đến đúng hoặc trước hạn, 5 bản không đến trong hạn.

Năm bản không đến trong hạn gồm ba bản bị bộ thử loại và hai bản đến muộn: e1:4, e2:3. Các nhóm này có quan hệ bao hàm; không cộng `injectedDrops + notWithinDeadline` để tạo một tổng “lỗi mạng”. Việc định nghĩa thời hạn quan sát cũng quan trọng trong đo mất gói thực; một lần chưa quan sát thấy trước hạn không tự tiết lộ cơ chế gây ra. [RFC 2680](https://www.rfc-editor.org/rfc/rfc2680.html).

Đến **đúng deadline** vẫn được tính timely. Ngược lại, trạng thái giao diện dùng điều kiện tuổi **lớn hơn hoặc bằng** 120 ms là STALE. Hai phép so sánh khác nhau vì chúng phục vụ hai quy tắc khác nhau, không phải lỗi làm tròn.

### 7.4. Sổ của harness và tri thức của người chơi

`injectedDrops` đọc được vì bộ thử giữ toàn bộ quyết định lập lịch. Một client trong game thật không có “sổ trời” để biết dữ liệu chưa tới là đã rơi, đang chậm, chưa được nguồn phát hay bị chặn ở một tầng khác. Vì thế không nên đưa trực tiếp thông báo “mất 3 gói” cho người dùng chỉ từ việc thiếu cập nhật.

Tách ba góc nhìn khi ghi log:

1. **Harness biết:** đã chủ động loại bản nào, dự kiến giao bản nào, áp dụng profile nào.
2. **Bộ nhận quan sát:** đã nhận những bản nào vào những mốc nào, chấp nhận hay từ chối.
3. **Giao diện quyết định:** chưa có dữ liệu, dữ liệu còn mới hoặc đã cũ theo mục tiêu sản phẩm.

Ba góc nhìn hỗ trợ chẩn đoán nhưng không được tráo đổi cho nhau. Khi chạy engine mà thiếu log nguồn, hãy dùng mô tả “không quan sát thấy trong 100 ms”, đừng đoán nguyên nhân.

### 7.5. Đảo thứ tự và từ chối là hai phép đếm riêng

`reorderFirst` xét **lần đến đầu tiên của mỗi bản gốc**, theo từng epoch. Nó tăng khi seq thấp hơn seq cao nhất đã thấy trước đó trong cùng epoch:

- e1:2 tới trước e1:1 → một lần đảo thứ tự.
- e2:4 tới trước e2:3 → một lần nữa vào báo cáo 520 ms.
- Bản sao e2:1 không làm tăng số đảo thứ tự.

Đây là chỉ số chẩn đoán đơn giản do bài định nghĩa, không phải triển khai đầy đủ mọi phép đo trong RFC về reordering. Khi so công cụ, hãy so cả định nghĩa, không chỉ tên chỉ số. [RFC 4737](https://www.rfc-editor.org/rfc/rfc4737.html).

Bộ nhận cuối ca có:

- `accepted=4`: e1:2, e2:1, e2:2, e2:4.
- `duplicate=1`: bản sao e2:1.
- `stale=2`: e1:1 và e2:3.
- `oldEpoch=1`: e1:4.
- `conflict=0`.

Tổng là 8 lần giao. Một bản sao tới sau khi bộ nhận đã tiến lên seq lớn hơn sẽ được bộ nhận xếp `stale`, không còn là `duplicate` theo quy tắc của bộ nhận. Sổ truyền vẫn biết nó là bản sao của một bản gốc. Vì vậy đừng mong `receiver.count.duplicate` luôn bằng `duplicateCopies`.

### 7.6. p95 không che được các bản chưa tới

`p95FirstDelayMs` dùng nearest-rank: sắp độ trễ của các lần đến đầu tiên, lấy phần tử thứ `ceil(0.95 * n)` với chỉ số đếm từ 1. Không có lần đến nào thì trả `null`, không phải 0 ms.

Tại 420 ms, năm độ trễ đã thấy là 10, 90, 160, 30, 5 ms; sắp lại thành 5, 10, 30, 90, 160, nên p95 là 160. Tại 520 ms, thêm độ trễ 10 và 180, p95 là 180. Việc p95 tăng khi quan sát lâu hơn không có nghĩa cấu hình vừa tệ đi; một bản chậm đã đủ thời gian xuất hiện.

Thống kê này **có điều kiện trên các bản đã đến**, và có thể bị lệch vì mốc cắt. Một profile loại gần hết dữ liệu có thể có p95 nhỏ trên số ít bản sống sót. Luôn đặt cạnh nó `originalsSent`, `injectedDrops`, `pending`, `mature` và `notWithinDeadline`. Với bộ thử ngẫu nhiên, ghi cả số mẫu và tập seed; đừng so hai p95 có cohort khác nhau như thể đó là cùng phép đo.

“Jitter 35 ms” trong cấu hình là biên của cơ chế phát độ trễ ở bài. Một công cụ khác có thể dùng phân phối hoặc phép đo biến thiên khác. Chỉ số biến thiên độ trễ cần công bố cách tính và tham chiếu thời gian, không thể suy ra toàn bộ từ một nhãn “jitter”. [RFC 5481](https://www.rfc-editor.org/info/rfc5481/).

## 8. Từ mô hình thuần sang engine mà không đánh đồng các lớp

### 8.1. Trình tự tích hợp đề xuất

1. **Giữ bộ thử logic thuần làm hồi quy.** Nó chạy nhanh, cô lập quy tắc epoch/seq và tạo trace dễ kiểm bằng tay.
2. **Chọn một điểm chèn trong bản dựng phát triển.** Ghi rõ là trước gửi, sau nhận, hay tại công cụ transport của engine. Chỉ dùng môi trường bạn được phép thử.
3. **Ghi hướng tác động.** Một chiều nhận ảnh chụp không thay thế cho ca cả chiều gửi lệnh lẫn chiều nhận.
4. **Đặt profile đường cơ sở trước.** Kiểm tra rằng tắt giả lập thật sự không còn độ trễ phụ do adapter hoặc công cụ khác.
5. **Chạy từng tác động riêng.** Trễ cố định, dao động, drop, rồi các ca kết hợp và phục hồi.
6. **Đối chiếu gameplay, log và cảm nhận.** Kiểm thử logic có thể đạt trong khi camera hoặc giao diện vẫn gây khó chịu.
7. **Tách chi phí cục bộ.** Đo thời gian serialize, hàng đợi xử lý, frame và render nếu công cụ hỗ trợ. Không quy hết cho mạng.
8. **Trả cấu hình về bình thường và xác nhận.** Không để profile phát triển vô tình đi vào bản giao cho người chơi.

Đây là quy trình định hướng, không phải xác nhận rằng một engine đã được chạy trong bài. Chỉ chương trình JavaScript trong bộ nhớ được kiểm thử thực thi; không có phép đo socket, thiết bị, controller hay phiên chơi trực tuyến thực.

### 8.2. Hai ví dụ công cụ chính thức

**Unity Multiplayer Tools:** Network Simulator cung cấp các tùy chọn mô phỏng độ trễ, jitter, loss và tình huống thay đổi điều kiện, tùy phiên bản gói. Khi dùng, chốt phiên bản package, xem đúng tài liệu của bản ấy và lưu cấu hình cùng ca thử. Không giả định UI, đơn vị hay điểm chèn của nó giống hàm `build` ở bài. [Unity Network Simulator, package 2.2](https://docs.unity3d.com/Packages/com.unity.multiplayer.tools@2.2/manual/network-simulator.html).

**Unreal Engine:** Network Emulation có cấu hình mô phỏng theo chiều vào/ra và các tác động như lag, loss, order hoặc duplicate. Tài liệu nêu những ràng buộc kết hợp tùy tùy chọn; ví dụ không được coi mọi nút nhiễu là có thể bật đồng thời và có tác dụng cộng tuyến tính. Kiểm tra đúng bản engine trước khi thiết lập ca. [Unreal Engine Network Emulation](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-network-emulation-in-unreal-engine).

Không cần sao chép giá trị preset mang nhãn một mạng cụ thể để học quy tắc ứng dụng. Một fixture nhỏ, có lý do và đáp án kiểm được, thường có ích hơn một profile “khắc nghiệt” mà không biết nó tác động vào đâu.

### 8.3. Những điều mô hình cố ý chưa giải quyết

- **Băng thông, kích thước thông điệp và thời gian phục vụ:** mọi phong bì trong bài được lập lịch trực tiếp, không có hàng chờ byte.
- **Truyền lại, gộp, phân mảnh hoặc head-of-line blocking:** không được mô hình hóa.
- **Đồng bộ đồng hồ giữa máy:** dùng chung đồng hồ ảo nên không có sai lệch clock.
- **Nội suy, dự đoán và reconciliation chuyển động:** bài chỉ giữ một ảnh chụp điểm toàn phần.
- **Lệnh có tác dụng đúng một lần:** không xây giao dịch phần thưởng, kho vật phẩm hay cơ chế xác nhận nghiệp vụ.
- **Hệ thống kết nối thực:** blackout không có handshake, timeout transport hay reconnect.
- **Tranh chấp đa luồng và hiệu năng:** chương trình đồng bộ, hữu hạn và không đo tải sản xuất.
- **Xác thực nguồn:** dữ liệu giả lập đã biết, không có tuyên bố bảo vệ trước dữ liệu độc hại.

Mỗi khoảng trống là một việc cần thiết kế khi mục tiêu sản phẩm đòi hỏi, không phải thất bại của mô hình có phạm vi nhỏ. Cách làm đúng là đặt câu hỏi kế tiếp và chọn phép thử phù hợp, không tăng độ phức tạp một cách mù quáng.

## 9. Quy trình thử và hồ sơ tái hiện

### 9.1. Một vòng thử có điểm kết thúc rõ

**Trước khi chạy**

- Viết câu giả thuyết, chẳng hạn: “ảnh chụp chậm của phiên trước không được đổi điểm phiên hiện tại”.
- Nêu đầu vào đủ cụ thể để một người khác tự tính kết quả tối thiểu.
- Chọn horizon, deadline và ngưỡng stale trước, không đổi sau khi nhìn kết quả cho đẹp.
- Chọn kiểm tra logic hay kiểm tra transport, cùng một chiều hay hai chiều.

**Trong khi chạy**

- Giữ sổ quyết định của bộ thử riêng với trace quan sát của bộ nhận.
- Khi assertion sai, lấy bản gốc, sự kiện giao và trạng thái ngay trước/sau lỗi.
- Nếu lỗi là `HARNESS_EVENT_CAP`, sửa thiết kế ca hoặc tăng trần trong miền được phép; không đánh dấu đây là lần vượt qua.
- Nếu mọi bản bị loại, kiểm tra trạng thái `NO_DATA`, phép đo `null` và không chia cho 0.

**Sau khi chạy**

- Đọc cả giai đoạn suy giảm lẫn giai đoạn phục hồi.
- So với đường cơ sở bằng cùng tập nguồn và quy tắc cắt.
- Thu nhỏ ca lỗi thành fixture ít bản nhưng giữ nguyên lỗi, rồi thêm vào hồi quy.
- Chỉ kết luận trong phạm vi điều đã chạy; ghi rõ engine và trải nghiệm vẫn chưa được kiểm tra nếu chưa làm.

### 9.2. Mẫu bản ghi nên lưu cùng lỗi

| Trường hồ sơ | Ví dụ của bài |
|---|---|
| Model/version | garden-impairment-v1 |
| Build/runtime | Ghi phiên bản Node hoặc bản dựng engine thực tế |
| Nguồn | Toàn bộ 10 phong bì e1/e2, không chỉ số lượng |
| Profile | Delay 30, jitter 0, blackout [150,230), gap 7 |
| Seed | 17 |
| Script | Độ trễ/drop/duplicate ghi đè theo đúng từng khóa |
| Quy tắc cùng mốc | Switch → packet → probe |
| Lấy mẫu và horizon | 240/420/460/520; horizon 520 |
| Deadline / stale | 100 / 120 ms |
| Mong đợi | Điểm e2 cuối 13; accepted 4; oldEpoch 1 |
| Quan sát | Trace, báo cáo, assertion sai nếu có |
| Phạm vi chưa chạy | Không có transport hoặc engine thực |

Không chỉ lưu ảnh chụp màn hình “điểm đang là 13”. Ảnh ấy không cho biết điểm có từng lùi ở mốc 500 hay không. Trace và assertion chứng minh diễn tiến tốt hơn một ảnh tĩnh.

Cũng không chỉ lưu seed: thêm một trường vào thuật toán băm hoặc đổi khóa từ `epoch:seq` sang chỉ `seq` có thể tạo lịch khác với cùng con số seed. Vì vậy version, input, profile, script và quy tắc thời gian đi cùng nhau mới tạo thành fixture tái hiện được.

### 9.3. Đánh giá thay đổi mà không tự đánh lừa

Giả sử bạn tăng delay cơ sở và thấy tỷ lệ timely giảm. Để giải thích rõ, chạy hai profile trên cùng nguồn, seed, blackout, deadline và horizon; lane có khóa giúp giữ quyết định drop/duplicate không đổi khi chỉ tăng delay. Nhưng vẫn cần kiểm tra cohort và censoring: độ trễ tăng có thể đẩy một số lần đến ra khỏi horizon, làm p95 có điều kiện đổi theo cách không trực giác.

Khi so bản engine, giữ thêm bản dựng, tốc độ phát cập nhật, mục tiêu frame và kịch bản thao tác. Nếu vừa thay profile vừa đổi tần suất phát hoặc thuật toán nội suy, bạn không thể quy toàn bộ chênh lệch cho một biến mạng.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân thường gặp | Cách sửa hoặc phép kiểm chứng |
|---|---|---|
| Điểm 13 lùi thành 12 | Ghi đè mọi bản đến, không xét seq | Fixture ép seq 4 đến trước seq 3; kiểm tra điểm cuối và trace |
| Điểm tăng hai lần | Xử lý snapshot như phép cộng | Gán toàn phần hoặc dùng cơ chế nghiệp vụ thích hợp cho delta; thử 1000‰ duplicate |
| Ván mới hiện điểm ván cũ | Không phân biệt epoch hoặc không xóa view khi đổi phiên | Đổi epoch trước giao cùng mốc; thử bản cũ còn chờ |
| Bản sao khiến giao diện “mới” mãi | Làm mới tuổi bằng thời điểm nhận bản sao | Dựa vào tuổi dữ liệu phù hợp; trong bài giữ sentMs của bản được chấp nhận |
| Mọi thứ đều STALE ngay khi nhận | So tuổi nguồn với kỳ vọng “tuổi từ lần nhận” mà không nêu rõ | Công bố đang đo tuổi nội dung hay thời gian im lặng; kiểm tra bản mới nhưng rất trễ |
| Gọi mọi pending là loss | Cắt báo cáo trước hạn giao | Ghi horizon và deadline; tách pending khỏi drop có chủ ý |
| Loss nhìn như giảm khi cắt sớm | Mẫu số không có cùng điều kiện đủ hạn | Dùng cohort mature cho kết luận “không đến trong hạn” |
| p95 tốt dù gần hết dữ liệu thiếu | Chỉ đo những bản đã đến | Đặt số chưa đến/drop và cỡ mẫu cạnh percentile |
| Chạy lại cùng seed lại khác | Dùng thời gian thật hoặc RNG phụ thuộc thứ tự vòng lặp | Lưu đầu vào/version; khóa lane theo định danh; thử đảo mảng nguồn |
| Thêm duplicate làm đổi cả drop | Dùng một dòng RNG tiêu thụ có điều kiện | Tách lane; kiểm tra cặp profile chỉ khác một tham số |
| Đặt jitter lớn rồi thấy nhiều 0 ms | Cắt giá trị âm về 0 nhưng không đổi mô hình | Ràng buộc miền hoặc định nghĩa phân phối khác một cách minh bạch |
| Không tái hiện blackout ở biên | Khoảng đóng/mở không rõ | Viết [150,230), thử 149/150/229/230 |
| Blackout xóa cả bản gửi trước | Vô tình coi mất gửi như hủy mọi dữ liệu đang bay | Công bố chính sách; trong bài bản gửi 149 vẫn có thể đến 179 |
| Queue đầy nhưng ca vẫn xanh | Nuốt lỗi hoặc xem trần harness là mạng làm rơi | Abort rõ ràng; chỉ báo pass khi đầy đủ tiêu chí được kiểm |
| Ca virtual-time đạt nhưng engine giật | Mô hình không tính thời gian phục vụ frame | Đo hitch và hàng đợi engine riêng; đừng gán due ảo thành thời gian wall-clock |
| Profile gây trễ gấp đôi dự tính | Bật giả lập ở cả adapter lẫn công cụ engine | Tắt từng lớp để đo đường cơ sở, ghi vị trí chèn và hướng |
| Kết quả TCP bị diễn giải sai | Làm rơi thông điệp sau tầng giao tin cậy | Đặt lại câu hỏi ở tầng cần kiểm; không gọi đó là mất segment TCP |
| Mất cụm không xuất hiện | Chỉ dùng drop ngẫu nhiên độc lập theo khóa | Thêm kịch bản thời gian có tương quan và ca phục hồi |

Khi gặp lỗi, đừng lập tức thêm retry cho mọi bản. Retry có thể tạo bản sao, kéo dài hàng đợi và thay đổi độ trễ; ảnh chụp toàn phần mới hơn có thể đã làm bản cũ không còn giá trị. Chọn chính sách dựa trên ý nghĩa dữ liệu và tầng truyền, không dựa trên một nhãn chung “mạng kém”.

## Bài thực hành

Các bài có thể giải bằng tay hoặc dùng lại hàm trong chương trình. Dữ liệu của từng bài độc lập, không cộng dồn bộ đếm giữa các bài. Làm phần đề trước khi mở đáp án.

### Bài 1 — Mẫu số đủ hạn và dữ liệu đến ngược

Ba ảnh chụp của cùng e1:

| Seq | sentMs | score | Tác động |
|---:|---:|---:|---|
| 1 | 0 | 1 | delay 100 ms |
| 2 | 50 | 2 | delay 10 ms |
| 3 | 100 | 3 | drop |

Không duplicate, ngưỡng stale 120 ms. Quan sát tại 100 ms, deadline 80 ms.

1. Liệt kê thứ tự giao và điểm cuối.
2. Tính originalsSent, injectedDrops, uniqueArrived, copiesArrived, pending.
3. Tính mature, timely, notWithinDeadline, reorderFirst và p95.
4. Giao diện có được kết luận đã mất kết nối không?

<details>
<summary>Đáp án và giải thích bài 1</summary>

Seq 2 đến lúc 60 và được chấp nhận. Seq 1 đến lúc 100, bị xếp stale vì số thứ tự thấp hơn; điểm cuối 2. Tuổi nguồn là 100 − 50 = 50 ms nên trạng thái FRESH.

Báo cáo:

| Trường | Giá trị |
|---|---:|
| originalsSent | 3 |
| injectedDrops | 1 |
| uniqueArrived | 2 |
| copiesArrived | 2 |
| duplicateCopies | 0 |
| pending | 0 |
| mature | 1 |
| timely | 0 |
| notWithinDeadline | 1 |
| reorderFirst | 1 |
| p95FirstDelayMs | 100 |

Tại 100, chỉ seq 1 đủ hạn: 0 + 80 <= 100. Seq 2 dù đã tới vẫn chưa đủ hạn cohort vì 50 + 80 > 100; seq 3 cũng vậy. Hai độ trễ quan sát là 10 và 100, nearest-rank p95 lấy phần tử thứ hai.

Không được kết luận mất kết nối. Harness biết một bản đã bị loại theo script, nhưng bộ nhận chỉ biết dữ liệu quan sát và tuổi của bản chấp nhận. Trong ca này còn có dữ liệu mới 50 ms tuổi.

</details>

### Bài 2 — Miền jitter và so sánh có kiểm soát

Dùng 8 bản gốc e1, seq từ 1 đến 8, gửi tại 0, 20, 40, …, 140 ms, score bằng seq. Profile A có B=40, J=35, drop 100‰, duplicate 200‰, gap 7 ms, không blackout. Profile B chỉ tăng B lên 80; seed giữ nguyên, script rỗng.

1. Miền độ trễ bản đầu và bản sao của A, B là gì?
2. Với đúng thuật toán của bài, quyết định drop và duplicate có giữ nguyên không? Hạn giao các bản sống sót thay đổi thế nào?
3. Vì sao không được kết luận đơn giản “p95 tăng đúng 40” khi báo cáo ở một horizon cố định?
4. Cần bật thêm một cờ reorder mới gây đảo thứ tự không?

<details>
<summary>Đáp án và giải thích bài 2</summary>

- A: bản đầu 5–75 ms, bản sao 12–82 ms.
- B: bản đầu 45–115 ms, bản sao 52–122 ms.
- Drop và duplicate giữ nguyên vì dùng cùng seed, định danh và lane; B không tham gia khóa lấy mẫu. J cũng giữ nguyên nên mỗi bản giao đã lập lịch chuyển đúng +40 ms.
- Với horizon cố định, một số bản có thể bị đẩy ra ngoài cửa sổ quan sát. Tập delay đã tới thay đổi nên p95 có điều kiện không nhất thiết chỉ dịch +40. Nếu chọn horizon đủ dài để cùng toàn bộ các lần đến đầu tiên đã xuất hiện ở cả hai profile, khi ấy mọi delay tương ứng cùng dịch +40, nên nearest-rank p95 của cùng tập dịch +40.
- Không cần cờ reorder. Hai bản gửi gần nhau có thể nhận jitter khác nhau, khiến bản gửi sau tới trước. Ví dụ gửi cách 20 ms nhưng chênh lệch delay tới 70 ms đủ để đảo.

Tính giữ nguyên của lane là thuộc tính thiết kế tái lập trong chương trình, không phải một chứng minh chất lượng thống kê của hàm băm.

</details>

### Bài 3 — Biên stale, bản sao và nội dung xung đột

Tạo Receiver của e1 với staleAfterMs=120 rồi chuyển sang e2 tại 240. Sau đó xử lý:

1. `{epoch:"e1",seq:9,sentMs:200,score:9}` tới lúc 240.
2. `{epoch:"e2",seq:1,sentMs:240,score:10}` tới lúc 240.
3. Bản giống hệt bước 2 tới lúc 350.
4. `{epoch:"e2",seq:1,sentMs:240,score:11}` tới lúc 350.

Hãy cho verdict từng bước, điểm cuối, trạng thái ở 359 và 360 ms. Bản tới lúc 350 có làm tuổi dữ liệu quay về 0 không?

<details>
<summary>Đáp án và giải thích bài 3</summary>

Verdict lần lượt là oldEpoch, accepted, duplicate, conflict. Điểm vẫn là 10; không ghi đè bằng giá trị 11 của cùng seq. Bộ đếm là accepted=1, duplicate=1, stale=0, oldEpoch=1, conflict=1.

Ở 359, tuổi 119 nên FRESH. Ở 360, tuổi 120 nên STALE. Bản sao và bản xung đột không thay đổi `last`, do đó không làm mới sentMs.

Trong lịch tổng của bài, switch được xử lý trước packet nếu cùng mốc. Việc này ngăn bản e1 tại 240 được xem như dữ liệu phiên đang hoạt động. Trong ứng dụng thật, cần gắn quyền sở hữu phiên vào callback hoặc dữ liệu chờ, không chỉ đổi nhãn đang vẽ trên màn hình.

</details>

### Bài 4 — Giới hạn bộ thử không phải mất thông điệp

Có 4 bản gốc hợp lệ, tất cả không drop và duplicatePermille=1000. Đặt maxEvents=7.

1. Có trả một plan gồm 7 sự kiện và một bản “bị rơi” không?
2. Nếu giảm còn 3 bản gốc, số sự kiện là bao nhiêu?
3. Với 4 bản gốc nhưng dropPermille=1000, không script, không blackout, sau khi tất cả đủ deadline thì uniqueArrived, notWithinDeadline và p95 là gì?
4. Nêu hai cấu hình cần bị từ chối trước khi chạy.

<details>
<summary>Đáp án và giải thích bài 4</summary>

Bốn bản cần 8 lần giao, vượt trần 7. Hàm build ném HARNESS_EVENT_CAP; không trả một plan từng phần để đo “mất 1”. Bộ thử chưa chạy được ca yêu cầu, nên không có kết luận đạt.

Ba bản cần 6 lần giao, nằm trong trần 7.

Với 1000‰ drop và 4 bản đều đã đủ hạn: uniqueArrived=0, notWithinDeadline=4, p95FirstDelayMs=null. Không được coi không có mẫu là độ trễ bằng 0. Bộ nhận của phiên chưa có dữ liệu sẽ là NO_DATA.

Ví dụ cấu hình sai: jitterMs lớn hơn delayMs; tỷ lệ drop vượt 1000; blackout kết thúc không sau lúc bắt đầu; hai khoảng blackout chồng lấn; hai nguồn trùng epoch:seq. Tùy lỗi thuộc profile hay nguồn, bước kiểm tra tương ứng phải từ chối.

</details>

### Bài 5 — Mất gửi theo khoảng không phải hủy dữ liệu đang bay

Bốn bản e1 có seq 1–4, score bằng seq, gửi tại 149, 150, 229 và 230 ms. Delay 30 ms, không jitter/drop ngẫu nhiên/duplicate, blackout [150,230). Script cố đặt drop=false cho seq 2.

1. Bản nào được lập lịch, tới lúc nào?
2. Ghi đè drop=false có cứu seq 2 không?
3. Tại horizon 200, originalsSent là mấy?
4. Tại horizon 260 và deadline 20, mature và notWithinDeadline là mấy? Phân biệt đến muộn với bị loại.

<details>
<summary>Đáp án và giải thích bài 5</summary>

Seq 1 gửi 149, ngoài blackout, tới 179. Seq 2 gửi 150 và seq 3 gửi 229 nằm trong khoảng nên không được lập lịch. Seq 4 gửi 230 nằm ngoài khoảng nên tới 260.

drop=false không thắng blackout vì build xét blackout trước. Bản gửi 149 vẫn tới 179 trong khoảng blackout, chứng minh mô hình không hủy các bản đang bay.

Tại horizon 200 chỉ hai bản đã phát, nên originalsSent=2. Không tính hai bản có sentMs tương lai dù chúng đã nằm trong mảng fixture.

Tại 260, cả bốn đã đủ hạn 20 ms: hạn lần lượt 169, 170, 249, 250. Cả hai bản được giao đều trễ 30 ms, quá hạn 20; hai bản còn lại bị loại. Vì vậy mature=4, timely=0, notWithinDeadline=4. Không được gọi cả bốn là injectedDrops: chỉ 2 bản thuộc nhóm đó.

</details>

### Bài 6 — Kiểm tra một kết luận tiến độ giả

Một báo cáo về fixture chính viết: “Tại 420 ms, mất 3/9 bản và lỗi hạn 5/9 nên tổng tỷ lệ lỗi là 8/9. Đến 520 ms pending bằng 0 nên mọi bản đều đã giao. Vì p95 là 180, mạng thật sẽ luôn trễ không quá 180 ms.”

Hãy sửa từng kết luận, nêu điểm cuối và đề xuất một assertion hồi quy cho phục hồi.

<details>
<summary>Đáp án và giải thích bài 6</summary>

- Không cộng 3/9 và 5/9: ba injected drop đã nằm trong năm bản không đến trong hạn của cohort đủ hạn tại 420. Hai bản còn lại là muộn, không phải drop theo sổ harness.
- Tại 420 còn pending=1; bản phát tại 440 chưa vào cohort nguồn.
- Tại 520, pending=0 nhưng injectedDrops=3, chỉ 7/10 bản gốc đã tới. Có 8 lần giao vì một bản sao.
- P95 là phân vị trên các độ trễ lần đến đầu đã quan sát của fixture, không phải chặn trên, càng không phải bảo đảm cho mạng thật.
- Điểm cuối phiên e2 là 13. Seq 3 đến muộn tại 500 phải bị xếp stale, không làm lùi điểm.
- Assertion tốt: mẫu tại 420 là seq2, score11, STALE; mẫu tại 460 là seq4, score13, FRESH; cuối 520 vẫn score13. Chỉ kiểm tra điểm cuối không chứng minh giao diện đã báo cũ rồi phục hồi.

Cũng nên kiểm tra hạch toán originalsSent = injectedDrops + uniqueArrived + pending và copiesArrived = uniqueArrived + duplicateCopies tại cả hai mốc.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chạy thành công trên cùng máy chưa chứng minh logic nhiều người đúng khi thứ tự nhận thay đổi?
2. Trong bộ thử, thông tin nào client quan sát được và thông tin nào chỉ harness biết?
3. Vì sao seq cần đi cùng epoch? Điều gì xảy ra nếu tái sử dụng epoch mà thông điệp cũ còn chờ?
4. Vì sao duplicateCopies có thể khác bộ đếm duplicate của Receiver?
5. Hạn 100 ms và ngưỡng stale 120 ms có bắt buộc bằng nhau không?
6. Tại sao chương trình thử cùng profile với mảng nguồn đảo ngược và lịch polls khác nhau?
7. Điều gì vẫn chưa được kiểm tra khi 10.199 assertions đều đạt?
8. Khi đưa giả lập vào engine, tại sao phải công bố tầng chèn, chiều và phiên bản công cụ?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Đường hoàn hảo không ép các nhánh xử lý cũ, trùng, thiếu hoặc phiên đã đổi. Lỗi có thể không có cơ hội xuất hiện.
2. Client thấy các lần đến và trạng thái xử lý. Harness còn biết quyết định drop, thời gian giao dự kiến và nguồn tương lai của fixture. Không suy tri thức toàn cục từ một timeout.
3. Seq có thể bắt đầu lại ở phiên mới. Không có epoch hoặc tái dùng nó quá sớm, một bản cũ có số lớn có thể lấn bản mới. Run của bài từ chối dùng lại định danh phiên trong timeline; sản phẩm thật cần chính sách vòng đời phù hợp.
4. Sổ truyền đếm bản sao theo định danh bản gốc; bộ nhận phân loại theo trạng thái hiện tại. Bản sao của seq cũ hơn last bị xếp stale.
5. Không. Deadline đo mức hữu ích của từng bản theo báo cáo; stale quyết định giao diện có coi dữ liệu đang hiển thị là cũ. Cần có lý do sản phẩm và công bố từng giá trị.
6. Kiểm tra việc tái lập không phụ thuộc thứ tự liệt kê nguồn, và tính bất biến khi chia frame của mô hình due-time. Nó không chứng minh engine thực độc lập frame.
7. Không có đo transport thực, băng thông, lỗi clock, CPU/GPU, thời gian wall-clock, trải nghiệm người chơi, xác thực hay đầy đủ mọi thuật toán đồng bộ.
8. Khác tầng có ý nghĩa khác nhau; hai chiều có thể không đối xứng; phiên bản công cụ có thể đổi tùy chọn và ràng buộc. Thiếu các chi tiết ấy thì cùng tên profile chưa chắc tái hiện cùng tác động.

</details>

## Checklist nghiệm thu

### Trước khi thêm nhiễu

- [ ] Tôi viết rõ loại dữ liệu: toàn phần, delta hay lệnh có tác dụng một lần.
- [ ] Đường cơ sở không nhiễu đã có kết quả mong đợi.
- [ ] Mỗi bản gốc có định danh phù hợp vòng đời phiên.
- [ ] Tôi chọn tầng chèn, hướng tác động và đơn vị cho từng tham số.
- [ ] Seed đi cùng nguồn, version, profile, script và quy tắc cùng mốc.
- [ ] Mọi giới hạn harness được ghi rõ; vượt trần là ca không hợp lệ, không phải pass.

### Khi kiểm tra suy giảm và phục hồi

- [ ] Có ca delay, jitter, drop, duplicate riêng trước ca kết hợp.
- [ ] Có một blackout theo cụm, điểm biên và khoảng phục hồi sau đó.
- [ ] Có dữ liệu phiên cũ đến sau đổi phiên.
- [ ] Bản cũ hoặc trùng không lùi trạng thái hay nhân đôi tác dụng.
- [ ] Bản sao không làm dữ liệu cũ giả vờ mới.
- [ ] Không có dữ liệu, có dữ liệu bằng 0 và có dữ liệu cũ được phân biệt.
- [ ] Khi dữ liệu mới đến, giao diện tự rời trạng thái cũ theo quy tắc đã đặt.

### Khi báo cáo

- [ ] Mọi tỷ lệ có mẫu số, horizon và deadline phù hợp.
- [ ] Tôi tách dropped-by-harness, pending, late, duplicate và receiver-rejected.
- [ ] p95 ghi rõ tập mẫu, cách tính; không có mẫu trả null.
- [ ] Tôi không gọi source age giữa hai máy là chính xác nếu chưa xử lý clock.
- [ ] Tôi kiểm tra không bật hai lớp giả lập ngoài ý muốn.
- [ ] Tôi ghi phần engine, phần hiệu năng và phần trải nghiệm chưa chạy.
- [ ] Fixture lỗi đã được thu nhỏ và thêm vào hồi quy thay vì chỉ ghi nhớ thủ công.

**Bài học cốt lõi:** mô phỏng điều kiện kém hữu ích nhất khi mỗi tác động có định nghĩa, mỗi kết luận có mẫu số và mỗi lỗi có một fixture chạy lại được. Mục tiêu không phải làm mọi thứ trông xấu đi, mà làm lộ những giả định sai rồi chứng minh đường phục hồi vẫn đúng.

## Tài liệu tham khảo

1. [Unity Multiplayer Tools 2.2 — Network Simulator](https://docs.unity3d.com/Packages/com.unity.multiplayer.tools@2.2/manual/network-simulator.html): các khả năng giả lập ở môi trường phát triển; đối chiếu đúng phiên bản package đang dùng.
2. [Unreal Engine — Network Emulation](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-network-emulation-in-unreal-engine): cấu hình giả lập theo chiều và các ràng buộc tùy chọn của engine.
3. [RFC 7679 — A One-Way Delay Metric for IP Performance Metrics (IPPM)](https://www.rfc-editor.org/info/rfc7679/): nền tảng định nghĩa độ trễ một chiều và các yếu tố đo thời gian.
4. [RFC 2680 — A One-way Packet Loss Metric for IPPM](https://www.rfc-editor.org/rfc/rfc2680.html): cách đặt điều kiện thời gian quan sát khi nói về mất dữ liệu.
5. [RFC 5481 — Packet Delay Variation Applicability Statement](https://www.rfc-editor.org/info/rfc5481/): phân biệt các cách mô tả và đo biến thiên độ trễ.
6. [RFC 4737 — Packet Reordering Metrics](https://www.rfc-editor.org/rfc/rfc4737.html): nền tảng chỉ số đảo thứ tự; chỉ số giản lược của bài không tuyên bố tương thích đầy đủ.
7. [RFC 8085 — UDP Usage Guidelines](https://www.rfc-editor.org/rfc/rfc8085.html): trách nhiệm ứng dụng khi dùng UDP và giới hạn của những gì transport tự cung cấp.
8. [RFC 9293 — Transmission Control Protocol](https://www.rfc-editor.org/rfc/rfc9293.html): ngữ nghĩa luồng byte TCP, giúp tránh đánh đồng mô phỏng mất ảnh chụp ứng dụng với mất gói transport.

Các nguồn được dùng để đối chiếu khái niệm và phạm vi công cụ. Fixture, số liệu, thuật toán toy và tiêu chí gameplay trong bài là thiết kế giảng dạy riêng; không phải một phép đo chuẩn hóa RFC hoặc kết quả thử engine.
