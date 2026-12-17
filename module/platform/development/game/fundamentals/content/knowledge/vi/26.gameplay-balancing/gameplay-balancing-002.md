# Thiết lập đường cong độ khó và tốc độ phát triển

> **Trọng tâm bài học:** Thiết lập đường yêu cầu, năng lực và tiến trình bằng trục có đơn vị, mốc có lý do và kiểm tra được biên trước khi thử trong bản dựng.
> **Nguyên tắc cốt lõi:** yêu cầu của màn, năng lực công cụ, kỹ năng của người chơi và nhịp mở nội dung là bốn thứ liên quan nhưng không đồng nhất. Một đường cong trơn chỉ là một cách biểu diễn dữ liệu, không phải bằng chứng trò chơi dễ hiểu, công bằng hoặc thú vị.

## Mục tiêu học tập

- Đặt tên trục ngang, đơn vị và miền hợp lệ cho từng đường cong thay vì dùng một biến `difficulty` cho mọi hệ thống.
- So sánh yêu cầu với năng lực tham chiếu để phát hiện một bước tăng tương đối bị che bởi tăng trưởng tuyệt đối.
- Phân biệt chi phí XP của một lần lên cấp với ngưỡng XP tích lũy và thời gian dự kiến để đạt mốc.
- Chọn bảng mốc, tuyến tính, lũy thừa, nội suy theo tỷ lệ hoặc đoạn giữ nguyên dựa trên ý đồ cụ thể.
- Giữ các đoạn nghỉ, bước mở công cụ và thay đổi cơ chế có chủ đích mà vẫn tìm được các đột biến ngoài ý muốn.
- Kiểm thử mô hình và chuẩn bị quan sát chơi thật mà không biến dữ liệu tổng hợp thành kết luận về người chơi.

Một khu vườn có thể thêm nhiều luống hơn mà không khó hơn: bình tưới mới cũng tưới nhanh hơn. Ngược lại, giữ nguyên số luống nhưng đặt trạm nước xa hơn có thể làm một màn trở nên mệt mỏi. Nếu bảng cân bằng chỉ có cột “cấp độ” và “số cây”, hai thay đổi ấy rất dễ bị hiểu sai.

Bài học xây dựng một mô hình nhỏ cho trò chơi chăm vườn không có chiến đấu. Mục tiêu không phải tìm công thức khiến mọi người luôn thấy thử thách vừa đủ. Mục tiêu là biến ý định thiết kế thành các đại lượng có đơn vị, bảng mốc có thể xem xét, phép tính có thể kiểm tra và giả thuyết có thể đem vào bản dựng để thử.

## 1. Bối cảnh và kiến thức chuẩn bị

Cần biết biến số, hàm, mảng, vòng lặp và thao tác kiểm tra đầu vào. Các phần toán chỉ dùng tỷ lệ, lũy thừa, logarit và tổng hữu hạn. Mã JavaScript ở mục 9 tự chứa, không cần engine hay gói bổ sung.

Trong bài này, “phát triển” có thể chỉ công cụ tốt hơn, thêm lựa chọn, mở khu vườn mới hoặc tăng mức thành thạo. Chỉ các phần có đại lượng rõ ràng mới được đưa vào phép tính. Không gán một con số giả chính xác cho niềm vui hay mức thành thạo của một cá nhân.

## 2. Chọn trục trước khi vẽ đường

### 2.1. Bốn trục ngang khác nhau

| Trục ngang | Nó trả lời câu hỏi nào? | Không nên suy ra |
|---|---|---|
| Chỉ số màn đã biên soạn | Nội dung thay đổi thế nào từ màn này sang màn khác? | Người chơi đã luyện đúng số phút tương ứng |
| Cấp công cụ | Thiết bị cho năng lực số học gì? | Kỹ năng người chơi tăng cùng tỷ lệ |
| Tổng XP đã xác nhận | Hồ sơ đã đạt ngưỡng tiến trình nào? | Mọi XP đều đến từ trải nghiệm mới |
| Thời gian chơi chủ động | Trong phiên, nhịp nhiệm vụ hoặc hướng dẫn thay đổi ra sao? | Thời gian lịch, thời gian menu và thời gian mô phỏng là một |

Một ví dụ sai phổ biến là dùng tổng thời gian ứng dụng mở làm đầu vào để tăng yêu cầu. Người chơi đọc phụ đề, đổi phím hoặc để máy nghỉ cũng bị tăng độ khó. Ngay cả khi chọn thời gian chơi chủ động, vẫn phải định nghĩa menu, tạm dừng, cảnh chuyển và kết nối lại được tính thế nào.

Ví dụ chính của bài dùng `stage` từ **1 đến 12**, là chỉ số nội dung thiết kế. Giá trị lẻ như `5.5` chỉ phục vụ xem xét đường nội suy và lấy mẫu kiểm thử. Bản mẫu áp dụng thông số ở đầu một công việc, không tăng yêu cầu theo mỗi frame.

### 2.2. Không cộng các trục khác đơn vị thành “độ khó” tùy tiện

Một màn có ít nhất các chiều sau:

- Khối lượng công việc phải hoàn thành.
- Thời gian được phép.
- Số lựa chọn đồng thời và số bước cần nhớ.
- Độ chính xác khi tương tác.
- Chi phí quay lại sau một lần làm chưa đúng.
- Mức rõ ràng của gợi ý, camera và phản hồi.

Nếu cộng `số luống + thời gian + số nút bấm`, kết quả không có nghĩa vật lý. Có thể tạo một điểm tổng hợp đã chuẩn hóa, nhưng phải công bố cách chuẩn hóa, trọng số và phạm vi sử dụng. Điểm ấy chỉ là công cụ so sánh nội bộ. Nó không biến thành thang đo chung cho mọi thể loại hay nhóm người chơi.

Trong khu vườn, ta giữ cơ chế tưới và số thao tác cùng lúc cố định khi kiểm tra đường khối lượng. Khi thêm một thao tác mới, ghi đó là **mốc thay đổi cơ chế**, không âm thầm coi như chỉ tăng một ít phần trăm khối lượng.

### 2.3. Bảng hợp đồng tối thiểu

Mỗi thông số nên có: tên, ý nghĩa, đơn vị, đầu vào, thời điểm áp dụng, miền hợp lệ, cách làm tròn và phiên bản. Một cấu hình `windowSec=30` nói rõ hơn `speed=0.7`, vì chưa biết `speed` là tốc độ thế giới, tốc độ công cụ hay hệ số thời gian.

Không nhất thiết mọi biến đều phải là số thực. Số ô, số công việc và XP thường là số nguyên; thời gian và tỷ lệ có thể là số thực hoặc số tick. Chọn biểu diễn theo ý nghĩa dữ liệu, không theo khả năng kéo một tay nắm trong trình biên tập.

## 3. Đo yêu cầu tương đối với năng lực tham chiếu

### 3.1. Mô hình tưới đơn giản

Đặt:

- `W`: tổng lượng tưới phải giao, đơn vị **đơn vị nước**.
- `Q`: thông lượng tưới lý tưởng của công cụ, đơn vị **đơn vị nước/giây**.
- `T`: cửa sổ công việc, đơn vị **giây mô phỏng**.
- `P = W / (Q × T)`: phần dung lượng lý tưởng của cửa sổ bị sử dụng, không có đơn vị.

Thời gian tưới tối thiểu trong mô hình liên tục là `W/Q`. Ví dụ `W=18`, `Q=1.5`, `T=30`: thời gian tưới lý tưởng là 12 giây và `P=0.4`.

Ở đây `P=0.4` **không có nghĩa tỷ lệ thắng 40%, độ khó 40/100 hoặc người chơi còn dư đúng 60% thời gian**. Nó chỉ nói tổng lượng nước chiếm 40% khả năng tưới lý tưởng, nếu công cụ luôn tưới hợp lệ và không có công việc khác.

Một màn có `P<1` vẫn có thể không hoàn thành được do thiếu đường đi, thao tác chưa được dạy hoặc thời gian chuyển mục tiêu. Một màn có `P>1` không thể hoàn thành với các giả định hiện tại nếu toàn bộ nước bắt buộc phải do công cụ ấy cung cấp trong cửa sổ ấy. Khi thấy `P>1`, phải xem lại mô hình và luật, không mặc định người chơi chỉ cần cố hơn.

### 3.2. Thêm hiệu suất và chi phí di chuyển

Để phân tích độ nhạy, dùng một **kịch bản giả định**:

`thời gian dự kiến = W / (Q × η) + H`

Trong đó:

- `η` là tỷ lệ thời gian tưới tạo ra lượng nước hợp lệ, `0 < η ≤ 1`.
- `H` là tổng thời gian dành cho đi lại hoặc chờ bắt buộc, đơn vị giây, không tính trùng thời gian tưới.

Đây không phải mô hình xác suất. `η=0.75` là một giả định để thử độ nhạy, không phải kết luận người mới luôn đạt 75% hiệu suất. Nếu vừa đi vừa tưới, phép cộng `+H` có thể tính trùng; phải thay mô hình bằng dòng thời gian có chồng lấp hoặc đo từ bản dựng.

Ví dụ `W=36`, `Q=1.5`, `η=0.75`, `H=6` cho `36/1.125+6=38` giây. Với cửa sổ 40 giây, kịch bản nằm trong hạn; với 30 giây thì không. Chỉ tăng Q mà bỏ H ra khỏi báo cáo sẽ làm bảng cân bằng lạc quan hơn thực tế.

### 3.3. Số thao tác rời rạc và ngưỡng làm tròn

