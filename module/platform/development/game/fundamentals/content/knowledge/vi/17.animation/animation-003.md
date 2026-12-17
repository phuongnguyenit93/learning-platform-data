# Thiết kế máy trạng thái hoạt ảnh và điều kiện chuyển

> **Trọng tâm bài học:** Thiết kế máy trạng thái hoạt ảnh bằng điều kiện có nguồn dữ liệu, thời điểm xét, ưu tiên và quyền ngắt rõ ràng, thay vì nối clip theo cảm tính. **Nguyên tắc cốt lõi:** Mọi cạnh phải nhìn cùng ảnh chụp gameplay đáng tin; chọn trạng thái, tiêu thụ sự kiện và hòa trộn tư thế là những trách nhiệm khác nhau cần được kiểm thử riêng.

## Mục tiêu học tập

- Viết bảng trạng thái và bảng chuyển có thể triển khai, không dựa vào thứ tự ngẫu nhiên của các câu `if`.
- Phân biệt tín hiệu liên tục, trạng thái Boolean và yêu cầu một lần; xác định bên nào sở hữu mỗi dữ kiện.
- Thiết kế ngưỡng có vùng trễ để tránh rung trạng thái ở vận tốc nhỏ.
- Tách thời điểm đổi trạng thái khỏi thời gian hòa trộn tư thế, cài đặt chính sách ngắt rõ ràng.
- Kiểm thử các trường hợp xung đột, lặp sự kiện, thiếu dữ liệu, khung thời gian dài và quay lại trạng thái cũ.
- Chuyển thiết kế sang công cụ đồ họa của engine mà không giả định mọi engine có cùng ngữ nghĩa chuyển tiếp.



## 1. Từ tập clip sang một hệ thống ra quyết định

Một nhân vật có đủ clip đứng yên, đi bộ, vẫy chào, ở trên không và ngồi xuống vẫn có thể chuyển động khó hiểu. Chân bắt đầu bước khi thân còn đang chào; clip đứng yên liên tục bị phát lại; vừa chạm sàn đã quay về tư thế trên không; cùng một thao tác lại làm phát hai lần lời chào. Những lỗi này không nhất thiết nằm trong dữ liệu hoạt ảnh. Chúng thường nằm ở **hợp đồng quyết định clip nào được quyền thể hiện nhân vật vào lúc nào**.

Máy trạng thái hoạt ảnh là một mô hình hữu hạn gồm trạng thái, dữ liệu đi kèm và những cạnh chuyển có điều kiện. Nó không chỉ là bản vẽ các ô nối bằng mũi tên. Một cạnh phải trả lời được: điều kiện được lấy ở thời điểm nào, cần chờ bao lâu, thắng cạnh nào khi cùng hợp lệ, có được chen vào một chuyển tiếp đang chạy không và sự kiện đã đọc sẽ được giữ hay bỏ.

Trong bài này, ta xây dựng người hướng dẫn trong một khu vườn trò chơi không bạo lực. Người hướng dẫn có thể đứng, đi, vẫy chào, ở trên không khi bước khỏi bục thấp và ngồi ở ghế nghỉ. Luật di chuyển và va chạm được tính ở hệ thống gameplay. Bộ hoạt ảnh chỉ nhận một ảnh chụp dữ liệu đáng tin, chọn trạng thái trình bày và trả kết quả cho lớp dựng tư thế.

Kiến thức cần có là biến, hàm, đối tượng và vòng lặp cập nhật; biết clip có độ dài và vị trí phát. Ví dụ dùng JavaScript chạy bằng Node.js, không cần tài nguyên hình ảnh. Nó kiểm tra **logic quyết định**, không dựng nhân vật 3D, không mô phỏng va chạm và không chứng minh chuyển động nhìn tự nhiên.

## 2. Ba tầng không nên nhập làm một

### 2.1. Gameplay xác nhận điều đã xảy ra

Hệ di chuyển biết vận tốc thực sau khi giải va chạm. Hệ tương tác biết nhân vật đã được ghế nhận hay mới đang tiến về ghế. Hệ đầu vào biết nút được bấm nhưng chưa chắc thao tác hợp lệ. Bộ hoạt ảnh không nên tự suy ra cả ba từ hình dáng của clip.

Ví dụ, người chơi giữ nút tiến nhưng nhân vật đứng trước một chậu cây. Nếu chỉ đọc độ lớn đầu vào, bộ hoạt ảnh có thể chạy clip đi bộ rất nhanh trong khi vị trí không đổi. Nếu thiết kế muốn nhân vật tì người vào vật cản, hãy phát biểu đó là một trạng thái trình bày có chủ đích, không để nó xảy ra vô tình vì dùng sai loại vận tốc.

Các nguồn dữ liệu trong bài:

| Dữ kiện | Chủ sở hữu | Ý nghĩa đối với bộ hoạt ảnh |
|---|---|---|
| `speed` | Bộ di chuyển | Độ lớn vận tốc ngang thực sau xử lý di chuyển, đơn vị m/s |
| `grounded` | Bộ tiếp xúc/di chuyển | Kết quả xác nhận tiếp xúc sàn theo chính sách của gameplay |
| `seated` | Bộ tương tác ghế | Ghế đang giữ nhân vật ở chế độ ngồi đã được chấp nhận |
| `waveSeq` | Bộ lệnh trình bày | Số thứ tự tăng dần của yêu cầu vẫy chào đã hợp lệ |
| Thời gian trạng thái | Bộ máy hoạt ảnh | Số giây đã tích lũy trong trạng thái trình bày hiện tại |
| Trọng số chuyển tiếp | Bộ máy hoạt ảnh | Mức ảnh hưởng của đích so với tư thế nguồn đã chụp |

Nếu `grounded` dao động vì phép dò sàn nhiễu, trước hết sửa hoặc lọc ở tầng sở hữu dữ kiện. Thêm hàng chục điều kiện vào đồ thị hoạt ảnh có thể che lỗi mà không làm dữ liệu nhất quán. Ngược lại, một khoảng trì hoãn trình bày nhỏ có thể là lựa chọn hợp lệ nếu được ghi rõ và không trì hoãn luật chơi.

### 2.2. Bộ chọn trạng thái quyết định ý nghĩa trình bày

Trạng thái `Walk` có nghĩa nhân vật đang trình bày việc di chuyển trên mặt đất. Nó không nhất thiết tương ứng mãi với một tệp hoạt ảnh. Ban đầu có thể là một clip, sau đó có thể là một blend tree theo tốc độ và hướng. Phần chọn trạng thái vẫn có thể giữ nguyên.

Không nên tạo trạng thái chỉ để lưu mọi tổ hợp tham số. Với năm tư thế, bốn hướng, ba loại trang phục và hai mức mệt, tạo một trạng thái cho mỗi tổ hợp có thể dẫn đến 120 trạng thái trước khi thêm cạnh. Tách hướng và trang phục ra thành tham số hoặc dữ liệu trình bày nếu chúng không thay đổi luật chuyển.

Một trạng thái đáng tồn tại riêng khi ít nhất một trong những thứ sau khác biệt có ý nghĩa: điều kiện vào/ra, quyền bị ngắt, đồng hồ, hành vi một lần khi vào/ra, hoặc nguồn tư thế. Không có quy tắc bắt buộc mọi clip là một trạng thái và cũng không có quy tắc một trạng thái chỉ chứa một clip.

### 2.3. Bộ hòa trộn tạo ra tư thế cuối

Nếu `Walk` được chọn ở tick này, không có nghĩa ảnh ngay lập tức nhảy hoàn toàn sang clip đi bộ. Trạng thái logic đích có thể đã là `Walk`, trong khi tư thế còn 80% nguồn và 20% đích. Vì vậy, cần phân biệt:

- **Trạng thái hiện hành về quyết định:** nơi ta đánh giá các cạnh tiếp theo.
- **Thời gian trong trạng thái đích:** dùng để lấy mẫu clip đích.
- **Chuyển tiếp đang có ảnh hưởng:** có thể còn giữ tư thế nguồn.
- **Tư thế cuối:** kết quả mà bộ dựng hình nhìn thấy.

Nếu một công cụ gọi một tên khác là “current state”, cần đọc đúng API của công cụ đó. Không lấy tên tương tự làm bằng chứng ngữ nghĩa giống mô hình trong bài.

## 3. Một cạnh chuyển cần có những trường nào?

Ta biểu diễn một cạnh bằng các mục sau, dù trong engine chúng có thể nằm ở nhiều bảng thuộc tính:

| Trường | Câu hỏi cần trả lời | Ví dụ của khu vườn |
|---|---|---|
| Nguồn và đích | Cạnh này có thể xét từ đâu? | `Idle → Walk` |
| Điều kiện | Sự thật nào phải đúng? | Chốt di chuyển đã bật |
| Cửa sổ thời gian | Được xét ngay hay chờ một mốc? | `Wave` kết thúc sau 1 giây |
| Độ ưu tiên | Nếu nhiều cạnh đúng, chọn cạnh nào? | Ngồi ghế thắng yêu cầu vẫy chào |
| Thời gian hòa trộn | Đổi tư thế trong bao lâu? | 0,12 giây cho đứng/đi |
| Chính sách ngắt | Có thể cắt chuyển tiếp khác không? | Mất sàn được quyền cắt ngay |
| Chính sách tái nhập | Có được vào lại chính trạng thái đang chạy? | Không phát lại `Wave` khi vẫn ở `Wave` |
| Tác động khi commit | Đồng hồ, sự kiện và callback đổi thế nào? | Đặt tuổi đích về 0; không đổi gameplay |

