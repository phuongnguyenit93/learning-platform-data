# Xử lý vật cản, clipping và che khuất nhân vật

> **Trọng tâm bài học:** Tách ba việc dễ bị gọi chung là “camera bị vướng”: bảo vệ thể tích vùng gần camera, giữ nhân vật trong miền nhìn và khôi phục khả năng quan sát khi bị che. **Nguyên tắc cốt lõi:** Hình học hợp lệ là điều kiện cứng; damping, khoảng cách bố cục và làm mờ chỉ được áp khi không phá điều kiện đó, còn trường hợp không có nghiệm phải trả về một nhánh dự phòng được kiểm tra.

## Mục tiêu học tập

- Phân biệt camera xuyên vật cản, near-plane clipping và nhân vật bị che dù vị trí camera hợp lệ.
- Giải thích vì sao một tia từ nhân vật tới camera không đại diện đủ cho thể tích vùng gần camera.
- Tính khoảng lùi an toàn bằng một phép quét có thể tích trong mô hình vật cản hình cầu.
- Xử lý thu tay đòn, nới tay đòn, điểm đầu nằm trong vật cản và khoảng cách quá gần bằng những nhánh riêng.
- Chọn chính sách trong suốt, chuyển góc nhìn hoặc dấu chỉ báo mà không làm thay đổi luật va chạm của nhân vật.
- Thiết kế phép thử và bản ghi có thể chỉ ra lỗi thuộc hình học, dữ liệu truy vấn, thời gian cập nhật hay chính sách hiển thị.

Trong một trò chơi khám phá khu vườn, nhân vật vẫn đi đúng đường nhưng người chơi chỉ thấy mặt sau của một bụi cây. Xoay camera sang bên có thể làm nhân vật xuất hiện trở lại, song cũng có thể đưa điểm nhìn xuyên qua bức tường bên cạnh. Kéo camera thật gần tránh được bức tường, nhưng lần này mặt phẳng cắt gần lại cắt mất phần đầu nhân vật. Cả ba biểu hiện đều có thể được mô tả bằng câu “camera bị vướng”, trong khi chúng đòi hỏi ba phép kiểm tra khác nhau.

Bài này xây dựng một bộ giải camera góc nhìn thứ ba cho cảnh khám phá không bạo lực. Trọng tâm là giữ hình học vùng gần camera ngoài vật cản, duy trì khả năng quan sát nhân vật và xử lý có chủ đích khi không tồn tại góc nhìn thỏa mãn mọi mong muốn. Các công thức, số liệu khu vườn và chương trình JavaScript bên dưới là mô hình học tập tự chứa, không phải thuật toán nội bộ của một engine.

## 1. Bối cảnh và điều kiện chuẩn bị

Kiến thức cần có là vector ba chiều, tích vô hướng, độ dài vector, vòng lặp cập nhật và khái niệm mặt phẳng cắt gần của camera phối cảnh. Không cần biết shader để chạy ví dụ số học. Khi chuyển sang engine, cần hiểu thêm collision layer, trigger, thứ tự cập nhật transform và cách engine đồng bộ thế giới vật lý với dữ liệu hiển thị.

Đơn vị của bài là mét cho khoảng cách, giây cho thời gian và radian khi đưa góc vào hàm lượng giác. Camera có thể nhìn theo trục khác nhau giữa các engine; ví dụ chỉ dùng vector từ điểm neo tới vị trí mong muốn, không ngầm coi một trục cục bộ nào là trục tiến chung cho mọi hệ.

## 2. Ba hợp đồng phải kiểm tra độc lập

### 2.1. Điểm nhìn hợp lệ không đồng nghĩa nhìn thấy nhân vật

Gọi điểm neo trên thân nhân vật là \(A\), vị trí camera mong muốn là \(D\), vị trí camera được chấp nhận là \(C\). Điểm neo thường đặt ở vùng ngực hoặc vai để ổn định bố cục; nó không nhất thiết là gốc transform hay vị trí bàn chân.

Ba hợp đồng có thể viết như sau:

| Hợp đồng | Câu hỏi cần trả lời | Ví dụ thất bại | Hướng xử lý chính |
|---|---|---|---|
| Thể tích camera | Vùng bảo vệ gần camera có giao vật cản không? | Mép khung hình xuyên tường dù tia tâm không trúng | Shape cast, overlap, thay vị trí camera |
| Miền nhìn hợp lệ | Phần quan trọng của nhân vật có ở trước near plane và trong khung không? | Camera quá gần nên đầu bị cắt hoặc chân ra ngoài khung | Bố cục, khoảng cách, điểm neo, giới hạn khoảng cách hoặc chế độ khác |
| Khả năng quan sát | Các mẫu quan trọng trên nhân vật có bị vật thể khác che không? | Camera nằm ngoài tường nhưng mái hiên nằm giữa camera và đầu | Đổi vị trí, tìm ứng viên, làm mờ được phép, chỉ báo |

Không dùng một biến `blocked` để thay thế cả ba. Một bản ghi tốt có thể cho biết `bodyClear=true`, `headVisible=false`, `nearPlaneClear=true`. Nhờ đó, nhóm nội dung không tăng bán kính camera chỉ để chữa một mái hiên che mặt.

### 2.2. “Clipping” có ít nhất hai nghĩa trong cuộc trao đổi

Khi người kiểm thử nói camera clipping qua tường, họ thường đang nói thể tích vùng gần camera đi vào hình học. Còn clipping trong pipeline dựng hình là loại bỏ hình học nằm ngoài thể tích nhìn, gồm phần ở trước near plane. Thuật toán va chạm camera không tự sửa mọi vấn đề thuộc phép chiếu.

