# Đồng bộ hoạt ảnh với di chuyển và sự kiện gameplay

> **Trọng tâm bài học:** Đồng bộ nhịp bước và sự kiện hoạt ảnh bằng độ dời được chấp nhận, đồng hồ có đơn vị và lịch sử marker rõ ràng, thay vì dựa vào số frame dựng. **Nguyên tắc cốt lõi:** Mỗi dữ liệu gameplay có một chủ sở hữu ghi cuối cùng; hoạt ảnh và cue diễn tả kết quả đó nhưng không tự tạo thêm di chuyển, nước hoặc một lần cam kết mới.

## Mục tiêu học tập

Sau khi làm bài, bạn có thể:

- Chỉ rõ hệ thống sở hữu vị trí, kết quả tương tác, thời điểm cam kết hành động và tư thế hiển thị.
- Dùng vận tốc hoặc quãng đường thực tế sau xử lý di chuyển để điều khiển nhịp bước, thay vì dùng trực tiếp ý định từ bàn phím.
- Phát hiện marker bằng khoảng thời gian đã đi qua, kể cả khi một lần cập nhật vượt nhiều marker hoặc nhiều vòng lặp.
- Thiết kế hành động có bắt đầu, cam kết, kết thúc và hủy; giải thích kết quả khi hủy đúng tick cam kết.
- Tách tín hiệu trang trí khỏi sự kiện thay đổi trạng thái, đồng thời đặt tên sự kiện để tránh phát lặp trong phạm vi đã công bố.
- Kiểm tra rằng thay đổi số khung hình dựng không làm thay đổi vị trí, số lần tưới hoặc chuỗi cue của cùng một lịch mô phỏng.

## 1. Bối cảnh và kiến thức đầu vào

Một nhân vật có thể bước rất đều mà vẫn trượt trên sàn. Một động tác tưới cây có thể trông đúng nhưng lại làm tăng lượng nước hai lần. Hai lỗi ấy cùng xuất phát từ một khoảng trống thiết kế: hệ thống chưa thống nhất **ai quyết định sự thật của trò chơi, hệ thống nào chỉ diễn tả sự thật đó và mỗi sự kiện thuộc thời điểm nào**.

Đồng bộ không có nghĩa là chạy mọi thứ trong cùng một hàm cập nhật. Mô phỏng, bộ giải va chạm, đồ thị hoạt ảnh, âm thanh và bộ dựng hình có thể chạy với lịch khác nhau. Điều cần giữ là hợp đồng dữ liệu giữa chúng. Bài này xây dựng hợp đồng đó bằng một nguyên mẫu làm vườn không có chiến đấu: nhân vật đi dọc lối, gặp mép chặn và thực hiện động tác tưới cây.

Bạn cần biết biến trạng thái, hàm cập nhật, thời gian trôi qua, clip lặp, blending và va chạm cơ bản. Ví dụ dùng JavaScript chạy trên Node.js; không cần cài engine hay tải tài nguyên. Các phép tính 1D, milimét nguyên và tick nguyên được chọn để nhìn rõ quan hệ nhân quả, không phải vì mọi trò chơi phải dùng cùng đơn vị.

Đọc hết phần hợp đồng trước khi ghép đoạn mã vào một engine. Nếu chỉ chép một callback phát âm thanh, bạn chưa giải quyết được tình huống bị chặn, pause, hủy hành động, nhảy thời gian hoặc phát lại dữ liệu.

## 2. Tách sự thật của trò chơi khỏi cách biểu diễn

### 2.1. Ba loại thông tin thường bị gọi chung là “event”

| Loại | Ví dụ trong khu vườn | Quyền được có | Điều không được tự suy ra |
| --- | --- | --- | --- |
| Lệnh hoặc ý định | Người chơi yêu cầu đi phải, nhấn tưới | Đề nghị mô phỏng thực hiện | Nhấn nút không chứng minh nhân vật đã đi hay cây đã được tưới |
| Kết quả có thẩm quyền | Vị trí sau va chạm, cây nhận nước tại tick 5 | Thay đổi trạng thái trò chơi theo luật | Không phụ thuộc việc mesh có đang được dựng hay không |
| Cue trình bày | Tiếng bước chân, bình tưới nghiêng, hạt nước | Diễn tả kết quả hoặc nhịp tư thế | Không tự tăng tài nguyên, hoàn tất nhiệm vụ hoặc ghi nhận tương tác |

Một marker tên “nghiêng bình” nói rằng clip đã đến tư thế đó. Nó không chứng minh có nước trong bình, cây còn tồn tại hay yêu cầu tương tác hợp lệ. Ngược lại, sự kiện “cây đã nhận nước” do mô phỏng phát ra có thể làm xuất hiện hạt nước, dù clip bị thay bằng một phiên bản rút gọn.

Trong nguyên mẫu này, hệ thống gameplay sở hữu số lần tưới. Bridge hoạt ảnh chỉ tạo tham số và cue. Đây là **lựa chọn kiến trúc của ví dụ**, không phải cam kết rằng mọi engine tự áp dụng ranh giới ấy.

### 2.2. Một giá trị chỉ có một chủ sở hữu ghi cuối cùng

Bảng trách nhiệm nên đủ cụ thể để biết ai sửa một lỗi:

| Dữ liệu | Chủ sở hữu | Bên đọc |
| --- | --- | --- |
| Vị trí thân nhân vật sau xử lý chặn | Mô phỏng di chuyển | Camera, bridge, lưu trạng thái |
| Quãng đường thực sự của tick | Mô phỏng di chuyển | Nhịp bước và thống kê |
| Hành động đang diễn ra, mã lần thực hiện | Mô phỏng hành động | Lớp hoạt ảnh phần thân trên |
| Kết quả tưới được chấp nhận hay từ chối | Luật gameplay | UI và bộ phát hiệu ứng |
| Trọng số, clip, tư thế xương | Hệ thống hoạt ảnh | Bộ dựng hình |
| Vị trí được nội suy để vẽ | Tầng trình bày | Camera hoặc renderer theo hợp đồng riêng |
| Lịch phát âm thanh trang trí | Bộ trình bày | Bộ trộn âm thanh |

Nếu bộ điều khiển di chuyển cộng 10 cm vào đối tượng, rồi hoạt ảnh root motion cũng cộng thêm 10 cm, nhân vật đã đi 20 cm dù cả hai hệ thống đều “tính đúng” phần mình. Vấn đề nằm ở quyền ghi trùng nhau.

Tương tự, nếu code tương tác đã xác nhận tưới rồi callback của clip lại xác nhận lần nữa, thêm một biến chống rung hình sẽ không giải quyết gốc lỗi. Phải bỏ đường ghi gameplay thứ hai hoặc đưa cả hai về cùng một giao thức có thẩm quyền.

### 2.3. “Animation-driven” vẫn cần luật rõ ràng

Có trò chơi muốn thời điểm tương tác xuất phát từ dữ liệu do người làm hoạt ảnh biên soạn. Điều đó hoàn toàn có thể làm được. Điểm phân biệt là dữ liệu thời gian ấy được đưa vào mô phỏng bằng cách nào:

- Lúc nạp nội dung, đọc marker ngữ nghĩa “pour_commit”, kiểm tra hợp lệ và chuyển thành mốc của định nghĩa hành động.
- Khi hành động bắt đầu, mô phỏng dùng định nghĩa đã chốt để lập lịch cam kết.
- Callback hình ảnh có thể thông báo cùng marker cho âm thanh, nhưng không trở thành một quyền ghi gameplay độc lập.
- Khi thay clip hoặc retime, dữ liệu định nghĩa cần được kiểm tra và cập nhật có chủ đích.

Vì vậy không nên hiểu bài này thành “animation event luôn bị cấm dùng cho gameplay”. Điều bị phản đối là **dùng một callback trình bày có thể bị bỏ, lặp hoặc đánh giá theo lịch khác làm nguồn sự thật mà không định nghĩa hợp đồng**.

## 3. Thống nhất đồng hồ và thời điểm lấy mẫu

### 3.1. Bốn đại lượng khác nhau

1. **Tick mô phỏng:** bước rời rạc mà luật chơi tiêu thụ lệnh. Ví dụ là 20 tick/giây, tức 50 ms/tick.
2. **Thời gian clip:** vị trí trên nội dung hoạt ảnh, thường đo bằng giây hoặc pha chuẩn hóa.
3. **Thời gian trình bày:** thời điểm renderer muốn lấy mẫu để vẽ, có thể nằm giữa hai snapshot.
4. **Thời gian thực:** đồng hồ dùng cho giao diện hoặc đo hiệu năng, không nhất thiết dừng khi gameplay pause.

Nếu tốc độ clip bằng 2, một giây mô phỏng có thể tiến hai giây trên clip. Nếu trò chơi pause, mô phỏng có thể không tiến nhưng menu vẫn hoạt động. Không biến đổi các đại lượng ấy chỉ vì tất cả đều có tên “time”.

Ở lịch 20 Hz, hành động bắt đầu tick 2 và cam kết sau 3 tick sẽ cam kết tick 5. Thời gian chờ là 150 ms mô phỏng. Không đổi thành “sau ba khung hình dựng”: ba frame ở 30 FPS và ba frame ở 144 FPS là hai khoảng khác nhau.

### 3.2. Chốt thứ tự công việc

Một tick của ví dụ làm theo thứ tự:

1. Kiểm tra lệnh hợp lệ trước khi sửa trạng thái.
2. Tăng chỉ số tick.
3. Giải quyết dịch chuyển hoặc nhánh teleport.
4. Xử lý hủy, rồi mới chấp nhận yêu cầu hành động mới nếu được phép.
5. Thực hiện cam kết đến hạn và kiểm tra lại điều kiện gameplay.
6. Kết thúc hành động đến hạn.
7. Xuất snapshot và danh sách kết quả có thẩm quyền.
8. Bridge tiêu thụ snapshot, tạo tham số hoạt ảnh và cue.

Hủy thắng cam kết trong cùng tick là một quyết định thiết kế cụ thể. Bạn có thể chọn ngược lại cho một trò chơi khác, nhưng phải viết thành luật và kiểm tra nó. Dựa vào thứ tự tình cờ giữa hai component sẽ tạo lỗi chỉ xuất hiện ở một scene hoặc sau một lần refactor.

