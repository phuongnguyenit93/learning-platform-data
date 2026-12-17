# Thiết kế bộ điều khiển đi, chạy, nhảy và trượt

> **Trọng tâm:** Thiết kế bộ điều khiển đi, chạy, nhảy và trượt bằng các luật có thể kiểm thử, từ ý định đầu vào đến vận tốc, tư thế và tiếp xúc thực tế. **Nguyên tắc cốt lõi:** Chỉ bộ giải chuyển động được phép xác nhận và cập nhật vị trí vật lý; thời gian hết trượt không bao giờ thay thế phép kiểm tra khoảng trống để đứng dậy.

## Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

- Viết được luật đi, chạy, nhảy và trượt, bao gồm điều kiện vào, điều kiện thoát và thứ tự ưu tiên.
- Phân biệt tốc độ mục tiêu, vận tốc đang có và độ dời thực tế sau va chạm.
- Dùng gia tốc, hãm, trọng lực và thời gian cố định mà không gắn tốc độ trò chơi với số khung hình vẽ.
- Thay đổi chiều cao vùng va chạm mà không làm chân nhân vật nhảy vị trí hoặc đầu xuyên trần.
- Tách mã nhận đầu vào, mã điều khiển chuyển động, giải va chạm và trình diễn để dễ chỉnh cảm giác chơi.
- Tạo ca kiểm thử cho những lần chuyển trạng thái dễ lỗi, thay vì chỉ thử chạy qua lại trên sàn trống.

Kiến thức nền cần có là vector vận tốc, đơn vị thời gian và vùng va chạm hình chữ nhật. Không cần một dự án trò chơi có sẵn để chạy ví dụ.

Một nhân vật có đủ bốn nút đi, chạy, nhảy và trượt chưa chắc đã có một bộ điều khiển tốt. Nếu bấm nhảy sát mép sàn mà lệnh bị mất, thả chạy mà nhân vật vẫn lao đi vô hạn, hoặc hết hoạt ảnh trượt thì đầu xuyên qua trần, vấn đề nằm ở **hợp đồng giữa ý định của người chơi, trạng thái chuyển động và kết quả va chạm**.

Bài học xây dựng một bộ điều khiển động học cho trò chơi đi cảnh 2D nhìn ngang. Mục tiêu là đi từ luật điều khiển rõ ràng đến một nguyên mẫu có thể chạy và kiểm thử, sau đó biết cách chuyển các quyết định ấy sang công cụ làm trò chơi. Các nguyên tắc vẫn hữu ích trong trò chơi 3D, nhưng phần xử lý dốc, bậc thang, camera và xoay nhân vật cần được mở rộng riêng.

Trong bài này, **trượt** là hành động hạ thấp thân người và tiêu hao đà trên mặt đất, chẳng hạn chạy lấy đà rồi luồn dưới chướng ngại. Đây không phải trượt tường, trượt trên băng, hay thuật toán “di chuyển rồi trượt dọc bề mặt va chạm”. Ba cơ chế đó có thể cùng tồn tại nhưng không dùng chung một luật chỉ vì cùng có chữ “trượt”.

## 1. Viết hợp đồng điều khiển trước khi viết câu lệnh di chuyển

Hãy chọn một trải nghiệm cụ thể. Nguyên mẫu này hướng đến nhân vật linh hoạt vừa phải: có một quãng lấy đà ngắn, đổi hướng không tức thời, chỉ nhảy khi có điểm tựa và chỉ trượt khi đang có đủ tốc độ ngang.

| Hành động hoặc tình huống | Luật của nguyên mẫu | Điều người chơi có thể dự đoán |
|---|---|---|
| Giữ trái hoặc phải khi đứng trên sàn | Tăng tốc về tốc độ đi | Không dịch chuyển một khoảng cố định mỗi khung hình |
| Giữ chạy cùng hướng di chuyển | Tốc độ mục tiêu chuyển sang chạy | Chạy nhanh hơn nhưng vẫn cần lấy đà |
| Thả hướng trên sàn | Hãm về 0 | Có một quãng dừng ngắn và ổn định |
| Bấm nhảy | Tạo một vận tốc hướng lên nếu đang có điểm tựa và có thể đứng thẳng | Giữ nút không tạo thêm lần nhảy |
| Bấm trượt khi đã đủ đà trên sàn | Hạ vùng va chạm, giữ hướng của đà và giảm dần tốc độ | Trượt không tự tạo tốc độ miễn phí |
| Đổi hướng khi đang trượt | Không đổi hướng trượt trong lần trượt hiện tại | Người chơi phải quyết định trước khi lao vào đường hầm |
| Trượt hết thời gian dưới trần thấp | Kết thúc đà trượt nhưng vẫn giữ thân thấp; cho phép bò chậm | Không đứng dậy xuyên trần và không bị khóa vĩnh viễn |
| Đi ra khỏi trần thấp | Chỉ đứng thẳng khi toàn bộ vùng đứng có chỗ | Tránh cắt đầu nhân vật vào mép trần |
| Bấm nhảy và trượt cùng một bước | Nhảy được ưu tiên nếu hợp lệ; nếu nhảy không hợp lệ mới xét trượt | Cùng một đầu vào không tạo hai hành động cùng lúc |
| Bấm trượt trên không | Bỏ qua | Không biến thành lướt ngang trên không ngoài thiết kế |

Đây là lựa chọn thiết kế, không phải chuẩn bắt buộc cho mọi trò chơi. Một trò chơi hành động có thể cho nhảy hủy trượt, còn trò chơi mô phỏng có thể yêu cầu người chơi tự đứng dậy. Điều cần giữ là luật được xác định trước, được phản ánh trong giao diện và được kiểm thử.

### Đừng ép mọi thứ vào một biến trạng thái duy nhất

“Đứng trên sàn” và “thân đang thấp” là hai chiều khác nhau của trạng thái. Một nhân vật có thể vừa thân thấp vừa đang rơi khỏi mép sàn. Nếu chỉ có một biến `isSliding`, bạn sẽ khó diễn tả trường hợp hết trượt nhưng chưa đủ chỗ đứng dậy.

Trong nguyên mẫu, trạng thái được tách thành:

- `grounded`: có tiếp xúc đỡ từ bên dưới sau lần di chuyển vừa xử lý.
- `stance`: `stand`, `slide` hoặc `low`.
- `vx`, `vy`: vận tốc ngang và dọc theo đơn vị thế giới mỗi giây.
- `slideTicks`: thời gian trượt còn lại, tính bằng số bước mô phỏng.
- Trạng thái nút ở bước trước để phát hiện cạnh bấm.

`low` là tư thế thấp bắt buộc khi không thể đứng dậy, không phải một lần trượt mới. Nó không tự sinh thêm đà. Hoạt ảnh đi, chạy, rơi hay trượt sẽ được suy ra từ những dữ liệu này.

## 2. Luồng dữ liệu: một nơi duy nhất quyết định vị trí

Một cấu trúc dễ kiểm soát phân tách các trách nhiệm sau:

```mermaid
flowchart TD
    device["Thiết bị: bàn phím hoặc tay cầm"] --> intent["Ý định theo bước: axis, run, jump, slide"]
    intent --> motor["Motor: ưu tiên hành động, vận tốc và tư thế"]
    motor --> solver["Bộ giải: quét chuyển động và xử lý va chạm"]
    solver --> state["Snapshot: vị trí hợp lệ và tiếp xúc đã xác nhận"]
    state --> animation["Hoạt ảnh theo tư thế và chuyển động thực"]
    state --> sound["Âm thanh theo hành động được chấp nhận"]
    state --> camera["Camera và hiệu ứng trình diễn"]
    state --> debug["Debug và bản ghi kiểm thử"]
```

**Chỉ một thành phần sở hữu vị trí vật lý của nhân vật.** Đừng để bộ điều khiển tăng tọa độ, hoạt ảnh kéo root đi thêm một đoạn, rồi rigid body lại dịch chuyển lần thứ ba. Nếu dùng chuyển động từ hoạt ảnh, hãy coi nó là nguồn yêu cầu di chuyển gửi vào cùng một đường xử lý va chạm, không phải một đường tắt bỏ qua va chạm.

