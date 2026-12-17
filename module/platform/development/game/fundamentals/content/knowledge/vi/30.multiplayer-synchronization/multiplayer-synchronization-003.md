# Ngoại suy và giới hạn sai lệch khi thiếu cập nhật

> **Trọng tâm bài học:** Ngoại suy một xe ảo chỉ trong chân trời suy ra từ ngân sách sai lệch và các giả định về mẫu, vận tốc, gia tốc. **Nguyên tắc cốt lõi:** Khi mất điều kiện về thời gian hoặc tính liên tục, phải chuyển sang trạng thái giữ có nhãn không chứng nhận; làm mượt hình ảnh không được che phần sai lệch còn treo hay quyết định kết quả chơi.

## Mục tiêu học tập

1. Phân biệt thời điểm lấy mẫu, thời điểm dữ liệu tới và thời điểm muốn hiển thị.
2. Tính vị trí ngoại suy vận tốc không đổi và chỉ ra giả định làm nó sai.
3. Suy ra chân trời ngoại suy từ ngân sách sai lệch, thay vì chọn một số khung hình tùy ý.
4. Chuyển giữa nội suy, ngoại suy ngắn và giữ nguyên mà không giả vờ dữ liệu cũ vẫn đáng tin.
5. Xử lý bản sao lặp, mẫu cũ, giá trị không hợp lệ và ngắt liên tục chuyển động.
6. Phân biệt độ chính xác của vị trí ước lượng với độ chính xác sau khi làm mượt hiệu chỉnh.
7. Viết kiểm thử số có thể chạy lại và nêu đúng điều chưa được kiểm chứng.


## 1. Bài toán: xe chở cây ảo không nhận được trạng thái mới

Trong nguyên mẫu nhà kính nhiều người, mỗi người nhìn thấy những xe chở chậu cây chạy trên các lối đi **ảo**. Mô phỏng có thẩm quyền quyết định xe ở đâu, có được nhận chậu cây hay không và đã tới điểm giao chưa. Máy của người quan sát chỉ dựng hình một bản sao. Khi thiếu một bản cập nhật, bản sao có ba lựa chọn:

- **Giữ nguyên (hold):** không đoán thêm. Xe có thể trông khựng lại nhưng không tiếp tục trôi xa vì một vận tốc cũ.
- **Nội suy (interpolate):** nếu đã có hai trạng thái bao quanh thời điểm muốn hiển thị, dựng vị trí ở giữa hai trạng thái đó.
- **Ngoại suy (extrapolate):** nếu thời điểm muốn hiển thị vượt quá mẫu mới nhất, kéo dài một mô hình chuyển động trong một khoảng ngắn.

Ngoại suy không tạo ra thông tin mới. Xe được dự đoán đang chạy thẳng vẫn có thể đã giảm tốc, đổi hướng hoặc được đưa về điểm xuất phát trong mô phỏng. Câu hỏi quan trọng không phải “có thể nhân vận tốc với thời gian không?”, mà là: **được đoán xa bao lâu, dựa trên giả định nào, khi nào phải ngừng và xử lý thế nào khi dữ liệu thật quay lại?**

Bài này xây dựng một mô hình số một chiều cho xe ảo, có giới hạn sai lệch vị trí và trạng thái thiếu dữ liệu rõ ràng. Không có kết nối mạng thật, dữ liệu vị trí ngoài đời, bộ điều khiển thiết bị, công cụ xử lý lưu lượng hay tích hợp renderer. Đơn vị chiều dài là **đơn vị trò chơi**, không phải thông số của phương tiện thực tế.

### 1.1. Kiến thức cần có

Bạn cần biết biến số, hàm, mảng, đối tượng JavaScript; phép nội suy tuyến tính; quan hệ vị trí–vận tốc–gia tốc. Trong một chiều, độ lớn sai lệch vị trí là `Math.abs(xA - xB)`. Các công thức dùng giây và đơn vị trò chơi nhất quán. Người chưa học tích phân vẫn có thể dùng lập luận: sai vận tốc làm vị trí lệch tăng tuyến tính theo thời gian; gia tốc chưa biết làm phần sai lệch tăng theo bình phương thời gian.

## 2. Phân chia trách nhiệm trước khi dự đoán

Ta giữ ba loại trạng thái riêng biệt:

| Loại | Vai trò | Có được quyết định kết quả chơi không? |
| --- | --- | --- |
| Trạng thái có thẩm quyền | Vị trí, vật thể, luật giao chậu cây do mô phỏng quyết định | Có, theo thiết kế thẩm quyền của trò chơi |
| Vị trí ước lượng ở thời điểm hiển thị | Kết quả lấy mẫu, nội suy hoặc ngoại suy từ bản sao trạng thái | Không |
| Vị trí trình bày | Vị trí sau hiệu chỉnh hình ảnh để bớt giật | Không |

Trong mô hình này, việc xe trông như đã tới điểm giao không tự động cộng điểm hoặc chuyển quyền sở hữu chậu cây. Không ghi vị trí ngoại suy ngược vào mô phỏng có thẩm quyền. Không dùng bản sao trình bày để kết luận va chạm hay cho phép tương tác quan trọng.

Đây là **ngoại suy bản sao để trình bày**, không phải dự đoán điều khiển của người chơi cục bộ, rollback, đối soát input hay bù thời gian cho kết quả chơi. Một bài có thể cần nhiều kỹ thuật, nhưng chúng có đầu vào, quyền quyết định và tiêu chí đúng khác nhau.

```mermaid
flowchart TD
    A["Trạng thái xe ảo đã được xác nhận"] --> B["Kiểm tra ngữ cảnh và tính hợp lệ"]
    B --> C["Bộ đệm mẫu theo thời gian nguồn"]
    C --> D{"Có hai mẫu bao quanh T?"}
    D -->|Có, cùng đoạn liên tục, đủ điều kiện| E["Nội suy có giới hạn sai lệch"]
    D -->|Không, T sau mẫu cuối| F{"Tuổi mẫu còn trong chân trời?"}
    F -->|Có| G["Ngoại suy ngắn"]
    F -->|Không| H["Giữ tại chân trời; đánh dấu cũ"]
    D -->|Không đủ điều kiện| I["Giữ; không chứng nhận sai lệch"]
    E --> J["Hiệu chỉnh vị trí trình bày"]
    G --> J
    H --> J
    I --> J
    J --> K["Chỉ đầu ra số cho lớp hiển thị"]
```

Sơ đồ mô tả chính sách, không khẳng định đã dựng hình bằng một engine. Phần mã phía dưới chỉ tính số và xuất kết quả kiểm thử.

## 3. Ba thời điểm phải đặt tên khác nhau

### 3.1. Thời điểm nguồn không phải thời điểm nhận

Một mẫu được biểu diễn bằng:

```text
context : danh tính phiên/thực thể đang hoạt động
seq     : số thứ tự tăng trong context
epoch   : số đoạn chuyển động liên tục
 t      : thời điểm mô phỏng nguồn, tính bằng giây
 x      : vị trí mẫu trong không gian trò chơi
 v      : vận tốc mẫu, đơn vị trò chơi/giây
```

`epoch` ở đây là **mã đoạn liên tục chuyển động**, không phải mốc Unix của đồng hồ. Khi xe được đưa tức thời về vị trí khác, nguồn tăng `epoch`; không nối hai phía của bước nhảy bằng một đường nội suy.

Gọi:

- `s`: thời điểm nguồn ghi trong mẫu mới nhất.
- `r`: thời điểm bản cập nhật tới máy quan sát, được ghi trên đồng hồ cục bộ.
- `N`: ước lượng “bây giờ” trên cùng dòng thời gian với nguồn.
- `D`: độ trễ trình bày chủ động, tính bằng giây.
- `T = N - D`: thời điểm trên dòng thời gian nguồn mà ta muốn hiển thị.
- `h = T - s`: khoảng cần ngoại suy nếu `h > 0`.

Không tính `h = r - s` khi hai đại lượng thuộc hai đồng hồ khác nhau. Không thay `h` bằng tuổi kể từ lần nhận cuối. Mẫu tới muộn không được trở thành mẫu “mới sinh” chỉ vì nó vừa tới. Cũng không lấy một nửa thời gian khứ hồi rồi mặc định đó là ánh xạ thời gian chính xác.