Nếu một lần tương tác luôn cung cấp đúng `u` đơn vị nước và mất `d` giây, không được dùng `W/u` thao tác như thể có thể bấm 2.3 lần. Khi không giữ lượng thừa sang mục tiêu sau:

`N = ceil(W/u)` và `thời gian tương tác = N × d`.

Một thay đổi W từ 20 lên 20.1 với `u=10` có thể tăng số thao tác từ 2 lên 3, dù đường W rất trơn. Đây là **bậc thang do luật rời rạc**, không phải lỗi của đồ thị. Nếu có giữ lượng thừa, nhiều mục tiêu hoặc thao tác xen kẽ, phải mô phỏng đúng quy tắc đó.

Bản JavaScript phía dưới dùng dòng nước liên tục để tránh giấu chính sách làm tròn trong Q. Phần XP dùng số nguyên và ghi rõ mỗi phép ước lượng có giữ phần dư hay không.

## 4. Tăng trưởng tuyệt đối có thể che xu hướng tương đối

### 4.1. Tăng cộng và tăng nhân

Tăng cộng:

`W(k) = W0 + a × k`

Mỗi bước tăng cùng `a` đơn vị. Phần trăm tăng lại nhỏ dần. Từ 10 lên 12 là 20%, từ 100 lên 102 chỉ là 2%.

Tăng nhân:

`W(k) = W0 × (1 + gW)^k`

Mỗi bước tăng cùng tỷ lệ `gW`; lượng tăng tuyệt đối lớn dần. Dùng một đường mũ chỉ vì nó nhìn “đúng kiểu lên cấp” thường dẫn đến bùng số ở cuối miền chưa thử.

Khi Q cũng tăng và T giữ nguyên:

`P(k)/P(0) = ((1 + gW)/(1 + gQ))^k`.

W và Q cùng tăng không có nghĩa chúng triệt tiêu. Nếu W tăng 20% và Q tăng 10% mỗi bước, áp lực tương đối nhân với `1.2/1.1` mỗi bước. Sau nhiều bước, chênh lệch nhỏ lặp lại thành thay đổi lớn.

### 4.2. Chọn tỷ lệ trước rồi suy ra yêu cầu

Khi đã xác định Q và T, có thể thiết kế P ở các mốc rồi suy ra:

`W = P × Q × T`.

Cách này làm ý đồ rõ hơn: “giữ mức sử dụng lý tưởng quanh một nửa cửa sổ trong đoạn luyện tập” thay vì “cứ tăng số luống 10%”. Nhưng nó cũng có rủi ro: nếu tăng W đúng bằng mọi nâng cấp Q, người chơi không bao giờ được cảm thấy lợi ích của công cụ mới. Vì vậy, cần mốc giữ W hoặc giảm P có chủ đích, thay vì luôn san phẳng cảm giác mạnh lên.

Không dùng phép suy ngược này để âm thầm điều chỉnh mọi màn theo trang bị hiện tại nếu thiết kế đã hứa công cụ tốt hơn sẽ giúp việc cũ dễ hơn. Người chơi quay lại khu vườn cũ cần thấy cùng quy tắc đã công bố, trừ khi họ chủ động chọn một chế độ khác.

### 4.3. Tốc độ thay đổi quan trọng như giá trị

Với một bảng theo màn, xem đồng thời:

- Giá trị tuyệt đối `W_i`, `Q_i`, `T_i`.
- Tỷ lệ tương đối `P_i`.
- Tỷ lệ bước `P_i/P_(i-1)`.
- Cơ chế hoặc điều khiển mới xuất hiện tại bước đó.

Tỷ lệ 1.2 nghĩa tăng 20%; không phải tăng 0.2 đơn vị P trong mọi trường hợp. Nếu P trước bằng 0, tỷ lệ không xác định. Mô hình P ở đây yêu cầu dương; một màn không có giới hạn tưới nên được ghi là một loại màn khác, không nhét số 0 vào logarit rồi sửa NaN ở cuối.

Một cảnh báo tăng quá ngưỡng chỉ là lời mời xem xét. Cố tự động cắt mọi bước tăng về 10% có thể phá hỏng bài kiểm tra kỹ năng hoặc làm thay đổi nội dung mà người thiết kế không nhận ra.

## 5. Tốc độ phát triển: chi phí, thu nhập và thời gian

### 5.1. Chi phí một mốc không phải tổng ngưỡng

Giả sử chi phí XP cho sáu lần chuyển cấp là:

| Chuyển cấp | Chi phí riêng | Tổng XP để tới cấp mới |
|---|---:|---:|
| 1 → 2 | 60 | 60 |
| 2 → 3 | 72 | 132 |
| 3 → 4 | 90 | 222 |
| 4 → 5 | 120 | 342 |
| 5 → 6 | 120 | 462 |
| 6 → 7 | 150 | 612 |

Cấp 1 có ngưỡng 0. Với tổng XP 235, hồ sơ ở cấp 4, có 13 XP trên ngưỡng 222 và còn 107 XP tới cấp 5. Không trừ 60, rồi lại đem XP còn lại so với ngưỡng tích lũy 132: đó là trộn hai hệ quy chiếu.

Có thể lưu tổng XP hoặc lưu cấp và XP trong cấp, nhưng phải chọn một nguồn chân lý, định nghĩa kiểm tra tính nhất quán và giữ phần dư khi nhận một phần thưởng lớn. Không đánh mất 3 XP chỉ vì màn hình tăng cấp vừa chạy xong.

### 5.2. XP lớn hơn chưa chắc phát triển chậm hơn

Nếu chi phí chuyển cấp là C và phần thưởng một công việc là r, một ước lượng liên tục về số công việc là `C/r`. Khi phải hoàn thành từng công việc nguyên và bắt đầu đúng 0 XP của đoạn:

`N = ceil(C/r)`.

Đây là ước lượng **từng đoạn từ 0**, không mô phỏng phần dư qua nhiều cấp. Nếu r không chia hết C, muốn dự báo cả chuỗi phải mang XP thừa sang đoạn kế tiếp.

Trong bảng mẫu, dùng phần thưởng `[10,12,15,20,20,25]`. Mọi đoạn đều cần đúng sáu công việc vì C/r=6. Dù chi phí tăng từ 60 lên 150, nhịp mở mốc theo số công việc không chậm hơn.

Nếu thời gian một công việc tương ứng là `[20,24,28,32,32,36]` giây, thời gian lao động lý tưởng của từng đoạn là `[120,144,168,192,192,216]` giây. Nhịp theo thời gian vẫn chậm dần. “Sáu công việc mỗi cấp” và “hai phút mỗi cấp” là hai hợp đồng khác nhau.

### 5.3. Tăng trưởng hai phía

Với chi phí `C0 × qC^k` và phần thưởng `r0 × qr^k`, tỷ lệ công việc liên tục tăng theo `(qC/qr)^k`. Nếu thời lượng công việc cũng tăng theo `qd^k`, thời gian liên tục tăng theo `(qC × qd / qr)^k`.

Các công thức ấy là phân tích đại số, không phải lời khuyên dùng mọi hệ số mũ cùng lúc. Chúng đặc biệt hữu ích để bắt lỗi: đội nội dung tăng thời lượng, đội tiến trình tăng XP cần và đội phần thưởng giữ nguyên r; cả ba thay đổi có thể kéo dài một mốc nhiều hơn từng nhóm dự kiến.

Một cách làm dễ kiểm soát là đặt **thời gian mục tiêu của đoạn** trước, ước lượng số công việc có ý nghĩa, rồi chọn C và r phù hợp với luật số nguyên. Sau đó so với hành vi thật và cho phép sửa giả định. Không kéo dài chi phí chỉ để ép thêm lượt lặp không có nội dung mới.

### 5.4. Phát triển ngang và dọc

Nâng cấp dọc đổi năng lực: tưới nhanh hơn, giữ nhiều nước hơn. Mở rộng ngang thêm cách làm: lựa chọn vòi rộng hoặc vòi chính xác. Không nên quy mọi lựa chọn ngang thành “+15% sức mạnh” nếu nó thay đổi tình huống phù hợp hơn là thông lượng chung.

Một mốc mới có thể giữ nguyên P nhưng thêm cách giải. Khi ấy phải kiểm tra lựa chọn có thực sự khác nhau, gợi ý có rõ và tình huống có cho phép thử lại. Biểu đồ số học không thay thế được việc quan sát người chơi có hiểu công cụ mới hay không.

## 6. Chọn hình dạng đường cong theo ý đồ

### 6.1. Bảng mốc thường là điểm xuất phát tốt

Bắt đầu bằng một bảng nhỏ có tên đoạn: làm quen, luyện, nhận công cụ, thử kết hợp, nghỉ, thử cuối. Ghi lý do cho từng mốc. Sau đó mới chọn cách nối các điểm.

Một công thức duy nhất rất gọn nhưng dễ che quyết định thiết kế. Bảng mốc có phiên bản và lý do thường dễ review hơn một đa thức bậc cao có nhiều hệ số không ai còn nhớ nguồn gốc.

### 6.2. Tuyến tính trong giá trị và tuyến tính trong log

Với hai giá trị dương a,b và tỷ trọng t từ 0 đến 1:

- Nội suy giá trị: `a + (b-a)t`.
- Nội suy log: `exp((1-t)ln(a) + t ln(b))`.

Ở giữa đoạn 4 → 16, cách thứ nhất cho 10, cách thứ hai cho 8. Cách log phân bổ theo tỷ lệ nhân. Nó phù hợp khi thảo luận thay đổi tương đối, nhưng không phù hợp với dữ liệu có 0 hoặc âm trừ khi đã định nghĩa một biến đổi khác có ý nghĩa.