Đầu vào cũng cần một chủ sở hữu. Cùng một cấu trúc `Intent` có thể được tạo từ bàn phím, tay cầm, bot thử nghiệm hoặc bản ghi phát lại. Nhờ vậy, luật nhảy không cần biết người chơi bấm phím nào.

### Tốc độ, vận tốc và độ dời không thể dùng thay nhau

Với bước thời gian \(\Delta t\):

\[
\Delta x_{yêu\ cầu} = v_x\Delta t
\]

Nhưng nếu có tường:

\[
\Delta x_{thực} \ne \Delta x_{yêu\ cầu}
\]

Tốc độ mục tiêu là điều người chơi muốn; vận tốc là trạng thái bộ điều khiển đang hướng đến; độ dời thực tế là điều thế giới cho phép. Khi nhân vật bị tường chặn, không nên cho hiệu ứng chạy phun bụi hoặc tiếng bước chân liên tục chỉ vì đầu vào ngang vẫn bằng 1. Có thể dùng tốc độ thực \(\Delta x_{thực}/\Delta t\) để điều chỉnh bước chân và hoạt ảnh.

## 3. Đi và chạy: đạt tốc độ bằng gia tốc có đơn vị

Thay vì `x += speed` mỗi khung hình, chọn vận tốc đích:

\[
v_{đích} = u\,s
\]

Trong đó \(u\in[-1,1]\) là trục ngang và \(s\) là tốc độ đi, chạy hoặc di chuyển thấp. Sau đó tiến vận tốc hiện tại về đích một lượng giới hạn:

\[
v_{mới}=\operatorname{approach}(v_{cũ},v_{đích},a\Delta t)
\]

`approach` không vượt quá đích. Điều này khác với việc liên tục cộng gia tốc không giới hạn khiến nhân vật chạy nhanh vô hạn.

Bộ thông số khởi đầu của ví dụ:

| Thông số | Giá trị | Ý nghĩa |
|---|---:|---|
| Bước mô phỏng | 0,02 s | 50 bước/giây |
| Tốc độ đi | 2,5 đơn vị/s | Mốc di chuyển thông thường |
| Tốc độ chạy | 5 đơn vị/s | Mốc tốc độ tối đa chủ động trên mặt đất |
| Tốc độ di chuyển thấp | 1,25 đơn vị/s | Có thể thoát khỏi đường hầm khi trượt đã hết |
| Gia tốc mặt đất | 25 đơn vị/s² | Từ 0 đến tốc độ chạy mất khoảng 0,2 s |
| Hãm khi thả hướng | 30 đơn vị/s² | Dừng ngắn hơn thời gian lấy đà |
| Gia tốc trên không | 8 đơn vị/s² | Có thể sửa quỹ đạo nhưng không xoay vận tốc ngay tức thì |

Nếu tốc độ ban đầu là 5 đơn vị/s và hãm đều 30 đơn vị/s², công thức liên tục cho thời gian dừng khoảng \(5/30=0,167\) s, quãng dừng khoảng \(5^2/(2\cdot30)=0,417\) đơn vị. Mô phỏng rời rạc có sai khác nhỏ theo cách tích phân. Hai con số vẫn cho nhà thiết kế một hình dung tốt hơn việc chỉ ghi “friction = 0.9”.

Trong mẫu, thả hướng khi đang bay giữ đà ngang; giữ một hướng khi bay cho phép điều chỉnh dần về tốc độ giới hạn trên không. Đây là luật có chủ ý. Nếu muốn nhả hướng là hãm ngay cả trên không, hãy tạo một thông số hãm trên không riêng và kiểm tra quãng đáp lại.

### Với di chuyển 3D hoặc từ trên xuống

Nếu nhận một vector hai trục, giới hạn độ dài vector đầu vào tối đa bằng 1 trước khi nhân tốc độ. Nếu không, giữ hai hướng vuông góc có thể tạo tốc độ lớn hơn giữ một hướng. Đối với tay cầm, nên giữ lại độ nghiêng nhỏ hơn 1 sau khi xử lý vùng chết, không chuẩn hóa mọi đầu vào thành độ dài 1. Ví dụ trong bài chỉ có một trục ngang nên không có vấn đề tốc độ đường chéo.

## 4. Nhảy: một xung hợp lệ và một quỹ đạo có thể đo

Quy ước của bài là trục Y dương hướng lên. Trọng lực có gia tốc \(-g\), với \(g>0\). Tại thời điểm chấp nhận nhảy, gán:

\[
v_y = v_{nhảy}
\]

Sau đó mỗi bước:

\[
v_y \leftarrow v_y-g\Delta t
\]

\[
y \leftarrow y+v_y\Delta t
\]

Đây là tích phân Euler bán ẩn: cập nhật vận tốc trước rồi dùng vận tốc mới để tính độ dời. Nếu chưa có trần và dùng mô hình liên tục để chọn tham số:

\[
v_{nhảy}=\sqrt{2gh}, \qquad t_{đỉnh}=\frac{v_{nhảy}}{g}
\]

Với \(g=20\), \(v_{nhảy}=7\), độ cao đỉnh lý tưởng là 1,225 đơn vị, thời gian tới đỉnh lý tưởng 0,35 s. Mã ở bước 0,02 s đạt đỉnh thấp hơn đôi chút vì tích phân rời rạc. Nếu chiều cao vượt vật cản là yêu cầu quan trọng, hãy đo quỹ đạo trong đúng cấu hình mô phỏng thay vì chỉ tin công thức liên tục.

### Điều kiện nhảy không phải `vy == 0`

Ở đỉnh quỹ đạo, vận tốc dọc có thể rất gần 0 nhưng nhân vật không đứng trên sàn. Khi đầu chạm trần, vận tốc dọc cũng bị đặt về 0 nhưng không có quyền nhảy lại. Quyền nhảy cần dữ liệu tiếp xúc hoặc phép thăm dò điểm tựa phù hợp.

Mẫu dùng trạng thái `grounded` từ lần di chuyển đã xác nhận. Nếu người chơi nhảy, trạng thái này được xóa ngay trước khi giải chuyển động. Sau khi di chuyển, chỉ va chạm từ phía dưới mới khẳng định đang được đỡ. Chạm tường hoặc chạm trần không cho quyền nhảy.

### Nút giữ khác cạnh bấm

Nếu mã nhảy kiểm tra “nút đang được giữ” và “đang trên sàn”, nhân vật có thể tự nhảy lại mỗi lần chạm đất. Mẫu phát hiện cạnh `false → true`: một lần giữ nút chỉ tạo một yêu cầu. Thả rồi bấm lại mới có yêu cầu khác.

Trong trò chơi thực, đầu vào có thể được đọc ở tốc độ vẽ 144 Hz còn vật lý chạy 50 Hz. Một lần bấm và thả giữa hai bước vật lý không được phép biến mất. Lớp đầu vào nên lưu cạnh bấm vào hàng đợi hoặc cờ chờ, để bước mô phỏng tiêu thụ đúng một lần. Không phát lại cùng một cạnh bấm ở mọi bước khi một khung hình vẽ phải chạy nhiều bước vật lý.

### Hai trợ giúp nên thêm sau khi luật cơ bản đã đúng

- **Coyote time:** cho phép nhảy trong một cửa sổ ngắn sau khi vừa rời mép sàn. Lưu thời điểm hoặc số bước cuối cùng có điểm tựa; không để cửa sổ này phục hồi sau khi đã nhảy.
- **Jump buffer:** giữ yêu cầu nhảy trong một cửa sổ ngắn trước khi đáp đất, rồi tiêu thụ nếu đáp đất hợp lệ. Phải xóa yêu cầu sau khi dùng để không tự bật nhiều lần.

Mã nguyên mẫu bên dưới cố ý chưa có hai trợ giúp này, chưa có nhảy hai lần và chưa có nhảy cao theo độ dài giữ nút. Nhờ vậy, các điều kiện cơ bản được quan sát độc lập trước khi thêm độ khoan dung cho đầu vào.

## 5. Trượt: kết hợp đà, thời gian và hình dạng

Trượt tốt không chỉ là thay tốc độ đi bằng một con số cao hơn. Cần quyết định ít nhất năm điều:

