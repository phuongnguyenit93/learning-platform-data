# Phân biệt chuyển động từ mã và chuyển động gốc của hoạt ảnh

> **Trọng tâm bài học:** Phân biệt nguồn đề xuất chuyển động từ luật điều khiển với độ dời được trích xuất từ hoạt ảnh, rồi theo dõi cả hai qua va chạm đến vị trí thực tế. **Nguyên tắc cốt lõi:** Mỗi kênh dịch chuyển chỉ có một nguồn có quyền trong một khoảng đánh giá, còn motor là nơi duy nhất chốt body; root delta không phải giấy phép bỏ qua đơn vị, thời gian hay ràng buộc thế giới.

## Mục tiêu học tập

- Vẽ đường đi của dữ liệu từ ý định điều khiển đến vị trí sau va chạm trong cả hai cách.
- Phân biệt vận tốc, độ dời mỗi lần đánh giá và vị trí tích lũy; kiểm tra đơn vị trước khi nhân với thời gian.
- Chuyển một độ dời cục bộ sang thế giới mà không xoay hai lần.
- Giải thích vì sao trừ hai mẫu root ở hai phía đường nối vòng lặp có thể làm nhân vật lùi giật.
- Thiết kế một nơi duy nhất được chốt vị trí, kể cả khi clip, trọng lực và nền di động cùng đề xuất chuyển động.
- Đọc sai lệch giữa độ dời yêu cầu và độ dời thực tế để chọn phản hồi hoạt ảnh, thay vì lưu phần bị tường chặn thành một món nợ dịch chuyển.
- Chọn cách điều khiển theo yêu cầu trải nghiệm và nêu rõ những gì ví dụ số học chưa kiểm chứng trong engine.

## 1. Bối cảnh và kiến thức chuẩn bị

Một người làm vườn trong trò chơi tiến đến bàn gieo hạt. Có hai cách khiến nhân vật đi được 2 m. Cách thứ nhất cho bộ điều khiển tính vận tốc, xử lý va chạm rồi chọn tư thế bước chân phù hợp. Cách thứ hai lấy quãng đường đã được tác giả hoạt ảnh ghi trong clip, biến nó thành đề xuất dịch chuyển và vẫn cho bộ điều khiển xử lý va chạm. Cả hai đều có mã chạy. Điều khác nhau không phải “có lập trình hay không”, mà là **nguồn quyết định dịch chuyển mong muốn**.

Bài này xây dựng sự phân biệt đó đến mức có thể kiểm thử. Ta không đồng nhất chuyển động của xương trong mô hình với vị trí có thẩm quyền của nhân vật trong thế giới. Cũng không giả định một clip có bước chân đẹp sẽ tự hiểu tường, bậc thềm, trọng lực hay quyền sở hữu trong chơi nhiều người.

Kiến thức đầu vào là vector cơ bản, tọa độ cục bộ và thế giới, vòng lặp cập nhật, thời gian tính bằng giây và khái niệm collider. Ví dụ chạy độc lập bằng JavaScript, không cần model, rig, tài nguyên mua ngoài hay engine. Trục đứng của không gian 3D là `+Y`; phép tính chạy được giới hạn trên mặt phẳng `XZ`.

Ba từ được dùng xuyên suốt:

- **Actor/body:** đối tượng mô phỏng có vị trí và hình va chạm có thẩm quyền.
- **Visual/rig:** đối tượng hiển thị tư thế, thường là con của body.
- **Motion delta:** độ dời tương đối trong một khoảng đánh giá xác định. Nó không tự mang nghĩa “đã được phép áp dụng”.

## 2. Hai chuỗi nhân quả khác nhau

### 2.1. Chuyển động do mã quyết định

Trong kiểu điều khiển bằng mã, hệ thống gameplay tính một vận tốc hoặc một quỹ đạo mong muốn:

```text
ý định → gia tốc/vận tốc → đề xuất độ dời → xử lý va chạm
      → vị trí thực tế → thông số hoạt ảnh → tư thế hiển thị
```

Chẳng hạn nhân vật có tốc độ đi 2,5 m/s. Với bước mô phỏng 0,02 s, đề xuất trước va chạm là 0,05 m. Nếu một chậu cây chỉ cho đi thêm 0,01 m, vị trí thật chỉ đổi 0,01 m. Bộ hoạt ảnh có thể nhận tốc độ thực tế 0,5 m/s để giảm nhịp bước hoặc chuyển sang tư thế dừng.

**In-place animation** là clip trong đó chuyển động đi khắp thế giới không được dùng để di chuyển body. Chân và hông vẫn chuyển động tương đối để tạo cảm giác bước đi. In-place không có nghĩa tất cả xương đứng im, cũng không bảo đảm clip không còn curve gốc do quá trình xuất/nhập tài nguyên.

Ưu thế thường gặp là dễ đặt tiêu chuẩn phản hồi: đi chéo không nhanh hơn đi thẳng, tốc độ tối đa nhất quán, đổi hướng theo yêu cầu điều khiển. Chi phí chuyển sang khâu hình ảnh: nếu tốc độ thật lệch tốc độ tự nhiên của clip, chân có thể trượt.

Không phải mọi chuyển động bằng mã đều là `position += velocity * dt`. Bộ điều khiển có thể dùng lực, bộ giải vật lý, đường cong tăng tốc hoặc hệ thống điều hướng. Điểm chung của nhóm này là luật điều khiển quyết định đề xuất quỹ đạo trước khi hoạt ảnh trình bày nó.

### 2.2. Chuyển động gốc của hoạt ảnh

Trong kiểu dùng root motion, clip hoặc đồ thị hoạt ảnh cung cấp biến đổi dịch chuyển/quay:

```text
ý định → trạng thái/pha hoạt ảnh → đánh giá pose và root delta
      → chọn thành phần được phép → xử lý va chạm
      → vị trí thực tế + phản hồi cho trình bày
```

Một clip bước đến bàn dài 1 s có thể ghi quãng tiến 2 m, phân bố không đều trong giây đó. Độ dời lớn trong pha đẩy chân và nhỏ khi chuyển trọng tâm. Đề xuất quỹ đạo vì thế đi theo nhịp do tác giả clip tạo ra.

Dữ liệu ấy vẫn phải được xử lý bằng mã hoặc cơ chế engine: trích xuất root, chọn không gian, đồng bộ cập nhật, gửi qua motor và phản hồi khi bị chặn. Root motion **không phải quyền đi xuyên môi trường**.