Một câu như “khi đi thì chuyển sang đi” chưa phải điều kiện đủ cụ thể. Cần xác định vận tốc nào, trục nào, đơn vị gì, ngưỡng bao nhiêu và thời điểm đọc trước hay sau va chạm. Một cạnh dùng `speed > 0` có thể luôn đúng vì sai số rất nhỏ, dù mắt người thấy nhân vật đứng yên.

Điều kiện nên là phép kiểm tra không gây tác dụng phụ. Không trừ thể lực, phát âm thanh hoặc lấy một mục ra khỏi hàng đợi ngay bên trong hàm `guard`. Bộ máy có thể xét điều kiện nhiều lần khi chẩn đoán hoặc công cụ có thể đánh giá đồ thị theo cách khác. Chỉ cạnh **được chọn và commit** mới được thực hiện tác động của chuyển trạng thái.

Trong ví dụ, các cạnh là dữ liệu được tạo từ ảnh chụp đầu vào. Chúng được sắp theo ưu tiên, khi hòa thì theo mã cạnh chữ cái. Quy tắc hòa chỉ giúp kết quả tái hiện được; thiết kế tốt vẫn tránh để hai cạnh cùng ưu tiên và cùng đúng nhưng có ý nghĩa trái ngược. Nếu điều đó xảy ra thường xuyên, bảng điều kiện chưa được chia miền rõ.

## 4. Tín hiệu liên tục, Boolean và yêu cầu một lần

### 4.1. Tín hiệu liên tục: vận tốc và ngưỡng có vùng trễ

Chọn hai ngưỡng:

- Bật chốt di chuyển khi `speed >= 0.20 m/s`.
- Tắt chốt khi `speed <= 0.10 m/s`.
- Trong khoảng giữa, giữ giá trị chốt trước đó.

Đây là **hysteresis**, hay vùng trễ. Tại `0.15 m/s`, người đang đứng tiếp tục được xem là đứng; người đang đi tiếp tục được xem là đi. Cùng một đầu vào tức thời có thể cho hai kết quả vì hệ thống chủ động giữ một bit ký ức. Điều đó khác với hàm thuần chỉ so sánh một ngưỡng.

Nếu chỉ dùng ngưỡng `0.15`, chuỗi `0.149, 0.151, 0.149, 0.151` có thể liên tục bật/tắt. Hòa trộn dài hơn không loại bỏ nguyên nhân; nó chỉ làm các chuyển tiếp chồng nhau lâu hơn. Vùng trễ cũng không thay cho lọc mọi tín hiệu. Nó giải quyết việc ra quyết định quanh biên; lọc vận tốc lại thay đổi độ trễ và dạng tín hiệu.

Chốt trong bài được cập nhật kể cả khi đang `Wave`, `Air` hoặc `Seat`. Nhờ vậy, khi trở lại nhóm mặt đất, bộ máy dùng ý định trình bày gần nhất. Chốt không được quyền làm nhân vật đi khi gameplay đang giữ ở ghế; điều kiện `seated` có quyền cao hơn.

### 4.2. Boolean: giá trị kéo dài có chủ sở hữu

`seated=true` không có nghĩa “hãy phát clip ngồi thêm một lần”. Nó nói chế độ ngồi đang có hiệu lực. Đặt nó `true` ở nhiều tick không được liên tục tái nhập `Seat` và đặt tuổi về 0. Cạnh vào ghế cần thêm `state !== "Seat"`.

Tương tự, `grounded=false` là một tình trạng. Nếu đang ở `Air` thì tiếp tục lấy mẫu clip ở trên không, không tự khởi động lại clip mỗi tick. Có thể cần chia `Air` thành lên/xuống hoặc thêm blend tree sau này, nhưng không cần điều đó để hiểu hợp đồng của bộ máy này.

Nếu hai Boolean có vẻ mâu thuẫn, phải chọn quy tắc cụ thể. Trong bài, `seated=true` là quyền giữ của ghế và thắng `grounded=false`: điểm neo của ghế có thể không thuộc phép dò sàn thông thường. Không gọi đó là “tự sửa vật lý”; đây chỉ là ưu tiên trình bày được thỏa thuận với hệ tương tác. Một dự án khác có thể coi tổ hợp này là dữ liệu lỗi và từ chối ngay.

### 4.3. Sự kiện một lần: số thứ tự thay vì Boolean giữ mãi

Giả sử `wave=true` được giữ ba tick. Cần phát một lần hay ba lần? Khi clip kết thúc mà cờ chưa tắt, có phát lại không? Ai tắt cờ? Sử dụng một mã tăng dần cho yêu cầu giúp đặt câu hỏi rõ hơn:

- `waveSeq=0`: chưa có yêu cầu nào.
- `waveSeq=1`: có yêu cầu mới thứ nhất.
- Cùng `waveSeq=1` ở tick sau không phải yêu cầu mới.
- `waveSeq=2`: có yêu cầu mới khác.

Bộ máy giữ `lastWaveSeq`, là mốc yêu cầu **đã quan sát**, không phải mốc yêu cầu chắc chắn được phát. Trong bài, yêu cầu đến khi đang ở trên không, ngồi ghế, đang chào hoặc bị cạnh khẩn cấp thắng sẽ bị bỏ. Ta cập nhật mốc ngay sau khi ảnh chụp hợp lệ được xử lý, kể cả khi không vào `Wave`. Nhờ vậy, nhân vật không bất ngờ chào muộn khi vừa hạ xuống đất.

Chính sách này là **không buffer**. Nó phù hợp lời chào trang trí, nhưng không phải lựa chọn mặc định cho mọi thao tác. Nếu cần đệm đầu vào, hãy thiết kế hàng đợi có thời hạn, điều kiện hủy và phản hồi cho người dùng. Chỉ giữ Boolean đến lúc “cuối cùng cũng hợp lệ” có thể tạo hành động bất ngờ vài giây sau.

`waveSeq` phải là số nguyên an toàn, không âm và không lùi. Nếu hệ lệnh khởi động lại bộ đếm khi đổi màn, hãy khởi tạo lại bộ máy tương ứng hoặc dùng cặp `(sessionId, sequence)`. Đừng coi số thứ tự này là cơ chế chống trùng cho mọi hệ mạng; ví dụ chưa giải quyết mất gói, nhiều nguồn lệnh, tràn bộ đếm hoặc đồng bộ nhiều máy.

## 5. Hợp đồng thời gian: quyết định trước khi viết phép cộng

### 5.1. Một tick là một ranh giới quyết định

Hàm mẫu có dạng `step(machine, dt, snapshot)`. Hợp đồng của nó là:

1. `dt` là khoảng thời gian mô phỏng vừa trôi qua, tính bằng giây, lớn hơn 0 và không quá 0,25 giây.
2. `snapshot` là ảnh chụp đã chốt tại **cuối** khoảng đó, sau các cập nhật gameplay liên quan.
3. Tuổi trạng thái và tiến độ hòa trộn cũ được tăng thêm `dt`.
4. Dựa trên ảnh chụp mới, ta chọn nhiều nhất một cạnh.
5. Nếu chuyển, trạng thái đích bắt đầu với tuổi 0 tại ranh giới này. Không lấy `dt` vừa dùng cộng thêm lần nữa cho đích.
6. Phần còn lại trong tick không được nội suy ngược về thời điểm một ngưỡng thực sự bị vượt. Độ trễ quyết định phụ thuộc kích thước tick.

Quy tắc cuối rất quan trọng. Đây là bộ máy **lấy mẫu theo tick**, không phải bộ giải sự kiện thời gian liên tục. Nếu clip dài 1 giây đang có tuổi 0,9 và tick kế tiếp dài 0,2, nó thoát ở ranh giới 1,1 giây. Bộ máy không giả vờ biết chính xác điều kiện khác của thế giới ở mốc 1,0 giây. Nếu dự án yêu cầu mốc chính xác hơn, dùng tick nhỏ/cố định hoặc thuật toán phân đoạn thời gian với hợp đồng snapshot phù hợp.

Tạm dừng thì không gọi `step`. `dt=0` bị từ chối, tránh việc lúc dừng vẫn tiêu thụ sự kiện trong một lượt “không có thời gian”. Lớp lệnh phải giữ hoặc bỏ đầu vào lúc pause theo chính sách riêng. Không truyền `Infinity`, `NaN`, thời gian âm hoặc một giây treo ứng dụng rồi trông chờ clip tự xử lý hợp lý.

### 5.2. Tuổi trạng thái không phải thời gian chuẩn hóa của mọi clip

Với clip có độ dài `D` giây và tốc độ phát 1, thời gian chuẩn hóa có thể viết là `u = age / D`. Với clip lặp, phần thập phân biểu diễn pha trong vòng lặp; với clip một lần, ta có thể chặn `u` trong `[0,1]` khi lấy mẫu tư thế. Không chặn tuổi lưu trữ về 1 giây nếu nó còn được dùng để biết clip đã chạy bao lâu.

Nếu tốc độ phát là `r`, đồng hồ clip có thể tiến thêm `dt × r`, còn đồng hồ trạng thái vẫn tăng `dt`. Khi thay đổi `r` giữa chừng, dùng `age × r_hiện_tại` sẽ nhảy vị trí clip vì áp tốc độ mới lên cả quá khứ. Bản mẫu cố ý cố định tốc độ bằng 1 để không giấu vấn đề này. Muốn mở rộng, thêm đồng hồ clip riêng và kiểm thử tạm dừng, đảo chiều nếu hỗ trợ, cùng thời điểm thoát khi `r=0`.

### 5.3. Thời gian thoát và thời gian hòa trộn là hai đại lượng