1. Cần đang ở đâu và nhanh đến mức nào mới được bắt đầu?
2. Bắt đầu có giữ vận tốc cũ hay tạo thêm lực đẩy?
3. Có đổi hướng hoặc hủy bằng nhảy được không?
4. Vùng va chạm thay đổi ra sao?
5. Khi hết trượt dưới trần thấp thì nhân vật làm gì?

Mẫu yêu cầu đang trên sàn, đang đứng và \(|v_x|\ge3\) đơn vị/s. Nó giữ đà hiện tại, giảm tốc với gia tốc hãm 5 đơn vị/s², kéo dài tối đa 20 bước, tức 0,4 s. Khi tốc độ còn dưới 1 đơn vị/s, bị tường chặn hoặc rời sàn, lần trượt cũng kết thúc. Trong thời gian trượt, hướng đầu vào không đảo được đà và lệnh nhảy không hủy trượt.

Không có nút “tự chạy lại slide” trong cùng một lần giữ. Mẫu không có thời gian hồi chiêu riêng, nhưng buộc phải thả rồi bấm lại và đáp ứng lại điều kiện tốc độ. Nếu cần ngăn chuỗi trượt liên tục ngay cả khi còn đà, thêm bộ đếm hồi chiêu và đưa nó vào điều kiện vào, thay vì chèn một độ trễ bí mật trong hoạt ảnh.

### Điểm neo ở chân giúp thay kích thước an toàn

Quy ước vị trí của nhân vật là tâm ngang tại **đáy** vùng va chạm, không phải tâm hình chữ nhật. Nếu chiều cao thay từ 1,8 xuống 0,9 đơn vị:

- Tọa độ chân không đổi.
- Đỉnh vùng va chạm hạ xuống.
- Không dịch nhân vật xuống đất hoặc làm họ bật lên.

Trong hệ dùng tâm collider, tâm phải đổi tương ứng. Với trục Y hướng lên và đáy cố định, tâm theo chiều đứng bằng `footY + height / 2`. Đừng chỉ đổi `height` nhưng giữ tâm cũ rồi sửa vị trí nhân vật bằng một số bù tùy tiện.

### Đứng dậy là một phép kiểm tra thể tích

Khi hết trượt, đặt thử **toàn bộ vùng va chạm đứng** vào vị trí chân hiện tại. Chỉ đổi sang đứng nếu vùng đó không chồng lấn vật rắn. Một tia bắn thẳng trên đỉnh đầu chưa đủ: mép vai hoặc mép capsule vẫn có thể bị mái nghiêng hay góc trần chặn.

```text
         mái thấp                         ra khỏi mái
    ██████████████                    ██████████████
        [đầu đứng]  <- bị chặn                          [thân đứng]
       [thân thấp]                                       |
──────────chân──────────────────────────────────────────chân─────
```

Khi không đủ chỗ, giữ `low`, không kéo dài trạng thái trượt vô hạn. Cho phép di chuyển thấp chậm để người chơi tự thoát ra. Chỉ khi cả bề rộng vùng đứng đã ra khỏi mép mái mới được đứng dậy.

## 6. Thứ tự một bước mô phỏng

Thứ tự cập nhật có thể thay đổi cảm giác và cả tính hợp lệ của luật. Mẫu dùng trình tự sau:

1. Kiểm tra dữ liệu đầu vào, phát hiện cạnh bấm.
2. Nếu đang thấp nhưng nay đã đủ chỗ, trở về tư thế đứng.
3. Xét nhảy hợp lệ; nếu không chấp nhận nhảy mới xét bắt đầu trượt.
4. Tính vận tốc ngang theo tư thế và tình trạng trên sàn/trên không.
5. Áp dụng trọng lực.
6. Gửi độ dời yêu cầu qua bộ giải va chạm, cập nhật tọa độ thực.
7. Chặn thành phần vận tốc tương ứng khi chạm tường, trần hoặc sàn.
8. Cập nhật `grounded`; kết thúc trượt nếu cần; thử đứng dậy an toàn.
9. Phát snapshot để hoạt ảnh, âm thanh và công cụ debug sử dụng.

Ở bước 3, điều kiện tốc độ bắt đầu trượt lấy từ vận tốc **đầu bước**, không phải vận tốc vừa được tăng ở bước 4. Đây là một quy ước nhất quán, giúp kiểm thử chính xác ngưỡng. Nếu thiết kế muốn dùng vận tốc cuối bước thì cần đổi thứ tự và cập nhật ca kiểm thử.

Luôn áp dụng một lượng trọng lực nhỏ mỗi bước ngay cả khi đang đứng trên sàn là cách nguyên mẫu xác nhận lại tiếp xúc: bộ giải chặn độ dời hướng xuống và báo có sàn. Cách này phù hợp với sàn tĩnh của ví dụ, không thay cho hệ bám dốc hoặc bệ chuyển động trong một công cụ hoàn chỉnh.

## 7. Ví dụ hoàn chỉnh: nguyên mẫu JavaScript chạy độc lập

### Phạm vi của mô hình

Sao chép toàn bộ khối mã sau vào `controller.cjs`, chạy bằng Node.js có hỗ trợ `node:assert/strict`:

```sh
node controller.cjs
```

Đây là mô phỏng đầu ra dạng văn bản, không cần thư viện đồ họa. Đơn vị thế giới là tùy chọn, nhưng mọi tốc độ trong mã đều tính trên giây. Thế giới mặc định gồm sàn, một mái thấp từ `x = 3` đến `x = 5`, và một bức tường ở `x = 9`. Nhân vật rộng 0,6, cao 1,8 khi đứng và 0,9 khi thấp. Trục Y dương hướng lên.

Bộ giải nhỏ trong ví dụ quét đoạn di chuyển theo X rồi theo Y với các hình chữ nhật tĩnh thẳng trục. Nó ngăn đi xuyên qua một mặt cản nằm trên từng đoạn quét, kể cả khi độ dời của trục đó lớn hơn bề dày vật cản. Tuy nhiên, đây **không phải** bộ giải va chạm liên tục tổng quát theo quỹ đạo chéo: thứ tự X trước Y có thể tạo thiên lệch ở góc. Không dùng nó như giải pháp hoàn chỉnh cho dốc, vật xoay, vật chuyển động, vật một chiều hoặc nhiều thân tương tác. Các giới hạn này được giữ rõ để tập trung vào luật bộ điều khiển.

