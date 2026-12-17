# Xử lý xuyên vật thể, mắc kẹt và tiếp xúc trên bề mặt

> **Trọng tâm bài học:** Tách phát hiện va chạm trên đường đi, phục hồi chồng lấn và xác định hỗ trợ cuối bước để nhân vật không xuyên tường, dính góc hoặc đứng đất giả. **Nguyên tắc cốt lõi:** Chỉ loại phần chuyển động đi vào bề mặt, giữ phần tiếp tuyến và phần rời mặt; mọi vòng giải phải có giới hạn, có kiểm chứng và báo rõ khi không tìm được nghiệm.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt overlap, sweep và truy vấn hỗ trợ mặt đất qua đầu vào, đầu ra của từng phép hỏi.
2. Tính vị trí chạm, tỉ phần đường đi và khoảng hở skin trong mô hình AABB tĩnh.
3. Tách hiệu chỉnh vị trí khỏi loại bỏ vận tốc đi vào bề mặt để tránh tích lũy vận tốc rơi.
4. Áp dụng pháp tuyến để trượt, nhận biết sàn và xử lý nhiều tiếp xúc mà vẫn cho phép rời mặt.
5. Chọn riêng skin, dung sai thời điểm và độ dài probe theo đơn vị, tỉ lệ thế giới.
6. Kiểm chứng bộ điều khiển bằng các ca tường mỏng, góc, mép, spawn sai và không đủ chỗ; giải thích vì sao tăng vòng giải không thay được sweep.

## 1. Bối cảnh và kiến thức cần có

Một nhân vật đứng yên trên sàn vẫn đang tham gia vào một bài toán va chạm. Trọng lực muốn đưa nhân vật xuống, sàn phải ngăn chuyển động ấy, còn bộ điều khiển vẫn phải cho phép đi ngang, nhảy lên và rời mép. Nếu chỉ có lệnh “có chồng lấn thì đẩy ra”, nhân vật rất dễ rung, dính tường hoặc lọt qua một vật cản mỏng.

Bài này xây dựng cách suy nghĩ và một bộ điều khiển hình học 2D nhỏ để phân biệt ba vấn đề:

- **Xuyên vật thể:** đường đi đi qua vật cản nhưng phép kiểm tra không phát hiện kịp.
- **Chồng lấn và mắc kẹt:** hình va chạm đã nằm bên trong vật cản, hoặc các ràng buộc không cho phép đi theo hướng mong muốn.
- **Tiếp xúc bề mặt:** giữ các ràng buộc cần thiết mà không chặn phần chuyển động hợp lệ.

Phạm vi chính là nhân vật do mã điều khiển vị trí hoặc vận tốc, môi trường tĩnh và nguyên mẫu trò chơi. Phần mở rộng đề cập dốc, nền di động và đồng bộ nhiều người. Đây không phải một bộ giải vật rắn tổng quát: phản lực, mô-men quay, chồng hộp động và tương tác hai chiều nên do hệ vật lý phù hợp xử lý.

Bạn cần biết vector 2D, tích vô hướng, hình chữ nhật bao song song trục (AABB), vận tốc và bước thời gian. Trong toàn bộ ví dụ, trục `+x` hướng sang phải, `+y` hướng lên; độ dài tính bằng đơn vị thế giới. Nếu engine dùng `+y` hướng xuống, hãy đổi vector hướng lên và dấu trọng lực một cách nhất quán.

## 2. Những câu hỏi không thể thay thế cho nhau

| Câu hỏi | Truy vấn phù hợp | Kết quả điển hình |
|---|---|---|
| Hai hình có đang chồng lấn không? | Overlap hoặc distance/penetration query | Cặp hình, độ sâu, hướng tách |
| Nếu đi theo đoạn này, sẽ gặp gì trước? | Shape cast, sweep hoặc CCD | Tỉ phần đường đi, pháp tuyến, hình bị chạm |
| Có bề mặt đi được ngay dưới chân không? | Cast ngắn theo hướng xuống, xét hình và pháp tuyến | Bề mặt đỡ, khoảng cách, vận tốc nền |
| Đường ngắm của một điểm có bị chắn không? | Ray cast | Điểm và pháp tuyến giao cắt |

Ray cast từ tâm không thay thế shape cast cho toàn thân. Tâm có thể đi lọt qua một lỗ mà vai hoặc đầu không lọt. Ngược lại, overlap ở đích không biết đường đi trước đó đã xuyên qua tường rồi ra ngoài.

