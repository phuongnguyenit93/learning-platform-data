# Điều khiển nhân vật trên dốc, bậc thang và nền chuyển động

> **Trọng tâm:** kết hợp phân loại dốc, bước bậc và nền chuyển động thành các luật điều khiển có thể kiểm chứng trên một sân chơi đồ chơi. **Nguyên tắc cốt lõi:** chỉ chấp nhận chuyển động sau khi kiểm tra hỗ trợ và khoảng trống, đồng thời quy định một nơi duy nhất chịu trách nhiệm chở nhân vật và kế thừa vận tốc nền.

## Mục tiêu học tập

- Phân loại sàn và mặt quá dốc bằng pháp tuyến tiếp xúc, thay vì chỉ kiểm tra nhân vật có va chạm hay không.
- Chọn rõ tốc độ đo theo mặt dốc hay theo phương ngang; không để phép chiếu vô tình quyết định luật chơi.
- Thiết kế thao tác bước bậc có kiểm tra khoảng trống và chỉ chấp nhận toàn bộ phương án khi hợp lệ.
- Bám xuống một khoảng ngắn khi đi xuống dốc mà không hủy cú nhảy hoặc kéo nhân vật qua vực.
- Theo một nền tịnh tiến hoặc quay bằng điểm neo cục bộ; chuyển vận tốc khi rời nền đúng một lần.
- Ghi lại trạng thái hỗ trợ mặt đất để tìm nguyên nhân rung, bật nảy hoặc cộng chuyển động hai lần.

Một nhân vật đi tốt trên mặt phẳng chưa chắc đã đi tốt trong màn chơi. Ở chân dốc, nó có thể khựng lại; ở đỉnh dốc, nó có thể bật khỏi mặt đất; trước bậc cao bằng mắt cá chân, nó có thể bị chặn như gặp tường. Đứng trên một bục đồ chơi đang chạy, nó lại có thể trượt ra phía sau dù người chơi không bấm nút nào.

Các hiện tượng này không được giải quyết chỉ bằng cách tăng ma sát. Bộ điều khiển cần hiểu **bề mặt nào được phép đứng**, **khi nào được bước lên**, **khi nào cần bám xuống**, và **chuyển động nào thuộc nhân vật, chuyển động nào thuộc nền**. Bài học xây dựng cách suy nghĩ đó cho một nguyên mẫu trò chơi, dùng các phép tính và tình huống chuyển động mô phỏng vô hại.

## 1. Bối cảnh và phạm vi

Kiến thức đầu vào gồm vectơ, tích vô hướng, vận tốc, gia tốc, bước mô phỏng cố định và ý nghĩa của phép quét va chạm. Nếu chưa quen phép quét, hãy hiểu nó là câu hỏi: “Di chuyển **cả hình va chạm** theo đoạn này thì chạm vật gì đầu tiên?” Nó khác với chỉ kiểm tra xem điểm cuối có nằm trong vật cản hay không.

Bài ưu tiên **bộ điều khiển động học**: mã trò chơi đề xuất dịch chuyển, hệ va chạm giới hạn dịch chuyển, rồi bộ điều khiển cập nhật trạng thái. Với nhân vật vật lý động, nhiều quyết định vẫn cần thiết, nhưng phải thực hiện qua lực, ràng buộc và bộ giải của engine. Không vừa đặt vị trí trực tiếp vừa để một rigid body động tự giải cùng chuyển động đó.

> Nhân vật trong trò chơi không nhất thiết phải là một vật rắn mô phỏng hoàn toàn. “Đứng yên trên dốc khi thả nút” là một luật điều khiển có chủ ý, không phải bằng chứng rằng ma sát vật lý đã được mô phỏng chính xác.

## 2. Thống nhất hệ tọa độ, đơn vị và quyền sở hữu

Trong phần lý thuyết, dùng không gian 3D với trục hướng lên chuẩn hóa `u`, thường là `(0, 1, 0)`. Trọng lực hướng xuống. Độ dài dùng mét mô phỏng, thời gian dùng giây, góc phải ghi rõ độ hay radian. Phần mã thử nghiệm dùng cùng quy ước.

| Ký hiệu hoặc trạng thái | Ý nghĩa | Không được nhầm với |
|---|---|---|
| `p` | Vị trí tham chiếu của hình va chạm nhân vật | Vị trí chân của mô hình trang trí |
| `n` | Pháp tuyến đơn vị của tiếp xúc hỗ trợ | Pháp tuyến nội suy dùng để tô sáng |
| `vRelative` | Vận tốc nhân vật so với nền đang đỡ | Vận tốc toàn cục đã chứa chuyển động nền |
| `vSupport` | Vận tốc điểm của nền tại chỗ hỗ trợ | Chỉ vận tốc tâm của nền quay |
| `grounded` | Được một tiếp xúc sàn hợp lệ hỗ trợ ở bước hiện tại | Bất kỳ va chạm nào, kể cả tường |
| `supportId` | Định danh vật thể đang đỡ | Một cờ `true` không biết đang đứng trên đâu |
| `anchorLocal` | Điểm neo biểu diễn trong hệ tọa độ nền | Một vị trí thế giới đã cũ |
| `skin` | Khoảng đệm nhỏ cho hình va chạm | Chiều cao bậc hoặc khoảng bám xuống |

Trước khi viết thuật toán, trả lời ba câu hỏi về quyền sở hữu:

1. Engine đã tự chở nhân vật theo nền chưa?
2. Engine đã tự cộng vận tốc nền khi nhân vật rời nền chưa?
3. Hàm di chuyển nhận vận tốc hay nhận dịch chuyển?

Nếu engine đã làm một việc, mã bổ sung không được lặp lại việc đó. `v × dt` có đơn vị độ dài; `deltaPlatform` đã là độ dài thì không nhân `dt` thêm lần nữa.

### 2.1. Trạng thái hỗ trợ tối thiểu

Một bản ghi hỗ trợ nên chứa `bodyId`, `normal`, điểm tiếp xúc hoặc điểm neo, biến đổi nền trước và sau bước, cùng dấu thời gian bước mô phỏng. Khi không còn tiếp xúc hợp lệ, phải xóa hoặc vô hiệu hóa bản ghi, không chỉ đặt `grounded = false` rồi vẫn dùng vận tốc nền cũ.

Trong một bước, có thể tồn tại nhiều tiếp xúc: bàn chân chạm sàn, thân chạm tường, đầu chạm trần. Không lấy tiếp xúc cuối cùng làm sàn một cách ngẫu nhiên. Hãy lọc ứng viên theo hướng pháp tuyến, vị trí gần phần chân, khoảng cách hỗ trợ và quy tắc lớp va chạm; sau đó chọn ổn định. Khi hai mặt tương đương ở đường nối, ưu tiên nền đang hỗ trợ trước đó nếu nó vẫn hợp lệ có thể giảm việc đổi nền liên tục.

## 3. Mặt dốc: từ pháp tuyến đến hướng chạy

### 3.1. Phân loại mặt có thể đi

Với `u` và `n` đã chuẩn hóa, góc dốc `θ` thỏa:

```text
cos(θ) = dot(n, u)
walkable = dot(n, u) >= cos(maxSlopeAngle)
```

Một mặt phẳng ngang có `dot(n, u) = 1`; mặt đứng có giá trị xấp xỉ `0`. Nếu giới hạn dốc là `45°`, ngưỡng tương ứng xấp xỉ `0,7071`. Khi dùng hàm cos của ngôn ngữ thường nhận radian, cần đổi `45 × π / 180` trước khi tính.

Không cần gọi `acos` cho mỗi tiếp xúc chỉ để phân loại. So sánh tích vô hướng là đủ; chỉ tính góc khi cần hiển thị gỡ lỗi. Sai số nhỏ phải được quản lý nhất quán. Có thể dùng hai ngưỡng gần nhau cho việc bắt đầu đứng và tiếp tục đứng, nhưng không được biến vùng đệm thành quyền leo mọi mặt dốc.