`Wave` dài 1 giây. Cạnh kết thúc được phép khi tuổi đạt 1 giây. Hòa trộn ra có thể kéo dài 0,10 giây sau đó. Hai giá trị không phải một. Tăng thời gian hòa trộn không buộc lời chào phải được nhìn thấy đủ lâu; điều kiện thoát mới quyết định điều đó.

Ngược lại, chờ hết clip không giải quyết tư thế giật nếu đích khác quá nhiều. Cần thời gian hòa trộn, tư thế tiếp nối, đồng bộ pha hoặc chỉnh nội dung clip. Khi chân đã tiếp đất mà vẫn phải chờ clip trên không hết một vòng, người chơi nhìn thấy sự chậm trễ do **quy tắc thoát**, không phải do thiếu độ mượt.

## 6. Thiết kế máy trạng thái cho người hướng dẫn khu vườn

### 6.1. Trạng thái và tuổi thọ

| Trạng thái | Ý nghĩa | Kiểu lấy mẫu | Quy tắc ra chính |
|---|---|---|---|
| `Idle` | Ở mặt đất, không trình bày bước đi | Lặp | Chốt đi bật, yêu cầu chào hoặc quyền cao hơn |
| `Walk` | Ở mặt đất, đang trình bày bước đi | Lặp | Chốt đi tắt, yêu cầu chào hoặc quyền cao hơn |
| `Wave` | Lời chào trang trí một lần | Một lần, 1 giây | Hoàn thành hoặc bị ghế/mất sàn ngắt |
| `Air` | Không có quyền giữ của ghế và không chạm sàn | Lặp | Đã chạm sàn hoặc ghế giữ |
| `Seat` | Hệ tương tác đang giữ nhân vật ở ghế | Lặp | Hệ tương tác trả quyền |

Tất cả trạng thái dùng cùng bộ khung giả lập; không cần nạp lại tài nguyên trong callback mỗi khi vào trạng thái. Trong code kiểm thử ta dùng đối tượng bất biến và tạo máy mới để dễ quan sát; khi tối ưu engine, có thể dùng cấu trúc tái sử dụng miễn vẫn giữ hợp đồng quyết định.

### 6.2. Bảng chuyển theo ưu tiên

Số ưu tiên lớn hơn thắng. Các cạnh đánh dấu “khẩn” được phép cắt mọi chuyển tiếp đang chạy, không phụ thuộc ưu tiên của chuyển tiếp cũ. Với cạnh thường, chỉ được bắt đầu nếu không có hòa trộn hoặc ưu tiên của cạnh mới lớn hơn cạnh đã tạo hòa trộn hiện tại.

| Mã cạnh | Điều kiện nguồn và đầu vào | Đích | Ưu tiên | Hòa trộn | Khẩn |
|---|---|---|---:|---:|---|
| `sit` | Chưa `Seat`, `seated=true` | `Seat` | 100 | 0,06 s | Có |
| `stand` | Đang `Seat`, `seated=false` | `Air` nếu chưa chạm sàn; ngược lại nhóm mặt đất | 100 | 0,06 s | Có |
| `air` | Không ngồi, chưa `Air`, `grounded=false` | `Air` | 90 | 0,05 s | Có |
| `land` | Đang `Air`, không ngồi, `grounded=true` | `Walk` hoặc `Idle` theo chốt | 80 | 0,08 s | Có |
| `wave` | `Idle`/`Walk`, có sàn, không ngồi, yêu cầu mới | `Wave` | 60 | 0,10 s | Không |
| `waveDone` | Đang `Wave`, có sàn, không ngồi, tuổi ít nhất 1 s | Nhóm mặt đất | 50 | 0,10 s | Không |
| `move` | `Idle`, có sàn, không ngồi, chốt bật | `Walk` | 30 | 0,12 s | Không |
| `stop` | `Walk`, có sàn, không ngồi, chốt tắt | `Idle` | 30 | 0,12 s | Không |

Tại cùng tick, `seated=true` và yêu cầu chào mới thì `sit` thắng và lời chào bị bỏ. Tại `Idle`, tốc độ vừa vượt ngưỡng và có yêu cầu chào mới thì `wave` thắng `move`. Khi `Wave` hết thời gian, chốt di chuyển đã được cập nhật liên tục nên có thể trở thẳng về `Walk`, không cần qua `Idle` thêm một tick.

Chính sách khẩn không có nghĩa trạng thái đó được chạy gameplay nguy hiểm hay có quyền sửa thế giới. Nó chỉ quyết định **khả năng cắt chuyển tiếp trình bày**. `land` có ưu tiên 80 nhưng vẫn được cắt hòa trộn vào `Air` ưu tiên 90, để tiếp xúc sàn mới nhất được thể hiện. Nếu chỉ so sánh số ưu tiên, trường hợp này sẽ bị chặn thêm vài tick.

### 6.3. Luồng xử lý ở một ranh giới

```mermaid
flowchart TD
    A["Ảnh chụp gameplay cuối tick"] --> B["Kiểm tra toàn bộ dữ liệu và dt"]
    B --> C["Tăng đồng hồ của trạng thái cũ"]
    C --> D["Cập nhật chốt vận tốc có vùng trễ"]
    D --> E["Xây các cạnh hợp lệ từ cùng snapshot"]
    E --> F["Lọc quyền ngắt chuyển tiếp"]
    F --> G["Chọn ưu tiên cao nhất, nhiều nhất một cạnh"]
    G --> H{"Có cạnh được chọn?"}
    H -->|"Không"| I["Giữ trạng thái, ghi mốc sự kiện đã quan sát"]
    H -->|"Có"| J["Chụp tư thế đang thấy, đặt tuổi đích về 0"]
    J --> K["Khởi tạo hòa trộn nguồn chụp sang đích"]
    I --> L["Trả máy mới và dữ liệu chẩn đoán"]
    K --> L
    B -->|"Không hợp lệ"| M["Báo lỗi, máy cũ không thay đổi"]
```

Điểm khó không nằm ở số ô mà ở việc **mọi cạnh nhìn cùng một ảnh chụp**. Nếu xét `grounded` trước cập nhật vật lý nhưng xét `speed` sau cập nhật vật lý, bộ máy có thể đưa ra quyết định chưa từng đúng trong bất kỳ trạng thái thực nào của thế giới.

## 7. Hòa trộn và ngắt mà không làm mất tính liên tục của tư thế

### 7.1. Mô hình nguồn chụp của bài

Bản mẫu không có xương hay quaternion. Một tư thế được rút gọn thành một số vô hướng, có thể tưởng tượng là góc nâng tay chuẩn hóa. Khi chuyển ở thời điểm `t0`, ta chụp giá trị đang hiển thị `p0`. Clip đích trả giá trị `p1(age)` và trọng số tiến dần từ 0 đến 1:

`pose = (1 - w) × p0 + w × p1(age)`

Trong đó `x = clamp(elapsed / duration, 0, 1)` và `w = x² × (3 - 2x)`. Hàm trọng số này có độ dốc bằng 0 ở hai đầu, nhưng điều đó không tự bảo đảm vận tốc tư thế tổng thể liên tục vì clip đích vẫn chuyển động. Đây là đường cong hòa trộn minh họa, không phải bằng chứng chất lượng hoạt ảnh.

Nếu có ngắt giữa chừng, chụp **tư thế tổng hợp hiện tại**, không lấy lại clip nguồn đầu tiên và cũng không nhảy đến tư thế đích chưa đạt. Nhờ `w=0` ở lúc bắt đầu chuyển mới, giá trị hiển thị ngay tại ranh giới được giữ nguyên.

Nguồn chụp là một lựa chọn đơn giản có giới hạn: nó không tiếp tục chuyển động của nguồn trong thời gian hòa trộn. Với clip chân đang bước, nguồn bị đóng băng có thể trông không tự nhiên. Engine thực có thể tiếp tục lấy mẫu nguồn, dùng nhiều lớp, đồng bộ pha hoặc xử lý quán tính chuyển động. Không đồng nhất mô hình số này với toàn bộ hệ thống blend của engine.

### 7.2. Ba loại lỗi khác nhau khi chuyển

1. **Giật tư thế:** giá trị vừa trước và ngay sau ranh giới khác nhau. Chụp đúng nguồn và bắt đầu ở trọng số 0 giải quyết lỗi này trong mô hình vô hướng.
2. **Giật tốc độ:** tư thế liên tục nhưng đạo hàm thay đổi đột ngột. Cần kiểm tra đường chuyển, clip và kỹ thuật blend; không thể chỉ nhìn hai mẫu đầu/cuối.
3. **Sai nghĩa:** chuyển mượt sang `Idle` trong khi nhân vật đang rời mặt đất. Đây là lỗi điều kiện, dù đường cong hòa trộn đẹp đến đâu.

Tách ba loại giúp chẩn đoán đúng. Chỉnh thời gian blend để che sai nghĩa thường làm phản hồi chậm hơn. Chỉnh ngưỡng vận tốc không chữa được nguồn tư thế bị chọn sai khi ngắt.

### 7.3. Vì sao không cho mọi cạnh ngắt mọi lúc?

Nếu `move` và `stop` liên tục ngắt nhau, chuyển tiếp có thể không bao giờ đạt trọng số 1. Vùng trễ đã giảm tình huống đó nhưng không thay thế chính sách ngắt. Bài khóa các cạnh thường cùng ưu tiên trong thời gian hòa trộn; vì vậy, phản ứng đứng/đi có thể trễ đến khi hòa trộn 0,12 giây kết thúc rồi đến ranh giới tick kế tiếp.