```javascript
'use strict';
const assert = require('node:assert/strict');

const P = Object.freeze({
  dt: 0.02,
  halfWidth: 0.3,
  standHeight: 1.8,
  lowHeight: 0.9,
  walkSpeed: 2.5,
  runSpeed: 5,
  lowSpeed: 1.25,
  groundAccel: 25,
  groundBrake: 30,
  airAccel: 8,
  gravity: 20,
  jumpSpeed: 7,
  slideEnterSpeed: 3,
  slideEndSpeed: 1,
  slideDrag: 5,
  slideDurationTicks: 20
});
const EPS = 1e-9;
const FLOOR = Object.freeze({ x0: -100, x1: 100, y0: -5, y1: 0 });
const DEFAULT_WORLD = [
  FLOOR,
  { x0: 3, x1: 5, y0: 1.2, y1: 4 },
  { x0: 9, x1: 9.5, y0: 0, y1: 4 }
];
const overlap = (a0, a1, b0, b1) =>
  a1 > b0 + EPS && a0 < b1 - EPS;
const approach = (value, target, maxChange) =>
  value + Math.max(-maxChange, Math.min(maxChange, target - value));
const heightOf = s => s.stance === 'stand' ? P.standHeight : P.lowHeight;

function createMotor({ solids = DEFAULT_WORLD, start = {} } = {}) {
  // Copy geometry: changing the caller's array cannot change a running world.
  const world = solids.map(r => {
    for (const key of ['x0', 'x1', 'y0', 'y1']) {
      if (!Number.isFinite(r[key])) throw new Error('Invalid solid');
    }
    if (r.x1 <= r.x0 || r.y1 <= r.y0) throw new Error('Invalid solid');
    return Object.freeze({ ...r });
  });

  function canOccupy(x, y, h) {
    return !world.some(r =>
      overlap(x - P.halfWidth, x + P.halfWidth, r.x0, r.x1) &&
      overlap(y, y + h, r.y0, r.y1));
  }
  function canStand(s) {
    return canOccupy(s.x, s.y, P.standHeight);
  }
  function hasSupport(s) {
    return world.some(r =>
      overlap(s.x - P.halfWidth, s.x + P.halfWidth, r.x0, r.x1) &&
      Math.abs(s.y - r.y1) <= EPS);
  }

  // Sweep one axis, starting from a non-overlapping shape.
  function sweepX(s, dx) {
    let allowed = dx, hit = false;
    const left = s.x - P.halfWidth, right = s.x + P.halfWidth;
    for (const r of world) {
      if (!overlap(s.y, s.y + heightOf(s), r.y0, r.y1)) continue;
      if (dx > 0 && right <= r.x0 + EPS && right + dx >= r.x0 - EPS) {
        const gap = Math.max(0, r.x0 - right);
        if (gap <= allowed) { allowed = gap; hit = true; }
      } else if (dx < 0 && left >= r.x1 - EPS && left + dx <= r.x1 + EPS) {
        const gap = Math.min(0, r.x1 - left);
        if (gap >= allowed) { allowed = gap; hit = true; }
      }
    }
    s.x += allowed;
    return hit;
  }
  function sweepY(s, dy) {
    let allowed = dy, floor = false, ceiling = false;
    const top = s.y + heightOf(s);
    for (const r of world) {
      if (!overlap(s.x - P.halfWidth, s.x + P.halfWidth, r.x0, r.x1)) continue;
      if (dy > 0 && top <= r.y0 + EPS && top + dy >= r.y0 - EPS) {
        const gap = Math.max(0, r.y0 - top);
        if (gap <= allowed) { allowed = gap; ceiling = true; }
      } else if (dy < 0 && s.y >= r.y1 - EPS && s.y + dy <= r.y1 + EPS) {
        const gap = Math.min(0, r.y1 - s.y);
        if (gap >= allowed) { allowed = gap; floor = true; }
      }
    }
    s.y += allowed;
    return { floor, ceiling };
  }

  let state = {
    x: start.x ?? 0, y: start.y ?? 0,
    vx: start.vx ?? 0, vy: start.vy ?? 0,
    grounded: false, stance: 'stand', slideTicks: 0,
    previousJump: false, previousSlide: false, tick: 0
  };
  for (const key of ['x', 'y', 'vx', 'vy']) {
    if (!Number.isFinite(state[key])) throw new Error('Invalid spawn');
  }
  if (!canStand(state)) throw new Error('Spawn overlaps world');
  state.grounded = state.vy <= 0 && hasSupport(state);

  function snapshot() {
    let mode;
    if (state.stance === 'slide') mode = 'slide';
    else if (!state.grounded) mode = state.vy > 0 ? 'rise' : 'fall';
    else if (state.stance === 'low') mode = 'low';
    else if (Math.abs(state.vx) < EPS) mode = 'idle';
    else mode = Math.abs(state.vx) > P.walkSpeed + EPS ? 'run' : 'walk';
    return Object.freeze({ ...state, height: heightOf(state), mode });
  }

  function step(input = {}) {
    const axis = input.axis ?? 0;
    const run = input.run ?? false;
    const jump = input.jump ?? false;
    const slide = input.slide ?? false;
    if (!Number.isFinite(axis) || Math.abs(axis) > 1 ||
        [run, jump, slide].some(v => typeof v !== 'boolean')) {
      throw new Error('Invalid input');
    }
    // Validate first; a rejected input must not advance time or mutate state.
    const s = { ...state };
    const jumpPressed = jump && !s.previousJump;
    const slidePressed = slide && !s.previousSlide;
    s.previousJump = jump;
    s.previousSlide = slide;
    s.tick++;

    if (s.stance === 'low' && canStand(s)) s.stance = 'stand';
    const mayJump = s.grounded && s.stance !== 'slide' && canStand(s);
    const maySlide = s.grounded && s.stance === 'stand' &&
      Math.abs(s.vx) >= P.slideEnterSpeed;
    if (jumpPressed && mayJump) {
      s.stance = 'stand';
      s.vy = P.jumpSpeed;
      s.grounded = false;
    } else if (slidePressed && maySlide) {
      s.stance = 'slide';
      s.slideTicks = P.slideDurationTicks;
    }

    if (s.stance === 'slide') {
      s.vx = approach(s.vx, 0, P.slideDrag * P.dt);
      s.slideTicks--;
    } else if (s.grounded) {
      const speed = s.stance === 'low' ? P.lowSpeed :
        (run ? P.runSpeed : P.walkSpeed);
      const accel = axis === 0 ? P.groundBrake : P.groundAccel;
      s.vx = approach(s.vx, axis * speed, accel * P.dt);
    } else if (axis !== 0) {
      // No input in air preserves momentum; input gives limited air control.
      s.vx = approach(s.vx, axis * P.runSpeed, P.airAccel * P.dt);
    }

    s.vy -= P.gravity * P.dt;
    const oldX = s.x;
    if (sweepX(s, s.vx * P.dt)) s.vx = 0;
    const contact = sweepY(s, s.vy * P.dt);
    if (contact.floor || contact.ceiling) s.vy = 0;
    s.grounded = contact.floor;

    if (s.stance === 'slide' && (!s.grounded || s.slideTicks <= 0 ||
        Math.abs(s.vx) < P.slideEndSpeed)) {
      s.slideTicks = 0;
      s.stance = canStand(s) ? 'stand' : 'low';
    }
    if (s.stance === 'low' && canStand(s)) s.stance = 'stand';
    state = s;
    return Object.freeze({ ...snapshot(), actualVx: (s.x - oldX) / P.dt });
  }
  return Object.freeze({ step, snapshot });
}

// Tests use the same public input interface as a game input adapter.
function advance(motor, ticks, input = {}) {
  let result = motor.snapshot();
  for (let i = 0; i < ticks; i++) result = motor.step(input);
  return result;
}
function close(a, b, tolerance = 1e-8) {
  assert.ok(Math.abs(a - b) <= tolerance, `${a} differs from ${b}`);
}
let passed = 0;
function test(name, fn) {
  fn(); passed++; console.log(`PASS ${name}`);
}

test('walk, run, then brake on an unobstructed floor', () => {
  const m = createMotor({ solids: [FLOOR] });
  close(advance(m, 10, { axis: 1 }).vx, P.walkSpeed);
  close(advance(m, 10, { axis: 1, run: true }).vx, P.runSpeed);
  close(advance(m, 20).vx, 0);
  assert.equal(m.snapshot().grounded, true);
});

test('holding jump does not repeat after landing', () => {
  const m = createMotor({ solids: [FLOOR] });
  let apex = 0;
  for (let i = 0; i < 100; i++) {
    const s = m.step({ jump: true });
    apex = Math.max(apex, s.y);
  }
  assert.ok(apex > 1.1 && apex < 1.225);
  close(m.snapshot().y, 0);
  assert.equal(m.snapshot().grounded, true);
  m.step({ jump: false });
  assert.ok(m.step({ jump: true }).vy > 0);
});

test('jump wins when jump and slide are both legal', () => {
  const m = createMotor({ solids: [FLOOR], start: { vx: 5 } });
  const s = m.step({ jump: true, slide: true });
  assert.equal(s.stance, 'stand');
  assert.equal(s.grounded, false);
  assert.ok(s.vy > 0);
});

test('no slide activation while airborne', () => {
  const m = createMotor({ solids: [FLOOR], start: { vx: 5 } });
  m.step({ jump: true });
  assert.notEqual(m.step({ slide: true }).stance, 'slide');
});

test('slide preserves direction and becomes low beneath a roof', () => {
  const m = createMotor({ start: { x: 2.2, vx: 5 } });
  const footY = m.snapshot().y;
  const first = m.step({ axis: -1, slide: true });
  assert.equal(first.stance, 'slide');
  assert.ok(first.vx > 0);
  close(first.height, P.lowHeight);
  close(first.y, footY);
  const low = advance(m, 19, { axis: 1 });
  assert.equal(low.stance, 'low');
  close(low.y, 0);
  const blockedJump = m.step({ jump: true });
  assert.equal(blockedJump.grounded, true);
  assert.equal(blockedJump.stance, 'low');
  const outside = advance(m, 80, { axis: 1 });
  assert.ok(outside.x > 5.3);
  assert.equal(outside.stance, 'stand');
  close(outside.height, P.standHeight);
});

test('standing body cannot walk through the low roof side', () => {
  const m = createMotor();
  const s = advance(m, 100, { axis: 1, run: true });
  close(s.x, 3 - P.halfWidth);
  close(s.vx, 0);
  close(s.actualVx, 0);
});

test('a wall stops slide and does not produce penetration', () => {
  const m = createMotor({ start: { x: 8.6, vx: 5 } });
  m.step({ slide: true });
  const s = m.step({ slide: true });
  close(s.x, 9 - P.halfWidth);
  close(s.vx, 0);
  assert.notEqual(s.stance, 'slide');
});

test('head contact cancels upward velocity, not grants grounded', () => {
  const ceiling = { x0: -10, x1: 10, y0: 2.3, y1: 3 };
  const m = createMotor({ solids: [FLOOR, ceiling] });
  let hitCeiling = false;
  for (let i = 0; i < 20; i++) {
    const s = m.step({ jump: true });
    assert.ok(s.y <= 0.5 + EPS);
    if (s.y > 0 && Math.abs(s.vy) < EPS) {
      hitCeiling = true;
      assert.equal(s.grounded, false);
    }
  }
  assert.equal(hitCeiling, true);
});

test('invalid input is rejected without advancing simulation', () => {
  const m = createMotor();
  const before = m.snapshot();
  assert.throws(() => m.step({ axis: Number.NaN }), /Invalid input/);
  assert.deepEqual(m.snapshot(), before);
});

console.log(`${passed} tests passed; fixed dt = ${P.dt} seconds`);
```