Tài liệu hình học của Box2D phân biệt rõ các nhóm truy vấn như ray/shape cast, contact manifold và time of impact. Khi tích hợp engine, hãy kiểm tra hợp đồng của từng API, đặc biệt cách xử lý hình bắt đầu chồng lấn và chuyển động quay. [Box2D: Collision](https://box2d.org/documentation/md_collision.html).

### 2.1. Ví dụ xuyên một vách mỏng

Một nhân vật đi ngang từ tâm `x = 0` đến `x = 5` trong một bước. Vách chiếm `x ∈ [3, 3.05]`; nửa bề rộng nhân vật là `0.3`.

- Ở đầu bước, nhân vật chưa chạm vách.
- Ở cuối bước, nhân vật đã ở bên kia và cũng không chạm vách.
- Kiểm tra overlap ở hai đầu đều trả về không.
- Tuy nhiên, trong đường đi liên tục, cạnh phải nhân vật gặp mặt trái vách khi tâm đạt `x = 2.7`.

Đây là lỗi bỏ sót theo thời gian, không phải thiếu lực đẩy ra. Không có contact nào để tăng độ cứng của bộ giải.

Một dấu hiệu rủi ro hữu ích là:

```text
quãng đường mỗi bước = tốc độ tương đối × thời gian bước
```

So sánh quãng đường ấy với độ dày vật cản và kích thước đặc trưng của hình va chạm. Đây chỉ là cảnh báo: nó không phải một điều kiện bảo đảm an toàn cho mọi hình học, hướng đi hoặc chuyển động quay.

### 2.2. Không gộp mọi “kẹt” vào cùng một lỗi

Một nhân vật không tiến được có thể đang:

- đâm thẳng vào tường hợp lệ;
- đứng trong hành lang hẹp hơn thân;
- chồng lấn do điểm xuất hiện sai;
- bị hai mặt cùng chặn;
- mất chuyển động tiếp tuyến do phản hồi sai;
- liên tục va vào cạnh nội bộ giữa các ô sàn;
- bị bề mặt di động ép vào trần.

Chỉ trường hợp đầu tiên là phản hồi mong muốn đơn giản. Trường hợp hành lang không đủ rộng không có nghiệm hình học ở đó; không có epsilon nào làm thân thật sự lọt qua mà vẫn giữ nguyên luật va chạm.

## 3. Đặt bất biến trước khi chỉnh tham số

Một bộ điều khiển dễ kiểm chứng cần vài bất biến rõ ràng:

1. **Không xuyên quá dung sai đã định** sau một bước thành công.
2. **Không đi sâu thêm vào contact chặn:** thành phần chuyển động tương đối vào mặt bị loại bỏ.
3. **Không tự xóa chuyển động rời mặt:** người chơi phải đi ra khỏi tường và nhảy khỏi sàn.
4. **Mỗi vòng lặp phải tiến triển:** đi thêm được, bỏ được một thành phần chuyển động, hoặc dừng có lý do.
5. **Có giới hạn chi phí:** số sweep, số vòng phục hồi và số bước vật lý đều có ngân sách.
6. **Không có nghiệm thì báo trạng thái thất bại**, không âm thầm dịch chuyển tới một vị trí tùy ý.

Bất biến thứ hai là điều kiện một phía. Với pháp tuyến đơn vị `n` hướng từ vật cản ra nhân vật và độ dời còn lại `r`:

```text
r · n < 0  : đang đi vào mặt
r · n = 0  : đi tiếp tuyến
r · n > 0  : đang rời mặt
```

Nếu `r · n < 0`, phép trượt đơn giản là:

```text
r_mới = r − (r · n)n
```

Nếu `r · n >= 0`, giữ nguyên `r`. Việc luôn chiếu bất kể dấu sẽ xóa cả chuyển động thoát ra, tạo cảm giác “nam châm hút tường”.

Ví dụ tường ở bên phải có `n = (-1, 0)`. Với `r = (2, -0.4)`, tích vô hướng bằng `-2`; kết quả là `(0, -0.4)`. Nhân vật ngừng đi xuyên tường nhưng vẫn rơi. Với `r = (-2, 0)`, tích vô hướng dương, nên nhân vật được đi sang trái bình thường.

## 4. Ngăn xuyên trước, phục hồi chồng lấn sau

Hai cơ chế cần cùng tồn tại nhưng có vai trò khác nhau.

### 4.1. Ngăn xuyên bằng sweep

Thay vì đặt ngay vào vị trí đích:

1. Tạo độ dời mong muốn cho bước vật lý.
2. Quét **toàn hình** theo độ dời.
3. Chọn va chạm sớm nhất, không chọn vật đầu tiên trong danh sách.
4. Tiến đến thời điểm chạm.
5. Loại phần độ dời còn lại đi vào mặt.
6. Quét lại phần còn lại, vì đường trượt có thể gặp mặt khác.

Tỉ phần va chạm `t` thuộc đoạn `[0, 1]` biểu diễn phần của **độ dời đang xét**. Sau một lần chạm, phần chưa sử dụng là `(1 - t)r`, không phải toàn bộ `r` ban đầu.

```mermaid
flowchart TD
    A["Nhận độ dời mong muốn"] --> B["Phục hồi overlap đầu bước"]
    B --> C{"Vị trí đã hợp lệ?"}
    C -->|Không| D["Trả lỗi overlap-unresolved"]
    C -->|Có| E["Sweep phần độ dời còn lại"]
    E --> F{"Có va chạm sớm nhất?"}
    F -->|Không| G["Dùng hết phần độ dời còn lại"]
    F -->|Có| H["Tiến đến chạm và clip các pháp tuyến"]
    H --> I{"Còn phần dư, tiến triển và ngân sách?"}
    I -->|Có| E
    I -->|Không| J["Kết thúc và ghi cờ truncated nếu còn phần dư"]
    G --> K["Sửa vận tốc và dò hỗ trợ cuối bước"]
    J --> K
    K --> L["Công bố trạng thái cho gameplay"]
```

Nhánh phục hồi thất bại không đi qua bước công bố vị trí an toàn. Nhánh hết ngân sách vẫn trả phần chuyển động đã làm được, nhưng phải giữ thông tin rằng yêu cầu chưa được thực hiện hết.

### 4.2. Chia bước và CCD không hoàn toàn giống nhau

Chia nhỏ bước giúp giới hạn độ dời và cải thiện một số tình huống. Nhưng nếu không chứng minh được giới hạn hình học, kiểm tra rời rạc ở nhiều mẫu vẫn có thể bỏ sót vật cản.

CCD là nhóm kỹ thuật xét va chạm trong khoảng chuyển động; một triển khai có thể dùng time of impact, speculative contact hoặc cách khác. Nó không mặc nhiên bảo đảm mọi cặp hình, mọi phép quay và mọi chế độ body đều được bao phủ. Kiểm tra khả năng cụ thể của engine.

Trong nguyên mẫu có sẵn engine:

- Bật chế độ liên tục phù hợp cho đối tượng thực sự cần.
- Dùng API di chuyển vật lý thay vì sửa transform sau bước giải.
- Kiểm tra layer, mask và loại body trước khi kết luận CCD hỏng.
- Không dùng CCD để hợp thức hóa việc teleport xuyên một vùng dài.

### 4.3. Phục hồi overlap có giới hạn

Overlap ban đầu có thể đến từ điểm spawn, thay kích thước collider khi đứng dậy, tải bản đồ hoặc hiệu chỉnh mạng.

Một cách phục hồi đơn giản cho AABB là tìm vector tịnh tiến ngắn nhất ra khỏi một hình đang chồng lấn, dịch theo vector đó rồi truy vấn lại. Với nhiều vật cản, sửa một overlap có thể tạo overlap khác. Vì thế phải có:

- giới hạn vòng lặp;
- kiểm tra sau phục hồi;
- chặn độ dịch bất thường theo quy tắc trò chơi;
- đường xử lý không có nghiệm.

Không coi vị trí sau vòng cuối là “đã an toàn” nếu chưa truy vấn lại. PhysX có cơ chế phục hồi overlap cho character controller, nhưng cũng phân biệt nó với sweep và khoảng đệm tiếp xúc. Đó là các lớp bảo vệ bổ sung, không phải một lời hứa rằng mọi điểm xuất hiện đều sửa được. [PhysX 5.3.1: Character Controllers](https://nvidia-omniverse.github.io/PhysX/physx/5.3.1/docs/CharacterControllers.html).

Một chính sách sản phẩm hợp lý: thử hiệu chỉnh nhỏ, nếu thất bại thì trả về vị trí an toàn gần nhất **đã được kiểm tra lại trong cảnh hiện tại**, hoặc chuyển sang điểm phục hồi do trò chơi quản lý. Không dùng tốc độ cực lớn để “bắn nhân vật ra ngoài”.

## 5. Khoảng đệm không phải một hằng số dùng cho mọi thứ

Giữ hai mặt ở đúng khoảng cách bằng không trong số thực dấu phẩy động dễ làm truy vấn thay đổi qua lại giữa “chạm” và “không chạm”. Một lớp đệm hình học nhỏ, thường gọi là skin hoặc contact margin, có thể giúp bộ điều khiển ổn định hơn.

Nhưng cần tách các đại lượng sau:

| Đại lượng | Đơn vị | Mục đích |
|---|---|---|
| Skin | Độ dài thế giới | Giữ khoảng cách nhỏ quanh hình |
| Dung sai phép tính vị trí | Độ dài thế giới | Tránh phân loại nhiễu sát biên |
| Dung sai so sánh thời điểm | Tỉ phần không đơn vị | Gộp va chạm gần đồng thời |
| Độ dài dò sàn | Độ dài thế giới | Tìm hỗ trợ dưới chân |
| Giới hạn tiến triển | Độ dài hoặc bình phương độ dài | Dừng vòng lặp không còn ý nghĩa |

Không cộng một epsilon độ dài trực tiếp vào tỉ phần `t`. Nếu một thuật toán lùi lại theo khoảng cách dọc đường đi, cần đổi:

```text
t_lùi = khoảng_lùi / độ_dài_đường_đi
```

Với đường đi gần bằng không, phải xử lý riêng để tránh chia cho không.

Trong ví dụ ở cuối bài, thân cao `1.6`, rộng `0.6`, skin bằng `0.002`. Đây là bộ số minh họa cho thế giới đó, không phải cấu hình tối ưu cho mọi game. Skin quá lớn làm nhân vật lơ lửng, mất chỗ qua khe hoặc bị cản từ xa. Skin quá nhỏ có thể khiến phép sweep nhạy với sai số.

**Không vừa mở rộng vật cản thêm skin, vừa lùi một skin nữa mà không chủ đích.** Khi đó khoảng hở bị tính hai lần. Ví dụ của bài dùng vật cản đã mở rộng bởi thân cộng skin và tiến thẳng tới biên của miền mở rộng.

## 6. Vì sao nhân vật vẫn mắc kẹt ở góc?

### 6.1. Một mặt không đủ mô tả một góc

Ở góc sàn và tường, hai ràng buộc cùng tồn tại:

```text
sàn   : r_y >= 0
tường : r_x <= 0        (tường ở bên phải)
```

Độ dời vào góc `(1, -1)` không còn thành phần hợp lệ sau khi áp cả hai. Dừng lại là đúng; rung hoặc đi xuyên mới sai.

Nếu chỉ lưu pháp tuyến của lần chạm cuối, bộ điều khiển có thể sửa sàn rồi lại đi vào tường, hoặc ngược lại. Cần xem xét các mặt chặn đang hoạt động và lặp đến giới hạn.

Ở bài toán mặt nghiêng tổng quát, chiếu qua mặt thứ hai có thể làm vi phạm mặt thứ nhất. Khi đó phải kiểm tra lại tập ràng buộc hoặc dùng bộ giải nhiều mặt phù hợp. Trong 3D, hai mặt có thể cho phép trượt dọc giao tuyến; không phải cứ có hai contact là phải khóa toàn bộ chuyển động.

Box2D trình bày một hướng giải character mover bằng các mặt va chạm và tối ưu vị trí gần mục tiêu. Đây là lựa chọn khác với vòng clip-and-slide đơn giản trong bài, hữu ích khi cần xử lý tập ràng buộc thống nhất. [Box2D: Character Mover](https://box2d.org/documentation/md_character.html).

### 6.2. Chạm tại t = 0 không nhất thiết là lỗi

Nếu đang đứng sát tường và bấm đi vào tường, sweep có thể trả về `t = 0`. Bộ điều khiển cần bỏ thành phần đi vào rồi thử phần tiếp tuyến.

Nếu vẫn gọi lại cùng một sweep với cùng vị trí, cùng độ dời, cùng pháp tuyến mà không thay đổi gì, vòng lặp sẽ đứng tại chỗ. Hãy ghi nhận lý do dừng và ngân sách đã dùng. Không giải quyết bằng vòng `while (true)`.

Ngược lại, khi đang sát tường và đi ra xa, không được xem mặt đó là vật chặn ở `t = 0`.

### 6.3. Ghép ô sàn và cạnh nội bộ

Nhân vật có thể mắc tại mối nối giữa hai collider tạo nên cùng một sàn. Trước khi chỉnh bộ điều khiển:

- kiểm tra hai ô có lệch độ cao rất nhỏ không;
- kiểm tra cạnh nội bộ có đang được coi là tường không;
- cân nhắc ghép các ô liền nhau thành biên ngoài;
- chọn hình nhân vật có đáy bo phù hợp nếu luật di chuyển cho phép;
- tránh nhiều mặt gần trùng nhau hoặc collider trang trí không cần thiết.

Làm sạch hình học thường hiệu quả hơn tăng số lần giải. Tuy nhiên, không xóa các bậc thật mà người chơi phải bị chặn; cần tách lỗi nhập liệu khỏi chủ ý thiết kế màn chơi.

## 7. Tiếp xúc ổn định: sàn, tường, trần và mép

### 7.1. Phân loại bằng hướng lên

Cho vector hướng lên đơn vị `u`, pháp tuyến đơn vị `n`, góc dốc lớn nhất đi được là `θ_max`:

```text
n · u >= cos(θ_max)  => ứng viên mặt đi được
```

Ví dụ `θ_max = 45°`, ngưỡng xấp xỉ `0.7071`. Một mặt có `n · u = 0.5` dốc hơn ngưỡng nên không được coi là sàn.

Phải thống nhất pháp tuyến hướng từ mặt ra nhân vật. Nếu đảo hướng pháp tuyến ở một loại query, cùng công thức có thể nhận trần thành sàn.

Phân loại hình học chưa đủ: nền một chiều, mặt không cho đứng, đối tượng đang biến mất hoặc bề mặt có luật riêng còn cần bộ lọc gameplay.

### 7.2. Grounded là kết quả, không phải ký ức vĩnh viễn

Nếu chỉ đặt `grounded = true` khi có va chạm và không xóa lại, nhân vật có thể tiếp tục nhảy giữa không trung sau khi rời mép.

Nếu chỉ dựa vào va chạm trong độ dời hiện tại, nhân vật đứng yên với độ dời bằng không lại có thể bị báo không đứng đất.

Một cách tổ chức:

1. Lưu trạng thái bước trước khi cần cho logic nhảy.
2. Khởi tạo tập contact mới, không giữ nguyên tập của bước trước.
3. Thực hiện di chuyển và thu contact của bước hiện tại.
4. Dò hỗ trợ ở vị trí cuối bằng cast ngắn có hình dạng phù hợp.
5. Kiểm tra pháp tuyến, khoảng cách, mặt được phép đứng và trạng thái nhảy.
6. Tạo trạng thái grounded mới.

Cần phân biệt **đã chạm sàn trong bước** với **đang được đỡ ở cuối bước**. Nhân vật có thể chạm một bục rồi trượt khỏi mép ngay trong cùng bước dài.

### 7.3. Dò sàn khác kéo xuống sàn

Probe chỉ hỏi có hỗ trợ gần chân không. Snap thực sự dịch nhân vật xuống bề mặt. Hai thao tác cần tách trong dữ liệu và trong kiểm thử.

Snap xuống dốc có thể giữ cảm giác bám đất khi đường đi ngang tạo khe hở. Nhưng snap không nên:

- kéo người chơi xuống khi đang nhảy lên;
- bắc qua một khe lớn hơn luật cho phép;
- bắt lấy mặt quá dốc;
- làm nhân vật dính vào một nền đã rơi xa;
- gây xuyên một vật cản khác trong khi kéo xuống.

Godot cung cấp riêng các khái niệm như `floor_max_angle`, `floor_snap_length`, `safe_margin` và số lần trượt. Chúng cho thấy “đứng sàn ổn định” bao gồm nhiều quyết định, không chỉ một cờ va chạm. Tên thuộc tính và hệ tọa độ của Godot không phải hợp đồng của đoạn mã độc lập bên dưới. [Godot 4.5: CharacterBody2D](https://docs.godotengine.org/en/4.5/classes/class_characterbody2d.html).

### 7.4. Coyote time không sửa hình học

Cho phép nhảy trong một khoảng ngắn sau khi rời mép là hỗ trợ điều khiển, không phải bằng chứng nhân vật còn tiếp xúc sàn. Hãy giữ hai biến riêng:

- `supportedNow`: có hỗ trợ hình học hiện tại;
- `canUseCoyoteJump`: quyền nhảy do luật trò chơi cấp.

Nếu gộp chúng, âm thanh bước chân, nền di động và vận tốc rơi có thể dùng nhầm một “contact” chỉ tồn tại để hỗ trợ thao tác.

## 8. Dốc, bậc và nền di động

Các nội dung sau là cách mở rộng tư duy; mẫu AABB ở phần 10 **không triển khai** chúng.

### 8.1. Dốc không chỉ là đổi hướng vector

Trên dốc, có ít nhất hai lựa chọn thiết kế:

- Giữ tốc độ theo phương ngang: tốc độ dọc bề mặt sẽ thay đổi theo góc.
- Giữ độ lớn tốc độ theo tiếp tuyến: tốc độ ngang sẽ giảm khi dốc tăng.

Cả hai đều có thể hợp lý nếu áp dụng nhất quán. Đừng chuẩn hóa mọi vector sau va chạm rồi nhân lại tốc độ cũ: tại góc hoặc dốc cấm, thao tác đó có thể bơm thêm chuyển động theo hướng không mong muốn.

Để đứng yên không trượt, bộ điều khiển có thể áp quy tắc bám mặt khi có hỗ trợ hợp lệ. Đó là lựa chọn điều khiển, khác với mô phỏng ma sát Coulomb đầy đủ cho vật rắn.

### 8.2. Leo bậc cần một chuỗi kiểm tra an toàn

“Thấy tường thấp thì cộng y” dễ đưa đầu xuyên trần. Một phép thử leo bậc thường cần:

1. Có hỗ trợ phù hợp và có ý định đi ngang.
2. Quét lên trong giới hạn chiều cao bậc.
3. Quét ngang ở vị trí nâng lên.
4. Quét xuống để tìm mặt hạ chân đi được.
5. Chỉ chấp nhận nếu mọi đoạn đều hợp lệ và độ tăng cao nằm trong giới hạn.

Không dùng thuật toán leo bậc để giải quyết mọi góc cạnh. Nó là một khả năng gameplay có chiều cao và điều kiện rõ ràng.

### 8.3. Nền di động: xét chuyển động tương đối

Với vận tốc nhân vật `v_c` và vận tốc bề mặt tại điểm đỡ `v_s`:

```text
v_tương_đối = v_c − v_s
```

Điều kiện không đi vào mặt áp lên thành phần tương đối. Nếu nền đi lên, giữ `v_c.y = 0` theo thế giới chưa chắc ngăn được nền xuyên nhân vật.

Cần quyết định thêm:

- nhân vật được nền chở bao nhiêu trong mỗi bước;
- di chuyển nền và nhân vật theo thứ tự nào;
- vận tốc nền có được kế thừa khi nhảy không;
- nền quay có đóng góp vận tốc tại điểm đỡ không;
- khi nền ép nhân vật vào trần, trò chơi dừng nền, cho trượt, gây mất lượt hay chuyển trạng thái nào.

Không vừa parent nhân vật vào nền, vừa cộng toàn bộ độ dời nền lần nữa. Đây là nguyên nhân phổ biến của việc bị chở gấp đôi.

## 9. Trước khi viết mã: mô hình hình học của ví dụ

Ta dùng AABB cho nhân vật, không xoay, với tâm `p`, nửa rộng `hx`, nửa cao `hy`. Mỗi vật cản tĩnh cũng là AABB.

Thay vì quét cả hình nhân vật, mở rộng mỗi vật cản:

```text
minX' = minX − hx − skin
maxX' = maxX + hx + skin
minY' = minY − hy − skin
maxY' = maxY + hy + skin
```

Sau đó quét một điểm là tâm nhân vật qua AABB mở rộng. Đây là phép đổi bài toán hình học cho **hai AABB không quay**, không áp nguyên xi cho capsule, tam giác hoặc vật quay.

Đường đi của tâm:

```text
p(t) = p0 + t × d,  với 0 <= t <= 1
```

Trên mỗi trục, tính khoảng thời gian điểm nằm trong dải của hộp. Lấy giao của hai khoảng; thời điểm vào muộn nhất là thời điểm bắt đầu chạm hộp. Nếu các khoảng không giao nhau, không có va chạm trong đoạn này.

Nếu độ dời trên một trục gần bằng không, không được chia cho nó. Điểm phải nằm trong dải đó mới có khả năng đi vào phần trong hộp. Tiếp tuyến đúng tại biên và không đi vào phần trong được xem là không chặn trong ví dụ.

Giới hạn quan trọng:

- Không có broad phase; mỗi lượt xét toàn bộ vật cản.
- Không có rigid body động, dốc, nền một chiều, leo bậc hoặc quay.
- Probe sàn không snap vị trí.
- Phục hồi overlap là thử lặp có giới hạn, không tìm nghiệm tối ưu toàn cục.
- Khi hết ngân sách trượt, phần độ dời còn lại bị bỏ và được báo qua `truncated`.
- Mẫu minh họa không thể thay thế truy vấn hình học và bộ giải đã được kiểm chứng của một engine trong trò chơi phức tạp.

## 10. Ví dụ JavaScript hoàn chỉnh, chạy không cần engine

**Kịch bản đầu-cuối:** Dựng một hành lang thử 2D có sàn ngang và một vách rất mỏng; đưa yêu cầu dịch chuyển vào bộ điều khiển, nhận vị trí cùng trạng thái lỗi rồi kiểm tra bằng assertion. Dữ liệu hình học cố định giúp tách lỗi thuật toán khỏi FPS, hoạt ảnh và cấu hình engine.

| Đầu vào | Giá trị trong mẫu | Kết quả cần kiểm chứng |
|---|---|---|
| Thân nhân vật | `hx = 0.3`, `hy = 0.8`, `skin = 0.002` | Tâm đứng trên sàn tại `y = 0.802` |
| Sàn | `x ∈ [-20, 20]`, `y ∈ [-2, 0]` | Đi ngang và đứng yên không bị khóa |
| Vách | `x ∈ [3, 3.05]`, `y ∈ [-4, 8]` | Đi nhanh từ bên trái bị chặn tại `x = 2.698` |
| Bước mô phỏng | `dt = 1/60`, trọng lực `-20`, tốc độ ngang `4` | Clip vận tốc rơi sau khi chạm sàn |
| Khe không có nghiệm | Rộng `0.5`, nhỏ hơn bề rộng thân cộng hai skin `0.604` | Dừng hữu hạn với `overlap-unresolved` |

Chép nguyên khối vào tệp JavaScript trong môi trường thử nghiệm của bạn và chạy bằng Node.js. Ví dụ dùng mô-đun chuẩn `node:assert/strict` cho kiểm tra đầu vào và các kiểm thử cuối khối; không cần cài thư viện ngoài.

`move()` nhận **độ dời**, không nhận vận tốc. `tick()` mới tích phân vận tốc theo bước thời gian. Không nhân `dt` thêm lần nữa bên trong `move()`.

```js
"use strict";
const assert = require("node:assert/strict");

const CFG = Object.freeze({
  hx: 0.3,
  hy: 0.8,
  skin: 0.002,
  posEps: 1e-10,
  timeEps: 1e-9,
  minMove: 1e-9,
  maxRecover: 16,
  maxSlides: 8,
  probe: 0.01,
  dt: 1 / 60,
  gravity: -20,
  speed: 4
});

const dot = (a, b) => a.x * b.x + a.y * b.y;
const length = a => Math.hypot(a.x, a.y);
const copy = p => ({ x: p.x, y: p.y });

function clipInto(v, n) {
  const into = dot(v, n);
  if (into < 0) {
    v.x -= into * n.x;
    v.y -= into * n.y;
  }
}

function expanded(box) {
  return {
    minX: box.minX - CFG.hx - CFG.skin,
    maxX: box.maxX + CFG.hx + CFG.skin,
    minY: box.minY - CFG.hy - CFG.skin,
    maxY: box.maxY + CFG.hy + CFG.skin
  };
}

function strictlyInside(p, b) {
  const e = CFG.posEps;
  return p.x > b.minX + e && p.x < b.maxX - e &&
         p.y > b.minY + e && p.y < b.maxY - e;
}

function validateWorld(world) {
  const ids = new Set();
  for (const b of world) {
    assert.equal(typeof b.id, "string");
    assert.ok(!ids.has(b.id), "id vat can phai duy nhat");
    ids.add(b.id);
    assert.ok([b.minX, b.maxX, b.minY, b.maxY].every(Number.isFinite));
    assert.ok(b.minX < b.maxX && b.minY < b.maxY);
  }
}

// World có thứ tự ổn định để tie-break có thể tái hiện.
function ordered(world) {
  validateWorld(world);
  return [...world].sort((a, b) =>
    a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
}

function recover(start, world) {
  const p = copy(start);
  let corrections = 0;
  for (let i = 0; i < CFG.maxRecover; ++i) {
    let best = null;
    for (const box of world) {
      const b = expanded(box);
      if (!strictlyInside(p, b)) continue;
      // Thứ tự cố định khi nhiều hướng có cùng độ dài.
      const candidates = [
        { x: b.minX - p.x, y: 0 },
        { x: b.maxX - p.x, y: 0 },
        { x: 0, y: b.minY - p.y },
        { x: 0, y: b.maxY - p.y }
      ];
      for (const c of candidates) {
        const size = length(c);
        if (best === null || size < best.size - CFG.posEps) {
          best = { delta: c, size };
        }
      }
    }
    if (best === null) return { ok: true, p, corrections };
    p.x += best.delta.x;
    p.y += best.delta.y;
    ++corrections;
  }
  const ok = !world.some(b => strictlyInside(p, expanded(b)));
  return { ok, p, corrections };
}

// Điểm p được bảo đảm không nằm sâu bên trong b trước khi gọi.
function sweepPoint(p, d, b) {
  let enter = -Infinity;
  let exit = Infinity;
  let normals = [];
  const axes = [
    { key: "x", lo: b.minX, hi: b.maxX, unit: { x: 1, y: 0 } },
    { key: "y", lo: b.minY, hi: b.maxY, unit: { x: 0, y: 1 } }
  ];

  for (const a of axes) {
    const q = p[a.key];
    const v = d[a.key];
    if (Math.abs(v) <= CFG.posEps) {
      // Không đi vào phần trong nếu chỉ lướt dọc đúng biên.
      if (q <= a.lo + CFG.posEps || q >= a.hi - CFG.posEps) {
        return null;
      }
      continue;
    }
    const t1 = (a.lo - q) / v;
    const t2 = (a.hi - q) / v;
    const near = Math.min(t1, t2);
    const far = Math.max(t1, t2);
    const sign = v > 0 ? -1 : 1;
    const n = { x: sign * a.unit.x, y: sign * a.unit.y };

    if (near > enter + CFG.timeEps) {
      enter = near;
      normals = [n];
    } else if (Math.abs(near - enter) <= CFG.timeEps) {
      normals.push(n);
    }
    exit = Math.min(exit, far);
  }

  if (enter > exit + CFG.timeEps || exit < 0 ||
      enter < -CFG.timeEps || enter > 1) return null;
  if (!normals.some(n => dot(d, n) < 0)) return null;
  return { t: Math.max(0, enter), normals };
}

function firstHit(p, d, world) {
  let first = null;
  for (const box of world) {
    const hit = sweepPoint(p, d, expanded(box));
    if (hit === null) continue;
    const contacts = hit.normals.map(n => ({ id: box.id, n }));
    if (first === null || hit.t < first.t - CFG.timeEps) {
      first = { t: hit.t, contacts };
    } else if (Math.abs(hit.t - first.t) <= CFG.timeEps) {
      // Không chọn thời điểm muộn hơn khi gộp va chạm sát nhau.
      first.t = Math.min(first.t, hit.t);
      first.contacts.push(...contacts);
    }
  }
  return first;
}

function supported(p, world) {
  const hit = firstHit(p, { x: 0, y: -CFG.probe }, world);
  return hit !== null && hit.contacts.some(c => c.n.y >= 0.7);
}

function move(start, delta, world) {
  assert.ok([start.x, start.y, delta.x, delta.y].every(Number.isFinite));
  const restored = recover(start, world);
  if (!restored.ok) {
    // Không khẳng định vị trí đầu là an toàn: caller phải xử lý lỗi.
    return {
      p: copy(start), contacts: [], blocked: true,
      reason: "overlap-unresolved", truncated: false,
      corrections: restored.corrections
    };
  }

  const p = restored.p;
  const remaining = copy(delta);
  const contacts = [];
  for (let iteration = 0; iteration < CFG.maxSlides; ++iteration) {
    if (length(remaining) <= CFG.minMove) {
      remaining.x = 0;
      remaining.y = 0;
      break;
    }
    const hit = firstHit(p, remaining, world);
    if (hit === null) {
      p.x += remaining.x;
      p.y += remaining.y;
      remaining.x = 0;
      remaining.y = 0;
      break;
    }

    p.x += remaining.x * hit.t;
    p.y += remaining.y * hit.t;
    remaining.x *= 1 - hit.t;
    remaining.y *= 1 - hit.t;
    const beforeClip = copy(remaining);

    for (const c of hit.contacts) {
      clipInto(remaining, c.n);
      contacts.push(c);
    }
    const change = Math.hypot(
      remaining.x - beforeClip.x,
      remaining.y - beforeClip.y
    );
    if (hit.t <= CFG.timeEps && change <= CFG.minMove) {
      // Giữ nguyên phần dư để cờ truncated phản ánh lần dừng này.
      break;
    }
  }

  return {
    p, contacts, blocked: false, reason: null,
    truncated: length(remaining) > CFG.minMove,
    corrections: restored.corrections
  };
}

function tick(state, inputX, world) {
  const v = copy(state.v);
  v.x = Math.max(-1, Math.min(1, inputX)) * CFG.speed;
  v.y += CFG.gravity * CFG.dt;
  const result = move(state.p, {
    x: v.x * CFG.dt,
    y: v.y * CFG.dt
  }, world);
  if (result.blocked) {
    return { ...state, blocked: true, reason: result.reason };
  }
  // Sửa cả vận tốc, không chỉ vị trí.
  for (const c of result.contacts) clipInto(v, c.n);
  return {
    p: result.p,
    v,
    grounded: v.y <= 0 && supported(result.p, world),
    blocked: false,
    truncated: result.truncated
  };
}

function near(actual, expected, label) {
  assert.ok(Math.abs(actual - expected) < 1e-7,
    label + ": " + actual + " != " + expected);
}

const floor = {
  id: "floor", minX: -20, maxX: 20, minY: -2, maxY: 0
};
const wall = {
  id: "wall", minX: 3, maxX: 3.05, minY: -4, maxY: 8
};
const world = ordered([wall, floor]);

// 1. Tốc độ lớn không được xuyên vách mỏng.
let r = move({ x: 0, y: 3 }, { x: 10, y: 0 }, world);
near(r.p.x, 2.698, "thin wall");
assert.equal(r.blocked, false);

// 2. Chạm tường vẫn giữ độ dời tiếp tuyến.
r = move({ x: 0, y: 3 }, { x: 10, y: -1 }, world);
near(r.p.x, 2.698, "slide x");
near(r.p.y, 2, "slide y");

// 3. Sàn và tường được chạm cùng tỉ phần đường đi.
r = move({ x: 0, y: 3.5 }, { x: 5, y: -5 }, world);
near(r.p.x, 2.698, "corner x");
near(r.p.y, 0.802, "corner y");
assert.ok(r.contacts.some(c => c.n.x === -1));
assert.ok(r.contacts.some(c => c.n.y === 1));

// 4. Chồng lấn nhỏ ban đầu được phục hồi và xác minh.
r = move({ x: 0, y: 0.7 }, { x: 0, y: 0 }, ordered([floor]));
near(r.p.y, 0.802, "recover");
assert.ok(r.corrections > 0 && !r.blocked);

// 5. Đi ngang sát sàn không bị sàn khóa lại.
r = move({ x: 0, y: 0.802 }, { x: 1, y: 0 }, world);
near(r.p.x, 1, "tangent");
near(r.p.y, 0.802, "tangent height");

// 6. Được rời tường; không xóa chuyển động đi ra.
r = move({ x: 2.698, y: 3 }, { x: -1, y: 0 }, world);
near(r.p.x, 1.698, "leave wall");

// 7. Đứng yên qua nhiều bước vẫn được đỡ, không tích lũy vận tốc rơi.
let state = {
  p: { x: 0, y: 0.802 }, v: { x: 0, y: 0 }, grounded: true
};
for (let i = 0; i < 120; ++i) state = tick(state, 0, world);
near(state.p.y, 0.802, "rest height");
near(state.v.y, 0, "rest velocity");
assert.equal(state.grounded, true);

// 8. Hành lang không đủ rộng: thất bại hữu hạn, không hứa đã thoát.
const narrow = ordered([
  { id: "left", minX: -10, maxX: 0, minY: -10, maxY: 10 },
  { id: "right", minX: 0.5, maxX: 10, minY: -10, maxY: 10 }
]);
r = move({ x: 0.25, y: 0 }, { x: 0, y: 0 }, narrow);
assert.equal(r.blocked, true);
assert.equal(r.reason, "overlap-unresolved");
assert.equal(r.corrections, CFG.maxRecover);

console.log("PASS: 8 nhom kiem thu chuyen dong va tiep xuc.");
```

Khi cả tám nhóm assertion đạt, chương trình in `PASS: 8 nhom kiem thu chuyen dong va tiep xuc.` rồi kết thúc bình thường. Assertion thất bại phải làm lần chạy bị báo lỗi, không được bỏ qua để giữ dòng PASS. Đây là kiểm chứng logic AABB bằng Node.js, không phải kết quả chạy cảnh trong Box2D, PhysX hoặc Godot.

### 10.1. Đọc kết quả thay vì chỉ nhìn PASS

Vị trí dừng trước vách là `x = 2.698` vì:

```text
3 − 0.3 − 0.002 = 2.698
```

Vị trí đứng sàn là `y = 0.802`, bằng nửa cao cộng skin trên mặt sàn tại `y = 0`. Đó không phải lỗi lơ lửng trong mô hình; khoảng hở đã được thiết kế. Khi hiển thị sprite, có thể dùng điểm neo bàn chân và thiết kế hình ảnh phù hợp, không dịch collider xuống chỉ để che khoảng hở.

Trong kiểm thử góc, tỉ phần chạm tường là `2.698 / 5 = 0.5396`; tỉ phần chạm sàn cũng là `(3.5 - 0.802) / 5 = 0.5396`. Cả hai thành phần còn lại đều đi vào mặt chặn nên bị loại bỏ.

### 10.2. Vì sao phải sửa vận tốc?

Nếu chỉ đặt chân trở lại sàn mà giữ vận tốc rơi, trọng lực sẽ tiếp tục cộng dồn. Sau một lúc, mỗi bước lại yêu cầu quãng rơi rất lớn rồi được bộ giải kéo lên. Hình ảnh có thể tạm trông đúng nhưng dữ liệu va chạm, sát thương rơi và tính ổn định đều sai.

Mẫu `tick()` clip vận tốc bằng các contact của bước. Đây là đáp ứng không nảy cho nhân vật, không phải công thức bảo toàn động lượng của hai vật động. Sau bước thành công, vận tốc thực đo từ độ dời cũng có thể khác vận tốc mong muốn; chọn đại lượng đúng cho hoạt ảnh và âm thanh.

### 10.3. Ý nghĩa của các đường thất bại

- `blocked: true`: phục hồi overlap không thành công. Caller không nên tiếp tục di chuyển từ kết quả ấy như thể nó đã hợp lệ.
- `truncated: true`: ngân sách vòng trượt hoặc điều kiện không tiến triển đã chặn phần độ dời còn lại. Vị trí có thể vẫn hợp lệ nhưng yêu cầu chuyển động chưa được thực hiện hết.
- `corrections > 0`: đã có hiệu chỉnh vị trí đầu bước. Nếu tăng bất thường ở cảnh bình thường, hãy kiểm tra điểm spawn, cách cập nhật collider và sai số.

Không đưa một vị trí `blocked` vào biến `lastSafe`. Trong sản phẩm thật, việc cập nhật `lastSafe` cần xác minh tư thế, collider, cảnh và điều kiện hỗ trợ phù hợp.

### 10.4. Các lựa chọn thiết kế cần bảo vệ

1. **Mở rộng vật cản thay vì quét đa giác tùy ý:** Hai AABB không quay cho phép đổi sang quét điểm bằng khoảng trên hai trục. Nhờ vậy mẫu đủ ngắn để kiểm tra từng phép tính; đổi sang capsule hoặc dốc phải thay lớp hình học, không chỉ thêm một pháp tuyến vào kết quả.
2. **Chọn va chạm sớm nhất và gộp thời điểm gần nhau:** Chọn vật đầu tiên trong mảng có thể bỏ qua mặt gần hơn; chỉ giữ một mặt tại góc lại bỏ mất ràng buộc thứ hai. `firstHit()` xét toàn bộ vật cản và dùng dung sai thời điểm để giữ các contact gần đồng thời.
3. **Clip một phía cho cả độ dời lẫn vận tốc:** Độ dời quyết định bước hiện tại, còn vận tốc ảnh hưởng bước sau. Kiểm tra dấu tích vô hướng ở cả hai nơi ngăn tích lũy rơi nhưng không xóa chuyển động nhảy hoặc rời tường.
4. **Tách thất bại phục hồi khỏi hết ngân sách trượt:** `blocked` không chứng nhận một vị trí hợp lệ; `truncated` chỉ báo chưa dùng hết độ dời sau di chuyển có giới hạn. Caller vì thế chọn được phục hồi gameplay hay chẩn đoán hiệu năng, thay vì coi mọi lần dừng là cùng một lỗi.

Ca khe hẹp là nhánh biên chủ ý: bộ phục hồi cục bộ không thể làm thân rộng `0.604` lọt qua khe `0.5`. Mẫu trả lỗi sau `16` hiệu chỉnh; trò chơi phải chọn điểm phục hồi đã xác minh hoặc từ chối spawn, không giảm skin hay thu nhỏ thân âm thầm.

## 11. Chẩn đoán bằng dữ liệu

Một cảnh thử nhỏ thường hữu ích hơn một bản đồ lớn với nhiều hiệu ứng. Hiển thị trực quan:

- collider trước và sau bước;
- đoạn sweep và vị trí chạm;
- pháp tuyến bằng mũi tên;
- khoảng skin và vùng probe;
- các contact được dùng để clip;
- tư thế cuối và trạng thái supported;
- số vòng phục hồi, số vòng trượt và phần độ dời bị bỏ.

Ghi nhật ký theo **tick vật lý**, không chỉ theo frame hiển thị:

```text
tick | p_start | requested_delta | hit_fraction | normal
     | p_end   | supported       | corrections  | truncated
```

Với nhiều người chơi, thêm tick máy chủ, số thứ tự đầu vào và lý do hiệu chỉnh. Không cần ghi mọi tick của toàn bộ người chơi vô thời hạn; dùng bộ đệm ngắn quanh thời điểm xảy ra lỗi.

## Lỗi thường gặp và cách sửa

Mỗi hàng là một giả thuyết cần kiểm chứng bằng log hoặc cảnh tái hiện, không phải kết luận chỉ từ triệu chứng. Sửa đúng lớp gây lỗi trước khi điều chỉnh tham số.

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể | Không nên vội làm |
|---|---|---|---|
| Xuyên vách mỏng khi tăng tốc | Chỉ overlap ở đích nên bỏ lỡ đường đi; hoặc sai mask, sửa transform ngoài hệ vật lý | Dùng sweep toàn hình và chọn hit sớm nhất; kiểm tra layer/mask, chỉ cho một hệ sở hữu vị trí cuối | Tăng lực đẩy |
| Rung khi đứng yên | Vận tốc rơi tích lũy, dung sai không nhất quán hoặc hai hệ cùng sửa vị trí | Clip vận tốc đi vào sàn sau giải; đo độ hở qua nhiều tick, thống nhất đơn vị và nguồn ghi vị trí | Tăng skin rất lớn |
| Dính tường khi đi ra | Clip bất kể dấu xóa chuyển động thoát; hit phía sau đường đi bị nhận nhầm | Chỉ clip khi `r · n < 0`; loại hit ngoài đoạn và thêm test đi ra ở `t = 0` | Thêm teleport mỗi frame |
| Kẹt ở đường nối ô | Cạnh nội bộ, hai ô lệch cao hoặc hình học trùng tạo mặt chặn giả | Vẽ pháp tuyến tại mối nối, sửa cao độ và ghép biên ngoài khi các ô thực sự cùng một mặt | Tăng vô hạn vòng lặp |
| Đứng sàn lúc có lúc không | Chỉ dùng sự kiện contact, probe quá ngắn hoặc dùng dữ liệu bước cũ | Dò hỗ trợ sau move với chiều dài đã định; cập nhật grounded mới, tách coyote time sang quyền nhảy riêng | Giữ grounded mãi mãi |
| Bị nền chở quá xa | Parent theo nền rồi cộng độ dời nền lần nữa khiến bị chở gấp đôi | Chọn đúng một đường truyền chuyển động nền; đo độ dời nhân vật khi đứng yên trên nền | Giảm tốc nền tùy tiện |
| Văng khi tải lại vị trí | Điểm tái hiện chồng lấn; hiệu chỉnh sâu bị biến thành vận tốc lớn | Xác minh tư thế đích, phục hồi nhỏ có giới hạn và dùng chính sách teleport riêng; không suy vận tốc từ độ dời hiệu chỉnh | Đổ lỗi ma sát |
| Hết ngân sách phục hồi nhưng vẫn tiếp tục chơi | Không có nghiệm hoặc chiến lược cục bộ dao động; vị trí cuối có thể còn chồng lấn | Truy vấn lại sau vòng cuối; trả `overlap-unresolved`, không cập nhật `lastSafe` từ kết quả thất bại | Trả vị trí cuối là an toàn |

## 12. Bước thời gian và thứ tự cập nhật

Một lịch cập nhật có thể kiểm soát được cho nguyên mẫu:

1. Nhận đầu vào và tạo ý định chuyển động.
2. Cập nhật tư thế vật cản theo quy tắc đã chọn.
3. Kiểm tra những thay đổi hình dạng hoặc teleport được yêu cầu.
4. Tích phân vận tốc trong bước vật lý cố định.
5. Phục hồi overlap nhỏ nếu có.
6. Sweep và giải chuyển động.
7. Clip vận tốc và phân loại hỗ trợ ở cuối bước.
8. Phát sự kiện gameplay từ chuyển trạng thái.
9. Nội suy hình ảnh cho khung hiển thị.

Nếu dùng engine, thứ tự thực tế còn phụ thuộc thời điểm engine cập nhật broad phase, body kinematic và truy vấn. Không chèn thêm một bộ giải tùy chỉnh lên cùng collider mà không xác định rõ ai sở hữu vị trí cuối.

Bước cố định giúp tái hiện và đặt ngân sách ổn định; nó không tự bảo đảm không xuyên. Khi frame bị trễ, tránh biến một bước vật lý thành một `dt` khổng lồ. Đồng thời phải có giới hạn bù bước để tránh vòng xoáy quá tải. Việc game tạm chạy chậm hay bỏ bớt thời gian cần là chính sách công khai, không phải tác dụng phụ của va chạm.

**Teleport là thao tác riêng.** Nếu mục tiêu là xuất hiện ngay ở đầu bên kia bản đồ, đừng quét toàn bộ đường đi như di chuyển bình thường. Hãy kiểm tra tư thế đích, thử phương án đích hợp lệ theo luật trò chơi và đặt lại dữ liệu hỗ trợ cần thiết.

## 13. Ma trận kiểm thử tối thiểu cho một nguyên mẫu

Các kiểm thử mã ở trên chỉ bao phủ mô hình AABB tĩnh. Với trò chơi thật, hãy lập ma trận có tiêu chí đo cụ thể.

| Ca | Thao tác | Kỳ vọng |
|---|---|---|
| Tường mỏng | Tăng tốc và đổi vị trí bắt đầu | Không ở phía bên kia; vị trí dừng trong dung sai |
| Góc vuông | Giữ hướng chéo vào góc nhiều giây | Không rung tăng dần; không tăng chi phí vô hạn |
| Rời mặt | Đứng sát tường rồi đi ngược | Rời ngay, không dính |
| Đứng yên | Không nhập gì trên sàn | Không trôi; vận tốc theo pháp tuyến ổn định |
| Rời mép | Đi khỏi bục | Supported được cập nhật theo bước cuối |
| Nhảy | Nhảy từ sàn có snap | Không bị hút trở lại khi đang đi lên |
| Spawn sai nhẹ | Đặt chân hơi xuyên sàn | Phục hồi nhỏ hoặc từ chối rõ ràng |
| Không đủ chỗ | Xuất hiện trong khe hẹp | Kết thúc hữu hạn; không báo an toàn giả |
| Thay collider | Đứng dậy dưới trần thấp | Từ chối đổi tư thế nếu thân mới không lọt |
| Nền động | Nền nâng người lên trần | Đúng chính sách ép đã định, không xuyên âm thầm |
| Dốc và đường nối | Đi lên, xuống và đổi hướng | Nhận đúng sàn; không vấp cạnh nội bộ |
| Frame hiển thị chậm | Giữ bước vật lý, giảm nhịp render | Không đổi luật di chuyển do FPS |
| Tọa độ xa gốc | Di chuyển cảnh thử ra xa | Sai số nằm trong ngân sách hoặc có giải pháp đổi gốc |
| Hiệu chỉnh mạng | Nhận trạng thái khác dự đoán | Kiểm tra overlap, tái mô phỏng có giới hạn |

Đừng chỉ kiểm thử vị trí cuối. Đo độ xuyên lớn nhất, số truy vấn, số vòng lặp, số lần mất hỗ trợ và tốc độ thoát mặt. Một lần không crash chưa chứng minh được nhân vật di chuyển đúng.

## 14. Khi đưa vào nhiều người chơi

Va chạm phụ thuộc không chỉ mã mà còn hình học, trạng thái nền, thứ tự truy vấn và bước thời gian. Hai máy có thể cùng chạy một thuật toán nhưng dùng dữ liệu cảnh khác nhau.

- Xác định máy nào có quyền quyết định trạng thái cuối.
- Gắn đầu vào và trạng thái với tick mô phỏng.
- Khi tái mô phỏng, dùng tư thế vật cản tương ứng nếu cơ chế mạng đòi hỏi.
- Không coi nội suy hình ảnh là vị trí va chạm mới.
- Khi hiệu chỉnh máy khách, tách khoảng lệch hiển thị khỏi vị trí mô phỏng có thẩm quyền.
- Sau hiệu chỉnh lớn, kiểm tra lại overlap và hỗ trợ; không giữ contact cũ với một nền không còn ở đó.

Sắp xếp vật cản theo ID trong ví dụ giúp tái hiện thứ tự xử lý, nhưng **không chứng minh tính xác định tuyệt đối giữa nền tảng**. Số thực, cách duyệt dữ liệu và hệ vật lý khác phiên bản vẫn có thể tạo khác biệt. Nếu dự án cần lockstep, đó là một yêu cầu kiến trúc riêng cần kiểm chứng.

## Bài thực hành

### Bài 1: Tính vị trí chặn

Một nhân vật AABB có nửa rộng `0.25`, skin `0.005`, bắt đầu tại `x = 1`, đi sang phải `4` đơn vị. Mặt trái tường ở `x = 3`; nhân vật đủ thấp để va vào vùng cao của tường.

1. Tâm dừng tại đâu?
2. Tỉ phần chạm là bao nhiêu?
3. Nếu chỉ kiểm tra overlap tại đích `x = 5` và tường rất mỏng, điều gì có thể xảy ra?

### Bài 2: Chọn phần chuyển động được giữ

Pháp tuyến tường là `n = (-1, 0)`. Xét ba độ dời còn lại:

- A: `(3, 2)`
- B: `(-1, 2)`
- C: `(0, -2)`

Tính kết quả sau clip một phía. Giải thích vì sao B không được chiếu lên tiếp tuyến của tường.

### Bài 3: Thiết kế tiêu chí sửa lỗi

Một nhân vật đang đứng yên nhưng cờ grounded thay đổi mỗi tick. Nhóm muốn giữ `grounded = true` trong nửa giây sau mọi contact.

Hãy đề xuất:

1. Ba dữ liệu cần đo để tìm nguyên nhân.
2. Cách tách quyền nhảy hỗ trợ khỏi hỗ trợ hình học.
3. Một ca kiểm thử để phát hiện việc “đứng đất giả” ở mép.

### Bài 4: Mở rộng kiểm thử có kiểm soát

Dùng nguyên cấu hình mã mẫu, bắt đầu tại `(0, 0.802)`, thêm hai ca kiểm thử độc lập cho độ dời `(0, 2)`:

- **Ca A:** Thế giới chỉ có `floor` đã cho. Kiểm tra vị trí kết thúc đi lên đủ hai đơn vị; truy vấn `supported()` tại vị trí cuối phải trả về false.
- **Ca B:** Thế giới có `floor` và trần `{ id: "ceiling", minX: -2, maxX: 2, minY: 2, maxY: 2.2 }`. Tính vị trí bị chặn và xác minh có contact pháp tuyến `(0, -1)`.
- Đầu ra là đoạn kiểm thử chạy nối sau mã mẫu, kèm các assertion cho `blocked`, `truncated` và hỗ trợ ở cả hai ca. Dùng sai số của `near()`, không thay skin để làm kiểm thử vượt qua.

Bài này đối chiếu rời mặt với chạm trần, không yêu cầu bổ sung một hệ thống nhảy hoàn chỉnh. Nêu thêm vì sao không được dùng kết quả “đã chạm một mặt” làm bằng chứng đứng sàn.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Tâm dừng tại `3 - 0.25 - 0.005 = 2.745`. Độ dời đã dùng là `1.745`; tỉ phần chạm là `1.745 / 4 = 0.43625`. Overlap ở đích có thể bỏ sót vì nhân vật đã vượt hẳn sang bên kia tường.

**Bài 2.** A có tích vô hướng `-3`, thành `(0, 2)`. B có tích vô hướng `1`, giữ `(-1, 2)`. C có tích vô hướng `0`, giữ `(0, -2)`. B đang rời tường; ép B về tiếp tuyến làm mất khả năng thoát.

**Bài 3.** Có thể đo khoảng cách chân–mặt, pháp tuyến hỗ trợ và vận tốc theo hướng lên; bổ sung thời điểm cập nhật query so với move nếu cần. Grounded hiện tại lấy từ hình học cuối bước; quyền nhảy hỗ trợ dùng bộ đếm riêng. Cho nhân vật đi khỏi bục rồi chờ một vài tick: hỗ trợ hình học phải mất khi không còn mặt đỡ, dù quyền nhảy hỗ trợ vẫn còn trong khoảng thiết kế.

**Bài 4.** Với thế giới chỉ có sàn, bắt đầu tại `(0, 0.802)`, độ dời `(0, 2)` phải kết thúc gần `(0, 2.802)`. Sàn ở phía sau đường đi nên không được chặn. Probe dài `0.01` không chạm sàn từ vị trí cuối, do đó supported là false. Khi có trần, tâm chỉ lên đến `2 - 0.8 - 0.002 = 1.198`; pháp tuyến hướng xuống chặn chuyển động đi lên nhưng không phải mặt đỡ dưới chân. Hai kết quả đều không lỗi phục hồi và không còn phần dư sau khi dùng hết hoặc clip độ dời.

Chạy nối đoạn sau cùng phạm vi với mã mẫu để dùng lại `move`, `ordered`, `floor`, `near` và `assert`:

```js
const onlyFloor = ordered([floor]);
const takeoff = move({ x: 0, y: 0.802 }, { x: 0, y: 2 }, onlyFloor);
near(takeoff.p.x, 0, "takeoff x");
near(takeoff.p.y, 2.802, "takeoff y");
assert.equal(supported(takeoff.p, onlyFloor), false);
assert.equal(takeoff.blocked, false);
assert.equal(takeoff.truncated, false);

const lowCeiling = ordered([
  floor,
  { id: "ceiling", minX: -2, maxX: 2, minY: 2, maxY: 2.2 }
]);
const headHit = move({ x: 0, y: 0.802 }, { x: 0, y: 2 }, lowCeiling);
near(headHit.p.x, 0, "ceiling x");
near(headHit.p.y, 1.198, "ceiling y");
assert.ok(headHit.contacts.some(c => c.n.x === 0 && c.n.y === -1));
assert.equal(supported(headHit.p, lowCeiling), false);
assert.equal(headHit.blocked, false);
assert.equal(headHit.truncated, false);
console.log("PASS: 2 ca roi san va cham tran.");
```

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tăng số vòng phục hồi overlap không bảo đảm ngăn xuyên một vách mỏng?
2. Hai contact cùng tồn tại ở góc có luôn buộc khóa toàn bộ chuyển động trong 3D không? Vì sao?
3. Vì sao không thể dùng cùng một epsilon độ dài cho skin và so sánh tỉ phần chạm?
4. Probe và snap khác nhau ở tác động nào lên vị trí? Khi nào snap phải bị tắt?
5. `blocked: true` khác `truncated: true` như thế nào trong hợp đồng của mẫu?
6. Sau hiệu chỉnh mạng hoặc teleport, vì sao không được giữ nguyên contact và grounded cũ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Phục hồi chỉ sửa trạng thái đang chồng lấn.** Nếu nhân vật đã đi xuyên rồi nằm hoàn toàn bên kia vách, overlap ở đích không thấy gì để sửa. Cần truy vấn trên đường đi như sweep, không phải chỉ thêm vòng đẩy ra.
2. **Không luôn khóa toàn bộ.** Hai mặt trong 3D có thể để lại hướng hợp lệ dọc giao tuyến. Cần kiểm tra tập ràng buộc và phần chuyển động còn hợp lệ; kết luận dừng ở góc vuông 2D không áp cho mọi hình học.
3. **Chúng khác đơn vị.** Skin là độ dài thế giới, còn tỉ phần chạm không có đơn vị. Nếu cần lùi theo chiều dài phải chia khoảng lùi cho độ dài đường đi và xử lý đường đi gần bằng không riêng.
4. **Probe chỉ đo, snap thay đổi vị trí.** Snap phải tránh kéo khi đang đi lên, bắt mặt quá dốc hoặc vượt khe ngoài luật cho phép; bản thân đoạn snap cũng phải được kiểm tra va chạm.
5. **`blocked` là phục hồi đầu bước thất bại; `truncated` là yêu cầu di chuyển chưa thực hiện hết.** Mẫu không chứng nhận vị trí trả về của nhánh blocked là an toàn. Nhánh truncated cần được ghi nhận và đo chi phí, không mặc định là lỗi spawn.
6. **Các dữ kiện cũ gắn với tư thế và hình học cũ.** Sau dịch chuyển, mặt đỡ có thể không còn ở dưới chân hoặc nhân vật đã chồng lấn. Phải truy vấn lại, tạo contact mới rồi mới công bố hỗ trợ cho gameplay.

</details>

## Checklist nghiệm thu

- [ ] Test đi nhanh qua vách mỏng dừng tại `x = 2.698` trong dung sai `1e-7`, không chỉ kiểm tra “không crash”.
- [ ] Tại góc vuông đồng thời, kết quả chứa cả pháp tuyến sàn lẫn tường và không đi sâu vào mặt nào.
- [ ] Test đi ngang trên sàn, rời tường và đi lên khỏi sàn đều giữ phần chuyển động hợp lệ.
- [ ] Sau `120` tick đứng yên trong mẫu, `y = 0.802`, vận tốc đứng bằng `0` và grounded là true.
- [ ] Spawn chồng lấn nhỏ được truy vấn lại sau sửa; khe không đủ rộng trả lỗi hữu hạn và không cập nhật `lastSafe`.
- [ ] Skin, sai số vị trí, sai số thời điểm và độ dài probe được khai báo riêng với đơn vị rõ ràng; skin không bị cộng hai lần.
- [ ] Grounded lấy từ hỗ trợ cuối bước; coyote time không được dùng làm contact cho nền, âm thanh hoặc vận tốc rơi.
- [ ] Mọi vòng phục hồi, vòng trượt và bù bước đều có giới hạn; log phân biệt `blocked`, `truncated` và số hiệu chỉnh.
- [ ] Cả hai ca thực hành rời sàn và chạm trần vượt qua assertion; contact trần không bị nhận thành sàn.
- [ ] Với engine hoặc tính năng mở rộng, dốc, snap, nền động, đổi collider và hiệu chỉnh mạng có cảnh thử riêng trước khi tuyên bố được hỗ trợ.

## 15. Tóm tắt quyết định cần mang theo

- Dùng sweep để xét đường đi; overlap ở đích không chống xuyên đầy đủ.
- Dùng phục hồi overlap như cơ chế hữu hạn, có xác minh và đường thất bại.
- Chỉ loại thành phần đang đi vào mặt, giữ phần tiếp tuyến và phần rời mặt.
- Sửa cả vận tốc liên quan, không chỉ chữa vị trí mỗi bước.
- Xét nhiều mặt ở góc; phân biệt dừng đúng với mắc kẹt do thuật toán.
- Tách skin, dung sai số, probe và snap.
- Xác định supported ở cuối bước bằng hình học hiện tại; coyote time là luật điều khiển riêng.
- Hình học sạch, ngân sách rõ và nhật ký có thể tái hiện quan trọng hơn việc tăng mọi tham số.

Mục tiêu không phải “không bao giờ xuất hiện overlap” bằng mọi giá. Mục tiêu là chuyển động dự đoán được: trường hợp bình thường trượt và bám mặt đúng, trường hợp biên không xuyên âm thầm, còn trường hợp không có nghiệm thì dừng hữu hạn và trả lại thông tin đủ để trò chơi xử lý.

## Tài liệu tham khảo

1. [Box2D — Collision](https://box2d.org/documentation/md_collision.html): Tra cứu ray cast, shape cast, contact manifold, khoảng cách hình học và time of impact; dùng để phân biệt câu hỏi overlap với câu hỏi trên đường đi.
2. [Box2D — Character Mover](https://box2d.org/documentation/md_character.html): Đối chiếu truy vấn mặt va chạm, bộ giải nhiều mặt và clip vector vận tốc; đây là bộ công cụ character mover, không phải hợp đồng của mẫu AABB trong bài.
3. [NVIDIA PhysX 5.3.1 — Character Controllers](https://nvidia-omniverse.github.io/PhysX/physx/5.3.1/docs/CharacterControllers.html): Tra cứu collide-and-slide, overlap recovery và contact offset; lưu ý giới hạn phục hồi và kiểm tra tư thế trước khi spawn.
4. [Godot Engine 4.5 — CharacterBody2D](https://docs.godotengine.org/en/4.5/classes/class_characterbody2d.html): Tra cứu `floor_max_angle`, `floor_snap_length`, `safe_margin`, `max_slides` và vận tốc nền khi triển khai trên Godot; không sao chép giá trị mặc định sang thế giới khác tỉ lệ.