### 3.3. Nội suy không được tạo lịch sử mới

Giả sử mô phỏng đã có vị trí 100 mm ở tick trước và 200 mm ở tick hiện tại. Renderer có thể vẽ ở:

\[
x_{\text{render}}=(1-\alpha)x_{\text{trước}}+\alpha x_{\text{hiện tại}},
\quad 0\leq\alpha\leq1.
\]

Bạn có thể gọi phép lấy mẫu này một hoặc một trăm lần mà không sinh thêm bước chân, nước hay lệnh tương tác. Nó chỉ đọc snapshot.

Không lấy hiệu vị trí giữa hai lần dựng hình để suy ngược quãng đường gameplay. Thay đổi FPS, nội suy, camera, rung trình bày hoặc một frame vẽ lặp đều có thể làm số đo ấy khác đi.

Với teleport, ví dụ chọn snap thẳng đến vị trí mới; không nội suy một hành trình đi bộ xuyên qua khu vườn. Một hiệu ứng chuyển cảnh có thể che thao tác snap, nhưng không được chuyển quãng teleport thành bước chân.

## 4. Ghép nhịp chân với di chuyển thực tế

### 4.1. Ý định, vận tốc yêu cầu và vận tốc được chấp nhận

Người chơi giữ nút đi phải trong khi đứng sát hàng rào:

- Ý định vẫn khác không.
- Bộ điều khiển có thể yêu cầu đi 100 mm.
- Bộ giải chặn chỉ cho đi 0 mm.
- Tốc độ thực tế bằng không.

Nếu đưa độ mạnh input trực tiếp vào chu kỳ chân, nhân vật sẽ bước tại chỗ sát hàng rào và tiếng giày vẫn vang. Đôi khi hiệu ứng đẩy vật là có chủ đích; khi đó nó cần trạng thái “đẩy”, không nên bị nhầm thành đi bộ thành công.

Với bước mô phỏng \(\Delta t\), dùng độ dời hợp lệ:

\[
\Delta\mathbf{x}_{\text{thực}}
=\mathbf{x}_{k}-\mathbf{x}_{k-1},
\qquad
v_{\text{thực}}
=\frac{\|\Delta\mathbf{x}_{\text{thực}}\|}{\Delta t}.
\]

Trong 3D, phải xác định dùng vận tốc tiếp tuyến trên mặt đất, vận tốc tương đối với mặt sàn hay vận tốc thế giới. Thang máy đưa nhân vật lên cao không nhất thiết làm đôi chân chạy. Băng chuyền, nền chuyển động và hoạt ảnh leo trèo cần hợp đồng riêng, không lấy độ dài vector 3D một cách máy móc.

### 4.2. Đổi tốc độ clip theo tốc độ tham chiếu

Nếu clip đi bộ gốc biểu diễn một chu kỳ dài \(L\) mét trong \(T\) giây:

\[
v_{\text{tham chiếu}}=\frac{L}{T},
\qquad
r=\frac{v_{\text{thực}}}{v_{\text{tham chiếu}}}.
\]

Ví dụ riêng của bài: một chu kỳ bước dài 1 m, clip tham chiếu dài 1 giây. Đi thật 100 mm mỗi tick 50 ms tương đương 2 m/s; hệ số phát cần khoảng 2 để giữ cùng số chu kỳ trên mét.

Đây mới là xấp xỉ động học. Nó không đảm bảo hết trượt chân khi:

- tốc độ đổi rất nhanh;
- clip có đoạn bàn chân đứng lâu hơn;
- chân tiếp xúc mặt dốc;
- bước chuyển từ đi sang chạy có pha khác nhau;
- retarget thay đổi chiều dài chân;
- nhân vật vừa quay vừa dịch chuyển.

Bạn có thể giới hạn tốc độ phát cho đẹp và dùng blend clip khác ngoài khoảng phù hợp. Khi giới hạn, hãy thừa nhận sai lệch quãng đường/chu kỳ còn lại; không gọi nó là đồng bộ chính xác. Foot locking hoặc IK là tinh chỉnh tư thế sau cùng, không phải lý do để bỏ hợp đồng di chuyển.

### 4.3. Tích lũy pha theo quãng đường

Thay vì luôn tích lũy thời gian rồi nhân tốc độ, ví dụ tích lũy độ dài đường đi:

\[
D_k=D_{k-1}+\left|\Delta x_k\right|,
\qquad
p_k=\frac{D_k\bmod L}{L}.
\]

Trong mã, \(D\) và \(L\) đo bằng milimét nguyên. Một chu kỳ là 1.000 mm; marker chân phải ở 500 mm, chân trái ở đầu chu kỳ kế tiếp. Đi lùi vẫn làm tăng độ dài đường đi vì dùng trị tuyệt đối. Khi dựng nhân vật thật, cần chọn clip/chiều di chuyển phù hợp; ví dụ chỉ minh họa bộ đếm nhịp, không vẽ chuyển động chân đi lùi.

Giữ hai dạng pha:

- **Pha không cuộn:** 1.750 mm cho biết đã qua một chu kỳ và thêm 750 mm.
- **Pha hiển thị:** 0,75 dùng lấy mẫu clip lặp.

Chỉ giữ 0,75 thì không biết một lần cập nhật vừa đi từ 0,8 sang 0,75 qua bao nhiêu vòng. Thông tin số vòng rất quan trọng với marker.

Khi đứng yên, ví dụ giữ pha nhưng chọn clip idle. Khi đi lại, nhịp tiếp tục từ pha cũ. Một sản phẩm có thể blend vào bước khởi động hoặc đặt lại pha; nếu đặt lại thì phải tăng thế hệ của track và nêu cách xử lý marker tại đầu clip.

## 5. Phát marker theo khoảng đã đi qua

### 5.1. Đừng so sánh bằng với một thời điểm

Cách nghĩ “khi thời gian bằng 0,3 giây thì phát tiếng” rất mong manh. Những mẫu 0,28 và 0,33 đã vượt 0,3 mà không hề bằng nó.

Quy tắc của bài dùng khoảng nửa mở:

\[
t_{\text{trước}}<t_{\text{marker}}\leq t_{\text{mới}}.
\]

Đầu trái mở ngăn một marker ở đúng thời điểm bắt đầu bị phát lại. Đầu phải đóng bảo đảm marker vừa chạm đến được phát ngay. Chia một khoảng liên tục thành nhiều khoảng nhỏ vẫn cho cùng danh sách sự kiện nếu giữ đúng quy tắc và thứ tự.

Với marker lặp tại offset \(m\), chu kỳ \(P\), các lần xuất hiện là:

\[
t=m+nP.
\]

Số vòng đầu và cuối cần xét:

\[
n_{\min}=\left\lfloor
\frac{t_{\text{trước}}-m}{P}
\right\rfloor+1,
\qquad
n_{\max}=\left\lfloor
\frac{t_{\text{mới}}-m}{P}
\right\rfloor.
\]

Nếu \(n_{\max}<n_{\min}\), không có lần vượt. Công thức dùng được cho thời gian tick nguyên hoặc pha quãng đường nguyên; đơn vị phải đồng nhất giữa khoảng, chu kỳ và marker.

### 5.2. Quy tắc tại đầu clip

Trong track bước chân, marker trái ở offset 0. Khởi tạo pha tại 0 **không** phát marker đó, bởi khoảng \((0,0]\) rỗng. Lần đầu đến 1.000 mm mới phát marker trái của vòng 1.

Nếu bạn muốn có âm đặt chân ngay khi vào trạng thái, hãy tạo cue nhập trạng thái riêng hoặc xác định rõ khoảng khởi tạo. Không lén dùng số âm rất nhỏ làm con trỏ trước đó rồi hy vọng mọi clip xử lý giống nhau.

### 5.3. Nhiều marker trong một lần cập nhật

Từ pha 450 đến 1.200 mm, bộ quét phải trả:

1. Chân phải vòng 0 ở 500.
2. Chân trái vòng 1 ở 1.000.

Từ 0 đến 2.500 có năm lần tiếp xúc, không chỉ “có wrap thì phát một lần”. Mã sắp theo vị trí vượt; nếu hai marker cùng vị trí, dùng mã marker để phân thứ tự ổn định. Trong dự án lớn, có thể dùng thêm độ ưu tiên tác giả định nghĩa, nhưng phải cố định quy tắc.

### 5.4. Đặt ngân sách và xử lý gián đoạn

Không cho một thời gian hỏng hoặc seek rất xa tạo hàng triệu cue trong một frame. Bộ quét ví dụ có ngân sách 64 sự kiện/lần gọi và **báo lỗi trước khi phát danh sách** nếu vượt.

Đó không phải chính sách cuối cùng của mọi hệ thống:

- Khi mô phỏng đang chạy bình thường, cần chia bước hoặc sửa đầu vào sai.
- Khi xem lại video hoặc seek trình biên tập, thường lấy mẫu tư thế mà không phát bù mọi tiếng bước chân cũ.
- Với âm thanh trang trí sau một khoảng ẩn rất lâu, có thể bỏ cue quá hạn theo một ngưỡng đã định.
- Với kết quả gameplay bắt buộc, không được im lặng cắt bớt chỉ vì hết ngân sách hiệu ứng.

Ví dụ bridge đòi nhận mọi snapshot mô phỏng theo thứ tự liên tiếp. Không dựng một frame không sao; bỏ mất một snapshot rồi tiếp tục như không có gì là vi phạm hợp đồng và bị từ chối.

## 6. Hành động gameplay: bắt đầu, cam kết, kết thúc, hủy

### 6.1. Tưới cây không phải một boolean “đang phát clip”

Một lần thực hiện có các dữ liệu tối thiểu:

| Trường | Ý nghĩa |
| --- | --- |
| Mã lần thực hiện | Phân biệt lần tưới này với lần trước, dù dùng cùng clip |
| Tick bắt đầu | Mốc gốc của hành động |
| Tick cam kết | Thời điểm mô phỏng kiểm tra và áp dụng kết quả |
| Tick kết thúc | Thời điểm slot hành động được giải phóng |
| Cờ đã xử lý cam kết | Ngăn thực hiện lại trong các tick còn lại |
| Đích và điều kiện | Trong trò chơi thật: cây, phạm vi, lượng nước, quyền tương tác |