Đây là đánh đổi cụ thể, không phải tối ưu phổ quát. Với nhân vật cần phản hồi rất nhanh, có thể cho phép ngắt đứng/đi và chụp tư thế hiện tại, nhưng nên kiểm thử tín hiệu đảo liên tục. Với nhân vật nền, khóa ngắn có thể đủ tốt. Hãy đo thời gian từ điều kiện gameplay đến kết quả nhìn thấy, không chỉ đếm số cạnh đã kích hoạt.

## 8. Ví dụ hoàn chỉnh: bộ chọn trạng thái bất biến bằng JavaScript

### 8.1. Cách chạy và phạm vi

**Bối cảnh và đầu vào.** Sản phẩm là bộ hoạt ảnh của người hướng dẫn khu vườn đã mô tả ở mục 1. Khởi tạo bằng `createMachine()` ở `Idle`, dùng bảng chuyển và các hằng số của mục 6; mỗi lời gọi nhận `dt` tính bằng giây cùng `speed`, `grounded`, `seated`, `waveSeq` theo hợp đồng mục 2–5. Đầu vào mặc định để tự chạy từng ca là `snap()`; các giá trị bị thay thế phải được ghi rõ, không lấy ngầm trạng thái từ bài tập trước.

**Sản phẩm đầu ra.** Toàn bộ chương trình bên dưới là một tệp tự chạy, trả máy bất biến, mã cạnh được chọn và danh sách cạnh đủ quyền xét sau mỗi tick; `view(machine)` trả tư thế vô hướng. Bộ kiểm thử in báo cáo JSON được đối chiếu ngay sau mã. Bảng sáu tick ở mục 9 là trace nghiệm thu đầu-cuối cho ca mất sàn, tiếp đất và dừng, kèm bốn lý do thiết kế cùng hai nhánh ngoại lệ; không dùng báo cáo assertion để thay cho bằng chứng hình ảnh.