Theo tài liệu Unity 6.0, Humanoid phân biệt Body Transform và Root Transform; Generic dùng node gốc được chọn. Tùy cấu hình nhập, một thành phần dịch chuyển/quay được chuyển sang root hoặc giữ trong pose. Vì thế “xương hông có dịch chuyển” không đủ để kết luận root delta nào sẽ được áp dụng. Cần kiểm tra đúng rig và cấu hình của clip. [Unity: How Root Motion works](https://docs.unity3d.com/6000.0/Documentation/Manual/RootMotion.html)

### 2.3. Cùng một bước đi, hai đại lượng khác nhau

| Câu hỏi | Do mã quyết định | Dùng root motion |
|---|---|---|
| Ai đề xuất quãng đi trong tick? | Motor từ luật gameplay | Bộ đánh giá clip/đồ thị, sau chính sách chọn |
| Clip thường quyết định gì? | Tư thế, nhịp, biểu cảm | Tư thế cùng quỹ đạo được trích xuất |
| Ai chốt vị trí hợp lệ? | Motor/bộ giải va chạm | Vẫn motor/bộ giải va chạm |
| Khi người chơi thả điều khiển | Luật phanh quyết định | Cần chọn clip/pha/gián đoạn hoặc lọc delta |
| Khi gặp tường | Độ dời thực bị giới hạn | Độ dời root cũng phải bị giới hạn |
| Rủi ro nổi bật | Chân trượt vì sai nhịp | Tranh quyền, đường nối vòng, độ phản hồi |
| Có thể kết hợp không? | Có, với quyền theo kênh rõ ràng | Có, không cộng đôi cùng một chuyển động |

Không có lựa chọn nào mặc nhiên “thật hơn” hay “tốt hơn”. Một trò giải đố cần bước ngắn chính xác có tiêu chuẩn khác một cảnh nhân vật ngồi vào ghế có dàn dựng.

## 3. Tách body, visual và root được trích xuất

Một tổ chức thường dùng là body giữ vị trí mô phỏng, visual là con hiển thị. Collider đi cùng body; camera và logic tương tác tham chiếu body theo hợp đồng của hệ thống. Root motion sau trích xuất được gửi về motor, không chỉ đẩy riêng mesh đi khỏi collider.

Nếu clip làm model tiến 1 m trong khi body vẫn ở gốc, model có thể đi qua bàn dù collider bị chặn. Khi clip kết thúc và tư thế trở lại gốc, người xem thấy nhân vật bật lùi. Đây không phải lỗi cần sửa bằng cách tăng hệ số nội suy; body và visual chưa thống nhất nguồn chuyển động.

Điều ngược lại cũng sai: motor áp dụng root delta vào body nhưng visual vẫn giữ nguyên phần dịch chuyển toàn cục của root trong clip. Nhân vật được đi hai lần, một lần bởi cha và một lần trong rig. Trích xuất root đúng nghĩa phải phân tách phần quỹ đạo khỏi pose theo cơ chế của engine và tài nguyên, không phải tùy tiện gán mọi tọa độ hông bằng 0.

Một rig có thể dùng:

- Node gốc kỹ thuật đặt ở chân nhân vật.
- Xương hông chuyển động lên xuống và xoay theo dáng.
- Root motion track riêng để ghi hành trình.
- Offset do quá trình retarget hoặc nhân vật có tỷ lệ khác.

Không tự suy root đúng từ tên `Root`, `Hips` hay thứ tự xương. Mở cấu hình nhập, xem track được engine nhận, rồi quan sát body, visual và collider bằng dấu mốc độc lập. Tên tài nguyên chỉ là bằng chứng phụ.

Với Godot 4.5, chọn root motion track làm phần biến đổi đó được triệt khỏi trình bày trực tiếp; các delta có thể được lấy qua API rồi chuyển cho bộ điều khiển nhân vật. Đây là sự tách vai trò, không phải tự động hoàn thành mọi bước xử lý va chạm. [Godot: Using AnimationTree, Root motion](https://docs.godotengine.org/en/4.5/tutorials/animation/animation_tree.html#root-motion)

## 4. Hợp đồng đơn vị, không gian và thời gian

### 4.1. Đừng nhân thời gian hai lần

Gọi `v` là vận tốc m/s và `h` là khoảng thời gian s. Độ dời do mã đề xuất:

\[
\Delta p_{\text{code}} = v h.
\]

Nếu bộ hoạt ảnh đã trả `deltaPosition` hoặc motion delta tính cho đúng khoảng đánh giá đó, nó đã là mét:

\[
\Delta p_{\text{root}} = \text{delta đã trích xuất}.
\]

Không nhân tiếp `h`. Ngược lại, nếu API motor nhận vận tốc m/s, phải đổi delta thành vận tốc bằng cách chia cho khoảng đánh giá phù hợp, với điều kiện thời gian dương. Không chia bằng thời gian render nếu delta được tạo trong một lần cập nhật khác.

Tài liệu `Animator.deltaPosition` mô tả độ thay đổi vị trí qua lần đánh giá gần nhất, không phải tham số tốc độ người chơi mong muốn. Điều kiện tính và áp dụng phải được đối chiếu đúng phiên bản engine. [Unity: Animator.deltaPosition](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Animator-deltaPosition.html)

Ví dụ: clip trả 0,04 m trong 0,02 s. Vận tốc tương ứng là 2 m/s. Gửi delta trực tiếp cho một API nhận vận tốc sẽ chỉ đi 0,0008 m trong bước đó; nhân thêm thời gian trước khi gửi cho API nhận delta cũng mắc lỗi cùng bậc.

### 4.2. Delta cục bộ không phải vị trí thế giới

Ta quy ước delta của ví dụ nằm trong khung nhân vật, với `+Z` là hướng trước, `+X` là phải. Yaw dương quay hướng trước về `+X`. Phép đổi trên mặt phẳng:

\[
\begin{bmatrix}\Delta x_w\\\Delta z_w\end{bmatrix}
=
\begin{bmatrix}\cos\theta & \sin\theta\\-\sin\theta & \cos\theta\end{bmatrix}
\begin{bmatrix}\Delta x_l\\\Delta z_l\end{bmatrix}.
\]

Với yaw 90°, delta cục bộ `(0; 0,2)` trở thành delta thế giới `(0,2; 0)`. Delta thế giới không nhận thêm tọa độ của cha như một điểm. Nếu dữ liệu engine đã ở thế giới, áp dụng phép xoay này lần nữa sẽ tạo lỗi phụ thuộc hướng.

Phép đổi trên chỉ dùng quay, không xét scale. Non-uniform scale của cha có thể làm vấn đề phức tạp hơn; một pipeline nhân vật nên quy định scale khi nhập và đặt model. Không dùng việc scale toàn bộ nhân vật làm cách ngầm sửa quãng chân.

Godot 4.5 còn có lựa chọn `root_motion_local` thay đổi cách phần tịnh tiến được trích xuất tương quan với quay. Cần đọc cặp dữ liệu và thứ tự hợp thành, không lấy công thức từ một cấu hình rồi dùng cho cấu hình khác. [Godot: AnimationMixer, root_motion_local](https://docs.godotengine.org/en/4.5/classes/class_animationmixer.html#class-animationmixer-property-root-motion-local)

### 4.3. Đồng hồ hoạt ảnh và đồng hồ gameplay

Giả sử clip dài `T` giây, tốc độ phát là `r` và bước mô phỏng là `h`. Thời gian clip tiến thêm:

\[
\Delta t_{\text{clip}} = rh.
\]

Nếu tăng `r` mà không xử lý riêng quãng đường, root motion thường đề xuất hành trình nhanh hơn vì cùng đường cong được đọc trong ít thời gian thực hơn. Với chuyển động bằng mã, tăng nhịp clip không nhất thiết làm body nhanh hơn: motor có thể vẫn giữ 2,5 m/s.

Phải tách ba chính sách:

1. **Dừng toàn bộ mô phỏng:** không tạo tick di chuyển; giao diện có thể tiếp tục theo đồng hồ riêng.
2. **Dừng chỉ hoạt ảnh:** `r = 0`; kiểu code-driven có thể vẫn di chuyển nếu gameplay cho phép.
3. **Dừng chỉ body:** motor từ chối delta; clip có thể tiếp tục cho cử động tại chỗ.

Không lấy `r = 0` làm nút pause toàn trò chơi nếu vẫn phát lệnh motor. Ví dụ chạy được cố ý kiểm thử sự khác nhau này.

## 5. Trích delta mà không làm sai đường nối vòng

### 5.1. Vị trí được lấy mẫu và độ dời được tích phân

Giả sử một clip đi thẳng có đường root `s(u)` từ 0 đến `D`, với `u` là pha chuẩn hóa trong `[0,1]`. Nếu không qua vòng, hiệu `s(u_1)-s(u_0)` là quãng tiến trong khoảng đó.

Nhưng khi thời gian cuộn từ pha 0,9 về 0,1, hiệu trực tiếp lấy mẫu sẽ gần `-0,8D` dù nhân vật đang tiếp tục đi tới. Chỉ lấy `time % duration` rồi trừ vị trí là một lỗi rất thường gặp.

Với clip **tịnh tiến thẳng, không có quay gốc**, ta có thể dùng tọa độ mở vòng:

\[
S(t) = kD + s(u),\qquad
k=\left\lfloor t/T\right\rfloor,\quad
u=(t-kT)/T.
\]

Khi đó:

\[
\Delta s = S(t_1)-S(t_0).
\]

Một bước thời gian đi qua nhiều vòng vẫn đúng về mặt tích phân. Điều này chưa có nghĩa engine xử lý va chạm an toàn với một delta rất lớn. Trích xuất quãng đường và giải va chạm là hai bài toán khác nhau.

### 5.2. Curve của ví dụ

Clip tổng hợp trong bài có `T = 1 s` và `D = 2 m`:

\[
s(u) = D\left(u-\frac{\sin(2\pi u)}{2\pi}\right).
\]

Đạo hàm theo pha không âm, nên quãng đi tăng đơn điệu. Vận tốc không đều và bằng 0 ở đầu/cuối chu kỳ. Đây là đường cong toán học để kiểm tra, không phải đo từ một bước đi người thật.

Các mốc cần giữ:

- `S(0) = 0`.
- `S(0,25) = 0,5 - 1/\pi \approx 0,181690` m.
- `S(0,75) = 1,5 + 1/\pi \approx 1,818310` m.
- `S(1,25) = 2,5 - 1/\pi \approx 2,181690` m.
- Khoảng 0,75 đến 1,25 s tiến `1 - 2/\pi \approx 0,363380` m, không lùi.

Đọc curve bằng thời gian mở vòng làm phép trích xuất có tính cộng: delta của `[a,b]` cộng delta `[b,c]` bằng delta `[a,c]`, trong sai số dấu phẩy động. Đây là bất biến tốt để kiểm thử.

### 5.3. Khi clip có quay

Công thức `kD` chỉ đủ cho quỹ đạo tịnh tiến cùng khung, không có quay tích lũy theo vòng. Với một clip vừa tiến vừa quay, mỗi vòng sau có thể dịch theo hướng mới. Cần hợp thành biến đổi cứng đầy đủ, gồm phần quay và phần tịnh tiến đã định nghĩa không gian.

Trong một quy ước ma trận nhất quán, delta cục bộ giữa hai mẫu có thể được biểu diễn `M(t0)⁻¹ M(t1)`, rồi hợp thành theo đúng phía với biến đổi thế giới. Không trừ từng phần tử ma trận; không trừ thành phần quaternion. Phép nhân quay không giao hoán.

Bài này không cài một extractor tổng quát cho rig 3D quay qua nhiều vòng. Khi làm trong engine, ưu tiên dữ liệu delta do hệ thống hoạt ảnh cung cấp theo hợp đồng của nó. Nếu tự xây extractor, cần bộ thử riêng cho quay 90°, nhiều vòng, retarget, scale và chuyển clip, chứ không chỉ vượt qua ví dụ đi thẳng.

### 5.4. Seek, đổi clip và teleport không phải chuyển động thường

Một lệnh seek từ 0,1 s sang 0,9 s để xem pose không mặc nhiên yêu cầu body đi hết quãng giữa hai điểm. Cần chọn một trong hai nghĩa:

- Seek chỉ trình bày: cập nhật mốc lấy mẫu, bỏ delta của lần nhảy.
- Scrub có vận chuyển: cố ý tích phân hành trình với giới hạn rõ ràng.

Đổi clip cũng phải đặt lại hoặc tái neo lịch sử trích xuất. Không trừ mẫu đầu clip mới với mẫu cuối clip cũ. Teleport body là lệnh vị trí riêng; sau đó phải xóa mọi bộ đệm root còn gắn với vị trí, tick hoặc trạng thái cũ.

Đặt lại mốc không đồng nghĩa phát lại một sự kiện gameplay cũ. Sự kiện gieo hạt, nhận vật phẩm và âm thanh bước chân cần quy tắc riêng về thời gian, hướng phát và chống lặp.

## 6. Một motor có thẩm quyền, nhiều nguồn đề xuất

Một nhân vật có thể đồng thời chịu ý định đi bộ, độ dời root, trọng lực và chuyển động nền. “Chỉ có một người ghi” không có nghĩa chỉ được có một số hạng. Nó có nghĩa các nguồn được phối hợp bởi **một chính sách có tên**, rồi qua **một điểm chốt**.

Một bảng quyền sở hữu có thể là:

| Kênh | Đi tự do | Bước ngắn có dàn dựng | Khi đang rơi |
|---|---|---|---|
| Dịch chuyển mặt phẳng | Code | Root từ clip được phép | Điều khiển trên không bằng code |
| Độ cao | Motor nền/trọng lực | Motor nền; root Y bị bỏ theo thiết kế | Vận tốc đứng từ mô phỏng |
| Yaw body | Hướng điều khiển | Chính sách xoay của hành động | Chính sách hướng trên không |
| Nghiêng thân, tay, hông | Hoạt ảnh | Hoạt ảnh | Hoạt ảnh |
| Dịch chuyển nền | Nguồn môi trường được motor xét | Nguồn môi trường được motor xét | Theo quy tắc rời nền |
| Ghi vị trí cuối | Motor | Motor | Motor |

Bảng này là thiết kế minh họa, không phải mặc định của mọi engine. Một hành động nhảy có root Y hợp lệ vẫn cần luật cụ thể về va chạm đầu, tiếp đất và gián đoạn.

Sai lầm cần tránh là cho `Update` cộng chuyển động từ input, rồi callback hoạt ảnh lại cộng root của cùng bước đi. Nếu input muốn 0,05 m và root cũng muốn 0,04 m trong tick, tổng 0,09 m không phải một “hybrid tự nhiên”. Đó là cộng hai mô tả khác nhau của cùng một ý định.

Một hybrid hợp lệ có thể là:

- Code giữ quỹ đạo tự do, clip chỉ lo pose.
- Khi vào hành động ngồi xuống, root nhận quyền phần mặt phẳng trong phạm vi được duyệt.
- Code tiếp tục xử lý độ cao và va chạm.
- Khi hành động bị ngắt hoặc kết thúc, motor trao lại quyền ở ranh giới tick.
- Kênh bị mất quyền vẫn cập nhật mốc thời gian cần thiết, nhưng không được lưu delta bỏ qua để áp dụng bù sau này.

Sơ đồ luồng dữ liệu:

```mermaid
flowchart TD
    A["Ý định và trạng thái gameplay"] --> B{"Nguồn mặt phẳng của tick"}
    B -->|"Code"| C["Vận tốc thế giới nhân thời gian"]
    B -->|"Root"| D["Đánh giá clip và lấy root delta"]
    D --> E["Chọn kênh và đổi không gian đúng một lần"]
    C --> F["Một đề xuất độ dời mặt phẳng"]
    E --> F
    F --> G["Motor xử lý giới hạn và va chạm"]
    G --> H["Chốt body một lần"]
    H --> I["Đo actual, residual và tốc độ"]
    I --> J["Phản hồi hoạt ảnh và trình bày"]
    G --> K["Bị chặn: bỏ phần không thực hiện"]
    K --> J
```

Sơ đồ không yêu cầu engine phải có đúng các lớp cùng tên. Cần giữ được các ranh giới trách nhiệm khi triển khai.

## 7. Va chạm biến root motion thành một đề xuất có điều kiện

Gọi độ dời mong muốn là `d`, độ dời thực tế sau motor là `a`. Phần không thực hiện:

\[
e = d-a.
\]

Nếu `d = (0;0,18)` m nhưng tường chỉ cho `a=(0;0,10)` m, phần còn lại 0,08 m không được cộng vào tick tiếp như một khoản nợ. Nếu lưu nợ, người chơi có thể bị phóng đi khi tường hết chặn dù đã thả điều khiển.

Cần đo ít nhất:

- `|d|` và `|a|` theo mét.
- Tốc độ thực tế `|a|/h` theo m/s.
- Nguyên nhân bị giới hạn: tường, nền, dốc, giới hạn thế giới, mạng hay khóa gameplay.
- Mode, tên clip, thời gian trước/sau, thứ tự tick.
- Chính sách phản hồi đã chọn.

Một chỉ số minh họa cho mức thực hiện theo hướng yêu cầu là:

\[
q = \operatorname{clamp}\left(\frac{a\cdot d}{d\cdot d},0,1\right).
\]

Nếu yêu cầu gần 0 thì ví dụ quy ước `q=1` để tránh chia 0; không được hiểu điều đó là “nhân vật đang đi hoàn hảo”. Chỉ số này không phản ánh đầy đủ trượt ngang, đẩy bởi nền hoặc hiệu chỉnh mạng. Cần xem cả vector actual và residual.

Khi bị chặn, có nhiều phản hồi hợp lệ:

1. Chuyển dần sang tư thế dừng nếu ý định đi không thể thực hiện.
2. Giữ clip hành động ngắn nhưng chấp nhận sai khác về chân trong giới hạn đã thiết kế.
3. Ngắt hành động và trở lại điều khiển tự do.
4. Sử dụng điều chỉnh tư thế chân ở tầng trình bày, không thay thế motor.
5. Chuẩn bị vùng tương tác đủ chỗ trước khi cho bắt đầu hành động.

Không có công thức nhân `rootDelta * q` ở tick sau bảo đảm tự sửa tất cả. Hệ số đó có thể làm tốc độ và pha phản hồi lẫn nhau, gây dao động. Cần đặt mục tiêu: ưu tiên phản hồi điều khiển, vị trí cuối hay chất lượng đặt chân.

API `CharacterController.Move` của Unity nhận delta dịch chuyển, bị ràng buộc bởi va chạm và không tự thêm trọng lực. Đây là ví dụ rõ cho việc root và gravity không thể được gộp bằng cách bỏ qua hợp đồng của motor. [Unity: CharacterController.Move](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/CharacterController.Move.html)

## 8. Ví dụ hoàn chỉnh: người làm vườn đi trong sân chữ nhật

### 8.1. Dữ kiện và phạm vi

Ta mô phỏng tâm body trên mặt phẳng `XZ`. Vùng hợp lệ của **tâm** đã được thu hẹp theo bán kính va chạm ở bước thiết kế sân: `x,z ∈ [-5;5]` m. Vì đây là vùng lồi không có vật cản bên trong, chiếu điểm đích vào hộp giữ tâm hợp lệ trong mô hình này.

Các dữ kiện cố định:

- Clip đi thẳng dài 1 s, đi 2 m mỗi vòng theo curve ở mục 5.
- Mode `code` dùng input thế giới và tốc độ 2,5 m/s.
- Mode `root` dùng delta cục bộ `+Z`, rồi xoay theo yaw.
- Mỗi lệnh có `tick` tăng tuần tự; motor từ chối lệnh trùng hoặc đến sai thứ tự.
- Thời gian thật mỗi lệnh `0 < dt ≤ 0,25` s.
- Hệ số phát `rate ∈ [0;4]`; không hỗ trợ phát ngược trong ví dụ.
- Đồng hồ clip vẫn tiến khi mode là code, để chuyển sang root không tích lũy quãng bỏ qua.
- Sau va chạm, phần root bị từ chối bị bỏ; đồng hồ clip không tự lùi.
- Không có trọng lực, bậc, dốc, vật cản lõm, rigidbody động, xoay root hay mô phỏng mạng.

**Đầu vào** là trạng thái actor và một lệnh có mode, tick, dt, rate, yaw, input và speed. **Đầu ra** là vị trí đã chốt cùng bản ghi desired, actual, residual, actualSpeed, satisfaction và blocked. Lệnh sai không được sửa một nửa trạng thái trước khi báo lỗi.

### 8.2. Vì sao chọn mô hình này

**Một hộp hợp lệ thay vì một engine vật lý giả.** Mục tiêu là so sánh quyền di chuyển và đo phần bị chặn. Nếu thêm một hàm kiểm tra điểm cuối với chậu cây nhỏ rồi gọi đó là swept collision, ví dụ có thể vô tình dạy cách xuyên vật cản. Ta chỉ dùng biên ngoài lồi và nói rõ giới hạn.

**Curve có tích phân chính xác.** Quãng đi được tính bằng hiệu hàm tích lũy, giúp kiểm thử qua vòng và so sánh 30/60/120 lần cập nhật. Việc cộng các mẫu vận tốc xấp xỉ sẽ đưa thêm sai số tích phân không cần thiết.

**Đồng hồ root độc lập với quyền áp dụng.** Khi clip vẫn phát mà motor đang dùng code, vị trí tích lũy hoạt ảnh tiếp tục được theo dõi. Đến lúc nhận lại quyền, chỉ delta của khoảng hiện tại được áp dụng. Ta không “đuổi kịp” mọi chuyển động clip đã bỏ qua.

**Lệnh có số thứ tự.** Mỗi lần commit là một giao dịch nhỏ: kiểm tra toàn bộ, tính kết quả, sau đó mới sửa state. Cơ chế này phát hiện áp dụng trùng trong demo. Nó không phải giao thức mạng, không lưu lịch sử vô hạn và không tự xử lý rollback nhiều tick.

**Giới hạn thời gian rõ ràng.** `dt > 0,25` bị từ chối. Hệ thống gọi phải chọn substep hoặc chính sách khôi phục, không âm thầm bỏ thời gian. Hàm root tích lũy có thể kiểm thử riêng nhiều vòng, nhưng motor không nhận một lệnh dài bất kỳ.

### 8.3. Chương trình tự chứa

Lưu đoạn dưới thành `root-motion-lab.js` và chạy `node root-motion-lab.js`. Chương trình chỉ tính số và in JSON; không mở cửa sổ, không tải model, không chạy engine. Các hàm bắt đầu bằng `ok`, `near` và `throws` tạo bộ kiểm thử nhúng.

```javascript
"use strict";
const EPS = 1e-9;
const TAU = 2 * Math.PI;
let checks = 0;
function ok(value, message) {
  checks++;
  if (!value) throw new Error(message || "assertion");
}
function near(a, b, message) {
  ok(Math.abs(a - b) <= 1e-8, message || (a + " != " + b));
}
function throws(fn, message) {
  let did = false;
  try { fn(); } catch (_) { did = true; }
  ok(did, message || "expected rejection");
}
function finite(n, name) {
  if (!Number.isFinite(n)) throw new Error(name + ": finite number required");
  return n;
}
function vector(v, name) {
  if (!v || typeof v !== "object") throw new Error(name + ": vector required");
  return {x: finite(v.x, name + ".x"), z: finite(v.z, name + ".z")};
}
function clipOf(spec) {
  if (!spec) throw new Error("clip required");
  const duration = finite(spec.duration, "duration");
  const distance = finite(spec.distance, "distance");
  if (duration <= 0 || distance < 0) throw new Error("invalid clip range");
  return Object.freeze({duration, distance});
}
function rootAt(time, clip) {
  finite(time, "time");
  if (time < 0 || time / clip.duration > 1e6) throw new Error("clock range");
  const cycles = Math.floor(time / clip.duration);
  const u = (time - cycles * clip.duration) / clip.duration;
  return clip.distance * (cycles + u - Math.sin(TAU * u) / TAU);
}
function toWorld(delta, yaw) {
  finite(yaw, "yaw");
  const c = Math.cos(yaw), s = Math.sin(yaw);
  return {x: c * delta.x + s * delta.z,
          z: -s * delta.x + c * delta.z};
}
function boxOf(b) {
  if (!b) throw new Error("box required");
  const out = {};
  for (const key of ["minX", "maxX", "minZ", "maxZ"])
    out[key] = finite(b[key], key);
  if (out.minX > out.maxX || out.minZ > out.maxZ)
    throw new Error("empty feasible region");
  return Object.freeze(out);
}
function clamp(n, lo, hi) { return Math.max(lo, Math.min(hi, n)); }
function project(point, box) {
  return {x: clamp(point.x, box.minX, box.maxX),
          z: clamp(point.z, box.minZ, box.maxZ)};
}
function actorOf(position, clip, bounds) {
  const p = vector(position, "position"), box = boxOf(bounds);
  const legal = project(p, box);
  if (p.x !== legal.x || p.z !== legal.z) throw new Error("spawn outside box");
  return {position: p, clip: clipOf(clip), box, time: 0, nextTick: 0};
}
function step(actor, command) {
  if (!command) throw new Error("command required");
  if (!Number.isSafeInteger(command.tick) || command.tick !== actor.nextTick)
    throw new Error("duplicate or out-of-order tick");
  const dt = finite(command.dt, "dt");
  if (dt <= 0 || dt > 0.25) throw new Error("dt outside (0, 0.25]");
  const rate = finite(command.rate, "rate");
  if (rate < 0 || rate > 4) throw new Error("rate outside [0, 4]");
  const yaw = finite(command.yaw, "yaw");
  const input = vector(command.input, "input");
  const speed = finite(command.speed, "speed");
  if (speed < 0 || speed > 10) throw new Error("speed outside [0, 10]");
  if (command.mode !== "code" && command.mode !== "root")
    throw new Error("one legal authority required");
  const nextTime = actor.time + dt * rate;
  const rootDistance = rootAt(nextTime, actor.clip) - rootAt(actor.time, actor.clip);
  let desired;
  if (command.mode === "root") {
    desired = toWorld({x: 0, z: rootDistance}, yaw);
  } else {
    const length = Math.hypot(input.x, input.z);
    const scale = speed * dt / Math.max(1, length);
    desired = {x: input.x * scale, z: input.z * scale};
  }
  const before = actor.position;
  const after = project({x: before.x + desired.x, z: before.z + desired.z},
                        actor.box);
  const actual = {x: after.x - before.x, z: after.z - before.z};
  const residual = {x: desired.x - actual.x, z: desired.z - actual.z};
  const wantedLength2 = desired.x ** 2 + desired.z ** 2;
  const satisfaction = wantedLength2 <= EPS ** 2 ? 1 :
    clamp((actual.x * desired.x + actual.z * desired.z) / wantedLength2, 0, 1);
  actor.position = after;
  actor.time = nextTime;
  actor.nextTick++;
  return {tick: command.tick, mode: command.mode, desired, actual, residual,
          actualSpeed: Math.hypot(actual.x, actual.z) / dt,
          satisfaction, blocked: Math.hypot(residual.x, residual.z) > EPS};
}
function replaceClip(actor, spec) {
  const next = clipOf(spec);
  actor.clip = next;
  actor.time = 0;
}
const CLIP = {duration: 1, distance: 2};
const ROOM = {minX: -5, maxX: 5, minZ: -5, maxZ: 5};
function command(a, extra) {
  return Object.assign({tick: a.nextTick, dt: 0.1, mode: "root",
    input: {x: 0, z: 1}, speed: 2.5, rate: 1, yaw: 0}, extra);
}
function run(mode, fps, seconds) {
  const actor = actorOf({x: 0, z: 0}, CLIP, ROOM);
  const n = Math.round(fps * seconds);
  for (let i = 0; i < n; i++) {
    const result = step(actor, command(actor, {mode, dt: 1 / fps}));
    ok(!result.blocked);
    ok(result.satisfaction >= 0 && result.satisfaction <= 1);
  }
  return actor;
}
const a = run("code", 60, 1), b = run("root", 60, 1);
near(a.position.z, 2.5); near(b.position.z, 2);
for (const fps of [30, 60, 120]) {
  near(run("root", fps, 1).position.z, 2);
  near(run("code", fps, 1).position.z, 2.5);
}
const c = clipOf(CLIP);
near(rootAt(0.75, c), 1.5 + 1 / Math.PI);
near(rootAt(1.25, c) - rootAt(0.75, c), 1 - 2 / Math.PI);
near(rootAt(3.25, c) - rootAt(0.75, c), 5 - 2 / Math.PI);
for (let i = 0; i < 1000; i++) {
  const t = i / 137;
  near(rootAt(t + 1, c) - rootAt(t, c), 2);
  ok(rootAt(t + 0.01, c) >= rootAt(t, c) - EPS);
}
const turned = actorOf({x: 0, z: 0}, CLIP, ROOM);
for (let i = 0; i < 4; i++)
  step(turned, command(turned, {dt: 0.25, yaw: Math.PI / 2}));
near(turned.position.x, 2); near(turned.position.z, 0);
const diagonal = actorOf({x: 0, z: 0}, CLIP, ROOM);
const d = step(diagonal, command(diagonal,
  {mode: "code", dt: 0.2, input: {x: 1, z: 1}}));
near(Math.hypot(d.actual.x, d.actual.z), 0.5);
const wall = actorOf({x: 0, z: 4.9}, CLIP, ROOM);
const first = step(wall, command(wall, {dt: 0.25}));
near(first.desired.z, 0.5 - 1 / Math.PI);
near(first.actual.z, 0.1); ok(first.blocked);
const second = step(wall, command(wall, {dt: 0.25}));
near(second.actual.z, 0); near(wall.time, 0.5);
const duplicate = command(wall);
const once = step(wall, duplicate);
const snapshot = JSON.stringify(wall);
throws(() => step(wall, duplicate));
ok(JSON.stringify(wall) === snapshot);
ok(once.blocked);
const paused = actorOf({x: 0, z: 0}, CLIP, ROOM);
const pause = step(paused, command(paused, {rate: 0}));
near(pause.actualSpeed, 0); near(paused.time, 0);
const pausedCode = step(paused, command(paused, {mode: "code", rate: 0}));
near(pausedCode.actual.z, 0.25); near(paused.time, 0);
const switched = actorOf({x: 0, z: 0}, CLIP, ROOM);
step(switched, command(switched, {mode: "code", dt: 0.25}));
const switchResult = step(switched, command(switched, {dt: 0.25}));
near(switched.position.z, 0.625 + 0.5 + 1 / Math.PI);
near(switchResult.desired.z, 0.5 + 1 / Math.PI);
replaceClip(switched, {duration: 2, distance: 1});
near(switched.time, 0); ok(switched.nextTick === 2);
throws(() => actorOf({x: 7, z: 0}, CLIP, ROOM));
throws(() => actorOf({x: 0, z: 0}, CLIP,
  {minX: 1, maxX: -1, minZ: 0, maxZ: 1}));
throws(() => clipOf({duration: 0, distance: 2}));
throws(() => rootAt(-1, c));
for (const extra of [{dt: 0}, {dt: 0.3}, {dt: NaN}, {rate: -1},
  {rate: 5}, {mode: "both"}, {yaw: Infinity}, {speed: -1},
  {input: {x: 0, z: NaN}}, {tick: 99}]) {
  const fresh = actorOf({x: 0, z: 0}, CLIP, ROOM);
  const before = JSON.stringify(fresh);
  throws(() => step(fresh, command(fresh, extra)));
  ok(before === JSON.stringify(fresh), "rejection must not mutate");
}
const rounded = v => Number(v.toFixed(6));
console.log(JSON.stringify({
  codeAfter1s: rounded(a.position.z),
  rootAfter1s: rounded(b.position.z),
  acrossLoop: rounded(rootAt(1.25, c) - rootAt(0.75, c)),
  wallRequest: rounded(first.desired.z),
  wallActual: rounded(first.actual.z),
  wallSatisfaction: rounded(first.satisfaction),
  switchedZ: rounded(switched.position.z),
  checks
}, null, 2));
```

Kết quả mong đợi:

```json
{
  "codeAfter1s": 2.5,
  "rootAfter1s": 2,
  "acrossLoop": 0.36338,
  "wallRequest": 0.18169,
  "wallActual": 0.1,
  "wallSatisfaction": 0.550388,
  "switchedZ": 1.44331,
  "checks": 3134
}
```

### 8.4. Đọc kết quả thay vì chỉ thấy kiểm thử xanh

Sau 1 s không bị chặn, code đi 2,5 m, root đi 2 m. Đây là kết quả của **hai hợp đồng tốc độ khác nhau**, không phải bằng chứng root bị lỗi hoặc code chính xác hơn. Nếu muốn so cùng quãng đi, đặt tốc độ code thành 2 m/s hoặc thiết kế lại rate/clip rồi đo các yếu tố khác.

Ở sát tường, actor bắt đầu `z=4,9` m. Trong 0,25 s đầu clip, root muốn `0,181690` m, nhưng chỉ được đi `0,1` m đến biên `z=5`. Tỷ lệ theo hướng yêu cầu khoảng `0,550388`. Tick tiếp theo vẫn tiến đồng hồ đến 0,5 s, actual bằng 0 và không tích nợ.

Trong phép đổi mode, actor đi code trong 0,25 s đầu, nên body tiến `0,625` m. Clip cũng tiến đến 0,25 s. Tick root tiếp theo đọc khoảng 0,25–0,5 s, cho `0,818310` m. Tổng body thành `1,443310` m. Không cộng lại `0,181690` m của đoạn clip đã đi qua lúc code còn sở hữu body.

Dòng `replaceClip` đặt lại đồng hồ clip về 0 nhưng giữ số tick motor. Một lần đổi tài nguyên không cho phép áp dụng lại lệnh body cũ.

### 8.5. Các bất biến được kiểm thử

- 30/60/120 bước mỗi giây cho cùng tổng quãng đi trong trường hợp thẳng không bị chặn.
- Đi chéo bằng code không vượt tốc độ do input được giới hạn độ dài.
- Yaw 90° đổi chuyển động root từ `+Z` sang `+X`.
- Hiệu root mở vòng không lùi ở đường nối và có thể đi qua nhiều chu kỳ.
- Clock tăng khi bị chặn, không tích residual.
- Lệnh trùng bị từ chối và state không đổi.
- Input không hợp lệ bị từ chối trước commit.
- Pause clip và pause gameplay là hai khái niệm riêng.
- Đổi clip kiểm tra tài nguyên mới trước khi thay state.

Các kiểm thử này chỉ chứng minh các tính chất của mô hình đã viết. Chưa kiểm thử chất lượng bước chân, nhập rig, callback của engine, cảm giác điều khiển, va chạm tổng quát hay tính tương thích nền tảng.

## 9. Những ranh giới không nên giấu trong helper

### 9.1. Bộ lọc input không phải bộ giải hoạt ảnh

Hàm `step` vẫn xác minh input và speed ngay cả ở mode root. Điều đó làm schema lệnh thống nhất. Trong hệ thống lớn có thể tách kiểu lệnh theo mode để tránh dữ liệu không dùng, nhưng không được để các giá trị không hữu hạn lan tới transform.

Mode root của demo không dùng input để chọn clip hoặc quay body. Yaw là đầu vào đã quyết định. Khi tích hợp, cần thêm bộ chọn trạng thái và giới hạn đổi hướng; không tuyên bố nhân vật “tự bám input” chỉ vì chương trình có trường input.

### 9.2. Phép chiếu hộp không thay thế collision sweep

Mô hình chỉ có tường biên của vùng tâm lồi. Khi có chậu cây nằm giữa đoạn di chuyển, kiểm tra điểm cuối không phát hiện đường đi xuyên chậu. Một motor thật cần truy vấn hình va chạm/đường quét, giải tiếp xúc và chính sách trượt phù hợp.

Nếu actor lớn hơn phòng, vùng tâm sau thu hẹp rỗng. Factory từ chối; không âm thầm đảo min/max hay nhét nhân vật vào giữa và báo là hợp lệ. Trường hợp phòng nhỏ phải được thiết kế lại hoặc dùng hành vi đặc biệt có tên.

### 9.3. Cùng tổng quãng đi không đồng nghĩa cùng đường đi

Khi yaw thay đổi theo thời gian, xoay tổng delta một lần ở cuối không nhất thiết bằng tích phân từng delta đã xoay trong mỗi tick. Khi va chạm xảy ra, thứ tự xử lý cũng làm quỹ đạo và thời điểm tiếp xúc khác nhau.

Bất biến 30/60/120 trong chương trình chỉ áp dụng ca thẳng, hướng cố định, cùng khoảng thời gian và không bị chặn. Muốn so sánh clip quay cần định nghĩa độ chính xác chấp nhận được và kiểm thử mới; không mở rộng kết luận của ca đơn giản một cách ngầm định.

### 9.4. Hết độ chính xác thời gian là điều kiện đầu vào

Hàm `rootAt` giới hạn tối đa một triệu chu kỳ để không giả vờ số dấu phẩy động luôn giữ được pha vô hạn. Giới hạn này không phải lời khuyên phải khởi động lại game sau một số giờ. Hệ thống sản xuất có thể giữ bộ đếm vòng nguyên và pha hữu hạn, định kỳ tái neo hoặc dùng mốc thời gian khác.

Chọn biểu diễn thời gian dựa trên thời lượng phiên và yêu cầu replay. Quan trọng là có hợp đồng và kiểm thử, không để một giá trị rất lớn âm thầm làm sai bước cực nhỏ.

## 10. Chuyển giữa mode, blend và quyền theo kênh

### 10.1. Chuyển mode ở một ranh giới có thể quan sát

Một yêu cầu đổi mode nên có trạng thái trước/sau và thời điểm áp dụng. Ví dụ “tick 251 bắt đầu root-controlled” cụ thể hơn “lúc clip trông như bắt đầu”. Sau khi chốt mode của tick, nguồn cũ không được commit muộn trong callback khác.

Nếu có delta đã lấy từ bộ hoạt ảnh nhưng chưa dùng, cần biết nó thuộc khoảng nào và mode nào. Đổi mode không được để delta cũ lọt sang chủ sở hữu mới. Hàng đợi cần gắn sequence/timestamp, xóa hoặc tiêu thụ theo đúng chính sách.

Đừng bật/tắt hàng loạt tùy chọn engine mỗi khung hình chỉ để tranh quyền. Thiết kế một adapter có điểm xử lý rõ ràng dễ quan sát hơn. Việc đổi tùy chọn trong engine có thể ảnh hưởng trạng thái đánh giá; phải thử đúng phiên bản dự án.

### 10.2. Blend pose và blend root không phải một lời hứa

Khi trộn hai clip đi bộ và chạy, pose được trộn không bảo đảm đường chân chạm sàn hoàn hảo. Root delta trộn có thể tạo một tốc độ trung gian, nhưng bước chân, pha và hướng của clip cần tương thích.

Một công thức trộn delta như `(1-w)dA + wdB` chỉ có nghĩa khi các delta cùng khoảng thời gian, cùng hệ quy chiếu và chính sách trộn tuyến tính được chọn. Không lấy hiệu hai vị trí root tuyệt đối từ clip có gốc khác nhau rồi gọi là cùng đại lượng.

Nếu clip A quay còn B không quay, phần quay cần phép nội suy/hợp thành đúng, không cộng góc Euler từng thành phần một cách tùy tiện. Sau khi motor ràng buộc chuyển động, pose trộn vẫn có thể không khớp nền.

### 10.3. Đừng sửa chân trượt bằng mọi giá

Giả sử người chơi muốn đi 2,5 m/s nhưng clip tự nhiên đi 2 m/s. Các lựa chọn gồm:

- Điều chỉnh nhịp phát trong một dải hạn chế và đo cảm giác.
- Thay clip phù hợp hơn.
- Dùng blend theo tốc độ với các clip được chuẩn bị tương thích.
- Sửa stride ở tầng hoạt ảnh nếu hệ thống có hỗ trợ và được kiểm chứng.
- Thay đổi tốc độ thiết kế nếu điều đó phù hợp gameplay.

Nhân root delta với 1,25 làm tổng quãng đi thành 2,5 m nhưng không tự sửa tất cả tiếp xúc chân. Nhân cả nhịp lẫn delta 1,25 có thể làm tốc độ trung bình tăng thành `2 × 1,25 × 1,25 = 3,125` m/s, nếu hai hệ số tác động độc lập như giả định. Cần đặt tên rõ “playback rate” và “spatial scale” để tránh chỉnh chồng.

Không dùng root motion để ép collider đi qua vật cản chỉ nhằm giữ chân dính sàn. Ràng buộc thế giới và luật trò chơi phải được tôn trọng; trình bày giải quyết phần thẩm mỹ trong phạm vi còn lại.

## 11. Ánh xạ vào engine mà không sao chép nhầm hợp đồng

### 11.1. Với Unity

Một điểm tích hợp cần khảo sát là `OnAnimatorMove`. Tài liệu mô tả callback xử lý chuyển động hoạt ảnh sau đánh giá trạng thái/hoạt ảnh và trước `OnAnimatorIK`. Dự án có thể dùng nó làm chỗ đọc kết quả rồi giao cho motor; không suy ra callback luôn trùng chính xác với mọi tick vật lý. [Unity: OnAnimatorMove](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/MonoBehaviour.OnAnimatorMove.html)

Trước khi viết adapter, lập bảng:

- Animator đánh giá theo chế độ nào trong phiên bản đang dùng?
- Delta thu được thuộc khoảng nào?
- Motor nhận delta hay vận tốc?
- Root tự động có còn áp dụng không khi mã xử lý?
- Trục Y và yaw thuộc bộ phận nào?
- Collider/body nằm ở đâu trong hierarchy?
- Trạng thái khi animator bị cull, tắt, đổi scene hoặc thay controller là gì?

Chạy cảnh tối thiểu với một clip, một collider và tường, log body/visual riêng. Thêm trọng lực chỉ sau khi đo được một người ghi duy nhất. Không thêm `transform.position += delta` bên cạnh motor đang xử lý cùng nhân vật chỉ vì ví dụ API ngắn làm như vậy trong một bối cảnh khác.

### 11.2. Với Godot

Với Godot 4.5, root motion có thể lấy qua `get_root_motion_position()` và `get_root_motion_rotation()`. Nếu chuyển delta thành velocity cho `CharacterBody3D`, cần chia cho đúng thời gian và xét cách rotation được trích xuất. Các accumulator là giá trị tích lũy/blended, không phải delta luôn an toàn để trừ qua vòng.

Tài liệu `AnimationMixer` cảnh báo rằng trừ accumulator khi animation lặp có thể tạo bước nhảy rời rạc. Ví dụ mở vòng ở bài này giúp hiểu nguyên nhân, nhưng không thay thế hợp đồng root delta của engine. [Godot: AnimationMixer, root motion methods](https://docs.godotengine.org/en/4.5/classes/class_animationmixer.html#class-animationmixer-method-get-root-motion-position-accumulator)

Trong một nhánh 3D hoàn chỉnh, kiểm tra cả thiết lập track và mode đánh giá, không chỉ thêm một dòng chia cho `delta`. Bộ điều khiển hiện có có thể đang sở hữu velocity, trọng lực và nền; root là một nguồn đầu vào mới cần hòa giải, không phải đoạn mã độc lập được gọi thêm ở cuối.

### 11.3. Một thử nghiệm tích hợp có giá trị

Tạo cảnh thử có nền phẳng, tường, góc sân và chỗ đứng cạnh bàn. Dùng đúng một clip, tắt mọi hệ thống điều hướng chưa cần. Quan sát:

1. Không input, body có trôi vì idle không?
2. Khi đi thẳng 1 m, collider và visual có giữ quan hệ ổn định không?
3. Quay nhân vật 90° rồi chạy lại có đúng trục không?
4. Chạm tường 2 s, rời tường có bị bù quãng không?
5. Thay mode hoặc đổi clip giữa chừng có nhảy không?
6. Tạm dừng, tắt/bật nhân vật hoặc chuyển scene có delta cũ không?
7. Camera theo body có giảm hiện tượng visual rời collider không?

Đây là kế hoạch kiểm chứng cần thực hiện trong dự án thật, không phải những việc chương trình Node đã làm. Không ghi “engine PASS” chỉ từ kiểm thử số học.

## 12. Hiệu năng, replay và chơi nhiều người

### 12.1. Chi phí không chỉ nằm ở số phép cộng vị trí

Root motion có thể buộc hệ thống đánh giá phần đồ thị hoạt ảnh cần thiết trước khi chốt chuyển động. Với nhiều nhân vật, culling, tần suất cập nhật và mức chi tiết hoạt ảnh phải ăn khớp gameplay. Nếu bỏ đánh giá nhân vật ngoài camera mà vị trí vẫn phụ thuộc root, quỹ đạo có thể dừng ngoài ý muốn.

Không kết luận root luôn chậm hơn code từ một ví dụ. Cần đo số actor, chi phí animation, physics và chính sách cull thực tế. Một hệ thống code-driven vẫn có thể dùng bộ hoạt ảnh rất nặng.

### 12.2. Tính lặp lại cần nhiều điều kiện

Chương trình có tick tuần tự và đường cong xác định nên thuận lợi cho kiểm thử đơn vị. Điều đó chưa bảo đảm engine cho kết quả bit-identical giữa máy, phiên bản tài nguyên, phép retarget hoặc bộ giải vật lý.

Một bản replay cần lưu hoặc tái tạo đủ thông tin: input, nguồn quyền, clip và phiên bản, pha, rate, quá trình chuyển trạng thái, thời điểm hiệu chỉnh cùng trạng thái mô phỏng liên quan. Nếu chỉ lưu “đang walk”, hai máy có thể ở hai pha khác nhau và trích hai delta khác nhau.

### 12.3. Ai có thẩm quyền vị trí trên mạng?

Trong một thiết kế máy chủ có thẩm quyền, client phát clip đẹp không mặc nhiên quyết định vị trí cuối được chấp nhận. Motion request phải đi qua luật mô phỏng của hệ thống. Root motion là nguồn sinh đề xuất; quyền xác nhận thuộc kiến trúc mạng đã chọn.

Không gửi mỗi root sample rồi cho rằng đã giải đồng bộ. Cần xét độ trễ, dự đoán, tái mô phỏng, phiên bản clip và hiệu chỉnh. Khi vị trí được hiệu chỉnh, delta cũ chưa tiêu thụ phải được tái neo; làm mượt visual không được lén thay đổi vị trí có thẩm quyền.

Bài chỉ chỉ ra ranh giới trách nhiệm, không triển khai một giao thức mạng hay tuyên bố có giải pháp chống gian lận hoàn chỉnh.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân nên kiểm tra | Cách kiểm tra và hướng sửa |
|---|---|---|
| Tốc độ tăng gần gấp đôi | Motor và root cùng commit một ý định | Log mọi nơi ghi body theo tick; chọn một nguồn mặt phẳng |
| Càng tăng FPS càng đi chậm | Root delta bị nhân `dt` thêm lần nữa | So đơn vị đầu/ra; chỉ nhân thời gian khi nguồn là vận tốc |
| Quay nhân vật thì đi lệch hướng | Nhầm local/world hoặc xoay hai lần | Thử yaw 0° và 90° với cùng delta; ghi rõ frame dữ liệu |
| Mesh đi khỏi collider rồi bật lại | Root chỉ áp dụng lên visual | Hiển thị marker của body/visual; nối extractor vào motor đúng chỗ |
| Đi nhanh dù body và visual đều có vẻ đúng | Root còn nằm trong pose sau khi body đã nhận delta | Kiểm tra thiết lập extraction/import thay vì zero tùy tiện xương hông |
| Giật lùi ở mỗi vòng | Trừ hai mẫu đã modulo | Dùng delta của engine hoặc extractor có xử lý vòng |
| Nhảy khi đổi clip | Mốc mẫu của clip cũ được trừ với clip mới | Tái neo lịch sử theo clip và trạng thái |
| Rời tường thì phóng tới | Tích lũy residual bị chặn | Bỏ phần không thực hiện theo chính sách; test giữ vào tường rồi thả |
| Pause hoạt ảnh nhưng nhân vật vẫn đi | Chỉ đặt rate bằng 0, motor code còn chạy | Tách pause gameplay/animation; kiểm tra lệnh motor có còn phát không |
| Footstep dồn hoặc lặp sau seek | Sự kiện bị xử như root delta đơn giản | Định nghĩa chính sách seek/hướng phát và chống trùng riêng |
| Ngoài camera nhân vật ngừng đi | Culling hoạt ảnh đã bỏ nguồn root | Kiểm tra mode cull và quyền vị trí; không phụ thuộc pose bị bỏ mà không có fallback |
| Chân trượt dù tổng quãng đúng | Sai pha, clip không phù hợp hoặc va chạm đã đổi hành trình | So tốc độ thực tế, pha và điều kiện nền; không vượt ràng buộc để che lỗi |
| Chỉ lỗi khi frame bị trễ | Delta quá lớn hoặc lịch đánh giá lệch motor | Log khoảng thời gian; dùng substep/bộ đệm theo hợp đồng, không áp lại delta |
| Nhảy sau khi tắt rồi bật actor | Delta cũ còn trong hàng đợi | Xóa/rebase theo vòng đời và sequence trước tick tiếp |

Thứ tự điều tra hiệu quả là: quyền ghi → đơn vị → không gian → đồng hồ → vòng/đổi clip → va chạm → chất lượng pose. Nếu collider đã đi sai 2 m, chỉnh blend time thường chỉ làm lỗi khó quan sát hơn.

## Bài thực hành

Các bài độc lập, trừ khi một bài nói rõ các tick liên tiếp. Dùng mét, giây và quy ước yaw của bài. Không cần engine để giải bài 1–5.

### Bài 1. Kiểm tra đơn vị

Một bộ hoạt ảnh trả delta 0,036 m cho khoảng đánh giá 0,018 s. Motor A nhận delta, motor B nhận vận tốc.

- Gửi giá trị nào cho từng motor?
- Nếu ai đó nhân delta với 0,018 rồi gửi motor A, nhân vật đi bao xa trong khoảng đó?
- Tốc độ tương đương của kết quả sai là bao nhiêu?

Đầu ra là bảng ba trường hợp kèm đơn vị và lời giải thích nguồn sai số.

### Bài 2. Đi qua vòng

Dùng đúng clip `T=1 s, D=2 m` và curve ở mục 5.

- Tính delta từ 0,75 đến 1,25 s.
- Tính delta từ 0,75 đến 3,25 s.
- Tính hiệu sai nếu chỉ lấy hai pha 0,75 và 0,25 rồi trừ vị trí trong một vòng.
- Nêu phạm vi mà công thức `kD+s(u)` được dùng trong bài.

Đầu ra là ba giá trị số với độ chính xác 6 chữ số sau dấu phẩy và một giới hạn mô hình.

### Bài 3. Quay và chạm tường

Một actor ở `(x,z)=(4,95;0)` m trong vùng tâm `[-5;5]²`. Root delta cục bộ của tick là `(0;0,12)` m, yaw 90°. Tick dài 0,06 s.

- Tính desired ở thế giới.
- Tính actual, residual và tốc độ thực tế theo mô hình hộp.
- Tính satisfaction theo công thức ở mục 7.
- Nêu ít nhất một phản hồi hoạt ảnh hợp lý; không được tích nợ residual.

Các dữ kiện là của riêng bài này, không lấy trạng thái cuối chương trình.

### Bài 4. Chuyển quyền không bù quãng cũ

Actor bắt đầu ở `(x,z)=(0;0)` m, xa tường. Clip đi thẳng có `T=1 s`, `D=2 m`, curve ở mục 5 và `rate=1`. Hai tick liên tiếp đều dài 0,25 s, yaw 0, input thế giới `(0;1)`, speed 2,5 m/s. Tick đầu mode code, tick sau mode root. Đồng hồ clip tiến trong cả hai tick.

- Tính body sau tick đầu.
- Tính delta root được phép của tick sau.
- Tính body cuối.
- Nếu extractor ngừng cập nhật mốc trong tick code rồi lấy delta từ 0 đến 0,5 s ở tick sau, body sẽ thành bao nhiêu? Chênh lệch vì sao?

### Bài 5. Phân biệt hai hệ số

Clip gốc đi 2 m mỗi 1 s. Trong trường hợp không bị chặn, coi tăng playback rate chỉ rút ngắn thời gian phát, spatial scale chỉ nhân delta.

- Rate 1,25, scale 1: tốc độ trung bình?
- Rate 1, scale 1,25: tốc độ trung bình?
- Rate 1,25, scale 1,25: tốc độ trung bình?
- Hai trường hợp đầu có cùng tốc độ trung bình. Vì sao chưa thể kết luận chất lượng chân giống nhau?
- Nếu rate 0 trong mode code, speed vẫn 2,5 m/s và dt 0,1 s, body có đi không theo demo?

### Bài 6. Thiết kế thử nghiệm tích hợp

Trong engine bạn dùng, chuẩn bị một nhân vật, một clip đi và một tường. Chọn trước ai giữ trục đứng, ai giữ yaw và callback nào chuyển delta đến motor.

Viết kế hoạch có đầu vào, log, tiêu chí đạt và giới hạn bằng chứng cho bốn ca: không bị chặn; giữ vào tường rồi thả; đổi clip giữa chừng; tắt/bật actor. Nếu chưa chạy engine, nộp kế hoạch và ghi “chưa thực hiện”, không tự điền kết quả đạt.

<details>
<summary>Đối chiếu bài tập sau khi tự làm</summary>

**Bài 1.** Motor A nhận 0,036 m. Motor B nhận `0,036/0,018 = 2` m/s. Giá trị sai `0,036 × 0,018 = 0,000648` m làm tốc độ thực chỉ 0,036 m/s trong khoảng 0,018 s. Delta đã tích hợp thời gian; nhân thêm một lần làm sai đơn vị và độ lớn.

**Bài 2.** Delta đúng lần lượt là `1 - 2/π = 0,363380` m và `5 - 2/π = 4,363380` m. Hiệu sai trong một vòng là `s(0,25)-s(0,75) = -1 - 2/π = -1,636620` m. Cách mở vòng trong bài dành cho tịnh tiến thẳng không có quay root tích lũy; không tự áp dụng cho clip mỗi vòng lại đổi hướng.

**Bài 3.** Desired thế giới xấp xỉ `(0,12;0)` m. Biên chỉ còn 0,05 m theo X, nên actual `(0,05;0)`, residual `(0,07;0)`. Tốc độ thực `0,05/0,06 = 0,833333` m/s. Satisfaction `0,05/0,12 = 0,416667`. Có thể chuyển về tư thế dừng hoặc gián đoạn bước theo thiết kế; phần 0,07 m không được lưu để bù khi thoát tường.

**Bài 4.** Tick đầu đi `2,5 × 0,25 = 0,625` m. Tick sau chỉ lấy đoạn clip 0,25–0,5 s, tức `0,5 + 1/π = 0,818310` m. Vị trí cuối `1,443310` m. Nếu lấy từ 0 đến 0,5 s thì cộng 1 m, body thành 1,625 m: thừa `0,181690` m của khoảng clip đã trôi qua khi code sở hữu body.

**Bài 5.** Ba tốc độ là 2,5; 2,5; 3,125 m/s. Rate đổi tốc độ thời gian của tư thế; spatial scale đổi quan hệ quãng dịch chuyển và pose mà không nhất thiết đổi nhịp. Cùng trung bình không đủ bảo đảm các thời điểm đặt chân giống nhau. Theo demo, rate 0 chỉ đứng đồng hồ clip; mode code vẫn đi `2,5 × 0,1 = 0,25` m.

**Bài 6.** Một kế hoạch đạt yêu cầu phải nêu được nguồn delta, đơn vị, khung tọa độ và một người commit. Log cần body trước/sau, visual tương đối, tick hoặc mốc đánh giá, clip/time và desired/actual. Ca tường không cho xuyên và không bù residual sau khi thả; đổi clip không cộng chênh gốc; tắt/bật không áp dụng delta cũ. Cần đo bằng scene thật mới kết luận tích hợp đã đạt; ảnh model đứng đúng ở một khung không chứng minh toàn bộ hành vi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao root motion vẫn cần một motor dù engine có tùy chọn tự áp dụng?
2. Một clip có hông nhấp nhô nhưng root delta Y bằng 0 có mâu thuẫn không?
3. Cần biết những gì trước khi đổi root delta thành velocity?
4. Tại sao không cộng đồng thời code delta và root delta cho cùng bước đi?
5. Vì sao collider đứng đúng chưa đủ nếu visual vẫn mang quỹ đạo root cũ?
6. Điều gì xảy ra nếu dùng pose accumulator như delta qua điểm lặp?
7. Khi va chạm làm actual nhỏ hơn desired, vì sao không mặc định giảm clock clip theo tỷ lệ đó?
8. Kiểm thử Node trong bài chưa chứng minh được ba điều gì của một dự án engine thật?

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. **Root là đề xuất, motor là nơi giải ràng buộc.** Engine có thể tự chuyển body trong một cấu hình cụ thể, nhưng vẫn cần biết ai xử lý va chạm, trọng lực và giới hạn. Tự cộng thêm một nguồn vị trí bên cạnh cơ chế ấy có thể áp dụng cùng chuyển động hai lần.
2. **Không mâu thuẫn.** Hông có thể nhấp nhô trong pose tương đối, trong khi cấu hình extraction không lấy thành phần đó làm hành trình body. Cần xem track và tùy chọn nhập, không suy root delta chỉ từ chuyển động nhìn thấy của một xương.
3. **Biết đơn vị, khoảng đánh giá dương và hệ tọa độ.** Delta tính bằng mét phải chia cho đúng thời gian tạo ra nó để thành m/s, rồi chuyển không gian đúng một lần nếu cần. Chia bằng thời gian render khác khoảng đánh giá có thể làm tốc độ sai dù phép chia không báo lỗi.
4. **Hai delta thường là hai mô tả của cùng ý định.** Cộng cả hai làm nhân vật đi quá quãng dự kiến. Một hybrid hợp lệ phải tách quyền theo kênh hoặc trạng thái, chẳng hạn code giữ độ cao còn root đề xuất mặt phẳng, rồi qua một lần commit.
5. **Body và visual có thể đang biểu diễn hành trình hai lần.** Nếu body đã nhận root delta mà rig vẫn giữ phần dịch chuyển toàn cục ấy, mesh sẽ lệch collider hoặc đi quá xa. Sửa cấu hình extraction và hierarchy; không che bằng nội suy hay zero mọi xương hông.
6. **Qua điểm lặp có thể phát sinh bước nhảy giả.** Accumulator là giá trị blend/lấy mẫu, không mặc nhiên là delta đã mở vòng. Hiệu giữa cuối và đầu clip có thể âm dù nhân vật đi tới; dùng API delta đúng hợp đồng hoặc extractor được kiểm chứng cho loại biến đổi đó.
7. **Actual nhỏ còn pha hoạt ảnh là hai vấn đề khác nhau.** Tự giảm clock theo satisfaction có thể tạo vòng phản hồi giữa pha, delta và va chạm, gây dao động hoặc làm hành động không kết thúc. Chọn rõ chính sách dừng, gián đoạn hay chấp nhận sai lệch pose; phần residual không được biến thành nợ dịch chuyển.
8. **Chưa chứng minh rig/extraction, tích hợp physics/callback, hay chất lượng cảm nhận.** Node chỉ kiểm mô hình số và các bất biến của mã đã chạy. Nhập model đúng, body không xuyên trong cảnh thật và bước chân dễ chịu cần ba nhóm kiểm chứng tương ứng trong engine; không đổi nhãn kiểm thử số học thành chứng nhận tích hợp.

</details>

Trước khi đưa vào nguyên mẫu, hãy ghi được một câu ngắn theo mẫu: “Trong trạng thái này, nguồn ___ đề xuất kênh ___; motor ___ chốt vị trí tại ___; phần bị chặn được ___; visual theo ___.” Nếu còn một chỗ trống, thiết kế quyền chuyển động vẫn chưa hoàn tất.

## Checklist nghiệm thu

- [ ] Ghi rõ mỗi trạng thái dùng code hay root cho mặt phẳng, ai giữ độ cao và ai giữ yaw.
- [ ] Liệt kê tất cả nơi có thể ghi body; trong một tick chỉ còn một đường commit hợp lệ.
- [ ] Đánh dấu đơn vị của nguồn và motor; thử delta 0,04 m trong 0,02 s mà không nhân thời gian hai lần.
- [ ] Thử yaw 0° và 90° để xác nhận local/world và không xoay delta hai lần.
- [ ] Quan sát body, collider và visual bằng marker riêng; phần root đã trích không còn được áp dụng lại trong rig.
- [ ] Kiểm tra qua một vòng và nhiều vòng của clip; không lấy hiệu hai pha modulo làm delta tổng.
- [ ] Giữ actor vào tường rồi thả; không xuyên giới hạn và không bù phần residual đã bị bỏ.
- [ ] Đổi code sang root ở tick được ghi log; chỉ áp dụng delta của khoảng hiện tại, không quãng clip bị bỏ trước đó.
- [ ] Đổi clip, seek, teleport và tắt/bật actor theo chính sách tái neo; không còn delta hoặc lệnh trùng từ trạng thái cũ.
- [ ] Phân biệt pause clip với pause gameplay bằng một ca rate 0; xác minh đúng nguồn nào vẫn được phép di chuyển.
- [ ] Chạy ví dụ số, đối chiếu JSON và thử lệnh sai; state phải giữ nguyên khi lệnh bị từ chối trước commit.
- [ ] Ghi riêng kết quả chưa thực hiện trong engine; chỉ kết luận về rig, physics, culling và chất lượng chân sau khi đo đúng cảnh/phiên bản.

## Tài liệu tham khảo

Các tài liệu sau được đối chiếu theo phiên bản ghi trong liên kết. Những con số, curve, khu vườn và chương trình là mô hình học tập tự xây dựng; tài liệu engine không xác nhận kết quả thử nghiệm của dự án bạn.

1. [Unity 6.0 — How Root Motion works](https://docs.unity3d.com/6000.0/Documentation/Manual/RootMotion.html): Body/Root Transform, phân tách pose và quỹ đạo, cấu hình clip. Đọc để hiểu dữ liệu nhập trước khi sửa motor.
2. [Unity 6.0 — Animator.deltaPosition](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Animator-deltaPosition.html): hợp đồng delta từ lần đánh giá hoạt ảnh.
3. [Unity 6.0 — MonoBehaviour.OnAnimatorMove](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/MonoBehaviour.OnAnimatorMove.html): điểm xử lý chuyển động hoạt ảnh, cần đối chiếu lịch cập nhật của dự án.
4. [Unity 6.0 — CharacterController.Move](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/CharacterController.Move.html): API nhận độ dời và xử lý ràng buộc, không tự áp dụng trọng lực.
5. [Godot 4.5 — Using AnimationTree: Root motion](https://docs.godotengine.org/en/4.5/tutorials/animation/animation_tree.html#root-motion): chọn track và lấy motion delta thay vì để visual tự rời body.
6. [Godot 4.5 — AnimationMixer](https://docs.godotengine.org/en/4.5/classes/class_animationmixer.html): `root_motion_local`, các delta/accumulator và giới hạn khi trừ giá trị tích lũy qua vòng.

Đọc tiếp hiệu quả nhất là dựng cảnh đo tối thiểu với đúng một nguồn vị trí, rồi mới bổ sung blend, nền di động và quy tắc chơi nhiều người. Đừng bắt đầu bằng cách bật mọi tùy chọn root và cố làm mượt các triệu chứng xuất hiện sau đó.