Trong mã, điều kiện được rút thành boolean “plantReady” để thử nhánh chấp nhận/từ chối. Nó không phải bộ tương tác hoàn chỉnh. Sản phẩm thật phải giữ danh tính mục tiêu và kiểm tra lại những điều luật cần thiết tại thời điểm cam kết.

“Water” trong đầu vào là **lệnh yêu cầu một lần**, không phải trạng thái nút đang bị giữ. Nếu muốn chỉ tưới một lần mỗi lần nhấn, chuyển cạnh nhấn thành lệnh trước khi vào mô phỏng. Nếu gửi true liên tục, sau khi hành động kết thúc hệ thống có thể nhận một hành động mới; đó là auto-repeat do đầu vào, không phải marker bị nhân đôi.

### 6.2. Hủy trước và sau ranh giới cam kết

Giả sử bắt đầu tick 40, cam kết tick 43, kết thúc tick 48:

- Hủy tick 42: chưa có kết quả tưới.
- Hủy tick 43: theo thứ tự của bài, hủy thắng nên chưa tưới.
- Hủy tick 44: nước đã được áp dụng từ tick 43; hủy chỉ dừng phần còn lại của hành động.
- Cây không hợp lệ tick 43: hành động báo từ chối, không tăng số lần tưới.
- Nhân vật bị teleport: ví dụ hủy hành động đang chạy, không tự bù phần cam kết.

Không dùng tua ngược clip để “hoàn tác” một thay đổi tài nguyên đã xảy ra. Hoàn tác gameplay, nếu có, phải là luật riêng có dữ liệu và kiểm tra riêng.

### 6.3. Marker và kết quả cùng thời điểm vẫn khác vai trò

Ví dụ có marker “can_tip” ở tuổi hành động 3 tick. Nó có thể dùng để phát tiếng cơ cấu của bình hoặc đồng bộ tư thế tay.

Cũng ở tuổi 3 tick, mô phỏng thử tưới. Nếu thành công, kết quả “plant_watered” sinh cue “water_fx”. Nếu thất bại, marker nghiêng bình vẫn có thể tồn tại nhưng không có hạt nước thành công.

Chọn như vậy giúp phân biệt hai lỗi khi gỡ:

- Có nghiêng bình nhưng không có nước: kiểm tra kết quả gameplay và nhánh từ chối.
- Có kết quả thành công nhưng hình không nghiêng đúng: kiểm tra dữ liệu clip, adapter, mask và thời điểm lấy mẫu.

Một tín hiệu thành công sai có thể gây hiểu nhầm cho người chơi. Khi kết quả bị từ chối, UI hoặc động tác phản hồi cũng cần diễn đạt rõ; ví dụ số học không triển khai giao diện đó.

## 7. Root motion và đồng bộ quyền di chuyển

Có hai cấu hình phổ biến, và có thể chuyển quyền có kiểm soát giữa chúng.

### 7.1. Mô phỏng dẫn, hoạt ảnh theo

- Gameplay hoặc motor tính quãng đi mong muốn.
- Bộ giải di chuyển xử lý chặn, mặt đất và va chạm.
- Vị trí được chấp nhận trở thành snapshot.
- Hoạt ảnh dùng vận tốc hoặc quãng đường đó để chọn clip và pha.
- Root chuyển động trong clip được loại bỏ hoặc không được phép ghi thêm vào gốc gameplay.

Đây là cấu hình của nguyên mẫu. Nó phù hợp để kiểm tra rằng giữ input vào hàng rào không sinh thêm quãng đường bước chân.

### 7.2. Hoạt ảnh đề xuất độ dời, mô phỏng chấp nhận

Với root motion, hoạt ảnh có thể cung cấp độ dời mong muốn. Tuy vậy, luồng an toàn về trách nhiệm vẫn cần rõ:

1. Lấy delta root trong không gian đã biết.
2. Chuyển nó đúng một lần sang không gian thế giới hoặc không gian bộ giải yêu cầu.
3. Gửi delta đến bộ giải di chuyển.
4. Đọc delta thực sự được chấp nhận.
5. Cập nhật chủ sở hữu vị trí đúng một lần.
6. Dùng kết quả để điều chỉnh trình bày hoặc xử lý phần chuyển động chưa thực hiện.

Không bỏ qua va chạm bằng cách cộng delta trực tiếp vào một đối tượng vốn còn bị Rigidbody hoặc controller khác di chuyển. Cũng không giả định delta root đã là world-space chỉ vì số nhìn có vẻ nhỏ.

Unity cung cấp callback để xử lý chuyển động hoạt ảnh qua OnAnimatorMove; thứ tự callback và dữ liệu cụ thể cần theo phiên bản dự án. [Unity: OnAnimatorMove](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/monobehaviour/onanimatormove).