Đầu ra kết thúc bằng:

```text
9 tests passed; fixed dt = 0.02 seconds
```

### Phân tích lựa chọn thiết kế theo trách nhiệm

**`createMotor` giữ trạng thái riêng.** Bên ngoài chỉ gửi đầu vào và đọc snapshot. Các snapshot là bản sao nên một công cụ debug không thể vô tình sửa vận tốc của lần mô phỏng tiếp theo. Dữ liệu đầu vào sai bị từ chối trước khi tăng số bước.

**`canStand` không phải lệnh đổi tư thế.** Nó trả lời một câu hỏi hình học. Bộ điều khiển mới quyết định khi nào dùng câu trả lời ấy. Đây là ranh giới quan trọng khi thay bộ giải nhỏ bằng truy vấn collider của công cụ.

**`sweepX` và `sweepY` là một bộ thay thế tối thiểu cho công cụ vật lý.** Sau khi tọa độ X đã được chặn, bộ giải mới quét Y. Khi chạm trần, chỉ thành phần vận tốc dọc bị hủy; khi chạm tường, thành phần ngang bị hủy. Chạm trần không đặt `grounded = true`.

**`grounded` được xác nhận lại sau chuyển động.** Khi nhân vật vừa rời mép sàn, phép quét hướng xuống không còn tìm thấy mặt đỡ. Trạng thái chuyển sang trên không ngay trong snapshot cuối bước. Việc có cho phép nhảy muộn sau đó hay không là nhiệm vụ của coyote time, không phải kéo dài sai dữ liệu tiếp xúc.

**`slideTicks` là thời gian mô phỏng.** 20 bước luôn tương ứng 0,4 s trong cấu hình này. Đừng giảm nó theo số khung hình vẽ. Nếu đổi bước mô phỏng, hãy tính lại số bước từ thời lượng thiết kế hoặc lưu thời gian bằng giây.

**Tư thế thấp có đường thoát.** Sau 20 bước, trượt hết nhưng mái vẫn chặn thân đứng. `low` tiếp tục cho phép di chuyển chậm. Khi nhân vật ra xa đến mức toàn bộ bề rộng không còn nằm dưới mái, phép thử đứng thành công. Không cần nới rộng xuyên vật cản hoặc dịch chuyển nhân vật ra ngoài bằng một cú teleport.

### Đừng diễn giải quá mức từ ví dụ

Mẫu tạo thân ở tư thế đứng và kiểm tra không chồng lấn ngay khi sinh. Nếu trò chơi cần sinh nhân vật dưới trần thấp, phải thiết kế thêm cấu hình tư thế ban đầu hợp lệ và cách chọn điểm sinh. Nó cũng không giải quyết trường hợp vật rắn xuất hiện chồng vào thân sau khi mô phỏng bắt đầu.

Trục X được giải trước Y nên một bước chéo sát góc có thể khác bộ giải động học của công cụ. Sai khác này không có nghĩa mọi công cụ phải được chỉnh để giống mã minh họa. Hãy giữ hợp đồng hành động, thay lớp hình học bằng API đúng của công cụ, rồi viết lại các kiểm thử tiếp xúc theo môi trường thực.

## 8. Chuyển nguyên tắc sang công cụ làm trò chơi

### Godot 4.5: vận tốc không phải độ dời