Không lấy log của “giây còn lại” có thể bằng 0 chỉ vì cùng dùng một thư viện đường cong. Miền giá trị là một phần của hợp đồng từng đường.

### 6.3. Làm êm ở biên không bảo đảm tăng đều ở giữa

Dùng `s(t)=3t²-2t³` thay cho t để nối hai mốc. Trong `[0,1]`, s không giảm, ở hai đầu bằng 0 và 1, đạo hàm tại hai đầu bằng 0. Nội suy trong log với s không vượt ra ngoài hai giá trị dương ở đầu đoạn.

Nhưng `s'(t)=6t(1-t)` đạt 1.5 ở giữa đoạn. Một đoạn “êm ở đầu cuối” có thể tăng nhanh hơn nội suy đều ở phần giữa. Vì vậy, vẫn lấy mẫu tại các màn thực tế và xem tỷ lệ từng bước; không chỉ kiểm tra đạo hàm ở hai đầu.

Tại mốc chuyển hai đoạn smooth, đạo hàm một phía đều bằng 0 theo biểu diễn này, nhưng đạo hàm bậc hai thường không liên tục. Điều đó đủ cho công cụ lập bảng của bài; không quảng cáo như một bộ nội suy tối ưu cho mọi chuyển động.

### 6.4. Giữ nguyên và nhảy bậc có chủ đích

Hai điểm cùng y tạo plateau thật, dù nối bằng log hay tuyến tính. Plateau có thể là khoảng để luyện cơ chế mới mà không tăng yêu cầu cùng lúc.

Đoạn `hold` dùng quy tắc nửa mở: giữ giá trị đầu trong `[x_i,x_(i+1))`, và nhận đúng giá trị mới khi x bằng mốc tiếp theo. Có thể dùng cho nâng cấp chỉ xuất hiện khi mở khóa. Không “làm mượt” bằng cách cho người chơi nửa chiếc công cụ trước lúc được thông báo đã nhận nó.

Nội dung liên tục và phần thưởng rời rạc có thể dùng đường khác nhau. Ví dụ công cụ thay đổi theo bậc, trong khi khối lượng nhiệm vụ được biên soạn theo từng màn. Chỉ cần cả hai lịch đều rõ và được kiểm tra cùng nhau.

### 6.5. Nhịp nghỉ không phải lỗi đơn điệu

Độ khó không bắt buộc tăng liên tục. Sau một bài kết hợp, một đoạn ít áp lực có thể để người chơi đọc phản hồi hoặc thử công cụ. Yêu cầu đơn điệu chỉ áp dụng cho những đại lượng đã hứa không giảm, chẳng hạn tổng ngưỡng XP hoặc thông lượng một chuỗi nâng cấp không có đánh đổi.

Không bật kiểm tra “mọi thứ phải không giảm” cho toàn chiến dịch rồi xóa các đoạn nghỉ. Hãy đặt các bất biến riêng: ngưỡng XP tăng nghiêm ngặt, Q không giảm trong bộ công cụ này, P có thể giảm ở mốc nghỉ đã ghi lý do, W phải dương và hữu hạn.

## 7. Ví dụ hoàn chỉnh: mười hai công việc của Vườn Nhỏ

### 7.1. Đầu vào và giả định

Mỗi công việc là một thử thách tưới liên tục trong cửa sổ cơ sở 30 giây mô phỏng. Không có chuyển động hay xử lý ảnh trong ví dụ số. Người thiết kế đưa các mốc sau vào công cụ:

| Màn | P mục tiêu | Q tham chiếu, nước/giây | Ý đồ |
|---|---:|---:|---|
| 1 | 0.35 | 1.0 | Học tương tác chính |
| 3 | 0.50 | 1.1 | Luyện trong bố cục quen |
| 4 | 0.50 | 1.4 | Nhận công cụ, chưa tăng P |
| 6 | 0.65 | 1.5 | Kết hợp các bước đã học |
| 7 | 0.55 | 1.5 | Nhịp nghỉ có chủ đích |
| 9 | 0.75 | 1.7 | Yêu cầu giữ nhịp ổn định |
| 10 | 0.75 | 1.9 | Mốc tăng năng lực, giữ P |
| 12 | 0.90 | 2.1 | Bài cuối trong miền thử |

P nối bằng smooth trong log. Q cũng nối như vậy để lập bảng xem trước; tại runtime bản mẫu chỉ dùng hàng của chỉ số màn nguyên. Các giá trị Q là năng lực công cụ tham chiếu, không phải đường học kỹ năng của người chơi.

Tại mỗi màn, tính W từ P×Q×30. Nếu người chơi chủ động chọn cửa sổ x1.5, giữ nguyên W và Q, chỉ đổi hạn thành 45 giây. Không tăng W để bí mật bù lại lựa chọn hỗ trợ.

### 7.2. Một số đầu ra có thể kiểm tra bằng tay

**Sản phẩm bàn giao:** bộ mốc P/Q và XP ở trên, hàm tạo snapshot garden.at, mảng stages của 12 màn và chương trình tự chứa ở mục 9. Chạy toàn bộ chương trình phải hoàn tất 13.883 phép kiểm tra, in năm hàng chọn lọc dưới đây, extended12 với 41 giây trên hạn 45 giây, cùng ngưỡng/tiến trình XP đã công bố. Dữ liệu và kiểm tra chỉ ở trong bộ nhớ; không cần tự bổ sung luật hay asset để tái lập kết quả số học.

- Màn 1: W=10.5, thời gian tưới lý tưởng 10.5 giây.
- Màn 4: W=21, thời gian tưới lý tưởng 15 giây.
- Màn 6: W=29.25, thời gian tưới lý tưởng 19.5 giây.
- Màn 7: W=24.75, thời gian tưới lý tưởng 16.5 giây.
- Màn 12: W=56.7, thời gian tưới lý tưởng 27 giây.

Màn 12 với `η=0.75`, H=5 cần `56.7/(2.1×0.75)+5=41` giây theo mô hình. Hạn cơ sở 30 giây không đủ cho kịch bản đó, hạn đã chọn 45 giây thì đủ. Đây là cảnh báo để thử điều kiện thực tế, không phải tỷ lệ thắng của bất kỳ nhóm người chơi nào.

### 7.3. Những lựa chọn thiết kế cần bảo vệ bằng lập luận

1. **P tách khỏi W.** Người review thấy ý đồ tương đối bên cạnh khối lượng thật, thay vì chỉ nhìn số cây tăng.
2. **Giới hạn miền 1–12.** Sau màn 12, công cụ báo lỗi thay vì tự ngoại suy mũ vô hạn. Nội dung mới cần cấu hình mới hoặc miền được duyệt lại.
3. **Giữ mốc 6 → 7 giảm P.** Đây là nhịp nghỉ đã định, không bị bộ kiểm tra đơn điệu của Q xóa nhầm.
4. **Mốc hỗ trợ chỉ đổi T.** Lựa chọn của người chơi có tác dụng rõ, không bị một bộ scale khác vô hiệu hóa.
5. **Định nghĩa lịch XP riêng.** Sáu công việc/cấp là mục tiêu tiến trình; nó không quyết định tự động P của sáu công việc ấy.
6. **Chốt thông số đầu công việc.** Thay cấu hình không làm lượng nước bắt buộc thay đổi giữa một lượt đang thực hiện.

### 7.4. Nhánh lỗi và ngoại lệ

Cấu hình có x trùng, log-y bằng 0, số không hữu hạn, mode lạ hoặc Q giảm trong lịch nâng cấp này đều bị từ chối trước khi tạo bảng. Nếu P giảm trong đoạn nghỉ hợp lệ thì vẫn chấp nhận. Truy vấn ngoài miền cũng bị từ chối; giữ giá trị cuối là một chính sách khác, chưa được ví dụ áp dụng.

Một phiên lưu cũ có thể mang phiên bản cấu hình khác. Không lấy stage rồi âm thầm tra vào bản mới để sửa công việc đang dở. Cần chính sách tiếp tục với snapshot cũ, hủy và tạo công việc mới có thông báo, hoặc chuyển đổi có kiểm tra. Mã không thực hiện lưu bền hay migration.

```mermaid
flowchart TD
    A["Ý đồ: học, luyện, nâng cấp, nghỉ"] --> B["Chọn trục và đơn vị"]
    B --> C["Mốc P, Q, cửa sổ và XP"]
    C --> D{"Schema và miền hợp lệ?"}
    D -->|"Không"| E["Từ chối, chỉ rõ cấu hình lỗi"]
    D -->|"Có"| F["Nội suy có hợp đồng"]
    F --> G["Tính W, tỷ lệ bước và nhịp XP"]
    G --> H{"Bất biến và cảnh báo đạt?"}
    H -->|"Chưa"| C
    H -->|"Có"| I["Chốt snapshot đầu công việc"]
    I --> J["Thử bản dựng với điều kiện đã ghi"]
    J --> K["Tách lỗi điều khiển, hiểu luật và tải công việc"]
    K --> L["Sửa một giả thuyết và kiểm tra lại"]
    L --> C
```

## 8. Từ ý đồ đến dữ liệu áp dụng được

Một quy trình gọn gồm năm lượt, nhưng không phải năm lần sửa số tùy ý:

**Lượt 1: bảng ý đồ.** Ghi mục tiêu từng đoạn, cơ chế mới và cơ hội thử không bị phạt. Chưa cần đường trơn.

**Lượt 2: bảng số.** Điền W,Q,T hoặc đặt P và suy W. Tính tỷ lệ bước và thêm cột ghi lý do mốc nghỉ, công cụ hay thay cơ chế. Nếu không giải thích được một đỉnh, đừng che nó bằng đường cong đẹp.

