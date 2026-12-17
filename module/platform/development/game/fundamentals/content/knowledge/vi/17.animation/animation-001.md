# Hoạt ảnh theo khung hình, thuộc tính và bộ xương

> **Trọng tâm bài học:** Phân biệt dữ liệu ảnh, track thuộc tính và tư thế khớp để chọn đúng biểu diễn, rồi kiểm chứng kết quả bằng thời gian và tọa độ cụ thể. **Nguyên tắc cốt lõi:** Tách đồng hồ, phép lấy mẫu và bước áp dụng; mọi giá trị phải có đơn vị, không gian và chủ sở hữu rõ ràng trước khi được đưa tới renderer.

## Mục tiêu học tập

- Phân biệt thay ảnh rời rạc với lấy mẫu một thuộc tính và đánh giá một bộ xương.
- Tính đúng chỉ số ảnh theo thời gian, kể cả tại biên giữa hai ảnh và ở cuối clip.
- Nội suy một track số, giải thích khi nào dùng STEP, khi nào dùng LINEAR.
- Tính phép biến đổi cha–con và phân biệt tọa độ local, model và world.
- Dùng tư thế bind cùng trọng số để kiểm tra một phép skinning đơn giản.
- Chọn cách biểu diễn cho một nguyên mẫu, nêu chi phí và giới hạn thay vì chỉ nhìn độ mượt.

## 1. Bối cảnh, phạm vi và kiến thức đầu vào

Một chiếc đèn hoa giấy trong khu vườn có thể nháy mắt bằng cách đổi ảnh, mở nắp bằng cách thay góc quay và vẫy hai cánh nhờ một chuỗi khớp. Cả ba đều là hoạt ảnh, nhưng chúng không lưu cùng một loại dữ liệu và không mắc cùng một loại lỗi.

Điểm xuất phát hữu ích không phải “cách nào hiện đại hơn”, mà là: **tại thời điểm này, hệ thống cần tạo ra ảnh nào, giá trị thuộc tính nào hay tư thế nào?** Khi trả lời được câu hỏi đó, ta mới chọn biểu diễn và đường đưa kết quả đến renderer.

Bài này dùng mô hình 2D để làm rõ thời gian, phép biến đổi và skinning bằng số kiểm tra được. Các ý tưởng chuyển được sang 3D, nhưng ví dụ không thay thế bộ nạp glTF, hệ hoạt ảnh của engine hay phép kiểm tra hình ảnh trên thiết bị thật.

Cần biết biến, mảng, hàm, vòng lặp, radian và tọa độ 2D. Phần ma trận có công thức kèm ví dụ; chưa cần biết shader. Để chạy phần thực hành, chỉ cần một môi trường Node.js có JavaScript hiện đại. Không cần thư viện, hình ảnh, truy cập mạng hay GPU.

## 2. Ba cách biểu diễn, một câu hỏi chung

Gọi \(t\) là thời gian tính bằng giây trên clip. Mỗi cách biểu diễn trả lời một phiên bản của câu hỏi “trạng thái trình bày ở \(t\) là gì?”:

| Biểu diễn | Dữ liệu được lưu | Kết quả sau lấy mẫu | Việc renderer còn phải làm |
|---|---|---|---|
| Theo khung hình ảnh | Dãy ảnh và thời gian giữ mỗi ảnh | Ảnh hoặc ô atlas đang dùng | Vẽ sprite với UV, pivot và transform đúng |
| Theo thuộc tính | Các cặp thời gian–giá trị và cách nội suy | Vị trí, góc, độ mờ hoặc thuộc tính được hỗ trợ | Áp giá trị vào đối tượng rồi vẽ |
| Theo bộ xương | Cây khớp, tư thế tham chiếu, các track của khớp; có thể thêm mesh và trọng số | Tư thế khớp; sau skinning là vị trí đỉnh bị biến dạng | Vẽ các mảnh gắn cứng hoặc mesh đã biến dạng |

“Khung hình” có hai nghĩa dễ lẫn:

1. **Ảnh trong clip**: chẳng hạn bốn hình vẽ của một lần nháy mắt.
2. **Khung hình hiển thị**: lần màn hình được dựng và trình bày.

Màn hình dựng 144 lần mỗi giây không biến bộ bốn ảnh thành 144 hình vẽ khác nhau. Nó có thể hiển thị lại cùng một ảnh nhiều lần. Ngược lại, một track ba key có thể tạo ra nhiều giá trị trung gian nếu có phép nội suy thích hợp.