Giảm khoảng cách near có thể làm phần hình học rất gần xuất hiện trở lại, nhưng không đưa điểm nhìn ra khỏi một bức tường. Với một số cấu hình depth buffer, việc đẩy near quá gần còn gây bất lợi cho độ chính xác độ sâu. Không đưa ra một giá trị near chung cho mọi game: hãy chọn theo tỷ lệ cảnh và kiểm tra cả chất lượng độ sâu. Tài liệu [Camera3D của Godot](https://docs.godotengine.org/en/stable/classes/class_camera3d.html) mô tả riêng các thuộc tính near, far và phép chiếu; chúng không phải các thuộc tính chống xuyên vật cản.

### 2.3. Camera không phải nhân vật vật lý thứ hai

Khi camera bị ép lại bởi hành lang, nhân vật không nên bị đẩy khỏi đường đi chỉ để cứu bố cục. Hệ thống điều khiển nhân vật chịu trách nhiệm cho luật di chuyển. Bộ giải camera nhận trạng thái nhân vật, cảnh và ý định nhìn rồi đề xuất cách trình bày trạng thái đó.

Một ngoại lệ có thể là trò chơi thiết kế tương tác xoay cả nhân vật theo hướng nhìn. Dù vậy, ràng buộc đó phải được mô tả công khai trong luật điều khiển. Không để một phép sửa camera sau cùng âm thầm dịch chuyển nhân vật, vì điều đó làm người chơi không thể đoán được kết quả của thao tác.

## 3. Xác định vật nào thật sự được phép cản camera

### 3.1. Hình học nhìn thấy và hình học truy vấn là hai dữ liệu khác nhau

Một giàn cây có thể được vẽ bằng hàng nghìn lá nhưng chỉ có vài proxy va chạm. Ngược lại, một khối collision vô hình dùng để chặn nhân vật có thể không nên đẩy camera vào sát lưng. Đừng cho rằng “render mesh có ở đó” tức là shape cast sẽ trúng, hoặc “có collider” tức là vật đó cần cản camera.

Thiết lập ít nhất các nhóm ý nghĩa:

- `CameraSolid`: tường, trụ, địa hình và cấu trúc cần bảo vệ điểm nhìn.
- `CameraVisibility`: vật thể có thể che các mẫu nhân vật; có thể trùng hoặc khác `CameraSolid`.
- `CameraFadeable`: tập con được mỹ thuật và thiết kế cho phép làm mờ ở góc nhìn hiện tại.
- `PlayerSelf`: collider của nhân vật đang được camera theo dõi, thường được loại khỏi phép quét tay đòn.
- `TriggerOnly`: vùng kích hoạt không đại diện bề mặt chắn; chỉ đưa vào nếu có ý nghĩa camera rõ ràng.

Các tên trên là quy ước của bài, không phải layer mặc định của engine. Một vật có thể thuộc nhiều nhóm. Cần ghi rõ việc lọc trigger và đối tượng tự thân thay vì dựa vào mặc định toàn cục mà dự án khác có thể thay đổi.

### 3.2. Proxy phải bảo thủ theo mục tiêu cụ thể

Một proxy nhỏ hơn tường có thể bỏ sót va chạm; một proxy quá lớn có thể đẩy camera vô cớ. Trong nguyên mẫu, sự bảo thủ hợp lý giúp tránh thấy xuyên thế giới. Trong sản phẩm, proxy cần đủ sát ở các đường đi quan trọng để không biến mọi khe hẹp thành tình huống camera áp sát.

Ví dụ số học dùng hình cầu cho cả proxy vật cản và vùng bảo vệ camera. Quét một hình cầu qua một hình cầu khác có nghiệm đơn giản và chính xác trong mô hình này. Nó không mô phỏng chính xác lỗ cửa, góc tường lõm hay mặt lưới một phía. Khi chuyển sang cảnh thật, thay lớp truy vấn bằng shape cast của engine và giữ nguyên hợp đồng đầu vào, đầu ra, trạng thái ngoại lệ.

Chú ý mặt một phía: một mesh nhìn được từ phía trước nhưng không truy vấn được từ phía sau có thể tạo cảm giác camera lọt ra ngoài cảnh khi người chơi quay vòng. Cần thử từ cả hai phía hoặc sử dụng proxy kín phù hợp, không chữa lỗi dữ liệu này bằng cách tăng damping.

## 4. Từ tia tâm tới vùng bảo vệ near plane

### 4.1. Vì sao raycast thường chưa đủ?

Một raycast chỉ kiểm tra đường có bề dày bằng không. Tia từ \(A\) tới \(D\) có thể đi cạnh một cột, trong khi góc phải near plane đã cắt vào cột đó. Tương tự, kiểm tra riêng điểm camera chỉ xác nhận tâm nằm ngoài vật cản, không xác nhận vùng hình ảnh ở gần mắt nhìn.

Ta cần một hình bảo vệ. Lựa chọn thường gặp là hình cầu, hộp gần với near plane hoặc hình chóp ngắn biểu diễn mắt nhìn và near plane. Hình cầu không phụ thuộc hướng nên dễ tính và ít lỗi khi xoay, đổi lại có thể quá bảo thủ ở hai bên hoặc phía sau camera.

Tài liệu [spring arm của Godot](https://docs.godotengine.org/en/stable/tutorials/3d/spring_arm.html) trình bày phép quét hình và trường hợp camera là con trực tiếp để dùng hình đại diện near plane. Đây là một lý do phải kiểm tra cấu trúc node thật, không chỉ nhìn thấy một node mang tên SpringArm trong cây cảnh.

### 4.2. Tính bán kính bao từ thông số ống kính

Với camera phối cảnh đối xứng, khoảng near là \(n>0\), FOV dọc là \(\theta\), tỷ lệ khung là \(a=\text{width}/\text{height}\), nửa chiều cao và nửa chiều rộng near plane là:

\[
h=n\tan(\theta/2),\qquad w=ah.
\]

Khoảng cách từ tâm camera đến góc near plane là:

\[
r_{near}=\sqrt{n^2+h^2+w^2}.
\]

Một hình cầu đặt tại camera với bán kính ít nhất \(r_{near}\) bao được camera và near plane trong giả định trên. Đây là suy luận hình học của bài. Nó không bao toàn bộ thể tích nhìn tới far plane, và không cần làm vậy: hình học ở xa nằm trong frustum là thứ camera cần nhìn, không phải thứ phải đẩy camera ra xa.

Với \(n=0,10\), \(\theta=60^\circ\), \(a=16/9\), ta có \(h\approx0,05774\), \(w\approx0,10264\), \(r_{near}\approx0,15449\) m. Ví dụ chọn `cameraRadius=0.20` m và thêm `skin=0.05` m. Bán kính dùng trong truy vấn là `0.25` m; không cộng skin vào vị trí lần nữa nếu API của bạn đã làm việc đó theo cùng định nghĩa.

Đừng áp công thức này nguyên xi cho camera orthographic, frustum lệch hoặc camera có lens shift. Khi đó, lấy các đỉnh thực của vùng gần từ ma trận chiếu rồi xây hình bao phù hợp. Đổi FOV, near hoặc tỷ lệ khung phải làm mới hình bảo vệ; kiểm tra được khung 16:9 không suy ra an toàn trên màn hình siêu rộng.

### 4.3. Skin và khoảng lùi dọc tia không phải một đại lượng

Trong ví dụ có hai lớp đệm nhỏ nhưng khác chức năng:

| Tham số | Đơn vị | Ý nghĩa |
|---|---|---|
| `cameraRadius` | m | Bán kính hình bảo vệ cơ sở quanh camera |
| `skin` | m | Nới hình bảo vệ trong phép giao để tránh đặt sát proxy |
| `stopEpsilon` | m | Lùi thêm dọc tay đòn khỏi thời điểm tiếp xúc tính được |

`stopEpsilon` không thay được `cameraRadius`: lùi một tâm điểm khỏi tia trúng không bảo vệ được góc near plane ở bên cạnh. `skin` cũng không phải thời gian debounce. Các giá trị cần có tên đơn vị để người sau không vô tình truyền mili giây vào tham số khoảng cách.

## 5. Bộ giải thu tay đòn an toàn

### 5.1. Hợp đồng đầu vào, đầu ra

Đầu vào của một lần giải gồm điểm neo hiện tại, vị trí camera lý tưởng do bộ điều khiển góc nhìn tạo ra, ảnh chụp cảnh truy vấn, trạng thái chiều dài đã chấp nhận ở lần trước và `dt`.

Đầu ra không chỉ là một vector. Cần tối thiểu:

- Trạng thái có thể chấp nhận vị trí hay cần chuyển sang phương án dự phòng.
- Vị trí được chấp nhận khi trạng thái cho phép sử dụng.
- Chiều dài an toàn tối đa tìm được và chiều dài thực dùng sau chính sách nới tay đòn.
- Vật cản đầu tiên và lý do không thể có bố cục mong muốn.

Không có lời hứa “luôn tìm được camera đẹp”. Nếu nhân vật chui vào hốc quá nhỏ, một thuật toán chỉ thu tay đòn có thể không còn khoảng cách đọc được hình dáng. Kết quả đúng khi đó là báo không thỏa điều kiện, không phải đẩy camera xuyên tường để giữ một khoảng cách tối thiểu tùy tiện.

### 5.2. Nghiệm giao trong mô hình hình cầu

Đặt \(L=\|D-A\|\), \(u=(D-A)/L\). Một tâm camera ứng viên có dạng:

\[
C(s)=A+su,\qquad 0\le s\le L.
\]

Vật cản thứ \(i\) có tâm \(O_i\), bán kính \(R_i\). Hình camera bán kính \(r\) chạm vật cản khi:

\[
\|A+su-O_i\|^2=(R_i+r)^2.
\]

Gọi \(m=A-O_i\), \(b=m\cdot u\), \(c=m\cdot m-(R_i+r)^2\). Vì \(u\) chuẩn hóa, phương trình theo khoảng cách \(s\) là:

\[
s^2+2bs+c=0,\qquad \Delta=b^2-c.
\]

Nếu \(c\le0\), điểm đầu đã nằm trong hoặc trên hình mở rộng. Phải xử lý overlap trước, không coi đây là một lần quét bắt đầu từ không gian tự do. Nếu không overlap và \(\Delta<0\), đường thẳng không cắt hình cầu. Nếu có nghiệm, nghiệm vào đầu tiên là \(s_{in}=-b-\sqrt{\Delta}\). Chỉ nhận nghiệm thuộc đoạn \([0,L]\).

Lấy nghiệm nhỏ nhất của tất cả vật cản hợp lệ, không tin thứ tự danh sách là thứ tự khoảng cách. Chiều dài an toàn là:

\[
L_{safe}=\max(0,s_{first}-\varepsilon),
\]

nếu có vật cản; nếu không thì \(L_{safe}=L\). Trong code, \(r=\text{cameraRadius}+\text{skin}\), \(\varepsilon=\text{stopEpsilon}\). Trường hợp tiếp tuyến được coi là có tiếp xúc, một quyết định bảo thủ để tránh nhấp nháy ở rìa cột.

### 5.3. Thu ngay, nới có kiểm soát

Nếu vật cản mới yêu cầu tay đòn giảm từ 6 m xuống 2,24 m, kéo dài việc thu trong nhiều frame có thể giữ camera trong vật cản. Vì vậy bước an toàn phải thắng damping: chặn chiều dài đang dùng không vượt quá `safeLength` ở cùng lần cập nhật.

Khi vật cản biến mất, nới dần giúp camera không bật ra đột ngột. Với hằng số tốc độ \(k\) có đơn vị \(s^{-1}\), dùng:

\[
\alpha=1-e^{-k\Delta t},\qquad
L_{new}=L_{old}+(L_{safe}-L_{old})\alpha.
\]

Công thức này có nghiệm nhất quán theo cách chia thời gian khi đích giữ nguyên. Nếu cảnh hoặc điểm neo thay đổi, các lần lấy mẫu khác nhau vẫn có thể cho kết quả khác; không gọi cả hệ camera là hoàn toàn độc lập frame rate chỉ vì một công thức damping có dạng mũ.

Một thời gian chờ ngắn trước khi nới có thể giảm ra-vào liên tục ở rìa vật cản. Nó không được trì hoãn phản ứng thu. Bản demo giữ phần này ở mức chính sách mở rộng, không ngầm quảng cáo rằng đã hiện thực đủ hysteresis.

### 5.4. Khoảng cách đọc được là mục tiêu mềm, không phải giấy phép xuyên vật thể

Giả sử muốn camera cách điểm neo ít nhất `minReadable=1.0` m. Nếu chỉ còn `safeLength=0.6` m, câu lệnh `length = max(safeLength, minReadable)` là sai: nó cố đặt camera ở một vị trí đã biết không an toàn.

Thay vào đó trả trạng thái `fallback-too-close`, không cung cấp vị trí có thể dùng trực tiếp. Một lớp chính sách khác có thể thử góc ứng viên, chuyển camera khu vực, làm mờ có kiểm soát hoặc dùng chế độ cận cảnh đã thiết kế. Nó phải tự kiểm tra phương án mới; không có phương án nào được miễn kiểm tra vì mang tên fallback.

## 6. Minh họa luồng xử lý và giới hạn của nó

```mermaid
flowchart TD
    A["Ảnh chụp transform và cảnh hiện tại"] --> B["Tính điểm neo và camera lý tưởng"]
    B --> C["Lọc vật cản và kiểm tra overlap đầu đoạn"]
    C --> D{"Điểm đầu hợp lệ?"}
    D -- "Không" --> E["Báo cần phương án dự phòng"]
    D -- "Có" --> F["Quét hình, lấy hit gần nhất"]
    F --> G["Thu ngay hoặc nới có damping"]
    G --> H{"Đủ khoảng cách đọc được?"}
    H -- "Không" --> E
    H -- "Có" --> I["Chốt vị trí và kiểm tra quan sát"]
    I --> J["Chính sách bố cục, làm mờ hoặc chỉ báo"]
    J --> K["Hiển thị và ghi chẩn đoán"]
```

Sơ đồ có hai loại thất bại khác nhau. Điểm đầu không hợp lệ nghĩa là phép chứng minh “đoạn từ neo tới camera không giao vật cản” không có tiền đề. Khoảng cách đọc được không đủ nghĩa là hình học có thể cho một vị trí ngắn hơn, nhưng bố cục của chế độ hiện tại không đáp ứng yêu cầu sản phẩm.

Ví dụ chỉ tìm vị trí trên một tay đòn. Nó không tìm đường vòng qua góc tường. Khi đổi góc nhìn, code giải trực tiếp trên hướng mới rồi chốt vị trí của frame đó; nó không chứng minh đoạn nối từ vị trí camera frame trước tới frame sau là không giao cảnh. Nếu muốn thêm chuyển động trượt hoặc nội suy vị trí ba chiều, phải quét lại chuyển động đó. Nội suy giữa hai điểm đều an toàn có thể đi xuyên vật cản nằm giữa chúng.

## 7. Ví dụ hoàn chỉnh: camera khám phá khu vườn

### 7.1. Bối cảnh và kết quả mong đợi

Nhân vật đi xem các chậu cây. Điểm neo tại `(0, 1, 0)`, camera lý tưởng ở `(0, 1, 6)`. Một khối cây tròn có proxy tâm `(0, 1, 3)`, bán kính `0.5` m. Hình camera mở rộng có bán kính `0.25` m, nên tâm camera chạm proxy mở rộng tại `3 - 0.5 - 0.25 = 2.25` m. Lùi thêm `0.01` m cho kết quả `2.24` m.

Tập đầu vào cố tình bao gồm collider nhân vật và một vùng trigger ở gần neo. Chúng không được phép ép camera về sát nhân vật. Một vật cản xa hơn được đặt trước vật cản gần trong mảng để chứng minh thuật toán tìm hit gần nhất thay vì lấy phần tử đầu.

Đầu ra của chương trình là ba dòng khoảng cách và tổng số kiểm tra. Các nhánh ngoại lệ được kiểm thử bằng mã; chương trình không mở cửa sổ, không chạy GPU và không đại diện phép thử mắt nhìn trong engine.

### 7.2. Mã nguồn đầy đủ

Chạy bằng Node.js: lưu toàn bộ khối dưới đây vào một tệp JavaScript rồi chạy `node ten-tep.js`. Không cần thư viện ngoài. `require` sử dụng mô-đun assert tích hợp. Tất cả đầu vào giả lập đều được tạo trong cùng ví dụ.

```javascript
"use strict";
const assert = require("node:assert/strict");

const add = (a, b) => a.map((x, i) => x + b[i]);
const sub = (a, b) => a.map((x, i) => x - b[i]);
const mul = (a, s) => a.map(x => x * s);
const dot = (a, b) => a.reduce((s, x, i) => s + x * b[i], 0);
const norm = a => Math.hypot(...a);
const finiteVector = v => Array.isArray(v) && v.length === 3 &&
  v.every(Number.isFinite);

function requireVector(v, name) {
  if (!finiteVector(v)) throw new TypeError(name + " must be a finite vec3");
}
function requireNonnegative(x, name) {
  if (!Number.isFinite(x) || x < 0) {
    throw new RangeError(name + " must be finite and nonnegative");
  }
}
function nearEnvelope(near, verticalFov, aspect) {
  if (!(near > 0 && Number.isFinite(near)) ||
      !(verticalFov > 0 && verticalFov < Math.PI) ||
      !(aspect > 0 && Number.isFinite(aspect))) {
    throw new RangeError("invalid perspective lens");
  }
  const h = near * Math.tan(verticalFov / 2);
  const result = Math.hypot(near, h, h * aspect);
  if (!Number.isFinite(result)) throw new RangeError("lens overflow");
  return result;
}

// Obstacles are closed spheres. We reserve layer bit 1 for CameraSolid.
function blockingSpheres(obstacles, cfg) {
  if (!Array.isArray(obstacles)) throw new TypeError("obstacles must be array");
  const selected = [];
  for (const o of obstacles) {
    if (!o || typeof o.id !== "string") throw new TypeError("invalid obstacle id");
    if (!Number.isInteger(o.layer) || o.layer < 0 || o.layer > 0x7fffffff) {
      throw new RangeError("invalid layer bits");
    }
    requireVector(o.center, "obstacle center");
    requireNonnegative(o.radius, "obstacle radius");
    if (o.id === cfg.ignoreId || o.trigger || (o.layer & cfg.mask) === 0) continue;
    selected.push(o);
  }
  return selected;
}

// Direction is normalized, distance is in world units.
// null means no first contact on [0, maxDistance].
function firstContact(origin, direction, maxDistance, center, radius) {
  const m = sub(origin, center);
  const c = dot(m, m) - radius * radius;
  if (c <= 0) return 0; // caller handles initial overlap separately
  const b = dot(m, direction);
  const disc = b * b - c;
  if (disc < 0) return null;
  const enter = -b - Math.sqrt(disc);
  if (enter < 0 || enter > maxDistance) return null;
  return enter;
}

function solveCamera(anchor, desired, previousLength, dt, obstacles, cfg) {
  requireVector(anchor, "anchor");
  requireVector(desired, "desired");
  for (const key of ["cameraRadius", "skin", "stopEpsilon", "minReadable", "releaseRate"]) {
    requireNonnegative(cfg[key], key);
  }
  requireNonnegative(dt, "dt");
  if (previousLength !== null) requireNonnegative(previousLength, "previousLength");
  if (!Number.isInteger(cfg.mask) || cfg.mask < 0 || cfg.mask > 0x7fffffff) {
    throw new RangeError("invalid query mask");
  }
  const solids = blockingSpheres(obstacles, cfg);
  const radius = cfg.cameraRadius + cfg.skin;
  const delta = sub(desired, anchor);
  const wantedLength = norm(delta);
  if (!Number.isFinite(radius) || !Number.isFinite(wantedLength)) {
    throw new RangeError("scene scale overflow");
  }
  const overlapping = solids.filter(o =>
    norm(sub(anchor, o.center)) <= o.radius + radius);
  if (overlapping.length) {
    return { status: "fallback-origin-overlap", position: null,
      length: null, safeLength: null, blocker: overlapping[0].id };
  }
  if (wantedLength <= 1e-9) {
    return { status: "fallback-degenerate-arm", position: null,
      length: null, safeLength: 0, blocker: null };
  }
  const direction = mul(delta, 1 / wantedLength);
  let first = wantedLength;
  let blocker = null;
  for (const o of solids) {
    const hit = firstContact(anchor, direction, wantedLength, o.center,
      o.radius + radius);
    if (hit !== null && (blocker === null || hit < first)) {
      first = hit;
      blocker = o.id;
    }
  }
  const safeLength = blocker === null ? wantedLength :
    Math.max(0, first - cfg.stopEpsilon);
  const prior = previousLength === null ? safeLength :
    Math.min(previousLength, safeLength);
  // Any required inward correction is immediate. Only outward release is damped.
  const alpha = -Math.expm1(-cfg.releaseRate * dt);
  const length = Math.min(safeLength, prior + (safeLength - prior) * alpha);
  if (length < cfg.minReadable) {
    return { status: "fallback-too-close", position: null,
      length, safeLength, blocker };
  }
  return { status: "ok", position: add(anchor, mul(direction, length)),
    length, safeLength, blocker };
}

const cfg = Object.freeze({ cameraRadius: 0.20, skin: 0.05,
  stopEpsilon: 0.01, minReadable: 1.0, releaseRate: 4,
  mask: 1, ignoreId: "player" });
const anchor = [0, 1, 0];
const desired = [0, 1, 6];
const sphere = (id, z, radius = 0.5) =>
  ({ id, center: [0, 1, z], radius, layer: 1, trigger: false });
const player = { ...sphere("player", 0, 0.4) };
const trigger = { ...sphere("flower-zone", 0, 0.5), trigger: true };
const wrongLayer = { ...sphere("decor-only", 0, 0.7), layer: 2 };
const shrub = sphere("shrub", 3);
const farther = sphere("farther", 5);
let checks = 0;
function check(condition, message) {
  checks++;
  assert.ok(condition, message);
}
function close(actual, expected, message, eps = 1e-9) {
  check(Math.abs(actual - expected) <= eps, message);
}
function rejects(fn, message) {
  checks++;
  assert.throws(fn, undefined, message);
}
function clearAt(position, obs, radius) {
  return norm(sub(position, obs.center)) > obs.radius + radius;
}

close(nearEnvelope(0.1, Math.PI / 3, 16 / 9),
  Math.sqrt(0.01 + (0.1 * Math.tan(Math.PI / 6)) ** 2 * (1 + (16 / 9) ** 2)),
  "near envelope formula");
check(nearEnvelope(0.1, Math.PI / 3, 21 / 9) >
  nearEnvelope(0.1, Math.PI / 3, 16 / 9), "wide screen needs larger envelope");
const free = solveCamera(anchor, desired, null, 1 / 60, [], cfg);
check(free.status === "ok", "empty scene");
close(free.length, 6, "ideal length");
const blocked = solveCamera(anchor, desired, 6, 1 / 60,
  [farther, player, trigger, wrongLayer, shrub], cfg);
check(blocked.status === "ok", "blocked but readable");
check(blocked.blocker === "shrub", "nearest hit wins despite order");
close(blocked.length, 2.24, "immediate inward correction");
close(blocked.position[2], 2.24, "world position");
check(clearAt(blocked.position, shrub, 0.25), "camera envelope outside shrub");
const reordered = solveCamera(anchor, desired, 6, 1 / 60,
  [shrub, farther], cfg);
close(reordered.length, blocked.length, "order does not change length");
const released = solveCamera(anchor, desired, blocked.length, 0.25, [], cfg);
close(released.length, 6 - (6 - 2.24) * Math.exp(-1), "release distance");
let partitioned = blocked.length;
for (let i = 0; i < 25; i++) {
  partitioned = solveCamera(anchor, desired, partitioned, 0.01, [], cfg).length;
}
close(partitioned, released.length, "same fixed target, same total time");
const shrinkWithZeroDt = solveCamera(anchor, desired, 6, 0, [shrub], cfg);
close(shrinkWithZeroDt.length, 2.24, "safety wins even when dt is zero");
const freezeRelease = solveCamera(anchor, desired, 2.24, 0, [], cfg);
close(freezeRelease.length, 2.24, "no outward release at zero dt");
const overlap = solveCamera(anchor, desired, 6, 1 / 60,
  [sphere("bad-spawn", 0, 0.5)], cfg);
check(overlap.status === "fallback-origin-overlap", "initial overlap explicit");
check(overlap.position === null, "no fake safe position on initial overlap");
const tooClose = solveCamera(anchor, desired, 6, 1 / 60,
  [sphere("near-bush", 1.3, 0.5)], cfg);
check(tooClose.status === "fallback-too-close", "readability conflict explicit");
close(tooClose.safeLength, 0.54, "do not clamp out through obstacle");
check(tooClose.position === null, "caller must select tested fallback");
const degenerate = solveCamera(anchor, anchor, null, 1 / 60, [], cfg);
check(degenerate.status === "fallback-degenerate-arm", "zero-length arm");
const behind = solveCamera(anchor, desired, 6, 1 / 60,
  [sphere("behind", -3)], cfg);
close(behind.length, 6, "obstacle behind anchor ignored geometrically");
const beyond = solveCamera(anchor, desired, 6, 1 / 60,
  [sphere("beyond", 8)], cfg);
close(beyond.length, 6, "obstacle beyond arm ignored");
const tangent = { id: "tangent", center: [0.75, 1, 3], radius: 0.5,
  layer: 1, trigger: false };
const tangentResult = solveCamera(anchor, desired, 6, 1 / 60, [tangent], cfg);
close(tangentResult.length, 2.99, "tangent treated conservatively");
rejects(() => solveCamera(anchor, desired, 6, -1, [], cfg), "negative dt");
rejects(() => solveCamera([NaN, 1, 0], desired, 6, 0.1, [], cfg), "invalid vector");
rejects(() => solveCamera(anchor, desired, 6, 0.1, [],
  { ...cfg, skin: -0.01 }), "negative skin");
rejects(() => nearEnvelope(0.1, Math.PI, 1), "invalid FOV");
// Repeatable sweep across many distances; sample the accepted segment as an
// additional diagnostic. The analytic first-contact equation is the actual rule.
for (let i = 0; i < 200; i++) {
  const obstacle = sphere("sweep-" + i, 2 + i * 0.01, 0.3);
  const result = solveCamera(anchor, desired, 6, 1 / 60, [obstacle], cfg);
  check(result.status === "ok", "sweep case readable");
  close(result.length, obstacle.center[2] - 0.3 - 0.25 - 0.01,
    "sweep exact first hit");
  for (let j = 0; j <= 10; j++) {
    const p = add(anchor, mul(sub(result.position, anchor), j / 10));
    check(clearAt(p, obstacle, 0.25), "accepted segment sample clear");
  }
}
console.log("free=" + free.length.toFixed(3));
console.log("blocked=" + blocked.length.toFixed(3));
console.log("released=" + released.length.toFixed(3));
console.log("checks=" + checks);
```

Kết quả khi chạy nguyên khối mã trên:

```text
free=6.000
blocked=2.240
released=4.617
checks=2627
```

Con số kiểm tra gồm các ca riêng và 200 cấu hình khoảng cách với lấy mẫu đoạn đã chấp nhận. Đây không phải 2.627 cảnh engine hay 2.627 phép đo GPU. Việc kiểm tra góc near plane trong chương trình là tính hình bao, chưa phải kiểm tra ảnh render.

### 7.3. Cách đọc chương trình mà không đánh đồng với engine

`firstContact` nhận hướng đã chuẩn hóa nên nghiệm trả về có đơn vị mét. Nếu truyền vector chưa chuẩn hóa, công thức hệ số đầu bằng 1 không còn đúng. Đó là hợp đồng nội bộ của hàm; `solveCamera` là lối vào công khai chịu trách nhiệm tạo hướng hợp lệ.

`blockingSpheres` lọc dữ liệu có chủ đích nhưng vẫn kiểm tra hình dạng dữ liệu của các phần tử. Một collider bị loại khỏi phép quét không phải lý do để chấp nhận toàn bộ dữ liệu hỏng đi qua chương trình. Trong engine, chính sách validation có thể khác, nhưng phải rõ lỗi nào là cảnh trống và lỗi nào là snapshot không dùng được.

Phép quét xét toàn bộ đoạn từ neo tới camera. Trong mô hình này, nó bảo vệ cả tay đòn, bảo thủ hơn yêu cầu chỉ bảo vệ điểm cuối. Lợi ích là không đặt camera ở phía bên kia một vật cản kín rồi vẫn tuyên bố đã giải xong. Nhược điểm là một vật cản nhỏ gần neo có thể buộc co rất mạnh dù một vị trí lệch bên cạnh tốt hơn.

Khi phát hiện overlap tại neo, demo không thử lấy nghiệm thoát ra của hình cầu rồi tiếp tục qua tường. Làm vậy sẽ phá giả định rằng tay đòn bắt đầu trong miền tự do. Có thể xây một thuật toán phục hồi riêng, nhưng nó phải xác minh vị trí phục hồi và ý nghĩa quan sát, không chỉ chọn nghiệm dương còn lại.

Trạng thái `previousLength=null` được dùng khi chưa có lịch sử hoặc sau một lần reset có chủ đích; bộ giải chốt ngay chiều dài an toàn hiện tại. Khi đã có lịch sử, chiều dài có thể đang ngắn hơn cả `minReadable` do trạng thái bên ngoài. Khi đó nhánh fallback vẫn có thể xảy ra dù không còn vật cản, cho đến khi lớp điều phối reset hoặc chọn chính sách khôi phục. Không tái sử dụng mù trạng thái `null` hoặc `length` của nhánh thất bại.

Code không mô phỏng vật cản chuyển động liên tục trong một frame. Nó chỉ giải trên snapshot hiện tại. Cửa di chuyển nhanh, streaming cảnh, physics interpolation và camera interpolation cần được kiểm tra trong engine thật. Các vòng lấy mẫu trong kiểm thử chỉ hỗ trợ chẩn đoán; chúng không chứng minh an toàn cho hình học tùy ý hoặc chuyển động giữa hai snapshot.

### 7.4. Vì sao chọn thiết kế này và nghiệm thu ở đâu?

Bộ số liệu ở mục 7.1, toàn bộ mã tại 7.2 và bốn dòng đầu ra tạo thành một sản phẩm tự chứa: có thể tái lập phép quét camera cho khu vườn mà không cần asset hay engine. Bốn lựa chọn thiết kế quyết định cách diễn giải kết quả:

1. **Quét hình cầu mở rộng thay cho tia tâm.** Cộng bán kính proxy vật cản với bán kính camera và skin biến phép quét hai hình thành giao đường–hình cầu. Trong mô hình các proxy hình cầu, nghiệm đầu là chính xác; đổi lại, hình bảo vệ có thể quá lớn đối với một khe hẹp hoặc chưa đại diện đúng collider cảnh thật.
2. **Chọn hit gần nhất sau khi lọc, không lấy phần tử đầu.** Tách collider tự thân, trigger và layer không liên quan để chúng không làm co camera sai; đảo thứ tự vật xa/gần vẫn phải cho blocker là `shrub` và chiều dài `2.24` m. Cách này giúp phép thử phân biệt lỗi danh sách truy vấn với lỗi hình học.
3. **Thu ngay nhưng chỉ nới theo thời gian.** Nhánh clamp giữ chiều dài không vượt `safeLength`, kể cả `dt=0`; hàm mũ chỉ điều khiển việc hồi từ `2.24` m về `6` m. Vì vậy độ êm không được đổi lấy một frame xuyên vật cản, còn so sánh chia nhỏ thời gian chỉ có nghĩa khi đích và cảnh giữ nguyên.
4. **Trả trạng thái thay vì giả tạo một vị trí đẹp.** Với proxy ở `z=1.30`, khoảng an toàn chỉ còn `0.54` m, nhỏ hơn `minReadable=1.0`; kết quả phải là `fallback-too-close` và `position=null`. Điểm neo overlap hay tay đòn suy biến có trạng thái riêng, giúp lớp điều phối chọn camera khu vực hoặc chế độ khác mà không tiêu thụ nhầm một vector chưa được xác minh.

Ở đường bình thường, nghiệm thu gồm vị trí ngoài proxy mở rộng, đúng blocker và khoảng cách hồi khớp đầu ra đã in. Ở đường ngoại lệ, nghiệm thu là trạng thái có lý do và không cấp vị trí giả an toàn; lớp gọi không được lấy `null` làm gốc thế giới hoặc tiếp tục dùng vị trí cũ chưa kiểm tra. Bản demo hoàn tất **bộ giải thu tay đòn trong mô hình số học**, không hiện thực renderer, bộ tìm ứng viên, kiểm tra pixel che khuất hay shader làm mờ. Những phần quan sát ở mục 8 là hợp đồng tích hợp tiếp theo, không phải tính năng đã được bốn dòng đầu ra chứng minh.

## 8. Giữ nhân vật nhìn thấy: từ một tia tới chính sách hình ảnh

### 8.1. Đo quan sát bằng nhiều mẫu có ý nghĩa

Sau khi vị trí camera hợp lệ, kiểm tra các mẫu trên nhân vật: đầu, ngực, hông và một hoặc hai điểm đại diện chân tùy game. Đối với game khám phá đi cảnh, thấy chân và mép nền có thể quan trọng hơn thấy toàn bộ đầu. Đối với một tương tác đọc biển, vùng thao tác có thể là mẫu ưu tiên bổ sung.

Mỗi mẫu cần hai phép đánh giá tách biệt:

1. Chiếu lên màn hình để biết nó ở trước camera, trong miền clip và trong vùng bố cục cần thiết hay không.
2. Kiểm tra đường nhìn từ camera tới mẫu với tập vật cản quan sát đã xác định.

Một tia tới đầu không đại diện toàn bộ nhân vật. Năm tia rõ cũng không chứng minh toàn bộ silhouette không bị che. Hãy gọi kết quả là “tỷ lệ các mẫu quan trọng rõ” thay vì “phần trăm pixel nhân vật nhìn thấy”. Muốn đo pixel thực cần một kỹ thuật dựng hình khác, kèm độ trễ và chi phí riêng.

Có thể gán trọng số \(w_i\), tổng trọng số bằng 1, và điểm \(V=\sum_i w_i v_i\), với \(v_i\in\{0,1\}\) cho mẫu rõ và hợp lệ. Đây là một heuristic thiết kế. Nó không bảo đảm người chơi hiểu tình huống; cần xem lại bản ghi hình và thử với người chơi thực.

### 8.2. Tìm ứng viên trước khi xoay tự động liên tục

Nếu tay đòn rút quá ngắn hoặc mẫu ngực bị che lâu, thử một tập ứng viên nhỏ: lệch trái, lệch phải, nâng điểm neo hoặc camera khu vực được tác giả đặt. Với mỗi ứng viên, chạy lại kiểm tra hình học rồi mới đánh giá bố cục.

Không cộng một khoản phạt va chạm nhỏ vào điểm tổng rồi chọn ứng viên xuyên tường vì nó có bố cục đẹp hơn. Va chạm phải là điều kiện loại hoặc có trạng thái thất bại rõ; điểm thẩm mỹ chỉ so sánh những ứng viên đã hợp lệ.

Một điểm số đơn giản có thể kết hợp độ lệch khỏi ý định nhìn, độ thay đổi từ frame trước, mức che mẫu và độ gần nhân vật. Nhưng hãy giữ tính ổn định bằng việc chỉ đổi ứng viên khi ứng viên mới tốt hơn một ngưỡng đủ rõ trong một thời gian phù hợp. Thời gian giữ không được buộc camera ở lại một vị trí vừa trở nên không an toàn.

Không tự xoay mạnh ngay khi một cành lá lướt qua trước mặt. Đối với nhiều trò chơi, làm mờ cành lá là ít gây mất phương hướng hơn. Quyết định này thuộc thiết kế trải nghiệm, không phải điều hiển nhiên suy ra từ raycast.

### 8.3. Làm mờ vật thể: thay biểu diễn, không đổi thế giới

Vật thể được làm mờ vẫn có thể cản nhân vật và các hệ thống gameplay khác. Không disable collider chung chỉ để camera nhìn thấy nhân vật; điều đó có thể làm người chơi đi xuyên tường hoặc thay đổi kết quả tương tác.

Một triển khai có kiểm soát cần:

- Danh sách vật được phép làm mờ, không tự áp dụng với mọi vật cản.
- Dữ liệu riêng theo camera hoặc theo người chơi khi chơi chia màn hình.
- Cách khôi phục vật thể khi đổi camera, hủy nhân vật hoặc rời khu vực.
- Kiểm tra depth, shadow, outline và thứ tự trong suốt, không chỉ thay alpha.
- Giới hạn mức làm mờ để không tiết lộ thông tin mà game cố ý che.
- Thời gian vào, ra và hysteresis đủ ổn định nhưng không giấu lỗi hình học kéo dài.

Vật liệu transparent có thể phát sinh lỗi sắp xếp và chi phí overdraw. Dither hoặc cutout theo thiết kế có thể thích hợp hơn, nhưng cần thử trên pipeline và thiết bị mục tiêu. Không khẳng định một kỹ thuật rẻ hơn trong mọi cảnh nếu chưa đo.

### 8.4. Chỉ báo và silhouette không thay thế hoàn toàn góc nhìn

Một silhouette xuyên qua bụi cây có thể giúp nhận ra vị trí nhân vật. Nó không cho biết nền đáp có an toàn, lối đi nào phía trước hay vật thể nào đang tương tác được. Nếu game cần các thông tin đó, camera vẫn phải có phương án khôi phục quan sát hoặc bố trí lại cảnh.

Trong camera quá gần, có thể ẩn một phần mesh nhân vật ở góc nhìn của chính người chơi để tránh nhìn từ bên trong đầu. Chính sách này phải tách khỏi render của camera khác và không làm mất bóng, hiệu ứng hay phản hồi quan trọng ngoài ý muốn. Đây là cách xử lý biểu diễn đã thiết kế, không phải bằng chứng camera hiện tại không giao vật cản.

## 9. Tích hợp đúng thứ tự và xử lý trường hợp khó

### 9.1. Thứ tự cập nhật có thể tạo ra “rung va chạm” giả

Một chuỗi logic gợi ý là: nhận trạng thái chuyển động → chốt pose dùng để hiển thị nhân vật → tính điểm neo và camera lý tưởng → dùng snapshot truy vấn tương ứng → giải vật cản → đánh giá quan sát → chốt transform camera → dựng hình.

Engine có thể tách physics tick và render frame. Nếu nhân vật dùng pose nội suy nhưng collider vẫn ở physics tick trước, một phép quét hoàn toàn đúng trên dữ liệu cũ vẫn có thể cho hình ảnh giật. Hãy vẽ cả collider truy vấn lẫn mesh hiển thị trong bản ghi chẩn đoán trước khi điều chỉnh damping.

Nếu áp rung camera, offset điện ảnh hay head bob sau giải vật cản, các offset đó có thể đẩy vùng bảo vệ vào tường. Hoặc đưa offset vào vị trí lý tưởng trước lần giải cuối, hoặc chạy một bước bảo vệ sau hiệu ứng. Bài này không triển khai hệ rung; nó chỉ xác định thứ tự để các hệ khác không vô hiệu hóa kết quả hình học.

### 9.2. Điểm đầu overlap và một phép cast không báo hit

Không phải API sweep nào cũng báo vật mà hình bắt đầu đã nằm trong. Tài liệu [Physics.SphereCast của Unity](https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/physics/spherecast) nêu rõ giới hạn overlap ban đầu. Vì vậy cần truy vấn overlap thích hợp hoặc API có hợp đồng đã xác minh trước khi tin kết quả “không hit”.

Các nguyên nhân thường gặp gồm điểm neo đặt trong tường sau teleport, proxy camera lớn hơn khoảng hở xung quanh neo, world streaming làm collider xuất hiện bao quanh camera hoặc bộ lọc tự thân thiếu collider con.

Chính sách phục hồi có thể thử lại điểm neo đã thiết kế, camera khu vực hoặc một điểm an toàn được xác minh trong snapshot mới. Không giữ vị trí frame trước chỉ vì nó từng an toàn: nhân vật, tường hoặc thế giới đã có thể di chuyển. Đừng dùng một vòng đẩy ra không giới hạn; cần giới hạn số lần thử và báo thất bại có thể quan sát được.

### 9.3. Teleport, đổi khu vực và streaming

Khi teleport, lịch sử chiều dài và lịch sử ứng viên có thể không còn ý nghĩa. Reset có chủ đích rồi giải ở đích mới thường tốt hơn nội suy camera qua toàn bộ khoảng giữa hai khu vực. Nhưng reset không đồng nghĩa bỏ qua va chạm ở đích.

Khi nội dung chưa tải xong, “không có hit” có thể nghĩa là chưa có dữ liệu chứ không phải không gian tự do. Hệ điều phối cần biết trạng thái sẵn sàng của vùng camera. Một camera tạm trong vùng đã tải hoặc màn chuyển cảnh phù hợp có thể trung thực hơn việc cho người chơi thấy xuyên cảnh rồi sửa ở frame sau.

### 9.4. Nhiều vật cản và hành lang rất hẹp

Thu tay đòn xử lý được vật chắn trước camera trên cùng hướng, nhưng không thể tự tìm một hốc lệch bên. Một hành lang nhỏ hơn vùng bảo vệ có thể không có nghiệm cho chế độ camera hiện tại. Hãy xem đó là dữ kiện thiết kế: camera khác cho khu vực, tuyến đi rộng hơn, proxy camera phù hợp hơn hoặc cơ chế làm mờ có kiểm soát.

Không giảm bán kính về 0 chỉ để “qua được test”. Nếu bán kính ban đầu được chọn để bao near plane, việc bỏ nó làm mất hợp đồng đã đặt ra. Có thể thiết kế một chế độ near/FOV khác, nhưng phải tính lại hình bảo vệ và kiểm tra khả năng quan sát của chế độ đó.

### 9.5. Đổi FOV, màn hình và camera nhiều người

FOV lớn hơn hoặc khung rộng hơn làm góc near plane xa tâm hơn trong cùng cách giữ FOV dọc. Camera chia màn hình có tỷ lệ khác cửa sổ chính. Mỗi camera phải tính hình bảo vệ theo viewport của nó, không lấy số liệu từ độ phân giải toàn màn hình.

Một vật làm mờ cho người chơi A không nên tự biến mất khỏi góc nhìn B. Trạng thái visibility cục bộ và collision gameplay toàn cục phải tách nhau. Những kiểm thử một người ở màn hình đầy đủ không đủ để chốt hệ camera chia màn hình.

## 10. Ánh xạ sang engine mà không phụ thuộc tên tính năng

### 10.1. Với một spring arm có sẵn

Trong Godot, [SpringArm3D](https://docs.godotengine.org/en/stable/classes/class_springarm3d.html) cung cấp hình quét, collision mask, margin và danh sách đối tượng loại trừ. Kiểm tra hướng trục, chiều dài, hình đang dùng thật và collider nhân vật được loại trừ. Tên `margin` của node có hợp đồng riêng; không cộng thêm mọi loại đệm trong bài một cách máy móc.

Tài liệu [cấu trúc spring arm và camera](https://docs.godotengine.org/en/stable/tutorials/3d/spring_arm.html) phân biệt camera con trực tiếp với cấu trúc có node trung gian. Khi bạn thêm một pivot cho hiệu ứng, hãy kiểm tra xem hình truy vấn còn là hình camera hay đã trở về raycast. Không suy từ tên node rằng near plane đang được bảo vệ.

### 10.2. Với hệ camera có bộ xử lý vật cản riêng

Cinemachine 3.1 phân biệt [Decollider](https://docs.unity3d.com/Packages/com.unity.cinemachine@3.1/manual/CinemachineDecollider.html), dùng để đưa camera ra khỏi va chạm, và [Deoccluder](https://docs.unity3d.com/Packages/com.unity.cinemachine@3.1/manual/CinemachineDeoccluder.html), dùng để xử lý mục tiêu bị che. Sự phân biệt phù hợp với ba hợp đồng ở đầu bài: thoát vật thể không đồng nghĩa đã nhìn thấy nhân vật.

Không gắn đồng thời nhiều bộ giải mà không biết thứ tự. Bộ thứ nhất có thể chọn góc nhìn rõ, bộ thứ hai lại kéo vào góc tối, một script cuối frame kéo camera về vị trí cũ. Chỉ định một nơi chịu trách nhiệm chốt transform và ghi lại các đề xuất trước, sau từng bộ xử lý.

Các trang engine trên được đối chiếu khi viết bài. Godot `stable` là liên kết di động theo phiên bản; Cinemachine ở đây cố định dòng 3.1. Khi áp dụng, ghi phiên bản dự án, đối chiếu API và đo hành vi thực tế. Demo JavaScript không kiểm chứng bất kỳ extension hay node nào trong engine.

## 11. Kiểm thử có chủ đích thay vì chỉ chạy quanh một căn phòng

### 11.1. Ma trận cảnh tối thiểu

| Cảnh thử | Thao tác | Dữ liệu cần xem | Dấu hiệu đạt |
|---|---|---|---|
| Tường phẳng | Lùi dần tới tường và rời ra | Khoảng lý tưởng, hit, khoảng dùng | Thu không trễ; nới không bật mạnh |
| Góc cột | Xoay camera chậm sát rìa | Hình bảo vệ, near corners, ray tâm | Không chỉ ray tâm rõ mà góc ảnh vẫn xuyên |
| Hai vật cản | Đảo thứ tự kết quả truy vấn | Hit gần nhất theo khoảng cách | Kết quả không phụ thuộc thứ tự mảng |
| Hành lang hẹp | Đi tới chỗ không đủ khoảng đọc | Trạng thái fallback, điểm neo | Không cưỡng ép khoảng tối thiểu xuyên vật |
| Cửa chuyển động | Đóng cửa sát camera | Snapshot và thời điểm pose | Không dùng collider cũ rồi đổ lỗi damping |
| Teleport | Chuyển tới chỗ hẹp | Cờ reset, overlap đầu | Giải lại ở đích, không kéo xuyên giữa hai vùng |
| Bụi cây | Đi qua lại mép che | Tập vật được làm mờ, thời gian giữ | Không nhấp nháy hay đổi luật va chạm |
| Đổi viewport | 16:9 sang khung rộng/chia đôi | FOV, aspect, bán kính bao | Hình truy vấn được tính lại |
| Camera phụ | Hai người cùng cạnh vật thể | Trạng thái mờ theo camera | Không làm mờ nhầm góc nhìn còn lại |
| Tạm dừng | `dt=0` hoặc chuyển pause | Quy tắc clamp và release | Không nới theo thời gian không trôi |

Các tiêu chí thị giác nên được cụ thể hóa theo dự án. Chẳng hạn “không thấy mặt trong tường trong các đường quay đã chọn” dễ kiểm tra hơn “camera mượt”. Nếu muốn so sánh độ rung, ghi vị trí, vận tốc, gia tốc góc hoặc độ dịch chuyển màn hình theo thời gian, đồng thời xem có phải camera đang cố bảo vệ an toàn trước một vật cản thực hay không.

### 11.2. Bản ghi giúp tìm đúng tầng lỗi

Mỗi bản ghi của ca lỗi nên có mã scene, thời điểm, camera ID, viewport, điểm neo, vị trí lý tưởng, vị trí chốt, các tham số ống kính, hình truy vấn, mask, vật bị loại, hit và khoảng cách, overlap đầu, trạng thái fallback, điểm quan sát và vật đang làm mờ.

Trong khung debug, vẽ đường tay đòn lý tưởng khác màu với tay đòn dùng thật, vẽ hình bảo vệ tại vị trí chốt và proxy hit. Nếu tất cả hình học đều đúng mà nhân vật vẫn giật trên màn hình, xem lại pose và thứ tự cập nhật trước khi tăng số ray.

### 11.3. Hiệu năng: đo theo số truy vấn và mức phức tạp cảnh

Tăng số ứng viên từ 1 lên 12 và số mẫu quan sát từ 1 lên 8 có thể làm số truy vấn tăng mạnh. Đếm số truy vấn thực, hit được xử lý, cấp phát và thời gian CPU trên thiết bị mục tiêu. Tái sử dụng bộ đệm khi API phù hợp; nếu buffer đầy, không âm thầm coi phần bị cắt là không có vật cản.

Có thể giảm tần suất đánh giá ứng viên thẩm mỹ hoặc visibility khi cảnh ổn định, nhưng kiểm tra bảo vệ hình học quan trọng cần giữ đủ cập nhật cho chuyển động của camera và vật cản. Cache phải có điều kiện hết hạn khi transform, mask, viewport, lens hoặc nội dung cảnh thay đổi.

Không dùng thời gian của chương trình số học trên máy phát triển để khẳng định chi phí shape cast trong engine. Hai phép đo khác nhau cả dữ liệu, broad phase, phân bố collider và môi trường chạy.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể kiểm tra | Cách sửa và phép xác nhận |
|---|---|---|
| Tia debug không trúng nhưng mép ảnh xuyên cột | Chỉ dùng ray tâm | Dùng hình bao near plane; quay sát cột với nhiều aspect |
| Camera luôn co ngay cả ở sân trống | Trúng collider nhân vật hoặc trigger | Ghi ID hit, sửa exclusion/mask và thử cả collider con |
| Không hit sau teleport dù đang trong tường | Cast bắt đầu overlap hoặc snapshot chưa sẵn sàng | Kiểm tra overlap và readiness trước; không coi no-hit là chứng minh an toàn |
| Tường mới xuất hiện nhưng camera rút chậm | Damping áp cả hướng thu | Clamp an toàn ngay, chỉ làm mượt hướng nới; thử cửa đóng đột ngột |
| Camera đẩy xuyên vật khi quá gần | Ép khoảng tối thiểu sau giải hình học | Trả fallback; thử trường hợp safeLength nhỏ hơn minReadable |
| Cảnh đúng ở 16:9, lỗi ở khung rộng | Dùng bán kính cố định không theo lens | Tính lại hình bao từ viewport thực; vẽ near corners |
| Camera đổi bên trái/phải liên tục | Chọn ứng viên tốt nhất từng frame, không có vùng giữ | Thêm ngưỡng chênh lệch và thời gian giữ cho quyết định mềm |
| Rung dù tường đứng yên | Pose hiển thị và collider ở thời điểm khác | Ghi tick/pose và đồng bộ chuỗi cập nhật trước khi chỉnh damping |
| Nhân vật đi xuyên tường sau khi camera làm mờ | Disable collider gameplay để xử lý nhìn thấy | Chỉ đổi biểu diễn cục bộ; kiểm thử di chuyển khi vật đang mờ |
| Hai camera ảnh hưởng nhau | Chia sẻ material/trạng thái mờ không theo camera | Thiết kế trạng thái theo viewport; kiểm thử chia màn hình |
| Lerp hai góc nhìn hợp lệ vẫn xuyên tường | Không kiểm tra đường chuyển giữa hai vị trí | Quét chuyển động hoặc giải lại vị trí sau nội suy |
| Không thể tái hiện theo thứ tự collider | Lấy hit đầu tiên không bảo đảm gần nhất | Lấy minimum khoảng cách hợp lệ; đảo thứ tự dữ liệu trong test |

Một lỗi có thể có nhiều nguyên nhân. Chỉ coi giả thuyết là xác nhận khi bản ghi hoặc ca tái hiện phân biệt được nó với nguyên nhân khác. Chẳng hạn camera co không đủ có thể do bán kính sai, nhưng cũng có thể do một script khác ghi đè vị trí sau bộ giải.

## 13. Bài thực hành

### Bài 1 — Tính hình bảo vệ khi đổi màn hình

Camera có near `0.12` m, FOV dọc `60°`. Tính bán kính hình cầu bao near plane cho hai tỷ lệ `16/9` và `21/9`. Không thêm skin trong phần tính này. Giải thích vì sao dùng cùng một bán kính nhỏ chỉ đủ cho cấu hình thứ nhất có thể làm cấu hình thứ hai mất hợp đồng.

Sản phẩm cần nộp: công thức thay số, hai kết quả đến bốn chữ số thập phân và một phép kiểm tra tự động xác nhận kết quả khung rộng lớn hơn.

### Bài 2 — Phân biệt khoảng an toàn và khoảng đọc được

Giữ `cameraRadius=0.20`, `skin=0.05`, `stopEpsilon=0.01`, neo `(0,1,0)`, camera lý tưởng `(0,1,6)`. Có một proxy tâm `(0,1,1.30)`, bán kính `0.50`, thuộc nhóm chắn. Khoảng đọc được tối thiểu là `1.0` m.

Tính lần chạm đầu, khoảng an toàn và trạng thái trả về. Chỉ rõ vì sao đặt camera ở đúng 1 m không phải một giải pháp được phép trong mô hình này. Viết một kiểm tra khiến cách clamp sai thất bại.

### Bài 3 — Kiểm tra damping mà không che mất lỗi an toàn

Bắt đầu ở chiều dài `2.24` m, mục tiêu an toàn mới là `6` m, `releaseRate=4 s⁻¹`. Tính chiều dài sau `0.25` s. So sánh một bước `0.25` s với 25 bước `0.01` s trong cảnh không đổi. Sau đó thêm bụi cây như ca gốc và đặt `dt=0`; chiều dài phải là bao nhiêu?

Sản phẩm cần nộp: số liệu, kiểm tra sai số cho hai cách chia thời gian và lời giải thích tại sao nhánh clamp an toàn không phụ thuộc alpha bằng 0.

### Bài 4 — Quan sát và làm mờ theo camera

Camera A không va chạm vật thể nào nhưng mẫu đầu và ngực đều bị một bụi cây che. Camera B ở phía khác nhìn rõ cùng nhân vật. Bụi cây được phép làm mờ, còn một bức tường phía sau thì không. Nhân vật vẫn phải bị bức tường chặn khi di chuyển.

Thiết kế dữ liệu và chuỗi cập nhật cho trường hợp này. Nêu trạng thái nào dùng chung cho thế giới, trạng thái nào theo camera, khi nào khôi phục vật liệu và ít nhất ba ca hủy/đổi camera cần kiểm thử. Không cần viết shader; cần chứng minh chính sách không tắt collider hay làm thay đổi góc nhìn B.

### Bài 5 — Chuyển góc nhìn qua góc tường

Trong lát cắt ngang của một cảnh tĩnh, tường hộp chiếm `x ∈ [-0.10,0.10]` m, `z ∈ [0,2]` m và cao từ `y=0` tới `y=3` m. Hai tâm camera ở `P=(-1,1,1)` m và `Q=(1,1,1)` m; bán kính bảo vệ là `0.25` m. Cả hai điểm cuối đều không overlap nhưng đoạn thẳng nối chúng cắt qua tường.

Sản phẩm cần nộp: xác nhận điểm giữa đường thẳng không hợp lệ; đề xuất hai cách xử lý, nêu một hạn chế của mỗi cách và mô tả debug draw cho thấy đoạn chuyển chứ không chỉ hai điểm cuối. Nếu dùng waypoint, đưa tọa độ cụ thể và kiểm tra các đoạn với hình bảo vệ; không chỉ kiểm tra tâm điểm. Đây là bài kiểm tra đường chuyển camera, không yêu cầu dựng một bộ tìm đường tổng quát.

### Gợi ý bài thực hành

Phần dưới để kiểm tra suy luận sau khi đã tự thực hiện. Các con số dùng đúng mô hình của bài; chúng không phải thông số “đẹp nhất” cho mọi trò chơi.

<details>
<summary>Gợi ý và kết quả bài tập</summary>

**Bài 1.** Với near `0.12`, nửa chiều cao là khoảng `0.069282` m. Bán kính cho `16/9` bằng khoảng `0.185392` m, làm tròn `0.1854` m. Với `21/9`, bán kính khoảng `0.212916` m, làm tròn `0.2129` m. Kiểm tra nên xác nhận hai giá trị gần công thức trực tiếp và `wide > standard`. Nếu dùng bán kính `0.19` m cho cả hai, nó bao được cấu hình 16:9 trong giả định này nhưng không bao hết góc near plane của 21:9.

**Bài 2.** Bán kính mở rộng là `0.75` m. Lần chạm đầu trên trục là `1.30 - 0.75 = 0.55` m; lùi epsilon cho `safeLength=0.54` m. Trạng thái là `fallback-too-close`, vị trí trả về `null`. Camera tại 1 m cách tâm proxy 0.30 m, nhỏ hơn 0.75 m, tức hình bảo vệ đang giao vật cản. Kiểm tra `clearAt([0,1,1], obstacle, 0.25)` phải trả false.

**Bài 3.** Chiều dài là `6 - 3.76 * exp(-1)`, khoảng `4.6168` m. Hai cách chia thời gian khớp trong sai số số thực khi mục tiêu không đổi. Với bụi cây gốc, `dt=0` vẫn cho `2.24` m vì bước prior đã chặn chiều dài về safeLength trước bước nới. Không dùng kết quả này để suy ra hệ camera không cần quy định pause: thế giới có thể đứng yên hoàn toàn hoặc vẫn cập nhật một số chuyển động theo thiết kế riêng.

**Bài 4.** Collider và transform thế giới dùng chung. Tập vật được làm mờ, mức mờ, thời gian vào/ra và quyền sở hữu hiệu ứng gắn với camera hoặc viewport. Camera A có thể thêm bụi cây vào tập mờ của riêng mình; B không nhận trạng thái đó. Khi A đổi khu vực, bị hủy, đổi target hoặc mất quyền hiển thị thì gỡ hiệu ứng của A, không ghi đè hiệu ứng đang thuộc camera khác. Kiểm tra tối thiểu: hủy camera khi cây đang mờ; đổi target trong cùng frame; chuyển chia màn hình sang một camera. Bức tường không được làm mờ và collider của nó luôn giữ nguyên.

**Bài 5.** Điểm giữa là `(0,1,1)`, nằm trong hộp tường nên nội suy thẳng thất bại dù P và Q đều cách mặt tường `0.90` m, lớn hơn bán kính bảo vệ. Một đường tránh tĩnh có thể đi qua `(-1,1,-0.40)` rồi `(1,1,-0.40)`: đoạn ngang ở `z=-0.40` cách mép tường ít nhất `0.40` m, còn hai đoạn dọc ở `x=±1` cách mặt bên ít nhất `0.90` m; cả ba đều lớn hơn `0.25` m trong cảnh hộp đã cho. Cần giữ các đoạn thẳng hoặc kiểm tra lại nếu bo góc đường.

Cách một: nội suy vị trí mong muốn rồi giải hình học lại ở mỗi frame; vị trí cuối phải qua phép kiểm tra mới. Hạn chế là có thể co mạnh và chưa bảo đảm đường chuyển liên tục giữa hai frame. Cách hai: dùng đường chuyển được tác giả đặt hoặc chuỗi waypoint, kiểm tra từng đoạn bằng shape cast trước khi chạy; khi cảnh động thay đổi phải kiểm tra lại hoặc hủy đường. Debug draw gồm hai vị trí, đoạn/đường thực chạy, hình bảo vệ dọc đoạn và điểm giao đầu tiên. Không chỉ vẽ dấu xanh ở hai đầu rồi kết luận đường chuyển xanh.

</details>

## 14. Câu hỏi tự kiểm tra

Trả lời ngắn bằng lời của bạn trước khi mở phần gợi ý. Các câu hỏi này đánh giá hợp đồng camera, không yêu cầu tính lại các bài thực hành.

1. Vì sao camera không overlap tường nhưng nhân vật vẫn có thể bị che hoàn toàn?
2. Có thể giảm near để thay thế mọi phép va chạm camera không?
3. Điều gì phải xảy ra khi một shape cast không báo hit nhưng hình ban đầu đã nằm trong vật thể?
4. Vì sao chiều dài tối thiểu của bố cục không được áp sau cùng bằng phép `max`?
5. Một vật liệu mờ có đồng nghĩa vật thể không cần cản camera nữa không?
6. Cần kiểm tra gì khi một hiệu ứng rung được áp sau bộ giải va chạm?

<details>
<summary>Gợi ý trả lời 6 câu hỏi tự kiểm tra</summary>

1. **Không overlap chỉ chứng minh một điều kiện hình học quanh camera.** Một mái hiên có thể ở giữa camera và đầu nhân vật nhưng nằm ngoài hình bảo vệ của camera; phải kiểm tra các mẫu quan sát và miền clip riêng. Kết luận “camera hợp lệ” vì vậy không được đổi thành “nhân vật nhìn rõ”.
2. **Không thể dùng near thay thế mọi va chạm.** Giảm near đổi miền dựng hình, không đưa điểm nhìn ra khỏi tường và không xóa vật đang che đường nhìn; một số cấu hình còn mất độ chính xác độ sâu. Chỉ chỉnh lens khi có lý do bố cục và tính lại hình bảo vệ theo lens mới.
3. **Phải đi vào nhánh overlap/phục hồi có kiểm chứng.** No-hit chỉ có giá trị theo hợp đồng API; nếu API không báo overlap đầu đoạn, nó không chứng minh điểm xuất phát tự do. Truy vấn overlap, kiểm tra snapshot và chọn lại một vị trí được xác minh hoặc trả fallback, không lấy nghiệm thoát để xuyên sang bên kia tường.
4. **Phép `max` sau cùng có thể phá kết quả an toàn.** Nếu khoảng an toàn ngắn hơn khoảng đọc được, tăng chiều dài làm camera đi vào miền vừa bị loại. Khoảng bố cục là mục tiêu mềm; khi không thỏa, trả trạng thái dự phòng thay vì làm giả vị trí hợp lệ.
5. **Trong suốt là chính sách trình bày, không phải hợp đồng collision.** Một vật đang mờ vẫn có collider hoặc vẫn cần bảo vệ near plane; tập `CameraFadeable`, `CameraVisibility` và `CameraSolid` được lựa chọn riêng. Không tắt collider chung để chữa che khuất, vì người chơi hoặc camera khác vẫn cần thế giới đó.
6. **Phải kiểm tra transform cuối và đường chuyển do hiệu ứng tạo ra.** Vị trí trước rung có thể an toàn nhưng offset sau đó đẩy camera vào tường. Đưa offset vào vị trí mong muốn trước bộ giải cuối, hoặc thêm bước bảo vệ sau hiệu ứng; debug cả hình bảo vệ tại vị trí cuối, không chỉ điểm neo hay transform trước rung.

</details>

Các câu hỏi này tập trung vào hợp đồng. Khi chưa trả lời chắc một câu, quay lại phép kiểm tra hoặc bản ghi tương ứng trước khi tăng số tham số điều chỉnh.

## 15. Checklist nghiệm thu

- [ ] Điểm neo, đơn vị, viewport và ảnh chụp dữ liệu truy vấn được xác định rõ.
- [ ] Tập vật cản camera, tập che quan sát và tập được phép làm mờ không bị đánh đồng.
- [ ] Hình bảo vệ bao được vùng gần theo lens đang dùng; đổi FOV/aspect làm mới dữ liệu.
- [ ] Collider nhân vật và trigger không liên quan được lọc có chủ đích.
- [ ] Overlap đầu đoạn có nhánh riêng, không dùng no-hit như bằng chứng an toàn.
- [ ] Thu tay đòn thắng damping; nới tay đòn có quy tắc thời gian rõ ràng.
- [ ] Khoảng cách đọc được không ép camera ra ngoài miền an toàn.
- [ ] Fallback cũng được kiểm tra và không tái dùng vị trí cũ chưa xác minh.
- [ ] Offset sau giải, đổi góc nhìn và nội suy camera đều không phá hợp đồng hình học.
- [ ] Làm mờ chỉ đổi biểu diễn đúng camera, không tắt collider gameplay.
- [ ] Có ca thử teleport, cửa động, góc cột, hành lang hẹp và chia màn hình.
- [ ] Giới hạn của mô hình số học và kết quả thử trong engine được ghi riêng.

## 16. Tài liệu tham khảo

Các nguồn dưới đây được tra cứu để đối chiếu khái niệm và hợp đồng API. Công thức hình cầu, số liệu khu vườn, chương trình và bài tập là phần xây dựng riêng của bài. Tên tham số và thời điểm truy vấn cần đối chiếu với đúng phiên bản dự án.

- [Godot — Third-person camera with spring arm](https://docs.godotengine.org/en/stable/tutorials/3d/spring_arm.html): hình quét, cấu trúc camera con trực tiếp và ý nghĩa hình đại diện near plane.
- [Godot — SpringArm3D](https://docs.godotengine.org/en/stable/classes/class_springarm3d.html): mask, shape, margin, chiều dài và danh sách đối tượng loại trừ.
- [Godot — Camera3D](https://docs.godotengine.org/en/stable/classes/class_camera3d.html): thuộc tính phép chiếu, near, far, FOV và aspect; tách miền nhìn khỏi logic va chạm.
- [Unity — Physics.SphereCast, Unity 6000.3](https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/physics/spherecast): hợp đồng quét hình cầu và giới hạn khi hình bắt đầu đã overlap collider.
- [Unity Cinemachine 3.1 — Decollider](https://docs.unity3d.com/Packages/com.unity.cinemachine@3.1/manual/CinemachineDecollider.html): đối chiếu trách nhiệm đưa camera ra khỏi hình học chắn.
- [Unity Cinemachine 3.1 — Deoccluder](https://docs.unity3d.com/Packages/com.unity.cinemachine@3.1/manual/CinemachineDeoccluder.html): đối chiếu trách nhiệm xử lý mục tiêu bị che và các chính sách camera liên quan.