Godot có API lấy delta root motion và tài liệu minh họa đưa nó sang bộ di chuyển nhân vật. Đó là cơ chế lấy dữ liệu, không tự thay bạn quyết định ai có quyền ghi. [Godot 4.4: Root motion trong AnimationTree](https://docs.godotengine.org/en/4.4/tutorials/animation/animation_tree.html#root-motion).

### 7.3. Chuyển quyền phải có ranh giới

Một đoạn cắt cảnh có thể tạm giao chuyển động cho một timeline. Khi trả lại gameplay, cần chốt:

- vị trí và hướng mới của thân mô phỏng;
- vận tốc còn lại có giữ hay không;
- con trỏ bước chân và thế hệ sự kiện;
- hành động cũ bị hủy hay được tiếp tục;
- camera và nội suy có snap hay blend;
- đối tượng nào chịu trách nhiệm xử lý va chạm trong đoạn chuyển.

Tắt một script rồi bật script khác không tự hoàn thành các bước ấy. Một lỗi thường gặp là mesh đã đến ghế nhưng capsule gameplay vẫn ở cửa; đến frame tiếp theo, nhân vật bật ngược về vị trí cũ.

## 8. Dựng pipeline có thể quan sát

Sơ đồ dưới thể hiện thiết kế của nguyên mẫu, không phải sơ đồ thứ tự cập nhật nội bộ của một engine:

```mermaid
flowchart TD
    A["Lệnh đã gắn tick"] --> B["Kiểm tra đầu vào"]
    B --> C["Di chuyển và xử lý chặn"]
    C --> D["Hủy hoặc bắt đầu hành động"]
    D --> E["Cam kết gameplay đến hạn"]
    E --> F["Snapshot cùng kết quả có thẩm quyền"]
    F --> G["Bridge: pha và marker"]
    F --> H["Nội suy vị trí để dựng"]
    G --> I["Tham số clip và cue trang trí"]
    I --> J["Cửa sổ chống cue trùng"]
    J --> K["Âm thanh và hiệu ứng"]
    G --> L["Lấy mẫu tư thế"]
    H --> M["Khung hình"]
    L --> M
```

Có ba điểm quan trọng:

- Renderer không có mũi tên ghi trở lại kết quả tưới.
- Bỏ một khung hình dựng không có nghĩa là bỏ một tick mô phỏng.
- Cue trang trí đi qua cửa sổ chống trùng, còn cam kết gameplay đã xảy ra trước đó.

Để gỡ lỗi, ghi tối thiểu actor, tick, mã hành động, pha trước/sau, mã marker, thế hệ track, kết quả cam kết và danh tính cue. Một dòng “animation event fired” không đủ xác định đó là lần phát hợp lệ mới hay lần phát lại của một cue cũ.

Mã cue trong ví dụ có các phần: phiên chạy, nhân vật, track, thế hệ và số vòng hoặc mã lần hành động. Hai nhân vật cùng đặt chân phải ở vòng 0 không được dùng chung ID toàn cục. Đổi scene hoặc tái sinh cũng không nên vô tình tái sử dụng namespace mà bộ âm thanh vẫn đang nhớ.

## 9. Ví dụ hoàn chỉnh: người làm vườn, hàng rào và bình tưới

### 9.1. Dữ kiện và kết quả cần quan sát

Nguyên mẫu có các thông số:

| Tham số | Giá trị |
| --- | --- |
| Tần số mô phỏng | 20 tick/giây |
| Đơn vị vị trí | Milimét nguyên, trục x |
| Vị trí ban đầu | 0 mm |
| Biên thế giới | 0 đến 3.000 mm |
| Lệnh đi trong ca chính | +100 mm/tick |
| Mép chặn của ca chính | 1.200 mm |
| Chu kỳ bước | 1.000 mm |
| Marker chân | Phải ở 500; trái ở 0 của mỗi vòng |
| Yêu cầu tưới | Một lần tại tick 2 |
| Cam kết | Sau 3 tick, tức tick 5 |
| Kết thúc | Sau 8 tick, tức tick 10 |
| Tổng số tick | 20 |

Đầu vào của ví dụ là cùng danh sách 20 lệnh, chỉ thay cách gom các tick vào frame trình bày. Đầu ra cần giữ giống nhau: vị trí cuối 1.200 mm, một lần tưới, hai cue bước chân, một cue nghiêng bình và một cue hạt nước.

Các quyết định được chọn có lý do:

1. **Đo quãng đi sau chặn:** đến hàng rào thì pha chân dừng, dù yêu cầu đi vẫn giữ nguyên.
2. **Lập lịch cam kết bằng tick:** đổi số lần dựng hình không đổi kết quả tương tác.
3. **Tách can_tip khỏi water_fx:** tư thế nghiêng không tự chứng minh tưới thành công.
4. **Gửi mọi snapshot vào bridge:** gom nhiều tick trong một frame không làm mất các marker giữa chúng.
5. **Teleport là gián đoạn:** không phát hàng loạt bước chân cho quãng dịch chuyển tức thời.
6. **Chống trùng có phạm vi hữu hạn:** cue bị đẩy khỏi cửa sổ có thể được chấp nhận lại; không quảng cáo bảo đảm giao dịch.

### 9.2. Mã chạy độc lập

Lưu khối sau vào một tệp JavaScript trong dự án thực hành của bạn và chạy bằng Node.js. Chương trình tự chứa bộ kiểm tra; không cần asset, thư viện ngoài hay kết nối mạng. Đây là mô phỏng logic và bộ đếm sự kiện, chưa phải hình ảnh nhân vật được dựng.


```javascript
"use strict";

// Chay bang Node.js; khong can package, engine hay tep du lieu.
let checks = 0;
function ok(condition, message = "assertion failed") {
  checks++;
  if (!condition) throw new Error(message);
}
function eq(a, b, message = "values differ") {
  ok(JSON.stringify(a) === JSON.stringify(b), message);
}
function fails(fn) {
  let threw = false;
  try { fn(); } catch { threw = true; }
  ok(threw, "expected rejection");
}
function uint(n, name) {
  if (!Number.isSafeInteger(n) || n < 0) throw new Error(name);
  return n;
}
function intRange(n, lo, hi, name) {
  if (!Number.isSafeInteger(n) || n < lo || n > hi) {
    throw new Error(name);
  }
  return n;
}
function flag(v, name) {
  if (typeof v !== "boolean") throw new Error(name);
  return v;
}

// Marker o cac moc offset + cycle * period, lay khoang (from, to].
function markersBetween(from, to, period, markers, limit = 64) {
  uint(from, "from"); uint(to, "to"); uint(period, "period");
  uint(limit, "limit");
  if (period === 0 || to < from || !Array.isArray(markers)) {
    throw new Error("invalid interval");
  }
  const names = new Set();
  const ranges = [];
  let count = 0;
  for (const m of markers) {
    if (!m || !/^[a-z][a-z0-9_-]*$/.test(m.id) ||
        names.has(m.id)) throw new Error("marker id");
    names.add(m.id);
    intRange(m.at, 0, period - 1, "marker offset");
    const first = Math.floor((from - m.at) / period) + 1;
    const last = Math.floor((to - m.at) / period);
    const n = Math.max(0, last - first + 1);
    count += n;
    if (count > limit) throw new Error("event budget exceeded");
    ranges.push({ m, first, last });
  }
  const events = [];
  for (const { m, first, last } of ranges) {
    for (let cycle = first; cycle <= last; cycle++) {
      events.push({ id: m.id, cycle, at: cycle * period + m.at });
    }
  }
  events.sort((a, b) => a.at - b.at ||
    (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  return events;
}

const FEET = [{ id: "left", at: 0 }, { id: "right", at: 500 }];
const HZ = 20;
const STRIDE_MM = 1000;

class GardenSim {
  constructor() {
    this.tick = 0;
    this.xMM = 0;
    this.watered = 0;
    this.serial = 0;
    this.action = null;
  }
  step(input = {}) {
    // Kiem tra dau vao truoc moi thay doi trang thai.
    const moveMM = intRange(input.moveMM ?? 0, -250, 250, "moveMM");
    const wallMM = intRange(input.wallMM ?? 3000, 0, 3000, "wallMM");
    const water = flag(input.water ?? false, "water");
    const cancel = flag(input.cancel ?? false, "cancel");
    const plantReady = flag(input.plantReady ?? true, "plantReady");
    const teleport = input.teleportMM !== undefined;
    const target = teleport
      ? intRange(input.teleportMM, 0, wallMM, "teleportMM")
      : null;
    if (!teleport && this.xMM > wallMM) {
      throw new Error("wall moved past actor: use an explicit teleport");
    }
    uint(this.tick + 1, "tick overflow");
    if (water && !cancel && !teleport && !this.action) {
      uint(this.serial + 1, "action id overflow");
      uint(this.tick + 9, "action end overflow");
    }

    const previousX = this.xMM;
    this.tick++;
    const authoritative = [];

    // Doi canh/teleport huy action cu, khong di bo qua doan dich chuyen.
    if (teleport) {
      this.xMM = target;
      this.action = null;
    } else {
      this.xMM = Math.max(0, Math.min(wallMM, this.xMM + moveMM));
      // Cancel duoc xu ly truoc commit va thang water trong cung tick.
      if (cancel) this.action = null;
      if (water && !cancel && !this.action) {
        this.action = {
          id: ++this.serial,
          startTick: this.tick,
          commitTick: this.tick + 3,
          endTick: this.tick + 8,
          committed: false
        };
      }
      const a = this.action;
      if (a && !a.committed && this.tick >= a.commitTick) {
        a.committed = true;
        if (plantReady) this.watered++;
        authoritative.push({
          id: "water-" + a.id,
          kind: plantReady ? "plant_watered" : "water_rejected",
          tick: this.tick
        });
      }
      if (a && this.tick >= a.endTick) this.action = null;
    }

    return {
      tick: this.tick,
      xMM: this.xMM,
      dxMM: teleport ? 0 : this.xMM - previousX,
      teleported: teleport,
      action: this.action ? { ...this.action } : null,
      authoritative
    };
  }
}

class AnimationBridge {
  constructor(session = "s1", actor = "gardener") {
    for (const name of [session, actor]) {
      if (!/^[a-z0-9_-]+$/.test(name)) throw new Error("namespace");
    }
    this.prefix = session + "/" + actor;
    this.lastTick = 0;
    this.lastX = 0;
    this.phaseMM = 0;       // Khong wrap khi dem marker.
    this.walkEpoch = 0;
    this.lastActionId = null;
    this.lastActionElapsed = -1;
  }
  update(s) {
    // Bridge nhan moi snapshot tick theo thu tu, khong phai moi render frame.
    if (s.tick !== this.lastTick + 1) throw new Error("snapshot gap/order");
    intRange(s.xMM, 0, 3000, "snapshot x");
    intRange(s.dxMM, -250, 250, "snapshot dx");
    flag(s.teleported, "snapshot discontinuity");
    if (!Array.isArray(s.authoritative)) throw new Error("event list");
    if (s.teleported) {
      if (s.dxMM !== 0) throw new Error("teleport must not walk");
    } else if (s.dxMM !== s.xMM - this.lastX) {
      throw new Error("inconsistent displacement");
    }
    const nextPhase = s.teleported ? 0 : this.phaseMM + Math.abs(s.dxMM);
    uint(nextPhase, "phase overflow");
    const hits = s.teleported ? [] :
      markersBetween(this.phaseMM, nextPhase, STRIDE_MM, FEET);

    let actionElapsed = -1;
    if (s.action) {
      uint(s.action.id, "action id");
      uint(s.action.startTick, "action start");
      actionElapsed = s.tick - s.action.startTick;
      intRange(actionElapsed, 0, 7, "action age");
    }

    // Tat ca kiem tra hop dong o tren; bat dau cap nhat bridge.
    if (s.teleported) this.walkEpoch++;
    this.phaseMM = nextPhase;
    const events = hits.map(h => ({
      id: this.prefix + "/walk/" + this.walkEpoch + "/" +
          h.cycle + "/" + h.id,
      kind: "footstep",
      foot: h.id,
      tick: s.tick
    }));

    if (s.action) {
      const previousElapsed = this.lastActionId === s.action.id
        ? this.lastActionElapsed : -1;
      if (previousElapsed < 3 && actionElapsed >= 3) {
        events.push({
          id: this.prefix + "/action/" + s.action.id + "/can_tip",
          kind: "can_tip",
          tick: s.tick
        });
      }
      this.lastActionId = s.action.id;
      this.lastActionElapsed = actionElapsed;
    } else {
      this.lastActionId = null;
      this.lastActionElapsed = -1;
    }

    // Nuoc hien ra tu ket qua gameplay, khong tu marker can_tip.
    for (const e of s.authoritative) {
      if (e.kind === "plant_watered") {
        events.push({
          id: this.prefix + "/result/" + e.id + "/water_fx",
          kind: "water_fx",
          tick: s.tick
        });
      }
    }
    this.lastTick = s.tick;
    this.lastX = s.xMM;
    return {
      tick: s.tick,
      baseClip: s.dxMM === 0 ? "idle" : "walk",
      speedMMPerSecond: Math.abs(s.dxMM) * HZ,
      normalizedPhase: (this.phaseMM % STRIDE_MM) / STRIDE_MM,
      upperClip: s.action ? "water" : null,
      upperTimeTicks: actionElapsed,
      events
    };
  }
}

// Cua so chong trung cho cue trang tri, KHONG la giao dich exactly-once.
class CueWindow {
  constructor(capacity = 128) {
    intRange(capacity, 1, 10000, "capacity");
    this.capacity = capacity;
    this.seen = new Map();
  }
  accept(event) {
    if (!event || typeof event.id !== "string" || event.id.length === 0) {
      throw new Error("cue id");
    }
    if (this.seen.has(event.id)) return false;
    this.seen.set(event.id, true);
    if (this.seen.size > this.capacity) {
      this.seen.delete(this.seen.keys().next().value);
    }
    return true;
  }
}

function renderX(previous, current, alpha) {
  if (!Number.isFinite(alpha) || alpha < 0 || alpha > 1) {
    throw new Error("alpha");
  }
  return current.teleported ? current.xMM :
    previous.xMM + (current.xMM - previous.xMM) * alpha;
}

function run(groups, commands) {
  const sim = new GardenSim();
  const bridge = new AnimationBridge();
  const events = [];
  let cursor = 0;
  let current = { tick: 0, xMM: 0, teleported: false };
  let previous = current;
  for (const count of groups) {
    uint(count, "group size");
    if (cursor + count > commands.length) throw new Error("too many ticks");
    for (let n = 0; n < count; n++) {
      previous = current;
      current = sim.step(commands[cursor++]);
      events.push(...bridge.update(current).events);
    }
    const before = JSON.stringify(sim);
    const eventCount = events.length;
    for (const alpha of [0, 0.25, 0.5, 1]) {
      const x = renderX(previous, current, alpha);
      ok(Number.isFinite(x), "finite rendered position");
    }
    eq(JSON.stringify(sim), before, "render mutated simulation");
    eq(events.length, eventCount, "render produced cues");
  }
  eq(cursor, commands.length, "missing ticks");
  return { sim, bridge, events };
}

// --- Kiem thu ---
eq(markersBetween(450, 1200, 1000, FEET), [
  { id: "right", cycle: 0, at: 500 },
  { id: "left", cycle: 1, at: 1000 }
]);
eq(markersBetween(0, 0, 1000, FEET), []);
eq(markersBetween(0, 500, 1000, FEET).map(e => e.id), ["right"]);
eq(markersBetween(500, 1000, 1000, FEET).map(e => e.id), ["left"]);
eq(markersBetween(0, 2500, 1000, FEET).length, 5);
fails(() => markersBetween(10, 9, 1000, FEET));
fails(() => markersBetween(0, 10, 0, FEET));
fails(() => markersBetween(0, 10, 1000,
  [{ id: "same", at: 1 }, { id: "same", at: 2 }]));
fails(() => markersBetween(0, 1000000000, 1000, FEET));
fails(() => markersBetween(0, NaN, 1000, FEET));
for (let from = 0; from < 6000; from += 137) {
  const middle = from + 213, to = from + 937;
  eq(markersBetween(from, to, 1000, FEET),
    [...markersBetween(from, middle, 1000, FEET),
     ...markersBetween(middle, to, 1000, FEET)]);
  eq(markersBetween(from, from, 1000, FEET), []);
}

const commands = Array.from({ length: 20 }, (_, i) => ({
  moveMM: 100, wallMM: 1200, water: i === 1
}));
const everyTick = run(Array(20).fill(1), commands);
const oneFrame = run([20], commands);
const irregular = run([0, 3, 0, 2, 5, 10], commands);
for (const result of [oneFrame, irregular]) {
  eq(result.sim, everyTick.sim, "frame grouping changed gameplay");
  eq(result.events, everyTick.events, "frame grouping changed cues");
}
eq(everyTick.sim.xMM, 1200);
eq(everyTick.sim.watered, 1);
eq(everyTick.events.filter(e => e.kind === "footstep").length, 2);
eq(everyTick.events.filter(e => e.kind === "can_tip").length, 1);
eq(everyTick.events.filter(e => e.kind === "water_fx").length, 1);

for (const cancelTick of [2, 4, 5]) {
  const sim = new GardenSim();
  for (let tick = 1; tick <= 10; tick++) {
    sim.step({ water: tick === 1, cancel: tick === cancelTick });
  }
  eq(sim.watered, cancelTick <= 4 ? 0 : 1, "cancel/commit order");
}
const rejected = run([5], Array.from({ length: 5 }, (_, i) => ({
  water: i === 0, plantReady: i !== 3
})));
eq(rejected.sim.watered, 0);
eq(rejected.events.filter(e => e.kind === "can_tip").length, 1);
eq(rejected.events.filter(e => e.kind === "water_fx").length, 0);

const blocked = run([10], Array.from({ length: 10 }, () => ({
  moveMM: 100, wallMM: 0
})));
eq(blocked.bridge.phaseMM, 0);
eq(blocked.events.length, 0);

const teleportSim = new GardenSim();
const teleportBridge = new AnimationBridge();
const teleportEvents = [];
const teleportInputs = [
  { moveMM: 250 }, { moveMM: 250 },
  { teleportMM: 2000, water: true },
  { moveMM: 250 }, { moveMM: 250 }
];
for (const input of teleportInputs) {
  teleportEvents.push(...teleportBridge.update(teleportSim.step(input)).events);
}
eq(teleportEvents.map(e => e.kind), ["footstep", "footstep"]);
ok(teleportEvents[0].id !== teleportEvents[1].id, "epoch collision");
eq(teleportSim.watered, 0);
eq(teleportSim.action, null);

const invalidSim = new GardenSim();
fails(() => invalidSim.step({ moveMM: 251 }));
fails(() => invalidSim.step({ water: "yes" }));
eq(invalidSim.tick, 0, "invalid input changed clock");
invalidSim.step({ moveMM: 100 });
fails(() => invalidSim.step({ wallMM: 50 }));
eq(invalidSim.tick, 1, "moving wall changed state before rejection");
const gapBridge = new AnimationBridge();
fails(() => gapBridge.update({
  tick: 2, xMM: 0, dxMM: 0, teleported: false,
  action: null, authoritative: []
}));
eq(gapBridge.lastTick, 0);
fails(() => renderX({ xMM: 0 }, { xMM: 1 }, NaN));

const window2 = new CueWindow(2);
ok(window2.accept({ id: "a" }));
ok(window2.accept({ id: "b" }));
ok(!window2.accept({ id: "a" }));
ok(window2.accept({ id: "c" }));
ok(window2.accept({ id: "a" }), "evicted id may be accepted again");
eq(window2.seen.size, 2);

// Doan chay dai: bridge khong the tu them nuoc hoac di chuyen.
const longSim = new GardenSim();
const longBridge = new AnimationBridge();
for (let i = 0; i < 1000; i++) {
  const input = { moveMM: i % 2 === 0 ? 100 : -100 };
  const s = longSim.step(input);
  const before = JSON.stringify(longSim);
  const view = longBridge.update(s);
  eq(JSON.stringify(longSim), before, "bridge mutated authoritative state");
  eq(view.speedMMPerSecond, 2000);
  ok(view.normalizedPhase >= 0 && view.normalizedPhase < 1);
}
eq(longSim.watered, 0);

console.log(JSON.stringify({
  checks,
  scenario: {
    tick: everyTick.sim.tick,
    xMM: everyTick.sim.xMM,
    watered: everyTick.sim.watered,
    footsteps: everyTick.events.filter(e => e.kind === "footstep").length,
    canTip: everyTick.events.filter(e => e.kind === "can_tip").length,
    waterFX: everyTick.events.filter(e => e.kind === "water_fx").length
  }
}, null, 2));

```

### 9.3. Kết quả mẫu và cách đối chiếu

Kết quả khi chạy nguyên vẹn chương trình:

```json
{
  "checks": 3313,
  "scenario": {
    "tick": 20,
    "xMM": 1200,
    "watered": 1,
    "footsteps": 2,
    "canTip": 1,
    "waterFX": 1
  }
}
```

Một vài mốc của ca chính giúp giải thích những con số ấy:

| Tick | Vị trí | Trạng thái đáng chú ý |
| --- | --- | --- |
| 1 | 100 mm | Chưa có hành động tưới |
| 2 | 200 mm | Bắt đầu action; tuổi bằng 0 |
| 5 | 500 mm | Chân phải qua marker; can_tip; cam kết tưới thành công; water_fx |
| 10 | 1.000 mm | Chân trái qua marker vòng 1; action đã kết thúc |
| 12 | 1.200 mm | Chạm giới hạn |
| 13 đến 20 | 1.200 mm | Độ dời thực bằng 0, không có thêm bước chân |

“3.313 checks” là số kiểm tra logic của mã, không phải số phép đo hình ảnh. Chương trình không kiểm tra được bàn chân có thật sự đặt đúng pixel, bộ xương có bị kéo, âm thanh có độ trễ hay mask thân trên có đúng không.

Các nhóm [20], hai mươi nhóm [1] và [0, 3, 0, 2, 5, 10] đều chạy cùng 20 tick. Nhóm bằng 0 chỉ biểu thị một lần dựng lại mà không có tick mới. Nhóm 20 biểu thị xử lý bù 20 tick trước một lần trình bày; không phải khuyến nghị cho phép backlog dài không giới hạn trong sản phẩm.

## 10. Đọc mã theo hợp đồng, không chỉ theo từng hàm

### 10.1. GardenSim là nơi duy nhất tăng số lần tưới

Hàm step kiểm tra đầu vào trước khi tăng đồng hồ. Đầu vào kiểu chuỗi “yes” ở trường boolean hoặc độ dời vượt giới hạn bị từ chối mà không lỡ tăng tick.

Trong ca đơn giản, hành động được xử lý một lần mỗi tick, do đó ranh giới cam kết không bị bỏ qua. Cờ committed bảo đảm các tick còn lại của cùng action không tiếp tục tăng số lần tưới.

Bộ chặn là phép clamp trên một trục, không phải bộ giải vật lý tổng quát. Biên chặn mới không được đột ngột đi xuyên qua vị trí hiện tại mà không có nhánh gián đoạn rõ ràng. Mã báo lỗi cho trường hợp đó; nếu trò chơi có tường động, bạn cần hệ thống depenetration và cách đo quãng di chuyển tương ứng, không cố nới giới hạn dx để che lỗi.

### 10.2. AnimationBridge là bộ chuyển đổi có trạng thái

Bridge cần nhớ tick cuối, vị trí cuối, pha không cuộn, thế hệ đi bộ và tuổi action trước. Vì vậy nó không phải một hàm lấy mẫu tư thế thuần túy.

Hợp đồng của nó là:

- Bắt đầu cùng simulation mới ở tick 0, vị trí 0.
- Nhận tick 1, 2, 3… đúng thứ tự, mỗi tick đúng một lần.
- Nhận displacement đã được mô phỏng xác nhận.
- Không đọc input bàn phím để tự đoán bước chân.
- Không sửa đối tượng mô phỏng.

Gửi lại cùng snapshot bị từ chối ở kiểm tra thứ tự. Đây là cách phát hiện lỗi tích hợp sớm. Nó không thay cho cửa sổ chống trùng ở tầng gửi cue: một cue có thể bị truyền lại sau khi bridge đã tạo hợp lệ, chẳng hạn adapter bị gọi hai lần.

Khi mất snapshot, cần khôi phục dữ liệu hoặc dùng một thủ tục rebase riêng. Không sửa lastTick cho hết báo lỗi rồi giả định mọi marker giữa khoảng đều đã được xử lý.

### 10.3. Pha và slot hoạt ảnh chỉ là đầu ra điều khiển

Kết quả bridge có baseClip, normalizedPhase, upperClip và upperTimeTicks:

- baseClip chọn idle/walk theo độ dời thực.
- normalizedPhase cho phép lấy mẫu clip chân tại vị trí trong chu kỳ.
- upperClip biểu thị lớp tưới độc lập với lớp chân.
- upperTimeTicks là tuổi hành động, không phải số frame của asset.

Một adapter có thể đổi tuổi tick sang giây bằng cách chia 20, rồi ánh xạ sang thời gian clip đã chọn. Nếu clip tưới dài khác định nghĩa hành động 8 tick, phải quyết định retime, giữ một đoạn chờ hay thay định nghĩa. Không dùng cùng một số nguyên làm cả chỉ số frame nhập khẩu lẫn tuổi mô phỏng.

Ví dụ chưa tính mask xương, crossfade hay tư thế chuyển tiếp đẹp mắt. Tại tick kết thúc, slot upperClip trở về null. Một sản phẩm nên blend ra theo chính sách đã định, nhưng blend ra không được làm lần tưới đã cam kết bị hủy ngược.

### 10.4. CueWindow không phải “exactly once”

Cửa sổ nhớ tối đa số ID đã công bố và không làm mới tuổi một ID khi nhận bản trùng. Khi đầy, nó bỏ ID được chèn sớm nhất. Vì vậy một ID rất cũ có thể được chấp nhận lại.

Thêm nữa, việc “đã chấp nhận ID” và việc thiết bị âm thanh thật sự phát tiếng không phải một giao dịch nguyên tử:

- Ghi ID trước, sau đó phát âm thanh lỗi: có thể mất cue.
- Phát âm thanh trước, sau đó ghi ID lỗi: có thể phát lại khi retry.
- Xóa lịch sử khi đổi scene: một cue cũ quay lại có thể được coi là mới.

Với âm thanh trang trí, ta có thể chấp nhận một chính sách hữu hạn, thêm tuổi tối đa và thống kê cue bị bỏ. Với tiền, kho đồ, kết quả nhiệm vụ hoặc trạng thái lưu bền, phải dùng cơ chế giao dịch và nhận diện thao tác phù hợp của hệ thống gameplay. Không tái sử dụng lớp này rồi gọi đó là bảo đảm không nhân đôi kết quả.

## 11. Đưa vào engine mà không phá thứ tự

### 11.1. Xác định điểm móc bằng tài liệu của đúng phiên bản

Không suy từ tên hàm rằng callback đã chạy trước hay sau vật lý. Chọn điểm cập nhật phù hợp, rồi ghi rõ adapter đọc snapshot nào.

Unity phân biệt cập nhật theo frame và cập nhật cố định; mối quan hệ giữa thời gian gameplay, thời gian thực và độ biến thiên cũng cần được xét khi thiết kế vòng lặp. Bài dùng lịch tick riêng để làm rõ hợp đồng, không khẳng định đó là thứ tự mặc định của mọi Animator. [Unity: Manage time and frame rate](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-time-and-frame-rate).

Godot 4.4 cung cấp lựa chọn xử lý AnimationMixer theo physics, process hoặc thủ công; chế độ gọi method còn có lựa chọn deferred/immediate. Chọn chế độ phù hợp không tự bảo đảm dữ liệu gameplay và clip đã cùng một tick. [Godot 4.4: AnimationMixer](https://docs.godotengine.org/en/4.4/classes/class_animationmixer.html).

### 11.2. Một hợp đồng adapter tối thiểu

Bằng lời, adapter cho cấu hình “mô phỏng dẫn” cần làm như sau:

1. Nhận lệnh từ input và gắn tick; phân biệt lệnh một lần với trạng thái giữ nút.
2. Chạy motor hoặc đọc kết quả bộ giải di chuyển theo thứ tự đã chọn.
3. Chốt displacement thực, trạng thái grounded và nguồn chuyển động.
4. Chạy luật hành động và xuất kết quả có mã ổn định.
5. Cập nhật bridge đúng một lần với snapshot đó.
6. Đưa tham số sang đồ thị hoạt ảnh; đọc kết quả root motion chỉ khi cấu hình cho phép.
7. Ở render, lấy mẫu tư thế và nội suy mà không gọi lại bước gameplay.
8. Gửi cue sang âm thanh/hiệu ứng với ID, tick nguồn, tuổi tối đa và chính sách chống trùng.

Nếu engine tự đánh giá clip theo thời gian, đừng đồng thời đặt pha thủ công rồi vẫn để clip tự tiến thêm cùng frame. Hoặc bạn để engine sở hữu clock clip và theo dõi đúng clock ấy, hoặc bạn điều khiển lấy mẫu; hai đường cần được phối hợp rõ.

### 11.3. Animation event và method track là bề mặt tích hợp

Unity AnimationEvent cho phép gắn lời gọi theo thời điểm trên clip. Dùng receiver mỏng để chuyển thành cue có ngữ cảnh; không giả định chỉ tên hàm là đủ phân biệt lần thực hiện. [Unity: AnimationEvent](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/animationevent).

Godot có Call Method Track cho lời gọi theo timeline; tài liệu cũng nêu giới hạn khi preview trong editor. Vì vậy “xem preview không nghe tiếng” chưa đủ kết luận receiver runtime bị hỏng. [Godot 4.4: Animation Track types](https://docs.godotengine.org/en/4.4/tutorials/animation/animation_track_types.html).

Khi nhận callback từ một clip đang crossfade:

- Đính kèm hoặc truy hồi mã actor, action và lần nhập trạng thái.
- Kiểm tra clip nào được quyền phát loại cue đó.
- Không dùng ngưỡng blend bất kỳ như một lời giải tổng quát cho mọi sự kiện.
- Nếu chuyển từ walk sang run cùng có marker chân, có thể dùng một pha chân chung và một nguồn phát cue duy nhất.
- Với cue cho từng lớp riêng, đặt tên track để tránh gộp hai âm khác nhau chỉ vì cùng thời điểm.

Việc khóa phiên bản engine, cách culling và chế độ update phải nằm trong biên bản kiểm tra tích hợp. Tài liệu API không phải bằng chứng rằng scene của bạn đã chạy đúng.

## 12. Pause, seek, replay và vòng đời đối tượng

### 12.1. Pause

Khi mô phỏng không tiến tick, không quét lại cùng một khoảng marker. UI vẫn có thể cập nhật bằng thời gian thực. Nếu một hoạt ảnh trang trí trong menu tiếp tục chạy, nó cần track và namespace độc lập; không để nó tăng tuổi hành động gameplay đang pause.

Trong ví dụ, frame nhóm 0 chỉ dựng lại snapshot, nên không có cue mới. Đây là kiểm tra nhỏ nhưng hữu ích cho trường hợp người chơi mở menu rồi đóng menu trong lúc nhân vật đang bước.

### 12.2. Seek và tải trạng thái

Đến một thời điểm khác không nhất thiết có nghĩa là “thực hiện lại mọi thứ từ thời điểm cũ đến đó”.

Bạn phải chọn giữa ít nhất hai thao tác:

- **Tiến lịch sử:** chạy đủ các bước và áp dụng kết quả theo đúng luật.
- **Lấy mẫu/rebase:** chấp nhận một trạng thái mới, đặt lại con trỏ marker, không phát bù cue lịch sử.

Bridge mẫu chỉ triển khai tiến liên tiếp và một nhánh teleport trong mô phỏng. Nó không có API tải checkpoint tùy ý ở tick 500. Một adapter khôi phục cần đặt tick/position gốc của bridge, pha và tuổi action theo checkpoint hoặc chính sách khởi tạo mới, đồng thời đổi namespace nếu lịch sử cue không còn tương thích.

Không đặt tick về 0 trong khi vẫn giữ các ID action đã bị bộ âm thanh nhớ, rồi thắc mắc vì sao mất cue. Cũng không giữ nguyên session ID qua các lần replay độc lập nếu muốn chúng phát âm thanh lại.

### 12.3. Replay có thể giữ sự thật nhưng bỏ hiệu ứng

Trong phát lại hoặc phục hồi, mô phỏng có thể xử lý lại nhiều tick. Có thể cần tái tạo kết quả trò chơi mà không phát lại mọi tiếng cũ. Đó là lựa chọn của tầng trình bày, không phải lý do để bỏ các cam kết gameplay.

Một hệ thống rollback còn cần phân biệt cue dự đoán với cue đã được xác nhận, cùng chính sách sửa hiệu ứng khi dự đoán sai. Ví dụ này không triển khai mạng hay rollback; tính độc lập với số lần render không đồng nghĩa đã giải quyết các bài toán ấy.

### 12.4. Đối tượng bị hủy hoặc tái sử dụng

Khi actor biến mất:

- Ngừng nhận snapshot mới cho bridge cũ.
- Hủy hoặc bỏ các cue chưa phát theo chính sách tuổi và quyền sở hữu.
- Không truy cập mục tiêu đã bị giải phóng từ callback muộn.
- Khi lấy actor từ pool, tăng thế hệ hoặc đổi mã instance.
- Không để một cue của phiên trước tác động vào actor mới chỉ vì cùng tên node.

Mã lớp ví dụ dùng chuỗi namespace cố định vì chỉ có một nhân vật sống suốt ca. Đây là giả định của bài kiểm tra, không phải thiết kế nhận diện đối tượng tổng quát.

## 13. Kiểm tra đồng bộ bằng bằng chứng phù hợp

### 13.1. Những điều mã độc lập đã kiểm tra

- Quét marker trên khoảng nửa mở đúng ở biên và qua nhiều vòng.
- Chia nhỏ một khoảng không làm mất hoặc nhân đôi sự kiện.
- Lịch render gom khác nhau vẫn giữ cùng kết quả với cùng thứ tự tick.
- Nhân vật bị chặn không tích lũy pha đi bộ.
- Hủy trước/đúng/sau cam kết cho kết quả theo luật đã chọn.
- Kết quả tưới bị từ chối không sinh water_fx thành công.
- Teleport không biến thành quãng đi bộ và làm mới thế hệ cue.
- Đầu vào sai bị từ chối trước khi thay đổi clock.
- Cửa sổ chống cue trùng có giới hạn bộ nhớ và biểu hiện đúng khi loại ID cũ.
- Đọc snapshot và dựng nội suy không sửa mô phỏng.

Phần kiểm tra dài đi 1.000 tick qua lại là kiểm tra hợp đồng cơ bản, không phải bài đo tải cho hàng nghìn nhân vật. Không có dữ liệu GPU hoặc bộ trộn âm thanh trong chương trình.

### 13.2. Những điều vẫn cần thử trong engine

| Kiểm tra tích hợp | Quan sát cần thu | Không được suy từ đâu |
| --- | --- | --- |
| Chân tiếp xúc đất | Video chậm hoặc overlay chân/ground | Số marker đúng không chứng minh chân không trượt |
| Blend đi/chạy | Pha nguồn, trọng số và cue từng lớp | Tên state “walk” không chứng minh chỉ có một nguồn event |
| Root motion gặp chặn | Delta đề xuất, delta thực và vị trí cuối | Clip đi 1 m không chứng minh nhân vật đi được 1 m |
| Nhân vật ngoài camera | Kết quả gameplay và cue theo chính sách culling | Không thấy mesh không có nghĩa gameplay được ngừng |
| Pause/resume | Tick, tuổi action, con trỏ trước/sau | Đồng hồ UI vẫn chạy không chứng minh gameplay tiến |
| Audio/particle muộn | Tick nguồn, thời điểm nhận, ID, tuổi | Đúng tick logic không chứng minh không có trễ cảm nhận |
| Thay clip | Mốc ngữ nghĩa, thời lượng, marker và mapping | Giữ cùng tên asset không chứng minh timing không đổi |
| Pool/reload scene | Thế hệ instance và cue trễ | ID node ngắn không chứng minh danh tính còn duy nhất |

Để tái hiện lỗi, ghi input theo tick và cố định phiên bản nội dung. Khi dùng vật lý số thực của engine, cùng lịch tick chưa đủ chứng minh tất định giữa mọi nền tảng, phiên bản engine hay số luồng. Mã số nguyên của bài chỉ chứng minh những thuộc tính trong phạm vi nó thực thi.

### 13.3. Tách lỗi hình thức khỏi lỗi trạng thái

Một cảnh có thể đúng gameplay nhưng hơi trượt chân. Lỗi này cần sửa clip, stride, blending hoặc contact pose.

Một cảnh có thể rất đẹp nhưng tưới hai lần. Đây là lỗi trạng thái có hậu quả rõ; ưu tiên tìm nguồn ghi trùng và định danh thao tác trước khi điều chỉnh đường cong hoạt ảnh.

Đừng che lỗi trạng thái bằng giảm âm lượng hoặc rút thời gian crossfade. Ngược lại, đừng làm hỏng tính đáp ứng của di chuyển chỉ để một clip không phù hợp trông bớt trượt. Cần chốt chất lượng cảm nhận và tính đúng của luật chơi như hai tiêu chí liên quan nhưng không thay thế nhau.

## 14. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách sửa hoặc kiểm tra trực tiếp |
| --- | --- | --- |
| Đứng sát hàng rào vẫn nghe bước đều | Nhịp chân lấy từ input, không từ di chuyển thật | Log displacement sau chặn; xác nhận pha không tăng khi dx bằng 0 |
| Nhân vật đi nhanh gấp đôi | Motor và root motion cùng ghi vị trí | Chỉ định một đường ghi; log delta từ từng nguồn trong cùng tick |
| Thỉnh thoảng mất cue | Chờ bằng đúng thời điểm marker | Đổi sang quét khoảng; thử bước vượt qua marker mà không chạm chính xác |
| Cue bị lặp tại ranh giới | Cả hai đầu khoảng đều đóng | Dùng quy tắc trái mở, phải đóng; thử hai khoảng chung một điểm cuối |
| Vượt một vòng chỉ có một tiếng | Chỉ kiểm tra pha mới nhỏ hơn pha cũ | Giữ pha không cuộn và liệt kê các lần vượt theo số vòng |
| Tưới hai lần trong một động tác | Marker và gameplay đều ghi kết quả, hoặc thiếu mã lần thực hiện | Đếm các nguồn ghi; dùng action ID và cam kết một lần trong mô phỏng |
| Hủy có lúc được, có lúc không | Thứ tự hủy/cam kết phụ thuộc callback | Chốt thứ tự tick; thử riêng đúng tick cam kết |
| Đổi FPS làm thay thời điểm tương tác | Dùng số frame dựng làm tuổi hành động | Dùng clock đã định; phát lại cùng input với lịch render khác |
| Nhân vật ngoài màn hình không hoàn thành việc | Gameplay dựa vào hoạt ảnh bị culling | Tách hành động có thẩm quyền khỏi đánh giá mesh; thử tắt render |
| Sau teleport có nhiều bước chân | Quãng gián đoạn bị đo như quãng đi | Đánh dấu discontinuity; reset/rebase con trỏ và thế hệ cue |
| Cue mới bị bỏ sau khi tái sinh | Actor mới dùng lại namespace cũ | Thêm instance generation hoặc session mới theo vòng đời |
| Callback tua clip làm tăng tài nguyên | Seek bị coi là tiến gameplay | Tách thao tác lấy mẫu khỏi tiến lịch sử; không ghi gameplay từ preview |
| Đi/chạy crossfade tạo hai tiếng cùng chân | Hai clip tự phát cue chân độc lập | Chọn nguồn chân chung hoặc chính sách sở hữu sự kiện theo track |
| Không có tiếng trong editor preview | Track/callback có giới hạn preview | Kiểm tra runtime theo tài liệu trước khi sửa logic không liên quan |
| Cửa sổ chống trùng “hết tác dụng” sau lâu | ID đã bị loại hoặc namespace bị đặt lại | Công bố phạm vi cửa sổ; thêm tuổi cue, không coi đó là giao dịch lưu bền |

## 15. Bài thực hành

Các bài dưới đây độc lập. Không mang kết quả trạng thái từ bài trước sang bài sau. Viết phép tính hoặc bảng trace trước khi sửa mã; sau đó dùng một kiểm tra tự động để xác nhận kết luận.

### Bài 1: Đi vào mép chặn

Một actor ở x = 900 mm, mép chặn x = 1.000 mm. Mỗi tick dài 50 ms. Hai tick liên tiếp đều yêu cầu đi +200 mm, bộ giải clamp vào biên. Pha bước trước tick đầu bằng 400 mm. Chu kỳ bước dài 1.000 mm; marker phải 500, trái 0. Clip tham chiếu đi 1.000 mm trong 1 giây.

Tính cho từng tick: vị trí mới, displacement thực, tốc độ thực, hệ số phát tham chiếu, pha không cuộn và danh sách marker. So sánh với cách sai dùng displacement yêu cầu.

### Bài 2: Một khoảng vượt nhiều marker

Cho chu kỳ 1.000 đơn vị, marker trái ở 0 và phải ở 500. Con trỏ tiến từ 975 đến 2.125. Liệt kê vị trí, số vòng và tên từng marker trong khoảng.

Tiếp theo chia tại 1.500 thành hai khoảng theo quy tắc của bài. Viết một assertion rằng ghép hai danh sách bằng danh sách đầy đủ. Nêu marker ở 1.500 thuộc khoảng nào.

### Bài 3: Ranh giới cam kết

Mỗi ca bắt đầu từ mô phỏng mới. Hành động tưới bắt đầu tick 40, cam kết tick 43, kết thúc tick 48; điều kiện cây hợp lệ trừ khi đề nói khác. Hủy được xử lý trước cam kết. Marker can_tip ở tuổi hành động 3 tick.

Lập bảng số lần tưới và can_tip cho bốn ca:

1. Hủy tick 42.
2. Hủy tick 43.
3. Hủy tick 44.
4. Không hủy, nhưng cây không hợp lệ tick 43.

Đối với ca 4, nêu water_fx có được phát không. Không dùng “clip đã đến đoạn đó” làm lý do tăng số lần tưới.

### Bài 4: Cùng lệnh, khác số lần dựng

Dùng đúng danh sách 20 lệnh của ca chính: mỗi tick yêu cầu +100 mm, mép chặn 1.200 mm, chỉ tick 2 gửi water = true, cây luôn hợp lệ.

So sánh các lịch gom [20], hai mươi nhóm [1] và [0, 3, 0, 2, 5, 10]. Chỉ ra các giá trị phải giống nhau và viết kiểm tra cho chuỗi cue, không chỉ tổng số.

Sau đó xét một ca độc lập chỉ thực thi **bảy lệnh đầu tiên** bằng nhóm [7]. Tính vị trí, số lần tưới và số cue mỗi loại. Giải thích tại sao ca bảy tick không phải một cách tối ưu tương đương của ca 20 tick.

### Bài 5: Root motion đề xuất nhiều hơn đi được

Trong một tick 50 ms, root motion đề xuất +0,18 m theo world x. Bộ giải cho đi thực +0,06 m. Vị trí gốc trước tick là 2 m. Clip nguồn biểu diễn 0,9 m trong một chu kỳ dài 1 giây.

Tính vị trí đúng, tốc độ thực và hệ số phát tham chiếu. Tính vị trí sai nếu một script cộng delta root còn script kia cộng delta thực lên cùng gốc. Viết ba trường log cần có để chẩn đoán lỗi này.

Không yêu cầu triển khai retarget hoặc foot IK; mục tiêu là chứng minh quyền ghi và đơn vị đã đúng.

### Bài 6: Giới hạn chống cue trùng

Dùng cửa sổ dung lượng 2, thứ tự nhận ID là A, B, A, C, A. Bản trùng bị từ chối và không làm mới thứ tự chèn. Mỗi ID đang được xét như một cue trang trí của cùng phiên.

Ghi mảng chấp nhận/từ chối và hai ID còn nhớ cuối cùng. Sau đó giải thích vì sao không được dùng cấu trúc ấy để bảo đảm một lần tăng kho đồ duy nhất, kể cả khi chưa hề đầy bộ nhớ.

<details>
<summary>Đáp án và hướng tự đối chiếu sáu bài</summary>

**Bài 1**

- Tick 1: x = 1.000; dx = 100 mm; tốc độ 2.000 mm/s; hệ số 2; pha 500; có marker phải vòng 0.
- Tick 2: x = 1.000; dx = 0; tốc độ 0; hệ số động học 0, chọn idle theo chính sách; pha vẫn 500; không có marker mới.
- Nếu lấy yêu cầu +200 mm/tick, hệ thống suy ra 4.000 mm/s và tích lũy thêm 400 mm qua hai tick thay vì 100 mm thực tế. Đây là dữ liệu sai cho nhịp chân, không phải lỗi của clip.

Ở tốc độ 0, việc chọn idle hay giữ một tư thế chuyển tiếp là quyết định trình bày. Giá trị hệ số 0 ở đây chỉ mô tả tỉ số động học, không bắt buộc dừng một clip idle.

**Bài 2**

Ba lần vượt là trái vòng 1 tại 1.000, phải vòng 1 tại 1.500, trái vòng 2 tại 2.000. Khoảng (975, 1.500] chứa hai lần đầu; khoảng (1.500, 2.125] chứa lần cuối. Marker 1.500 chỉ thuộc khoảng thứ nhất. Assertion cần so sánh cả thứ tự, tên và vòng, chẳng hạn so sánh JSON của danh sách đầy đủ với danh sách nối.

**Bài 3**

| Ca | Số lần tưới | Số can_tip | Giải thích |
| --- | --- | --- | --- |
| Hủy 42 | 0 | 0 | Action không còn tồn tại khi đến tuổi 3 |
| Hủy 43 | 0 | 0 | Hủy thắng tại tick cam kết; snapshot không còn action để bridge quét |
| Hủy 44 | 1 | 1 | Cả cam kết và marker đã xảy ra tick 43; hủy không hoàn tác |
| Cây không hợp lệ 43 | 0 | 1 | Tư thế nghiêng có thể diễn ra, nhưng kết quả tưới bị từ chối |

Ca cuối không có water_fx thành công. Nó nên có phản hồi từ chối thích hợp trong trò chơi hoàn chỉnh; việc chưa vẽ phản hồi không làm kết quả trở thành thành công.

**Bài 4**

Cả ba lịch 20 tick đều cho tick = 20, x = 1.200 mm, tưới = 1, footsteps = 2, can_tip = 1, water_fx = 1. Dùng phép so sánh danh sách cue đầy đủ giữ được kiểm tra ID và tick; chỉ so sánh tổng có thể bỏ lọt một cue mất và một cue thừa.

Ca bảy tick cho x = 700 mm, tưới = 1, footsteps = 1, can_tip = 1, water_fx = 1. Bước phải và hai cue của động tác đều xuất hiện tick 5; bước trái ở tick 10 chưa đến. Bạn đã thay đổi lịch sử mô phỏng khi bỏ 13 lệnh sau, chứ không chỉ thay lịch dựng hình. Hàm run cũng từ chối một lịch gom không tiêu thụ đủ danh sách lệnh đã giao.

**Bài 5**

Vị trí đúng là 2,06 m. Tốc độ thực = 0,06 / 0,05 = 1,2 m/s. Tốc độ tham chiếu = 0,9 m/s nên hệ số = 1,2 / 0,9 = 4/3, xấp xỉ 1,3333.

Cộng cả 0,18 và 0,06 lên gốc cho 2,24 m, sai. Ba dữ liệu cốt lõi là delta root đề xuất có ghi không gian, delta được bộ giải chấp nhận và vị trí gốc trước/sau kèm tên nguồn ghi. Có thể thêm tick và mã actor để ghép trace, thay vì chỉ log vector rời rạc.

**Bài 6**

Kết quả chấp nhận: [true, true, false, true, true]. Sau C, A cũ đã bị loại; A cuối được chấp nhận mới. Cuối cùng còn C và A theo thứ tự chèn.

Ngay cả khi chưa đầy, phép ghi nhớ ID và hiệu ứng ngoài cấu trúc dữ liệu không nguyên tử. Lỗi giữa hai thao tác có thể làm mất hoặc lặp hiệu ứng; khởi động lại còn có thể mất bộ nhớ. Vì thế nó không phải giao dịch lưu bền cho kho đồ. Dùng ID thao tác có thẩm quyền và cơ chế ghi nhận kết quả phù hợp ở hệ thống gameplay; chỉ sử dụng cửa sổ này cho cue có thể chấp nhận chính sách hữu hạn.

</details>

## 16. Câu hỏi tự kiểm tra

Trả lời trước khi xem phần gợi ý. Mỗi câu cần chỉ ra dữ liệu hoặc thứ tự xử lý cụ thể, không chỉ trả lời “tùy game”.

1. Vì sao nhấn nút đi không đủ chứng minh pha chân phải tiến?
2. Tại sao lưu pha chuẩn hóa 0…1 có thể không đủ để quét sự kiện lặp?
3. Tại sao dùng khoảng trái mở, phải đóng giúp chia nhỏ lịch cập nhật?
4. Có thể dùng timing do người làm hoạt ảnh biên soạn để điều khiển gameplay không? Cần đổi gì về nơi thực thi?
5. Nếu frame không được dựng, điều gì vẫn phải chạy để một hành động có thẩm quyền hoàn tất?
6. Hủy sau cam kết có nên tự giảm lại số lần tưới chỉ vì clip blend ra?
7. Vì sao một cue ID cần có ngữ cảnh actor và lần thực hiện?
8. Chạy đúng mọi kiểm tra JavaScript có chứng minh không trượt chân trong engine không?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Input chỉ là yêu cầu. Phải đọc displacement hoặc vận tốc được chấp nhận sau chặn và các nguồn di chuyển đã phân loại.
2. Pha đã cuộn bỏ mất số vòng; cùng một pha mới có thể đến từ nhiều lượng thời gian/quãng đường khác nhau.
3. Marker tại ranh giới được tính vào đoạn vừa kết thúc và bị loại khỏi đầu đoạn sau, tránh nhân đôi mà không bỏ marker vừa chạm.
4. Có. Chuyển mốc ngữ nghĩa đã kiểm tra thành dữ liệu định nghĩa hành động của mô phỏng hoặc một giao thức có thẩm quyền, thay vì dựa mù vào callback trang trí.
5. Các tick mô phỏng, xử lý cam kết và luồng dữ liệu cần thiết theo hợp đồng vẫn phải tiến. Culling mesh không được âm thầm xóa luật chơi.
6. Không theo thiết kế này. Hoàn tác là một luật riêng; blend ra chỉ thay tư thế hiển thị sau kết quả đã xảy ra.
7. Cùng clip/marker có thể được nhiều nhân vật và nhiều lần nhập trạng thái dùng lại. Thiếu ngữ cảnh sẽ bỏ nhầm cue hợp lệ hoặc không nhận ra bản lặp.
8. Không. Mã kiểm tra trạng thái, thời điểm và danh tính sự kiện. Cần kiểm tra asset, không gian, mask, pha blend và tiếp xúc chân bằng bằng chứng trong engine.

</details>

## 17. Checklist nghiệm thu

- [ ] Chỉ ra đúng một nguồn ghi vị trí sau xử lý chặn và đúng một nguồn cam kết kết quả tưới; bridge chỉ đọc hai kết quả ấy.
- [ ] Ghi rõ tick dài 50 ms, vị trí đo bằng mm và thời gian clip/renderer được đổi đơn vị có chủ đích, không dùng lẫn chỉ số frame.
- [ ] Giữ input vào mép chặn ít nhất hai tick và xác nhận displacement bằng 0 không làm tăng pha bước hoặc phát thêm footstep.
- [ ] Quét marker bằng khoảng trái mở, phải đóng; phép thử chia tại đúng marker trả cùng danh sách có thứ tự như quét một khoảng đầy đủ.
- [ ] Giữ pha không cuộn để không mất số vòng; thử một lần cập nhật vượt nhiều marker và xác nhận ngân sách bị vượt được báo trước khi phát.
- [ ] Thử riêng hủy trước, đúng và sau tick cam kết; ghi số lần tưới cùng can_tip/water_fx và đối chiếu luật hủy thắng đã công bố.
- [ ] Đặt plantReady sai tại cam kết và xác nhận không tăng watered, không phát water_fx thành công dù có thể vẫn có can_tip.
- [ ] Chạy đủ cùng 20 lệnh với ba lịch gom mẫu; so sánh cả trạng thái cuối lẫn toàn bộ chuỗi cue gồm ID, loại và tick.
- [ ] Gửi frame không có tick mới hoặc lấy mẫu nội suy nhiều lần và xác nhận không thay mô phỏng hay tạo thêm cue.
- [ ] Teleport phải hủy action theo luật, không tích lũy quãng bước; cue đi bộ sau đó dùng thế hệ mới để không va ID cũ.
- [ ] Công bố dung lượng và chính sách loại ID của CueWindow; thử bản lặp cũ được chấp nhận sau khi bị loại và không dùng nó làm giao dịch gameplay.
- [ ] Trước tích hợp, ghi phiên bản engine, chế độ update/culling và quyền sở hữu root motion; thu bằng chứng chân/clip/audio thực tế riêng, không coi assertion logic là chứng minh chất lượng hình ảnh.

## 18. Kết luận và giới hạn áp dụng

Điểm cốt lõi không nằm ở việc chọn một callback “chuẩn nhất”. Bạn cần một chuỗi quan hệ nhất quán: **lệnh → kết quả di chuyển/hành động → snapshot → pha/tư thế/cue → khung hình và âm thanh**.

Khi một thuộc tính có chủ sở hữu rõ, một đồng hồ có đơn vị rõ, một marker có khoảng quét rõ và một action có ranh giới cam kết rõ, lỗi đồng bộ trở thành những giả thuyết có thể kiểm tra. Bạn biết phải hỏi “dx nào đã được chấp nhận?”, “tick nào cam kết?”, “cue thuộc action nào?” thay vì chỉ hỏi “vì sao animation bị lệch?”.

Ví dụ chưa dựng mesh, chưa chạy engine, chưa đo audio latency và chưa triển khai vật lý 3D, mạng, rollback hay lưu bền. Nó cũng chưa giải quyết toàn bộ foot sliding, IK, retarget, phân lớp xương hoặc motion matching. Những phần ấy nên được bổ sung trên nền hợp đồng đã rõ, không được dùng để thay thế nền đó.

## 19. Tài liệu tham khảo

Các nguồn sau được kiểm tra khi soạn bài; chúng giải thích cơ chế API và vòng lặp. Số liệu khu vườn, định dạng cue, chính sách hủy và chương trình JavaScript là mô hình học tập tự xây dựng, không phải mã nội bộ của engine. Chọn tài liệu đúng phiên bản đang dùng trước khi áp dụng.

1. [Unity 6.0: Manage time and frame rate](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-time-and-frame-rate): phân biệt cập nhật theo frame, theo khoảng cố định và các thang thời gian.
2. [Unity 6.0: AnimationEvent](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/animationevent): cơ chế gọi chức năng theo thời điểm trong clip.
3. [Unity 6.0: OnAnimatorMove](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/monobehaviour/onanimatormove): điểm xử lý chuyển động root và ngữ cảnh callback.
4. [Godot 4.4: AnimationMixer](https://docs.godotengine.org/en/4.4/classes/class_animationmixer.html): chế độ process/physics/manual và phương thức xử lý lời gọi track.
5. [Godot 4.4: Animation Track types](https://docs.godotengine.org/en/4.4/tutorials/animation/animation_track_types.html): các loại track, đặc biệt Call Method Track và hành vi preview.
6. [Godot 4.4: Using AnimationTree](https://docs.godotengine.org/en/4.4/tutorials/animation/animation_tree.html): kết hợp hoạt ảnh và lấy dữ liệu root motion để tích hợp vào hệ thống chuyển động.