Các cách biểu diễn cũng không loại trừ nhau. Một nhân vật có thể dùng skeleton cho thân, sprite cho nét mặt và track thuộc tính cho độ sáng của chiếc đèn đang cầm. Skeleton thường được điều khiển bởi chính các track thuộc tính của khớp; “skeletal” bổ sung cấu trúc và cách biến dạng, không thay thế khái niệm thời gian hay keyframe. Hệ animation của Three.js minh họa cách clip gom các track có đích khác nhau vào cùng một hệ phát. [Three.js: Animation System](https://threejs.org/manual/pages/animation-system.html).

## 3. Thời gian là hợp đồng chung

### 3.1. Tách đồng hồ khỏi thao tác lấy mẫu

Nên phân biệt ba việc:

- **Đồng hồ clip** xác định clip đã đi đến thời điểm nào.
- **Bộ lấy mẫu** dùng thời điểm đó để tìm ảnh hoặc giá trị.
- **Bộ áp dụng** đưa kết quả vào các thuộc tính trình bày.

Trong ví dụ, `evaluate(0.5)` luôn trả cùng kết quả với cùng dữ liệu. Nó không tự cộng thời gian, không đổi trạng thái trò chơi và không phát âm thanh. Sự tách biệt này giúp tua đến một thời điểm để kiểm tra lỗi mà không cần chạy lại mọi khung hình trước đó.

Nếu chương trình tăng `frameIndex++` mỗi lần vẽ, máy dựng nhanh hơn sẽ phát nhanh hơn. Nếu chương trình tính chỉ số từ thời gian clip, thay đổi nhịp vẽ không đổi thời lượng được thiết kế. Tuy vậy, khung hình bị bỏ vẫn có thể làm người xem không thấy một tư thế ngắn. Đúng thời gian không đồng nghĩa bảo đảm mọi ảnh đều đã được trình bày.

Trên web, callback của `requestAnimationFrame` có timestamp; cần dựa vào thời gian thay vì giả định mỗi callback tương đương một khoảng cố định. Callback có thể bị giảm hoặc ngừng ở trang nền. [MDN: Window.requestAnimationFrame](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame).

### 3.2. Quy ước của mô hình thực hành

Để bài toán không phụ thuộc engine, ta chọn:

- Thời gian đầu vào hữu hạn và không âm.
- Thời lượng clip \(D>0\).
- Chế độ lặp: \(t_c=t\bmod D\), nên \(t_c\in[0,D)\).
- Chế độ không lặp: \(t_c=\min(t,D)\), giữ trạng thái cuối.
- Track giữ key đầu trước thời điểm key đầu và giữ key cuối sau key cuối.
- Key có thời gian tăng nghiêm ngặt; hai key cùng timestamp bị từ chối.
- Ví dụ không hỗ trợ chạy ngược, tốc độ âm, ping-pong hay bù trễ mạng.

Đây là **chính sách của bài**, không phải quy định bắt buộc của mọi engine hay file asset. Đặc biệt, dữ liệu animation trong glTF không tự quy định runtime phải phát lặp, tự chạy hay tổ chức đồng hồ như thế nào. [Khronos: glTF 2.0, Animations](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#animations).

Tại \(t=D\), hai chế độ có chủ ý khác nhau: lặp trở về đầu, không lặp giữ cuối. Không “sửa” khác biệt này bằng một epsilon tùy ý. Hãy định nghĩa khoảng thời gian và kiểm thử đúng điểm biên.

### 3.3. Tạm dừng không nên làm biến mất ý nghĩa của thời gian

Trò chơi có thể có đồng hồ mô phỏng bị dừng khi mở menu, trong khi hoạt ảnh của menu vẫn chạy. Chọn nguồn thời gian theo chủ sở hữu:

- Nhân vật trong thế giới thường theo đồng hồ mô phỏng hoặc presentation gắn với mô phỏng.
- Hiệu ứng giao diện có thể theo đồng hồ giao diện.
- Công cụ xem asset nên cho phép đặt thời gian trực tiếp.

Không lấy thời gian thực tuyệt đối làm giải pháp cho mọi đối tượng. Khi người chơi tạm dừng, vấn đề không phải animation “không cập nhật” mà là đồng hồ nào phải dừng.

## 4. Hoạt ảnh theo khung hình ảnh

### 4.1. Chọn ảnh thay vì biến dạng ảnh

Mỗi ảnh đã chứa tư thế hoàn chỉnh. Họa sĩ có thể thay hình dáng, nét viền, phối cảnh và biểu cảm giữa hai ảnh mà runtime không cần hiểu các bộ phận bên trong.

Với \(N\) ảnh có thời lượng bằng nhau và clip dài \(D\):

\[
i=\min\left(N-1,\left\lfloor \frac{t_c}{D}N\right\rfloor\right).
\]

Phép `min` xử lý đầu cuối của chế độ không lặp, vì khi \(t_c=D\), biểu thức trong `floor` cho ra \(N\). Chỉ số hợp lệ vẫn phải thuộc \(0,\dots,N-1\).

Ví dụ bốn ảnh trong một giây:

| Khoảng thời gian khi lặp | Chỉ số |
|---|---:|
| \(0\le t_c<0.25\) | 0 |
| \(0.25\le t_c<0.5\) | 1 |
| \(0.5\le t_c<0.75\) | 2 |
| \(0.75\le t_c<1\) | 3 |

Đúng \(0.25\) giây dùng ảnh 1. Đúng 1 giây dùng ảnh 0 khi lặp. Nếu giữ clip cuối thay vì lặp, từ 1 giây trở đi dùng ảnh 3.

### 4.2. Ảnh riêng và atlas là hai cách đóng gói

Một sprite sheet/atlas đặt nhiều ảnh vào một texture. Với lưới đều, `columns` cột và ô có kích thước \(w\times h\), góc trên-trái của ô \(i\) là:

\[
x=(i\bmod columns)w,\qquad
y=\left\lfloor i/columns\right\rfloor h.
\]

Công thức chỉ đúng cho lưới đều, chưa có padding hay ảnh đã cắt gọn. Atlas đóng gói không đều cần rectangle và offset riêng cho từng ảnh. Godot hỗ trợ cả dãy ảnh riêng lẫn sprite sheet; đó là lựa chọn tài nguyên, không phải hai loại chuyển động khác nhau. [Godot: 2D sprite animation](https://docs.godotengine.org/en/stable/tutorials/2d/2d_sprite_animation.html).

Ba lỗi tài nguyên thường bị hiểu nhầm thành lỗi thời gian:

- **Pivot không nhất quán**: bàn chân hoặc điểm bám nhảy dù vật thể không di chuyển.
- **Ảnh bị cắt gọn nhưng bỏ offset**: bounding box thay đổi kéo cả hình sang bên.
- **UV sát ô bên cạnh**: lọc texture lấy lẫn màu của ảnh khác, nhất là khi thu nhỏ.

Cần xem sprite ở nền sáng, tối và mức zoom dự kiến. Với pixel art, chọn sampling và cách căn pixel có chủ ý; không coi “làm mượt texture” là cải tiến mặc định.

### 4.3. Nhịp giữ ảnh cũng là dữ liệu

Không phải động tác nào cũng cần số ảnh mỗi giây đồng đều. Giữ một tư thế lâu hơn có thể làm cử chỉ dễ đọc. Với thời lượng ảnh \(d_0,\dots,d_{N-1}>0\), chọn ảnh đầu tiên có tổng tích lũy lớn hơn \(t_c\).

Bài thực hành chính dùng thời lượng đều để dễ đối chiếu. Bài tập cuối tách riêng thời lượng không đều. Dù cách nào, phải xử lý một bước thời gian nhảy qua nhiều ảnh bằng việc tìm lại ảnh đúng, không chỉ tăng một ảnh duy nhất.

### 4.4. Khi nào cách này đáng chọn?

Phù hợp khi nét vẽ giữa các tư thế là phần quan trọng của phong cách, số hướng nhìn ít và dung lượng texture chấp nhận được. Không phù hợp chỉ vì “làm 2D”: đối tượng 2D có thể rất hợp với khớp hoặc track transform.

Ước tính thô cho bốn ảnh \(32\times48\), RGBA8 chưa nén:

\[
4\times32\times48\times4=24576\text{ byte}=24\text{ KiB}.
\]

Con số không gồm padding, mipmap, metadata, nén GPU, nhân bản tài nguyên hay chi phí runtime khác. Nó cũng không chứng minh clip sprite luôn nặng hơn skeleton: một mesh, texture lớn và nhiều khớp có thể tốn hơn bộ bốn ảnh rất nhiều.

## 5. Hoạt ảnh theo thuộc tính và keyframe

### 5.1. Track là dãy mẫu có đích rõ ràng

Một track ghi thời điểm cùng giá trị của **một thuộc tính đã xác định**. Ví dụ nắp đèn:

| Thời gian (s) | Góc mở (độ) |
|---:|---:|
| 0 | 0 |
| 0.5 | 90 |
| 1 | 0 |

Clip có thể chứa nhiều track: góc nắp, vị trí tay cầm và độ sáng. Nhưng đích binding phải rõ: `lid.angle` khác với `lampRoot.rotation`. Một track đẹp nhưng trỏ sai node vẫn là lỗi dữ liệu. Tài liệu `KeyframeTrack` của Three.js mô tả cấu trúc chuỗi thời gian–giá trị gắn với một thuộc tính. [Three.js: KeyframeTrack](https://threejs.org/docs/pages/KeyframeTrack.html).

Cần ghi đơn vị và không gian trong hợp đồng: góc là độ hay radian, vị trí là local hay world, độ mờ có miền nào. “Ba số” chưa đủ để biết đó là RGB, vị trí hay scale.

### 5.2. STEP và LINEAR không thể đổi tùy tiện

Với hai key \((t_a,a)\), \((t_b,b)\), \(t_b>t_a\):

\[
u=\frac{t-t_a}{t_b-t_a}.
\]

Nội suy tuyến tính:

\[
v(t)=(1-u)a+ub.
\]

Tại \(t=0.25\) của bảng nắp đèn, \(u=0.5\), nên góc bằng \(45^\circ\).

STEP giữ giá trị key bên trái cho đến key kế tiếp. Tại đúng key mới, nó nhận giá trị mới. STEP phù hợp cho chỉ số ảnh, cờ bật/tắt hoặc đổi trạng thái rời rạc. Lấy trung bình chỉ số ảnh 0 và 1 rồi được 0.5 không có ý nghĩa nếu renderer chỉ nhận ảnh nguyên.

LINEAR cho số và vector có ý nghĩa nội suy. Nó liên tục về giá trị giữa hai key nhưng vận tốc có thể đổi đột ngột tại key. “Liên tục” không đồng nghĩa “êm ở mọi bậc đạo hàm”.

### 5.3. Easing thay đường thời gian, không tạo thêm nội dung

Có thể dùng \(e(u)=3u^2-2u^3\) rồi tính \(a+(b-a)e(u)\). Hàm này cho đạo hàm theo \(u\) bằng 0 tại hai đầu đoạn; nó làm nắp khởi hành và dừng êm hơn trong mô hình này.

Tuy nhiên, áp easing độc lập cho từng đoạn sẽ làm vật thể dừng tại mọi key. Đó có thể là lựa chọn nghệ thuật sai khi vật cần đi xuyên qua các điểm trung gian. Đường cong có tiếp tuyến riêng giải quyết bài toán khác với việc chỉ đổi một nút “smooth”.

Bài thực hành chỉ cài STEP và LINEAR. Không được nhận dữ liệu cubic rồi xử lý như tuyến tính mà không báo. Nếu dùng dữ liệu có tiếp tuyến từ một định dạng, phải theo đúng quy ước tiếp tuyến và đơn vị thời gian của định dạng đó.

### 5.4. Góc quay cần biết đường đi

Nội suy trực tiếp \(170^\circ\) tới \(-170^\circ\) qua giá trị 0 tạo đường quay dài \(340^\circ\). Nếu ý định là đường ngắn, chênh lệch cần được đưa về khoảng góc thích hợp; ở giữa sẽ đi qua \(180^\circ\).

Nhưng nội suy đường ngắn cũng không luôn đúng. Track \(0^\circ\rightarrow360^\circ\) có thể yêu cầu một vòng quay đầy đủ. Nếu tự rút góc về đường ngắn nhất, hai đầu giống nhau và mất chuyển động. Phải phân biệt:

- **Hướng quay/tư thế**: thường muốn đường ngắn giữa hai hướng.
- **Số vòng đã quay**: cần góc chưa quấn hoặc dữ liệu trung gian giữ ý định số vòng.

Trong 3D, không thay quy tắc quay bằng nội suy riêng từng góc Euler một cách máy móc. Hệ quaternion có cách nội suy phù hợp và yêu cầu chuẩn hóa. Ví dụ của bài chỉ quay trên một mặt phẳng; hàm `mixAngle` không phải nội suy quaternion.

## 6. Bộ xương: từ cây khớp tới tư thế

### 6.1. Xương, khớp và rig

Trong bài này:

- **Khớp/joint** là một node có phép biến đổi local so với cha.
- **Bộ xương/skeleton** là cấu trúc các khớp cùng quan hệ cha–con.
- **Tư thế/pose** là tập giá trị transform của các khớp tại một thời điểm.
- **Rig tác giả** có thể thêm điều khiển và ràng buộc để người làm nội dung thao tác dễ hơn. Không phải mọi điều khiển đó đều được mang nguyên sang runtime.

Một hình xương dài vẽ trong editor chủ yếu giúp quan sát quan hệ giữa các khớp. Không suy ra collider, khối lượng hay vùng tương tác từ độ dài hình minh họa đó.

Hai cách dựng hình phổ biến từ cùng tư thế:

1. Gắn từng mảnh ảnh/mesh cứng vào khớp. Mỗi mảnh đi theo một transform.
2. Dùng mesh có đỉnh nhận ảnh hưởng từ nhiều khớp. Runtime tính vị trí đỉnh qua skinning.

Cách thứ nhất không cần trọng số đa khớp. Cách thứ hai có thể uốn vùng nối nhưng đòi hỏi mesh, tư thế bind và trọng số đúng. Skeleton không bắt buộc phải là mô hình 3D; một con rối 2D cũng dùng quan hệ cha–con.

### 6.2. Local không phải world

Dùng vector cột và ma trận nhân từ phải sang trái. Với khớp \(j\), local transform \(L_j\), global trong không gian model \(G_j\):

\[
G_j=
\begin{cases}
L_j,&j\text{ là gốc},\\
G_{parent(j)}L_j,&j\text{ có cha}.
\end{cases}
\]

Nếu toàn bộ nhân vật có transform world \(W\), điểm local của khớp đi ra thế giới bằng \(WG_jp\).

Trong code:

- Trục \(x\) hướng phải, \(y\) hướng lên.
- Chiều dài dùng đơn vị model, không phải pixel.
- Góc dương quay ngược chiều kim đồng hồ, đơn vị radian.
- Mảng ma trận affine `[a,b,c,d,tx,ty]` biểu diễn \(x'=ax+cy+tx,\ y'=bx+dy+ty\).
- `mul(A,B)` có nghĩa \(AB\): áp B trước, rồi A.
- Mỗi khớp được lưu sau cha để có thể tính theo một lượt.

Đổi thứ tự nhân không phải thay đổi cách ghi cho đẹp. `T(1,0)R(90°)` quay quanh gốc local rồi đặt khớp tại (1,0); `R(90°)T(1,0)` còn quay luôn vị trí đó quanh cha.

### 6.3. Một ví dụ cha–con bằng tay

Cánh đèn gồm khớp gốc và khớp con cách gốc một đơn vị:

- Khớp gốc quay \(90^\circ\).
- Khớp con có local translation \((1,0)\) và local rotation \(90^\circ\).

Gốc của khớp con trong model là \((0,1)\), không phải \((1,0)\). Hướng của khớp con trong model đã quay tổng cộng \(180^\circ\). Điểm cách khớp con một đơn vị trên trục x local trở thành \((-1,1)\).

Nếu cả đèn được đặt bằng \(W=T(10,0)\), điểm world là \((9,1)\). Việc dời đèn trong vườn không yêu cầu sửa mọi key của cánh.

Đây cũng là cách tạo điểm gắn đồ vật: vị trí đầu cánh, móc đèn hay nhãn tên lấy từ transform khớp và một offset local. Đừng sao chép số góc của riêng khớp con rồi bỏ qua transform cha.

## 7. Skinning và vai trò của tư thế bind

### 7.1. Chuyển động khớp chưa đủ làm mesh biến dạng

Mesh được tạo ở một tư thế tham chiếu gọi là **bind pose**. Điểm đỉnh được lưu trong không gian model của mesh ở tư thế đó. Tại runtime, muốn một khớp tác động lên đỉnh, ta cần đưa đỉnh về không gian phù hợp của khớp ở bind pose trước, rồi đưa nó theo khớp hiện tại.

Trong mô hình giản lược của bài:

- Mesh và skeleton cùng không gian model tham chiếu.
- \(B_j\) là global transform của khớp ở bind pose.
- \(G_j(t)\) là global transform của khớp ở thời điểm \(t\).
- Ma trận skin của khớp: \(S_j(t)=G_j(t)B_j^{-1}\).

Nếu \(p_b\) là điểm trong mesh bind và chỉ theo khớp \(j\):

\[
p_{world}=W\,S_j(t)\,p_b.
\]

Ở bind pose, \(G_j=B_j\), nên \(S_j=I\). Đó là kiểm tra mạnh: **bật skinning ở bind pose không được tự làm mesh đổi hình**, trong đúng hợp đồng không gian trên.

Dữ liệu skin của glTF dùng danh sách joint cùng inverse bind matrix. Khi tích hợp asset thật, phải xét thêm không gian node mesh và quy ước của engine; không chép nguyên công thức rút gọn của bài vào shader với world transform bất kỳ. [Khronos: Skins tutorial](https://github.khronos.org/glTF-Tutorials/gltfTutorial/gltfTutorial_020_Skins.html).

### 7.2. Vì sao cần nghịch đảo bind?

Ở bind pose của ví dụ:

- \(B_0=I\).
- \(B_1=T(1,0)\), nên \(B_1^{-1}=T(-1,0)\).
- Đỉnh \(p_b=(2,0)\) cách gốc khớp con một đơn vị.

Nếu dùng \(G_1p_b\) ngay ở bind pose, nó thành \((3,0)\): phần dịch một đơn vị bị áp thừa. Nếu dùng \(G_1B_1^{-1}p_b\), nó vẫn là \((2,0)\).

Nghịch đảo bind không phải bản vá “trừ vị trí xương”. Nó là một phép đổi không gian đầy đủ, có cả quay và các thành phần khác theo dữ liệu. Code chỉ cài nghịch đảo cho phép biến đổi cứng 2D gồm tịnh tiến và quay; nếu có scale, nó báo lỗi thay vì trả kết quả có vẻ hợp lý nhưng sai.

### 7.3. Nhiều khớp ảnh hưởng cùng một đỉnh

Linear Blend Skinning của mô hình:

\[
p_{model}(t)=\sum_k w_k S_{j_k}(t)p_b,
\qquad w_k\ge0,\qquad \sum_kw_k=1.
\]

Sau đó mới áp \(W\). Các trọng số là mức ảnh hưởng của khớp lên đỉnh, không phải trọng lượng vật lý của nhân vật.

Tại nửa clip, ví dụ cho:

- \(S_0p_b=(0,2)\).
- \(S_1p_b=(-1,1)\).
- Trọng số 0.5/0.5 tạo \((-0.5,1.5)\) trong model.
- Sau \(W=T(10,0)\), điểm thành \((9.5,1.5)\).

Đỉnh pha trộn không bắt buộc nằm trên độ dài cứng của một xương. Phép lấy trung bình tuyến tính có thể làm vùng nối co lại hoặc méo khi quay lớn. Chỉnh trọng số, topology hoặc kỹ thuật biến dạng có thể cần thiết; thêm nhiều khớp một cách mù quáng không bảo đảm hết lỗi.

Với dữ liệu lượng tử hóa, tổng trọng số có thể lệch rất nhỏ. Code chấp nhận sai số đến \(10^{-8}\), sau đó chia lại cho tổng để bỏ sai số nhỏ đó. Tổng 0, trọng số âm, tổng lệch lớn và chỉ số joint không tồn tại đều bị từ chối. Quy trình nhập asset thật nên có chính sách sửa lỗi được ghi nhận; không âm thầm “cứu” mọi dữ liệu hỏng tại mỗi lần vẽ.

## 8. Một đường dữ liệu có thể kiểm tra

Sơ đồ dưới đây mô tả nguyên mẫu của bài. Việc chọn clip, chuyển trạng thái và blend nhiều clip là tầng điều phối khác, không được cài trong ví dụ này.

```mermaid
flowchart TD
    A["Đồng hồ clip, thời gian giây"] --> B["Áp chính sách lặp hoặc giữ cuối"]
    B --> C["Chọn ảnh rời rạc"]
    B --> D["Lấy mẫu track thuộc tính"]
    B --> E["Lấy mẫu local transform của khớp"]
    E --> F["Tính global cha trước, con sau"]
    F --> G["Nhân inverse bind để tạo palette"]
    G --> H["Gắn cứng hoặc skin đỉnh bằng trọng số"]
    C --> I["Áp vào đối tượng trình bày"]
    D --> I
    H --> I
    I --> J["Áp world transform và dựng hình"]
    B --> K["Từ chối thời gian hoặc dữ liệu không hợp lệ"]
```

Tại mỗi ranh giới, nên quan sát được một loại dữ liệu: thời gian, chỉ số ảnh, giá trị track, local pose, global pose, palette, rồi điểm cuối. Nếu chỉ nhìn ảnh cuối, rất khó biết lỗi nằm ở key, thứ tự nhân, binding hay tài nguyên.

Các engine có thể tổ chức những bước này khác nhau và tối ưu chúng thành các giai đoạn CPU/GPU riêng. Godot, chẳng hạn, phân biệt property track, các track transform 3D và track blend shape; không phải mọi thuộc tính đều có cùng đường xử lý. [Godot: Animation Track types](https://docs.godotengine.org/en/stable/tutorials/animation/animation_track_types.html).

## 9. Sản phẩm mẫu: chiếc đèn hoa giấy

### 9.1. Đề bài và dữ liệu

Ta muốn một vật trang trí vừa nháy mặt, mở nắp, vừa vẫy cánh chào khách trong khu vườn. Không có nội dung bạo lực hay logic tương tác nguy hiểm.

Ba chuyển động độc lập dùng cùng clip dài một giây:

| Phần | Biểu diễn | Dữ liệu |
|---|---|---|
| Mặt đèn | Bốn ảnh trong atlas 2 cột | Mỗi ảnh giữ 0.25 giây; ô \(32\times48\) pixel |
| Nắp đèn | Một track góc | 0° ở 0 s, 90° ở 0.5 s, 0° ở 1 s |
| Cánh hai khớp | Hai track quay local | Cả hai từ 0 tới \(\pi/2\) ở 0.5 s rồi về 0 ở 1 s |

Skeleton bind có cha `[-1, 0]`. Khớp gốc là identity, khớp con dịch một đơn vị theo x. Điểm thử bind là \((2,0)\). Cả đèn có world transform \(T(10,0)\).

Đầu ra cần quan sát là chỉ số ảnh, góc nắp, tọa độ world của điểm gắn cứng theo khớp con và của điểm pha trộn 0.5/0.5. Đây là bảng dữ liệu số cho bộ dựng hình, không phải một đoạn phim đã render.

### 9.2. Tại sao tổ chức như vậy?

- **Mặt đổi ảnh** để giữ quyền vẽ lại nét hoàn chỉnh. Nội suy chỉ số ảnh không tạo thêm biểu cảm.
- **Nắp dùng một góc** vì nó là vật cứng quay quanh bản lề; dựng skeleton riêng cho một bản lề không có lợi trong nguyên mẫu này.
- **Cánh dùng khớp** để thay một góc local mà phần con vẫn đi theo cha. Mesh có thể gắn cứng hoặc thử skin vùng nối.
- **Cùng một đồng hồ** để bảng đối chiếu có một mốc thời gian duy nhất. Đây là lựa chọn của ca thử, không bắt mọi bộ phận trong trò chơi phải chung clip.
- **World transform nằm ngoài pose** để đặt nhiều chiếc đèn ở các vị trí khác nhau mà không sao chép keyframe.
- **Lấy mẫu thuần túy** để kiểm tra bind pose, biên thời gian và nhịp vẽ bằng số trước khi tìm lỗi hình ảnh.

Ngoại lệ cần được nhìn nhận: atlas thiếu ảnh là lỗi tài nguyên; key trùng thời gian là lỗi dữ liệu; bộ xương chưa sắp cha trước con là lỗi định dạng của mẫu; scale không được hỗ trợ là lỗi hợp đồng. Không trường hợp nào nên bị biến thành một góc quay mặc định mà không báo.

### 9.3. Chương trình tự chứa

Lưu phần JavaScript dưới đây vào một file như `animation-basics.js` trên máy học tập rồi chạy `node animation-basics.js`. Chương trình không tải asset hoặc cài package. Ma trận 2D chỉ phục vụ minh họa hình học, không tuyên bố là bộ nạp hay runtime chuẩn glTF.

```javascript
"use strict";

let checks = 0;
function check(ok, message) {
  checks++;
  if (!ok) throw new Error(message);
}
function near(a, b, message, eps = 1e-9) {
  check(Number.isFinite(a) && Number.isFinite(b) &&
    Math.abs(a - b) <= eps, message + ": " + a + " != " + b);
}
function throws(fn, message) {
  let failed = false;
  try { fn(); } catch { failed = true; }
  check(failed, message);
}
function finite(x, name) {
  if (!Number.isFinite(x)) throw new Error(name + " must be finite");
}
function localTime(t, duration, loop) {
  finite(t, "time");
  finite(duration, "duration");
  if (t < 0 || duration <= 0 || typeof loop !== "boolean") {
    throw new Error("invalid clip clock");
  }
  return loop ? t % duration : Math.min(t, duration);
}
function validateTrack(track) {
  if (!Array.isArray(track) || track.length === 0) {
    throw new Error("empty track");
  }
  track.forEach((key, i) => {
    if (!Array.isArray(key) || key.length !== 2) {
      throw new Error("key must be [seconds, value]");
    }
    key.forEach((v) => finite(v, "key"));
    if (key[0] < 0 || (i > 0 && key[0] <= track[i - 1][0])) {
      throw new Error("key times must increase strictly");
    }
  });
}
function mixLinear(a, b, u) { return a + (b - a) * u; }
function mixAngle(a, b, u) {
  const delta = Math.atan2(Math.sin(b - a), Math.cos(b - a));
  return a + delta * u;
}
function sample(track, time, mode = "LINEAR", mix = mixLinear) {
  // This teaching sampler validates on every call, not just on import.
  validateTrack(track);
  finite(time, "sample time");
  if (mode !== "STEP" && mode !== "LINEAR") {
    throw new Error("unsupported interpolation");
  }
  if (time <= track[0][0]) return track[0][1];
  const last = track[track.length - 1];
  if (time >= last[0]) return last[1];
  let i = 0;
  while (time >= track[i + 1][0]) i++;
  const [ta, a] = track[i];
  const [tb, b] = track[i + 1];
  return mode === "STEP" ? a : mix(a, b, (time - ta) / (tb - ta));
}
function spriteFrame(time, duration, count, loop) {
  if (!Number.isInteger(count) || count <= 0) {
    throw new Error("invalid frame count");
  }
  const t = localTime(time, duration, loop);
  return Math.min(count - 1, Math.floor(t / duration * count));
}
function atlasRect(frame, count, columns, width, height) {
  if (![frame, count, columns, width, height].every(Number.isInteger) ||
      count < 1 || columns < 1 || width < 1 || height < 1 ||
      frame < 0 || frame >= count) {
    throw new Error("invalid atlas layout");
  }
  return {
    x: frame % columns * width,
    y: Math.floor(frame / columns) * height,
    width, height
  };
}

// Column-vector affine matrices: [a,b,c,d,tx,ty].
const I = () => [1, 0, 0, 1, 0, 0];
function validMatrix(m) {
  if (!Array.isArray(m) || m.length !== 6 || !m.every(Number.isFinite)) {
    throw new Error("invalid matrix");
  }
}
function tr(x, y, angle) {
  [x, y, angle].forEach((v) => finite(v, "transform"));
  const c = Math.cos(angle), s = Math.sin(angle);
  return [c, s, -s, c, x, y];
}
function mul(a, b) {
  validMatrix(a); validMatrix(b);
  return [
    a[0]*b[0] + a[2]*b[1],
    a[1]*b[0] + a[3]*b[1],
    a[0]*b[2] + a[2]*b[3],
    a[1]*b[2] + a[3]*b[3],
    a[0]*b[4] + a[2]*b[5] + a[4],
    a[1]*b[4] + a[3]*b[5] + a[5]
  ];
}
function point(m, p) {
  validMatrix(m);
  if (!Array.isArray(p) || p.length !== 2 || !p.every(Number.isFinite)) {
    throw new Error("invalid point");
  }
  return [m[0]*p[0] + m[2]*p[1] + m[4],
          m[1]*p[0] + m[3]*p[1] + m[5]];
}
function inverseRigid(m) {
  validMatrix(m);
  const [a,b,c,d,x,y] = m;
  if (Math.abs(a*a + b*b - 1) > 1e-9 ||
      Math.abs(c*c + d*d - 1) > 1e-9 ||
      Math.abs(a*c + b*d) > 1e-9 ||
      Math.abs(a*d - b*c - 1) > 1e-9) {
    throw new Error("inverseRigid accepts translation/rotation only");
  }
  return [a, c, b, d, -(a*x + b*y), -(c*x + d*y)];
}
function globals(parents, locals) {
  if (!Array.isArray(parents) || parents.length !== locals.length) {
    throw new Error("skeleton length mismatch");
  }
  const out = [];
  for (let i = 0; i < parents.length; i++) {
    const parent = parents[i];
    if (!Number.isInteger(parent) || parent < -1 || parent >= i) {
      throw new Error("parents must precede children");
    }
    validMatrix(locals[i]);
    out.push(parent === -1 ? locals[i].slice() : mul(out[parent], locals[i]));
  }
  return out;
}
function paletteOf(globalPose, inverseBind) {
  if (globalPose.length !== inverseBind.length) {
    throw new Error("palette length mismatch");
  }
  return globalPose.map((g, j) => mul(g, inverseBind[j]));
}
function skin(p, joints, weights, palette) {
  if (!Array.isArray(joints) || !Array.isArray(weights) ||
      joints.length === 0 || joints.length !== weights.length) {
    throw new Error("invalid influences");
  }
  let sum = 0;
  weights.forEach((w, k) => {
    if (!Number.isFinite(w) || w < 0 || !Number.isInteger(joints[k]) ||
        joints[k] < 0 || joints[k] >= palette.length) {
      throw new Error("invalid influence");
    }
    sum += w;
  });
  if (Math.abs(sum - 1) > 1e-8) throw new Error("weights must sum to one");
  const out = [0, 0];
  weights.forEach((w, k) => {
    const q = point(palette[joints[k]], p);
    out[0] += q[0] * (w / sum);
    out[1] += q[1] * (w / sum);
  });
  return out;
}

const duration = 1;
const parents = [-1, 0];
const bindGlobal = globals(parents, [I(), tr(1, 0, 0)]);
const inverseBind = bindGlobal.map(inverseRigid);
const lid = [[0, 0], [0.5, 90], [1, 0]]; // degrees
const rootAngle = [[0, 0], [0.5, Math.PI / 2], [1, 0]]; // radians
const elbowAngle = [[0, 0], [0.5, Math.PI / 2], [1, 0]];
const entityWorld = tr(10, 0, 0);
const bindPoint = [2, 0];

function evaluate(time, loop = true) {
  const t = localTime(time, duration, loop);
  const pose = globals(parents, [
    tr(0, 0, sample(rootAngle, t, "LINEAR", mixAngle)),
    tr(1, 0, sample(elbowAngle, t, "LINEAR", mixAngle))
  ]);
  const palette = paletteOf(pose, inverseBind);
  return {
    frame: spriteFrame(time, duration, 4, loop),
    lidDegrees: sample(lid, t),
    rigidTip: point(entityWorld, point(palette[1], bindPoint)),
    blendedTip: point(entityWorld, skin(bindPoint, [0, 1], [0.5, 0.5], palette))
  };
}

function samePoint(a, b, label) {
  near(a[0], b[0], label + ".x");
  near(a[1], b[1], label + ".y");
}
check(spriteFrame(0, 1, 4, true) === 0, "first frame");
check(spriteFrame(0.25, 1, 4, true) === 1, "boundary belongs to next frame");
check(spriteFrame(1, 1, 4, true) === 0, "loop endpoint");
check(spriteFrame(1, 1, 4, false) === 3, "clamped endpoint");
near(sample(lid, 0.25), 45, "linear keyframe");
near(sample(lid, 0.5, "STEP"), 90, "STEP exact key");
near(sample(lid, 0.49, "STEP"), 0, "STEP left interval");
near(sample([[0.2, 7]], 99), 7, "single key");
const h = evaluate(0.5);
samePoint(h.rigidTip, [9, 1], "rigid tip at half");
samePoint(h.blendedTip, [9.5, 1.5], "blended tip at half");
near(h.lidDegrees, 90, "lid at half");
const p0 = paletteOf(bindGlobal, inverseBind);
for (let i = 0; i < 101; i++) {
  const p = [i / 10 - 5, (i % 7) / 3];
  samePoint(skin(p, [0, 1], [0.3, 0.7], p0), p, "bind invariant");
}
for (let i = 0; i < 300; i++) {
  const t = (i + 0.314159) / 300; // deliberately not a sprite boundary
  const a = evaluate(t), b = evaluate(t + 1);
  check(a.frame === b.frame, "periodic sprite");
  near(a.lidDegrees, b.lidDegrees, "periodic property");
  samePoint(a.rigidTip, b.rigidTip, "periodic rigid");
  samePoint(a.blendedTip, b.blendedTip, "periodic skin");
}
function steppedClock(hz, target) {
  let t = 0;
  while (t < target) t = Math.min(target, t + 1 / hz);
  return evaluate(t);
}
for (const hz of [30, 60, 144]) {
  const a = steppedClock(hz, 0.83), b = evaluate(0.83);
  check(a.frame === b.frame, "render cadence independent");
  near(a.lidDegrees, b.lidDegrees, "property cadence independent");
  samePoint(a.blendedTip, b.blendedTip, "pose cadence independent");
}
const rect = atlasRect(3, 4, 2, 32, 48);
check(rect.x === 32 && rect.y === 48, "atlas cell");
const deg = Math.PI / 180;
near(mixAngle(170*deg, -170*deg, 0.5), Math.PI, "short angle path");
near(mixLinear(0, 2*Math.PI, 0.5), Math.PI, "authored full turn");
throws(() => localTime(-1, 1, true), "reject negative clock");
throws(() => localTime(NaN, 1, true), "reject NaN clock");
throws(() => localTime(0, 0, true), "reject zero duration");
throws(() => spriteFrame(0, 1, 0, true), "reject empty sprite");
throws(() => atlasRect(4, 4, 2, 32, 48), "reject invalid frame");
throws(() => sample([[0, 0], [0, 1]], 0), "reject duplicate key");
throws(() => sample([], 0), "reject empty track");
throws(() => globals([1, -1], [I(), I()]), "reject unsorted parent");
throws(() => inverseRigid([2, 0, 0, 1, 0, 0]), "reject unsupported scale");
throws(() => skin(bindPoint, [0, 1], [0.4, 0.4], p0), "reject bad sum");
throws(() => skin(bindPoint, [0], [0], p0), "reject zero weights");
throws(() => skin(bindPoint, [2], [1], p0), "reject unknown joint");
throws(() => skin(bindPoint, [0], [-1], p0), "reject negative weight");

function roundPoint(p) { return p.map((v) => Number(v.toFixed(6))); }
const samples = [0, 0.25, 0.5, 1].map((time) => {
  const x = evaluate(time);
  return {
    time, frame: x.frame, lidDegrees: x.lidDegrees,
    rigidTip: roundPoint(x.rigidTip), blendedTip: roundPoint(x.blendedTip)
  };
});
console.log(JSON.stringify({ checks, samples }, null, 2));

```

### 9.4. Đầu ra và cách đọc

Chương trình hoàn thành 2.043 kiểm tra, rồi in mẫu ở bốn thời điểm. Phần số quan trọng, được làm tròn sáu chữ số thập phân:

| Thời gian (s), chế độ lặp | Ảnh | Nắp (độ) | Điểm gắn cứng world | Điểm skin 0.5/0.5 world |
|---:|---:|---:|---|---|
| 0 | 0 | 0 | (12, 0) | (12, 0) |
| 0.25 | 1 | 45 | (10.707107, 1.707107) | (11.060660, 1.560660) |
| 0.5 | 2 | 90 | (9, 1) | (9.5, 1.5) |
| 1 | 0 | 0 | (12, 0) | (12, 0) |

Ở 0.5 giây, đừng chỉ đối chiếu điểm cuối: xem từng local transform, global transform và palette. Nếu vị trí khớp con đúng nhưng đầu cánh sai, nghi vấn nằm ở cách biến đổi điểm hoặc inverse bind; nếu cả hai sai, kiểm tra trước quan hệ cha–con và đơn vị góc.

Các kiểm tra trong chương trình cố ý gồm những loại khác nhau:

- Giá trị biết trước tại đầu, giữa và cuối.
- Quy tắc tại đúng key và biên ảnh.
- Tính bất biến của bind pose trên 101 điểm.
- Tính tuần hoàn ở 300 thời điểm tránh biên rời rạc.
- Cùng kết quả cuối khi đồng hồ đi qua các bước 30, 60 hoặc 144 Hz.
- Phản hồi đối với dữ liệu không hợp lệ.

Nhịp 30/60/144 Hz ở đây chỉ là cách chia bước đồng hồ bằng số. Test đó **không đo FPS, không chạy màn hình 144 Hz và không kiểm tra độ mượt nhìn thấy**. Tương tự, kiểm tra tọa độ không chứng minh sprite không bị rách viền, mesh không méo hay renderer không áp transform hai lần.

### 9.5. Giới hạn có chủ đích

Chương trình không làm các việc sau:

- Dựng ảnh, tải atlas, kiểm tra UV, shader, alpha hoặc GPU skinning.
- Tự phát âm thanh hoặc các sự kiện khi đi qua một key.
- Blend nhiều clip, chuyển trạng thái hoặc retarget skeleton.
- Nội suy quaternion 3D, cubic spline hoặc biến dạng normal/tangent.
- Hỗ trợ scale, shear, ma trận suy biến hoặc đồ thị xương tùy ý.
- Chứng minh đồng nhất bit trên mọi nền tảng JavaScript.

Phần lớn hàm xác minh dữ liệu lại ở mỗi lần gọi để người học thấy hợp đồng. Một runtime hiệu năng cao thường xác minh dữ liệu khi nhập, cache binding, dùng bộ nhớ tái sử dụng và tìm key bằng chiến lược phù hợp. Không lấy chi phí của bản giáo khoa này làm kết luận về chi phí của animation trong engine.

## 10. Đưa mô hình vào vòng lặp trò chơi và engine

### 10.1. Chọn một chủ sở hữu cho mỗi thuộc tính

Một pipeline tối thiểu cho vật trang trí:

1. Đọc thời gian hợp lệ từ đồng hồ đã chọn.
2. Chọn clip và chính sách phát.
3. Lấy mẫu các track.
4. Ghi vào các thuộc tính trình bày do animation sở hữu.
5. Cập nhật cây transform, skinning và renderer theo vòng đời engine.

Đừng vừa để controller ghi `visualRoot.position`, vừa để track animation ghi cùng thuộc tính ấy mà không có quy tắc kết hợp. Kết quả phụ thuộc thứ tự update, không phải dữ liệu clip.

Một cấu trúc dễ giải thích trong nguyên mẫu là:

- `entityRoot` do logic di chuyển quản lý.
- `visualRoot` là con của nó, chứa offset trình bày.
- Skeleton và sprite đặt bên trong `visualRoot`.
- Animation cánh ghi local joint rotation, không ghi vị trí di chuyển của entity.

Cấu trúc này không phải luật bắt buộc. Chuyển động lấy từ root của clip có thể là thiết kế hợp lệ, nhưng phải chỉ rõ ai trích xuất và ai áp dịch chuyển đó. Nếu cả controller và clip đều đưa nhân vật đi cùng một quãng, hình sẽ trượt hoặc đi gấp đôi.

### 10.2. Dùng engine thì không cài lại toàn bộ bộ phát

Khi chọn Three.js, có thể dùng clip/action/mixer của thư viện thay cho bộ lấy mẫu tự viết. `AnimationMixer` có thời gian theo giây và chức năng đặt thời gian để kiểm tra một mốc. Cần đọc tài liệu đúng phiên bản về cập nhật, time scale và quản lý action, thay vì trộn ví dụ từ nhiều đời API. [Three.js: AnimationMixer](https://threejs.org/docs/pages/AnimationMixer.html).

Khi chọn Godot, có thể ánh xạ sprite vào `AnimatedSprite2D` hoặc sử dụng `AnimationPlayer` cho track. Tuy nhiên, bài này không cung cấp quy trình click từng bước và không khẳng định giao diện phiên bản bất kỳ giống hệt nhau. Giá trị bền vững cần giữ là hợp đồng thời gian, đích thuộc tính và không gian transform.

Trước khi nhập asset có skeleton:

- Xác nhận trục, đơn vị chiều dài và hướng quay của pipeline xuất/nhập.
- Xác nhận tên hoặc đường dẫn binding còn đúng sau khi đổi tên node.
- So tư thế bind trước, sau đó mới phát clip.
- Kiểm tra scale của mesh và skeleton, không chỉ mỗi model root.
- Xác nhận đỉnh có joint hợp lệ và trọng số hợp lệ.
- Kiểm tra engine nhận được những track nào; không suy từ việc mesh hiện đúng ở bind pose rằng mọi animation đã được nhập.

### 10.3. Trình bày không phải sự thật duy nhất của gameplay

Một nụ hoa mở bằng animation có thể báo rằng người chơi đã hoàn tất một việc, nhưng không nên cộng phần thưởng lần nữa chỉ vì renderer hiển thị lại đúng ảnh cuối. Trạng thái hoàn tất thuộc logic trò chơi; animation chỉ thể hiện trạng thái ấy, trừ khi kiến trúc đã xác định rõ quyền sở hữu sự kiện.

Tua clip, lặp clip và gián đoạn clip đều có thể làm cách “nếu bằng ảnh thứ k thì gọi hành động” bị lặp hoặc mất. Bộ lấy mẫu thuần túy không giải quyết sự kiện đi qua khoảng thời gian. Nếu cần sự kiện, phải xử lý khoảng đã đi qua và quy tắc lặp riêng. Đó là lý do ví dụ chỉ in số, không tạo tác động phụ.

## 11. Chọn biểu diễn bằng ràng buộc cụ thể

Đặt câu hỏi theo thứ tự này:

1. Phong cách có đòi mỗi tư thế là một hình vẽ khác hẳn không?
2. Bộ phận là vật cứng, mảnh ghép có khớp hay bề mặt cần biến dạng?
3. Cần bao nhiêu hướng nhìn, trang phục và biến thể?
4. Có phải đổi hình trong quá trình chuyển động không?
5. Ai có khả năng sản xuất, kiểm tra và sửa asset đó?
6. Có ngân sách và công cụ đo texture, CPU, GPU, bộ nhớ như thế nào?

| Tình huống | Lựa chọn mở đầu hợp lý | Điều phải kiểm tra trước khi chốt |
|---|---|---|
| Biểu cảm vẽ tay rất khác ở từng tư thế | Dãy ảnh | Dung lượng theo biến thể, pivot, thời lượng giữ ảnh |
| Nắp hộp hoặc bánh xe cứng | Track thuộc tính transform | Bản lề, đơn vị góc, số vòng quay mong muốn |
| Con rối nhiều mảnh thay trang phục | Khớp và mảnh gắn cứng | Thứ tự lớp, khe hở khi quay, điểm bám |
| Vùng nối cần uốn liên tục | Skeleton và mesh có trọng số | Topology, bind pose, biến dạng ở góc lớn |
| Thay đổi nét mặt phức tạp trong mô hình 3D | Cân nhắc morph target cùng skeleton | Ngân sách và pipeline, không ép mọi nét mặt vào xương |

Morph target là một lựa chọn liên quan nhưng không được cài ở đây: nó lưu các dạng hình học đích và điều khiển mức ảnh hưởng. Không dùng tên “skeletal” để gọi mọi biến dạng chỉ vì chúng xuất hiện trong cùng clip.

Hiệu năng nên được đo theo cảnh thật: nhiều clip ngắn có thể tăng chi phí cập nhật; mesh có nhiều đỉnh và nhiều ảnh hưởng tăng công việc skinning; sprite có thể gây overdraw và dùng texture lớn. Cùng một biểu diễn vẫn có chênh lệch lớn theo batching, culling và cách chia tài nguyên.

Không giảm mức cập nhật animation bằng cách tự ý chậm đồng hồ. Nếu quyết định chỉ cập nhật pose xa camera thưa hơn, thời gian clip vẫn phải được xác định đúng khi pose được lấy mẫu lại. Sau đó kiểm tra xem việc bỏ mẫu có làm mất tín hiệu quan trọng của gameplay không.

## 12. Lỗi thường gặp và cách sửa

| Triệu chứng | Giả thuyết cần kiểm tra | Cách kiểm tra và sửa có chủ đích |
|---|---|---|
| Máy mạnh phát sprite nhanh hơn | Tăng ảnh theo callback vẽ | Ghi thời gian một vòng; đổi sang chỉ số từ giây clip |
| Ảnh thỉnh thoảng vượt giới hạn | Chỉ số bằng N ở cuối clip | Test đúng \(t=D\); tách lặp và giữ cuối |
| Động tác trễ khi khung hình dài | Chỉ tăng một ảnh mỗi update | Nhảy thời gian qua nhiều ô; lấy lại ảnh từ thời gian |
| Hình rung dù nhân vật đứng yên | Pivot hoặc trim offset không nhất quán | Vẽ dấu pivot qua mọi ảnh, sửa metadata thay vì thêm smoothing |
| Sprite có viền màu của ảnh kế | Atlas thiếu padding hoặc UV không đúng | Xem nhiều mức zoom và chế độ lọc; kiểm tra vùng lấy mẫu |
| Nắp quay quá xa | Độ/radian hoặc đường quay sai | In hai key cùng đơn vị; phân biệt hướng ngắn với số vòng |
| Con quay nhưng không đi theo cha | Dùng local như global | In vị trí gốc joint trước; nhân global cha với local con |
| Mesh vỡ ngay ở bind pose | Sai inverse bind hoặc không gian | Kiểm tra \(B_jB_j^{-1}=I\) theo hợp đồng; không sửa bằng key ngược |
| Vùng nối bị lõm khi quay lớn | Trọng số/topology và giới hạn phép blend | Xem pose cực trị, debug ảnh hưởng từng khớp rồi sửa vùng nối |
| Di chuyển bị áp hai lần | Controller và clip cùng sở hữu root | Tạm vô hiệu từng chủ ghi; tách world và local presentation |
| Tua thời gian làm cộng thưởng lặp | Dùng sample ảnh như sự kiện gameplay | Tách trạng thái/gameplay khỏi hàm lấy mẫu hình ảnh |
| Thay tên node làm animation đứng yên | Binding track không tìm thấy đích | Kiểm tra log nhập, đường dẫn và thuộc tính trước khi sửa key |

Bảng này chỉ là hướng điều tra. Một triệu chứng có thể có nhiều nguyên nhân. Không coi “tăng số key” hoặc “chuyển sang skeleton” là cách sửa chung.

## 13. Bài thực hành

Mỗi bài dưới đây độc lập. Không dùng kết quả bài trước làm trạng thái ban đầu cho bài sau, trừ khi đề nói rõ. Ghi phép tính hoặc điều kiện kiểm thử trước khi xem phần đối chiếu.

### Bài 1 — Biên của một sprite bốn ảnh

Một clip có bốn ảnh bằng thời lượng, dài 1 giây, đánh số 0–3. Cho các thời điểm tuyệt đối 0; 0.249; 0.25; 0.999; 1 giây. Dùng quy tắc lặp \([0,1)\).

1. Liệt kê chỉ số tương ứng.
2. Nếu không lặp, giữ ảnh cuối, tại 1.1 giây là ảnh nào?
3. Vì sao lấy `floor(t / D * N)` mà không xử lý cuối clip có thể sai?

### Bài 2 — Đọc một track số mới

Cho track riêng `[[0,4], [0.4,12], [1,6]]`. Giá trị là độ sáng giả lập không có đơn vị vật lý.

1. Tính kết quả tại 0.7 giây khi LINEAR.
2. Tính kết quả tại 0.7 giây khi STEP.
3. Tại đúng 0.4 giây, STEP trả bao nhiêu theo chính sách của bài?
4. Vì sao không được suy ra miền độ sáng thực của engine từ số liệu giả lập này?

### Bài 3 — Tư thế và trọng số khác

Dùng đúng bind skeleton hai khớp của ca đèn: \(B_0=I\), \(B_1=T(1,0)\), đỉnh bind \((2,0)\), world \(W=T(10,0)\). Ở pose cần tính, gốc quay \(90^\circ\), khớp con dịch local \((1,0)\) rồi quay local \(90^\circ\), theo \(L_1=T(1,0)R(90^\circ)\).

1. Tính gốc khớp con trong model.
2. Tính vị trí đỉnh nếu chỉ chịu ảnh hưởng khớp con.
3. Tính điểm skin khi trọng số của gốc là 0.25, của khớp con là 0.75.
4. Tách kết quả model và world, không gộp chúng trong một con số không nhãn.

### Bài 4 — Bắt lỗi bind pose

Dùng khớp con có bind global \(T(1,0)\) và đỉnh bind \((2,0)\). Toàn bộ entity có world identity, khớp đang ở đúng bind pose.

1. Nếu bỏ inverse bind và dùng \(G_1p_b\), điểm sai thành gì?
2. Dùng \(G_1B_1^{-1}p_b\), điểm đúng là gì?
3. Viết tên hai kiểm thử đầu vào cần có cho skinning ngoài kiểm tra hình ở bind pose.
4. Nếu test bind pose sai, có nên thêm key dịch ngược để che lỗi không? Giải thích.

### Bài 5 — Chọn và bảo vệ lựa chọn

Có ba bộ phận trong một trò chơi vườn cây:

- Một khuôn mặt chớp mắt bằng sáu nét vẽ có biến dạng không đồng đều.
- Nắp thùng cứng mở quanh một bản lề.
- Một con rối hai cánh nhiều mảnh, cần thay màu và thay mảnh cánh.

Chọn một biểu diễn mở đầu cho từng bộ phận. Với mỗi lựa chọn, ghi một lý do phù hợp, một lỗi phải kiểm tra và một giới hạn có thể khiến phải đổi giải pháp. Không trả lời chỉ bằng tên kỹ thuật.

### Bài 6 — Thời lượng ảnh không đều

Viết hàm chọn ảnh cho dãy thời lượng nguyên theo millisecond `[100,200,700]`. Chỉ nhận thời gian nguyên hữu hạn không âm. Clip lặp; tổng thời lượng là 1.000 ms. Ảnh mới có hiệu lực đúng mốc bắt đầu của nó.

Yêu cầu:

- Trả đúng chỉ số tại `[0,99,100,299,300,999,1000]` ms.
- Từ chối dãy rỗng, phần tử không dương và thời gian âm.
- Không tự chuyển đổi từ giây float sang ms rồi ngầm làm tròn.
- Giải thích vì sao “mỗi update tăng đúng một ảnh” không đủ khi nhảy từ 90 tới 350 ms.

<details>
<summary>Đáp án gợi ý và cách tự đối chiếu sáu bài</summary>

**Bài 1.** Dãy chỉ số khi lặp là `[0,0,1,3,0]`. Không lặp tại 1.1 giây giữ ảnh 3. Ở \(t=D\), công thức `floor` chưa chặn cho ra 4, vượt miền chỉ số. Với chế độ lặp, thời gian phải quay về 0 trước khi chọn ảnh; với giữ cuối, chỉ số phải được chặn.

**Bài 2.** Đoạn chứa 0.7 là từ 0.4 tới 1. \(u=(0.7-0.4)/(1-0.4)=0.5\). LINEAR là \(12+(6-12)0.5=9\). STEP là 12. Đúng key 0.4 cũng là 12. Dữ liệu giả lập chưa quy định tuyến tính quang học, miền HDR hay API vật liệu; không dùng nó làm đặc tả cho engine.

**Bài 3.** Gốc con trong model là \((0,1)\). Đỉnh qua khớp con sau inverse bind thành \((-1,1)\) trong model, \((9,1)\) trong world. Đỉnh chỉ theo gốc là \((0,2)\) trong model. Skin cho \(0.25(0,2)+0.75(-1,1)=(-0.75,1.25)\), ra world \((9.25,1.25)\).

**Bài 4.** Bỏ inverse bind cho \((3,0)\); làm đúng giữ \((2,0)\). Có thể kiểm thử tổng trọng số bằng 0 bị từ chối, chỉ số joint ngoài mảng bị từ chối, trọng số âm bị từ chối hoặc tổng sai lớn bị từ chối. Không thêm key dịch ngược: nó che lỗi đổi không gian ở một pose, thường phá các pose khác và không sửa dữ liệu tham chiếu.

**Bài 5.** Một phương án có cơ sở:

| Bộ phận | Chọn ban đầu | Lý do | Kiểm tra và giới hạn |
|---|---|---|---|
| Mắt vẽ tay | Dãy ảnh | Giữ nét và thay dạng tự do | Pivot/trim; số biến thể có thể làm texture tăng |
| Nắp cứng | Track góc local | Chỉ cần một bậc tự do | Bản lề và đơn vị; không mô tả được bề mặt uốn |
| Rối nhiều mảnh | Skeleton với mảnh gắn cứng | Quan hệ cha–con và thay mảnh thuận tiện | Khe hở/lớp vẽ; cần mesh trọng số nếu muốn uốn liên tục |

Không khẳng định con rối bắt buộc phải skin. Nếu các mảnh cứng đã đạt phong cách, thêm trọng số có thể chỉ tăng việc kiểm tra. Đáp án khác có thể hợp lý nếu nêu rõ ràng buộc sản xuất và có phép thử để quyết định.

**Bài 6.** Kết quả là `[0,0,1,1,2,2,0]`. Một cài đặt độc lập:

```javascript
function frameVariableMs(timeMs, durations) {
  if (!Number.isSafeInteger(timeMs) || timeMs < 0 ||
      !Array.isArray(durations) || durations.length === 0 ||
      !durations.every((d) => Number.isSafeInteger(d) && d > 0)) {
    throw new Error("invalid millisecond timeline");
  }
  const total = durations.reduce((a, b) => a + b, 0);
  if (!Number.isSafeInteger(total)) throw new Error("duration overflow");
  const local = timeMs % total;
  let end = 0;
  for (let i = 0; i < durations.length; i++) {
    end += durations[i];
    if (local < end) return i;
  }
  throw new Error("unreachable for validated positive durations");
}

const inputs = [0, 99, 100, 299, 300, 999, 1000];
const wanted = [0, 0, 1, 1, 2, 2, 0];
inputs.forEach((t, i) => {
  if (frameVariableMs(t, [100, 200, 700]) !== wanted[i]) {
    throw new Error("wrong variable-duration frame at " + t);
  }
});
console.log("variable-duration cases: 7 PASS");
```

Đổi từ 90 tới 350 ms đi qua cả mốc 100 và 300. Từ ảnh 0, chỉ tăng một lần sẽ dừng ở ảnh 1 trong khi đúng phải là ảnh 2. Tìm ảnh từ thời gian xử lý được bước nhảy đó. Phần lấy mẫu ảnh vẫn không tự phát mọi sự kiện đã đi qua; sự kiện là bài toán khoảng thời gian riêng.

</details>

## 14. Câu hỏi tự kiểm tra

Thử giải thích thành lời hoặc vẽ lại đường dữ liệu, không chỉ nhớ tên:

1. Vì sao 144 khung hình dựng mỗi giây không làm bộ bốn ảnh có thêm tư thế?
2. Trong clip lặp, tại đúng \(t=D\) và ngay trước đó có khác chỉ số ảnh không?
3. Keyframe lưu vị trí world có thể gây khó gì khi đặt cùng asset ở hai nơi?
4. Vì sao khớp con có góc local 90° không nhất thiết có góc model 90°?
5. Bất biến bind pose kiểm tra được điều gì và không kiểm tra được điều gì?
6. Một đỉnh có trọng số 0.5/0.5 có buộc giữ nguyên khoảng cách tới từng khớp không?
7. Vì sao lấy mẫu clip không nên tự cộng thưởng cho người chơi?
8. Cần kiểm tra gì trên renderer thật sau khi mọi test số đều qua?

Các câu này là tự đối thoại về hợp đồng. Nếu không giải thích được một câu, quay lại dữ liệu trung gian tương ứng: thời gian, chỉ số, track, local/global hay palette. Không thay việc hiểu không gian bằng việc “quay thử đến khi trông đúng”.

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. **Số lần dựng không phải số tư thế được vẽ.** Bộ sprite chỉ chứa bốn ảnh, nên 144 lần dựng có thể lặp lại một ảnh nhiều lần; timestamp quyết định ảnh đang có hiệu lực. Tăng nhịp dựng không tự thêm hình vẽ hay nội suy nét giữa các ảnh.
2. **Có khác ở biên clip lặp.** Với clip bốn ảnh dài một giây của bài, ngay trước một giây là ảnh 3, còn đúng một giây quay về ảnh 0 vì miền thời gian là \([0,D)\). Giữ cuối không lặp lại là chính sách khác, trả ảnh 3 ở mốc đó; không dùng epsilon để trộn hai chính sách.
3. **Key world có thể neo chuyển động vào địa điểm cũ.** Đặt bản sao của asset ở chỗ khác nhưng vẫn áp các vị trí world đã ghi có thể kéo nó về đường cũ. Lưu chuyển động bộ phận trong local rồi đặt entity bằng world transform cho phép tái sử dụng; nếu chủ ý ghi world, hệ thống phải định nghĩa thêm quy tắc đổi gốc hay chuyển không gian.
4. **Transform cha cũng góp vào tư thế model.** Trong ví dụ chỉ có quay phẳng, cha quay 90° và con quay local 90° thì hướng model của con là 180°. Tổng quát phải tính tích ma trận theo chuỗi; không cộng tùy tiện mọi thành phần tịnh tiến, quay hay scale như các số cùng nghĩa.
5. **Bất biến bind pose phát hiện sai hợp đồng đổi không gian.** Trong mô hình này, mỗi palette ở bind phải là identity và đỉnh có trọng số hợp lệ phải giữ vị trí model ban đầu. Điều đó chưa chứng minh pose khi quay lớn đẹp, trọng số có chủ ý nghệ thuật đúng, UV/pivot đúng, shader đúng hay hiệu năng đạt.
6. **Không có ràng buộc giữ độ dài cứng.** LBS lấy trung bình các vị trí đã biến đổi, không tìm một điểm thỏa khoảng cách cố định tới từng khớp. Vì vậy vùng nối có thể co hay méo khi góc lớn dù tổng trọng số bằng một; phải kiểm tra pose cực trị và lựa chọn cách biến dạng phù hợp.
7. **Lấy mẫu có thể được gọi lại hoặc tua đến tùy ý.** Nếu mỗi lần thấy một ảnh lại cộng thưởng, việc render lại, tua hoặc lặp clip có thể tạo thưởng lặp. Logic trò chơi cần sở hữu trạng thái hoàn tất và quy tắc sự kiện; hàm lấy mẫu thuần túy chỉ trả dữ liệu trình bày tại thời điểm được hỏi.
8. **Cần bằng chứng hình ảnh và đo đạc riêng.** Kiểm tra pivot/trim, UV và viền atlas khi lọc/zoom, lớp vẽ, vùng nối mesh ở pose cực trị và world transform có bị áp hai lần không. Chạy trên renderer và thiết bị đích để quan sát rồi đo chi phí; test số không tự xác nhận chất lượng nhìn thấy hoặc ngân sách CPU/GPU.

</details>

## 15. Biên bản thực hành tối thiểu

Khi nộp nguyên mẫu, ghi đủ thông tin để người khác tái hiện:

- Đơn vị thời gian, thời lượng, chính sách lặp và điểm biên.
- Đích thuộc tính, đơn vị giá trị và phép nội suy của từng track.
- Hệ trục, thứ tự nhân, không gian mesh, joint và world.
- Bind pose, inverse bind và quy tắc trọng số.
- Các mốc đối chiếu bằng số; ít nhất có bind pose, giữa clip và biên cuối.
- Kết quả chạy test, phiên bản runtime, phần nào chưa kiểm tra.
- Quan sát trực quan của pivot, lớp vẽ, đường nối và pose cực trị nếu đã dựng.
- Chi phí được đo trên cảnh/thiết bị nào, hoặc ghi rõ chưa đo.

Phân biệt “test số qua” với “asset nhìn đúng” và “hiệu năng đạt”. Ba kết luận đó cần ba loại bằng chứng khác nhau.

## 16. Checklist nghiệm thu

- [ ] Ghi rõ clip dùng giây hay millisecond, thời lượng dương và đồng hồ nào dừng khi pause.
- [ ] Kiểm thử đầu clip, đúng biên ảnh, đúng key và đúng cuối clip cho cả lặp lẫn giữ cuối.
- [ ] Chạy cùng mốc thời gian qua nhiều nhịp chia bước và đối chiếu chỉ số ảnh, giá trị track cùng tọa độ cuối.
- [ ] Ghi đích binding, đơn vị và phép nội suy của từng track; dữ liệu cubic hay quaternion không bị âm thầm xử lý như số LINEAR.
- [ ] Xác nhận atlas đủ ảnh và kiểm tra pivot, trim offset, UV, padding cùng chế độ lọc trên renderer thật; nếu chưa dựng thì ghi chưa kiểm tra.
- [ ] Nêu hệ trục, chiều quay và thứ tự nhân; kiểm thử ít nhất một chuỗi cha–con có cả quay và tịnh tiến.
- [ ] Kiểm tra palette và vị trí đỉnh ở bind pose trước khi đánh giá các pose động.
- [ ] Từ chối trọng số âm, tổng bằng không, tổng sai quá ngưỡng và chỉ số joint không hợp lệ; phép sửa nhỏ phải có chính sách rõ.
- [ ] Thử pose cực trị để tìm co vùng nối, sai lớp hoặc khe hở; không dùng kết quả test bind pose để bỏ qua bước quan sát này.
- [ ] Chỉ định một chủ ghi cho từng transform/thuộc tính và kiểm thử world transform không bị áp hai lần.
- [ ] Tua và lặp clip không làm phát sinh thưởng hay thay đổi gameplay ngoài hợp đồng sự kiện đã chọn.
- [ ] Lưu kết quả chạy, phiên bản runtime và phần chưa kiểm tra; chỉ báo hiệu năng đạt khi có số đo trên cảnh và thiết bị mục tiêu.

## 17. Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu khái niệm và điểm tích hợp. Ví dụ đèn, số liệu và chương trình trong bài là mô hình tự xây dựng, không phải mã chép từ engine. Tài liệu `stable` và API trực tuyến có thể đổi; khi tích hợp, khóa phiên bản dự án và xem đúng trang tương ứng.

1. [Godot: 2D sprite animation](https://docs.godotengine.org/en/stable/tutorials/2d/2d_sprite_animation.html) — dãy ảnh, sprite sheet và các node phát sprite.
2. [Godot: Animation Track types](https://docs.godotengine.org/en/stable/tutorials/animation/animation_track_types.html) — phân biệt track thuộc tính, transform, blend shape và các loại track chuyên biệt.
3. [Three.js: Animation System](https://threejs.org/manual/pages/animation-system.html) — vai trò của clip, track, action và mixer.
4. [Three.js: KeyframeTrack](https://threejs.org/docs/pages/KeyframeTrack.html) — dữ liệu thời gian–giá trị và binding tới thuộc tính.
5. [Three.js: AnimationMixer](https://threejs.org/docs/pages/AnimationMixer.html) — đồng hồ và thao tác phát/lấy mốc trong một runtime cụ thể.
6. [MDN: Window.requestAnimationFrame](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame) — timestamp và lịch callback hiển thị trên web.
7. [Khronos: glTF 2.0 Specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html) — dữ liệu animation, joint, skin và giới hạn trách nhiệm của định dạng.
8. [Khronos: Skins tutorial](https://github.khronos.org/glTF-Tutorials/gltfTutorial/gltfTutorial_020_Skins.html) — ví dụ chính thức về inverse bind và phép tính skinning.
