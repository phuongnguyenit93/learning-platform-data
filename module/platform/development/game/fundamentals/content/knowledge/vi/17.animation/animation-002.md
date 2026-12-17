# Thiết lập clip, tốc độ phát và chế độ lặp

> **Trọng tâm bài học:** Thiết lập clip, tốc độ và chế độ lặp bằng một hợp đồng thời gian kiểm thử được, từ dữ liệu nguồn đến tư thế hoặc ảnh hiển thị. **Nguyên tắc cốt lõi:** Tách dữ liệu clip khỏi trạng thái bộ phát, tích lũy thời gian theo đúng đồng hồ và xử lý biên một lần, lặp, qua lại trước khi lấy mẫu; không dùng số khung render để quyết định nhịp hoạt ảnh.

## Mục tiêu học tập

- Đọc cấu hình clip và chỉ rõ thời điểm đầu, cuối, thời lượng, kiểu lấy mẫu cùng đơn vị của từng trường.
- Tính thời lượng phát từ độ dài clip và tốc độ, kể cả khi tốc độ đổi giữa chừng.
- Phân biệt phát một lần, lặp và qua lại bằng kết quả số tại đường nối và sau một bước thời gian lớn.
- Triển khai pause, resume, restart và seek mà không tự tạo sự kiện hoàn tất ngoài ý muốn.
- Tách việc cập nhật đồng hồ khỏi việc lấy mẫu thuộc tính hoặc chọn sprite.
- Viết kiểm thử cho phát ngược, tốc độ bằng không, nhiều vòng trong một bước và dữ liệu không hợp lệ.

Một chiếc cổng trong khu vườn cần mở đúng một lần rồi giữ nguyên. Những chiếc lá trên cây có thể đung đưa liên tục. Một tấm biển nhỏ lại cần nghiêng sang hai phía rồi trở về. Cả ba đều là hoạt ảnh, nhưng không thể dùng chung một cách xử lý khi đồng hồ đi qua cuối clip.

Điều cần kiểm soát không chỉ là “ảnh nào đang hiện”, mà là quan hệ giữa **dữ liệu clip, đồng hồ phát, tốc độ và quy tắc ở hai đầu timeline**. Nếu bốn thứ này bị trộn lẫn, đổi FPS có thể làm cổng mở nhanh hơn, phát ngược có thể trả về thời gian âm, còn một khung hình bị chậm có thể làm mất phần dư của cả vòng lặp.

Bài này xây dựng hợp đồng thời gian rõ ràng, rồi triển khai một bộ phát JavaScript độc lập cho trò chơi khám phá khu vườn. Mô hình dùng giây, hỗ trợ phát một lần, lặp và qua lại; không phụ thuộc Unity hay Godot. Những khác biệt khi đưa vào engine được tách riêng, không giả định API của các engine giống nhau.

## 1. Bối cảnh và kiến thức đầu vào

Bạn cần biết biến số thực, hàm, mảng, phép chia lấy dư, nội suy tuyến tính và cách chạy một chương trình JavaScript. Với hoạt ảnh bộ xương, bài chỉ dùng khái niệm “lấy tư thế tại một thời điểm”; không triển khai skinning, retargeting hay trộn nhiều clip.

Phạm vi quan trọng: đây là nền tảng thiết lập **một clip và một bộ phát**. Lựa chọn clip bằng máy trạng thái, trộn chuyển động phức tạp và sự kiện hoạt ảnh được dành cho các cơ chế riêng. Bài vẫn chỉ ra ranh giới của chúng để không vô tình dùng một bộ lấy mẫu hình ảnh làm nguồn quyết định luật chơi.

## 2. Clip là dữ liệu, bộ phát mới sở hữu đồng hồ

### 2.1. Một clip cần mô tả những gì?

Clip là một đoạn dữ liệu biến thiên theo thời gian. Nó có thể chứa dãy sprite, đường cong thuộc tính, các biến đổi của khớp hoặc nhiều track đồng bộ. Với mô hình của bài, một bản mô tả tối thiểu cần có:

| Thành phần | Ý nghĩa | Ví dụ của cổng vườn |
|---|---|---|
| Định danh | Tên ổn định để chọn dữ liệu | `gate_open` |
| Khoảng nguồn | Phần dữ liệu được cắt từ bản gốc | Từ 0,50 s đến 1,30 s |
| Thời lượng cục bộ `L` | Chiều dài timeline của clip | 0,80 s |
| Track | Đại lượng sẽ lấy mẫu | Góc mở cánh cổng, đơn vị độ |
| Khóa hoặc ảnh | Dữ liệu tại các mốc | 0° ở đầu, 80° ở cuối |
| Quy tắc lấy mẫu | Cách tạo giá trị giữa các mốc | Tuyến tính cho ví dụ số |
| Chủ đích ở biên | Giữ cuối, nối vòng hay đảo chiều | Giữ cuối sau khi mở |

Không phải định dạng nào cũng lưu tất cả các trường này trong cùng một đối tượng. Có engine để chế độ lặp trong tài nguyên clip, có hệ thống đặt nó ở action hoặc bộ phát. Điều quan trọng là bạn biết cấu hình đang nằm ở đâu và trường nào thực sự thắng khi chạy.