| Ví dụ mặt phẳng | `n` gần đúng | Góc | Với giới hạn `45°` |
|---|---|---:|---|
| Sàn ngang | `(0; 1; 0)` | `0°` | Đi được |
| Dốc nhẹ | `(-0,5; 0,8660; 0)` | `30°` | Đi được |
| Dốc cao | `(-0,8660; 0,5; 0)` | `60°` | Không được leo bằng chế độ đi |
| Vách | `(-1; 0; 0)` | `90°` | Không phải sàn |

Quy tắc này chỉ phân loại độ nghiêng. Một tam giác đủ thoải nhưng nằm quá xa dưới chân vẫn không phải hỗ trợ hiện tại; một bề mặt trong lớp không được đứng cũng phải bị loại.

### 3.2. Chiếu hướng mong muốn lên mặt dốc

Gọi `d` là hướng người chơi muốn đi, đã loại thành phần theo `u`. Chiếu nó lên mặt phẳng tiếp xúc:

```text
q = d - n × dot(d, n)
```

Ở đây dấu `×` giữa `n` và một số là phép nhân vectơ với số, không phải tích có hướng. Khi `length(q)` đủ lớn, hướng tiếp tuyến là `t = q / length(q)`.

Vấn đề quan trọng tiếp theo là **độ lớn vận tốc**. Có ít nhất hai lựa chọn hợp lệ:

- **Giữ tốc độ theo bề mặt:** `vRelative = t × speed`. Đi một mét trên đường dốc mất cùng thời gian như đi một mét trên sàn.
- **Giữ tốc độ tiến theo phương ngang:** điều chỉnh độ lớn sao cho thành phần ngang mong muốn không đổi. Trên dốc 2D góc `θ`, tốc độ dọc dốc cần là `speedHorizontal / cos(θ)`. Cách này làm vận tốc toàn phần lớn hơn trên dốc, nên chỉ áp dụng trên các mặt đã được giới hạn độ nghiêng.

Nếu chỉ dùng `q × speed` mà không chuẩn hóa, tốc độ sẽ thay đổi theo góc giữa hướng vào và pháp tuyến. Điều đó có thể là lựa chọn thiết kế, nhưng không phải “tự nhiên luôn đúng”.

Ví dụ, dốc `30°`, tốc độ theo bề mặt `4 m/s`, hướng lên dốc trong mặt phẳng XY:

```text
vRelative ≈ (3,4641; 2; 0) m/s
length(vRelative) = 4 m/s
```

Nếu muốn thành phần ngang là `4 m/s`, vận tốc lên dốc sẽ gần `(4; 2,3094; 0) m/s`, độ lớn khoảng `4,6188 m/s`. Hãy thử cả hai trong nguyên mẫu rồi chọn theo trải nghiệm mong muốn, không trộn chúng giữa các nhánh mã.

### 3.3. Đứng yên và trượt trên mặt quá dốc

Tách hai chính sách:

1. Trên mặt đi được, không có đầu vào thì bộ điều khiển có giữ vị trí tương đối với nền không?
2. Trên mặt quá dốc, nhân vật bị chặn leo, tự trượt xuống, hay chuyển sang trạng thái khác?

Nếu chọn trượt, thành phần trọng lực song song mặt là:

```text
gParallel = g - n × dot(g, n)
```

Đây là gia tốc, không phải vận tốc. Cập nhật vận tốc trượt bằng `vSlide += gParallel × dt`, sau đó áp dụng giới hạn tốc độ hoặc lực cản nếu luật chơi cần. Không cộng trực tiếp gia tốc vào vị trí.

Việc loại thành phần xuyên vào mặt khỏi một vectơ chuyển động là thao tác tránh xuyên, chưa tự nó cấm leo dốc. Trên mặt dốc cao, phép chiếu hướng đi ngang có thể tạo ra thành phần hướng lên. Vì vậy nhánh “không đi được” phải có quy tắc riêng ngăn đầu vào tạo chuyển động leo, thay vì dùng cùng công thức di chuyển trên sàn.

## 4. Đi xuống dốc: bám mặt đất nhưng không hút xuống vực

### 4.1. Vì sao xuất hiện khoảng hở?

Khi nhân vật đang chạm dốc và tiến ngang, mặt đất mới có thể thấp hơn chân. Nếu chỉ giải chuyển động ngang rồi đợi trọng lực, nhân vật có thể liên tục đổi `grounded → airborne → grounded`. Kết quả là rung, animation đổi trạng thái nhanh và nút nhảy lúc nhận lúc không.

**Ground snap** là một phép thử bám xuống có giới hạn sau chuyển động chính. Nó không phải lệnh luôn đặt `y` bằng độ cao của mặt đất tìm thấy ở bất kỳ khoảng cách nào.

Chỉ cân nhắc snap khi:

- Nhân vật được hỗ trợ ở bước trước hoặc vừa có hỗ trợ hợp lệ trong giải chuyển động, theo thiết kế cụ thể.
- Chưa tiêu thụ yêu cầu nhảy hoặc lực tách nền ở bước này.
- Không đang chủ ý chuyển động lên tương đối với nền; không suy ra điều này chỉ từ vận tốc Y toàn cục của một thang nâng.
- Có mặt đi được trong khoảng `snapDistance`, với đường quét xuống không bị chặn sai lớp.
- Không có quy tắc đặc biệt cấm bám, chẳng hạn đang chủ động rơi xuyên nền một chiều.

Nếu tất cả hợp lệ, quét **hình va chạm** xuống một đoạn ngắn, dừng trước xuyên theo khoảng đệm, cập nhật hỗ trợ và loại vận tốc tương đối đang ép vào sàn. Không nhất thiết xóa mọi thành phần thẳng đứng, vì vận tốc tiếp tuyến trên dốc có thể có thành phần hướng lên hoặc xuống hợp lệ.

### 4.2. Chọn khoảng bám theo hình học và bước thời gian

Trên dốc thẳng góc `θ`, khi đi ngang quãng `Δx`, độ giảm cao là `Δx × tan(θ)`. Ví dụ `speedHorizontal = 3 m/s`, `dt = 1/60 s`, dốc xuống `30°` thì mặt đất hạ khoảng:

```text
Δx = 3 / 60 = 0,05 m
Δh ≈ 0,05 × tan(30°) ≈ 0,0289 m
```

Khoảng bám `0,04 m` có thể phù hợp với ví dụ lý tưởng này, nhưng không phải giá trị mặc định cho mọi trò chơi. Cần xét khoảng đệm, sai số va chạm, tốc độ tối đa, thay đổi độ dốc và thang đo nhân vật. Nếu cần một snap rất dài chỉ để hết rung, hãy kiểm tra thứ tự cập nhật và tiếp xúc trước khi tiếp tục tăng nó.

Cần phân biệt:

- **Xuống dốc liên tục:** thường nên giữ hỗ trợ.
- **Xuống một bậc nhỏ:** có thể cho snap nếu luật chơi muốn bước xuống êm.
- **Ra mép vực:** khoảng trống vượt ngưỡng thì chuyển sang rơi.
- **Nhảy khỏi dốc:** nhảy thắng snap ngay trong bước đã nhận lệnh.

Thời gian cho phép nhảy sau mép vực, thường gọi là coyote time, chỉ là sự dễ chịu của điều khiển. Nó không đồng nghĩa với việc nhân vật vẫn được nền chở hoặc được snap qua khoảng trống.

## 5. Bậc thang: thử một phương án di chuyển, không dịch chuyển xuyên

### 5.1. Vì sao chỉ “trượt theo tường” không đủ?

Mặt đứng của một bậc có pháp tuyến gần nằm ngang. Thuật toán trượt thông thường sẽ coi nó như tường và xóa chuyển động đi vào mặt đó. Dù mặt bậc ngay phía trên có thể đứng được, nhân vật vẫn không tự bước lên.