Sao chép toàn bộ khối dưới vào `animation-fsm-demo.cjs`, rồi chạy `node animation-fsm-demo.cjs` trong một thư mục thực hành của người học. Chương trình không cần thư viện bên ngoài, chỉ dùng mô-đun kiểm thử chuẩn của Node.js. [Tài liệu Assert của Node.js](https://nodejs.org/api/assert.html) mô tả các phép kiểm tra được dùng ở đây.

Mỗi bước trả về máy mới; máy đầu vào và phần hòa trộn được đóng băng. Cách này làm lỗi thay đổi nửa chừng dễ phát hiện. Đây là bản mẫu dễ kiểm thử, không phải khuyến nghị cấp phát nhiều đối tượng trên mỗi khung hình của mọi trò chơi.

Các thông số `.20`, `.10`, `1.0`, `.12` là dữ liệu thiết kế của bài. Khoảng vận tốc `[0,20] m/s` là miền đầu vào của ví dụ; không phải giới hạn vật lý hay quy định chung cho game. Sai số thời gian `1e-9` chỉ dùng cho quy mô thời gian của ví dụ, không phải hằng số chữa mọi phép so sánh số thực.

```javascript
"use strict";
const assert = require("node:assert/strict");

const START_MOVE = 0.20;
const STOP_MOVE = 0.10;
const TIME_EPS = 1e-9;
const CLIPS = Object.freeze({
  Idle: Object.freeze({ duration: 1.6, loop: true, base: 0.0, amp: 0.02 }),
  Walk: Object.freeze({ duration: 0.8, loop: true, base: 0.2, amp: 0.15 }),
  Wave: Object.freeze({ duration: 1.0, loop: false, base: 0.0, amp: 0.8 }),
  Air: Object.freeze({ duration: 0.6, loop: true, base: 0.4, amp: 0.05 }),
  Seat: Object.freeze({ duration: 1.0, loop: true, base: -0.2, amp: 0.01 })
});

function clamp01(x) { return Math.max(0, Math.min(1, x)); }
function clipPose(state, age) {
  const c = CLIPS[state];
  const u = c.loop ? (age % c.duration) / c.duration
                   : clamp01(age / c.duration);
  return c.base + c.amp * Math.sin((c.loop ? 2 : 1) * Math.PI * u);
}
function view(m) {
  const target = clipPose(m.state, m.age);
  if (!m.blend) return target;
  const x = clamp01(m.blend.elapsed / m.blend.duration);
  const w = x * x * (3 - 2 * x);
  return m.blend.sourcePose * (1 - w) + target * w;
}
function seal(m) {
  if (m.blend) Object.freeze(m.blend);
  return Object.freeze(m);
}
function createMachine() {
  return seal({ state: "Idle", age: 0, moving: false,
    lastWaveSeq: 0, blend: null, tick: 0 });
}
function validate(m, dt, s) {
  if (!Number.isFinite(dt) || dt <= 0 || dt > 0.25)
    throw new RangeError("dt must be in (0, 0.25] seconds");
  if (!s || !Number.isFinite(s.speed) || s.speed < 0 || s.speed > 20)
    throw new RangeError("speed must be in [0, 20] m/s");
  if (typeof s.grounded !== "boolean" || typeof s.seated !== "boolean")
    throw new TypeError("grounded and seated must be booleans");
  if (!Number.isSafeInteger(s.waveSeq) || s.waveSeq < m.lastWaveSeq)
    throw new RangeError("waveSeq must be safe, nonnegative and monotonic");
  if (!Number.isSafeInteger(m.tick + 1))
    throw new RangeError("tick overflow; reset in a controlled way");
}
function locomotion(moving) { return moving ? "Walk" : "Idle"; }
function advanced(m, dt) {
  let blend = m.blend ? { ...m.blend, elapsed: m.blend.elapsed + dt } : null;
  if (blend && blend.elapsed + TIME_EPS >= blend.duration) blend = null;
  return { ...m, age: m.age + dt, blend };
}
function candidates(m, s, moving, freshWave) {
  const result = [];
  const add = (id, target, priority, duration, urgent = false) => {
    result.push({ id, target, priority, duration, urgent });
  };
  const groundState = m.state === "Idle" || m.state === "Walk";
  if (s.seated && m.state !== "Seat") add("sit", "Seat", 100, 0.06, true);
  if (!s.seated && m.state === "Seat")
    add("stand", s.grounded ? locomotion(moving) : "Air", 100, 0.06, true);
  if (!s.seated && !s.grounded && m.state !== "Air")
    add("air", "Air", 90, 0.05, true);
  if (!s.seated && s.grounded && m.state === "Air")
    add("land", locomotion(moving), 80, 0.08, true);
  if (!s.seated && s.grounded && groundState && freshWave)
    add("wave", "Wave", 60, 0.10);
  if (!s.seated && s.grounded && m.state === "Wave" &&
      m.age + TIME_EPS >= CLIPS.Wave.duration)
    add("waveDone", locomotion(moving), 50, 0.10);
  if (!s.seated && s.grounded && m.state === "Idle" && moving)
    add("move", "Walk", 30, 0.12);
  if (!s.seated && s.grounded && m.state === "Walk" && !moving)
    add("stop", "Idle", 30, 0.12);
  return result;
}
function step(m, dt, s) {
  validate(m, dt, s); // Nothing has been mutated when validation fails.
  const a = advanced(m, dt);
  let moving = m.moving;
  if (!moving && s.speed >= START_MOVE) moving = true;
  else if (moving && s.speed <= STOP_MOVE) moving = false;
  const freshWave = s.waveSeq > m.lastWaveSeq;
  const eligible = candidates(a, s, moving, freshWave)
    .filter(e => !a.blend || e.urgent || e.priority > a.blend.priority)
    .sort((x, y) => y.priority - x.priority ||
      (x.id < y.id ? -1 : x.id > y.id ? 1 : 0));
  const chosen = eligible[0] || null;
  let next = { ...a, moving, lastWaveSeq: s.waveSeq, tick: m.tick + 1 };
  if (chosen) {
    const sourcePose = view(a);
    next = { ...next, state: chosen.target, age: 0,
      blend: { sourcePose, elapsed: 0, duration: chosen.duration,
        priority: chosen.priority, via: chosen.id } };
  }
  return Object.freeze({ machine: seal(next),
    transition: chosen ? chosen.id : null,
    eligible: Object.freeze(eligible.map(e => e.id)),
    freshWave });
}
function snap(overrides = {}) {
  return { speed: 0, grounded: true, seated: false, waveSeq: 0, ...overrides };
}

let checks = 0;
function eq(a, b) { checks++; assert.deepEqual(a, b); }
function ok(a) { checks++; assert.ok(a); }
function near(a, b, eps = 1e-10) { checks++; assert.ok(Math.abs(a - b) <= eps); }
function throws(fn) { checks++; assert.throws(fn); }

// Hysteresis at both exact boundaries; enough dt to finish previous blends.
let m = createMachine();
const hysteresisStates = [];
for (const speed of [0.19, 0.20, 0.15, 0.11, 0.10, 0.15, 0.20]) {
  m = step(m, 0.25, snap({ speed })).machine;
  hysteresisStates.push(m.state);
}
eq(hysteresisStates, ["Idle", "Walk", "Walk", "Walk", "Idle", "Idle", "Walk"]);

// No repeated self-entry: an unchanged state keeps its elapsed time.
m = createMachine();
m = step(m, 0.25, snap()).machine;
m = step(m, 0.25, snap()).machine;
near(m.age, 0.5);
eq(m.state, "Idle");

// New Wave wins over locomotion in the same snapshot.
let result = step(createMachine(), 0.05, snap({ speed: 0.4, waveSeq: 1 }));
eq(result.transition, "wave");
eq(result.eligible, ["wave", "move"]);
eq(result.machine.state, "Wave");
eq(result.machine.moving, true);

// Same event is not replayed after Wave completes; return directly to Walk.
m = result.machine;
for (let i = 0; i < 4; i++) m = step(m, 0.25, snap({ speed: 0.4, waveSeq: 1 })).machine;
eq(m.state, "Walk");
near(m.age, 0);
m = step(m, 0.25, snap({ speed: 0.4, waveSeq: 1 })).machine;
eq(m.state, "Walk");
near(m.age, 0.25);

// Request observed in Air is deliberately discarded, not played on landing.
result = step(createMachine(), 0.05, snap({ grounded: false, waveSeq: 1 }));
eq(result.transition, "air");
eq(result.machine.lastWaveSeq, 1);
m = step(result.machine, 0.02, snap({ grounded: true, waveSeq: 1 })).machine;
eq(m.state, "Idle"); // urgent landing interrupts higher-priority air blend
ok(m.blend && m.blend.via === "land");

// Seat wins even when a sample says not grounded and has a new Wave.
result = step(createMachine(), 0.1,
  snap({ seated: true, grounded: false, waveSeq: 1 }));
eq(result.transition, "sit");
eq(result.machine.state, "Seat");
m = step(result.machine, 0.02,
  snap({ seated: false, grounded: false, waveSeq: 1 })).machine;
eq(m.state, "Air");
eq(m.blend.via, "stand");

// Equal-priority locomotion waits for the old blend to finish.
m = step(createMachine(), 0.01, snap({ speed: 0.4 })).machine;
result = step(m, 0.01, snap());
eq(result.machine.state, "Walk");
eq(result.transition, null);
result = step(result.machine, 0.12, snap());
eq(result.transition, "stop");

// Interrupt from the actually displayed pose, not the original source clip.
m = step(createMachine(), 0.02, snap({ speed: 0.4 })).machine;
const beforeInterrupt = view(advanced(m, 0.05));
result = step(m, 0.05, snap({ speed: 0.4, waveSeq: 1 }));
eq(result.transition, "wave");
near(view(result.machine), beforeInterrupt);
near(result.machine.blend.elapsed, 0);
near(result.machine.age, 0);

// No buffer: a second request during Wave is observed and then forgotten.
m = step(createMachine(), 0.1, snap({ waveSeq: 1 })).machine;
m = step(m, 0.25, snap({ waveSeq: 2 })).machine;
eq(m.state, "Wave");
eq(m.lastWaveSeq, 2);
for (let i = 0; i < 3; i++) m = step(m, 0.25, snap({ waveSeq: 2 })).machine;
eq(m.state, "Idle");
m = step(m, 0.25, snap({ waveSeq: 2 })).machine;
eq(m.state, "Idle");

// Invalid calls do not modify the old immutable machine.
const old = createMachine();
for (const dt of [0, -0.1, 0.251, NaN, Infinity])
  throws(() => step(old, dt, snap()));
for (const speed of [-1, 20.1, NaN, Infinity])
  throws(() => step(old, 0.1, snap({ speed })));
for (const waveSeq of [-1, 1.5, Number.MAX_SAFE_INTEGER + 1])
  throws(() => step(old, 0.1, snap({ waveSeq })));
throws(() => step(old, 0.1, snap({ grounded: "yes" })));
throws(() => step(old, 0.1, snap({ seated: 0 })));
eq(old, createMachine());
ok(Object.isFrozen(old));
const observed = step(old, 0.1, snap({ waveSeq: 3 })).machine;
throws(() => step(observed, 0.1, snap({ waveSeq: 2 })));

// Seeded regression stream. It tests invariants, not the whole visual experience.
let seed = 123456789;
function random() {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return seed / 4294967296;
}
m = createMachine();
let sequence = 0;
for (let i = 0; i < 1000; i++) {
  if (random() < 0.08) sequence++;
  const s = snap({ speed: [0, 0.15, 0.4][Math.floor(random() * 3)],
    grounded: random() >= 0.15, seated: random() < 0.04, waveSeq: sequence });
  const dt = [0.01, 0.016, 0.05, 0.2, 0.25][Math.floor(random() * 5)];
  const previous = m;
  result = step(m, dt, s);
  m = result.machine;
  ok(Object.hasOwn(CLIPS, m.state));
  ok(Number.isFinite(view(m)) && view(m) >= -0.25 && view(m) <= 0.85);
  eq(m.tick, i + 1);
  eq(m.lastWaveSeq, sequence);
  ok(m.age >= 0 && Number.isFinite(m.age));
  ok(Object.isFrozen(m) && (!m.blend || Object.isFrozen(m.blend)));
  if (result.transition) {
    near(m.age, 0);
    near(view(m), view(advanced(previous, dt)));
  } else near(m.age, previous.age + dt);
}

console.log(JSON.stringify({ checks, hysteresisStates,
  finalState: m.state, finalTick: m.tick, observedWaveSeq: m.lastWaveSeq }, null, 2));
```

Kết quả chạy bộ kiểm thử nhúng là `checks=7511`, `finalState="Walk"`, `finalTick=1000`, `observedWaveSeq=71`. Dãy trạng thái vùng trễ là `Idle, Walk, Walk, Walk, Idle, Idle, Walk`. Đây là số phép kiểm tra đã thực thi trên mô hình CPU trong bài, không phải điểm chất lượng hình ảnh hay số ca gameplay được bao phủ đầy đủ.

### 8.2. Đọc chương trình theo trách nhiệm

`validate` được gọi trước mọi phép tính có thể tạo máy mới. Với mã bên ngoài tự sửa cấu trúc nội bộ, ví dụ không cung cấp bộ kiểm tra schema máy đầy đủ; hợp đồng là máy được tạo bởi `createMachine` rồi chỉ thay bằng kết quả `step`. Đóng băng giúp chặn sửa nhầm ở chế độ strict, nhưng không biến đầu vào bất kỳ thành dữ liệu hợp lệ.

`advanced` chỉ tiến thời gian, chưa chọn cạnh. Tách hàm này cho phép kiểm tra tư thế tại đúng thời điểm ngắt. `candidates` không sửa máy, không phát sự kiện và không biết engine. `step` là nơi quyết định chính sách mốc sự kiện và commit nhiều nhất một cạnh. `view` không ra quyết định, chỉ lấy mẫu kết quả.

Các bài kiểm thử kiểm tra cả điều **không được xảy ra**: không tái nhập `Idle` mỗi tick, không phát lại một yêu cầu cũ, không chờ hết hòa trộn vào `Air` mới được thể hiện tiếp đất, không tiêu thụ dữ liệu lỗi rồi để lại một nửa trạng thái đã cập nhật.

Một nghìn mẫu giả ngẫu nhiên với hạt giống cố định hữu ích cho hồi quy, nhưng không bao phủ mọi dãy đầu vào. Các kiểm tra có chủ đích quanh ngưỡng và ưu tiên vẫn cần thiết. Đổi hạt giống có thể tìm thêm trường hợp nhưng không thay thế một đặc tả đúng.

### 8.3. Những gì chương trình cố ý chưa làm

- Không tạo chuyển động thế giới, trọng lực hay kết quả tiếp xúc sàn.
- Không xử lý root motion; không có hai hệ cùng di chuyển gốc nhân vật.
- Không có layer xương, mask tay/thân hoặc cộng tư thế additive.
- Không hòa trộn quaternion, không đồng bộ pha chân và không sửa trượt chân.
- Không triển khai buffer đầu vào, hàng đợi tương tác hay đảm bảo sự kiện đa máy.
- Không có callback chơi âm thanh hoặc cấp phần thưởng từ mốc clip.
- Không suy ra chất lượng hình ảnh từ việc các assertion đều qua.

Khi mở rộng, hãy chọn một mục cụ thể, bổ sung dữ liệu và kiểm thử tương ứng. Thêm tất cả vào một hàm lớn ngay sẽ làm mất lợi thế của mô hình nhỏ có thể tái hiện.

## 9. Theo dõi một tình huống cụ thể từ dữ kiện đến kết quả

Xét một lần chạy mới. Mỗi hàng là một lời gọi độc lập kế tiếp của cùng máy; các snapshot không ghi khác thì `grounded=true`, `seated=false`. Cột tuổi là tuổi **sau khi xử lý hàng đó**, không phải tuổi trước khi xét cạnh.

| Tick | `dt` | `speed` | `waveSeq` | Dữ kiện thêm | Cạnh được chọn | Trạng thái và tuổi sau tick |
|---:|---:|---:|---:|---|---|---|
| 1 | 0,05 | 0,30 | 0 | Không | `move` | `Walk`, 0 s |
| 2 | 0,05 | 0,30 | 1 | Không | `wave` | `Wave`, 0 s |
| 3 | 0,10 | 0,30 | 1 | `grounded=false` | `air` | `Air`, 0 s |
| 4 | 0,02 | 0,30 | 1 | `grounded=true` | `land` | `Walk`, 0 s |
| 5 | 0,10 | 0,15 | 1 | Không | Không | `Walk`, 0,10 s |
| 6 | 0,10 | 0,10 | 1 | Không | `stop` | `Idle`, 0 s |

Tại tick 2, ưu tiên 60 cho phép `wave` cắt hòa trộn `move` ưu tiên 30 chưa xong. Tại tick 3, điều kiện mất sàn có quyền khẩn. Tại tick 4, `land` được phép cắt hòa trộn `air` dù 80 nhỏ hơn 90, vì quyền khẩn là một trục chính sách riêng. Tại tick 5, vận tốc 0,15 nằm trong vùng trễ nên chốt vẫn bật. Tại tick 6, vận tốc đúng ngưỡng dưới làm chốt tắt.

Bốn quyết định thiết kế đáng lưu ý:

1. **Lấy vận tốc thực và ảnh chụp sau gameplay:** tránh clip đi dựa vào nút đang giữ khi nhân vật không thể di chuyển.
2. **Chào không được buffer:** một tín hiệu trang trí không trở thành hành vi bất ngờ sau khi điều kiện đã thay đổi. Nếu sản phẩm cần khác, đổi đặc tả trước.
3. **Nguồn chuyển tiếp là tư thế tổng hợp:** ngắt không quay ngược về nguồn cũ, giữ tính liên tục giá trị trong mô hình.
4. **Điều kiện khẩn không bị khóa bởi blend:** bộ hoạt ảnh phản ánh thay đổi tiếp xúc và quyền ghế tại ranh giới sớm nhất của bộ máy, thay vì chờ một chuyển tiếp trang trí.

Hai tình huống biên làm rõ giới hạn:

- Nếu tick 3 dài 0,30 giây, lời gọi bị từ chối trước khi đổi trạng thái; lớp điều khiển vòng lặp phải chia nhỏ hoặc đưa ra chính sách hồi phục. Không âm thầm chặn `dt` xuống 0,25 rồi làm đồng hồ chậm hơn thời gian mô phỏng mà không báo.
- Nếu tick 4 có `waveSeq=2`, sự kiện mới được quan sát nhưng nguồn vẫn là `Air`, nên chỉ `land` hợp lệ. Lời chào số 2 bị bỏ; tick kế tiếp với cùng số không phát lại. Đây là kết quả dự kiến của chính sách, không phải mất sự kiện do lỗi lập trình.

Đầu ra chẩn đoán nên hiển thị mã cạnh, tuổi trước/sau, chốt vận tốc, trạng thái blend và mốc sự kiện. Chỉ ghi “đổi sang Walk” không đủ biết đó là tiếp đất, đứng dậy hay kết thúc lời chào.

## 10. Đưa mô hình vào engine mà không đánh mất hợp đồng

### 10.1. Tích hợp theo một chiều

Trình tự hợp lý là cập nhật gameplay, chốt các tham số trình bày, chạy bộ chọn trạng thái rồi lấy mẫu hoạt ảnh ở pha engine phù hợp. Không để một callback hoạt ảnh tự ghi ngược `grounded` chỉ vì clip tiếp đất đã bắt đầu. Nhân vật có thể bước khỏi bục trong khi clip chưa đổi xong; thế giới không chờ hình ảnh đồng ý mới thay đổi.

Nếu dùng root motion, phải chọn ai sở hữu dịch chuyển gốc, cách ghép với va chạm và thời điểm trả kết quả. Không vừa cộng vận tốc ở controller vừa áp lại toàn bộ root motion mà không có quy tắc, vì có thể nhân đôi dịch chuyển. Nội dung này cần một thiết kế riêng; FSM không tự giải quyết chỉ bằng thêm một trạng thái.

Với callback vào/ra, chỉ dùng cho việc trình bày có thể hủy hoặc chẩn đoán: bật hiệu ứng nhỏ, đổi mask hoặc ghi trace. Một phần thưởng gameplay không nên phụ thuộc duy nhất vào việc callback cuối clip có được gọi hay không; clip có thể bị ngắt, đổi tốc độ, bỏ cập nhật khi xa hoặc bị thay tài nguyên. Hệ gameplay sở hữu quyết định thưởng, hoạt ảnh nhận sự kiện để thể hiện.

### 10.2. Đối chiếu Unity

Unity cung cấp các kiểu tham số như số thực, số nguyên, Boolean và trigger cho Animator. Đừng thay trực tiếp `waveSeq` bằng trigger rồi giả định mọi chính sách bỏ/giữ sự kiện vẫn giống ví dụ; hãy xác định nơi nhận lệnh và nơi tiêu thụ trigger. [Animation Parameters của Unity](https://docs.unity3d.com/6000.0/Documentation/Manual/AnimationParameters.html).

Các thiết lập Exit Time, thời gian chuyển tiếp và quyền ngắt là những mục khác nhau. Khi ánh xạ bảng thiết kế, kiểm tra cả điều kiện lẫn thiết lập thời gian; không chỉ nhìn mũi tên trong Animator. Chính sách ưu tiên/ngắt của mã mẫu không phải mô phỏng đầy đủ cơ chế xếp xét chuyển tiếp của Unity. [Animation transitions của Unity](https://docs.unity3d.com/6000.0/Documentation/Manual/class-Transition.html).

Với một đồ thị thật, hãy tạo ca kiểm thử trong đúng phiên bản dự án: bắt đầu từ từng trạng thái, kích hai điều kiện cùng tick, ngắt giữa chuyển tiếp và so trace với bảng mong đợi. Tên thuộc tính giống nhau giữa các phiên bản không thay cho việc xác nhận kết quả.

### 10.3. Đối chiếu Godot

Trong Godot, `AnimationTree` điều khiển việc kết hợp các hoạt ảnh được cung cấp bởi `AnimationPlayer`; nó không chứa chính các clip theo cùng vai trò của `AnimationPlayer`. Tách nguồn dữ liệu khỏi bộ quyết định giúp việc ánh xạ dễ hiểu hơn. [Using AnimationTree](https://docs.godotengine.org/en/stable/tutorials/animation/animation_tree.html).

Chuyển tiếp của state machine có các chế độ chuyển thời điểm, điều kiện tiến và cấu hình hòa trộn. Chế độ cho phép dùng khi `travel()` không đồng nghĩa tự tiến; cần đọc `advance_mode` đúng. Khi điều khiển playback, cũng cần hiểu đường đi qua đồ thị thay vì mặc định một yêu cầu đích là cạnh trực tiếp. [AnimationNodeStateMachineTransition](https://docs.godotengine.org/en/stable/classes/class_animationnodestatemachinetransition.html), [AnimationNodeStateMachinePlayback](https://docs.godotengine.org/en/stable/classes/class_animationnodestatemachineplayback.html).

Trong cả hai engine, khóa phiên bản tài liệu theo dự án trước khi sao chép tên API. Các liên kết `stable` có thể thay đổi nội dung theo bản phát hành. Bài này chỉ đối chiếu cơ chế, không tuyên bố đã chạy scene hay xác minh hình ảnh trong Unity/Godot.

## 11. Giữ đồ thị nhỏ khi sản phẩm lớn hơn

### 11.1. Gom nhóm khi quy tắc thực sự dùng chung

Khi thêm chạy, đi chậm, lùi và đi ngang, không nhất thiết thêm cạnh giữa mọi cặp. Một nhóm `Locomotion` có thể chứa blend tree theo vận tốc địa phương, còn FSM cấp ngoài chọn giữa di chuyển mặt đất, ở trên không và tương tác ghế.

Tuy vậy, gom nhóm không có nghĩa giấu mọi khác biệt. Nếu một tư thế có quy tắc thoát hay sự kiện riêng không thể biểu diễn hợp lý bằng tham số, nó có thể xứng đáng là trạng thái con. Thiết kế phân cấp nên làm giảm số quy tắc lặp, không chỉ giảm số ô nhìn thấy bằng cách giấu chúng vào nhiều màn hình.

### 11.2. Layer không thay thế phân quyền

Có thể muốn tay chào trong khi chân vẫn đi. Lúc đó, lớp thân trên có FSM riêng và mask, còn lớp chân tiếp tục nhận vận tốc. Ta không cần nhân toàn bộ trạng thái thành `WalkWave`, `IdleWave`, `AirWave` nếu điều kiện độc lập.

Nhưng hai layer cùng điều khiển một xương phải có quy tắc kết hợp, thứ tự và trọng số. Ngoài ra, việc ghế giữ nhân vật có cho phép chào tay không vẫn là một quyết định sản phẩm. Chia thành hai đồ thị không tự biến hai hành vi thành độc lập về nghĩa.

### 11.3. Dữ liệu cấu hình và kiểm tra trước khi chạy

Khi chuyển cạnh sang dữ liệu, kiểm tra: trạng thái đích tồn tại; thời gian hòa trộn hữu hạn và không âm; mã cạnh duy nhất; độ dài clip dương; cạnh tự nhập được bật có chủ đích; các trạng thái có đường ra hợp lý; trạng thái ban đầu hợp lệ. Đồ thị có đường đi về mặt cấu trúc chưa bảo đảm điều kiện thực tế cho phép đi qua.

Một kiểm tra khả năng tới được giúp phát hiện trạng thái mồ côi, nhưng không chứng minh không bị kẹt vì các guard luôn sai. Cần kịch bản dữ liệu, trace và kiểm thử điều kiện. Ngược lại, trạng thái không có đường ra có thể hợp lệ cho một màn kết thúc; kết luận lỗi phải dựa vào mục đích thiết kế.

Không cần đọc chuỗi biểu thức từ nguồn không tin cậy rồi thực thi tùy ý để cấu hình guard. Với bộ máy nhỏ, dùng mã điều kiện đã biết và dữ liệu tham số có kiểm tra thường đủ. Tách dữ liệu nội dung khỏi quyền thực thi là một phần của thiết kế công cụ an toàn.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra và sửa |
|---|---|---|
| `Idle`/`Walk` đổi liên tục quanh một vận tốc | Dùng một ngưỡng hoặc nhiễu đầu vào | Ghi vận tốc và chốt; thêm hai ngưỡng có vùng trễ với đơn vị rõ |
| Clip luôn ở tư thế đầu | Tái nhập cùng trạng thái hoặc gọi play-reset mỗi tick | Ghi tuổi; chỉ commit khi có cạnh thực sự, cấm self-entry mặc định |
| Vẫy chào muộn sau khi hạ xuống đất | Yêu cầu trang trí bị giữ không thời hạn | Chọn bỏ hoặc buffer có hạn; ghi mốc yêu cầu quan sát và chính sách |
| Chào nhiều lần từ một lần bấm | Boolean kéo dài bị hiểu là sự kiện mới | Dùng cạnh lên hoặc mã tăng dần; xác định ai tiêu thụ |
| Tiếp đất nhưng vẫn lơ lửng trong một đoạn | Điều kiện đúng nhưng bị khóa bởi blend | Ghi cạnh hợp lệ và lý do chặn; cho `land` quyền ngắt phù hợp |
| Nhảy tư thế khi ngắt | Nguồn chuyển tiếp mới là clip cũ, không phải tư thế đang thấy | Chụp/khôi phục đúng kết quả tổng hợp hoặc dùng cơ chế engine thích hợp |
| Đổi trạng thái đúng nhưng chân trượt | Tốc độ clip, vận tốc thực hoặc pha chân không khớp | Đo riêng dịch chuyển và chu kỳ bước; không chỉ sửa ngưỡng FSM |
| Kết quả thay đổi khi đảo thứ tự kiểm tra | Nhiều guard đúng mà không có phân xử | Viết bảng ưu tiên và quy tắc hòa; dùng cùng snapshot |
| Clip một lần không thoát | Đồng hồ bị reset, tốc độ bằng 0 hoặc cửa sổ thoát sai | Ghi đồng hồ trạng thái/clip riêng; kiểm tra độ dài và chính sách thời gian |
| Hoạt ảnh quyết định sai sau một khung treo | `dt` quá lớn bị xử lý ngầm hoặc cộng hai lần | Chốt giới hạn tick; kiểm tra tuổi cũ/đích; có chính sách hồi phục rõ |
| Mất phản hồi khi đang pause | Gọi cập nhật `dt=0` và tiêu thụ input | Không gọi hoặc thiết kế lớp nhận lệnh riêng; kiểm thử pause/resume |
| Kết quả engine khác bản mẫu | Đồng nhất tên thuộc tính với cùng ngữ nghĩa | Tạo ca tối thiểu trong đúng phiên bản; so guard, exit time, interruption và callback |

Một trace hữu ích không chỉ ghi trạng thái sau tick mà còn ghi **vì sao cạnh khác không thắng**. Chẳng hạn `move` có thể hợp lệ nhưng thua `wave`, còn `stop` có thể đúng về ý định nhưng bị blend cùng ưu tiên chặn. Hai tình huống cần bản sửa khác nhau.

Không bật log vô hạn cho mọi nhân vật trên bản phát hành. Có thể chọn một thực thể, dùng bộ đệm vòng giới hạn và bật theo yêu cầu chẩn đoán. Tối ưu log sau khi đã giữ đủ thông tin để tái hiện; xóa hết dữ kiện khiến mỗi lỗi hình ảnh lại trở thành phỏng đoán.

## 13. Bài thực hành

Các bài độc lập, trừ khi đề ghi rõ một chuỗi dùng cùng máy. Không dùng kết quả trạng thái của bài trước cho bài sau. Đáp án nằm trong khối tự đối chiếu phía dưới.

### Bài 1: Tính chốt và chuyển đứng/đi

Khởi tạo máy mới. Gọi liên tiếp với `dt=0.25`, `grounded=true`, `seated=false`, `waveSeq=0`; vận tốc theo thứ tự là `0.15, 0.20, 0.15, 0.10, 0.15, 0.21`. Viết sau mỗi tick: chốt di chuyển, trạng thái và mã cạnh. Dùng đúng phép so sánh bao gồm dấu bằng tại hai ngưỡng.

### Bài 2: Xung đột ưu tiên và sự kiện không buffer

Khởi tạo máy mới. Tick A có `dt=0.1`, `speed=0.4`, `grounded=true`, `seated=true`, `waveSeq=1`. Tick B có cùng `dt`, tốc độ vẫn 0.4, đã đứng dậy (`seated=false`), có sàn và giữ `waveSeq=1`. Tick C giống B nhưng `waveSeq=2`.

Cho biết cạnh và trạng thái sau từng tick. Lời chào số 1 có phát lại tại B không? Vì sao số 2 tại C lại khác? Nêu quyền ngắt dùng ở B và điều kiện blend còn ảnh hưởng đến C.

### Bài 3: Tuổi clip ở ranh giới tick

Khởi tạo máy mới, dùng một tick `dt=0.05` với `waveSeq=1` để vào `Wave`; các đầu vào khác mặc định. Sau đó dùng ba tick `dt=0.25`, rồi một tick `dt=0.20`, cuối cùng một tick `dt=0.10`, luôn giữ `waveSeq=1` và đầu vào mặc định.

Ghi tuổi và trạng thái sau từng tick kể từ khi đã vào `Wave`. Bộ máy thoát đúng tại tuổi 1.0 hay tại một ranh giới khác? Tuổi trạng thái đích có bằng phần dư 0.05 hay không? Dựa trên hợp đồng nào?

### Bài 4: Ngắt chuyển tiếp và tính tư thế

Dùng máy mới. Tick đầu `dt=0.02`, `speed=0.4`, các trường khác mặc định; máy vào `Walk`. Tick sau `dt=0.05`, vẫn `speed=0.4`, nhưng `waveSeq=1`.

Trước khi commit tick thứ hai, tính nguồn Idle đã chụp ở tick đầu, tư thế Walk tại tuổi 0.05, trọng số của blend cũ ở `0.05/0.12`, và tư thế tổng hợp. Tư thế ngay sau khi bắt đầu `Wave` phải bằng bao nhiêu? Làm tròn kết quả cuối tới sáu chữ số thập phân. Không lấy tư thế Idle tại tổng thời gian 0.07 làm nguồn mới.

### Bài 5: Tìm lỗi trong một thiết kế tưởng hợp lý

Một đồng nghiệp dùng ba quy tắc: `speed > 0` thì phát lại `Walk`; `wave=true` thì phát lại `Wave`; khi nhận callback hết clip `Wave` thì đổi phần thưởng nhiệm vụ. Hãy chỉ ra ít nhất bốn vấn đề độc lập và đề xuất một bản sửa cho từng vấn đề. Không chỉ trả lời “thêm FSM”.

### Bài 6: Mở rộng có kiểm thử, không tự tăng phạm vi

Thiết kế trên giấy cơ chế đệm **một** yêu cầu chào tối đa 0.20 giây theo thời gian mô phỏng. Yêu cầu đến khi `Air` có thể đợi tới lúc trở về mặt đất; yêu cầu đến khi `Seat` bị bỏ ngay; yêu cầu đến khi `Wave` bị bỏ; yêu cầu mới thay yêu cầu đang chờ; pause không làm thời gian mô phỏng trôi.

Nêu dữ liệu bổ sung, thứ tự cập nhật tại ranh giới tick, điều kiện hết hạn ở đúng 0.20 giây, thời điểm tiêu thụ khi lời chào thắng, và ít nhất năm ca kiểm thử. Đây là đề thiết kế; không thay trực tiếp chính sách của chương trình gốc rồi tiếp tục gọi kết quả cũ là đúng.

<details>
<summary>Tự đối chiếu các bài tập</summary>

**Bài 1.** Chốt lần lượt `false, true, true, false, false, true`; trạng thái `Idle, Walk, Walk, Idle, Idle, Walk`; cạnh `không, move, không, stop, không, move`. Tick dài 0.25 giúp blend cũ 0.12 kết thúc trước khi xét quyết định tiếp theo. Tại 0.15, kết quả phụ thuộc chốt trước; tại 0.20 bật và tại 0.10 tắt.

**Bài 2.** A chọn `sit`, trạng thái `Seat`; chốt di chuyển vẫn bật và mốc đã quan sát là 1. B chọn `stand`, đích `Walk`; đây là cạnh khẩn, yêu cầu số 1 không còn mới nên không chào. C đến sau 0.1 giây, blend `stand` dài 0.06 đã hoàn thành; yêu cầu số 2 mới và nguồn `Walk` hợp lệ, nên chọn `wave`. Nếu C tới sớm hơn 0.06 giây sau B, blend ưu tiên 100 còn hiệu lực sẽ chặn cạnh `wave` thường ưu tiên 60, đồng thời mốc số 2 vẫn bị quan sát và bỏ theo chính sách gốc.

**Bài 3.** Sau vào `Wave`, tuổi là 0; ba tick 0.25 tạo tuổi 0.25, 0.50, 0.75. Tick 0.20 đưa tuổi lên 0.95, vẫn `Wave`. Tick 0.10 xét ở tuổi 1.05, chọn `waveDone`, đích `Idle` có tuổi 0. Bộ máy không phân đoạn tick và không cộng phần dư 0.05 vào đích. Muốn dùng phần dư phải thiết kế lại hợp đồng thời gian, không chỉ đổi một phép gán.

**Bài 4.** Nguồn đã chụp là `0.02 × sin(2π × 0.02/1.6) ≈ 0.001569182`. Đích Walk ở tuổi 0.05 là `0.2 + 0.15 × sin(2π × 0.05/0.8) ≈ 0.257402515`. Với `x=5/12`, trọng số `w=x²(3−2x)≈0.376157407`. Tư thế tổng hợp là `(1−w)×nguồn + w×đích ≈ 0.097803`. Blend mới vào `Wave` bắt đầu ở trọng số 0 nên giữ đúng giá trị đó tại ranh giới, không lập tức về tư thế đầu Wave là 0.

**Bài 5.** (1) So với 0 dễ rung vì nhiễu: dùng vận tốc phù hợp và vùng trễ có đơn vị. (2) Phát lại mỗi tick reset clip: chỉ commit khi chuyển thực sự, phân biệt đang ở trạng thái với sự kiện vào. (3) Boolean giữ dài không mô tả một lần bấm: dùng cạnh lên/số thứ tự và chính sách tiêu thụ. (4) Không phân xử khi cả đi và chào đúng: có bảng ưu tiên và cùng snapshot. (5) Phần thưởng phụ thuộc callback dễ mất khi clip bị ngắt hoặc thay thế: gameplay quyết định một lần bằng mã nhiệm vụ, hoạt ảnh chỉ phản ánh. Có thể bổ sung kiểm tra không có chính sách tiếp đất, pause và lỗi dữ liệu.

**Bài 6.** Một thiết kế hợp lệ thêm `pendingWave={seq,receivedAt}` và đồng hồ mô phỏng. Ở ranh giới, chốt `now`, bỏ pending nếu `now−receivedAt > 0.20` (đúng 0.20 vẫn còn hạn theo lựa chọn này), ghi nhận yêu cầu mới và áp quy tắc bỏ tại `Seat`/`Wave`, cập nhật điều kiện gameplay, rồi chọn nhiều nhất một cạnh. Nếu một yêu cầu mới đến trong `Air`, nó thay pending và có mốc `receivedAt=now`. Nếu đã ở nhóm mặt đất và pending còn hạn, cạnh chào có thể tham gia; chỉ xóa do tiêu thụ khi cạnh chào thật sự thắng. Nếu cạnh khác thắng, pending có thể ở lại đến hạn trừ khi bước vào trạng thái có quy tắc hủy. Cần phát biểu rõ khi `land` thắng ở tick này: với quy tắc một cạnh/tick, lời chào sớm nhất là tick sau, nên có thể hết hạn trước đó. Ca kiểm thử gồm tới mặt đất ở 0.19 rồi tick chào vẫn trong hạn; kiểm tra đúng 0.20; quá 0.20; yêu cầu mới thay cũ; ngồi ghế hủy; đang chào bỏ yêu cầu mới; pause không tăng tuổi pending; `land` thắng làm yêu cầu hết hạn trước tick kế. Nhiều cách sắp thứ tự khác vẫn hợp lệ nếu đặc tả và đáp án được cập nhật nhất quán.

</details>

## 14. Câu hỏi tự kiểm tra

Tự trả lời bằng lời trước khi nhìn lại code:

1. Vì sao trạng thái gameplay và trạng thái hoạt ảnh không nhất thiết trùng nhau từng tick?
2. Một yêu cầu đã được quan sát có nhất thiết đã được thực hiện không?
3. Vì sao thêm thời gian hòa trộn không chữa được vòng lặp `Idle ↔ Walk` do guard nhiễu?
4. Sau khi đích được chọn, vì sao tư thế vẫn có thể gần nguồn hơn đích?
5. Điều gì xảy ra khi một tick vượt qua mốc cuối clip một lần?
6. Bộ kiểm thử vô hướng qua hết còn thiếu những bằng chứng gì trước khi gọi chuyển động nhân vật là đạt?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Hai tầng có quyền sở hữu khác nhau.** Gameplay xác nhận vị trí, tiếp xúc và tương tác; hoạt ảnh chọn cách trình bày chúng. Tư thế còn đang hòa trộn có thể chưa giống hoàn toàn trạng thái đích, nhưng không được giữ gameplay chờ clip kết thúc.
2. **Không.** `lastWaveSeq` ghi yêu cầu đã quan sát, kể cả khi nhân vật ở `Air`/`Seat` hoặc một cạnh khẩn thắng. Chính sách không buffer bỏ yêu cầu đó để tránh phát lại lời chào muộn; mốc quan sát không phải biên nhận đã thực hiện.
3. **Vì guard vẫn đổi kết quả quanh cùng một biên.** Hòa trộn chỉ thay cách dựng tư thế, có thể làm các chuyển tiếp chồng nhau lâu hơn. Hai ngưỡng bật/tắt và dữ liệu vận tốc đáng tin mới xử lý nguồn rung quyết định.
4. **Vì trạng thái đích và tư thế cuối không đồng nhất.** Khi blend mới bắt đầu, trọng số đích bằng 0; tư thế là nguồn tổng hợp vừa chụp. Trong quá trình blend, trọng số mới tăng, còn clip đích tiếp tục lấy mẫu theo tuổi riêng.
5. **Bộ máy chỉ xét ở ranh giới tick.** Ví dụ tuổi 0.95 cộng 0.10 thành 1.05 mới kích `waveDone`; đích bắt đầu ở tuổi 0, không nhận phần dư 0.05. Muốn phân đoạn tick phải đổi cả hợp đồng thời gian và snapshot, không chỉ sửa một phép cộng.
6. **Còn thiếu kiểm chứng trong engine và trên tài nguyên thật.** Cần xem root và chân, đồng bộ pha, tư thế khi ngắt, vận tốc tư thế, camera và chi phí cập nhật. Mô hình vô hướng không có xương, quaternion, root motion hay dựng hình nên 7.511 assertion không chứng nhận chuyển động đẹp hoặc đúng mọi ca.

</details>

## 15. Checklist nghiệm thu

Trước khi ghép vào prototype, kiểm tra những điều có thể quan sát được:

- [ ] Mỗi tham số đã ghi nguồn sở hữu, đơn vị, thời điểm lấy mẫu và miền giá trị; snapshot được chốt sau gameplay.
- [ ] Đã chạy ca dưới, đúng và trên cả hai ngưỡng vận tốc; ca trong vùng trễ giữ đúng chốt trước.
- [ ] Mỗi cặp điều kiện có thể đồng thời đúng đã có kết quả ưu tiên mong đợi và quy tắc hòa tái hiện được.
- [ ] Ca lặp cùng `waveSeq` và sự kiện mới đến khi không hợp lệ xác nhận đúng chính sách quan sát/bỏ, không chào muộn.
- [ ] Độ dài clip, tuổi trạng thái và thời gian blend dùng đúng giây; ca vượt cuối clip xác nhận tuổi đích bằng 0.
- [ ] Trace ghi đủ cạnh, tuổi, chốt và blend để phân biệt guard sai với cạnh hợp lệ nhưng bị quyền ngắt chặn.
- [ ] Đã ngắt thử giữa chuyển tiếp thường và khẩn; tư thế ngay sau ngắt bằng tư thế tổng hợp ngay trước commit.
- [ ] Đã kiểm thử `pause/resume`, `dt` lỗi và khung thời gian dài; lời gọi bị từ chối không làm đổi máy cũ.
- [ ] Tích hợp engine không tái khởi động clip mỗi lần cập nhật tham số; ngữ nghĩa trigger/exit time đã đối chiếu đúng phiên bản.
- [ ] Đã quan sát chuyển động thật trên tài nguyên, tốc độ và góc camera của prototype; ghi riêng việc chưa kiểm chứng thay vì suy ra từ assertion.
- [ ] Gameplay chỉ cấp phần thưởng một lần từ hệ sở hữu nhiệm vụ, không phụ thuộc duy nhất callback cuối clip có thể bị hủy.
- [ ] Root motion và controller có chủ sở hữu dịch chuyển rõ ràng; không cộng trùng vị trí khi ghép mô hình.

Một tiêu chí hoàn tất tốt có thể là: “ở ca vừa tiếp đất sau khi lời chào bị ngắt, bộ máy chuyển sang nhóm mặt đất tại tick xử lý tiếp xúc đầu tiên; không phát lại lời chào cũ; tư thế không nhảy tại ranh giới; chân và root được kiểm tra trực quan riêng”. Tiêu chí này rõ hơn câu “hoạt ảnh mượt”.

## 16. Tài liệu tham khảo

Các nguồn sau được mở và đối chiếu khi soạn bài. Chúng giải thích API/công cụ, không chứng nhận các ngưỡng, chương trình giả lập hay quyết định thiết kế khu vườn. Mã trong bài là mô hình giảng dạy tự chứa; chưa được chạy trong Unity/Godot và chưa có kiểm tra hình ảnh hoặc render Mermaid.

1. [Unity 6.0 — Animation transitions](https://docs.unity3d.com/6000.0/Documentation/Manual/class-Transition.html): đối chiếu điều kiện, thời gian thoát, thời gian chuyển tiếp và quyền ngắt.
2. [Unity 6.0 — Animation Parameters](https://docs.unity3d.com/6000.0/Documentation/Manual/AnimationParameters.html): đối chiếu các loại tham số của Animator.
3. [Godot — Using AnimationTree](https://docs.godotengine.org/en/stable/tutorials/animation/animation_tree.html): vai trò của cây hoạt ảnh và nguồn clip.
4. [Godot — AnimationNodeStateMachineTransition](https://docs.godotengine.org/en/stable/classes/class_animationnodestatemachinetransition.html): chế độ chuyển, điều kiện và cấu hình hòa trộn.
5. [Godot — AnimationNodeStateMachinePlayback](https://docs.godotengine.org/en/stable/classes/class_animationnodestatemachineplayback.html): điều khiển playback và đường đi trong đồ thị.
6. [Node.js — Assert](https://nodejs.org/api/assert.html): các phép kiểm tra cho ví dụ tự chạy.