Với `CharacterBody2D`, điều khiển chuyển động trong `_physics_process()`, đặt thuộc tính `velocity` rồi gọi `move_and_slide()`. Hàm này dùng bước vật lý trong tính toán và có thể thay đổi vận tốc khi va chạm. Không nhân `velocity` với `delta` lần nữa trước khi gán để gọi `move_and_slide()`. Ngược lại, `move_and_collide()` nhận một vector độ dời nên thường cần `velocity * delta`. Tài liệu chính thức giải thích sự khác nhau này trong [Using CharacterBody2D/3D, Godot 4.5](https://docs.godotengine.org/en/4.5/tutorials/physics/using_character_body_2d.html).

`is_on_floor()` mô tả kết quả lần gọi `move_and_slide()` gần nhất. Phân loại sàn phụ thuộc vào hướng lên và góc sàn tối đa. Khi chuyển luật từ bài này sang Godot 2D mặc định, nhớ đổi dấu: bài dùng Y dương hướng lên, còn cấu hình 2D mặc định của Godot dùng hướng lên `(0, -1)`. Các thuộc tính tiếp xúc, `floor_snap_length` và giới hạn góc được mô tả ở [CharacterBody2D, Godot 4.5](https://docs.godotengine.org/en/4.5/classes/class_characterbody2d.html).

Chuyển động “slide” do `move_and_slide()` xử lý là phản hồi va chạm, không tự tạo ra hành động trượt thấp của nhân vật. Bạn vẫn cần luật vào/thoát tư thế, thay vùng va chạm và truy vấn khoảng trống để đứng dậy.

### Unity: phân biệt `Move` với việc tự cộng trọng lực

`CharacterController.Move` nhận độ dời cho lần gọi, bị giới hạn bởi va chạm và trả về `CollisionFlags`. Nó không tự áp dụng trọng lực. Vì vậy, khi dùng đường đi này, mã cần tự quản lý vận tốc dọc và thường chuyển vận tốc sang độ dời bằng bước thời gian đúng một lần. Xem [CharacterController.Move, Unity 6.0](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/CharacterController.Move.html).

Khi dùng capsule thay cho hình chữ nhật, kích thước đứng/thấp và truy vấn kiểm tra đứng phải dùng cùng hệ tọa độ, lớp va chạm và hình dạng tương ứng. Không kiểm tra một hộp rất hẹp rồi mở rộng thành một capsule lớn hơn. Quy tắc giữ chân cố định cũng phải tính đến vị trí tâm collider trong không gian local và tỉ lệ của đối tượng.

### Bộ điều khiển động học không thay cho vật thể vật lý tự do

Một nhân vật được điều khiển động học phù hợp khi cần kiểm soát trực tiếp tốc độ, quỹ đạo và ưu tiên hành động. Nếu chọn nhân vật dựa trên rigid body, hãy dùng đường lực, xung hoặc vận tốc tương thích với bộ giải vật lý của công cụ, không đồng thời chỉnh transform mỗi khung hình. Dù chọn đường nào, vẫn cần luật rõ về quyền nhảy, thay tư thế, kiểm tra đứng và cách phản hồi đầu vào. Đây là phần thiết kế độc lập với API.

## 9. Chỉnh cảm giác bằng các phép đo nhỏ

Đừng đổi cả trọng lực, tốc độ và camera cùng lúc rồi đánh giá “có vẻ đỡ trôi hơn”. Hãy dựng một khu thử gồm sàn dài, tường, bệ cao, mép vực và đường hầm thấp. Vẽ vùng va chạm và hiển thị:

```text
bước mô phỏng | đầu vào | vx, vy | độ dời thực
có sàn?      | tư thế | thời gian trượt còn lại
đứng được?   | sàn/tường/trần vừa chạm
```

Một quy trình tinh chỉnh có thể là:

1. **Chốt thang đo:** chiều cao nhân vật, chiều rộng hố thông thường, độ cao bệ cần vượt.
2. **Chỉnh tốc độ chạy và đi:** đo thời gian qua một quãng cố định khi đã đạt tốc độ.
3. **Chỉnh lấy đà và hãm:** đo quãng đường tới tốc độ chạy và quãng dừng sau khi thả hướng.
4. **Chỉnh nhảy:** đo độ cao đỉnh, thời gian bay và tầm ngang với một vận tốc xuất phát đã biết.
5. **Chỉnh trượt:** đo quãng trượt theo các vận tốc đầu vào khác nhau, độ cao có thể luồn và cách thoát dưới mái.
6. **Thêm độ khoan dung:** coyote time, jump buffer hoặc hủy động tác sau khi các ca cơ bản đã ổn.
7. **Chỉnh phản hồi:** hoạt ảnh, âm thanh và camera làm rõ hành động đã được chấp nhận, không che giấu lỗi của bộ điều khiển.

Dùng cùng một bản ghi đầu vào khi so sánh các bộ tham số. Một quỹ đạo mới chỉ đáng đánh giá nếu người thử biết mình đã thay điều gì. Thay đổi gia tốc có thể làm khoảng chạy lấy đà dài hơn, từ đó khiến bước nhảy hụt dù các tham số nhảy không hề đổi.

### Hoạt ảnh và âm thanh nên bám vào sự kiện nào?

- Âm nhảy phát khi yêu cầu nhảy được **chấp nhận**, không phải mỗi khi nút được bấm.
- Âm đáp phát khi `grounded` chuyển từ `false` sang `true`, có thể dùng vận tốc rơi trước va chạm để chọn mức mạnh nhẹ.
- Hiệu ứng bắt đầu trượt phát khi tư thế thực sự chuyển vào `slide`.
- Tốc độ hoạt ảnh đi/chạy có thể dựa vào chuyển động thực tế; cần chính sách riêng khi đẩy vào tường.
- Camera có thể hạ từ từ khi trượt để tránh giật hình, nhưng collider phải thay đổi theo luật ngay tại bước hành động được chấp nhận. Đừng để một nội suy camera quyết định khi nào đầu hết va vào trần.

Một nhân vật đứng yên vì bị tường cản vẫn có thể phát hoạt ảnh gồng chạy nếu đó là lựa chọn thẩm mỹ. Điều cần tránh là nhầm đầu vào mong muốn với xác nhận rằng nhân vật đã di chuyển.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể và cách kiểm chứng |
|---|---|---|
| Máy mạnh chạy nhanh hơn | Cộng vị trí mỗi khung hình hoặc nhân thời gian sai số lần, làm tốc độ phụ thuộc máy | Chạy motor bằng bước cố định; đổi vận tốc sang độ dời đúng một lần tại API nhận độ dời. So sánh quãng đường trong cùng 2 giây mô phỏng ở hai tốc độ vẽ. |
| Nhảy được ở đỉnh quỹ đạo | Dùng `vy == 0` thay tiếp xúc sàn, tạo thêm quyền nhảy trên không | Chỉ cho nhảy bằng `grounded` và các điều kiện tư thế. Hiển thị riêng tiếp xúc trần, sàn và `vy`; chạm trần không được phục hồi quyền nhảy. |
| Giữ nhảy khiến tự bật lại khi đáp | Nút đang giữ bị coi là lệnh mới hoặc buffer không được tiêu thụ | Dùng cạnh `false → true`, xóa yêu cầu sau khi chấp nhận hoặc hết hạn; ghi số cạnh tạo ra và số lần nhảy trong thử nghiệm giữ nút 100 bước. |
| Bấm nhanh đôi lúc không có tác dụng | Đọc rồi xóa cạnh bấm giữa hai bước vật lý khiến motor không thấy sự kiện | Lưu cạnh ở adapter đầu vào đến khi một bước mô phỏng tiêu thụ. Thử bấm và thả hoàn toàn giữa hai bước; phải nhận đúng một yêu cầu, không phải không nhận hoặc nhận hai lần. |
| Trượt làm chân lún xuống hoặc bật lên | Đổi chiều cao quanh tâm cũ khiến đáy collider đổi theo | Neo ở chân hoặc tính lại tâm bằng `footY + height / 2`. Vẽ đáy trước và sau đổi tư thế, xác nhận tọa độ chân không đổi trên sàn phẳng. |
| Hết trượt thì xuyên mái | Timer hoặc hoạt ảnh ra lệnh đứng mà không kiểm tra thể tích đứng | Truy vấn toàn bộ collider đứng tại vị trí chân hiện tại; nếu chồng lấn, giữ `low`. Vẽ vùng đứng dự kiến và thử ngay sát hai mép mái. |
| Kẹt mãi trong trạng thái trượt | Gộp hành động tạo đà và tư thế thấp bắt buộc nên không có đường thoát | Kết thúc `slide` đúng điều kiện, chuyển `low` khi còn mái và cho di chuyển chậm hai hướng; đứng lại khi truy vấn khoảng trống thành công. |
| Chạm tường nhưng vận tốc ngang vẫn tích lũy | Motor không nhận phản hồi va chạm, làm lần rời tường lao đi bất thường | Hủy thành phần vận tốc bị mặt cản chặn; kiểm tra `vx = 0` và độ dời thực bằng 0 khi đẩy vào tường. Không dùng tốc độ yêu cầu làm bằng chứng đã di chuyển. |
| Nhảy đôi khi bị hút xuống sàn | Bám sàn vẫn chạy sau khi nhảy hoặc hai thành phần cùng sửa vị trí | Xóa trạng thái bám sàn khi chấp nhận nhảy, chỉ cho một đường di chuyển sở hữu vị trí. Ghi thứ tự snap, nhận nhảy và giải va chạm để tìm lần ghi đè. |
| Hành vi đổi khi giảm tốc độ vẽ | Timer tính theo frame vẽ hoặc một cạnh đầu vào bị dùng lại ở nhiều bước bù | Giảm timer theo bước mô phỏng, tiêu thụ cạnh đúng một lần; phát lại cùng chuỗi Intent theo tick ở nhiều lịch vẽ và so sánh snapshot cuối. |

Với vật lý bước cố định, hình vẽ có thể cần nội suy giữa hai snapshot để chuyển động mượt trên màn hình. Nội suy chỉ ảnh hưởng phần trình diễn; không ghi ngược vị trí đã nội suy vào mô phỏng.

### Khi mở rộng sang nhiều người chơi

Giữ cấu trúc đầu vào theo số bước giúp máy chủ và máy khách nói về cùng một yêu cầu. Tuy nhiên, bước thời gian cố định **không tự bảo đảm** mọi máy cho cùng kết quả, đặc biệt khi bộ giải vật lý hoặc thứ tự tiếp xúc khác nhau. Nếu bổ sung dự đoán và sửa sai, snapshot phải chứa đủ trạng thái ảnh hưởng bước tiếp theo: vận tốc, tư thế, quyền nhảy, timer trượt, buffer và thời gian hồi chiêu nếu có. Chỉ đồng bộ tọa độ mà bỏ qua trạng thái hành động sẽ dễ làm nhân vật bị giật, tự đứng dưới mái hoặc trượt sai thời lượng.

Đây là lý do nên để motor nhận một `Intent` độc lập và xuất trạng thái rõ ràng ngay từ nguyên mẫu chơi đơn. Chưa cần triển khai mạng để nhận được lợi ích về khả năng phát lại và kiểm thử.

## Bài thực hành

### Bài 1: tính vận tốc và quãng đường trên sàn trống

Một motor bắt đầu ở `x = 0`, `vx = 0`, đứng trên sàn phẳng không có mái hay tường. Dùng `dt = 0,02 s`, gia tốc mặt đất `25 đơn vị/s²`, hãm `30 đơn vị/s²`, tốc độ chạy `5 đơn vị/s`. Trong 6 bước đầu, giữ `axis = 1, run = true`; trong 3 bước tiếp theo thả hướng (`axis = 0`). Mỗi bước tiến vận tốc về đích không vượt quá đích, rồi tính `x += vx * dt` bằng vận tốc mới.

Lập bảng vận tốc sau từng bước 1–9, tính vị trí sau bước 9 và giải thích vì sao không đạt ngay tốc độ 5 ở bước đầu. Không dùng công thức chuyển động liên tục thay cho tổng rời rạc.

<details>
<summary>Đáp án gợi ý Bài 1</summary>

Mỗi bước có hướng tăng tối đa `25 × 0,02 = 0,5`; mỗi bước thả hướng giảm tối đa `30 × 0,02 = 0,6` về 0.

| Bước | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `vx` (đơn vị/s) | 0,5 | 1 | 1,5 | 2 | 2,5 | 3 | 2,4 | 1,8 | 1,2 |

Tổng vận tốc trong chín bước là `15,9`, nên `x = 15,9 × 0,02 = 0,318` đơn vị. Tốc độ đích 5 không phải vận tốc tức thời: giới hạn gia tốc chỉ cho tăng 0,5 mỗi bước. Sau bước 9 nhân vật vẫn chưa dừng vì chưa có đủ bước hãm.

</details>

### Bài 2: mô tả một chuỗi đầu vào

Nhân vật bắt đầu đứng trên sàn, `vx = 5`, không có trần. Trong một bước, người chơi bấm đồng thời nhảy và trượt; sau đó giữ cả hai nút 100 bước. Theo đúng luật của mã:

1. Hành động nào được chấp nhận ở bước đầu?
2. Nhân vật có tự nhảy lại sau khi đáp không?
3. Có bắt đầu trượt sau khi đáp chỉ vì nút trượt vẫn được giữ không?
4. Cần một thay đổi đầu vào nào để tạo yêu cầu trượt mới?

<details>
<summary>Đáp án gợi ý Bài 2</summary>

Nhảy được ưu tiên vì cả hai hành động đều hợp lệ. Thân vẫn đứng và rời sàn. Giữ nhảy không tạo cạnh bấm mới nên không tự nhảy lại. Cạnh bấm trượt đã xuất hiện cùng bước nhưng không được giữ làm lệnh chờ; giữ nút đến lúc đáp không tự bắt đầu trượt. Phải thả rồi bấm lại trượt, đồng thời vẫn đáp ứng điều kiện đang trên sàn, tư thế đứng và đủ tốc độ.

</details>

### Bài 3: thiết kế một đường hầm có thể thoát

Giữ kích thước nhân vật như mẫu: rộng 0,6; cao 1,8 khi đứng; cao 0,9 khi thấp. Đường hầm có mặt dưới mái tại `y = 1,2`, bắt đầu ở `x = 3` và kết thúc ở `x = 5`, sàn tại `y = 0`.

1. Nhân vật đứng có đi vào được không? Nhân vật thấp có đi vào được không?
2. Khi tâm ngang của chân ở `x = 5,1`, có được đứng dậy chưa?
3. Tại sao hết thời gian trượt không đồng nghĩa với được đổi chiều cao về 1,8?
4. Thêm một kiểm thử cho phép đi lùi ra khỏi đường hầm khi đang `low`.

<details>
<summary>Đáp án gợi ý Bài 3</summary>

Thân đứng cao hơn khoảng trống nên bị chặn, thân thấp còn dư 0,3 đơn vị nên có thể luồn qua. Ở `x = 5,1`, mép trái thân là 4,8, vẫn nằm dưới mái; mở rộng thành thân đứng sẽ chồng lấn mái nên chưa được đứng. Trong mô hình biên tiếp xúc không coi là xuyên vật, khi mép trái đạt 5, tức tâm ngang đạt 5,3, toàn thân mới hết phần nằm dưới mái. Timer chỉ quyết định kết thúc hành động tạo đà; khoảng trống hình học quyết định có thể đứng hay không. Kiểm thử đi lùi nên khởi tạo bằng cách chạy/trượt vào đường hầm như ca mẫu, chờ về `low`, giữ hướng âm cho đến khi toàn thân ra khỏi đầu mái bên trái, rồi xác nhận thân đứng và không có lần nhảy vị trí theo Y.

Một ca kiểm thử cụ thể, đặt cùng phạm vi với `createMotor`, `advance`, `close` và `test` của ví dụ:

```javascript
test('low stance can exit the roof backwards without moving the feet', () => {
  const m = createMotor({ start: { x: 2.2, vx: 5 } });
  m.step({ slide: true });
  assert.equal(advance(m, 19, { axis: 1 }).stance, 'low');
  let s;
  for (let i = 0; i < 100; i++) {
    s = m.step({ axis: -1 });
    close(s.y, 0);
    if (s.x > 2.7 + EPS && s.x < 5.3 - EPS) {
      assert.equal(s.stance, 'low');
      close(s.height, P.lowHeight);
    }
  }
  assert.ok(s.x < 2.7);
  assert.equal(s.stance, 'stand');
  close(s.height, P.standHeight);
});
```

Ca này kiểm tra cả khả năng thoát về bên trái và bất biến đáy thân; nó không khởi tạo trái phép một thân đứng ngay bên trong mái.

</details>

### Bài 4: thêm jump buffer mà không tạo nhảy vô hạn

Bổ sung một cửa sổ lưu yêu cầu nhảy dài 5 bước. Đề bài chỉ cho phép nhảy một lần từ mặt đất; không thêm nhảy hai lần hoặc coyote time.

- Lưu yêu cầu khi có cạnh bấm nhảy.
- Cho phép yêu cầu được dùng khi nhân vật đáp trong cửa sổ.
- Xóa yêu cầu sau khi dùng hoặc hết hạn.
- Xác định rõ lệnh sẽ được dùng ngay cuối bước đáp hay đầu bước kế tiếp.
- Viết ca bấm trước khi đáp 2 bước, bấm quá sớm, giữ nút sau khi đáp, và đứng dưới trần thấp.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

Chọn xử lý buffer **ở đầu bước**, trước cập nhật vận tốc và giải va chạm. Khi có cạnh ở bước `t`, lưu `expiresAt = t + 4`; yêu cầu hợp lệ ở năm đầu bước `t, t+1, t+2, t+3, t+4`. Đầu bước `t+5` thì hết hạn. Đây là một quy ước biên cụ thể, không phải năm bước thêm sau bước nhận.

Thứ tự thay phần xét nhảy của motor:

1. Tăng số tick, phát hiện cạnh; cạnh mới tạo hoặc thay yêu cầu và mốc hết hạn.
2. Nếu `tick > expiresAt`, xóa yêu cầu. Không gia hạn vì nút còn giữ.
3. Nếu đang `low` và nay đứng được, đổi về `stand` như mẫu.
4. Khi yêu cầu còn hạn và `grounded && stance !== 'slide' && canStand(s)`, gán vận tốc nhảy 7, đổi `grounded` thành false, chuyển `stand`, **xóa yêu cầu ngay**. Chỉ khi không nhận nhảy mới xét bắt đầu trượt.
5. Tiếp tục trọng lực và một lần giải chuyển động như cũ. Đáp đất cuối bước chỉ cập nhật tiếp xúc; yêu cầu chờ được xét vào đầu bước kế tiếp nếu còn hạn.

Như vậy, một lần đáp cuối bước 102 chỉ có thể tiêu thụ buffer ở đầu 103. Không gán xung ở cuối bước đáp rồi lại chạy thêm toàn bộ bước vật lý, vì như thế nhân vật được mô phỏng thừa thời gian.

Các ca độc lập có thể kiểm thử phần quyết định bằng các snapshot tiếp xúc cho trước; sau đó mới tích hợp với quỹ đạo thật:

| Ca | Dữ kiện | Kết quả kỳ vọng và lý do |
|---|---|---|
| Bấm trước đáp 2 bước | Cạnh tại 100, đáp cuối 102, không có mái | Nhảy đầu 103 vì hạn 104 chưa qua; chỉ dùng một lần. |
| Bấm quá sớm | Cạnh tại 100, đáp cuối 105 | Không nhảy ở 106 vì yêu cầu đã bị xóa từ đầu 105. |
| Giữ sau khi đáp | Cạnh tại 100, đáp cuối 102, giữ liên tục đến 120 | Chỉ nhảy tại 103; lần đáp sau không có cạnh mới để tạo yêu cầu. |
| Trần thấp | Cạnh tại 100, đang `low` trên sàn, `canStand = false` suốt 100–104, ra mái ở 105 | Không nhảy; buffer không cấp quyền xuyên mái và đã hết hạn khi đứng được. |
| Đúng biên cửa sổ | Cạnh tại 100, điều kiện nhảy lần đầu hợp lệ ở đầu 104 hoặc đầu 105 | Đầu 104 nhận nhảy, đầu 105 từ chối; test này ngăn lỗi lệch một bước. |

Nếu nhân vật thoát mái ngay ở đầu 104, yêu cầu vẫn có thể được dùng vì còn hạn và hình học đã hợp lệ. Nếu chỉ thoát ở cuối 104 thì phải chờ đầu 105 và bị từ chối theo quy ước đã chọn. Khi bổ sung buffer, thêm mốc hết hạn vào snapshot dùng để phát lại; không tuyên bố ví dụ gốc đã hỗ trợ buffer.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `vx`, tốc độ mục tiêu và `actualVx` có thể khác nhau khi nhân vật ép vào tường? Dữ liệu nào thích hợp để đo quãng đường đã đi?
2. Vì sao `grounded` và `stance` cần được lưu riêng thay vì gộp thành một trạng thái duy nhất?
3. Đọc nút ở vòng vẽ rồi giữ lại cạnh khác gì với thêm jump buffer trong motor?
4. Vì sao một tia kiểm tra từ đỉnh đầu không đủ bảo đảm an toàn khi đổi từ thấp sang đứng?
5. Khi chuyển sang Godot, lỗi gì xảy ra nếu nhân `velocity` với `delta` trước khi gọi `move_and_slide()`? Hợp đồng nào của Unity `CharacterController.Move` lại khác?
6. Vì sao cùng bước thời gian cố định chưa đủ bảo đảm phát lại giống hệt trên hai máy? Nội suy hình vẽ nên sửa dữ liệu nào?

<details>
<summary>Đáp án gợi ý câu hỏi 1–6</summary>

1. Tốc độ mục tiêu do ý định đặt ra, `vx` là vận tốc motor yêu cầu rồi được phản hồi sau va chạm, còn `actualVx` lấy từ độ dời thật của bước. Ở bước vừa chạm tường có thể đã đi một đoạn rồi mới bị chặn về `vx = 0`; khi ép sát tường ổn định cả độ dời lẫn vận tốc đều bằng 0 dù tốc độ mục tiêu vẫn khác 0. Đo quãng đường bằng chênh lệch tọa độ đã xác nhận, không bằng tích phân tốc độ mong muốn.
2. Tiếp xúc và hình dạng là hai chiều độc lập: một thân thấp có thể đang được đỡ hoặc vừa rơi khỏi mép. Tách chúng tránh đánh mất thông tin khi hết trượt dưới mái hoặc khi rơi với collider thấp.
3. Lưu cạnh giữa hai vòng bảo toàn sự kiện cho đúng một bước mô phỏng, tránh làm mất cú bấm nhanh. Jump buffer là luật chủ động cho một yêu cầu chưa hợp lệ chờ cơ hội trong vài bước; nó cần hạn sử dụng và quy tắc tiêu thụ riêng. Không tự coi hai cơ chế là một.
4. Một tia chỉ kiểm tra một đường, có thể bỏ sót góc mái chặn vai hoặc mép capsule. Phải truy vấn toàn thể tích đứng với cùng kích thước, lớp va chạm và vị trí chân sẽ dùng khi đổi tư thế.
5. `move_and_slide()` dùng thuộc tính vận tốc và tự tính bước di chuyển; nhân thêm `delta` làm sai đơn vị và giảm chuyển động thêm một hệ số thời gian. `CharacterController.Move` nhận độ dời, nên cần đổi vận tốc sang độ dời đúng một lần và tự tính trọng lực. Phải đọc hợp đồng từng API, không chuyển máy móc cách gọi giữa công cụ.
6. Bước cố định chỉ thống nhất lịch thời gian; thứ tự tiếp xúc, phép tính số thực, phiên bản bộ giải hoặc trạng thái bị thiếu vẫn có thể làm kết quả lệch. Nội suy chỉ tạo vị trí trình diễn từ snapshot; không ghi tọa độ nội suy ngược vào trạng thái vật lý.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ quy ước trục, đơn vị và bước mô phỏng; xác nhận vận tốc đổi sang độ dời đúng một lần theo API sử dụng.
- [ ] Phát lại cùng chuỗi Intent theo tick ở ít nhất hai lịch vẽ; vị trí và timer mô phỏng cuối không phụ thuộc số frame vẽ.
- [ ] Đo riêng thời gian đạt tốc độ đi/chạy và quãng hãm trên sàn không vật cản; kiểm tra giới hạn tốc độ không bị vượt.
- [ ] Giữ nhảy qua một lần đáp không tạo nhảy mới; bấm rồi thả giữa hai bước vật lý vẫn chuyển đúng một cạnh tới motor.
- [ ] Bấm nhảy và trượt cùng bước khi cả hai hợp lệ chỉ nhận nhảy; trượt trên không bị từ chối.
- [ ] Chạm đầu vào trần hủy vận tốc hướng lên nhưng không bật `grounded`; tường không cấp quyền nhảy.
- [ ] Đổi collider đứng/thấp trên sàn phẳng giữ nguyên tọa độ chân và không tạo chồng lấn.
- [ ] Trượt hết hạn dưới mái chuyển `low`, không xuyên trần; di chuyển thấp có thể thoát về cả hai đầu mái.
- [ ] Đứng dậy chỉ khi toàn bộ collider đứng hết chồng lấn; thử cả vị trí còn đè mép mái một phần.
- [ ] Đâm tường khi trượt dừng vận tốc ngang và kết thúc trượt mà không xuyên vật hoặc tích lũy đà ẩn.
- [ ] Chạy đủ chín kiểm thử gốc và kiểm thử đi lùi của Bài 3; đầu vào không hợp lệ không tăng tick hoặc đổi snapshot.
- [ ] Nếu thêm jump buffer, kiểm tra dùng một lần, hết hạn đúng biên và bị mái chặn; lưu đầy đủ timer cùng trạng thái ảnh hưởng lần phát lại.

## Kết luận

Bộ điều khiển đi, chạy, nhảy và trượt là một tập luật có trạng thái, không phải bốn đoạn mã cộng tọa độ. Hãy giữ ba ranh giới: **đầu vào mô tả ý định, motor quyết định chuyển động hợp lệ, bộ giải va chạm quyết định vị trí được phép**. Sau đó hoạt ảnh và âm thanh kể lại điều đã thực sự xảy ra.

Nếu chỉ nhớ một tình huống để kiểm tra chất lượng thiết kế, hãy thử trượt vào đường hầm rồi chờ hết thời gian trượt. Một bộ điều khiển rõ ràng sẽ dừng hành động tạo đà, giữ vùng va chạm thấp, từ chối đứng hoặc nhảy khi bị chặn, và cho người chơi một cách tự thoát ra. Khi trường hợp này được diễn tả gọn và kiểm thử được, kiến trúc đã đủ vững để tiếp tục thêm bám dốc, đầu vào khoan dung và các cơ chế nâng cao.

## Tài liệu tham khảo

1. [Godot 4.5: Using CharacterBody2D/3D](https://docs.godotengine.org/en/4.5/tutorials/physics/using_character_body_2d.html)
   Tra cứu bộ điều khiển nhân vật bằng script, vòng cập nhật vật lý và khác biệt giữa `move_and_collide()` với `move_and_slide()`.
2. [Godot 4.5: CharacterBody2D](https://docs.godotengine.org/en/4.5/classes/class_characterbody2d.html)
   Tra cứu `velocity`, hướng lên, phân loại sàn/tường/trần, `is_on_floor()` và thuộc tính bám sàn để chuyển hợp đồng tiếp xúc sang công cụ.
3. [Unity 6.0: CharacterController.Move](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/CharacterController.Move.html)
   Tra cứu tham số độ dời, phản hồi `CollisionFlags` và trách nhiệm tự áp dụng trọng lực khi xây dựng đi, chạy và nhảy bằng CharacterController.