Tự động bước bậc là một **đặc quyền di chuyển có giới hạn**. Tham số `maxStepHeight` diễn tả giới hạn mong muốn, còn khả năng thực tế còn phụ thuộc hình va chạm, khoảng đệm, chiều sâu mặt bậc và thuật toán của engine. Tài liệu PhysX 5.3.1 cũng phân biệt auto-stepping và slope limit; với capsule, hình dạng bo tròn có thể ảnh hưởng độ cao vượt qua thực tế, nên không nên coi một tham số đơn lẻ là lời bảo đảm hình học tuyệt đối. [Tài liệu Character Controllers của NVIDIA](https://nvidia-omniverse.github.io/PhysX/physx/5.3.1/docs/CharacterControllers.html).

### 5.2. Phương án nâng, tiến, hạ

Khi chuyển động đi bộ bị chặn bởi một vật cản có thể là bậc, lưu trạng thái ban đầu rồi thử:

1. **Nâng:** quét hình nhân vật lên không quá độ cao cho phép. Nếu đầu chạm trần trước khi đủ khoảng trống, bác bỏ phương án.
2. **Tiến:** từ vị trí đã nâng, quét theo phần chuyển động mong muốn. Không dùng phép đặt thẳng tới điểm cuối.
3. **Hạ:** quét xuống để tìm mặt đỡ đi được. Xác nhận có mặt bậc thật, độ tăng cao thực tế không vượt giới hạn, và vị trí cuối không xuyên vật cản.
4. **So sánh:** phương án phải tạo thêm tiến triển hợp lệ so với cách trượt bình thường, không chỉ nhấc nhân vật tại chỗ.
5. **Chấp nhận nguyên khối:** chỉ khi tất cả kiểm tra đạt mới thay vị trí và trạng thái hỗ trợ. Nếu thất bại, giữ kết quả di chuyển thông thường đã có.

```text
                trần: nếu quét nâng chạm thì bác bỏ
                         ─────────
        ① nâng       ② tiến →
             ↑       ┌─────────── vị trí thử
 nhân vật  [ ]       ↓ ③ hạ xuống mặt bậc
           [ ]    ┌───────────────
────────────┴────┘     bậc
```

Phép thử nên dùng cùng bộ lọc va chạm và hình va chạm với chuyển động chính. Một tia từ chân có thể tìm thấy mặt bậc nhưng bỏ sót việc đầu hoặc thân đã xuyên trần. Độ rộng mặt bậc cũng cần đủ theo chính sách hỗ trợ: đứng được trên một mép rất mỏng có thể không phù hợp dù một mẫu raycast duy nhất báo có sàn.

### 5.3. Điều kiện cần kiểm tra trước khi chấp nhận

| Kiểm tra | Lý do |
|---|---|
| Nhân vật đang đi bộ có hỗ trợ | Tránh leo tường bằng auto-step khi đang nhảy hoặc rơi |
| Có tiến triển theo hướng mong muốn | Tránh nhấc lên, hạ xuống tại chỗ mỗi bước |
| Khoảng nâng và khoảng tiến thông thoáng | Tránh xuyên trần hoặc xuyên mặt đứng |
| Mặt hạ xuống đi được | Tránh bước lên một vách hoặc mái quá dốc |
| Độ tăng cao thực `0 < rise ≤ maxStepHeight` | Không dùng khoảng nâng tối đa làm kết quả bước thực |
| Khoảng hỗ trợ mặt bậc đủ | Tránh đứng trên khe hoặc mép không ổn định |
| Vị trí cuối hợp lệ, khoảng đệm nhất quán | Tránh đổi snap thành giải xuyên tùy tiện |

Một bậc cao `0,20 m` với giới hạn `0,25 m` vẫn phải bị bác bỏ nếu phía trên có trần thấp. Ngược lại, một mặt dốc không được phép leo không nên được chia thành nhiều “bậc cực nhỏ” để đi vòng qua slope limit. Phân loại vật cản và mặt đỡ phải nhất quán giữa hai thuật toán.

### 5.4. Có nên dùng dốc va chạm thay cầu thang?

Với cầu thang chỉ phục vụ di chuyển, có thể dùng một mặt dốc va chạm đơn giản và giữ hình bậc cho phần nhìn. Cách này giảm các mặt đứng nhỏ và chuyển tiếp liên tục. Đổi lại, chân có thể nổi hoặc xuyên hình bậc nếu không xử lý animation, và các vật thể vật lý khác sẽ tương tác với dốc thay vì từng bậc.

Nếu người chơi cần đứng trên từng bậc, thả vật xuống bậc hoặc dùng cạnh bậc làm cơ chế chơi, hình học bậc thật có giá trị. Đây là lựa chọn mô hình hóa màn chơi, không phải mẹo bắt buộc. Không để collider cầu thang và collider dốc chồng chéo mà không chủ ý, vì bộ điều khiển có thể nhận những pháp tuyến cạnh tranh nhau.

## 6. Nền chuyển động: đứng yên tương đối, di chuyển trong thế giới

### 6.1. Tịnh tiến và vận tốc tương đối

Nếu một bục đồ chơi chạy sang phải `1,5 m/s`, nhân vật đứng yên trên bục vẫn có vận tốc thế giới `1,5 m/s`. “Không có đầu vào” nên có nghĩa `vRelative = 0`, không nhất thiết `vWorld = 0`.

Ở thời điểm có hỗ trợ:

```text
vWorld = vRelative + vSupportAtContact
```

Đây là quan hệ phân rã vận tốc, không phải lời yêu cầu cộng lại trong mọi hàm. Chọn một trong hai đường thực hiện:

- Để engine xử lý hoàn toàn việc chở theo nền, rồi đưa vào vận tốc tương đối theo đúng hợp đồng API.
- Tự tính dịch chuyển nền và giải nó qua hệ va chạm, sau đó giải chuyển động tương đối của nhân vật.

Không đồng thời đổi parent của nhân vật sang nền, cộng `deltaPlatform`, rồi lại cộng vận tốc nền trong hàm di chuyển. Ba cách đó có thể tạo cùng một chuyển động ba lần.

### 6.2. Điểm neo cục bộ cho nền tịnh tiến và quay

Gọi `T0` là biến đổi của nền ở đầu bước, `T1` là biến đổi ở cuối bước, và `aLocal` là điểm neo của nhân vật trong không gian nền. Tính:

```text
aWorld0 = T0(aLocal)
aWorld1 = T1(aLocal)
deltaSupport = aWorld1 - aWorld0
```

Với nền chỉ tịnh tiến, mọi điểm có cùng `deltaSupport`. Với nền quay, một điểm xa tâm đi xa hơn điểm gần tâm. Chỉ lấy độ dời tâm của nền sẽ làm nhân vật trượt trên đĩa quay.

Công thức vận tốc tức thời của điểm trên vật rắn quay là:

```text
vSupportAtContact = vCenter + omega cross (contactPoint - center)
```

Trong công thức này, `cross` mới là tích có hướng. `omega` dùng radian trên giây. Nếu không có vận tốc góc tin cậy, hiệu hai vị trí điểm neo chia `dt` cho vận tốc **trung bình của bước**, không phải vận tốc tức thời chính xác. Hai giá trị chỉ gần nhau khi bước quay đủ nhỏ; phải ghi rõ lựa chọn này khi dùng để chuyển vận tốc lúc rời nền.

Sau khi nhân vật tự đi tương đối trên nền và vẫn còn được hỗ trợ, cập nhật lại `aLocal = inverse(T1)(pAnchorWorld)`. Nếu không cập nhật neo sau chuyển động chủ động, bước sau nền có thể kéo nhân vật về vị trí cục bộ cũ.

Điểm neo có thể là điểm tham chiếu hình va chạm hoặc vị trí bàn chân do bộ điều khiển quy định. Dùng nhất quán cùng một loại điểm trong phép biến đổi, không lúc dùng tâm capsule, lúc dùng điểm tiếp xúc tùy ý.

### 6.3. Giải chuyển động chở theo nền cũng phải tôn trọng va chạm

Nếu một bục đi ngang đẩy nhân vật về phía tường, không được áp dụng `p += deltaSupport` bất chấp tường. Hãy quét chuyển động chở theo nền, ghi nhận phần bị chặn và áp dụng chính sách rõ ràng: trượt, mất hỗ trợ, hoặc cơ chế xử lý kẹt phù hợp với nguyên mẫu.

Nền nâng lên dưới trần thấp là tình huống tương tự. Bộ điều khiển không thể đồng thời giữ nguyên tiếp xúc sàn, tránh trần và bảo toàn mọi dịch chuyển nền nếu hình học không còn đủ chỗ. Không che mâu thuẫn này bằng cách giảm `skin` xuống gần không. Hãy phát hiện không gian bị kẹt và chọn quy tắc trò chơi an toàn, dễ hiểu.

Ngoài ra, không nhất thiết phải xoay hướng nhìn của nhân vật cùng nền. Mang theo **vị trí** và mang theo **hướng quay** là hai quyết định khác nhau. Một trò chơi góc nhìn cố định có thể giữ hướng nhân vật theo thế giới dù vị trí được chở quanh tâm đĩa.

### 6.4. Khi nhảy hoặc bước ra khỏi nền

Ba chính sách phổ biến:

| Chính sách | Vận tốc nền được mang theo | Hiệu ứng chơi |
|---|---|---|
| Không kế thừa | Không cộng | Cú nhảy dễ đo theo thế giới nhưng có thể thấy bục chạy khỏi chân |
| Kế thừa đầy đủ | Cộng vận tốc điểm nền | Giữ quán tính rời nền; bục đi xuống có thể giảm tốc độ lên |
| Kế thừa có chọn lọc | Chỉ giữ một số thành phần | Có thể giữ độ cao nhảy ổn định nhưng vẫn theo chuyển động ngang |

Phải định nghĩa cú nhảy trước khi viết phép cộng. Nếu thiết kế `jumpSpeed` là tốc độ lên tương đối với nền, một chính sách kế thừa đầy đủ có thể là:

```text
vLaunchWorld = vRelativeLaunch + vSupportAtLeave
vRelativeLaunch có thành phần theo u bằng jumpSpeed
```

Khi chuyển sang bay, xóa liên kết hỗ trợ và không cộng `vSupportAtLeave` ở mỗi bước sau đó. Nếu trước đó đã lưu một `vWorld` chứa vận tốc nền, không cộng nó thêm lần nữa. Nút nhảy được giữ nhiều bước cũng không được trở thành nhiều lần nhận vận tốc nền.

Nền bị teleport, biến mất hoặc đổi định danh cần nhánh riêng. Không lấy độ dời dịch chuyển tức thời chia `dt` rồi biến thành vận tốc phóng nhân vật. Với nguyên mẫu, có thể đặt ngưỡng dịch chuyển không liên tục và xóa hỗ trợ; đây là chính sách teleport, không phải giới hạn tốc độ vật lý chung.

## 7. Thứ tự một bước mô phỏng

Một thứ tự khả dụng cho bộ điều khiển **tự quản lý nền** là:

```mermaid
flowchart TD
    A[Lấy trạng thái và đầu vào của bước] --> B[Cập nhật biến đổi nền và dữ liệu truy vấn]
    B --> C[Kiểm tra hỗ trợ cũ còn hợp lệ]
    C --> D[Tính và giải chuyển động chở theo nền]
    D --> E[Tiêu thụ nhảy hoặc tính chuyển động tương đối]
    E --> F[Giải va chạm và thử bước bậc nếu được phép]
    F --> G[Thử bám xuống nếu không tách nền]
    G --> H[Chọn hỗ trợ mới, cập nhật neo và vận tốc]
    H --> I[Xuất trạng thái cho animation và hiển thị]
```

Thứ tự chính xác còn phụ thuộc vòng đời physics của engine. Điều cốt yếu là tất cả phép tính phải biết đang dùng biến đổi nền của **cùng một bước**. Nếu hình hiển thị nền đã ở bước mới nhưng collider còn ở bước cũ, việc tính neo có thể đúng về đại số mà vẫn gây rung.

Các nguyên tắc vận hành:

- Chạy controller trong nhịp mô phỏng đã quy định; tách nội suy hiển thị khỏi vị trí vật lý.
- Thu nhận đầu vào theo sự kiện và tiêu thụ tại bước mô phỏng, nhất là nút nhảy.
- Không giả định một bước chỉ có một mặt tiếp xúc. Giới hạn số lần giải trượt nhưng xử lý rõ khi chạm giới hạn.
- Dùng thông tin trước bước cho dự đoán; dùng thông tin sau giải chuyển động cho `grounded` hiện tại.
- Khi chuyển nền, thay `supportId` và điểm neo đồng bộ, không giữ neo của nền cũ với biến đổi nền mới.

Với trò chơi nhiều người, đây cũng là trạng thái cần cân nhắc khi dự đoán và sửa sai: định danh nền, pha chuyển động nền, thời điểm gắn hoặc rời nền, và quyết định bước bậc. Chỉ đồng bộ một cờ `grounded` không đủ tái tạo chuyển động tương đối. Bài này chưa triển khai dự đoán mạng; trước hết hãy làm nguyên mẫu một người chơi có thể lặp lại ổn định.

## 8. Ví dụ hoàn chỉnh: phòng thử nghiệm chính sách trước khi nối engine

Mã dưới đây là chương trình JavaScript tự chứa, chạy bằng Node.js, không cần thư viện ngoài. Nó kiểm tra đại số mặt dốc, quyết định chấp nhận bước bậc, snap, điểm neo và việc kế thừa vận tốc nền. Tất cả dữ liệu là hình học đồ chơi mô phỏng.

**Kịch bản đầu-cuối:** nhân vật thử dốc `30°` với tốc độ bề mặt `4 m/s` và giới hạn `45°`; thử bậc `0,20 m` dưới giới hạn `0,25 m`; rồi đứng trên bục chạy `0,15 m` trong `0,1 s` trước khi nhảy. Khoảng snap là `0,04 m`, điểm đỡ mẫu cách `0,03 m`. Sản phẩm đầu ra là một chương trình có 12 bài thử tự xác nhận các kết quả số và các nhánh bị bác bỏ, không phải một cảnh đồ họa đã có hệ va chạm.

**Giới hạn quan trọng:** đây là phòng thử nghiệm chính sách, không phải bộ máy va chạm. Các cờ `upClear`, `forwardClear`, `finalClear` và mặt đỡ là dữ kiện giả lập do bài thử cung cấp. Trong trò chơi, chúng phải đến từ các phép quét hình va chạm và truy vấn thực, không phải gán `true`. Phần chở theo nền chỉ tính độ dời và minh họa trên không gian trống; nó chưa giải tường, trần, nền một chiều hay hình học đang xuyên.

Lưu khối mã thành `slope-support-lab.cjs`, rồi chạy `node slope-support-lab.cjs`:

```javascript
'use strict';
const assert = require('node:assert/strict');

const EPS = 1e-9;
const UP = { x: 0, y: 1, z: 0 };
const vec = (x = 0, y = 0, z = 0) => ({ x, y, z });
const add = (a, b) => vec(a.x + b.x, a.y + b.y, a.z + b.z);
const sub = (a, b) => vec(a.x - b.x, a.y - b.y, a.z - b.z);
const mul = (a, k) => vec(a.x * k, a.y * k, a.z * k);
const dot = (a, b) => a.x * b.x + a.y * b.y + a.z * b.z;
const length = a => Math.hypot(a.x, a.y, a.z);
const radians = degrees => degrees * Math.PI / 180;

function unit(a) {
  const size = length(a);
  if (size < EPS) throw new Error('Khong chuan hoa vector zero');
  return mul(a, 1 / size);
}

function projectPlane(a, normal) {
  const n = unit(normal);
  return sub(a, mul(n, dot(a, n)));
}

function walkable(normal, maxDegrees) {
  return dot(unit(normal), UP) >= Math.cos(radians(maxDegrees)) - EPS;
}

function surfaceVelocity(input, normal, speed, maxDegrees) {
  if (!walkable(normal, maxDegrees)) return vec();
  const horizontal = projectPlane(input, UP);
  const inputSize = length(horizontal);
  if (inputSize < EPS) return vec();
  const tangent = projectPlane(unit(horizontal), normal);
  if (length(tangent) < EPS) return vec();
  // Chinh sach: toc do theo be mat, giu do lon analog toi da 1.
  return mul(unit(tangent), speed * Math.min(1, inputSize));
}

function canSnap(state, hit, maxDistance, maxDegrees) {
  return Boolean(
    state.wasGrounded && !state.jumpConsumed && !state.dropThrough &&
    state.relativeUpSpeed <= EPS && hit && hit.pathClear &&
    hit.distance >= 0 && hit.distance <= maxDistance + EPS &&
    walkable(hit.normal, maxDegrees)
  );
}

function acceptStep(start, candidate, config) {
  // start khong bi thay doi neu bat ky dieu kien nao that bai.
  if (!start.grounded || start.jumpConsumed) return null;
  if (!candidate.upClear || !candidate.forwardClear) return null;
  if (!candidate.finalClear || !candidate.treadEnough) return null;
  if (!walkable(candidate.normal, config.maxDegrees)) return null;
  const rise = dot(sub(candidate.position, start.position), UP);
  if (rise <= EPS || rise > config.maxHeight + EPS) return null;
  if (candidate.forwardProgress <= candidate.baselineProgress + EPS) {
    return null;
  }
  return { ...candidate.position }; // Chi commit tai noi goi.
}

// Bien doi cung trong mat phang XY; z duoc giu nguyen.
function toWorld(local, pose) {
  const c = Math.cos(pose.angle);
  const s = Math.sin(pose.angle);
  return vec(
    pose.x + c * local.x - s * local.y,
    pose.y + s * local.x + c * local.y,
    local.z
  );
}

function toLocal(world, pose) {
  const dx = world.x - pose.x;
  const dy = world.y - pose.y;
  const c = Math.cos(pose.angle);
  const s = Math.sin(pose.angle);
  return vec(c * dx + s * dy, -s * dx + c * dy, world.z);
}

function supportMotion(localAnchor, previous, current, dt) {
  if (!(dt > 0)) throw new Error('dt phai duong');
  const delta = sub(toWorld(localAnchor, current),
                    toWorld(localAnchor, previous));
  return { delta, averageVelocity: mul(delta, 1 / dt) };
}

class Rider {
  constructor(position) {
    this.position = { ...position };
    this.velocity = vec();
    this.supportId = null;
    this.localAnchor = null;
    this.supportVelocity = vec();
  }

  attach(id, pose) {
    this.supportId = id;
    this.localAnchor = toLocal(this.position, pose);
    this.supportVelocity = vec();
  }

  carry(id, previous, current, dt) {
    if (id !== this.supportId) throw new Error('Sai supportId');
    const motion = supportMotion(this.localAnchor, previous, current, dt);
    // Chi dung trong lab khong co vat can. Game can sweep tai day.
    this.position = add(this.position, motion.delta);
    this.supportVelocity = motion.averageVelocity;
    return motion.delta;
  }

  walkOnSupport(relativeDelta, current) {
    if (this.supportId === null) throw new Error('Khong co nen');
    // Trong game, relativeDelta phai la do doi DA duoc giai va cham.
    this.position = add(this.position, relativeDelta);
    this.localAnchor = toLocal(this.position, current);
  }

  jump(relativeHorizontalVelocity, jumpSpeed, inherit = true) {
    if (this.supportId === null) return false;
    const launch = add(projectPlane(relativeHorizontalVelocity, UP),
                       mul(UP, jumpSpeed));
    this.velocity = add(launch, inherit ? this.supportVelocity : vec());
    this.supportId = null;
    this.localAnchor = null;
    this.supportVelocity = vec();
    return true;
  }
}

let tests = 0;
function test(name, body) {
  body();
  tests += 1;
  console.log(`PASS ${tests}: ${name}`);
}
function near(actual, expected, epsilon = 1e-7) {
  assert.ok(Math.abs(actual - expected) <= epsilon,
            `${actual} != ${expected}`);
}
function vectorNear(actual, expected) {
  near(actual.x, expected.x);
  near(actual.y, expected.y);
  near(actual.z, expected.z);
}

const slope30 = vec(-0.5, Math.sqrt(3) / 2, 0);
const slope60 = vec(-Math.sqrt(3) / 2, 0.5, 0);
const grounded = {
  wasGrounded: true, jumpConsumed: false,
  dropThrough: false, relativeUpSpeed: 0
};
const floorHit = { pathClear: true, distance: 0.03, normal: slope30 };
const start = { position: vec(), grounded: true, jumpConsumed: false };
const candidate = {
  position: vec(0.4, 0.2, 0), normal: UP,
  upClear: true, forwardClear: true, finalClear: true, treadEnough: true,
  forwardProgress: 0.4, baselineProgress: 0.05
};
const config = { maxHeight: 0.25, maxDegrees: 45 };

test('phan loai san, doc va vach', () => {
  assert.equal(walkable(UP, 45), true);
  assert.equal(walkable(slope30, 45), true);
  assert.equal(walkable(slope60, 45), false);
  assert.equal(walkable(vec(1, 0, 0), 45), false);
});

test('toc do be mat bang 4 va khong xuyen mat doc', () => {
  const velocity = surfaceVelocity(vec(1, 0, 0), slope30, 4, 45);
  near(length(velocity), 4);
  near(dot(velocity, slope30), 0);
  near(velocity.x, 2 * Math.sqrt(3));
  near(velocity.y, 2);
  vectorNear(surfaceVelocity(vec(), slope30, 4, 45), vec());
});

test('khong dung nhanh di bo de leo doc 60 do', () => {
  vectorNear(surfaceVelocity(vec(1, 0, 0), slope60, 4, 45), vec());
});

test('bam xuong ngan, khong bam qua vuc', () => {
  assert.equal(canSnap(grounded, floorHit, 0.04, 45), true);
  assert.equal(canSnap(grounded, { ...floorHit, distance: 0.8 },
                       0.04, 45), false);
});

test('nhay va roi xuyen nen deu chan snap', () => {
  assert.equal(canSnap({ ...grounded, jumpConsumed: true },
                       floorHit, 0.04, 45), false);
  assert.equal(canSnap({ ...grounded, dropThrough: true },
                       floorHit, 0.04, 45), false);
});

test('bac 0.2 m duoc chap nhan khi moi duong thu deu rong', () => {
  vectorNear(acceptStep(start, candidate, config), vec(0.4, 0.2, 0));
  vectorNear(start.position, vec());
});

test('bac qua cao hoac thieu khoang dau bi bac bo', () => {
  assert.equal(acceptStep(start, { ...candidate, position: vec(0.4, 0.3, 0) },
                          config), null);
  assert.equal(acceptStep(start, { ...candidate, upClear: false }, config), null);
  vectorNear(start.position, vec());
});

test('khong co tien trien thi khong nhac nhan vat tai cho', () => {
  assert.equal(acceptStep(start, { ...candidate, forwardProgress: 0.05 },
                          config), null);
});

test('nen tinh tien cho nhan vat dung yen tuong doi', () => {
  const p0 = { x: 0, y: 0, angle: 0 };
  const p1 = { x: 0.15, y: 0, angle: 0 };
  const rider = new Rider(vec(1, 0, 0));
  rider.attach('toy-platform', p0);
  rider.carry('toy-platform', p0, p1, 0.1);
  vectorNear(rider.position, vec(1.15, 0, 0));
  vectorNear(rider.supportVelocity, vec(1.5, 0, 0));
  vectorNear(toLocal(rider.position, p1), vec(1, 0, 0));
});

test('nen quay mang diem neo, khong chi mang tam', () => {
  const p0 = { x: 0, y: 0, angle: 0 };
  const p1 = { x: 0, y: 0, angle: Math.PI / 2 };
  const motion = supportMotion(vec(2, 0, 0), p0, p1, 1);
  vectorNear(motion.delta, vec(-2, 2, 0));
  // Day la van toc trung binh cua goc quay lon, khong phai tiep tuyen cuoi.
  vectorNear(motion.averageVelocity, vec(-2, 2, 0));
});

test('di tuong doi cap nhat neo cho buoc nen tiep theo', () => {
  const p0 = { x: 0, y: 0, angle: 0 };
  const p1 = { x: 0.15, y: 0, angle: 0 };
  const p2 = { x: 0.3, y: 0, angle: 0 };
  const rider = new Rider(vec(1, 0, 0));
  rider.attach('toy-platform', p0);
  rider.carry('toy-platform', p0, p1, 0.1);
  rider.walkOnSupport(vec(0.2, 0, 0), p1);
  rider.carry('toy-platform', p1, p2, 0.1);
  vectorNear(rider.position, vec(1.5, 0, 0));
  vectorNear(rider.localAnchor, vec(1.2, 0, 0));
});

test('nhay ke thua van toc nen dung mot lan', () => {
  const p0 = { x: 0, y: 0, angle: 0 };
  const p1 = { x: 0.15, y: 0, angle: 0 };
  const rider = new Rider(vec(1, 0, 0));
  rider.attach('toy-platform', p0);
  rider.carry('toy-platform', p0, p1, 0.1);
  assert.equal(rider.jump(vec(2, 0, 0), 5, true), true);
  vectorNear(rider.velocity, vec(3.5, 5, 0));
  assert.equal(rider.jump(vec(2, 0, 0), 5, true), false);
  vectorNear(rider.velocity, vec(3.5, 5, 0));
  assert.equal(rider.supportId, null);
});

console.log(`Hoan tat ${tests} bai thu chinh sach.`);
```

Kết quả đúng gồm 12 dòng bắt đầu bằng `PASS`, rồi `Hoan tat 12 bai thu chinh sach.`. Nếu một điều kiện sai, `assert` dừng chương trình và chỉ ra bài thử đang thất bại.

### 8.1. Đọc kết quả cho đúng

Bài thử dốc không chỉ xem nhân vật có đi lên. Nó đo hai bất biến: độ lớn vận tốc bằng tốc độ bề mặt đã chọn, và tích vô hướng giữa vận tốc với pháp tuyến xấp xỉ không. Bài thử bậc kiểm tra cả chấp nhận lẫn bác bỏ, đồng thời xác nhận dữ liệu ban đầu không bị thay đổi trong quá trình thử.

Bài thử nền quay dùng góc `90°` để kết quả dễ tính bằng tay: điểm `(2; 0; 0)` thành `(0; 2; 0)`. Đây là phép thử biến đổi, **không phải** đề nghị quay nền một góc lớn trong một bước mô phỏng thực. Chia độ dời cho một giây cho vận tốc trung bình `(-2; 2; 0)`, khác hướng tiếp tuyến tức thời ở cuối vòng quay.

Lớp `Rider` nhận vận tốc hỗ trợ từ lần `carry` gần nhất. Hợp đồng của lab là phải gọi `carry` đúng bước trước khi cho nhảy. Khi nối engine, phải bảo đảm luôn có vận tốc điểm nền hiện tại, kể cả nhân vật vừa gắn lên nền rồi nhảy ngay; không lấy giá trị `0` do khởi tạo làm dữ kiện vật lý.

### 8.2. Từ dữ kiện giả lập đến nguyên mẫu thật

Thay từng điểm nối bằng dữ liệu engine:

| Trong lab | Khi nối engine |
|---|---|
| `normal` được gán trước | Pháp tuyến va chạm của collider thực |
| `upClear` | Kết quả quét hình lên, có xét khoảng đệm |
| `forwardClear` | Kết quả quét ở vị trí nâng thử |
| `candidate.position` | Vị trí hạ xuống từ quét tìm hỗ trợ |
| `treadEnough` | Quy tắc bề rộng hoặc vùng đỡ theo hình nhân vật |
| `this.position += delta` trong `carry` | Giải chuyển động chở theo nền qua va chạm |
| `supportId` là chuỗi | Định danh vật thể ổn định trong scene |

Không thay tất cả cùng lúc rồi đoán lỗi. Đầu tiên nối mặt dốc tĩnh; tiếp theo nối bước bậc; cuối cùng mới nối nền và thứ tự cập nhật. Giữ các bài thử chính sách để biết một thay đổi tích hợp có làm mất luật đã chọn hay không.

### 8.3. Vì sao thiết kế phòng thử nghiệm như vậy?

1. **Kiểm tra bất biến thay vì chỉ nhìn vị trí cuối:** đo cả độ lớn vận tốc và tích vô hướng với pháp tuyến giúp phân biệt lỗi chuẩn hóa với lỗi phân loại mặt dốc. Một nhân vật vẫn đi lên được nhưng chậm sai luật sẽ không vượt qua bài thử tốc độ.
2. **Thử bậc như giao dịch:** `acceptStep` chỉ trả vị trí ứng viên hoặc `null`, không sửa `start`. Vì thế nhánh thiếu khoảng đầu hoặc bậc quá cao không để lại vị trí nâng thử trong trạng thái chính.
3. **Tách chuyển động nền khỏi chuyển động tương đối:** neo cục bộ giữ đúng vị trí trên nền quay; `walkOnSupport` cập nhật neo sau khi đi bộ; `jump` xóa hỗ trợ sau một lần kế thừa. Thiết kế này làm từng nguồn độ dời có thể quan sát và kiểm thử riêng.
4. **Tách truy vấn hình học khỏi quyết định:** các cờ giả lập cho phép cô lập từng quy tắc mà không cần dựng scene, nhưng không chứng minh rằng phép quét của engine đúng. Khi tích hợp phải giữ cả bài thử chính sách lẫn các ca va chạm thật.

**Nhánh biên được bao phủ:** bậc `0,20 m` thường được nhận, nhưng chỉ đổi `upClear` thành `false` là phải trả `null` và giữ nguyên `start.position`. Tương tự, snap qua khoảng trống `0,8 m` bị bác bỏ dù pháp tuyến mặt dưới vẫn đi được; giữ nút nhảy không được cộng lại vận tốc nền ở lần gọi sau. Đây là các kết quả từ cùng bộ quy tắc, không phải ngoại lệ được sửa bằng teleport.

## 9. Liên hệ một engine cụ thể mà không trộn hợp đồng API

Trong Godot 4.2, `CharacterBody3D` có các thuộc tính `floor_max_angle`, `floor_snap_length`, `floor_constant_speed` và `floor_stop_on_slope` cho hành vi sàn. Nó cũng có `platform_floor_layers` và `platform_on_leave` cho nền chuyển động. `move_and_slide()` sử dụng `velocity`; không đưa `velocity × delta` vào chính thuộc tính vận tốc. Tài liệu còn phân biệt vận tốc yêu cầu với vận tốc thực tế sau di chuyển. [Tham chiếu CharacterBody3D phiên bản 4.2](https://docs.godotengine.org/en/4.2/classes/class_characterbody3d.html).

Tên thuộc tính ở một engine giúp tìm tính năng tương đương, nhưng không phải sơ đồ sao chép máy móc. Trước khi bổ sung auto-step hoặc chở nền thủ công, kiểm tra tính năng sẵn có và vòng đời gọi hàm của phiên bản dự án đang dùng. Với Godot ở ví dụ trên, việc nhìn thấy nhóm thuộc tính sàn không đồng nghĩa bạn đã có một thuật toán bước cầu thang nâng, tiến, hạ như phần 5.

Một bản cấu hình nguyên mẫu cần ghi rõ:

```text
Kieu controller: dong hoc
Toc do di: do theo be mat
Doc toi da: do hay radian phai ro
Giu yen tren doc hop le: co
Tu dong buoc bac: chi khi grounded, co kiem tra dau
Snap: chi xuong ngan, tat khi nhay / roi xuyen
Theo nen: engine HOAC thu cong, khong ca hai
Roi nen: ke thua day du / chon loc / khong ke thua
Teleport nen: huy ho tro va xu ly rieng
```

Các dòng này là quyết định sản phẩm có thể kiểm thử. Không dùng chúng như danh sách tham số phải giữ giống nhau cho trò chơi platformer nhẹ nhàng và trò chơi trượt đồ chơi theo quán tính.

## Lỗi thường gặp và cách sửa

Gỡ lỗi bằng dữ liệu, không chỉ nhìn animation. Vẽ hình va chạm, pháp tuyến sàn, hướng lên, đường quét thử bậc, đường snap và điểm neo nền. Dùng màu riêng cho đường thử bị bác bỏ và chuyển động cuối đã chấp nhận. Tạm tắt hoặc làm trong suốt mô hình nhân vật nếu cần; bàn chân animation có thể che việc collider đang cách sàn.

Một dòng log theo bước có thể gồm:

```text
step=420 dt=0.016667 grounded=1 support=toy-platform
normal=(0,1,0) relativeVelocity=(0,0,0)
carryDelta=(0.025,0,0) snap=skip reason=already_supported
stepCandidate=reject reason=no_extra_progress
```

Không cần ghi mọi bước vô hạn. Giữ một bộ đệm ngắn quanh thời điểm đổi hỗ trợ, nhảy, thử bậc hoặc sai số vượt ngưỡng; xuất nó khi lỗi xảy ra.

| Triệu chứng / cách làm sai | Nguyên nhân và hệ quả | Phép quan sát hữu ích | Cách sửa cụ thể |
|---|---|---|---|
| Đứng trên bục vẫn trôi | Không theo nền, neo sai hoặc collider cập nhật trễ khiến nhân vật mất vị trí tương đối | So sánh vị trí cục bộ qua nhiều bước | Tính neo bằng nghịch đảo biến đổi nền, cập nhật lại sau khi đi bộ và dùng dữ liệu nền cùng bước |
| Bục chở nhanh gấp đôi | Engine và mã riêng cùng cộng chuyển động, làm tốc độ thực vượt luật | Log từng thành phần độ dời, kiểm tra parent | Chọn engine hoặc mã riêng làm chủ việc chở; bỏ nhánh cộng trùng và parent di chuyển ngoài ý muốn |
| Xuống dốc bật lăn tăn | Snap thiếu, trạng thái sàn chậm hoặc pháp tuyến đường nối đổi làm `grounded` chập chờn | Log `grounded`, khoảng bám và normal theo bước | Chọn hỗ trợ sau giải chuyển động, ổn định ứng viên ở đường nối và thử snap ngắn theo độ hạ hình học |
| Bấm nhảy nhưng dính sàn | Snap hoặc nhánh giữ sàn chạy sau nhảy không có cờ khóa, kéo nhân vật trở lại | Log thứ tự tiêu thụ nhảy và snap | Đánh dấu `jumpConsumed` ngay khi nhận nhảy và cho cờ đó chặn snap trong cùng bước |
| Bước được bậc dưới trần | Chỉ kiểm tra điểm chân hoặc điểm cuối nên bỏ sót thân xuyên trần | Vẽ toàn bộ quét nâng và hình thử | Quét cả hình qua nâng, tiến, hạ; thiếu khoảng đầu thì bác bỏ toàn bộ ứng viên |
| Leo được mặt quá dốc | Nhánh step hoặc chiếu tiếp tuyến vượt slope limit, biến tường dốc thành đường đi | Ghi nguồn chuyển trạng thái và pháp tuyến mặt hạ | Áp cùng kiểm tra `walkable` cho mặt hạ của step và chặn nhánh đầu vào tạo chuyển động leo trên mặt không hợp lệ |
| Nhảy khỏi nền quay sai hướng | Dùng vận tốc tâm thay vận tốc điểm, hoặc sai hệ tọa độ làm mất thành phần do quay | Vẽ `omega`, bán kính tới neo và vận tốc điểm | Dùng `vCenter + omega cross r` trong cùng hệ tọa độ; nếu dùng hiệu neo thì ghi rõ đó là vận tốc trung bình |
| Nhảy khỏi nền nhận tốc độ quá lớn | Cộng kế thừa nhiều lần hoặc lấy teleport chia `dt` gây phóng nhân vật ngoài ý muốn | Log sự kiện rời nền và id hỗ trợ trước/sau | Kế thừa đúng lúc chuyển sang bay rồi xóa hỗ trợ; nhận diện teleport và không suy vận tốc từ bước nhảy vị trí đó |

Đừng sửa lỗi bằng cách thay cùng lúc `skin`, độ cao bậc, snap và trọng lực. Tạo ca tái hiện tối thiểu, xác định bất biến bị vi phạm rồi đổi một nhóm có quan hệ trực tiếp.

## Bài thực hành

### Bài 1: Chọn đúng thước đo tốc độ

Một dốc `30°`, tốc độ yêu cầu `6 m/s`. Tính thành phần ngang và đứng nếu giữ tốc độ theo bề mặt. Sau đó tính tốc độ toàn phần cần thiết nếu muốn thành phần ngang luôn là `6 m/s`. Giải thích vì sao không thể đồng thời giữ cả hai con số bằng `6` khi đang đi lên dốc.

### Bài 2: Bậc đủ thấp nhưng không hợp lệ

Giới hạn bậc là `0,25 m`, mặt bậc cao `0,22 m`. Tuy nhiên, quét nâng chỉ đi được `0,12 m` trước khi đầu gặp trần. Nêu kết quả phải trả về; chỉ ra phần trạng thái nào được giữ nguyên khi phương án thử thất bại.

### Bài 3: Đi trên nền chạy

Nền tịnh tiến sang phải `1,5 m/s`. Nhân vật đi tương đối sang phải `2 m/s` rồi nhảy với tốc độ lên tương đối `5 m/s`. Bỏ qua vận tốc đứng của nền. Tính vận tốc phóng thế giới nếu kế thừa đầy đủ và nếu không kế thừa. Nêu một lỗi mã có thể làm thành phần ngang thành `5 m/s` thay vì giá trị đúng.

### Bài 4: Mở rộng lab có kiểm soát

Thêm ba bài thử độc lập ngay trước dòng tổng kết của lab: (a) chỉ thay `candidate.normal` thành `slope60`, `acceptStep` phải bác bỏ; (b) chỉ thay `grounded.relativeUpSpeed` thành `0,1 m/s`, `canSnap` phải bác bỏ; (c) nền từ `(0; 0)` lên `(0; 0,1)` trong `0,1 s`, không quay, nhân vật bắt đầu tại `(1; 0; 0)`, không có vận tốc ngang tương đối và nhảy với `5 m/s`, kế thừa đầy đủ. Ca (c) phải kiểm tra vị trí sau chở, vận tốc phóng và việc gọi nhảy lần hai không đổi vận tốc. Đầu ra là tổng 15 dòng `PASS` và không có `assert` thất bại. Không đổi mã để ép bài thử qua khi chưa xác định luật mong muốn.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** tốc độ bề mặt `6`: thành phần ngang `6 cos 30° ≈ 5,1962`, thành phần đứng `6 sin 30° = 3 m/s`. Nếu thành phần ngang `6`, tốc độ bề mặt `6 / cos 30° ≈ 6,9282 m/s`, thành phần đứng gần `3,4641 m/s`. Trên dốc có thành phần đứng khác không, độ lớn vectơ lớn hơn độ lớn thành phần ngang, nên không thể giữ đồng thời cả hai bằng `6`.
2. **Bài 2:** bác bỏ, tương ứng `acceptStep` trả `null`: thiếu khoảng đầu dù bậc thấp hơn giới hạn. Giữ kết quả di chuyển thông thường đã được chấp nhận, gồm vị trí, hỗ trợ và neo tương ứng; không giữ vị trí nâng thử `0,12 m`. Kiểm tra chiều cao bậc không thay thế được kiểm tra thể tích trống.
3. **Bài 3:** kế thừa đầy đủ: `(3,5; 5; 0) m/s`; không kế thừa: `(2; 5; 0) m/s`. Giá trị ngang `5` có thể xuất hiện nếu cộng vận tốc nền `1,5` hai lần, chẳng hạn `vWorld` đã chứa nền rồi nhánh rời nền lại cộng nó. Chỉ một nơi sở hữu thao tác kế thừa và chỉ chạy khi chuyển trạng thái.
4. **Bài 4:** ba ca dưới đây cô lập từng lý do. Nền đi lên `1 m/s` làm vị trí sau chở là `(1; 0,1; 0)` và vận tốc phóng đứng là `6 m/s`; lần nhảy thứ hai bị từ chối vì hỗ trợ đã bị xóa.

```javascript
test('mat ha qua doc khong duoc nhan nhu bac', () => {
  assert.equal(acceptStep(start, { ...candidate, normal: slope60 }, config), null);
  vectorNear(start.position, vec());
});

test('dang di len tuong doi thi khong snap', () => {
  assert.equal(canSnap({ ...grounded, relativeUpSpeed: 0.1 },
                       floorHit, 0.04, 45), false);
});

test('nhay tu nen di len ke thua dung mot lan', () => {
  const p0 = { x: 0, y: 0, angle: 0 };
  const p1 = { x: 0, y: 0.1, angle: 0 };
  const rider = new Rider(vec(1, 0, 0));
  rider.attach('toy-lift', p0);
  rider.carry('toy-lift', p0, p1, 0.1);
  vectorNear(rider.position, vec(1, 0.1, 0));
  assert.equal(rider.jump(vec(), 5, true), true);
  vectorNear(rider.velocity, vec(0, 6, 0));
  assert.equal(rider.jump(vec(), 5, true), false);
  vectorNear(rider.velocity, vec(0, 6, 0));
  assert.equal(rider.supportId, null);
});
```

Chèn các ca trước dòng `console.log` tổng kết để biến `tests` đếm đủ 15; khối mở rộng dùng các hàm và dữ kiện đã khai báo trong cùng lab, không phải một tệp chạy độc lập.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “có va chạm” chưa đủ kết luận nhân vật đang được sàn hỗ trợ?
2. Phép chiếu lên mặt dốc có tự bảo đảm tốc độ theo bề mặt không đổi không? Vì sao?
3. Trên thang nâng đang đi lên, vận tốc Y thế giới dương có luôn có nghĩa phải chặn snap theo chính sách của bài không?
4. Vì sao cần cập nhật neo cục bộ sau khi nhân vật tự đi trên nền đang chạy?
5. Với nền quay góc lớn trong một bước, vận tốc từ hiệu hai vị trí neo khác gì vận tốc điểm tức thời?
6. Lab báo tất cả `PASS` có chứng minh nguyên mẫu không thể xuyên tường khi nền chở nhân vật không? Cần xác minh thêm gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Va chạm có thể đến từ tường hoặc trần. Hỗ trợ phải qua lọc pháp tuyến đi được, khoảng cách/vị trí gần chân, lớp va chạm hợp lệ và thời điểm truy vấn; mặt thoải ở rất xa dưới chân cũng không phải sàn hiện tại.
2. Không. Độ dài của vectơ sau chiếu thường giảm theo góc; nếu chọn tốc độ bề mặt cố định thì phải chuẩn hóa tiếp tuyến không suy biến rồi nhân tốc độ và cường độ đầu vào đã giới hạn.
3. Không. Chính sách tự quản lý nền xét chuyển động lên tương đối hoặc yêu cầu tách nền; nhân vật đứng yên tương đối vẫn có thể đi lên trong thế giới do nền. Khi dùng API engine phải theo hợp đồng snap của API, không tự giả định nó giống mọi nhánh của lab.
4. Neo biểu diễn vị trí tương đối hiện tại. Nếu giữ neo cũ sau khi đi bộ, lần chở tiếp theo được tính cho điểm cũ, không còn biểu diễn đúng chỗ đứng; trên nền quay sai số đó làm trôi hoặc kéo lệch nhân vật.
5. Hiệu vị trí chia `dt` là vận tốc trung bình dọc dây cung của bước. Vận tốc tức thời nằm theo tiếp tuyến và tính bằng `vCenter + omega cross r`; góc quay lớn làm chúng khác đáng kể, nên không tráo tên hoặc dùng lẫn cho quy tắc rời nền.
6. Không. Lab dùng kết quả quét giả lập và `carry` chỉ cộng độ dời trong không gian trống. Phải xác minh phép quét hình thật, bộ lọc, khoảng đệm, tường/trần chặn chuyển động chở, thứ tự cập nhật và chính sách kẹt bằng scene tích hợp tối thiểu.

</details>

## Checklist nghiệm thu

- [ ] Chuẩn hóa `u` và pháp tuyến, kiểm tra mặt `0°`, `30°`, `60°` cùng vách với giới hạn `45°`.
- [ ] Ghi rõ tốc độ theo bề mặt hay phương ngang; đo cả độ lớn vận tốc và tích vô hướng với pháp tuyến.
- [ ] Phân biệt đơn vị vận tốc với độ dời và chỉ nhân `dt` đúng một lần tại biên API thích hợp.
- [ ] Thử snap xuống dốc, khoảng trống vượt ngưỡng, nhảy và rơi xuyên; ba ca sau không bị kéo trở lại sàn.
- [ ] Quét toàn hình qua nâng, tiến, hạ; bậc đủ thấp nhưng thiếu khoảng đầu vẫn bị bác bỏ mà không sửa trạng thái chính.
- [ ] Bác bỏ mặt hạ quá dốc, mặt bậc thiếu vùng đỡ và ứng viên không tiến xa hơn phương án thường.
- [ ] Chọn một chủ sở hữu chuyển động nền; khi đứng yên tương đối trên bục không bị cản, neo cục bộ không tự trôi.
- [ ] Kiểm tra nền quay bằng điểm neo ngoài tâm; phân biệt vận tốc trung bình của bước và vận tốc điểm tức thời.
- [ ] Kiểm tra nhảy kế thừa đúng một lần, xóa liên kết hỗ trợ và không suy vận tốc từ teleport nền.
- [ ] Chạy lab gốc được 12 `PASS`, chạy cùng ba ca mở rộng được 15 `PASS`; đánh giá va chạm thật riêng khi nối engine.

## 10. Tóm tắt thực hành

Một controller ổn định cần nhiều hơn cờ “đang chạm đất”. Nó cần phân loại mặt đỡ bằng hình học, tách vận tốc tương đối khỏi vận tốc nền, thử bước bậc như một phương án giao dịch và đặt điều kiện rõ ràng cho snap.

Bốn bất biến nên giữ khi phát triển nguyên mẫu:

1. **Đi trên dốc hợp lệ:** vận tốc tương đối tiếp tuyến với mặt và tuân theo thước đo tốc độ đã chọn.
2. **Bước bậc:** không có trạng thái thử nửa chừng lọt vào trạng thái chính, không vượt giới hạn hoặc xuyên khoảng đầu.
3. **Đứng trên nền:** khi không có đầu vào và không bị cản, vị trí cục bộ so với nền không tự trôi.
4. **Rời nền:** luật kế thừa được áp dụng đúng một lần, rồi trạng thái hỗ trợ được kết thúc.

Khi bốn điều này đúng trên các cảnh đồ chơi nhỏ, việc tinh chỉnh cảm giác điều khiển, animation, camera và hiệu năng sẽ có nền tảng rõ ràng hơn. Nếu chưa đúng, thêm hiệu ứng hình ảnh chỉ làm lỗi khó nhìn thấy hơn.

## Tài liệu tham khảo

- [NVIDIA PhysX 5.3.1 — Character Controllers](https://nvidia-omniverse.github.io/PhysX/physx/5.3.1/docs/CharacterControllers.html): tra các mục Auto Stepping, Climbing Mode, Walkable Parts và Time Stepping để đối chiếu giới hạn bậc, hình capsule, mặt quá dốc và thứ tự cập nhật.
- [Godot 4.2 — CharacterBody3D](https://docs.godotengine.org/en/4.2/classes/class_characterbody3d.html): tra hợp đồng `velocity`, `move_and_slide`, nhóm thuộc tính sàn và lựa chọn hành vi khi rời nền. Đây là tham chiếu đúng phiên bản dùng trong mục 9, không phải cam kết cho mọi phiên bản.
- [Unity 6.0 — Character Controller component reference](https://docs.unity.com/en-us/engine/6000.0/manual/physics-section/physics-overview/character-control-section/class-character-controller): đối chiếu ý nghĩa Slope Limit, Step Offset và Skin Width của một controller tích hợp; không sao chép giá trị điều chỉnh giữa các engine mà bỏ qua thang đo và hợp đồng riêng.