Trong Godot 4.4, `Animation` là tài nguyên dữ liệu, còn `AnimationPlayer` thực hiện việc phát. Tài liệu cũng lưu ý độ dài hoạt ảnh không nhất thiết bị xác định bởi khóa cuối cùng, vì khóa có thể nằm ngoài biên để phục vụ nội suy. Vì vậy, không tự suy `L` từ khóa cuối nếu định dạng đã có trường độ dài riêng. [Godot: Animation](https://docs.godotengine.org/en/4.4/classes/class_animation.html)

### 2.2. Hai đối tượng cùng clip không nhất thiết cùng pha

Giả sử hai chậu cây dùng chung clip lá đung đưa dài 1,20 s. Chậu A bắt đầu ở thời gian cục bộ 0,10 s, chậu B ở 0,70 s. Dữ liệu clip có thể được chia sẻ, nhưng mỗi chậu cần trạng thái bộ phát riêng nếu bạn muốn chúng không đồng loạt lắc giống hệt nhau.

Đặt con trỏ thời gian vào dữ liệu clip dùng chung sẽ khiến một chậu cập nhật và kéo chậu còn lại sang cùng tư thế. Cách tách hợp lý là:

- Clip chứa dữ liệu không bị thay đổi trong lúc phát thông thường.
- Mỗi instance giữ con trỏ, tốc độ, chế độ và trạng thái của chính nó.
- Bộ lấy mẫu nhận `clip + thời gian cục bộ`, rồi trả giá trị hoặc tư thế.
- Lớp hiển thị áp dụng kết quả vào đúng đối tượng.

Một lựa chọn khác là cố ý dùng chung đồng hồ để các đèn trang trí nhấp theo cùng nhịp. Khi đó, việc đồng bộ phải là quyết định thiết kế được ghi rõ, không phải tác dụng phụ của tài nguyên dùng chung.

### 2.3. Đồng hồ không phải số lần gọi hàm vẽ

Không tăng “một frame hoạt ảnh” sau mỗi khung hình render, trừ khi sản phẩm cố ý dùng kiểu thời gian phụ thuộc render và đã chấp nhận hệ quả. Với trò chơi thời gian thực thông thường, bộ phát nhận thời gian trôi qua `dt`, rồi tính thời gian clip đã đi được. Máy vẽ 30 FPS và máy vẽ 144 FPS có thể hiển thị số mẫu trung gian khác nhau nhưng cần đến cùng tư thế sau cùng một khoảng thời gian đã chấp nhận.

Điều này không có nghĩa mọi hệ thống đều phải lấy đồng hồ thực. Trò chơi đang pause có thể dừng đồng hồ thế giới, trong khi hoạt ảnh menu vẫn dùng đồng hồ giao diện. Hãy đặt tên cho nguồn thời gian trước khi điều chỉnh tốc độ clip.

## 3. Cắt clip và hiểu đúng giây, frame, khóa

### 3.1. Khoảng nguồn và timeline cục bộ

Gọi đoạn nguồn có thời điểm đầu `a` và cuối `b`, với `b > a`. Nếu không có phép biến đổi thời gian lúc import:

\[
L=b-a,\qquad t_{source}=a+t_{local}.
\]

Đoạn nguồn từ 0,50 s đến 1,30 s tạo clip dài 0,80 s. Khi bộ phát đang ở thời gian cục bộ 0,30 s, vị trí tương ứng trong nguồn là 0,80 s. Nếu sampler đã được import với thời gian dời về đầu clip, không cộng thêm `a` lần nữa.

Kiểm tra thêm các thuộc tính bị cắt: khóa trước điểm đầu và sau điểm cuối có thể cần cho nội suy. Xóa mọi khóa ngoài khoảng một cách máy móc có thể thay đổi tư thế đầu hoặc tiếp tuyến, dù hai mốc cắt không đổi.

### 3.2. “24 frame” có ít nhất hai cách hiểu

**Dãy 24 ảnh, mỗi ảnh giữ 1/12 s:** tổng thời lượng là `24 / 12 = 2 s`. Chỉ số ảnh hợp lệ là 0 đến 23. Ảnh 23 được giữ trong khoảng từ `23/12` đến trước 2 s, rồi quy tắc cuối clip mới quyết định điều xảy ra tiếp.

**25 khóa ở các mốc 0/24, 1/24, …, 24/24 s:** có 24 khoảng thời gian và thời lượng từ khóa đầu đến khóa cuối là 1 s. Nếu chỉ có 24 khóa từ 0/24 đến 23/24 s, khoảng cách đầu-cuối là 23/24 s, không tự nhiên biến thành 1 s nếu không có khai báo thời lượng hoặc quy tắc giữ cuối bổ sung.

Hai phát biểu trên không mâu thuẫn. Một bên đếm **ảnh được giữ trong các ô thời gian**, bên kia đếm **mốc lấy mẫu ở hai đầu các khoảng**. Trước khi tính thời lượng từ số frame, hãy hỏi dữ liệu đang mô tả kiểu nào.

Unity phân biệt `AnimationClip.length` tính bằng giây với `frameRate`, trường mô tả nhịp lấy mẫu khóa của clip. Đổi FPS render không đồng nghĩa đổi hai thuộc tính dữ liệu đó. [Unity: length](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/animationclip/length), [Unity: frameRate](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/animationclip/framerate)

### 3.3. Chọn ảnh từ thời gian cục bộ

Với `N` ảnh có thời gian giữ bằng nhau và `0 <= t < L`:

\[
i=\left\lfloor N\frac{t}{L}\right\rfloor.
\]

Ở clip phát một lần, khi `t=L` và cần giữ ảnh cuối, dùng `min(N-1, floor(N*t/L))`. Nếu không chặn, phép tính trả `N`, là chỉ số ngoài mảng.

Ở clip lặp, quy ước của bài là biên phải không thuộc vòng hiện tại: thời gian đúng `L` đã trở về `0`. Khi đó chọn ảnh đầu của vòng mới. Đừng vừa quấn thời gian về đầu vừa cố giữ ảnh cuối thêm một tick, vì bạn đã tự thêm một khoảng dừng vào đường nối.

Không dùng công thức chọn ảnh đều cho sprite có thời lượng từng ảnh khác nhau. Với các thời lượng `d0, d1, …`, cần tìm khoảng trong tổng tích lũy. Cũng không làm tròn thời gian clip bộ xương về một chỉ số ảnh nếu engine đang hỗ trợ nội suy liên tục.

### 3.4. Các track có thể không có cùng mật độ khóa

Một clip có góc cổng với hai khóa và tay nắm với mười khóa vẫn có thể dùng chung timeline. Mỗi track tìm cặp khóa bao quanh cùng một thời điểm; không cần ép chúng có cùng chỉ số khóa.

Định dạng glTF 2.0 dùng thời điểm khóa tính bằng giây và yêu cầu các mốc đầu vào của sampler tăng nghiêm ngặt. Đây là ví dụ cụ thể cho hợp đồng cần kiểm tra khi nạp dữ liệu: hai khóa trùng thời gian không phải dữ liệu vô hại để tùy ý chia cho hiệu bằng không. [Khronos: glTF 2.0, Animation Samplers](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#animation-samplers)

## 4. Tốc độ phát là phép đổi đồng hồ

### 4.1. Từ thời gian thế giới sang thời gian clip

Khi tốc độ `r` không đổi trong một bước:

\[
\Delta s=dt\,r.
\]

Trong đó `dt` là giây của đồng hồ đầu vào, `r` là số giây clip đi qua trong mỗi giây đầu vào, còn `s` là tọa độ tiến triển trước khi áp dụng quy tắc lặp. Với `r=1,5`, sau 0,20 s đầu vào, clip đi thêm 0,30 s.

Nếu phát trọn clip một chiều, tốc độ khác không và không có pause hay seek, thời gian đầu vào cần thiết là:

\[
T=\frac{L}{|r|}.
\]

Ví dụ clip 0,80 s ở tốc độ 1,5 cần khoảng 0,5333 s để đi hết từ đầu đến cuối. Muốn nó hoàn thành trong 0,50 s thì tốc độ cần là 1,6. Công thức này không tự bao gồm thời gian chuyển blend hoặc chờ trong máy trạng thái.

### 4.2. Đổi tốc độ giữa chừng

Không lấy thời gian đầu vào kể từ đầu rồi nhân với **tốc độ hiện tại**. Làm như vậy khiến đổi tốc độ đột ngột đổi cả lịch sử và gây nhảy tư thế. Hãy tích lũy theo từng đoạn:

\[
s_{new}=s_{old}+dt\,r_{current}.
\]

Một clip đi 0,40 s ở tốc độ 1, rồi 0,20 s ở tốc độ 2 sẽ tiến `0,40 + 0,40 = 0,80 s` clip. Không phải toàn bộ 0,60 s đầu vào đã chạy ở tốc độ 2.

Nếu bạn điều chỉnh tốc độ liên tục và cần độ chính xác cao hơn, `s` là tích phân của tốc độ theo thời gian. Ví dụ dùng tốc độ trung bình đầu-cuối bước chỉ đúng với giả định tốc độ biến thiên phù hợp; không phải phép sửa tự động cho mọi đường cong. Mô hình trong bài nhận một tốc độ hằng trên mỗi lần `tick`.

### 4.3. Tốc độ bằng không, âm và nhiều tầng hệ số

| Giá trị | Ý nghĩa trong bộ phát của bài | Điều không được suy ra |
|---|---|---|
| `r=1` | Nhịp gốc của clip | Không đảm bảo chuyển động phù hợp mọi tốc độ nhân vật |
| `0<r<1` | Tiến chậm hơn | Không tự tăng số khóa trong tài nguyên |
| `r>1` | Tiến nhanh hơn | Không đảm bảo người chơi còn đọc được mọi động tác |
| `r=0` | Giữ pha, vẫn có thể ở trạng thái đang phát | Không đồng nghĩa thao tác pause trong API |
| `r<0` | Đi ngược trên tọa độ thời gian | Không tự chọn đúng điểm bắt đầu của clip một lần |

Một engine hoặc hệ thống trộn có thể nhân nhiều hệ số. Hãy ghi công thức hiệu lực, ví dụ `r_effective = r_clip * r_actor * r_global`, rồi chỉ nhân mỗi hệ số một lần. Nếu `dt` đã được nhân hệ số thời gian thế giới, đừng nhân lại chính hệ số đó ở bộ phát.

Godot 4.4 mô tả tốc độ phát hiệu lực của `AnimationPlayer` qua `speed_scale` và `custom_speed`; tài liệu cũng phân biệt pause với việc tốc độ bằng không. Đây là lý do nên kiểm tra trạng thái và tốc độ bằng hai thông tin riêng khi ghi log. [Godot: AnimationPlayer](https://docs.godotengine.org/en/4.4/classes/class_animationplayer.html)

### 4.4. Chọn đồng hồ theo trách nhiệm

- Cổng thuộc thế giới đang pause: dừng cập nhật bằng thời gian thế giới.
- Con trỏ chọn vật phẩm trong menu pause: có thể tiếp tục bằng thời gian giao diện.
- Hoạt ảnh chỉ để trang trí: có thể bỏ qua thời gian lúc cửa sổ bị ẩn nếu thiết kế chọn “đóng băng khi ẩn”.
- Hoạt ảnh cần theo nhạc: lấy nguồn đồng hồ thích hợp cho âm thanh rồi quy đổi, không hy vọng tích lũy render tự hết lệch.

Chính sách “bỏ thời gian khi ẩn” và “bắt kịp thời gian đã trôi” tạo hai kết quả khác nhau. Không âm thầm chặn `dt` rồi tuyên bố đồng hồ vẫn đúng. Trong mã mẫu, `dt>60 s` bị từ chối để buộc bên gọi quyết định rõ cách tiếp tục.

## 5. Ba chế độ và hợp đồng chính xác tại biên

### 5.1. Phát một lần: chặn rồi giữ

Với tọa độ kế tiếp `s`, thời gian lấy mẫu là:

\[
t=\min(L,\max(0,s)).
\]

Khi đang phát tiến và đi tới hoặc vượt `L`, bộ phát chuyển sang `finished`, giữ tư thế cuối và trả `completedNow=true` đúng lần chuyển trạng thái đó. Khi phát ngược và đi tới hoặc qua 0, nó giữ tư thế đầu.

Bộ phát mới ở tốc độ âm được đặt tại `L`. Nếu khởi tạo ở 0 rồi tiến với tốc độ âm, bạn đã đặt nó ngay biên kết thúc của hướng đi; kết quả dừng ngay không nhất thiết là lỗi ở phép nhân tốc độ.

`finished` không có nghĩa đối tượng bị xóa hoặc luật chơi hoàn tất. Nó chỉ nói bộ phát này đã đi tới biên của một lần phát. Cổng có mở được về mặt luật chơi hay không phải do hệ thống có thẩm quyền quyết định.

### 5.2. Lặp cùng chiều: dùng modulo Euclid

Quy ước thời gian lặp của bài thuộc `[0,L)`. Định nghĩa:

\[
\operatorname{mod}^{+}(x,L)=x-L\left\lfloor\frac{x}{L}\right\rfloor,
\qquad t=\operatorname{mod}^{+}(s,L).
\]

Với `L=1`, `s=1,25` cho `t=0,25`; `s=-0,25` cho `t=0,75`. Đây không giống phép `%` của JavaScript với đầu vào âm, vì `%` của JavaScript có thể trả số dư âm. Hàm mẫu sẽ đổi số dư âm về miền dương.

Không chỉ viết “nếu lớn hơn `L`, trừ `L` một lần”. Nếu clip dài 0,20 s và một bước đã đi 1,10 s clip, phải giữ phần dư của năm vòng, không chỉ một. Cũng không đặt thời gian về 0 mỗi khi vượt biên, vì cách đó vứt phần dư và làm hoạt ảnh chậm đi tùy FPS.

### 5.3. Qua lại: đi trên chu kỳ `2L`

Giữ pha `p` trong `[0,2L)` rồi gập nó thành thời gian lấy mẫu:

\[
p=\operatorname{mod}^{+}(s,2L),\qquad
 t=L-|L-p|.
\]

Từ `p=0` đến `p=L`, `t` tăng; từ `p=L` đến `p=2L`, `t` giảm. Chu kỳ đầy đủ là `2L/|r|`, không phải `L/|r|`. Khi `r` âm, hướng đi trên pha cũng đảo lại.

Đây là đảo chiều **thời gian lấy mẫu**, không phải tự tạo một clip thứ hai với nội dung ngược. Chuyển động có gia tốc hoặc một động tác mang ý nghĩa một chiều có thể trông thiếu tự nhiên khi phát ngược; lúc đó cần clip được tác giả tạo riêng.

### 5.4. Bảng đối chiếu độc lập với engine

Bảng dưới tính trực tiếp từ tọa độ `s` với `L=1 s`; cột một lần chỉ minh họa phép chặn, chưa mô tả toàn bộ trạng thái bộ phát.

| `s` (s clip) | Một lần | Lặp `[0,1)` | Qua lại, chu kỳ 2 s clip |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 0,25 | 0,25 | 0,25 | 0,25 |
| 1,00 | 1,00 | 0 | 1,00 |
| 1,25 | 1,00 | 0,25 | 0,75 |
| 2,00 | 1,00 | 0 | 0 |
| 2,25 | 1,00 | 0,25 | 0,25 |
| -0,25 | 0 | 0,75 | 0,25 |

Godot đặt tên các chế độ tương ứng là không lặp, lặp tuyến tính và ping-pong; hành vi biên của mô hình ở đây vẫn là hợp đồng được chọn riêng để có thể kiểm thử, không phải bản sao toàn bộ bộ phát của engine. [Godot: Animation, LoopMode](https://docs.godotengine.org/en/4.4/classes/class_animation.html#enum-animation-loopmode)

### 5.5. Lặp đúng thời gian chưa đủ để nối đẹp

Một đường cong có giá trị đầu khác cuối sẽ giật khi quấn vòng. Hai đầu bằng nhau thì liên tục về giá trị, nhưng vẫn có thể gãy tốc độ vì đạo hàm hai phía khác nhau. Với xương và camera, sự gãy này thường dễ nhìn hơn ở một biểu tượng nhỏ.

Qua lại giữ được giá trị ở đầu quay, nhưng có thể đảo vận tốc tức thời. Đường cong gần biên cần có chủ đích: chậm lại để đảo hướng êm, giữ nhịp cơ học rõ ràng, hoặc chấp nhận một cú đổi hướng như phong cách tạo hình. Chọn ping-pong không tự giải quyết tính liên tục của vận tốc.

Nếu sprite cuối được vẽ giống sprite đầu, đừng mặc định xóa nó. Nó có thể là một ảnh trùng không cần thiết, hoặc là thời gian giữ mà họa sĩ cố ý thêm. Hãy đánh giá tổng nhịp và thời lượng ảnh, không chỉ so sánh pixel.

## 6. Pause, resume, restart và seek phải khác nhau

| Lệnh | Pha sau lệnh trong mô hình | Trạng thái | Có báo hoàn tất ngay? |
|---|---|---|---|
| `pause()` | Giữ nguyên | `playing` thành `paused` | Không |
| `resume()` | Giữ nguyên | Chỉ `paused` thành `playing` | Không |
| `restart()` | Đầu của hướng phát một lần; 0 với các chế độ lặp | `playing` | Không |
| `seek(t)` | Tới vị trí được chỉ định | Giữ trạng thái trước lệnh | Không |
| `setRate(r)` | Giữ nguyên | Giữ nguyên | Không |
| `tick(dt)` | Tiến theo thời gian nếu đang phát | Có thể tới `finished` với một lần | Chỉ lúc một lần kết thúc |

Có ba chi tiết dễ bị bỏ sót:

1. **Resume không phải replay.** Sau khi đã `finished`, gọi resume không bắt đầu lại. Người gọi phải restart rõ ràng.
2. **Seek không phải tua qua mọi sự kiện.** Bộ mẫu chỉ đổi vị trí lấy mẫu. Nó không phát âm thanh hay cấp vật phẩm cho các mốc đã nhảy qua.
3. **Một vị trí ping-pong có hai nhánh.** Ở `t=0,25` của clip dài 1 s, pha có thể là 0,25 hoặc 1,75. Vì vậy seek nhận thêm `leg="forward"` hoặc `"backward"`, nghĩa là nhánh của hàm gập khi pha tăng; hướng chuyển động thực còn phụ thuộc dấu tốc độ.

Với repeat, `seek(L)` tương đương `seek(0)` theo quy ước nửa mở. Với một lần, seek tới `L` chỉ đặt tư thế cuối; nếu bộ phát vẫn đang chơi tiến, lần tick dương tiếp theo sẽ xác nhận kết thúc. Nếu seek trong trạng thái finished, nó không tự thoát trạng thái đó.

Godot cũng ghi rõ seek không tương đương chạy qua đoạn thời gian trung gian và không tự phát tín hiệu hoàn tất khi đặt đến cuối. Khi dùng engine khác, hãy kiểm tra hợp đồng tương ứng thay vì suy từ tên hàm. [Godot: AnimationPlayer.seek](https://docs.godotengine.org/en/4.4/classes/class_animationplayer.html#class-animationplayer-method-seek)

## 7. Ví dụ hoàn chỉnh: ba vật thể trong khu vườn

### 7.1. Đầu vào và kết quả mong đợi

Ta không điều khiển nhân vật hoặc vật lý bằng clip này. Mỗi bộ phát chỉ tạo dữ liệu trình bày cho một vật thể trang trí.

**Sản phẩm nghiệm thu:** một tệp JavaScript tự chứa chạy đủ ba bộ phát, kiểm tra các nhánh thời gian và in JSON có mẫu cổng, lá, biển cùng số kiểm tra. Toàn bộ chương trình và kết quả số ở mục 8 là phần triển khai đầu-cuối của ca này; chúng chưa phải ảnh dựng hay bằng chứng đã tích hợp engine.

| Vật thể | Clip | Tốc độ | Chế độ | Khoảng thời gian đầu vào của lần thử |
|---|---|---:|---|---:|
| Cổng vườn | `L=0,80 s`, góc từ 0° đến 80° tuyến tính | 1,5 | Một lần | 0,20 s |
| Lá cây | `L=1,20 s`, 8 ảnh giữ đều | 0,75 | Lặp | 1,00 s |
| Biển gỗ | `L=0,60 s`, góc từ -6° đến 6° tuyến tính | 1,25 | Qua lại | 0,60 s |

Ba lần thử độc lập đều bắt đầu ở pha 0. Đầu ra cần có thời gian cục bộ, giá trị thuộc tính hoặc chỉ số sprite và trạng thái bộ phát.

- Cổng tiến `0,20 * 1,5 = 0,30 s`, góc `80 * 0,30 / 0,80 = 30°`, chưa kết thúc.
- Lá tiến 0,75 s, còn trong vòng đầu, chỉ số ảnh `floor(8 * 0,75 / 1,20) = 5`.
- Biển tiến 0,75 s pha, vượt đầu quay 0,60 s nên thời gian lấy mẫu là 0,45 s. Góc là `-6 + 12 * 0,45 / 0,60 = 3°`.

### 7.2. Vì sao tách bộ phát và sampler?

**Thứ nhất, cùng một hợp đồng thời gian phục vụ nhiều biểu diễn.** Cổng lấy số thực liên tục, lá chọn ảnh rời rạc. Chế độ lặp không cần biết texture hay bộ xương là gì.

**Thứ hai, các tính toán có thể kiểm thử không cần cửa sổ.** Nếu góc sai do timeline, ta phát hiện trước khi thêm shader, rig hay importer. Điều này không thay thế kiểm tra hình ảnh cuối cùng.

**Thứ ba, trạng thái thế giới không bị lấy mẫu ngược.** Khi cho clip cổng chạy ngược, góc hiển thị có thể giảm; luật chơi vẫn cần một lệnh đóng cổng được hệ thống thích hợp chấp nhận. Việc đổi dấu tốc độ không được tự hoàn tác mọi hành động của trò chơi.

**Thứ tư, chính sách biên nằm ở một nơi.** Người viết sprite không phải tự giải lại modulo âm, người viết thuộc tính cũng không tự thêm một quy ước kết thúc khác.

### 7.3. Luồng dữ liệu

```mermaid
flowchart TD
  A["Nhận lệnh điều khiển bộ phát"] --> B["Chọn đồng hồ và dt theo giây"]
  B --> C{"Dữ liệu và dt hợp lệ?"}
  C -- "Không" --> X["Báo lỗi, không áp dụng tư thế mới"]
  C -- "Có" --> D{"Đang chơi và tốc độ khác 0?"}
  D -- "Không" --> H["Giữ pha hiện tại"]
  D -- "Có" --> E["Tính pha mới từ dt nhân tốc độ"]
  E --> F["Chặn, quấn vòng hoặc gập qua lại"]
  F --> G["Cập nhật trạng thái hoàn tất nếu cần"]
  G --> I["Lấy thời gian cục bộ"]
  H --> I
  I --> J["Nội suy thuộc tính hoặc chọn sprite"]
  J --> K["Áp dụng vào lớp trình bày"]
```

### 7.4. Những nhánh không được che giấu

- Clip có `L<=0` hoặc thời gian không hữu hạn: từ chối cấu hình, không chia cho 0 rồi trông chờ renderer xử lý `NaN`.
- Hai khóa trùng thời gian: dữ liệu ví dụ bị từ chối; nếu định dạng thực cho phép giá trị bước, cần bộ đọc và quy tắc riêng.
- Khoảng thời gian đầu vào vượt giới hạn mẫu: báo lỗi để bên gọi chọn pause, bắt kịp hoặc chia bước có kiểm soát.
- Loop nhiều vòng trong một tick: pose cuối vẫn tính được, nhưng không suy được toàn bộ lịch sử sự kiện từ pose đó.
- Tốc độ bằng không: giữ tư thế, không báo hoàn tất chỉ vì chưa di chuyển.

## 8. Chương trình tự chứa: timeline, lấy mẫu và kiểm thử

Chép nguyên khối JavaScript dưới đây vào một tệp, chẳng hạn `clip-player.cjs`, rồi chạy bằng Node.js 18 trở lên. Chương trình không dùng thư viện bên ngoài, không truy cập mạng và không cần engine. Nó chỉ tính số, không dựng sprite hay mô hình 3D.

Giới hạn chủ động của mẫu là `0,001 <= duration <= 3600`, `|rate| <= 8` và `0 <= dt <= 60`, đều tính theo giây khi có đơn vị thời gian. Đây là rào kiểm tra dữ liệu của bài, không phải giới hạn chung của hoạt ảnh. Muốn mở rộng, phải xem lại độ chính xác số, chi phí sự kiện và chính sách thời gian dài.

```javascript
'use strict';

function finite(n, label) {
  if (!Number.isFinite(n)) throw new TypeError(label + ' must be finite');
}
function durationOK(n) {
  finite(n, 'duration');
  if (n < 0.001 || n > 3600) {
    throw new RangeError('duration outside [0.001,3600]');
  }
}
function rateOK(n) {
  finite(n, 'rate');
  if (Math.abs(n) > 8) throw new RangeError('abs(rate)>8');
}
function mod(x, period) {
  const remainder = x % period;
  if (remainder < 0) {
    const positive = remainder + period;
    // Cộng một số âm cực nhỏ có thể bị làm tròn thành period.
    return positive >= period ? 0 : positive;
  }
  return remainder === 0 ? 0 : remainder; // Chuẩn hóa cả -0.
}

class ClipPlayer {
  #duration;
  #mode;
  #rate;
  #cursor;
  #status = 'playing';

  constructor({ duration, mode = 'once', rate = 1 }) {
    durationOK(duration);
    rateOK(rate);
    if (!['once', 'repeat', 'pingpong'].includes(mode)) {
      throw new RangeError('unknown mode');
    }
    this.#duration = duration;
    this.#mode = mode;
    this.#rate = rate;
    this.#cursor = mode === 'once' && rate < 0 ? duration : 0;
  }

  get rate() { return this.#rate; }

  setRate(value) {
    rateOK(value);
    this.#rate = value;
    return this.sample();
  }

  pause() {
    if (this.#status === 'playing') this.#status = 'paused';
    return this.sample();
  }

  resume() {
    if (this.#status === 'paused') this.#status = 'playing';
    return this.sample();
  }

  restart() {
    this.#cursor = this.#mode === 'once' && this.#rate < 0
      ? this.#duration : 0;
    this.#status = 'playing';
    return this.sample();
  }

  seek(seconds, leg = 'forward') {
    finite(seconds, 'seek');
    if (seconds < 0 || seconds > this.#duration) {
      throw new RangeError('seek outside clip');
    }
    if (!['forward', 'backward'].includes(leg)) {
      throw new RangeError('unknown leg');
    }
    if (this.#mode === 'repeat') {
      this.#cursor = mod(seconds, this.#duration);
    } else if (this.#mode === 'pingpong') {
      const phase = leg === 'backward'
        ? 2 * this.#duration - seconds : seconds;
      this.#cursor = mod(phase, 2 * this.#duration);
    } else {
      this.#cursor = seconds;
    }
    // Không đổi trạng thái, không tạo sự kiện hoàn tất.
    return this.sample();
  }

  tick(dt) {
    finite(dt, 'dt');
    if (dt < 0 || dt > 60) throw new RangeError('dt outside [0,60]');
    let completedNow = false;
    if (this.#status === 'playing' && dt > 0 && this.#rate !== 0) {
      const next = this.#cursor + dt * this.#rate;
      if (this.#mode === 'once') {
        const done = this.#rate > 0
          ? next >= this.#duration : next <= 0;
        this.#cursor = Math.max(0, Math.min(this.#duration, next));
        if (done) {
          this.#status = 'finished';
          completedNow = true;
        }
      } else {
        const period = this.#mode === 'repeat'
          ? this.#duration : 2 * this.#duration;
        this.#cursor = mod(next, period);
      }
    }
    return { ...this.sample(), completedNow };
  }

  sample() {
    const local = this.#mode === 'pingpong'
      ? this.#duration - Math.abs(this.#duration - this.#cursor)
      : this.#cursor;
    return {
      local,
      normalized: local / this.#duration,
      phase: this.#cursor,
      status: this.#status
    };
  }
}

function sampleLinear(keys, t) {
  finite(t, 'sample time');
  if (!Array.isArray(keys) || keys.length < 2) {
    throw new TypeError('need at least 2 keys');
  }
  for (let i = 0; i < keys.length; i++) {
    const key = keys[i];
    if (!Array.isArray(key) || key.length !== 2) {
      throw new TypeError('bad key');
    }
    finite(key[0], 'key time');
    finite(key[1], 'key value');
    if (i > 0 && key[0] <= keys[i - 1][0]) {
      throw new RangeError('key times not increasing');
    }
  }
  if (t <= keys[0][0]) return keys[0][1];
  if (t >= keys.at(-1)[0]) return keys.at(-1)[1];
  for (let i = 0; i < keys.length - 1; i++) {
    const [a, x] = keys[i];
    const [b, y] = keys[i + 1];
    if (t < b) return x + (y - x) * ((t - a) / (b - a));
  }
  throw new Error('unreachable');
}

function spriteIndex(t, duration, count, mode) {
  durationOK(duration);
  finite(t, 'sprite time');
  if (t < 0 || t > duration) {
    throw new RangeError('sprite time outside clip');
  }
  if (!Number.isInteger(count) || count < 1) {
    throw new RangeError('bad sprite count');
  }
  if (!['once', 'repeat', 'pingpong'].includes(mode)) {
    throw new RangeError('unknown sprite mode');
  }
  const local = mode === 'repeat' ? mod(t, duration) : t;
  return Math.min(count - 1, Math.floor(count * local / duration));
}

let checks = 0;
function ok(value, label) {
  checks++;
  if (!value) throw new Error(label);
}
function near(a, b, label) {
  const epsilon = 1e-9 * Math.max(1, Math.abs(a), Math.abs(b));
  ok(Math.abs(a - b) <= epsilon, label + ': ' + a + ' vs ' + b);
}
function throws(fn, label) {
  let didThrow = false;
  try { fn(); } catch (error) { didThrow = error instanceof Error; }
  ok(didThrow, label);
}

// Ba lần thử độc lập trong khu vườn.
const gate = new ClipPlayer({ duration: 0.8, rate: 1.5 });
const gateSample = gate.tick(0.2);
near(gateSample.local, 0.3, 'gate time');
near(sampleLinear([[0, 0], [0.8, 80]], gateSample.local), 30, 'gate angle');
const plant = new ClipPlayer({ duration: 1.2, mode: 'repeat', rate: 0.75 });
const plantSample = plant.tick(1);
ok(spriteIndex(plantSample.local, 1.2, 8, 'repeat') === 5, 'plant frame');
const sign = new ClipPlayer({ duration: 0.6, mode: 'pingpong', rate: 1.25 });
const signSample = sign.tick(0.6);
near(signSample.local, 0.45, 'sign time');
near(sampleLinear([[0, -6], [0.6, 6]], signSample.local), 3, 'sign angle');

// Hoàn tất chỉ xuất hiện tại một lần chuyển trạng thái.
const once = new ClipPlayer({ duration: 1 });
ok(once.tick(1).completedNow, 'once hits end');
ok(!once.tick(0.1).completedNow, 'completion only once');
near(once.sample().local, 1, 'hold last');
once.resume();
ok(once.sample().status === 'finished', 'resume is not restart');
once.setRate(-1);
once.restart();
near(once.sample().local, 1, 'reverse starts at end');
near(once.tick(0.25).local, 0.75, 'reverse progress');
ok(once.tick(0.75).completedNow, 'reverse completes');

// Quấn vòng, nhiều vòng, phát ngược và đóng băng.
const repeat = new ClipPlayer({ duration: 1, mode: 'repeat' });
near(repeat.tick(1).local, 0, 'repeat exact seam');
near(repeat.tick(3.25).local, 0.25, 'multi-loop catchup');
repeat.setRate(-1);
near(repeat.tick(0.5).local, 0.75, 'negative wrap');
repeat.pause();
near(repeat.tick(3).local, 0.75, 'pause holds');
repeat.resume();
repeat.setRate(0);
near(repeat.tick(1).local, 0.75, 'zero rate holds');
ok(repeat.sample().status === 'playing', 'zero rate is still playing');
repeat.seek(1);
near(repeat.sample().local, 0, 'repeat end seek maps to start');

// Qua lại cần giữ được nhánh chứ không chỉ thời gian cục bộ.
const ping = new ClipPlayer({ duration: 1, mode: 'pingpong' });
near(ping.tick(1).local, 1, 'ping endpoint');
near(ping.tick(0.25).local, 0.75, 'ping return');
near(ping.tick(0.75).local, 0, 'ping full period');
ping.seek(0.25, 'backward');
near(ping.tick(0.1).local, 0.15, 'seek preserves requested leg');
ping.setRate(-1);
near(ping.tick(0.1).local, 0.25, 'rate reversal changes travel');
near(mod(-Number.MIN_VALUE, 1), 0, 'rounded negative seam');
ok(spriteIndex(1, 1, 8, 'once') === 7, 'once final sprite');
ok(spriteIndex(1, 1, 8, 'repeat') === 0, 'repeat seam sprite');
ok(spriteIndex(1, 1, 8, 'pingpong') === 7, 'ping final sprite');
near(sampleLinear([[0, 5], [1, 9]], -1), 5, 'left hold');
near(sampleLinear([[0, 5], [1, 9]], 3), 9, 'right hold');

// Cùng tổng thời gian, một bước lớn và nhiều bước nhỏ.
for (const mode of ['once', 'repeat', 'pingpong']) {
  for (const rate of [-2, -1.25, -0.75, 0, 0.5, 1, 1.5, 2]) {
    for (let j = 1; j <= 25; j++) {
      const duration = 0.6 + j * 0.017;
      const a = new ClipPlayer({ duration, mode, rate });
      const b = new ClipPlayer({ duration, mode, rate });
      a.seek(duration * 0.37);
      b.seek(duration * 0.37);
      const big = a.tick(0.5);
      for (let k = 0; k < 50; k++) b.tick(0.01);
      const small = b.sample();
      if (mode === 'repeat') {
        const diff = Math.abs(big.local - small.local);
        // Gần 0 và gần duration là gần nhau trên vòng thời gian.
        near(Math.min(diff, duration - diff), 0, 'repeat partition');
      } else {
        near(big.local, small.local, 'partition ' + mode);
      }
      ok(big.local >= 0 && big.local <= duration, 'in range');
    }
  }
}

for (const duration of [0, -1, NaN, Infinity, 0.0001, 3601]) {
  throws(() => new ClipPlayer({ duration }), 'invalid duration');
}
for (const rate of [NaN, Infinity, 9, -9]) {
  throws(() => new ClipPlayer({ duration: 1, rate }), 'invalid rate');
}
for (const dt of [-1, NaN, Infinity, 61]) {
  throws(() => repeat.tick(dt), 'invalid dt');
}
throws(() => new ClipPlayer({ duration: 1, mode: 'mystery' }), 'bad mode');
throws(() => repeat.seek(2), 'seek too far');
throws(() => repeat.seek(0.5, 'sideways'), 'bad leg');
throws(() => sampleLinear([[0, 0], [0, 1]], 0), 'duplicate key');
throws(() => spriteIndex(0, 1, 0, 'once'), 'zero sprites');

console.log(JSON.stringify({
  gate: { time: +gateSample.local.toFixed(3), angle: 30 },
  plant: { time: plantSample.local, frame: 5 },
  sign: { time: +signSample.local.toFixed(3), angle: 3 },
  checks
}, null, 2));
```

Kết quả mong đợi:

```json
{
  "gate": { "time": 0.3, "angle": 30 },
  "plant": { "time": 0.75, "frame": 5 },
  "sign": { "time": 0.45, "angle": 3 },
  "checks": 1249
}
```

Khoảng trắng khi in JSON không quan trọng; các giá trị và số kiểm tra phải khớp. Các con số góc và frame trong phần in kết quả là giá trị dự kiến đã được kiểm tra bằng assertions ngay phía trên, không phải kết quả dựng hình.

### 8.1. Đọc những quyết định trong mã

**Pha được quấn mỗi bước ở chế độ lặp.** Không giữ một số giây tăng vô hạn chỉ để lấy phần dư. Điều này giảm nguy cơ mất độ phân giải sau thời gian chạy dài; nó cũng có nghĩa `phase` trong kết quả không chứa số vòng lịch sử.

**`normalized` là tỷ lệ cục bộ của mẫu.** Nó nằm từ 0 đến 1 trong mô hình, không phải bộ đếm vòng. Đừng gán ngữ nghĩa của mọi trường “normalized time” trong engine cho biến này.

**`sampleLinear` giữ giá trị ngoài miền khóa.** Nó không tự nối khóa cuối về đầu. Quy tắc timeline và quy tắc nội suy của track là hai lớp riêng. Để clip lặp đẹp, dữ liệu cần có đường nối phù hợp hoặc sampler phải có hỗ trợ loop được thiết kế rõ ràng.

**Mã xác minh dữ liệu khóa mỗi lần lấy mẫu để dễ đọc.** Trong sản phẩm có nhiều đối tượng, thường xác minh lúc nạp, lưu cấu trúc đã kiểm tra, rồi tìm đoạn bằng tìm kiếm nhị phân hoặc con trỏ track. Không bỏ kiểm tra hoàn toàn chỉ để làm benchmark đẹp.

**Không có bộ phân phối sự kiện.** Một tick có thể qua nhiều vòng nhưng mã chỉ trả pose cuối và trạng thái hoàn tất của chế độ một lần. Nếu cần âm thanh ở một mốc hay phản hồi tại mỗi lượt, phải xử lý các khoảng đã quét và có ngân sách sự kiện; xem mục tiếp theo.

### 8.2. Sai số số thực và biên chính xác

Trong số thực máy tính, cộng 1/60 s sáu mươi lần không bắt buộc bằng đúng biểu diễn của 1 s. Bởi vậy kiểm thử toán dùng sai số nhỏ, còn thử đúng biên dùng những bước có kết quả biểu diễn ổn định như 1 s hoặc 0,25 s.

Không thêm tùy tiện một epsilon lớn vào mọi phép so sánh: làm vậy có thể kết thúc clip sớm hoặc làm nhảy qua một ảnh cuối. Nếu dự án đòi hỏi xác định tick hoàn tất giống hệt giữa các máy, hãy chọn clock theo tick nguyên hoặc cơ chế định thời được hệ thống xác định, rồi quy đổi để lấy mẫu. Mã này không chứng minh tính xác định bit-for-bit cho mạng hoặc replay.

Ở repeat, hai giá trị rất gần 0 và rất gần `L` có khoảng cách số thông thường gần `L`, nhưng khoảng cách theo vòng rất nhỏ. Bài kiểm thử dùng khoảng cách vòng cho chính lý do đó. Kiểm tra đường nối bằng hình ảnh vẫn cần thiết, nhất là khi dữ liệu đầu và cuối không thực sự khớp.

## 9. Tích hợp vào game và engine mà không nhân đôi trách nhiệm

### 9.1. Chọn đúng một chủ sở hữu cập nhật

Một tick của bộ phát nên diễn ra ở vị trí đã thống nhất trong vòng lặp. Nếu engine tự cập nhật hoạt ảnh mà bạn lại gọi cập nhật thủ công cùng lượng thời gian, tốc độ hiệu lực có thể gấp đôi. Nếu hai hệ thống cùng ghi góc cổng sau khi lấy mẫu, trạng thái cuối phụ thuộc thứ tự ghi chứ không còn chỉ phụ thuộc clip.

Một đường đi dễ kiểm tra là: xử lý lệnh, cập nhật đồng hồ bộ phát, lấy mẫu vào dữ liệu trình bày, rồi áp dụng trước render. Với vật thể chịu vật lý, cần quyết định riêng hệ nào sở hữu biến đổi; không ghi đè chuyển động vật lý bằng một track root chỉ vì clip có sẵn.

### 9.2. Sự kiện cần biết khoảng đã đi, không chỉ mẫu cuối

Giả sử một mốc trang trí nằm ở 0,30 s của clip lặp dài 1 s. Từ 0,20 đến 0,40 s, mốc được đi qua một lần. Từ 0,20 tới 2,40 s trước khi quấn, nó được đi qua ba lần. Chỉ nhìn mẫu cuối 0,40 s không phân biệt hai lịch sử này.

Nếu cần sự kiện, lưu tọa độ hoặc thông tin lượt đã đi qua trước khi quấn và xử lý khoảng theo một quy ước nửa mở để không phát trùng tại hai bước liên tiếp. Phát ngược và ping-pong cần quy tắc riêng cho chiều, điểm quay và seek. Nếu có thể qua rất nhiều vòng khi quay lại cửa sổ, đừng phát một chuỗi âm thanh không giới hạn để “bắt kịp”; cần chính sách gộp hoặc bỏ sự kiện trang trí.

Luật chơi quan trọng không nên chỉ phụ thuộc vào một frame sprite có được vẽ ra hay không. Bộ điều phối trò chơi có thể xác nhận hành động theo tick của nó, còn hoạt ảnh phản ánh kết quả đó. Cách tổ chức này cũng tránh việc giảm hiệu ứng hoặc thay clip trang trí vô tình làm thay đổi luật chơi.

### 9.3. Khi dùng Unity

Xác minh `length` sau import thay vì chỉ tin tên tệp hoặc số frame ở phần mềm dựng. Kiểm tra cấu hình loop của asset, tốc độ state, tốc độ bộ điều khiển và lớp blend đang tham gia. Một state có thể không tương đương một clip đơn, nên không tự lấy độ dài một clip rồi suy toàn bộ thời gian state.

`AnimatorStateInfo.normalizedTime` có ngữ nghĩa tiến trình của state, gồm phần nguyên biểu thị số lượt lặp theo tài liệu. Nó khác trường `normalized` cục bộ trong ví dụ của bài. Khi ghi log `2,5`, đừng kết luận đang ở ngoài miền clip hoặc lấy thẳng làm chỉ số frame mà chưa hiểu API. [Unity: AnimatorStateInfo.normalizedTime](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/animatorstateinfo/normalizedtime)

Không giả định mọi cấu hình Animator, Playables và Animation legacy đều hỗ trợ phát ngược bằng cùng một thao tác. Chọn đúng hệ thống, đọc tài liệu theo phiên bản dự án và thử bằng clip nhỏ không có side effect trước khi dùng cho nội dung chính.

### 9.4. Khi dùng Godot

Kiểm tra tài nguyên đang phát, tốc độ hiệu lực và điểm bắt đầu. Thử pause/resume và queue bằng scene tối giản; đừng đợi một loop vô hạn tự kết thúc để chuyển clip. Mã mẫu không thay thế bộ phát của engine. [Godot: AnimationPlayer](https://docs.godotengine.org/en/4.4/classes/class_animationplayer.html)

### 9.5. Thay thời lượng hoặc chế độ trong lúc chạy

Mẫu cố ý không cho thay trực tiếp `duration` hay `mode`. Nếu sản phẩm cần, phải chọn chính sách trước:

- Giữ giây cục bộ hay giữ tỷ lệ tiến trình khi đổi độ dài?
- Nếu thời gian cũ vượt độ dài mới, chặn hay quấn?
- Chuyển ping-pong sang repeat ở nhánh lùi sẽ bảo toàn tư thế nhưng có đảo vận tốc không?
- Có báo hoàn tất vì thay cấu hình, hay chỉ khi tick tiếp?

Ví dụ, đổi `L` từ 2 s xuống 1 s khi `t=1,5 s`: giữ giây rồi chặn cho 1 s, giữ tỷ lệ 75% cho 0,75 s, còn quấn vòng cho 0,5 s. Không có một đáp án đúng cho mọi sản phẩm; lỗi nằm ở việc hành vi thay đổi mà không được đặt tên và kiểm thử.

## 10. Kiểm tra kỹ thuật và kiểm tra trải nghiệm

### 10.1. Ma trận kiểm tra tối thiểu có ý nghĩa

Chọn ít nhất một clip liên tục và một clip sprite, rồi thử các nhóm sau:

| Nhóm | Ca cần quan sát | Bằng chứng nên lưu |
|---|---|---|
| Nhịp thời gian | Cùng tổng `dt`, chia 30/60/120 bước | Thời gian cục bộ hoặc khoảng cách pha trong sai số đã chọn |
| Biên | Ngay trước, đúng và ngay sau `L` | Ảnh/tư thế, trạng thái, số lần hoàn tất |
| Bước lớn | Qua hơn một vòng trong một tick | Phần dư chính xác theo công thức |
| Điều khiển | Pause, resume, seek, restart | Trạng thái và pha trước-sau từng lệnh |
| Tốc độ | 0, phân số, lớn hơn 1, âm | Hướng đi và thời gian hoàn tất dự kiến |
| Dữ liệu lỗi | 0 độ dài, `NaN`, khóa trùng | Lỗi được nêu rõ trước khi áp dụng kết quả |
| Tích hợp | Một chủ sở hữu update và transform | Log theo frame/tick, không cập nhật đôi |
| Thẩm mỹ | Nối vòng, đảo chiều và nhịp sprite | Quan sát trực tiếp hoặc video ngắn của clip thử |

Một log hữu ích có định danh clip/instance, tick, `dt`, tốc độ hiệu lực, mode, pha, thời gian cục bộ và trạng thái. Tránh chỉ in “animation failed”, vì nó không phân biệt lỗi chọn tài nguyên với lỗi thời gian.

### 10.2. Không dùng số lượng assertions để thay kiểm tra hình ảnh

1.249 kiểm tra của mẫu xác nhận các nhánh số học đã thực sự chạy và cho kết quả dự kiến. Chúng không xác nhận sprite đóng gói đúng, rig không biến dạng, đường cong không gây giật hoặc tín hiệu âm thanh đồng bộ.

Khi chuyển sang engine, cần thêm ca quan sát không có quá nhiều thành phần: một cổng, một cây, một tấm biển. Chỉ sau khi thời gian và đường nối đúng mới đánh giá trong cảnh đông vật thể. Nếu clip trang trí gây phân tâm, giảm biên độ, giảm tốc độ hoặc cho phép tắt chuyển động phụ; không dùng nhấp nháy mạnh để làm lỗi dễ thấy hơn.

### 10.3. Giới hạn xác minh của ví dụ

Ví dụ xác minh bằng JavaScript chạy trên CPU. Chưa có phép đo GPU, chạy scene trong Unity/Godot, kiểm tra importer, dựng Mermaid hay đánh giá hình ảnh. Các mốc thời gian, góc và dữ liệu khu vườn là số liệu giảng dạy tự chứa, không phải benchmark của một engine hay thiết bị.

## 11. Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân thường gặp | Cách sửa hoặc kiểm tra cụ thể |
|---|---|---|
| Máy FPS cao phát nhanh hơn | Tăng một ảnh mỗi lần render | Dùng giây đã trôi và lấy mẫu theo timeline |
| Loop chậm dần khi frame không đều | Vượt biên thì gán thời gian bằng 0 | Giữ phần dư bằng modulo thích hợp |
| Hitch làm thời gian vẫn ngoài clip | Chỉ trừ độ dài đúng một lần | Quấn theo chu kỳ, thử một bước qua nhiều vòng |
| Phát ngược truy cập ảnh âm | Dùng `%` âm làm chỉ số hoặc pha | Chuẩn hóa số dư về `[0,L)` trước lấy mẫu |
| Clip một lần ngược dừng ngay | Bắt đầu ở 0 trong khi tốc độ âm | Đặt tại cuối khi restart theo hướng âm |
| Tới cuối bị lỗi chỉ số `N` | Công thức sprite không xử lý `t=L` | Chặn về ảnh `N-1` ở chế độ giữ cuối |
| Đổi tốc độ làm nhảy tư thế | Nhân toàn bộ thời gian lịch sử với tốc độ mới | Tích lũy từng `dt * rate` |
| Pause xong không tiếp tục đúng chỗ | Gọi restart thay resume | Tách lệnh đặt lại khỏi lệnh tiếp tục |
| Vật phẩm hoặc âm thanh phát lại khi seek | Coi seek là đi qua toàn bộ các mốc | Quy định seek chỉ đổi mẫu; phân phối sự kiện riêng |
| Loop vẫn giật dù modulo đúng | Giá trị hoặc vận tốc ở đường nối không khớp | Kiểm tra dữ liệu hai đầu, không sửa bằng mất thời gian |
| Tốc độ thực gấp đôi dự kiến | Nhân hệ số hai lần hoặc có hai chủ sở hữu update | Log nguồn `dt`, các hệ số và số lần cập nhật |
| Độ dài lệch một frame | Nhầm số ảnh với số khoảng giữa khóa | Viết danh sách timestamp hoặc khoảng giữ ảnh thực |
| Qua lại chậm gấp đôi ý định | Quên chu kỳ gồm cả đi và về | Dùng chu kỳ `2L / abs(r)` khi tính nhịp đầy đủ |
| Đợi mãi clip kế tiếp không chạy | Chờ clip lặp vô hạn báo hoàn tất | Chuyển bằng điều kiện rõ hoặc chủ động dừng loop |

Đừng sửa mọi lỗi bằng cách tăng tốc độ. Một clip bị giữ thêm ảnh cuối có thể trông gần đúng khi tăng `r`, nhưng nhịp trong thân clip và thời điểm hoàn tất sẽ cùng bị thay đổi. Tìm đúng lớp sai trước: dữ liệu, clock, mode, sampler hay tích hợp.

## 12. Bài thực hành

Mỗi bài dưới đây là một tình huống độc lập, trừ chuỗi lệnh được ghi rõ trong bài 4. Không mang trạng thái từ bài trước sang bài sau. Hãy trình bày công thức và đơn vị, không chỉ đưa số cuối.

### Bài 1. Dãy sprite và tốc độ

Một clip gồm 18 ảnh, mỗi ảnh giữ 1/12 s ở tốc độ 1. Clip bắt đầu từ ảnh đầu và phát tiến với `r=1,25`.

1. Tính thời lượng clip và thời gian đầu vào cần để phát trọn một lần.
2. Sau 0,70 s đầu vào, thời gian cục bộ và chỉ số ảnh là bao nhiêu?
3. Ở đúng thời điểm cuối clip, chọn ảnh nào nếu một lần giữ cuối, và ảnh nào nếu lặp theo quy ước của bài?

Đầu ra cần có `L`, thời lượng phát, thời gian cục bộ và ba chỉ số ảnh liên quan.

### Bài 2. Cắt từ nguồn có khóa đều

Nguồn có các khóa tại các frame nguyên với nhịp 24 mốc/giây. Cắt từ frame 12 đến frame 48, giữ cả hai khóa biên. Không có thay đổi thời gian lúc import.

1. Tính hai thời điểm nguồn, số khóa và độ dài đoạn cắt.
2. Chọn tốc độ để phát hết đoạn trong 2 s đầu vào.
3. Sau 0,80 s đầu vào ở tốc độ vừa chọn, xác định thời gian cục bộ và thời điểm nguồn. Vị trí đó tương ứng bao nhiêu frame nguồn nếu không làm tròn?

Không nhầm số khóa với số khoảng thời gian; không mặc định clip là dãy ảnh giữ đều.

### Bài 3. Cùng thời gian, khác chế độ

Khởi tạo ba bộ phát độc lập có `L=0,80 s`, cùng seek tới `0,60 s` trên nhánh tiến, tốc độ `1,5` và đang `playing`.

1. Gọi `tick(0.40)` một lần cho từng bộ phát một lần, lặp và qua lại. Cho biết thời gian cục bộ, pha lưu và trạng thái.
2. Gọi thêm `tick(0.10)` cho mỗi bộ phát. Hai bộ lặp còn có cùng thời gian cục bộ không?
3. Xét hai bộ khác có `L=0,80 s`, seek `0,10 s`, tốc độ `-1`, lần lượt repeat và ping-pong trên nhánh tiến. Sau `tick(0.30)`, thời gian cục bộ là bao nhiêu?

### Bài 4. Theo dõi chuỗi lệnh

Một bộ phát một lần có `L=2 s`, tốc độ 1, bắt đầu ở 0 và đang chơi. Thực hiện đúng thứ tự:

1. `tick(0.5)`.
2. `pause()`, rồi `tick(10)`.
3. `resume()`, `setRate(2)`, rồi `tick(0.25)`.
4. `seek(1.8)`, rồi `tick(0.1)`.
5. Gọi thêm `tick(0.1)`.
6. `setRate(-1)`, `resume()`.
7. `restart()`, rồi `tick(0.4)`.

Lập bảng thời gian cục bộ, trạng thái và giá trị `completedNow` ở các lệnh tick. Với seek và các lệnh khác, ghi rõ chúng có tự báo hoàn tất không.

### Bài 5. Đường nối liên tục đến mức nào?

Track tuyến tính có ba khóa `(0 s, 0)`, `(0,5 s, 1)`, `(1 s, 0)` và lặp với `L=1 s`.

1. Giá trị có liên tục qua đường nối 1 s về 0 s không?
2. Độ dốc ngay trước và ngay sau đường nối là bao nhiêu? Vì sao vẫn có thể thấy gãy chuyển động?
3. Đề xuất một đường cong có cùng giá trị đầu-cuối 0 và độ dốc bằng 0 tại hai đầu. Nêu một kiểm tra hình ảnh vẫn cần dù công thức đã khớp.

Không cần triển khai cubic spline; một biểu thức lượng giác hoặc easing được chỉ rõ là đủ.

### Bài 6. Thiết kế ca kiểm thử bước thời gian

Ba clip độc lập dài 0,80 s, tốc độ 1,25, bắt đầu ở pha 0, lần lượt một lần, repeat và ping-pong. Không pause hay seek.

1. Tính mẫu sau 5 s đầu vào cho từng chế độ.
2. So sánh một `tick(5)` với 600 bước `tick(1/120)`. Nêu đại lượng so sánh và cách xử lý sai số cho repeat.
3. Nếu cửa sổ bị ẩn 5 s nhưng sản phẩm chọn “đóng băng khi ẩn”, có được dùng kết quả bắt kịp 5 s trên để kết luận chương trình sai không?

<details>
<summary>Đáp án gợi ý và cách tự đối chiếu sáu bài tập</summary>

**Bài 1.** `L=18/12=1,5 s`; thời gian phát trọn là `1,5/1,25=1,2 s`. Sau 0,70 s, clip tiến `0,875 s`; chỉ số ảnh `floor(18*0,875/1,5)=floor(10,5)=10`. Ở cuối một lần giữ ảnh 17. Ở đúng biên repeat quấn về 0 và lấy ảnh 0. Đừng trả chỉ số 18.

**Bài 2.** Hai mốc nguồn là `12/24=0,5 s` và `48/24=2 s`. Có `48-12+1=37` khóa nhưng 36 khoảng, nên `L=1,5 s`. Tốc độ là `1,5/2=0,75`. Sau 0,80 s, thời gian cục bộ `0,6 s`, thời điểm nguồn `0,5+0,6=1,1 s`, tương ứng 26,4 frame nguồn. Tư thế có thể được nội suy giữa khóa 26 và 27; không cần ép thành một ảnh nguyên.

**Bài 3.** Sau tick đầu, tọa độ dự kiến là `0,60+0,40*1,5=1,20 s`. Một lần giữ `t=phase=0,80`, trạng thái finished và báo hoàn tất một lần. Repeat giữ phase và local khoảng 0,40, vẫn playing. Ping-pong giữ phase 1,20 nhưng local khoảng 0,40, vẫn playing. Sau tick 0,10 tiếp, một lần không đổi; repeat tới local khoảng 0,55, ping-pong tới khoảng 0,25. Cùng local ở tick trước không có nghĩa cùng tương lai. Với phát ngược ở phần 3, tọa độ mới `0,10-0,30=-0,20`: repeat có local 0,60; ping-pong có phase 1,40 trên chu kỳ 1,60 và local 0,20. Dùng sai số nhỏ khi kiểm tra số thực.

**Bài 4.** Tick đầu: local 0,5, playing, `completedNow=false`. Tick lúc pause: vẫn 0,5, paused, false. Sau resume và tốc độ 2, tick 0,25 tới local 1,0, playing, false. Seek đặt 1,8, không có sự kiện. Tick 0,1 tiến tới 2, finished, true; tick kế giữ 2, finished, false. Đặt tốc độ -1 rồi resume vẫn finished tại 2 vì resume không restart. Restart theo hướng âm đặt tại 2 và playing; tick 0,4 tới 1,6, playing, false.

**Bài 5.** Giá trị liên tục vì hai đầu đều bằng 0. Độ dốc trước biên là `(0-1)/(1-0,5)=-2` đơn vị/giây clip; sau biên là `(1-0)/(0,5-0)=2`. Vận tốc thay đổi đột ngột nên vẫn có gãy. Một lựa chọn là `v(u)=0,5-0,5*cos(2*pi*u)`, với `u=t/L`; giá trị đầu-cuối là 0, giữa là 1, đạo hàm hai đầu bằng 0. Vẫn cần xem nhịp chuyển động thực, biên độ và tương tác với các track khác; đúng đạo hàm không bảo đảm một chuyển động đẹp.

**Bài 6.** Tọa độ tiến triển là `5*1,25=6,25 s clip`. Một lần ở 0,80 và finished. Repeat: `6,25 mod 0,80 = 0,65 s`. Ping-pong: pha `6,25 mod 1,60 = 1,45`, local `1,60-1,45=0,15 s`. So sánh pose/time với sai số đã chọn; repeat nên so khoảng cách vòng `min(abs(a-b), L-abs(a-b))`. Không đòi số thực bằng từng bit. Số lần `completedNow` của một lần phải là một trên toàn chuỗi, không phải một ở mọi tick sau cuối. Nếu chính sách sản phẩm là đóng băng khi ẩn, không nạp 5 s đó vào clock; kết quả bắt kịp là một chính sách khác, không phải chuẩn duy nhất.

</details>

## 13. Câu hỏi tự kiểm tra

Trả lời bằng lời của bạn trước khi xem lại nội dung:

1. Vì sao hai vật thể dùng cùng clip vẫn có thể cần hai bộ phát?
2. Khi nào `số frame / FPS` cho thời lượng đúng, và khi nào cần đếm các khoảng giữa khóa?
3. Vì sao đổi tốc độ cần giữ pha hiện tại thay vì tính lại toàn bộ thời gian từ đầu?
4. Ở repeat, tại sao thời gian đúng `L` lấy mẫu khác với một lần giữ cuối?
5. Vì sao biết thời gian cục bộ của ping-pong chưa đủ để biết chiều chuyển động?
6. Nếu một tick đi qua ba vòng, vì sao pose cuối không cho biết đủ các sự kiện đã qua?
7. Những gì cần kiểm tra thêm sau khi chương trình số học vượt mọi assertions?

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

1. **Clip dùng chung không có nghĩa trạng thái dùng chung.** Hai vật thể có thể khác thời điểm bắt đầu, tốc độ, pha hoặc trạng thái pause. Dữ liệu clip có thể chia sẻ để tiết kiệm bộ nhớ, còn mỗi bộ phát giữ đồng hồ riêng; chỉ dùng chung đồng hồ khi sự đồng bộ là chủ đích thiết kế.
2. **Đếm đúng thứ đang có trong dữ liệu.** Với N ảnh giữ đều ở f ảnh/giây, thời lượng là N/f vì mỗi ảnh chiếm một khoảng giữ. Với N khóa tại các timestamp cách đều 1/f, khoảng đầu-cuối là (N-1)/f; thời lượng khai báo vẫn có thể khác nếu có phần giữ hoặc khóa ngoài biên. Vì vậy phải đọc timestamp và hợp đồng import, không chỉ lấy một con số mang tên frame.
3. **Tốc độ mới không được viết lại lịch sử.** Cộng từng đoạn dt nhân rate giữ pha hiện tại rồi đổi tốc độ tiến từ thời điểm lệnh có hiệu lực. Lấy tổng thời gian từ đầu nhân tốc độ mới sẽ dời ngay mẫu đang hiển thị, dù chưa có thời gian mới trôi qua.
4. **Hai chế độ chọn hai hợp đồng biên khác nhau.** Một lần chặn tại L để giữ mẫu cuối; repeat dùng miền nửa mở [0,L), nên đúng L bắt đầu vòng mới ở 0. Cố giữ ảnh cuối thêm một tick sau khi đã quấn sẽ tự tạo một đoạn dừng phụ thuộc nhịp cập nhật.
5. **Ping-pong cần pha hoặc thông tin nhánh.** Cùng local 0,25 của clip dài 1 s có thể ứng với pha 0,25 hoặc 1,75. Ở tốc độ dương, một pha đang đi tới cuối, pha kia đang trở về; dấu tốc độ còn có thể đảo hướng đó. Chỉ lưu local sẽ mất thông tin cần cho bước tiếp theo hoặc seek đúng nhánh.
6. **Lấy mẫu cuối là phép gộp nhiều lịch sử.** Đi 0,2 s hay 3,2 s trên một loop dài 1 s có thể đến cùng một tư thế nhưng đã qua số mốc khác nhau. Hệ sự kiện phải xét khoảng đã quét, chiều và lượt lặp trước khi quấn, đồng thời quy định ngân sách bắt kịp; không thể suy ngược chúng chỉ từ pose cuối.
7. **Kiểm thử số học không thay kiểm thử nội dung và tích hợp.** Cần xác minh độ dài sau import, sprite và rig thực, đường nối giá trị/vận tốc, một chủ sở hữu update/transform, ngữ nghĩa API và đồng bộ âm thanh nếu có. Chạy scene nhỏ để quan sát nhịp, nhánh pause/restart/seek và mức gây phân tâm; chỉ ghi nhận các kiểm tra thực sự đã làm, không coi assertions CPU là bằng chứng GPU hoặc trải nghiệm đã đạt.

</details>

Một bộ thiết lập có thể được coi là sẵn sàng thử trong scene nhỏ khi bạn ghi rõ được: độ dài thực sau import; đơn vị các trường; nguồn clock; tốc độ hiệu lực; cách xử lý hai biên; chủ sở hữu cập nhật; pause/restart/seek; và bằng chứng kiểm thử bước lớn. Nếu một mục còn dựa vào “engine chắc tự làm”, hãy tạo ca tái hiện tối giản để kiểm chứng trước khi thêm nội dung.

## 14. Checklist trước khi xuất bản

- [ ] Ghi rõ khoảng nguồn, độ dài clip theo giây và kiểu dữ liệu là ảnh giữ đều hay khóa theo timestamp; không suy thời lượng chỉ từ tên tệp.
- [ ] Tách dữ liệu clip chia sẻ khỏi pha, tốc độ và trạng thái riêng của mỗi instance; kiểm tra hai instance không vô tình kéo pha của nhau.
- [ ] Chỉ định nguồn clock và chính sách khi pause/ẩn cửa sổ; log được dt thực sự đã chấp nhận thay vì âm thầm bỏ thời gian rồi gọi là bắt kịp.
- [ ] Chỉ có một chủ sở hữu cập nhật đồng hồ và một đường áp dụng thuộc tính; xác nhận các hệ số tốc độ không bị nhân hai lần.
- [ ] Kiểm tra đổi tốc độ giữa chừng giữ nguyên pha tức thời, tốc độ 0 không tự hoàn tất và tốc độ âm bắt đầu đúng phía khi restart một lần.
- [ ] Thử ngay trước, đúng và sau L: một lần giữ mẫu cuối, repeat lấy mẫu đầu vòng mới và sprite không bao giờ trả chỉ số N.
- [ ] Thử một tick qua nhiều vòng cùng modulo âm; giữ phần dư và so khoảng cách theo vòng thay vì kết luận hai mẫu sát đường nối là cách xa nhau.
- [ ] Với ping-pong, kiểm tra chu kỳ 2L, hai nhánh seek và tác động của dấu tốc độ; không chỉ lưu local rồi đoán hướng đi.
- [ ] Lập log riêng cho pause, resume, restart và seek; xác nhận completedNow chỉ xuất hiện một lần khi tick thực sự kết thúc chế độ một lần.
- [ ] Từ chối độ dài, tốc độ, dt và dữ liệu khóa không hợp lệ trước khi áp dụng mẫu mới; có ca 0 độ dài, NaN và timestamp trùng.
- [ ] Chạy chương trình mẫu và đối chiếu các giá trị JSON cùng 1.249 kiểm tra; so một bước lớn với nhiều bước nhỏ trong sai số công bố, không đòi bằng từng bit.
- [ ] Trong engine, quan sát đường nối, nhịp sprite, rig và quyền sở hữu transform ở cảnh nhỏ; ghi rõ phần chưa thử và không lấy assertions CPU làm chứng nhận hình ảnh.

## 15. Tài liệu tham khảo

Các liên kết dưới đây đã được đối chiếu khi soạn bài. Chọn đúng phiên bản engine/package đang dùng trước khi áp dụng API. Công thức, bộ phát JavaScript, ví dụ khu vườn và bài tập là mô hình giảng dạy của bài, không phải mã triển khai nội bộ của engine.

1. [Godot 4.4: Animation](https://docs.godotengine.org/en/4.4/classes/class_animation.html) — tài nguyên hoạt ảnh, `length`, `loop_mode`, các chế độ không lặp/lặp/qua lại và quan hệ với khóa.
2. [Godot 4.4: AnimationPlayer](https://docs.godotengine.org/en/4.4/classes/class_animationplayer.html) — tốc độ hiệu lực, pause, play, điểm bắt đầu, queue và ngữ nghĩa seek.
3. [Unity 6000.0: AnimationClip.length](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/animationclip/length) — độ dài clip theo giây.
4. [Unity 6000.0: AnimationClip.frameRate](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/animationclip/framerate) — nhịp lấy mẫu khóa và liên hệ với dữ liệu tạo ở công cụ tác giả.
5. [Unity 6000.0: AnimatorStateInfo.normalizedTime](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/animatorstateinfo/normalizedtime) — tiến trình state và phần đếm lượt lặp; phân biệt với tỷ lệ cục bộ của ví dụ.
6. [Khronos: glTF 2.0 Specification, Animation Samplers](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#animation-samplers) — timestamp theo giây, thứ tự tăng nghiêm ngặt và các phương pháp nội suy của định dạng trao đổi.