Tài liệu Unity phân biệt các giá trị thời gian mạng và lưu ý rằng một số thành phần còn thêm bộ đệm riêng. Điểm cần rút ra là phải biết thời gian nào đang phục vụ trạng thái nào, không phải trừ cùng một độ trễ hai lần. [Unity: NetworkTime and ticks](https://docs.unity3d.com/Packages/com.unity.netcode.gameobjects@2.7/manual/advanced-topics/networktime-ticks.html).

### 3.2. Ví dụ tính đúng tuổi ngoại suy

Trong một lần kiểm thử độc lập:

```text
N = 8,42 s       D = 0,12 s       T = 8,30 s
s = 8,20 s       x(s) = 5,00      v(s) = 1,50
h = 8,30 - 8,20 = 0,10 s
x_ước_lượng = 5,00 + 1,50 × 0,10 = 5,15
```

Dữ liệu có thể vừa tới lúc “bây giờ nguồn” bằng `8,39 s`; con số nhận đó không thay đổi `s = 8,20 s`. Khoảng `N - s = 0,22 s` cũng không phải khoảng dự đoán vì hình ảnh chủ động chậm `0,12 s`.

Độ trễ `D` giúp có nhiều cơ hội nội suy, đổi lại hình ảnh chậm hơn dòng thời gian nguồn. Tăng `D` không chữa được mọi tình huống thiếu cập nhật và không biến trạng thái trình bày thành hiện tại có thẩm quyền. Ý tưởng lưu đệm rồi nội suy giữa các snapshot được trình bày trong bài viết gốc của Glenn Fiedler; mô hình ngân sách sai lệch dưới đây là phần suy luận riêng của bài học. [Glenn Fiedler: Snapshot Interpolation](https://gafferongames.com/post/snapshot_interpolation/).

### 3.3. Đồng hồ không đáng tin thì chưa có điều kiện dùng công thức

Mã mẫu coi `N`, `s` và `T` đã được đưa về cùng một dòng thời gian chính xác trong bộ kiểm thử. Nó **không** cài đặt đồng bộ đồng hồ. Khi adapter thời gian không còn đáng tin, mã trả `HOLD_CLOCK`, không lấy `Date.now()` thay vào rồi tiếp tục báo có giới hạn sai lệch.

Đồng hồ đơn điệu cục bộ phù hợp để đo `dt`, nhưng không vì thế mà bằng đồng hồ của một mô phỏng khác. Đặc tả High Resolution Time phân biệt đồng hồ đơn điệu với đồng hồ lịch và phạm vi có thể so sánh các mốc thời gian. Nguồn được tham khảo ở trạng thái Working Draft, không phải một bảo đảm về đồng bộ máy khách với nguồn trò chơi. [W3C: High Resolution Time](https://www.w3.org/TR/hr-time-3/).

Nếu một hệ thống khác có giới hạn sai số ánh xạ thời gian `et`, có thể phải dành thêm ngân sách vị trí. Ví dụ, nếu vận tốc thật được chặn bởi `Vmax` trên toàn khoảng liên quan, dịch thời điểm nhiều nhất `et` có thể đóng góp tối đa `Vmax × et` vào sai lệch vị trí. Đây là một điều kiện bổ sung cần chứng minh trong mô hình đó, không phải khả năng sẵn có của mã bên dưới. Khi chưa có giới hạn này, hãy bỏ chứng nhận sai lệch thay vì tự cho nó bằng không.

## 4. Ngoại suy vận tốc không đổi và nguồn gốc sai số

### 4.1. Phép tính đơn giản

Với mẫu `(s, x_s, v_s)`:

```text
x_hat(T) = x_s + v_s × h
h = T - s, với h >= 0
```

`x_hat` là vị trí ước lượng. Nó đúng khi vận tốc thật không đổi và mẫu chính xác. Nếu nguồn đang tăng tốc mà bản sao vẫn dùng vận tốc cũ, sai lệch tăng theo thời gian.

Ví dụ xe ảo ở `x = 2`, vận tốc `1`, gia tốc thật `2`, sau `0,20 s`:

```text
ước lượng vận tốc không đổi = 2 + 1 × 0,20 = 2,20
vị trí thật trong ca số này = 2 + 1 × 0,20 + 0,5 × 2 × 0,20² = 2,24
sai lệch thực tế = 0,04 đơn vị
```

Không tự thêm gia tốc từ hai mẫu rồi cho rằng bài toán đã được giải quyết. Hiệu vận tốc có thể chịu lượng tử hóa hoặc thay đổi chế độ chuyển động; mô hình nhiều đạo hàm hơn cần thêm giới hạn và dữ liệu đủ tốt. Bài này cố ý dùng mô hình đơn giản để nhìn rõ chỗ nào được bảo đảm.

### 4.2. Những giả định cần công bố

Xét **một đoạn chuyển động liên tục** của xe ảo. Trong đoạn đó, ta biết:

- Sai lệch vị trí của mẫu không vượt `ep`.
- Sai lệch vận tốc của mẫu không vượt `ev`.
- Độ lớn gia tốc thật không vượt `A` suốt khoảng đang xét.
- Thời gian và đơn vị đã thống nhất; chưa có sai lệch ánh xạ thời gian ngoài ngân sách.
- Chưa xảy ra reset, dịch chuyển tức thời hay thay đổi danh tính xe.

Giới hạn gia tốc là giả định của luật mô phỏng, không được suy ra chỉ từ việc vài mẫu vừa nhận có vẻ êm. Dừng tức thời hoặc dịch chuyển tức thời vi phạm mô hình gia tốc hữu hạn; phải xử lý như ngắt liên tục hoặc bỏ giới hạn sai lệch. Việc chưa nhận được thông báo ngắt liên tục cũng có nghĩa giới hạn chỉ còn **có điều kiện**: nó không bao phủ một bước nhảy chưa biết.

### 4.3. Giới hạn sai lệch theo tuổi mẫu

Với các giả định trên, bất đẳng thức tam giác cho:

```text
E(h) = ep + ev × h + 0,5 × A × h²
|x_hat(T) - x_thật(T)| <= E(h)
```

Ba phần tương ứng là:

1. Sai lệch vị trí ngay lúc lấy mẫu: `ep`.
2. Sai lệch vận tốc tích lũy trong `h` giây: `ev × h`.
3. Phần chuyển động không được mô hình vận tốc không đổi mô tả: tối đa `0,5 × A × h²`.

`E(h)` là **giới hạn trên có điều kiện**, không phải sai lệch đo được, không phải độ lệch chuẩn và không phải xác suất 95%. Kiểm thử có “vị trí thật” để đối chiếu; máy quan sát bình thường không biết vị trí thật tức thời chỉ nhờ nhận các mẫu cũ.

Đừng cộng các ca độc lập vào nhau. Nếu xe A có `A = 2` và xe B có `A = 5`, tính riêng theo hồ sơ của từng xe. Cũng không dùng sai lệch một chiều làm bảo đảm bán kính cho ba trục nếu chưa xác định chuẩn vector và cách chia ngân sách.

## 5. Từ ngân sách sai lệch tới chân trời ngoại suy

### 5.1. Không ngoại suy vô hạn

Gọi `B` là sai lệch vị trí tối đa chấp nhận cho **ước lượng**, và `Hmax` là giới hạn thời gian cứng. Ta tìm `Hbudget` sao cho:

```text
ep + ev × Hbudget + 0,5 × A × Hbudget² <= B
Hsafe = min(Hbudget, Hmax)
```

Với `A > 0` và `B > ep`, nghiệm dương có thể tính bằng dạng tránh phép trừ hai số gần nhau:

```text
Hbudget = 2 × (B - ep) / (ev + sqrt(ev² + 2 × A × (B - ep)))
```

Các nhánh đặc biệt không được bỏ qua:

| Điều kiện | Cách hiểu |
| --- | --- |
| `ep > B` | Ngay mẫu đầu cũng vượt ngân sách, không có thời gian nào được chứng nhận |
| `ep = B`, `A > 0` hoặc `ev > 0` | Chỉ đúng tại `h = 0`; không còn chỗ để dự đoán |
| `A = 0`, `ev > 0` | `Hbudget = (B - ep) / ev` nếu `ep <= B` |
| `A = 0`, `ev = 0`, `ep <= B` | Mô hình không làm giới hạn tăng; vẫn áp `Hmax` theo chính sách dữ liệu cũ |
| Có số âm, NaN, vô cực | Không phải cấu hình hợp lệ; từ chối sớm |

Dạng công thức ổn định hơn không miễn trừ giới hạn số dấu phẩy động. Mã học tập dùng phạm vi số nhỏ, có kiểm tra hữu hạn; hệ thống dùng thang số cực đoan cần phân tích số học riêng.

### 5.2. Bộ tham số cho xe nhà kính ảo

Các số dưới đây chỉ là dữ liệu thiết kế của nguyên mẫu:

```text
ep = 0,01 đơn vị          ev = 0,10 đơn vị/s
A = 2 đơn vị/s²           B = 0,10 đơn vị
Hmax = 0,25 s
```

Nghiệm ngân sách xấp xỉ `0,254138 s`; giới hạn cứng nhỏ hơn nên `Hsafe = 0,25 s`.

| h | E(h) | Chính sách với bộ số trên |
| --- | --- | --- |
| `0,00 s` | `0,0100` | Dùng mẫu |
| `0,10 s` | `0,0300` | Ngoại suy |
| `0,20 s` | `0,0700` | Ngoại suy |
| `0,25 s` | `0,0975` | Vẫn trong chân trời |
| `0,30 s` | `0,1300` nếu còn kéo mô hình | Không tiếp tục; giữ và đánh dấu cũ |

Giới hạn cứng còn có ích khi một mô hình lý tưởng cho `A = ev = 0`: thiết kế vẫn có thể không muốn một xe trôi mãi khi không có mẫu mới. Tuy nhiên, `Hmax` là chính sách sản phẩm, không phải bằng chứng độ chính xác.

### 5.3. Clamp tuổi không đồng nghĩa clamp sai lệch thật

Khi mẫu cuối ở `s`, mã giữ tại:

```text
x_hold = x_s + v_s × Hsafe
```

Một khi `T > s + Hsafe`, `x_hold` không còn là ước lượng được chứng nhận cho `T`. Xe thật có thể tiếp tục chạy hoặc đổi chuyển động. Vì vậy kết quả giữ có `bound: null`, nghĩa là **không công bố giới hạn sai lệch vị trí ở T**. Không trả `bound: B` chỉ vì đã dùng `Math.min(h, Hsafe)`.

Ví dụ xe thật chuyển động thẳng từ `x = 2`, `v = 1`. Giữ ở `2,25` sau chân trời `0,25 s` chỉ ngăn bản sao tiếp tục trôi. Tới `h = 1 s`, vị trí thật trong ca này là `3`, sai lệch là `0,75`. Việc giữ là một lựa chọn trình bày minh bạch khi thiếu thông tin, không phải một thủ thuật làm sai lệch thật luôn nhỏ.

Nếu cần, lớp giao diện có thể biểu thị “đang chờ cập nhật”. Bài này chỉ trả nhãn trạng thái số; không triển khai giao diện hoặc tuyên bố người dùng đã thấy thông báo.

## 6. Nội suy cũng cần điều kiện, không chỉ cần hai mẫu

Cho hai mẫu ở `t0`, `t1` cùng đoạn liên tục và `t0 <= T <= t1`:

```text
alpha = (T - t0) / (t1 - t0)
x_hat(T) = x0 + (x1 - x0) × alpha
```

Nếu mỗi đầu mút có sai lệch vị trí không quá `ep` và độ lớn gia tốc thật bị chặn bởi `A` suốt khoảng, sai lệch nội suy tuyến tính trong một chiều có giới hạn:

```text
E_interp(T) <= ep + 0,5 × A × (T - t0) × (t1 - T)
            <= ep + A × (t1 - t0)² / 8
```

Có thể hiểu phần thứ hai là độ cong tối đa mà đường thẳng nối hai đầu mút bỏ qua. Mã dùng giới hạn đồng nhất `ep + A × gap² / 8`, hơi bảo thủ nhưng đơn giản để kiểm thử. Sai lệch đầu mút đóng góp tối đa `ep`, không phải mặc định `2 × ep`, vì các trọng số không âm và tổng bằng 1.

Bài học đặt thêm `maxGap = 0,20 s`. Nếu khoảng giữa hai mẫu quá dài, hoặc giới hạn nội suy vượt `B`, mã giữ mẫu trái và bỏ chứng nhận tại `T`; không cố nối hai điểm bằng mọi giá. Một mẫu ở tương lai so với `T` không có nghĩa ta biết đường đi thật giữa hai mẫu.

Không nội suy qua reset hoặc dịch chuyển tức thời. Giới hạn sai lệch cũng không bảo đảm đường nội suy không đi xuyên vật cản trong cảnh. Tài liệu Godot phân biệt nhịp vật lý và khung hình, đồng thời nêu hạn chế của dự đoán khi vật thể đổi chuyển động; việc nội suy trạng thái mạng còn cần xem xét dòng thời gian riêng. [Godot 4.5: Physics interpolation introduction](https://docs.godotengine.org/en/4.5/tutorials/physics/interpolation/physics_interpolation_introduction.html).

## 7. Chính sách dữ liệu đầu vào trong mô hình số

Mã ví dụ nhận **đối tượng trạng thái do adapter đáng tin chuyển vào**, không nhận byte từ kết nối thật. Kiểm tra số liệu không thay thế xác thực nguồn hay phân quyền. Quy tắc được chọn để bài có đầu ra xác định:

1. `context` phải đúng danh tính đang được bộ điều phối kích hoạt. Gói lạ không tự kích hoạt phiên hay xe mới.
2. `seq`, `epoch` là số nguyên an toàn không âm. `t`, `x`, `v` là số hữu hạn.
3. Thời điểm mẫu không được vượt `sourceNow` của lần tiếp nhận trong mô hình đồng hồ chính xác này.
4. Mẫu mới phải có `seq` và `t` tăng so với mẫu cuối đã nhận.
5. Bản lặp giống hệt mẫu cuối được bỏ qua, không làm mẫu trẻ lại; cùng `seq` nhưng khác nội dung bị từ chối.
6. Mẫu tới đảo thứ tự bị bỏ qua. Bài chọn **không chèn lại mẫu cũ** để đơn giản hóa. Đây là đánh đổi, không phải quy luật bắt buộc của mọi bộ đệm.
7. `epoch` thấp hơn bị từ chối; tăng `epoch` xóa bộ đệm cũ. Không nối giữa hai đoạn.
8. Giữ tối đa một số mẫu nhỏ; mẫu lưu là bản sao bất biến, không bị bên gọi sửa bằng cách giữ tham chiếu cũ.

Việc bỏ mẫu cũ có thể bỏ lỡ một cặp nội suy hữu ích. Một thiết kế chèn có thứ tự cần thêm quy tắc xung đột, giới hạn cửa sổ và chính sách không tua lùi hình ảnh. Không tuyên bố mã hiện tại đã xử lý cách đó.

Khi cùng tên “cart-7” được tái sử dụng sau khi thực thể cũ bị hủy, hãy đổi phần thế hệ trong `context`. Bộ điều phối gọi `activate()` để xóa lịch sử. Mẫu của thế hệ trước sẽ không áp vào xe mới. API đồng bộ trạng thái của một engine cũng không tự mang ý nghĩa mô hình này: chẳng hạn `MultiplayerSynchronizer` mô tả đồng bộ thuộc tính từ thẩm quyền, không phải lời hứa tự suy ra chân trời sai lệch cho mọi thuộc tính. [Godot 4.5: MultiplayerSynchronizer](https://docs.godotengine.org/en/4.5/classes/class_multiplayersynchronizer.html).

## 8. Ví dụ hoàn chỉnh: lấy mẫu có giới hạn và hiệu chỉnh trình bày

### 8.1. Cách chạy và phạm vi

Dùng Node.js, không cần thư viện ngoài. Ghép lần lượt các khối JavaScript ở mục 8.2, 8.4, 9 và 9.2 vào cùng một đầu vào Node rồi chạy. Các khối dùng chung các tên hàm và lớp; không sao chép cả hàng rào Markdown vào Node. Không cần tạo máy chủ, mở cổng hay gửi yêu cầu ra ngoài.

Đầu vào `sourceNow` và `T` trong kiểm thử đều do ca số cung cấp. `dt` là thời gian trôi của bước trình bày. Tất cả tính bằng giây. Không truyền timestamp mili giây trực tiếp vào công thức giây.

Khi tích hợp sau này, `requestAnimationFrame` có thể cung cấp thời điểm khung hình cục bộ, nhưng nhịp khung hình thay đổi và callback có thể tạm ngưng ở nền. Timestamp này không tự trở thành thời gian của nguồn trò chơi. Mã bên dưới không gọi API đó. [MDN: Window.requestAnimationFrame](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame).

**Hợp đồng số học của ví dụ:** chỉ dùng dữ kiện trò chơi ảo có thang số nhỏ đã công bố và các ca kiểm thử đi kèm. Kiểm tra `Number.isFinite` không biến JavaScript thành phép tính khoảng có làm tròn bảo thủ; đầu vào hữu hạn cực lớn/cực nhỏ vẫn có thể tràn, mất độ chính xác hoặc triệt tiêu ở phép tính trung gian. Không dùng kết quả demo để chứng nhận mọi đầu vào hữu hạn hoặc môi trường thời gian thực. Nếu cần mở rộng thang số, phải thiết kế miền số được hỗ trợ và kiểm thử riêng trước, không chỉ trông chờ bắt ngoại lệ.

### 8.2. Bộ ước lượng và bộ trình bày

```javascript
"use strict";

function finite(n) {
  return typeof n === "number" && Number.isFinite(n);
}

function requireNonNegative(n, name) {
  if (!finite(n) || n < 0) throw new Error("Invalid " + name);
}

function makeConfig(overrides = {}) {
  const c = {
    ep: 0.01, ev: 0.10, A: 2, B: 0.10,
    Hmax: 0.25, maxGap: 0.20, capacity: 4,
    ...overrides
  };
  for (const k of ["ep", "ev", "A", "B", "Hmax", "maxGap"]) {
    requireNonNegative(c[k], k);
  }
  if (c.B <= 0 || c.maxGap <= 0 ||
      !Number.isSafeInteger(c.capacity) || c.capacity < 2) {
    throw new Error("Invalid buffer config");
  }
  return Object.freeze(c);
}

function errorAt(h, c) {
  requireNonNegative(h, "h");
  return c.ep + c.ev * h + 0.5 * c.A * h * h;
}

function safeHorizon(c) {
  if (c.ep > c.B) return 0; // Chua co chung nhan ngay tai h = 0.
  const room = c.B - c.ep;
  if (c.A === 0 && c.ev === 0) return c.Hmax;
  if (room === 0) return 0;
  let h;
  if (c.A === 0) {
    h = room / c.ev;
  } else {
    const root = Math.sqrt(c.ev * c.ev + 2 * c.A * room);
    h = 2 * room / (c.ev + root);
  }
  if (!finite(h) || h < 0) throw new Error("Numeric range unsupported");
  return Math.min(h, c.Hmax);
}

function sameSample(a, b) {
  return ["context", "seq", "epoch", "t", "x", "v"]
    .every(k => a[k] === b[k]);
}

class CartReplica {
  constructor(config = makeConfig()) {
    this.c = makeConfig(config);
    this.context = null;
    this.samples = [];
    this.last = null;
  }

  // Chi bo dieu phoi da xac nhan danh tinh moi goi ham nay.
  activate(context) {
    if (typeof context !== "string" || context.length === 0) {
      throw new Error("Invalid context");
    }
    this.context = context;
    this.samples = [];
    this.last = null;
  }

  ingest(input, sourceNow) {
    if (!finite(sourceNow) || sourceNow < 0) return "BAD_CLOCK";
    if (!input || input.context !== this.context || this.context === null) {
      return "WRONG_CONTEXT";
    }
    const s = {
      context: input.context, seq: input.seq, epoch: input.epoch,
      t: input.t, x: input.x, v: input.v
    };
    if (![s.seq, s.epoch].every(n => Number.isSafeInteger(n) && n >= 0) ||
        ![s.t, s.x, s.v].every(finite) || s.t < 0) return "INVALID";
    if (s.t > sourceNow) return "FUTURE";
    const prev = this.last;
    if (prev) {
      if (s.seq === prev.seq) {
        return sameSample(s, prev) ? "DUPLICATE" : "CONFLICT";
      }
      if (s.seq < prev.seq) return "OLD_SEQUENCE";
      if (s.t <= prev.t) return "NON_INCREASING_TIME";
      if (s.epoch < prev.epoch) return "OLD_EPOCH";
      if (s.epoch > prev.epoch) this.samples = [];
    }
    const saved = Object.freeze(s);
    this.samples.push(saved);
    if (this.samples.length > this.c.capacity) this.samples.shift();
    this.last = saved;
    return "ACCEPTED";
  }

  estimate(T, clockOK = true) {
    const c = this.c;
    if (!clockOK || !finite(T)) {
      return { mode: "HOLD_CLOCK", x: null, bound: null, key: null };
    }
    if (this.samples.length === 0) {
      return { mode: "EMPTY", x: null, bound: null, key: null };
    }
    const list = this.samples;
    const first = list[0];
    const last = list[list.length - 1];
    const key = this.context + "/motion-" + last.epoch;
    const out = (mode, x, bound, extra = {}) => {
      if (!finite(x) || (bound !== null && !finite(bound))) {
        throw new Error("Numeric range unsupported");
      }
      return { mode, x, bound, key, T, ...extra };
    };
    if (T < first.t) return out("HOLD_BEFORE", first.x, null);
    for (let i = 0; i < list.length; i++) {
      const a = list[i];
      if (T === a.t) {
        return out(c.ep <= c.B ? "SAMPLE" : "HOLD_UNCERTAIN",
          a.x, c.ep <= c.B ? c.ep : null);
      }
      const b = list[i + 1];
      if (b && a.t < T && T < b.t) {
        const gap = b.t - a.t;
        const bound = c.ep + c.A * gap * gap / 8;
        if (gap > c.maxGap || bound > c.B) {
          return out("HOLD_GAP", a.x, null, { gap });
        }
        const alpha = (T - a.t) / gap;
        return out("INTERPOLATE", a.x + (b.x - a.x) * alpha,
          bound, { gap, alpha });
      }
    }
    const age = T - last.t; // T > last.t tai nhanh nay.
    const horizon = safeHorizon(c);
    const bound = errorAt(age, c);
    if (c.ep <= c.B && age <= horizon && bound <= c.B) {
      return out("EXTRAPOLATE", last.x + last.v * age,
        bound, { age, used: age, horizon });
    }
    return out("HOLD_STALE", last.x + last.v * horizon,
      null, { age, used: horizon, horizon });
  }
}

class CartPresenter {
  constructor({ budget = 0.10, halfLife = 0.10, snapDistance = 0.50 } = {}) {
    if (!finite(budget) || budget <= 0 || !finite(halfLife) ||
        halfLife <= 0 || !finite(snapDistance) || snapDistance < 0) {
      throw new Error("Invalid presentation config");
    }
    this.budget = budget;
    this.halfLife = halfLife;
    this.snapDistance = snapDistance;
    this.x = null;
    this.key = null;
  }

  step(target, dt) {
    requireNonNegative(dt, "dt");
    if (target.x === null) {
      return { x: this.x, mode: "HOLD_NO_TARGET", bound: null };
    }
    if (!finite(target.x)) throw new Error("Invalid target");
    const keyChanged = this.key !== target.key;
    const initializing = this.x === null;
    this.key = target.key;
    if (target.bound === null) {
      // O chan troi cu: giu diem gioi han, khong chung nhan tai T.
      this.x = target.x;
      return { x: this.x, mode: "HOLD_UNCERTIFIED", bound: null };
    }
    requireNonNegative(target.bound, "target.bound");
    if (target.bound > this.budget) {
      this.x = target.x;
      return { x: this.x, mode: "SNAP_UNCERTIFIED", bound: null };
    }
    if (initializing || keyChanged ||
        Math.abs(target.x - this.x) > this.snapDistance) {
      this.x = target.x;
      return { x: this.x, mode: "SNAP_CONTEXT", bound: target.bound };
    }
    const alpha = 1 - Math.pow(2, -dt / this.halfLife);
    const candidate = this.x + (target.x - this.x) * alpha;
    const total = target.bound + Math.abs(candidate - target.x);
    if (total <= this.budget) {
      this.x = candidate;
      return { x: this.x, mode: "SMOOTH", bound: total };
    }
    this.x = target.x;
    return { x: this.x, mode: "SNAP_BUDGET", bound: target.bound };
  }
}
```

### 8.3. Đọc đúng đầu ra của bộ ước lượng

| `mode` | Ý nghĩa | `bound` tại T |
| --- | --- | --- |
| `SAMPLE` | T trùng một mẫu | `ep` nếu trong ngân sách |
| `INTERPOLATE` | Có cặp bao quanh, khoảng đủ ngắn | Giới hạn nội suy |
| `EXTRAPOLATE` | T sau mẫu cuối nhưng còn trong chân trời | `E(age)` |
| `HOLD_STALE` | Vượt chân trời; giữ điểm chiếu tại chân trời | `null` |
| `HOLD_GAP` | Cặp bao quanh có khoảng quá dài hoặc quá nhiều bất định | `null` |
| `HOLD_BEFORE` | Chưa có dữ liệu đủ sớm cho T | `null` |
| `HOLD_UNCERTAIN` | Sai lệch của chính mẫu đã vượt ngân sách | `null` |
| `HOLD_CLOCK` | Không tin ánh xạ thời gian hoặc T không hợp lệ | `null` |
| `EMPTY` | Chưa có mẫu | `null` |

`null` không phải 0, cũng không có nghĩa sai lệch vô hạn đã được đo. Nó nói rằng mô hình **không công bố một giới hạn hữu ích** cho thời điểm đó. Không chuyển `null` thành 0 bằng toán tử mặc định trong báo cáo chất lượng.

`clockOK = true` là điều kiện do lớp gọi xác nhận, không phải một phép tự phát hiện đồng bộ đồng hồ. Khi adapter không còn có căn cứ cho điều kiện này, lớp gọi phải truyền `false`; việc hàm có giá trị mặc định không chứng minh đồng hồ đúng.

Bộ ước lượng là phép hỏi theo `T`: nó không tự quyết định tốc độ tiến của dòng thời gian hiển thị. Khi tích hợp, bộ điều phối phải giữ chính sách `T` nhất quán. Nếu ánh xạ thời gian bị điều chỉnh làm T lùi, hãy giữ hoặc tái khởi tạo trình bày có chủ ý; đừng cho rằng mảng đã sắp xếp sẽ tự ngăn mọi tua lùi hình ảnh.

`maxGap` dùng so sánh số dấu phẩy động thông thường; một khoảng sát ngưỡng có thể bị phân loại bảo thủ do sai số biểu diễn. Điều đó không được xử lý bằng cách nới ngân sách sai lệch tùy tiện. Kiểm thử dưới đây dùng khoảng cách rõ với ngưỡng, và so sánh số có dung sai ở phần khẳng định kết quả.

### 8.4. Kịch bản đầu-cuối: thiếu mẫu, nhận lại, đổi đoạn và mất đồng hồ

**Đầu vào cụ thể:** dùng cấu hình mặc định ở mục 5.2, một xe nhà kính ảo mới, mẫu đầu tại `t = 1`, `x = 2`, `v = 1`, đoạn chuyển động 1. Các mốc truy vấn không giảm, đi từ `1,10` tới `1,40 s`. Mẫu tiếp theo có `t = 1,18`, `x = 2,2124`, `v = 1,36`; nó chỉ được đưa vào sau lần truy vấn thiếu dữ liệu ở `T = 1,30`. Ca này không giả lập đường truyền: thứ tự gọi hàm chính là dữ kiện của bài.

Ghép khối dưới đây ngay sau mục 8.2. `sourceNow` của lần nhận muộn là `1,31`, nhưng truy vấn phục hồi vẫn phục vụ mốc trình bày `1,30`; lần kế tiếp mới tiến tới `1,31`. Không thay timestamp mẫu bằng thời điểm nhận.

```javascript
const caseStudy = (() => {
  const replica = new CartReplica();
  const presenter = new CartPresenter();
  const id = "greenhouse-demo/cart-1/gen-1";
  replica.activate(id);
  const rows = [];
  const put = (seq, t, x, v, epoch, now) => replica.ingest(
    { context: id, seq, t, x, v, epoch }, now);
  const frame = (label, T, dt, clockOK = true) => {
    const target = replica.estimate(T, clockOK);
    const shown = presenter.step(target, dt);
    rows.push({
      label, T, estimateMode: target.mode, estimateX: target.x,
      estimateBound: target.bound, presentationMode: shown.mode,
      presentationX: shown.x, presentationBound: shown.bound
    });
  };
  put(1, 1, 2, 1, 1, 1.05);
  frame("short", 1.10, 0);
  frame("stale", 1.30, 0.20);
  put(2, 1.18, 2.2124, 1.36, 1, 1.31);
  frame("recovered", 1.30, 0.01);
  frame("small-correction", 1.31, 0.01);
  put(3, 1.32, 8, 0, 2, 1.32);
  frame("motion-cut", 1.32, 0.01);
  frame("clock-lost", 1.40, 0.08, false);
  console.log("CASE " + rows.map(row =>
    row.label + ":" + row.estimateMode + "/" + row.presentationMode
  ).join(" | "));
  return rows;
})();
```

**Đầu ra hoàn chỉnh cần quan sát:** một dòng bắt đầu bằng `CASE`, chứa lần lượt:

```text
CASE short:EXTRAPOLATE/SNAP_CONTEXT | stale:HOLD_STALE/HOLD_UNCERTIFIED | recovered:EXTRAPOLATE/SNAP_BUDGET | small-correction:EXTRAPOLATE/SMOOTH | motion-cut:SAMPLE/SNAP_CONTEXT | clock-lost:HOLD_CLOCK/HOLD_NO_TARGET
```

| Bước | Vị trí ước lượng | Giới hạn ước lượng | Vị trí trình bày | Giới hạn trình bày |
| --- | --- | --- | --- | --- |
| short | `2,100000` | `0,030000` | `2,100000` | `0,030000` |
| stale | `2,250000` | `null` | `2,250000` | `null` |
| recovered | `2,375600` | `0,036400` | `2,375600` | `0,036400` |
| small-correction | `2,389200` | `0,039900` | Xấp xỉ `2,376511` | Xấp xỉ `0,052589` |
| motion-cut | `8,000000` | `0,010000` | `8,000000` | `0,010000` |
| clock-lost | `null` | `null` | `8,000000` | `null` |

Các số trong bảng làm tròn sáu chữ số thập phân; không dùng so sánh chuỗi làm chuẩn cho số dấu phẩy động. Bước `recovered` snap vì làm mượt từ `2,25` sẽ để lại quá nhiều sai lệch, không phải vì khoảng sửa vượt `snapDistance`.

**Bốn quyết định thiết kế cần giải thích được:**

1. **Tách ước lượng khỏi trình bày:** `CartReplica` chỉ trả dữ liệu và điều kiện, `CartPresenter` quyết định có thể lọc hay phải snap. Vì thế lớp gọi không nhầm độ mượt với tính đúng của mô phỏng có thẩm quyền.
2. **Chân trời theo thời gian nguồn:** ở bước `stale`, không có mẫu mới nên điểm giữ không trôi tiếp. Khi mẫu cũ vừa tới ở `sourceNow = 1,31`, tuổi dự đoán vẫn là `1,30 - 1,18 = 0,12 s`, không phải 0.
3. **Một ngân sách cho đầu ra được chứng nhận:** ở bước phục hồi, nếu phần còn lệch cộng giới hạn đích vượt `0,10`, snap thay vì gắn nhãn hợp lệ cho một ảnh còn ở xa. Hiệu chỉnh nhỏ sau đó mới được làm mượt.
4. **Ngoại lệ thay đổi ngữ nghĩa dữ liệu:** tăng `epoch` xóa lịch sử và làm đổi `key`, nên không kéo xe qua reset. Mất ánh xạ đồng hồ ở cuối giữ ảnh cũ nhưng bỏ chứng nhận, thay vì tạo thêm một vị trí đoán.

Kết quả là một chuỗi quyết định số có thể chạy lại, không phải bản dựng hình hay bằng chứng về trải nghiệm người chơi. Các kiểm thử mục 9 và 9.2 kiểm tra cả kết quả của kịch bản này.

## 9. Kiểm thử số: sai lệch có điều kiện và dữ liệu bất thường

Khối này đặt sau khối kịch bản ở mục 8.4 trong cùng đầu vào Node. Không dùng thời gian thật nên cùng đầu vào sẽ cho cùng dãy quyết định trong cùng môi trường số JavaScript. Nó không tuyên bố xác định từng bit giữa mọi engine vật lý hay mọi nền tảng.

```javascript
let checks = 0;
function assert(condition, message) {
  checks++;
  if (!condition) throw new Error("FAIL: " + message);
}
function close(a, b, message, eps = 1e-10) {
  assert(Math.abs(a - b) <= eps, message + " got=" + a + " expected=" + b);
}
function throws(fn, message) {
  let didThrow = false;
  try { fn(); } catch { didThrow = true; }
  assert(didThrow, message);
}
const context = "greenhouse-A/cart-7/gen-3";
const sample = (seq, t, x, v, epoch = 1) =>
  ({ context, seq, t, x, v, epoch });
const c = makeConfig();
close(safeHorizon(c), 0.25, "hard horizon");
const free = makeConfig({ Hmax: 1 });
close(safeHorizon(free), (Math.sqrt(0.37) - 0.1) / 2,
  "budget root");
close(errorAt(0.25, c), 0.0975, "error at horizon");
close(safeHorizon(makeConfig({ A: 0, ev: 0.2, ep: 0.02, B: 0.08, Hmax: 1 })),
  0.3, "linear horizon");
close(safeHorizon(makeConfig({ A: 0, ev: 0, ep: 0.02, Hmax: 1 })),
  1, "zero growth still has hard cap");
close(safeHorizon(makeConfig({ ep: 0.11 })), 0, "sample over budget");
close(safeHorizon(makeConfig({ ep: 0.10 })), 0, "no room to extrapolate");
throws(() => makeConfig({ A: -1 }), "negative acceleration rejected");
throws(() => makeConfig({ B: NaN }), "NaN config rejected");
throws(() => new CartPresenter({ halfLife: 0 }), "zero half life rejected");

const r = new CartReplica(c);
r.activate(context);
assert(r.estimate(1).mode === "EMPTY", "empty buffer");
const original = sample(1, 1, 2, 1);
assert(r.ingest(original, 1.05) === "ACCEPTED", "first sample");
original.x = 999;
close(r.estimate(1).x, 2, "input copy is independent");
assert(r.ingest(sample(1, 1, 2, 1), 1.10) === "DUPLICATE", "last duplicate");
assert(r.ingest(sample(1, 1, 8, 1), 1.10) === "CONFLICT", "same seq conflict");
assert(r.ingest(sample(0, 0.9, 1.9, 1), 1.10) === "OLD_SEQUENCE", "late sample");
assert(r.ingest(sample(2, 1, 2, 1), 1.10) === "NON_INCREASING_TIME", "same time");
assert(r.ingest(sample(2, 2, 3, 1), 1.10) === "FUTURE", "future source time");
assert(r.ingest(sample(2, 1.05, NaN, 1), 1.10) === "INVALID", "NaN position");
assert(r.ingest({ ...sample(2, 1.05, 2, 1), context: "other" }, 1.10) ===
  "WRONG_CONTEXT", "context mismatch");
assert(r.ingest(sample(2, 1.05, 2, 1), Infinity) === "BAD_CLOCK", "bad clock");
assert(r.estimate(0.9).mode === "HOLD_BEFORE", "before retained range");
assert(r.estimate(1).mode === "SAMPLE", "exact sample");
const e = r.estimate(1.10);
assert(e.mode === "EXTRAPOLATE", "short extrapolation");
close(e.x, 2.10, "constant velocity result");
close(e.bound, 0.03, "conditional error bound");
assert(r.estimate(1.25).mode === "EXTRAPOLATE", "boundary included");
const stale = r.estimate(1.30);
assert(stale.mode === "HOLD_STALE" && stale.bound === null, "old loses certificate");
close(stale.x, 2.25, "hold at horizon");
close(r.estimate(2).x, 2.25, "hold does not drift forever");
assert(Math.abs(3 - r.estimate(2).x) > c.B, "hold is not true-error clamp");
assert(r.estimate(1.1, false).x === null, "clock invalid gives no target");

assert(r.ingest(sample(2, 1.18, 2.2124, 1.36), 1.2) === "ACCEPTED", "next sample");
const middle = r.estimate(1.09);
assert(middle.mode === "INTERPOLATE", "bracket interpolation");
close(middle.x, 2.1062, "interpolated midpoint");
close(middle.bound, 0.0181, "interpolation bound");
const actualMiddle = 2 + 0.09 + 0.09 * 0.09;
assert(Math.abs(middle.x - actualMiddle) <= middle.bound, "curved truth bounded");
assert(r.ingest(sample(3, 1.19, 2.22, 1.38, 0), 1.2) === "OLD_EPOCH", "old motion");
assert(r.ingest(sample(3, 1.20, 8, 0, 2), 1.2) === "ACCEPTED", "motion cut");
assert(r.samples.length === 1, "old epoch buffer cleared");
assert(r.estimate(1.19).mode === "HOLD_BEFORE", "no interpolation through cut");
assert(r.estimate(1.20).key.endsWith("motion-2"), "new motion key");
r.activate("greenhouse-A/cart-7/gen-4");
assert(r.ingest(sample(4, 1.3, 8, 0, 2), 1.3) === "WRONG_CONTEXT", "old generation");
assert(r.estimate(1.3).mode === "EMPTY", "activation resets history");

const gapR = new CartReplica(c);
gapR.activate(context);
gapR.ingest(sample(1, 0, 0, 1), 0);
gapR.ingest(sample(2, 0.4, 0.4, 1), 0.4);
assert(gapR.estimate(0.2).mode === "HOLD_GAP", "large bracket gap");
const uncertain = new CartReplica(makeConfig({ ep: 0.11 }));
uncertain.activate(context);
uncertain.ingest(sample(1, 0, 0, 0), 0);
assert(uncertain.estimate(0).mode === "HOLD_UNCERTAIN", "uncertain source sample");
for (let i = 3; i <= 10; i++) gapR.ingest(sample(i, i, i, 1), i);
assert(gapR.samples.length === c.capacity, "bounded buffer");

// Verifies the bound for many independent constant-acceleration cases.
// Truth exists here because the test constructs it, not because a replica knows it.
for (let ia = -10; ia <= 10; ia++) {
  const a = ia * 0.2; // |a| <= 2
  for (const v0 of [-3, 0, 3]) {
    for (const dp of [-c.ep, 0, c.ep]) {
      for (const dv of [-c.ev, 0, c.ev]) {
        for (let k = 0; k <= 50; k++) {
          const h = safeHorizon(c) * k / 50;
          const truth = 2 + v0 * h + 0.5 * a * h * h;
          const predicted = 2 + dp + (v0 + dv) * h;
          assert(Math.abs(predicted - truth) <= errorAt(h, c) + 1e-12,
            "conditional extrapolation inequality");
        }
      }
    }
  }
}
// Also checks interpolation for non-midpoint targets and endpoint errors.
for (let ia = -10; ia <= 10; ia++) {
  const a = ia * 0.2;
  const gap = 0.18;
  for (const d0 of [-c.ep, c.ep]) {
    for (const d1 of [-c.ep, c.ep]) {
      for (let k = 0; k <= 20; k++) {
        const h = gap * k / 20;
        const truth = 2 + h + 0.5 * a * h * h;
        const left = 2 + d0;
        const right = 2 + gap + 0.5 * a * gap * gap + d1;
        const predicted = left + (right - left) * h / gap;
        const bound = c.ep + c.A * gap * gap / 8;
        assert(Math.abs(predicted - truth) <= bound + 1e-12,
          "conditional interpolation inequality");
      }
    }
  }
}

const p = new CartPresenter();
assert(p.step(e, 0).mode === "SNAP_CONTEXT", "initial pose snaps");
assert(p.step(r.estimate(1.4, false), 0.05).bound === null,
  "clock hold removes certificate");
const correction = { x: 3, bound: 0.03, key: "same", mode: "SAMPLE" };
const pLarge = new CartPresenter();
pLarge.step({ ...correction, x: 2.8 }, 0);
assert(pLarge.step(correction, 0.05).mode === "SNAP_BUDGET", "smooth would exceed budget");
const pSmall = new CartPresenter();
pSmall.step({ ...correction, x: 2.96 }, 0);
const smooth = pSmall.step(correction, 0.05);
assert(smooth.mode === "SMOOTH", "small recovery can smooth");
close(smooth.x, 3 - 0.04 * Math.pow(2, -0.5), "half-life candidate");
assert(smooth.bound <= 0.10, "presentation remainder included");
assert(pSmall.step({ ...correction, key: "cut", x: 8 }, 0.01).mode ===
  "SNAP_CONTEXT", "discontinuity snaps");
assert(pSmall.step({ ...correction, bound: null }, 0.1).bound === null,
  "stale presentation not certified");
throws(() => pSmall.step(correction, -0.1), "negative dt rejected");

console.log("PASS " + checks + " assertions; numeric model only.");
```

### 9.1. Những gì khối kiểm thử chứng minh và chưa chứng minh

Các khẳng định thử nhiều giá trị gia tốc hằng nằm trong `[-A, A]`, sai lệch đầu mút và vận tốc nằm ở biên hoặc bên trong các giới hạn. Đây là các kiểm thử hữu ích để phát hiện nhầm dấu, sai đơn vị, công thức chân trời và hành vi dữ liệu cũ. Lập luận toán học ở mục 4–6 mới là cơ sở cho trường hợp gia tốc biến thiên nhưng vẫn bị chặn; duyệt một tập hữu hạn không tự chứng minh mọi đường đi.

Các ca dữ liệu kiểm tra bảo toàn bản sao đầu vào, mẫu lặp, xung đột, thứ tự, thời điểm tương lai, NaN, thế hệ thực thể, ngắt chuyển động, bộ đệm hữu hạn và sự mất chứng nhận khi giữ. Không có phép thử với mạng thật, máy chủ, bàn phím, renderer, vật lý của Unity/Godot hoặc ảnh hiển thị. Sơ đồ Mermaid cũng không được xem là đã render chỉ vì hàng rào mã hợp lệ.

Nếu sửa mã, hãy giữ cả kiểm thử phủ định: `hold` có thể lệch hơn `B`. Xóa ca này để báo cáo đẹp hơn sẽ làm sai ý nghĩa của ngân sách.

### 9.2. Kiểm thử bổ sung: nhánh biên và đối chiếu bài thực hành

Ghép khối này sau mục 9. Nó sử dụng lại `assert`, `close` và `throws`, nhưng có tên biến trong phạm vi riêng. Dòng `SUPPLEMENT PASS` báo số khẳng định **bổ sung**, không đếm lại các khẳng định ở mục 9.

```javascript
{
  const before = checks;
  const makeReplica = config => {
    const result = new CartReplica(config);
    result.activate(context);
    return result;
  };
  const exact = makeReplica(makeConfig({ ep: 0.10, ev: 0, A: 0 }));
  exact.ingest(sample(1, 0, 0, -2), 0);
  assert(exact.estimate(0.25).mode === "EXTRAPOLATE",
    "ep equals B with zero growth still permits hard horizon");
  close(exact.estimate(0.25).x, -0.5, "negative velocity is allowed");
  assert(exact.estimate(0.251).bound === null, "hard horizon still ends");
  const zero = makeReplica(makeConfig({ Hmax: 0 }));
  zero.ingest(sample(1, 0, 2, 1), 0);
  assert(zero.estimate(0).mode === "SAMPLE", "zero horizon accepts sample instant");
  assert(zero.estimate(0.001).mode === "HOLD_STALE", "zero horizon never projects");
  const budgetGap = makeReplica(makeConfig({ A: 100, maxGap: 0.2 }));
  budgetGap.ingest(sample(1, 0, 0, 0), 0);
  budgetGap.ingest(sample(2, 0.1, 0, 0), 0.1);
  assert(budgetGap.estimate(0.05).mode === "HOLD_GAP",
    "short gap alone does not satisfy interpolation budget");
  assert(budgetGap.ingest(sample(3, 0.2, Infinity, 0), 0.2) === "INVALID",
    "infinite position rejected");
  assert(budgetGap.ingest({ ...sample(3, 0.2, 0, 0), seq: 1.5 }, 0.2) ===
    "INVALID", "fractional sequence rejected");
  assert(budgetGap.last.seq === 2, "rejections preserve accepted head");
  throws(() => makeConfig({ capacity: 1 }), "buffer needs two slots");
  throws(() => new CartPresenter().step({ x: 0, bound: 0, key: "x" }, NaN),
    "nonfinite presentation interval rejected");

  // Variable acceleration remains within the stated toy acceleration bound.
  for (const sign of [-1, 1]) {
    let x = 2, v = 1;
    const dt = 0.25 / 100;
    for (let k = 1; k <= 100; k++) {
      const a = sign * ((k % 5) - 2); // -2 <= a <= 2
      x += v * dt + 0.5 * a * dt * dt;
      v += a * dt;
      const h = dt * k;
      for (const dp of [-0.01, 0.01]) {
        for (const dv of [-0.10, 0.10]) {
          const predicted = 2 + dp + (1 + dv) * h;
          assert(Math.abs(predicted - x) <= errorAt(h, c) + 1e-12,
            "piecewise-constant acceleration example respects conditional bound");
        }
      }
    }
  }

  // Fixed target only: splitting the same elapsed time keeps the same decay.
  const fixed = { x: 1, bound: 0.01, key: "fixed" };
  const once = new CartPresenter({ budget: 1, snapDistance: 10 });
  const split = new CartPresenter({ budget: 1, snapDistance: 10 });
  once.step({ ...fixed, x: 0.9 }, 0);
  split.step({ ...fixed, x: 0.9 }, 0);
  const single = once.step(fixed, 0.1);
  let divided;
  for (let k = 0; k < 10; k++) divided = split.step(fixed, 0.01);
  close(single.x, divided.x, "fixed-target half-life splitting");
  close(single.x, 0.95, "one half-life halves fixed residual");

  const modes = [
    ["EXTRAPOLATE", "SNAP_CONTEXT"], ["HOLD_STALE", "HOLD_UNCERTIFIED"],
    ["EXTRAPOLATE", "SNAP_BUDGET"], ["EXTRAPOLATE", "SMOOTH"],
    ["SAMPLE", "SNAP_CONTEXT"], ["HOLD_CLOCK", "HOLD_NO_TARGET"]
  ];
  assert(caseStudy.length === 6, "case study covers six decisions");
  caseStudy.forEach((row, index) => {
    assert(row.estimateMode === modes[index][0], "case estimate mode " + index);
    assert(row.presentationMode === modes[index][1], "case presentation mode " + index);
  });
  close(caseStudy[2].estimateX, 2.3756, "case recovery position");
  close(caseStudy[2].estimateBound, 0.0364, "case recovery bound");
  close(caseStudy[3].presentationX,
    2.3892 - 0.0136 * Math.pow(2, -0.1), "case small correction");
  close(caseStudy[3].presentationBound,
    0.0399 + 0.0136 * Math.pow(2, -0.1), "case full presentation bound");
  assert(caseStudy[1].presentationBound === null &&
    caseStudy[5].presentationBound === null, "case never certifies stale or clock loss");
  close(caseStudy[5].presentationX, 8, "clock loss keeps last presentation position");

  // Independent exercise answers, with no state inherited from the case study.
  const T1 = 8.42 - 0.12, h1 = T1 - 8.20;
  close(T1, 8.30, "exercise 1 presentation time");
  close(h1, 0.10, "exercise 1 source age");
  close(5 + 1.5 * h1, 5.15, "exercise 1 position");
  const q2 = makeReplica();
  q2.ingest(sample(1, 1, 2, 1), 1);
  close(q2.estimate(1.25).bound, 0.0975, "exercise 2 horizon bound");
  assert(q2.estimate(1.30).bound === null, "exercise 2 stale not zero error");
  close(safeHorizon(makeConfig({ A: 0, ev: 0.20, ep: 0.02,
    B: 0.08, Hmax: 1 })), 0.30, "exercise 3 linear branch");
  const q3 = makeReplica(makeConfig({ ep: 0.09, B: 0.08 }));
  q3.ingest(sample(1, 0, 0, 0), 0);
  assert(q3.estimate(0).mode === "HOLD_UNCERTAIN", "exercise 3 over budget at zero");
  const q4 = makeReplica(makeConfig({ ep: 0.005, A: 2, B: 0.015 }));
  q4.ingest(sample(1, 4, 1, 2), 4);
  q4.ingest(sample(2, 4.16, 1.32, 2), 4.16);
  close(q4.estimate(4.06).x, 1.12, "exercise 4 interpolation");
  close(q4.estimate(4.06).bound, 0.0114, "exercise 4 bound");
  const q5 = new CartPresenter();
  q5.step({ x: 2.96, bound: 0.03, key: "q5" }, 0);
  assert(q5.step({ x: 3, bound: 0.03, key: "q5" }, 0.05).mode ===
    "SMOOTH", "exercise 5 small recovery");
  const q6 = makeReplica();
  q6.ingest(sample(41, 10, 2, 1, 5), 11);
  const events = [
    sample(41, 10, 2, 1, 5), sample(40, 9.9, 0, 0, 5),
    sample(41, 10, 9, 1, 5), sample(42, 10, 2, 1, 5),
    sample(43, 10.2, 8, 0, 6)
  ];
  const decisions = ["DUPLICATE", "OLD_SEQUENCE", "CONFLICT",
    "NON_INCREASING_TIME", "ACCEPTED"];
  events.forEach((event, index) =>
    assert(q6.ingest(event, 11) === decisions[index], "exercise 6 event " + index));
  assert(q6.samples.length === 1 && q6.last.epoch === 6, "exercise 6 reset history");
  assert(q6.estimate(10.3, false).mode === "HOLD_CLOCK", "exercise 6 clock gate");
  console.log("SUPPLEMENT PASS " + (checks - before) + " assertions; numeric model only.");
}
```

Các ca gia tốc đổi từng đoạn trên đây mở rộng tập ví dụ đã chạy, không thay thế chứng minh toán học cho mọi chuyển động liên tục. Chúng vẫn chỉ là tích phân số các đoạn gia tốc hằng của xe ảo trong bộ nhớ.

## 10. Khi dữ liệu quay lại: snap hay làm mượt?

### 10.1. Hai loại sai lệch khác nhau

Sau thời gian thiếu dữ liệu, mẫu mới có thể đưa vị trí ước lượng về `x_target`. Vị trí đang trình bày là `x_visual`. Độ lớn hiệu chỉnh là:

```text
correction = |x_visual - x_target|
```

Đây là chênh lệch giữa hai đầu ra của máy quan sát, không phải phép đo chắc chắn `|x_visual - x_thật|`. Nếu `x_target` có giới hạn `E_target`, bất đẳng thức tam giác cho:

```text
sai lệch trình bày <= E_target + |x_visual - x_target|
```

Do đó, ngay cả khi ngoại suy được chứng nhận trong `B`, làm mượt thêm có thể đẩy tổng sai lệch vượt `B`. Phải có ngân sách chung hoặc tách ngân sách ước lượng và trình bày một cách công khai.

### 10.2. Làm mượt theo thời gian, không theo số khung hình

Mã dùng chu kỳ bán rã `halfLife`:

```text
alpha = 1 - 2^(-dt / halfLife)
x_candidate = x_visual + (x_target - x_visual) × alpha
```

Nếu đích được giữ cố định, sau một `halfLife` phần chênh lệch còn một nửa. Ghép nhiều bước với cùng tổng `dt` cho cùng hệ số giảm sai lệch đối với **đích cố định**, trong dung sai số học. Khi đích thay đổi ở mỗi bước, không suy ra mọi cách chia khung hình sẽ cho cùng quỹ đạo.

Mã chỉ chấp nhận vị trí ứng viên nếu:

```text
E_target + |x_candidate - x_target| <= ngân_sách_trình_bày
```

Nếu không, nó snap tới đích và trả `SNAP_BUDGET`. `snapDistance` còn tạo một ngưỡng chính sách cho hiệu chỉnh lớn; thay đổi `key` hoặc khởi tạo cũng snap, không kéo hình ảnh qua hai thế hệ hay hai đoạn chuyển động.

### 10.3. Ví dụ số cho hiệu chỉnh

Cho `x_target = 3`, `E_target = 0,03`, ngân sách trình bày `0,10`, `dt = 0,05 s`, `halfLife = 0,10 s`. Khi đó `alpha ≈ 0,292893`.

- Nếu `x_visual = 2,80`, ứng viên khoảng `2,858579`; phần còn lệch khoảng `0,141421`. Tổng giới hạn khoảng `0,171421`, vượt ngân sách nên snap về `3`.
- Nếu `x_visual = 2,96`, ứng viên khoảng `2,971716`; phần còn lệch khoảng `0,028284`. Tổng khoảng `0,058284`, nên có thể làm mượt trong ngân sách.

Khi `bound` của đích bằng `null`, `CartPresenter` không chứng nhận tổng sai lệch. Với `HOLD_STALE`, nó dùng điểm giữ có giới hạn thời gian từ bộ ước lượng. Việc lần đầu tới điểm giữ có thể tạo một bước nhảy nhỏ; bài chọn tính minh bạch và không trôi vô hạn thay vì che mọi thay đổi bằng lọc.

Khi đồng hồ không đáng tin hoặc chưa có dữ liệu, đích có `x: null`; bộ trình bày giữ vị trí cũ nếu đã có, nhưng trả giới hạn `null`. Thay đổi trạng thái cần được lớp gọi truyền tới giao diện, không chỉ vẽ xe rồi bỏ qua nhãn thiếu thông tin.

## 11. Cách chọn tham số cho một nguyên mẫu, không giả vờ có một bộ số tối ưu

### 11.1. Bắt đầu từ luật xe ảo và kích thước hình ảnh

Với mỗi lớp xe trong nhà kính, xác định:

1. Quy tắc có thực sự chặn gia tốc không? Tác vụ reset và dịch chuyển được đánh dấu thế nào?
2. Vị trí/vận tốc lưu trong snapshot có lượng tử hóa không? Từ đó suy ra `ep`, `ev` trên không gian đã chọn.
3. Sai lệch nào chấp nhận được về mặt trải nghiệm: nhìn xe cạnh chậu cây lệch bao nhiêu là khó chịu?
4. Trình bày chậm `D` bao nhiêu là chấp nhận được cho người quan sát?
5. Ngoại suy tối đa bao lâu trước khi nên biểu thị đang chờ dữ liệu?

Đừng đo sai lệch theo pixel rồi đưa trực tiếp vào công thức đang tính đơn vị thế giới. Nếu camera thay đổi tỷ lệ, quan hệ pixel–đơn vị cũng thay đổi. Bài hiện tại chỉ sử dụng ngân sách trong không gian trò chơi một chiều.

### 11.2. Quan sát đầu ra cần thiết, không thu thập thừa

Trong phép thử nguyên mẫu, ghi các đại lượng số của xe ảo: tuổi mẫu theo thời gian nguồn, mode, chân trời, giới hạn có điều kiện, kích thước hiệu chỉnh, số lần snap và thời gian giữ. Đánh dấu rõ ô nào không có giới hạn; không tính chúng như sai số 0 khi lấy trung bình.

Một báo cáo có thể nói: “Trong dãy số được dựng, bộ trình bày ở trạng thái ngoại suy 12 bước và giữ 4 bước; 4 bước giữ không có chứng nhận sai lệch.” Không nên nói: “100% thời gian nhỏ hơn B” nếu đã loại các bước khó ra khỏi mẫu số mà không nêu.

Không cần dữ liệu cá nhân hay vị trí ngoài đời cho bài này. Những phép đo cần thiết đều có thể tạo từ xe ảo trong một ca số độc lập. Việc chất lượng nhìn tốt phải được kiểm tra bằng renderer và người thử thật ở một giai đoạn khác; khối kiểm thử số không thay thế được việc đó.

### 11.3. Độ trễ, độ mượt và tính đúng không phải cùng một nút

| Thay đổi | Có thể giúp | Đánh đổi hoặc giới hạn |
| --- | --- | --- |
| Tăng D | Tăng cơ hội có cặp nội suy | Hình ảnh chậm hơn |
| Tăng Hmax | Ít chuyển sang hold hơn | Chỉ có hiệu lực tới giới hạn ngân sách; không tạo thêm thông tin |
| Tăng B | Cho phép dự đoán xa hơn | Chấp nhận sai lệch lớn hơn, không phải tăng độ chính xác |
| Giảm halfLife | Theo đích nhanh hơn | Có thể trông giật hơn; không sửa mô hình sai |
| Giảm maxGap | Thận trọng hơn với khoảng trống | Có thể giữ thường xuyên hơn |
| Cải thiện giới hạn ep/ev có căn cứ | Giảm bất định khởi đầu | Cần dữ liệu và quy cách đúng, không chỉ sửa hằng số |

Không hạ giả `A` thành một số rất nhỏ chỉ để chân trời dài hơn. `A` là giả định cần đúng; `B` mới là lựa chọn mức sai lệch chấp nhận. Khi luật chuyển động không đáp ứng giả định, chọn giữ hoặc mô hình khác thay vì làm đẹp tham số.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện quan sát được | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể, có thể kiểm tra |
| --- | --- | --- |
| Cho phép dự đoán 15 frame ở mọi máy | 15 frame ở 30 FPS dài hơn ở 144 FPS; chân trời vô tình phụ thuộc tốc độ dựng hình, không phải độ tin cậy dữ liệu. | Sai: đếm số frame thiếu mẫu. Đúng: so `T - s` bằng giây với `Hsafe`; chỉ dùng `dt` của frame để tính hiệu chỉnh. Kiểm thử cùng T với các cách chia dt khác nhau. |
| Bản sao lặp vừa tới lại làm xe tiếp tục chạy | Đặt `s = now` khi nhận làm mẫu cũ “trẻ lại”; dự đoán có thể sống mãi dù nguồn không phát trạng thái mới. | Giữ timestamp nguồn. Nhánh `DUPLICATE` không sửa `last`, không thêm mẫu. Sau nhiều lần nhận đúng bản lặp, truy vấn vượt chân trời vẫn phải trả `HOLD_STALE`. |
| Xe bị kéo dọc lối đi ảo sau reset | Nối hai phía ngắt liên tục bằng vận tốc cũ hoặc nội suy khiến ảnh đi qua các vị trí chưa từng xảy ra. Gia tốc hữu hạn không bao phủ bước nhảy chưa biết. | Tăng `epoch`, xóa bộ đệm cũ và snap khi đổi `key`. Nếu đổi thế hệ thực thể thì `activate()` bằng context mới. Không giả vờ giới hạn còn đúng với reset chưa được thông báo. |
| Giữ vị trí nhưng tiếp tục báo sai lệch tối đa B | Clamp tuổi chỉ ngừng dịch chuyển bản sao; nguồn thật vẫn tiếp tục chuyển động. Dùng lại giới hạn ở chân trời cho T muộn hơn là sai nghĩa. | Sau chân trời trả `bound: null`, không phải 0 hay B. Giữ kiểm thử mà xe thật đi tiếp khiến sai lệch lớn hơn B. Muốn chứng nhận hold phải có mô hình mới; bài này không triển khai nó. |
| Hai mẫu đủ để tuyên bố nội suy chính xác | Hai đầu mút không xác định toàn bộ đường đi; thay đổi gia tốc và gap dài có thể làm đường nối lệch lớn, kể cả khi hai mẫu đúng. | Kiểm tra cùng đoạn, `gap <= maxGap` và `ep + A × gap² / 8 <= B`. Không đủ điều kiện thì `HOLD_GAP` với `bound: null`, không chỉ tăng số mẫu lưu. |
| Hình ảnh êm nhưng còn cách trạng thái mới quá xa | Bộ lọc để lại độ trễ hiệu chỉnh; chỉ kiểm tra giới hạn đích sẽ bỏ qua phần sai lệch trình bày còn treo. | Kiểm tra `bound đích + abs(ứng viên - đích)` ở từng bước. Vượt ngân sách thì `SNAP_BUDGET`; đổi context/epoch thì snap ngay. Vị trí lọc không quyết định va chạm hay giao chậu cây. |
| Đối tượng có đủ trường bị xem là dữ liệu có thẩm quyền | Kiểm tra số hữu hạn và seq chỉ bảo vệ nhất quán số học; nó không chứng minh người gửi được phép cập nhật xe. | Adapter đáng tin quyết định nguồn, quyền và context trước khi gọi `ingest()`. Mẫu sai context không tự kích hoạt phiên. Không mô tả lớp này là cơ chế bảo mật hoặc giao thức hoàn chỉnh. |
| Báo cáo gọi E(h) là sai lệch đã đo hoặc biến null thành 0 | Máy quan sát không biết vị trí thật tức thời; `E(h)` là giới hạn từ giả định. Bỏ các bước chưa chứng nhận khỏi mẫu số có thể làm báo cáo đẹp giả. | Tách “giới hạn có điều kiện”, “sai lệch với truth trong ca số” và “không chứng nhận”. Đếm riêng số bước hold/mất đồng hồ; chỉ ca số dựng sẵn truth mới đo sai lệch thực tế được. |

## Bài thực hành

Các bài dưới đây độc lập. Không dùng kết quả bài trước làm dữ kiện mặc định cho bài sau. Hãy ghi công thức, đơn vị và chế độ hiển thị trước khi mở phần đối chiếu.

### Bài 1. Phân biệt tuổi nhận và tuổi ngoại suy

Một xe ảo có mẫu tại `s = 8,20 s`, vị trí `5`, vận tốc `1,50 đơn vị/s`. Ước lượng bây giờ nguồn `N = 8,42 s`, độ trễ hiển thị `D = 0,12 s`. Bản cập nhật đã tới lúc bây giờ nguồn bằng `8,39 s`. Giả sử còn trong chân trời và vận tốc không đổi.

1. Tính `T`, `h`, vị trí ngoại suy.
2. Vì sao không dùng `0,22 s` hay `8,39 - 8,20 s` làm h?

<details>
<summary>Đối chiếu bài 1</summary>

`T = 8,42 - 0,12 = 8,30 s`; `h = 8,30 - 8,20 = 0,10 s`; vị trí là `5 + 1,50 × 0,10 = 5,15`. Khoảng `0,22 s` đo từ thời điểm mẫu tới bây giờ nguồn, chưa trừ độ trễ trình bày. Khoảng `0,19 s` là độ trễ tới thời điểm nhận được biểu diễn trên dòng nguồn trong ca này, không phải thời điểm muốn vẽ. Nếu timestamp nhận thuộc đồng hồ cục bộ thì còn không được trừ trực tiếp với s khi chưa ánh xạ.

</details>

### Bài 2. Suy ra chân trời và diễn giải hold

Cho `ep = 0,01`, `ev = 0,10`, `A = 2`, `B = 0,10`, `Hmax = 0,25 s`; mẫu có `s = 1 s`, `x = 2`, `v = 1`.

1. Tính chân trời ngân sách và chân trời cuối.
2. Tại `T = 1,25 s`, vị trí và giới hạn là gì?
3. Tại `T = 1,30 s`, trả vị trí nào và có tiếp tục nói sai lệch tối đa `0,10` không?

<details>
<summary>Đối chiếu bài 2</summary>

Giải `0,01 + 0,10h + h² = 0,10` được nghiệm dương `h ≈ 0,254138 s`. Giới hạn cứng khiến `Hsafe = 0,25 s`. Tại `1,25 s`, vị trí `2,25`, giới hạn có điều kiện `0,0975`, vẫn là ngoại suy. Tại `1,30 s`, giữ `2,25`, mode `HOLD_STALE`, giới hạn tại T là `null`. Không thể công bố `0,10`: điểm giữ là ước lượng cho thời điểm chân trời, không phải bảo đảm cho mọi thời điểm sau đó.

</details>

### Bài 3. Các nhánh không có gia tốc và mẫu đã quá bất định

Ba ca riêng:

- A: `A = 0`, `ev = 0,20`, `ep = 0,02`, `B = 0,08`, `Hmax = 1 s`.
- B: `A = 0`, `ev = 0`, `ep = 0,02`, `B = 0,08`, `Hmax = 1 s`.
- C: `ep = 0,09`, `B = 0,08`, các thông số khác không âm.

Tính chân trời và nêu ý nghĩa, đặc biệt tại `h = 0` của ca C.

<details>
<summary>Đối chiếu bài 3</summary>

A: `(0,08 - 0,02) / 0,20 = 0,30 s`. B: giới hạn sai lệch không tăng trong mô hình lý tưởng nhưng chính sách vẫn chặn tại `1 s`. C: không có thời điểm được chứng nhận trong B, kể cả ngay h bằng 0. Hàm có thể trả chân trời số 0 để dùng điểm giữ, nhưng phải kết hợp kiểm tra `ep <= B`; không diễn giải số 0 như một chứng nhận cho mẫu vượt ngân sách.

</details>

### Bài 4. Hai mẫu và một ngân sách nội suy

Hai mẫu cùng đoạn liên tục: `(t0 = 4 s, x0 = 1)` và `(t1 = 4,16 s, x1 = 1,32)`. Muốn vẽ tại `T = 4,06 s`. Cho `ep = 0,005`, `A = 2`, `B = 0,015`, `maxGap = 0,20 s`.

1. Tính alpha và vị trí nội suy.
2. Tính giới hạn đồng nhất của nội suy; có vượt B không?
3. Nếu mẫu thứ hai có `epoch` mới vì reset, có được giữ kết quả nội suy không?

<details>
<summary>Đối chiếu bài 4</summary>

`gap = 0,16 s`; `alpha = 0,06 / 0,16 = 0,375`; `x_hat = 1 + 0,32 × 0,375 = 1,12`. Giới hạn `0,005 + 2 × 0,16² / 8 = 0,0114`, nhỏ hơn `0,015`, và gap nhỏ hơn `0,20`. Kết luận chỉ đúng khi giả định gia tốc/đầu mút áp dụng trong cùng đoạn. Nếu epoch mới thì không nội suy qua reset; mã xóa lịch sử đoạn cũ và ở T sớm hơn mẫu đoạn mới sẽ giữ với nhãn không chứng nhận.

</details>

### Bài 5. Hiệu chỉnh có thể vi phạm ngân sách

Đích mới `x_target = 3`, giới hạn đích `0,03`, ngân sách trình bày `0,10`, `halfLife = 0,10 s`, `dt = 0,05 s`. Không đổi context, khoảng sửa chưa vượt ngưỡng snap khoảng cách. Xét riêng `x_visual = 2,80` và `x_visual = 2,96`.

Tính ứng viên làm mượt, tổng giới hạn và quyết định của bộ trình bày.

<details>
<summary>Đối chiếu bài 5</summary>

`alpha = 1 - 2^(-0,5) ≈ 0,292893`.

- Từ `2,80`: ứng viên khoảng `2,858579`, còn cách đích `0,141421`; tổng `0,171421 > 0,10`, nên snap và giới hạn sau snap bằng `0,03`.
- Từ `2,96`: ứng viên khoảng `2,971716`, còn cách đích `0,028284`; tổng `0,058284 <= 0,10`, nên làm mượt.

Không chỉ so khoảng sửa ban đầu với B. Phải tính phần còn lệch sau bước lọc cộng với bất định của đích.

</details>

### Bài 6. Dữ liệu lặp, sai thứ tự và đổi đoạn chuyển động

Một bộ đệm đang có mẫu cuối `{seq: 41, t: 10, epoch: 5, x: 2, v: 1}` đúng context. `sourceNow` đủ lớn cho mọi t sau đây. Các sự kiện diễn ra theo thứ tự:

1. Nhận lại đúng mẫu 41.
2. Nhận mẫu 40 với `t = 9,9`.
3. Nhận mẫu 41 nhưng `x = 9`.
4. Nhận mẫu 42 với `t = 10`, `epoch = 5`.
5. Nhận mẫu 43 với `t = 10,2`, `epoch = 6`, `x = 8`, `v = 0`.
6. Mất độ tin cậy của ánh xạ thời gian.

Nêu quyết định từng bước, trạng thái bộ đệm sau bước 5 và điều có thể công bố ở bước 6.

<details>
<summary>Đối chiếu bài 6</summary>

1. `DUPLICATE`, không thêm mẫu và không đổi timestamp.
2. `OLD_SEQUENCE`, bỏ mẫu cũ.
3. `CONFLICT`, cùng số thứ tự nhưng nội dung khác.
4. `NON_INCREASING_TIME`, số thứ tự mới không cho phép dùng lại thời điểm cũ trong chính sách này.
5. `ACCEPTED`, tăng epoch nên xóa mẫu đoạn 5; chỉ còn mẫu đoạn 6 ở `10,2`. Không nội suy từ x bằng 2 tới x bằng 8.
6. `HOLD_CLOCK`, không có đích số mới đáng tin; trình bày có thể giữ vị trí trước đó nhưng không công bố giới hạn sai lệch tại T. Không lấy thời điểm nhận cuối thay cho thời gian nguồn.

</details>

## Câu hỏi tự kiểm tra

1. Ngoại suy vận tốc không đổi cần những dữ liệu nào, và dữ liệu nào vẫn chưa biết?
2. Vì sao gia tốc xuất hiện với hệ số thời gian bình phương trong giới hạn sai lệch?
3. Khi `A = ev = 0`, có nên bỏ mọi giới hạn thời gian dữ liệu cũ không?
4. Giữ tại chân trời khác gì với chứng minh sai lệch thật không tăng?
5. Tại sao một bước nhảy vị trí không nên được xử lý như gia tốc lớn hữu hạn tùy ý?
6. Vì sao giới hạn nội suy không chỉ phụ thuộc số mẫu trong bộ đệm?
7. Làm mượt hiệu chỉnh có thể khiến giới hạn trình bày lớn hơn giới hạn của đích như thế nào?
8. Một chuỗi kiểm thử số PASS có cho phép nói đã kiểm tra mạng thật hoặc renderer chưa?

<details>
<summary>Gợi ý đối chiếu tự kiểm tra</summary>

1. Cần timestamp nguồn, vị trí, vận tốc, thời điểm muốn hiển thị và ngữ cảnh. Chuyển động tương lai, thao tác đổi hướng hoặc reset chưa biết vẫn chưa có trong mẫu.
2. Gia tốc làm sai vận tốc tích lũy theo h; phần sai vận tốc đó lại tích lũy vào vị trí, cho `0,5Ah²`.
3. Không. Mô hình lý tưởng không tăng bất định nhưng chính sách sản phẩm vẫn có thể đặt Hmax; cũng phải biết giả định còn đúng.
4. Giữ chỉ ngừng thay đổi bản sao. Nguồn thật vẫn có thể di chuyển; sau chân trời bài bỏ chứng nhận tại T.
5. Dịch chuyển tức thời không nằm trong giả định gia tốc bị chặn. Cần ranh giới đoạn chuyển động và chính sách snap/reset rõ ràng.
6. Cần khoảng thời gian giữa hai đầu mút, tính liên tục, sai lệch đầu mút và giới hạn gia tốc. Nhiều mẫu cũ không bù cho việc thiếu cặp phù hợp quanh T.
7. Vị trí trình bày còn cách đích một phần; giới hạn tổng bằng giới hạn đích cộng phần còn lệch theo bất đẳng thức tam giác.
8. Không. Chỉ các phép tính và quyết định trong phạm vi ca số đã chạy được kiểm tra. Các hệ thống thực phải có phép thử tích hợp riêng.

</details>

## Checklist nghiệm thu

- [ ] Tất cả khoảng thời gian tính bằng giây; timestamp có nguồn gốc rõ.
- [ ] Phân biệt `sourceNow`, `sample.t`, `T`, thời điểm nhận và `dt` trình bày.
- [ ] Có cơ sở từ luật mô phỏng cho `A`, `ep`, `ev`; không suy luận bảo đảm chỉ từ mẫu nhìn êm.
- [ ] Ngân sách B và giới hạn Hmax được chọn riêng, không đổi nghĩa để đạt báo cáo đẹp.
- [ ] Công thức chân trời xử lý `A = 0`, `ev = 0`, `ep = B`, `ep > B`.
- [ ] Mẫu lặp không trẻ lại; mẫu đảo thứ tự không kéo bản sao lùi ngoài chính sách.
- [ ] Kích hoạt context do bộ điều phối xác nhận; thế hệ thực thể không bị trộn.
- [ ] Reset/dịch chuyển có ranh giới chuyển động; không nội suy qua ranh giới đã biết.
- [ ] Cặp nội suy có giới hạn gap và kiểm tra ngân sách, không chỉ kiểm tra tồn tại.
- [ ] Vượt chân trời chuyển sang hold có nhãn cũ và `bound: null`.
- [ ] Hiệu chỉnh tính cả giới hạn đích và phần lệch còn lại; đổi đoạn thì snap.
- [ ] Vị trí trình bày không làm nguồn thẩm quyền cho luật tương tác, giao chậu hay va chạm.
- [ ] Kiểm thử có ca biên, dữ liệu không hợp lệ và ca chứng minh hold không giữ sai lệch mãi trong B.
- [ ] Báo cáo không đánh đồng mô hình số với mạng thật, renderer hoặc bảo đảm trải nghiệm nhìn mượt.

## Tóm tắt

Ngoại suy là lời đoán có thời hạn từ một trạng thái cũ. Với vận tốc không đổi và các giới hạn đã công bố, ta dùng `ep + evh + 0,5Ah²` để suy ra chân trời trong ngân sách. Khi có cặp mẫu phù hợp, nội suy cũng phải xét khoảng cách thời gian và tính liên tục. Khi thiếu điều kiện, giữ là lựa chọn hợp lệ, nhưng phải thừa nhận không còn giới hạn sai lệch tại thời điểm hiện tại.

Khi dữ liệu quay lại, snap và làm mượt là chính sách trình bày, không phải sửa sự thật có thẩm quyền. Muốn giữ một ngân sách sai lệch cho hình ảnh, phải tính cả bất định của ước lượng lẫn phần hiệu chỉnh còn treo. Giá trị của mô hình không nằm ở việc luôn báo “đúng”, mà ở việc chỉ rõ **đang dựa trên điều gì và lúc nào không còn đủ thông tin để nói đúng đến mức nào**.

## Tài liệu tham khảo

Sáu nguồn dưới đây đã được mở đối chiếu khi rà soát bài; giữ rõ phiên bản Unity 2.7, Godot 4.5 và trạng thái Working Draft của W3C. Chúng hỗ trợ cách phân biệt bộ đệm, dòng thời gian, nhịp hiển thị và thuộc tính đồng bộ; không phải chứng nhận cho các hằng số của xe ảo hay mã tự viết trong bài.

1. [Unity Netcode for GameObjects 2.7: NetworkTime and ticks](https://docs.unity3d.com/Packages/com.unity.netcode.gameobjects@2.7/manual/advanced-topics/networktime-ticks.html). Tham khảo cách đặt tên thời gian mạng và nhận biết bộ đệm bổ sung của thành phần.
2. [Glenn Fiedler: Snapshot Interpolation](https://gafferongames.com/post/snapshot_interpolation/). Bài viết gốc về tái dựng bản sao bằng snapshot và đánh đổi bộ đệm–độ trễ. Không lấy thông số minh họa của nguồn làm cấu hình mặc định cho xe trong bài.
3. [Godot 4.5: Physics interpolation introduction](https://docs.godotengine.org/en/4.5/tutorials/physics/interpolation/physics_interpolation_introduction.html). Tham khảo phân biệt tick vật lý với frame hiển thị và giới hạn khi dự đoán chuyển động.
4. [Godot 4.5: MultiplayerSynchronizer](https://docs.godotengine.org/en/4.5/classes/class_multiplayersynchronizer.html). Tham khảo phạm vi đồng bộ thuộc tính từ thẩm quyền, không đồng nhất nó với bộ ngoại suy có ngân sách riêng.
5. [MDN: Window.requestAnimationFrame](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame). Tham khảo timestamp và nhịp callback hiển thị; không dùng timestamp đó như thời gian nguồn chưa ánh xạ.
6. [W3C: High Resolution Time](https://www.w3.org/TR/hr-time-3/). Tham khảo đồng hồ đơn điệu, mốc thời gian và giới hạn so sánh giữa các clock; bản công bố đã xem là Working Draft.