**Lượt 3: lịch phần thưởng.** Tính C/r, số công việc nguyên, thời lượng đoạn và phần dư XP. Kiểm tra mở khóa có phụ thuộc vào nội dung mà người chơi chưa tiếp cận được không.

**Lượt 4: mô hình điều kiện.** Chạy nhiều η,H giả định, kể cả kịch bản không đáp ứng hạn. Không chỉ chọn một bộ thông số cho ra đáp án mong muốn.

**Lượt 5: bản dựng.** Đo thời gian và quan sát cách người chơi thực sự thao tác. Ghi phiên bản, điều khiển, hỗ trợ đã chọn, lần tiếp xúc và nguyên nhân dữ liệu không hợp lệ. Chấp nhận rằng một mô hình đúng số học vẫn có thể dùng sai đại lượng.

Khi tách nhóm để so sánh, giữ câu hỏi nhỏ. Chẳng hạn thử hai đường W tại cùng Q,T,camera, bố cục và chỉ dẫn. Nếu vừa đổi cơ chế, phần thưởng, đường đi và thao tác đầu vào, không thể gán mọi thay đổi kết quả cho đường W. Hướng dẫn thiết kế khối ngẫu nhiên của NIST là một cơ sở tham khảo để xử lý những nguồn biến thiên đã biết, không phải chứng nhận cho cỡ mẫu tùy chọn của bài. [NIST: Randomized block designs](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm).

## 9. Thực hành tự chứa: lập bảng, kiểm tra biên và giữ nguyên hỗ trợ

Chép toàn bộ khối sau vào một tệp JavaScript rồi chạy bằng Node.js. Chương trình chỉ tính số trong bộ nhớ, không dùng mạng, thời gian thực, số ngẫu nhiên hay engine. Không tự tạo cảnh, đo phản ứng người chơi hoặc đánh giá khả năng tiếp cận.

Hợp đồng số của bộ mẫu: tối đa 128 mốc; x từ 0 đến 1,000,000; y từ `1e-9` đến `1e6`; cửa sổ từ 1 đến 3,600 giây; hỗ trợ thời gian từ x1 đến x3; XP tổng tối đa `1e12`. Các giới hạn này là miền thử của ví dụ, không phải giới hạn bắt buộc của game.

```javascript
"use strict";

let checks = 0;
function check(ok, label) {
  checks += 1;
  if (!ok) throw new Error("CHECK: " + label);
}
function near(a, b, label, eps = 1e-9) {
  check(Math.abs(a - b) <= eps * Math.max(1, Math.abs(a), Math.abs(b)), label);
}
function rejects(fn, label) {
  let caught = false;
  try { fn(); } catch (error) { caught = error instanceof Error; }
  check(caught, label);
}
function finite(n, lo, hi, label) {
  if (typeof n !== "number" || !Number.isFinite(n) || n < lo || n > hi) {
    throw new Error(label + ": number outside domain");
  }
  return n;
}
function integer(n, lo, hi, label) {
  finite(n, lo, hi, label);
  if (!Number.isSafeInteger(n)) throw new Error(label + ": integer required");
  return n;
}
function exactKeys(obj, allowed, label) {
  if (obj === null || typeof obj !== "object" || Array.isArray(obj)) {
    throw new Error(label + ": object required");
  }
  if (Object.keys(obj).some(key => !allowed.includes(key))) {
    throw new Error(label + ": unknown key");
  }
}
function smooth01(t) { return t * t * (3 - 2 * t); }

// mode on a point controls its outgoing interval; last mode is unused.
function compileCurve(input, { space = "log", nondecreasing = false } = {}) {
  if (!Array.isArray(input) || input.length < 2 || input.length > 128) {
    throw new Error("curve: expected 2..128 points");
  }
  if (!["log", "value"].includes(space) || typeof nondecreasing !== "boolean") {
    throw new Error("curve: invalid options");
  }
  const points = input.map((row, i) => {
    exactKeys(row, ["x", "y", "mode"], "point " + i);
    const x = finite(row.x, 0, 1e6, "x");
    const y = finite(row.y, 1e-9, 1e6, "y");
    const mode = row.mode === undefined ? "smooth" : row.mode;
    if (!["smooth", "linear", "hold"].includes(mode)) throw new Error("mode");
    return Object.freeze({ x, y, mode });
  });
  for (let i = 1; i < points.length; i += 1) {
    if (points[i].x <= points[i - 1].x) throw new Error("x must increase");
    if (nondecreasing && points[i].y < points[i - 1].y) {
      throw new Error("curve must not decrease");
    }
  }
  Object.freeze(points);
  const minX = points[0].x;
  const maxX = points[points.length - 1].x;
  function sample(x) {
    finite(x, minX, maxX, "sample x");
    for (const p of points) if (x === p.x) return p.y;
    let i = 0;
    while (x > points[i + 1].x) i += 1;
    const a = points[i], b = points[i + 1];
    if (a.mode === "hold") return a.y;
    const raw = (x - a.x) / (b.x - a.x);
    const t = a.mode === "smooth" ? smooth01(raw) : raw;
    const out = space === "log"
      ? Math.exp(Math.log(a.y) + t * (Math.log(b.y) - Math.log(a.y)))
      : a.y + t * (b.y - a.y);
    if (!Number.isFinite(out) || out <= 0) throw new Error("invalid result");
    return out;
  }
  return Object.freeze({ minX, maxX, points, sample });
}

const pressureInput = [
  { x: 1, y: 0.35 }, { x: 3, y: 0.50 },
  { x: 4, y: 0.50 }, { x: 6, y: 0.65 },
  { x: 7, y: 0.55 }, { x: 9, y: 0.75 },
  { x: 10, y: 0.75 }, { x: 12, y: 0.90 }
];
const capacityInput = [
  { x: 1, y: 1.0 }, { x: 3, y: 1.1 },
  { x: 4, y: 1.4 }, { x: 6, y: 1.5 },
  { x: 7, y: 1.5 }, { x: 9, y: 1.7 },
  { x: 10, y: 1.9 }, { x: 12, y: 2.1 }
];

function compileGarden(pRows, qRows, baseWindowSec) {
  finite(baseWindowSec, 1, 3600, "base window");
  const p = compileCurve(pRows);
  const q = compileCurve(qRows, { nondecreasing: true });
  if (p.minX !== q.minX || p.maxX !== q.maxX) throw new Error("domain mismatch");
  function at(stage, timeScale = 1) {
    finite(timeScale, 1, 3, "time scale");
    const targetP = p.sample(stage), throughput = q.sample(stage);
    const work = targetP * throughput * baseWindowSec;
    const windowSec = baseWindowSec * timeScale;
    if (!Number.isFinite(work) || work > 1e9) throw new Error("work domain");
    return Object.freeze({
      version: "garden-curve-v1", stage, work,
      throughput, windowSec, timeScale,
      targetP, actualP: work / (throughput * windowSec),
      idealSec: work / throughput
    });
  }
  return Object.freeze({ pressure: p, capacity: q, at });
}
function estimate(job, efficiency, travelSec) {
  finite(efficiency, 1e-6, 1, "efficiency");
  finite(travelSec, 0, 600, "travel seconds");
  // Caller uses an immutable snapshot returned by garden.at.
  const seconds = job.work / (job.throughput * efficiency) + travelSec;
  return Object.freeze({ seconds, withinWindow: seconds <= job.windowSec });
}
function auditDiscrete(rows, riseLimit) {
  finite(riseLimit, 1, 10, "rise limit");
  const warnings = [];
  for (let i = 1; i < rows.length; i += 1) {
    const ratio = rows[i].actualP / rows[i - 1].actualP;
    if (ratio > riseLimit) warnings.push(Object.freeze({ stage: rows[i].stage, ratio }));
  }
  return Object.freeze(warnings);
}
function compileXP(costs) {
  if (!Array.isArray(costs) || costs.length < 1 || costs.length > 128) {
    throw new Error("XP costs length");
  }
  const ownCosts = costs.map(c => integer(c, 1, 1e9, "XP cost"));
  const thresholds = [0];
  for (const c of ownCosts) {
    thresholds.push(integer(thresholds[thresholds.length - 1] + c, 0, 1e12, "total"));
  }
  Object.freeze(ownCosts); Object.freeze(thresholds);
  function locate(totalXP) {
    integer(totalXP, 0, 1e12, "total XP");
    let i = 0;
    while (i + 1 < thresholds.length && totalXP >= thresholds[i + 1]) i += 1;
    const capped = i === ownCosts.length;
    return Object.freeze({
      level: i + 1, totalXP, earnedInLevel: totalXP - thresholds[i],
      remainingXP: capped ? null : thresholds[i + 1] - totalXP,
      progress: capped ? null : (totalXP - thresholds[i]) / ownCosts[i], capped
    });
  }
  return Object.freeze({ costs: ownCosts, thresholds, locate });
}
function pacingFromZero(costs, rewards, jobSeconds) {
  if (!Array.isArray(rewards) || !Array.isArray(jobSeconds) ||
      rewards.length !== costs.length || jobSeconds.length !== costs.length) {
    throw new Error("pacing length mismatch");
  }
  return Object.freeze(costs.map((cost, i) => {
    integer(cost, 1, 1e9, "cost");
    const reward = integer(rewards[i], 1, 1e9, "reward");
    const seconds = finite(jobSeconds[i], 0.001, 3600, "job seconds");
    const jobs = Math.ceil(cost / reward);
    return Object.freeze({
      transition: i + 1, jobsFromZero: jobs,
      secondsFromZero: jobs * seconds, surplusXP: jobs * reward - cost
    });
  }));
}

const garden = compileGarden(pressureInput, capacityInput, 30);
const costs = [60, 72, 90, 120, 120, 150];
const xp = compileXP(costs);
const pacing = pacingFromZero(costs, [10, 12, 15, 20, 20, 25], [20, 24, 28, 32, 32, 36]);
const stages = Array.from({ length: 12 }, (_, i) => garden.at(i + 1));

// Endpoints, plateaus, designed relief, extension preserving work.
for (const p of pressureInput) near(garden.pressure.sample(p.x), p.y, "pressure knot");
for (const p of capacityInput) near(garden.capacity.sample(p.x), p.y, "capacity knot");
near(garden.pressure.sample(3.5), 0.5, "plateau 3..4");
near(garden.pressure.sample(9.5), 0.75, "plateau 9..10");
check(garden.at(7).targetP < garden.at(6).targetP, "intentional relief survives");
near(garden.at(12).work, 56.7, "work 12");
near(garden.at(12).idealSec, 27, "ideal time 12");
const extended = garden.at(12, 1.5);
near(extended.work, garden.at(12).work, "support does not inflate work");
near(extended.actualP, 0.6, "support changes ratio");
near(estimate(extended, 0.75, 5).seconds, 41, "scenario 41 seconds");
check(estimate(extended, 0.75, 5).withinWindow, "extended scenario fits");
check(!estimate(garden.at(12), 0.75, 5).withinWindow, "base scenario does not fit");

// Dense samples check domains/monotonic capacity, not subjective difficulty.
let previousQ = -Infinity;
for (let i = 0; i <= 2200; i += 1) {
  const x = 1 + 11 * i / 2200;
  const a = garden.at(x), b = garden.at(x, 2);
  check(a.work > 0 && Number.isFinite(a.work), "finite positive work");
  check(a.throughput >= previousQ - 1e-12, "capacity nondecreasing");
  check(a.targetP >= 0.35 - 1e-12 && a.targetP <= 0.90 + 1e-12, "pressure bounds");
  near(a.work, b.work, "same workload under time preference");
  near(a.actualP / 2, b.actualP, "ratio follows chosen window");
  previousQ = a.throughput;
}
for (let j = 1; j < pressureInput.length; j += 1) {
  const a = pressureInput[j - 1], b = pressureInput[j];
  const lo = Math.min(a.y, b.y), hi = Math.max(a.y, b.y);
  for (let k = 0; k <= 100; k += 1) {
    const y = garden.pressure.sample(a.x + (b.x - a.x) * k / 100);
    check(y >= lo - 1e-12 && y <= hi + 1e-12, "no segment overshoot");
  }
}

// Half-open hold and geometric versus arithmetic interpolation.
const held = compileCurve([{ x: 1, y: 4, mode: "hold" }, { x: 2, y: 16 }]);
near(held.sample(1.999), 4, "hold left interval");
near(held.sample(2), 16, "hold exact new knot");
const logLine = compileCurve([{ x: 2, y: 4, mode: "linear" }, { x: 6, y: 16 }]);
const valueLine = compileCurve([{ x: 2, y: 4, mode: "linear" }, { x: 6, y: 16 }], { space: "value" });
near(logLine.sample(4), 8, "geometric midpoint");
near(valueLine.sample(4), 10, "arithmetic midpoint");
near(smooth01(0), 0, "smooth start"); near(smooth01(1), 1, "smooth end");

// Independent input mutation cannot change a compiled curve.
const mutable = [{ x: 0, y: 2 }, { x: 1, y: 8 }];
const locked = compileCurve(mutable);
mutable[0].y = 200; mutable.push({ x: 2, y: 900 });
near(locked.sample(0), 2, "owned points");
check(Object.isFrozen(locked.points) && Object.isFrozen(locked.points[0]), "frozen points");

// XP boundaries, cap retains total and surplus rather than silently deleting it.
check(JSON.stringify(xp.thresholds) === JSON.stringify([0, 60, 132, 222, 342, 462, 612]), "thresholds");
for (let i = 0; i < xp.thresholds.length; i += 1) {
  check(xp.locate(xp.thresholds[i]).level === i + 1, "exact XP boundary");
  if (i > 0) check(xp.locate(xp.thresholds[i] - 1).level === i, "before XP boundary");
}
for (let total = 0; total <= 700; total += 1) {
  const row = xp.locate(total);
  check(row.totalXP === total, "total XP preserved");
  check(row.earnedInLevel >= 0, "nonnegative in-level XP");
  check(row.capped || (row.progress >= 0 && row.progress < 1), "progress domain");
}
check(xp.locate(235).level === 4 && xp.locate(235).remainingXP === 107, "235 XP");
check(xp.locate(620).capped && xp.locate(620).earnedInLevel === 8, "surplus at cap");
check(pacing.every(p => p.jobsFromZero === 6 && p.surplusXP === 0), "six jobs each");
check(pacing[5].secondsFromZero === 216, "sixth segment time");
check(pacingFromZero([72], [15], [24])[0].surplusXP === 3, "integer pacing surplus");

// Invalid content fails before use; no implicit sort/coercion/extrapolation.
rejects(() => compileCurve([{ x: 1, y: 1 }, { x: 1, y: 2 }]), "duplicate x");
rejects(() => compileCurve([{ x: 2, y: 1 }, { x: 1, y: 2 }]), "unsorted x");
rejects(() => compileCurve([{ x: 0, y: 0 }, { x: 1, y: 2 }]), "zero log value");
rejects(() => compileCurve([{ x: 0, y: 2 }, { x: 1, y: 1 }], { nondecreasing: true }), "falling capacity");
rejects(() => compileCurve([{ x: 0, y: 1, mode: "magic" }, { x: 1, y: 2 }]), "unknown mode");
rejects(() => compileCurve([{ x: 0, y: 1, typo: 3 }, { x: 1, y: 2 }]), "typo field");
rejects(() => garden.at(NaN), "NaN stage");
rejects(() => garden.at(0), "before stage domain");
rejects(() => garden.at(12.001), "after stage domain");
rejects(() => garden.at(3, 0), "invalid time scale");
rejects(() => estimate(garden.at(1), 0, 1), "zero efficiency");
rejects(() => estimate(garden.at(1), 1, -1), "negative travel");
rejects(() => compileXP([0, 10]), "zero XP cost");
rejects(() => xp.locate(1.5), "fractional XP");
rejects(() => pacingFromZero([10], [0], [5]), "zero reward");

const round = n => Number(n.toFixed(6));
console.log(JSON.stringify({
  checks,
  selected: [1, 4, 6, 7, 12].map(stage => {
    const j = garden.at(stage);
    return { stage, work: round(j.work), idealSec: round(j.idealSec) };
  }),
  extended12: { seconds: round(estimate(extended, 0.75, 5).seconds), limit: extended.windowSec },
  xp235: xp.locate(235),
  pacingSeconds: pacing.map(p => p.secondsFromZero),
  riseWarnings: auditDiscrete(stages, 1.35).map(w => ({ stage: w.stage, ratio: round(w.ratio) }))
}, null, 2));
```

### 9.1. Cách đọc kết quả và giới hạn chứng cứ

Kết quả phải có năm hàng chọn lọc khớp mục 7.2, `extended12.seconds=41`, `limit=45`, cấp của 235 XP bằng 4, còn 107 XP và thời lượng các đoạn XP là `[120,144,168,192,192,216]`. `progress` ở 235 XP là `13/120`, có thể hiển thị thành phần trăm làm tròn nhưng không sửa tổng XP để khớp phần hiển thị.

`riseWarnings` chỉ kiểm tra tỷ lệ giữa **các màn nguyên trong mảng stages** với ngưỡng 1.35 đã chọn. Mảng rỗng không chứng minh không có dốc lớn giữa các mẫu hay không có đột biến vì thêm cơ chế mới. Muốn kiểm tra ở miền khác, phải chọn và báo độ phân giải tương ứng. Kiểm tra không vượt biên trong vòng lặp là kiểm tra hồi quy hữu hạn; tính không vượt của công thức smooth/log trên mỗi đoạn còn có lập luận toán ở mục 6.3.

Mã kiểm tra Q không giảm và mọi đoạn P không vượt hai đầu, nhưng không yêu cầu toàn bộ P không giảm. Điều đó bảo vệ nhịp nghỉ ở màn 7. Nó sao chép và đóng băng mốc để thay đổi mảng đầu vào không sửa cấu hình đã biên dịch. `estimate` là hàm nội bộ nhận snapshot từ `garden.at`, không phải bộ xác thực một đối tượng job tùy ý lấy từ mạng hoặc tệp lưu.

Math.log/exp trả giá trị gần đúng theo môi trường JavaScript. Vì thế, các phép so gần dùng sai số tương đối có sàn 1; đây không phải cam kết giống từng bit giữa mọi engine hoặc CPU. Khi cần mô phỏng xác định giữa máy, hãy xuất bảng số nguyên/fixed-point với chính sách làm tròn, phiên bản và kiểm thử chéo rõ ràng. Đừng dùng `toFixed(6)` trong báo cáo làm nguồn dữ liệu authoritative. [ECMAScript: Math.log](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-math.log).

### 9.2. Những gì chương trình cố ý không làm

- Không chạy mô phỏng thao tác tưới theo tick hay hình học đường đi; η và H do người gọi đặt.
- Không suy đoán khả năng người chơi hoặc điều chỉnh độ khó theo thất bại.
- Không bảo đảm công việc có đường đi khả thi, chỉ dẫn rõ hay công cụ thực sự đạt Q trong engine.
- Không tự nhận XP, mở khóa, lưu hoặc gửi cấu hình; `compileXP` chỉ tra cứu một tổng XP đã có.
- Không đổi thông số giữa lượt; việc giữ snapshot và áp dụng phiên bản ở ranh giới lượt là trách nhiệm tích hợp.
- Không coi một cảnh báo tỷ lệ là lỗi bắt buộc hoặc tự sửa bảng để xóa cảnh báo.

## 10. Đưa bảng vào engine mà không đổi nghĩa

### 10.1. Trình biên tập đường cong là giao diện, không phải luật trò chơi

Godot `Curve` và Unity `AnimationCurve` cho phép biểu diễn và lấy mẫu đường từ các mốc. Đường chính xác còn phụ thuộc tangent, chế độ nối và chính sách ngoài miền. Tài liệu Godot ghi rõ tangent có thể làm giá trị giữa các điểm vượt min/max của điểm; vì vậy, nhìn các mốc hợp lệ chưa đủ. [Godot: Curve](https://docs.godotengine.org/en/stable/classes/class_curve.html). Unity `Evaluate` trả giá trị ở hoành độ truy vấn; việc hoành độ đó đại diện cho stage hay thời gian là quyết định của mã sử dụng. [Unity: AnimationCurve.Evaluate](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/animationcurve/evaluate).

Nếu dùng đường có tangent tự do trong editor, kiểm tra cả đầu ra sau lấy mẫu. Nếu muốn đúng phép smooth/log của bài, hoặc thực hiện đúng công thức, hoặc xuất bảng đã kiểm tra. Chỉ chọn một curve trông tương tự trong editor không tạo ra cùng hợp đồng.

Các hàm nội suy cơ sở và smoothstep giúp triển khai, nhưng không tự hiểu đơn vị hay nội dung cần giữ nguyên. [Godot: GlobalScope, smoothstep](https://docs.godotengine.org/en/stable/classes/class_@globalscope.html#class-globalscope-method-smoothstep).

### 10.2. Tách cấu hình, snapshot và trình bày

Một adapter hợp lý có ba đối tượng:

1. **Cấu hình đã duyệt:** mốc, đơn vị, miền, phiên bản, công thức và chính sách làm tròn.
2. **Snapshot công việc:** stage, W,Q,T, tùy chọn hỗ trợ có hiệu lực, định danh cấu hình.
3. **UI:** mô tả nhiệm vụ và tiến trình dựa trên snapshot/luật thật, không tự suy W khác từ một bản curve mới.

Tạo snapshot trước khi công việc bắt đầu. Khi chuyển cấu hình, quyết định có cho tiếp tục công việc cũ không; nếu có, giữ snapshot. Nếu người chơi đổi hỗ trợ trong lượt, áp dụng theo chính sách đã thông báo và kiểm thử riêng, không lén sửa cả W lẫn T.

Không dùng `lerp(current,target,0.1)` mỗi frame để “làm mượt độ khó” mà không xác định lịch. Khi FPS đổi, thời gian tiến gần mục tiêu đổi. Ngay cả smoothing độc lập frame cũng chỉ giải quyết cách chuyển số theo thời gian, không giải quyết công bằng của việc thay luật giữa công việc. Tài liệu nội suy Godot phân biệt nội suy thông thường và smoothing phụ thuộc bước cập nhật; đọc đúng phạm vi của kỹ thuật. [Godot: Interpolation](https://docs.godotengine.org/en/stable/tutorials/math/interpolation.html).

### 10.3. Nguồn Q phải là thứ engine thực thi

Q có thể sai nếu hoạt ảnh mất thời gian, có cooldown, refill hoặc giới hạn tương tác không nằm trong bảng. Một cách kiểm tra tích hợp:

- Dùng fixture không có di chuyển, cấp đủ nước và giữ điều kiện tưới hợp lệ.
- Chạy cùng tổng thời gian mô phỏng ở các nhịp render được hỗ trợ.
- Đối chiếu lượng nước **đã xác nhận** với Q×thời gian hợp lệ, trong sai số/làm tròn đã chọn.
- Tách thời gian bị chặn, rỗng bình, pause hoặc chuyển mục tiêu.
- Sau đó thêm từng chi phí để biết H hoặc η còn có nghĩa không.

Đây là kế hoạch kiểm tra cần làm trong dự án, không phải việc chương trình JavaScript đã thực hiện. Nếu Q chỉ đạt ở điều kiện lý tưởng rất hiếm, dùng thêm một đường tham chiếu thực tế có nguồn đo và phân bố, không gán lại ý nghĩa cho Q cũ.

## 11. Quan sát nhịp thật và sửa đúng nguyên nhân

### 11.1. Định nghĩa thời gian trước khi báo trung bình

“Thời gian tới công cụ mới” có thể bao gồm đọc nhiệm vụ, sửa điều khiển, nghỉ, thất bại, menu và làm công việc cũ. Tách tối thiểu:

- Thời gian mô phỏng trong công việc.
- Thời gian tương tác có hiệu lực.
- Thời gian chờ bắt buộc hoặc quay lại.
- Thời gian ở menu/đọc/cài đặt theo phạm vi nghiên cứu đã đồng ý.
- Số công việc hoàn thành, thử chưa đạt, bỏ qua và dừng tự nguyện.

Đừng chuyển mọi lượt bỏ dở thành “mất đúng 30 giây”, cũng đừng chỉ giữ lượt thành công rồi nói toàn bộ người chơi cần 18 giây. Mẫu số và lý do thiếu dữ liệu phải xuất hiện cạnh tỷ lệ hoặc thời gian báo cáo.

### 11.2. Tách ít nhất ba giả thuyết

Khi màn 6 có nhiều lượt chưa hoàn thành:

| Giả thuyết | Dấu hiệu cần kiểm tra | Thay đổi phù hợp để thử |
|---|---|---|
| Khối lượng vượt năng lực/chi phí | Người chơi hiểu mục tiêu, làm đúng nhưng thiếu thời gian | Đổi W hoặc T trong một biến thể đã ghi |
| Cơ chế hoặc phản hồi chưa rõ | Không tìm được trạm, nhầm mục tiêu, không nhận ra tưới hợp lệ | Sửa chỉ dẫn/phản hồi, không chỉ hạ W |
| Rào cản điều khiển/đọc | Mất input, nút khó dùng, chữ không đọc được | Sửa tương tác và hỗ trợ, không bắt luyện thêm |

Một màn khó do thông tin bị che không nhất thiết trở nên tốt khi chỉ cho thêm nước. Ngược lại, hướng dẫn dài hơn không sửa được một hạn thời gian toán học bất khả thi.

### 11.3. Đoạn nghỉ và bước mở khóa cần kiểm tra riêng

Nếu thay P từ 0.65 xuống 0.55 ở màn 7, kiểm tra người chơi có nhận ra mình vừa có khoảng thử nghiệm hay không. Sự giảm P không bảo đảm cảm giác nghỉ nếu bố cục mới đòi hỏi nhớ nhiều hơn, chữ dày hơn hoặc công cụ mới chưa quen.

Nếu chi phí XP giữ sáu công việc nhưng mỗi công việc kéo dài hơn, hỏi việc lặp có còn nội dung mới không. Có thể thêm biến thể hữu ích, giảm số công việc, cho lựa chọn mở ngang hoặc cho phép đi tiếp mà không đạt một nâng cấp tùy chọn. Không dùng con số XP để che thiếu nội dung hoặc buộc người chơi ở lại khi họ muốn dừng.

### 11.4. Giữ kết quả đúng phạm vi

Một bộ test số học PASS cho biết phép tính, biên dữ liệu và ví dụ có đáp ứng những bất biến đã viết hay không. Một buổi thử có vài người cung cấp bằng chứng cụ thể về cách họ tương tác trong bản dựng đó. Hai loại chứng cứ hỗ trợ nhau nhưng không thay nhau.

Không đặt một “đường kỹ năng trung bình” rồi kết luận người chơi ngoài đường ấy là sai. Có thể dùng các nhóm điều kiện được khai báo trước, nhưng lựa chọn hỗ trợ cần được tôn trọng và trải nghiệm vẫn cần đường phục hồi. Bài này không triển khai hệ thích nghi, xếp hạng người chơi hay kiểm định thống kê về hiệu quả học.

## Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân có thể có | Cách sửa có thể kiểm tra |
|---|---|---|
| Số cây tăng đều nhưng màn cuối quá tải | Q, H và yêu cầu mới không được đặt cạnh W | Xuất bảng P và dòng thời gian giả định; kiểm thử điều kiện thật |
| Chi phí XP tăng mạnh nhưng lên cấp vẫn nhanh | Phần thưởng cũng tăng mạnh | So C/r và thời lượng công việc, không chỉ C |
| Mọi nâng cấp có cảm giác vô ích | W tăng tự động đúng theo trang bị hiện tại | Giữ nội dung cũ ổn định hoặc công bố rõ chế độ scale |
| Một mốc rất khó dù đường cong trơn | Bậc `ceil`, cơ chế mới hoặc thao tác đồng thời | Kiểm tra dữ liệu rời rạc và gắn nhãn mốc cơ chế |
| Màn nghỉ bị xóa sau “sửa lỗi” | Kiểm tra đơn điệu áp dụng nhầm cho P | Chỉ yêu cầu Q/ngưỡng XP theo đúng ý đồ; giữ lý do mốc nghỉ |
| Giá trị âm hoặc vượt trần giữa hai mốc | Tangent tự do gây overshoot | Kiểm tra output sau sample hoặc dùng nội suy có bảo đảm phù hợp |
| Người chơi quay lại sau menu gặp hạn khó hơn | Dùng thời gian lịch hoặc tổng phiên làm x | Chọn stage hoặc đồng hồ chủ động đã định nghĩa, loại pause đúng |
| 60 FPS và 144 FPS áp dụng đường khác nhau | Cộng tiến trình theo frame hoặc lerp cố định | Tra cùng x authoritative, kiểm thử cùng tổng thời gian mô phỏng |
| Đủ XP nhưng cấp không nhất quán | Trộn chi phí đoạn với tổng ngưỡng | Chọn một nguồn chân lý; test chính xác ở ngưỡng và trước một đơn vị |
| Phần thưởng lớn làm mất XP thừa | Reset XP sau hoạt ảnh tăng cấp | Tra tổng XP hoặc lặp mang phần dư; animation chỉ trình bày |
| Chế độ thêm thời gian không giúp gì | Một bộ scale khác tăng lại W | Test bất biến W,Q giữ nguyên khi đổi timeScale |
| Ngoại suy cuối chiến dịch cho số vô hạn | Không chặn miền hoặc kiểm tra hữu hạn | Từ chối stage ngoài miền và duyệt cấu hình mở rộng |
| Đổi profile làm lượt đang chạy đổi yêu cầu | UI/runtime tra cấu hình sống thay vì snapshot | Giữ phiên bản và thông số theo công việc đến ranh giới quy định |
| Tỷ lệ thành công “đẹp” nhưng nhiều người dừng | Chỉ tính lượt hoàn thành | Báo mẫu số, dừng và thiếu dữ liệu riêng; không suy diễn nguyên nhân |
| Đường nội suy đẹp nhưng game vẫn khó đọc | Đang sửa tải số thay lỗi camera/UI | Kiểm tra thông tin và điều khiển trước khi đổi đường W |
| Cảnh báo tự động làm lệch nội dung | Công cụ sửa mốc mà không ghi ý đồ | Để cảnh báo phục vụ review; yêu cầu xác nhận cấu hình mới |

## Bài thực hành

Mỗi bài dưới đây độc lập; không mang thay đổi hoặc XP từ bài trước sang bài sau. Ghi giả định, đơn vị, phép tính và giới hạn kết luận trước khi xem đáp án.

### Bài 1 — Tỷ lệ không phải xác suất

Một công việc có W=36 đơn vị nước, Q=1.5 đơn vị/giây, T=40 giây. Dùng kịch bản η=0.75 và H=6 giây, không có tưới khi di chuyển.

1. Tính thời gian tưới lý tưởng, P và tổng thời gian kịch bản.
2. Giữ W,Q,η,H nhưng đổi T thành 30 giây. P và điều kiện đáp ứng hạn đổi thế nào?
3. Viết một câu kết luận không gán P thành tỷ lệ thắng.

### Bài 2 — Chọn phép nối theo ý nghĩa

Hai mốc ở x=2,y=4 và x=6,y=16. Tất cả dữ liệu dương.

1. Tại x=4, nội suy tuyến tính trong giá trị và tuyến tính trong log cho gì?
2. Dùng smooth trong log thì tại chính giữa đoạn cho gì? Tại x=3, tỷ trọng smooth là bao nhiêu, và y là biểu thức nào?
3. Nếu đoạn được đặt `hold`, giá trị tại x=5.999 và x=6 là gì?
4. Hai mốc y cùng bằng 4 với mode smooth có tạo ra phần phình ở giữa không trong công thức của bài?

### Bài 3 — Bắt bước tăng bị che

Ba màn đều có T=30 giây, cùng cơ chế. Dữ liệu lần lượt là `(W,Q) = (12,1.0), (18,1.5), (30,1.5)`.

1. Tính P từng màn và tỷ lệ bước P2/P1, P3/P2.
2. Muốn màn 3 có P=0.5, giữ Q=1.5 và T=30, cần W bao nhiêu?
3. Với η=0.8 và H=10 giây, so thời gian kịch bản màn 3 trước/sau sửa.
4. Vì sao chưa thể kết luận màn 1 và màn 2 có cùng trải nghiệm chỉ vì P bằng nhau?

### Bài 4 — XP riêng và XP tích lũy

Dùng sáu chi phí `[60,72,90,120,120,150]`. Hồ sơ có tổng XP 235, cấp 1 bắt đầu ở 0 XP.

1. Ghi cấp hiện tại, XP trong cấp, phần còn lại tới cấp tiếp và tỷ lệ tiến trình trong cấp.
2. Một phép thử độc lập bắt đầu từ 0 XP của đoạn có chi phí 72; mỗi công việc thưởng 15 XP và mất 24 giây, không có thất bại hay thời gian giữa việc. Cần bao nhiêu công việc? Bao nhiêu giây? Thừa bao nhiêu XP?
3. Phần thừa phải được xử lý thế nào nếu tiếp tục chuỗi tiến trình? Mã `pacingFromZero` có tự làm việc đó không?

### Bài 5 — Hỗ trợ có tác dụng và không đổi luật ngầm

Dùng đúng công việc màn 12 của ca Vườn Nhỏ: W=56.7, Q=2.1, cửa sổ gốc 30 giây. Người chơi chọn x1.5 thời gian. Tất cả tính toán vẫn là kịch bản tổng hợp.

1. Với η=0.75,H=5, ghi hạn trước/sau, P trước/sau và tổng thời gian.
2. Với η=0.5,H=5, thời gian bao nhiêu? Hạn 45 có đủ không?
3. Một bản tích hợp tăng W thành 85.05 khi nhận x1.5. Nó có giữ bất biến của bài không? Tại sao?
4. Nếu bật tùy chọn giữa lượt, nêu một chính sách áp dụng minh bạch có thể kiểm tra, không giả định chương trình mẫu đã thực hiện nó.

### Bài 6 — Biên dữ liệu và hồi quy

Viết hoặc mô tả các kiểm tra độc lập sau, dựa đúng hợp đồng của `compileCurve`, `compileXP` và `garden.at`:

- Hai điểm có cùng x nhưng khác y.
- Hai điểm y giảm, với `nondecreasing=true`.
- Hai điểm y giảm, với `nondecreasing=false`.
- Màn có x=12.1 trong ca mẫu.
- Lịch XP `[60,0,90]`.
- Biên hold x=2 của đoạn `{x:1,y:4,mode:"hold"}` → `{x:2,y:16}`.
- Thay `pressureInput[0].y` sau khi compile rồi tra lại x=1.

Với mỗi trường hợp, ghi PASS/REJECT mong đợi theo nghĩa đầu vào được chấp nhận hay bị từ chối, không chỉ “không crash”. Thêm một kiểm tra chứng minh đổi x1 thành x2 thời gian không tăng W.

<details>
<summary>Đáp án và lập luận đối chiếu cho sáu bài</summary>

**Bài 1.** Thời gian tưới lý tưởng `36/1.5=24` giây. Với T=40, `P=36/(1.5×40)=0.6`. Kịch bản cần `36/(1.5×0.75)+6=38` giây, nằm trong 40. Đổi T=30 cho P=0.8 nhưng thời gian công việc vẫn 38 giây; kịch bản không đáp ứng hạn. Một kết luận đúng: “Trong giả định không chồng lấp đi lại và tưới, cấu hình 40 giây chứa được kịch bản 38 giây; cần thử bản dựng để biết thời gian thật.” Không có xác suất thắng được ước lượng ở đây.

**Bài 2.** Tại x=4, t=0.5: nội suy giá trị cho 10, log cho 8. Smooth ở chính giữa cũng có s=0.5 nên cho 8. Tại x=3, t=0.25, `s=3/16-2/64=5/32=0.15625`; `y=exp((27/32)ln4+(5/32)ln16)=4×4^(5/32)`. Không thay s bằng 0.25. Hold cho 4 tại 5.999 và 16 tại 6. Hai mốc 4 → 4 cho hằng số 4 trong công thức này; không có tangent tự do tạo overshoot.

**Bài 3.** P lần lượt bằng 0.4,0.4,2/3. Tỷ lệ bước là 1 và 5/3, tức bước thứ ba tăng khoảng 66.7% so với trước. Đặt P3=0.5 thì `W3=0.5×1.5×30=22.5`. Trước sửa, thời gian `30/(1.5×0.8)+10=35` giây; sau sửa là `22.5/1.2+10=28.75` giây. Hai màn đầu cùng P chỉ bằng nhau trong chỉ số sử dụng lý tưởng; bố cục, học công cụ, độ rõ và chi phí khác vẫn có thể khác. Không gọi Q tăng 50% là kỹ năng người chơi tăng 50%.

**Bài 4.** Ngưỡng là `[0,60,132,222,342,462,612]`; 235 nằm từ 222 đến trước 342 nên ở cấp 4, có 13 XP trong cấp, còn 107, tiến trình `13/120≈0.1083333`. Phép thử độc lập cần `ceil(72/15)=5` công việc, 120 giây, nhận 75 XP và thừa 3. Khi tiếp tục, giữ 3 trong tổng XP hoặc phần dư của cấp mới. `pacingFromZero` chỉ ước lượng từng đoạn từ 0, không tự chuyển phần dư qua các đoạn; không cộng các hàng đó để khẳng định chính xác thời gian của một chuỗi có dư.

**Bài 5.** Hạn 30 →45 giây; P0=0.9 →0.6; W,Q giữ nguyên. Với η=0.75,H=5, tổng 41 giây, không vừa hạn 30 nhưng vừa 45. Với η=0.5, tổng `56.7/1.05+5=59` giây nên 45 chưa đủ trong giả định đó. Tăng W thành 85.05 đã bù lại toàn bộ hệ số thời gian: P trở về 0.9, trái bất biến của ví dụ. Một chính sách minh bạch là nhận thay đổi từ công việc tiếp theo và thông báo phạm vi; hoặc chỉ kéo dài hạn hiện tại theo một luật cụ thể đã công bố, giữ W,Q và không rút phần thời gian đã được cấp. Phải kiểm tra chuyển trạng thái riêng; mẫu chỉ tạo snapshot, chưa xử lý thay đổi giữa lượt.

**Bài 6.** Kết quả cần có:

| Trường hợp | Mong đợi | Lý do |
|---|---|---|
| Trùng x | REJECT | Không có đoạn có chiều rộng dương rõ ràng |
| y giảm, bắt buộc không giảm | REJECT | Vi phạm chính sách riêng của đường |
| y giảm, không bắt buộc không giảm | PASS | Đoạn nghỉ là dữ liệu hợp lệ |
| x=12.1 | REJECT | Ngoài miền ca mẫu |
| XP có chi phí 0 | REJECT | Ngưỡng không tăng nghiêm ngặt |
| Hold tại đúng x=2 | PASS, nhận 16 | Khoảng cũ nửa mở, mốc mới có hiệu lực |
| Sửa mảng gốc sau compile | PASS, kết quả x=1 vẫn 0.35 | Bộ biên dịch sở hữu bản sao đã đóng băng |

Kiểm tra hỗ trợ cần so `garden.at(12,1).work` với `garden.at(12,2).work` bằng sai số đã định, đồng thời xác nhận hạn nhân hai và actualP chia hai. Chỉ so số cây trên UI chưa đủ nếu backend đã thay W khác.

</details>

## Câu hỏi tự kiểm tra

Trước khi dùng một đường mới, tự trả lời:

1. Trục ngang là stage, cấp, XP hay thời gian nào? Ai sở hữu giá trị đó?
2. W,Q,T có đơn vị gì; giá trị nào đã đo và giá trị nào chỉ là giả định?
3. Tăng trưởng tương đối có đang nhanh hơn năng lực hoặc phần thưởng không?
4. Có bậc làm tròn, plateau, công cụ mới hoặc khoảng nghỉ nào cần giữ nguyên?
5. Tại đúng ngưỡng XP và trước một đơn vị, cấp có đúng không; XP thừa có được giữ không?
6. Đổi hỗ trợ có tác dụng thực hay bị một bộ scale khác bù lại?
7. Bảng kiểm thử chứng minh điều gì và chưa nói được gì về người chơi thật?
8. Một bản lưu hoặc lượt đang chạy dùng phiên bản curve nào sau khi cấu hình mới xuất hiện?

<details>
<summary>Đáp án gợi ý cho tám câu tự kiểm tra</summary>

**Câu 1.** Phải chọn một trục có ý nghĩa và nguồn sở hữu, chẳng hạn stage nội dung do luật trò chơi xác nhận; stage không phải số phút đã luyện. Nếu dùng thời gian chủ động thì cần định nghĩa rõ pause/menu để việc đọc hoặc đổi phím không tự tăng yêu cầu.

**Câu 2.** W là đơn vị nước, Q là đơn vị nước/giây, T là giây mô phỏng; P không có đơn vị. Trong ca mẫu, các mốc và η,H là giả định thiết kế. Một con số có đơn vị vẫn không trở thành quan sát thực nghiệm khi chưa đo trong điều kiện đã ghi.

**Câu 3.** So tỷ lệ W/Q khi T cố định, hoặc P và các tỷ lệ bước khi T đổi; với tiến trình, so C/r rồi thêm thời lượng và làm tròn. Hai phía cùng tăng không triệt tiêu trừ khi các tỷ lệ phù hợp; đừng chỉ so chênh lệch tuyệt đối.

**Câu 4.** Kiểm tra các màn nguyên, bậc ceil/hold và ghi lý do cho plateau hay thay cơ chế. Một đoạn nghỉ là dữ liệu hợp lệ; chỉ bật bất biến không giảm cho đại lượng đã cam kết, như Q trong lịch nâng cấp này, không tự xóa giảm P ở màn 7.

**Câu 5.** Tổng XP đúng ngưỡng thuộc cấp mới, trước một đơn vị vẫn thuộc cấp trước; XP vượt ngưỡng phải còn trong tổng hoặc phần dư. Với 235 XP, cấp 4 bắt đầu tại 222 nên còn 13 XP trong cấp, không được mất phần dư vì hoạt ảnh tăng cấp.

**Câu 6.** So cùng snapshot nội dung trước/sau: trong lựa chọn thêm thời gian, W,Q không đổi, hạn nhân hệ số và P chia hệ số. Nếu W cũng tăng theo cùng hệ số, hỗ trợ đã bị bù lại; cần test riêng chuyển trạng thái khi đổi tùy chọn giữa lượt.

**Câu 7.** Assert xác nhận công thức, miền, snapshot và bất biến của mô hình trong các trường hợp đã chạy. Nó không đo kỹ năng, khả năng đọc, tính khả thi đường đi hay xác suất thành công; η,H chỉ là kịch bản cho tới khi có bằng chứng từ bản dựng và quan sát phù hợp.

**Câu 8.** Lượt đang dở phải gắn với định danh cấu hình và snapshot W,Q,T đã chốt. Bản mới chỉ có hiệu lực ở ranh giới đã công bố, hoặc qua chuyển đổi được kiểm tra; việc tra stage cũ vào curve mới có thể đổi yêu cầu âm thầm nên không phải chính sách tiếp tục an toàn.

</details>

## 12. Bàn giao một cấu hình

Một bản bàn giao hữu ích gồm bảng mốc có lý do, miền/đơn vị, output kiểm thử, các cảnh báo đã xem xét, fixture biên và kế hoạch thử trong engine. Ghi rõ chưa có thử hình ảnh, điều khiển hoặc người thật nếu chưa làm. Không gọi một cấu hình “đã cân bằng” chỉ vì mọi phép assert đều chạy xong.

## Checklist nghiệm thu

- [ ] Kiểm tra đầu vào thiếu, không hữu hạn, sai kiểu, x trùng và miền ngoài dự kiến.
- [ ] Kiểm tra chính xác các mốc, các đoạn giữ và các màn nguyên thực sự dùng.
- [ ] Xuất đồng thời W,Q,T,P và tỷ lệ bước, không chỉ một đường màu.
- [ ] Chạy lịch XP với phần thưởng nguyên và kiểm tra phần dư ở biên.
- [ ] Thử nhiều η,H và tùy chọn, không giấu kịch bản chưa đáp ứng hạn.
- [ ] So snapshot áp dụng trong lượt với UI và dữ liệu log ở bản dựng.
- [ ] Thử cùng nội dung với những điều kiện đầu vào/hỗ trợ được hỗ trợ; tôn trọng quyền dừng.
- [ ] Chỉ sửa một giả thuyết chính trong mỗi biến thể khi muốn hiểu nguyên nhân.
- [ ] Ghi tên trục, nguồn sở hữu, đơn vị, miền, kiểu làm tròn và phiên bản cho từng curve; không dùng thời gian lịch thay stage hoặc thời gian chủ động.
- [ ] Giữ được P giảm 0.65 → 0.55 ở màn 6 → 7 và các plateau đã duyệt; kiểm tra Q riêng theo hợp đồng không giảm.
- [ ] Với màn 12, xác nhận x1.5 giữ W=56.7,Q=2.1, đổi hạn 30 → 45 và P 0.9 → 0.6; từ chối bản tăng lại W để bù hỗ trợ.
- [ ] Đánh dấu rõ chưa kiểm chứng thực tế nếu Q, η,H, thời gian chơi, khả năng đọc hoặc input chưa được đo trong bản dựng; không coi PASS số học là nghiệm thu trải nghiệm.

Điểm kết thúc của bài là một **mô hình có thể phản biện**, không phải công thức quyết định trải nghiệm thay người chơi. Đường tốt giúp đội phát hiện giả định sai sớm và thử đúng câu hỏi trong bản dựng.

## Tài liệu tham khảo

Các nguồn dưới đây đã được mở khi biên soạn. Chúng hỗ trợ toán/hành vi API hoặc phương pháp thử được nêu, không chứng nhận số liệu Vườn Nhỏ, η,H, các mốc XP hay mức độ dễ chịu của một game thực tế. Khóa phiên bản engine trong dự án trước khi áp dụng; trang `stable` và tài liệu Web có thể đổi.

1. [Godot — Curve](https://docs.godotengine.org/en/stable/classes/class_curve.html): mốc, tangent, lấy mẫu và lưu ý giá trị giữa điểm có thể vượt các giá trị biên do tangent. Không đồng nhất với công thức smooth/log tự viết của bài.
2. [Godot — GlobalScope: smoothstep](https://docs.godotengine.org/en/stable/classes/class_@globalscope.html#class-globalscope-method-smoothstep): hàm nội suy Hermite và miền thao tác. Bài vẫn công bố công thức riêng để người học kiểm tra.
3. [Godot — Interpolation](https://docs.godotengine.org/en/stable/tutorials/math/interpolation.html): nội suy và khác biệt giữa lấy mẫu theo tỷ trọng với smoothing theo thời gian/bước cập nhật.
4. [Unity 6.0 — AnimationCurve.Evaluate](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/animationcurve/evaluate): lấy mẫu đường ở một hoành độ; ý nghĩa stage, đơn vị và ngoài miền cần do hệ thống game quy định.
5. [ECMAScript — Math.log](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-math.log): miền và kết quả logarit gần đúng; tham khảo cùng Math.exp, Number và các phép kiểm tra hữu hạn khi chạy JavaScript.
6. [NIST — Randomized block designs](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm): kiểm soát những nguồn biến thiên đã biết bằng thiết kế thử phù hợp. Không thay cho việc xác định câu hỏi, chất lượng quan sát, cỡ mẫu và giới hạn suy luận của nghiên cứu cụ thể.
