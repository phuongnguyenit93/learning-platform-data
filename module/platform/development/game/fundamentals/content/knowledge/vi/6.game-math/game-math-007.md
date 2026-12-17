# Góc Euler, quaternion và lựa chọn biểu diễn hướng quay

> **Trọng tâm bài học:** phân biệt hướng nhìn, tư thế và chuỗi quay để chọn biểu diễn theo thao tác cần thực hiện. **Nguyên tắc cốt lõi:** giữ quy ước về trục, đơn vị, thứ tự và không gian khi ghép hoặc nội suy; lưu riêng góc tích lũy khi số vòng hay chiều quay là một phần của luật.

## Mục tiêu học tập

- Phân biệt hướng của một vector, tư thế của vật thể và phép quay từ tư thế này sang tư thế khác.
- Giải thích vì sao ba góc phải đi cùng đơn vị, thứ tự trục và quy ước local/world.
- Nhận diện gimbal lock mà không nhầm với việc vật thể mất khả năng quay trong không gian.
- Ghép, đảo và nội suy quaternion đơn vị theo quy ước đã công bố.
- Chọn biểu diễn phù hợp cho bản đồ 2D, camera có giới hạn, vật thể tự do và hoạt ảnh nhiều vòng.

## 1. Xác định dữ kiện cần lưu trước khi chọn kiểu toán

Một hộp quà trong game có thể nằm yên tại cùng vị trí nhưng thay đổi tư thế: mặt trên quay sang bên, mặt trước hướng về người xem. Một chiếc la bàn chỉ cần hướng trên mặt phẳng. Một nút vặn còn cần biết đã xoay qua bao nhiêu vòng. Gộp cả ba bài toán thành một biến `rotation` dễ làm mất yêu cầu.

| Dữ kiện | Câu hỏi trả lời | Một biểu diễn có thể dùng |
| --- | --- | --- |
| Hướng vector | Từ đây đi theo phía nào? | Vector đơn vị có không gian xác định |
| Tư thế, orientation | Ba trục cục bộ của vật thể đang hướng về đâu? | Quaternion đơn vị hoặc ma trận quay |
| Phép quay tương đối | Làm thế nào đưa tư thế A sang B? | Quaternion chênh lệch hoặc trục–góc |
| Tham số điều khiển | Người chơi được ngẩng bao nhiêu, quay ngang bao nhiêu? | Các góc riêng với giới hạn và thứ tự dựng tư thế |
| Quá trình quay | Đã quay theo chiều nào, qua bao nhiêu vòng? | Góc tích lũy hoặc đường hoạt ảnh, ngoài tư thế hiện tại |

Một vector `forward` không xác định toàn bộ tư thế trong 3D. Nếu giữ nguyên vector đó, vật thể vẫn có thể lăn quanh nó. Muốn dựng một khung tư thế từ hướng nhìn, còn cần một hướng tham chiếu khác, chẳng hạn `up`, và chính sách khi hai hướng gần song song. Quaternion không tự bổ sung ý định về độ nghiêng còn thiếu.

Một quaternion quay không chứa vị trí, tỷ lệ hay biến dạng. Với đối tượng trong một hệ phân cấp, còn phải biết quaternion đang mô tả tư thế so với cha hay so với thế giới. Hai mảng bốn số giống nhau nhưng được đặt vào hai không gian khác nhau có thể tạo hình ảnh khác nhau.

### Hợp đồng chung dùng trong bài

Để kiểm tra được phép tính, toàn bộ ví dụ tự xây dựng dưới đây dùng:

- Hệ tọa độ thuận tay phải; X sang phải, Y lên trên, hướng trước của mô hình là local `-Z`.
- Phép quay chủ động: quay vector/vật thể trong một khung tọa độ cố định, không phải đổi cách ghi tọa độ của cùng một vector.
- Góc dương theo quy tắc bàn tay phải; công thức dùng radian.
- Quaternion theo tích Hamilton, lưu theo thứ tự `[x, y, z, w]`.
- Khi viết `a * b`, áp dụng `b` lên vector trước, rồi `a`.
- Tư thế `q` ánh xạ vector từ local của vật thể sang không gian đang được xét.

Đây là hợp đồng của bài, không phải lời khẳng định mọi engine có cùng quy ước. Khi chuyển sang engine, đối chiếu hệ trục, hướng trước, đơn vị, thứ tự Euler và thứ tự nhân. Không sửa một dấu âm bất kỳ chỉ vì mô hình đang quay “ngược ý”.

## 2. Góc Euler: dễ đặt tên nhưng không tự mang đầy đủ ý nghĩa

Trong cách dùng phổ biến của lập trình game, “góc Euler” thường chỉ bộ ba góc quay theo một thứ tự trục. Có cả các dãy lặp trục và các dãy ba trục khác nhau; bài tập trung vào dãy ba trục khác nhau như X, Y, Z.

Ba giá trị `(20, 30, 40)` chưa đủ định nghĩa tư thế. Cần biết:

1. Chúng là độ hay radian?
2. Thành phần nào gắn với trục nào?
3. Quay quanh trục cố định hay trục đã chuyển động cùng vật thể?
4. Áp dụng theo thứ tự nào?
5. Chúng được diễn giải trong không gian local, của cha hay world?

Các tên `yaw`, `pitch`, `roll` có ích khi đi cùng hợp đồng. Ví dụ một camera dùng quay ngang quanh world Y, sau đó ngẩng quanh trục ngang đã quay theo camera. Nhưng không thể mặc định `yaw = y` trong mọi thư viện hoặc mọi mô hình nhập từ công cụ khác.

### 2.1. Thứ tự quay làm thay đổi kết quả

Xét vector trước `(0, 0, -1)` theo hợp đồng của bài:

- Quay X dương 90°, rồi Y dương 90° quanh các trục cố định: vector cuối là `(0, 1, 0)`.
- Quay Y dương 90°, rồi X dương 90° quanh các trục cố định: vector cuối là `(-1, 0, 0)`.

Hai chuỗi chứa cùng hai góc nhưng không tạo cùng tư thế. Phép quay 3D nói chung **không giao hoán**.

Để tránh mơ hồ, hàm Euler trong sản phẩm mẫu được đặt tên `fromFixedXYZ`. Nó có nghĩa: quay quanh **trục cố định X trước, Y tiếp, Z sau**. Theo phép nhân của bài:

`q = qZ(z) * qY(y) * qX(x)`.

Không sao chép tên `XYZ` này vào một API rồi cho rằng kết quả giống hệt. Chẳng hạn API có thể dùng chuỗi quay nội tại, tức quay quanh các trục chuyển động. Tên thứ tự phải được đọc cùng định nghĩa của API.

### 2.2. Một tư thế có thể có nhiều bộ góc

Góc 0° và 360° quanh một trục đưa vật thể về cùng tư thế, nhưng khác nhau nếu ta đang theo dõi số vòng. Với ba góc, còn có nhiều bộ giá trị khác nhau tạo cùng kết quả.

Khi đọc Euler từ tư thế rồi ghi lại, engine có thể trả một bộ góc tương đương chứ không trả lại ba số đã nhập. Bảng điều khiển hiện từ 359° sang 0° không tự chứng minh vật thể vừa giật. Cần kiểm tra tư thế hoặc vector trục thực tế, không chỉ kiểm tra các con số hiển thị.

Đối với tham số người chơi đang điều khiển, nên giữ biến góc có chủ đích riêng. Ví dụ giữ `yawAccumulated` và `pitchLimited`, rồi dựng tư thế từ chúng. Không mỗi frame đọc bộ góc do engine phân rã, tăng một thành phần và coi nó là lịch sử input đáng tin cậy.

### 2.3. Vì sao nội suy từng góc có thể sai ý định?

Từ yaw 170° tới yaw -170°, nội suy số học trực tiếp đi qua 0°, tức quay 340°. Nếu ý định là đường ngắn, chỉ cần đi 20° qua phía 180°.

Với bài toán một trục, có thể nội suy chênh lệch góc đã quấn về khoảng phù hợp. Nhưng trong 3D, xử lý quấn cho từng thành phần vẫn không biến nội suy Euler thành đường quay ngắn nhất giữa hai tư thế. Thứ tự trục và vùng kỳ dị vẫn còn.

Cũng không phải mọi hoạt ảnh đều cần đường ngắn. Một chiếc hộp cần xoay biểu diễn hai vòng thì đường 720° mới đúng. Bài toán phải nêu đường đi mong muốn trước khi chọn nội suy.

## 3. Gimbal lock là giới hạn của tham số, không phải lỗi hiển thị

Trong một dãy ba góc, có những tư thế khiến hai trục quay có tác động phụ thuộc nhau. Khi đó, thay đổi hai tham số có thể tạo ra cùng một kiểu thay đổi tư thế. Bộ tham số không còn cung cấp ba hướng biến thiên độc lập ở vùng đó.

Đối với dãy **fixed X rồi Y rồi Z** của bài, khi góc Y đạt +90°, bộ `(x, 90°, z)` có sự phụ thuộc giữa góc X và Z. Một minh họa cụ thể:

- A: `(20°, 90°, 50°)`.
- B: `(50°, 90°, 80°)`.

Hai bộ này tạo cùng tư thế theo hợp đồng đã chọn. Cùng tăng X và Z thêm 30° tại đây không tạo một tư thế mới. Sản phẩm mẫu kiểm tra điều đó bằng quaternion và ba vector cơ sở, không chỉ dựa vào hình vẽ.

Điều này **không** có nghĩa vật thể thật chỉ còn được quay theo hai chiều. Không gian tư thế 3D vẫn có ba bậc tự do. Vấn đề nằm ở cách bộ góc đang tham số hóa tư thế đó. Một cơ cấu cơ khí có các khung quay lồng nhau cũng có thể gặp sự thẳng hàng trục tương tự, nhưng không nên suy nguyên trạng mọi điều của cơ cấu thật sang dữ liệu số trong engine.

Các dấu hiệu thường gặp:

- Khi gần một tư thế nhất định, hai thanh chỉnh góc dường như cùng tác động vào một hướng.
- Bộ góc phân rã thay đổi mạnh dù hình ảnh chỉ đổi nhẹ.
- Đường nội suy Euler đi vòng, lật hoặc khó dự đoán gần vùng kỳ dị.

Đổi thứ tự Euler có thể chuyển vùng kỳ dị sang nơi khác, không loại bỏ mọi kỳ dị trên toàn không gian tư thế. Thêm một sai số rất nhỏ để tránh đúng 90° cũng không giải quyết thiết kế điều khiển gần vùng đó.

Với camera có chủ đích chỉ quay ngang/ngẩng và không lộn vòng, một mô hình hai góc cùng giới hạn pitch có thể rất phù hợp. Với vật thể tự do cần lăn/ngẩng/quay liên tục, lưu tư thế bằng quaternion hoặc ma trận quay thường phù hợp hơn. Lưu bằng quaternion nhưng mỗi frame đổi sang Euler để cộng ba góc rồi đổi lại vẫn mang vấn đề của quy trình Euler vào hệ thống.

## 4. Quaternion đơn vị biểu diễn phép quay như thế nào?

Không cần tự xây toàn bộ đại số quaternion để dùng engine, nhưng cần nắm những tính chất quyết định tính đúng của mã.

Với trục đơn vị `u = (ux, uy, uz)` và góc quay `θ`, quaternion theo hợp đồng của bài là:

`q = (ux sin(θ/2), uy sin(θ/2), uz sin(θ/2), cos(θ/2))`.

Bốn thành phần không phải bốn góc. `w` không phải “độ quay quanh trục thứ tư”. Quaternion đơn vị thỏa:

`x² + y² + z² + w² = 1`.

Có bốn số nhưng bị ràng buộc chuẩn và có sự tương đương dấu. Vì vậy chúng không có nghĩa vật thể được thêm một bậc tự do quay.

### 4.1. Identity, inverse và vector quay

- Identity: `[0, 0, 0, 1]`, không thay đổi tư thế.
- Quaternion `[0, 0, 0, 0]` **không** là identity và không biểu diễn phép quay hợp lệ.
- Với quaternion đơn vị, nghịch đảo là liên hợp: `[-x, -y, -z, w]`.
- Nếu coi vector `v` như quaternion thuần `(vx, vy, vz, 0)`, vector sau quay lấy từ phần vector của `q * v * inverse(q)`.

Không chuẩn hóa quaternion thuần của vector trong phép sandwich: việc đó sẽ làm mất độ dài vector. Sản phẩm mẫu chỉ chuẩn hóa dữ liệu tư thế và dùng tích Hamilton thô cho các bước trung gian.

Với đầu vào không phải đơn vị, liên hợp không còn tự động bằng nghịch đảo. Trong ví dụ, mọi hàm nhận tư thế đều chuẩn hóa trước và từ chối chuẩn quá nhỏ. Một thư viện game có thể yêu cầu người gọi bảo đảm đơn vị thay vì tự chuẩn hóa; phải đọc hợp đồng của thư viện đó.

### 4.2. `q` và `-q` là cùng tư thế

Đổi dấu cả bốn thành phần của quaternion đơn vị không thay đổi phép quay lên vector. Ví dụ `[0, 0, 0, 1]` và `[0, 0, 0, -1]` đều là tư thế identity.

Hệ quả thực hành:

- So sánh bốn thành phần bằng nhau không phải phép so sánh tư thế đầy đủ.
- Một chuỗi keyframe có thể đổi dấu biểu diễn mà tư thế không đổi.
- Nội suy tuyến tính thẳng giữa `q` và `-q` đi qua vector bốn chiều bằng 0 tại giữa, không phải một tư thế hợp lệ.

Khi nội suy đường ngắn, ta thường chọn dấu của điểm cuối sao cho tích vô hướng hai quaternion không âm. Điều này chọn hai đại diện ở cùng bán cầu của mặt cầu đơn vị, không phải đổi tư thế đích.

### 4.3. Quaternion không giữ lịch sử nhiều vòng

Tư thế sau quay 0°, 360° hoặc 720° quanh cùng một trục là như nhau. Chỉ lưu quaternion cuối không biết được vật thể đã đi qua bao nhiêu vòng.

Nếu luật yêu cầu quay núm đủ hai vòng, hãy lưu tiến độ góc không quấn hoặc số vòng cùng phần lẻ. Nếu hoạt ảnh trang trí cần hai vòng trong hai giây, giữ `θ(t) = 4πt / 2` trên khoảng hai giây rồi dựng quaternion theo trục ở mỗi thời điểm. Không yêu cầu Slerp đoán ra hai vòng từ hai đầu mút có cùng tư thế.

## 5. Ghép phép quay trong local, world và hệ phân cấp

Với `q` ánh xạ local sang world và `d` là phép quay thêm:

- Quay quanh trục đã mô tả trong **world**: `qNew = dWorld * q`.
- Quay quanh trục đã mô tả trong **local của vật thể**: `qNew = q * dLocal`.

Quy tắc này theo hợp đồng Hamilton/chủ động/vector của bài. Khi dùng API có quy ước khác, xác minh bằng vector kiểm tra chứ không học thuộc vị trí trái/phải một cách tách rời.

Ví dụ hộp đang có yaw Y +90° và hướng trước ban đầu là `-Z`:

| Thao tác tiếp | Tích theo hợp đồng của bài | Hướng trước cuối |
| --- | --- | --- |
| Pitch +90° quanh local X | `qY90 * qX90` | `(0, 1, 0)` |
| Quay +90° quanh world X | `qX90 * qY90` | `(-1, 0, 0)` |

Trong hệ phân cấp chỉ gồm phép quay:

`qWorld = qParentWorld * qLocal`.

Muốn đặt một tư thế world đích dưới cha đã quay:

`qLocalTarget = inverse(qParentWorld) * qWorldTarget`.

Không gán trực tiếp `qWorldTarget` vào trường local và mong engine tự hiểu ý. Nếu cha còn có tỷ lệ không đều hoặc shear, việc lấy quaternion từ toàn bộ ma trận transform cần chính sách tách phần quay đúng; quaternion riêng không mô tả được toàn bộ transform đó. Bài giới hạn các phép tính hệ phân cấp ở phần quay thuần.

### Luồng lựa chọn và cập nhật

```mermaid
flowchart TD
    A["Xác định ý định và không gian"] --> B{"Cần lịch sử nhiều vòng?"}
    B -->|Có| C["Giữ góc tích lũy hoặc đường hoạt ảnh"]
    B -->|Không| D["Chọn tham số nhập dễ điều khiển"]
    C --> E["Dựng quaternion với quy ước rõ"]
    D --> E
    E --> F["Ghép đúng local hoặc world"]
    F --> G["Kiểm tra hữu hạn và chuẩn đơn vị"]
    G --> H["Nội suy theo thời gian và đường đi đã chọn"]
    H --> I["Kiểm tra vector trục và kết quả hiển thị"]
    I --> A
```

## 6. Nội suy: đường quay và lịch thời gian là hai lựa chọn

### 6.1. Slerp giữa hai tư thế cố định

Slerp là nội suy cầu giữa các quaternion đơn vị. Với hai đại diện đã chọn cùng bán cầu, nó cho đường quay ngắn giữa hai tư thế; khi hệ số `t` thay đổi tuyến tính, tốc độ góc trên đoạn đó không đổi, ngoại trừ xấp xỉ số nếu triển khai dùng nhánh gần song song.

Một đoạn chuyển trong `duration` giây phải giữ hai đầu cố định:

`q(t) = slerp(qStart, qTarget, clamp(elapsed / duration, 0, 1))`.

Nếu mỗi frame lại lấy tư thế hiện tại làm đầu đoạn rồi dùng `elapsed / duration`, đó là một thuật toán khác. Nó không còn giữ đường thời gian ban đầu.

Khi hai tư thế cách nhau đúng 180°, có nhiều đường ngắn ngang nhau. Chỉ có hai đầu mút chưa đủ diễn đạt ý định ưu tiên một chiều. Có thể cần thêm trục tham chiếu, điểm giữa hoặc một đường hoạt ảnh. Không xử lý bằng cách khẳng định mọi thư viện phải chọn cùng một chiều.

### 6.2. Bám đích bằng suy giảm mũ

Cách gọi lặp `slerp(current, target, 0.1)` mỗi frame làm tốc độ phụ thuộc số frame. Sau 60 bước và 120 bước trong cùng một giây, số lần tiến 10% khác nhau.

Nếu muốn sai lệch giảm theo thời gian với đích cố định, có thể dùng:

`alpha = 1 - exp(-lambda * dt)`.

Sau đó nội suy từ tư thế hiện tại đến đích bằng `alpha`. Trong mô hình Slerp lý tưởng trên cùng đường ngắn và đích cố định, sai lệch góc giảm theo `exp(-lambda * time)`. Đây là bám tiệm cận, không phải cam kết tới đúng đích sau một thời lượng. Nhánh xấp xỉ gần song song và số học dấu phẩy động tạo chênh lệch nhỏ; nghiệm thu bằng dung sai phù hợp.

Nếu muốn tốc độ góc tối đa `omega` radian/giây, hãy đo góc còn lại `delta` rồi chọn `t = min(1, omega * dt / delta)`, với trường hợp `delta` gần 0 được xử lý riêng. Không gọi biến `lambda` của suy giảm mũ là tốc độ độ/giây.

### 6.3. Nlerp và các trường hợp số học

Nlerp chuẩn hóa kết quả nội suy tuyến tính sau khi đã thống nhất dấu. Nó thường đơn giản và hữu ích khi hai tư thế rất gần, nhưng không có lịch tốc độ góc hệt Slerp trên một đoạn lớn.

Triển khai học tập dưới đây:

- Chuẩn hóa hai đầu vào.
- Đổi dấu đầu cuối nếu tích vô hướng âm.
- Kẹp tích vô hướng về miền hợp lệ của `acos`.
- Dùng Nlerp khi tích vô hướng lớn hơn `0.9995` để tránh chia cho `sin(theta)` quá nhỏ.
- Chỉ nhận `t` trong `[0, 1]`; đây là lựa chọn hợp đồng của mã mẫu, không phải quy tắc mọi API đều phải như vậy.

## 7. Ví dụ hoàn chỉnh: bệ trưng bày hộp quà ba trục

### 7.1. Yêu cầu và kết quả cần có

Đây là mô phỏng toán bằng JavaScript, chưa có renderer hay input người chơi. Bệ trưng bày trong một game cho phép chọn tư thế hộp bằng góc và chạy chuyển cảnh xem mẫu.

Dữ kiện của bản thử:

1. Hộp có hướng trước local `-Z` và hướng trên local `+Y`.
2. Tư thế đầu là yaw 170°, đích là yaw -170°.
3. Chuyển cảnh bằng đường ngắn trong một giây; giữa đoạn phải hướng về phía yaw 180°, không đi qua yaw 0°.
4. Thao tác “ngẩng local X 90°” phải khác thao tác “quay world X 90°” khi hộp đã yaw 90°.
5. Đầu vào quaternion 0 hoặc số không hữu hạn phải bị từ chối, không âm thầm sinh `NaN` rồi lan vào transform.
6. Chế độ quay biểu diễn hai vòng dùng một track góc riêng, không chỉ dùng hai tư thế đầu/cuối.

Mã cố ý hiện rõ quy ước thay vì bắt người học phụ thuộc một engine. Trong sản phẩm dùng thư viện toán đã được kiểm chứng, ưu tiên API của thư viện và giữ các phép thử hợp đồng như bên dưới.

### 7.2. Mã chạy được bằng Node.js

Lưu toàn bộ khối dưới vào `be-trung-bay.mjs`, rồi chạy `node be-trung-bay.mjs`. Không có gói ngoài, tệp dữ liệu hoặc dịch vụ mạng.

```javascript
import assert from 'node:assert/strict';

// Hamilton, [x,y,z,w], active right-handed rotations.
// mul(a,b) applies b first, then a. All angles are radians.
const EPS = 1e-12;
const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
const rad = degrees => degrees * Math.PI / 180;
const deg = radians => radians * 180 / Math.PI;
const IDENTITY = Object.freeze([0, 0, 0, 1]);
const FORWARD = Object.freeze([0, 0, -1]);

function finiteNumber(x, name) {
  if (!Number.isFinite(x)) throw new TypeError(`${name}: finite number required`);
}
function finiteArray(a, length, name) {
  if (!Array.isArray(a) || a.length !== length ||
      !a.every(Number.isFinite)) {
    throw new TypeError(`${name}: ${length} finite components required`);
  }
}
function unitQuat(q) {
  finiteArray(q, 4, 'quaternion');
  const n = Math.hypot(...q);
  if (!Number.isFinite(n) || n < EPS) {
    throw new RangeError('quaternion norm is too small or not finite');
  }
  return q.map(x => x / n);
}
function conjugate(q) { return [-q[0], -q[1], -q[2], q[3]]; }
function dot4(a, b) { return a.reduce((s, x, i) => s + x * b[i], 0); }
function negate(q) { return q.map(x => -x); }

// Raw Hamilton product. Do not normalize a pure-vector intermediate.
function mul(a, b) {
  const [ax, ay, az, aw] = a;
  const [bx, by, bz, bw] = b;
  return [
    aw * bx + ax * bw + ay * bz - az * by,
    aw * by - ax * bz + ay * bw + az * bx,
    aw * bz + ax * by - ay * bx + az * bw,
    aw * bw - ax * bx - ay * by - az * bz
  ];
}
function compose(a, b) {
  return unitQuat(mul(unitQuat(a), unitQuat(b)));
}
function axisAngle(axis, angle) {
  finiteArray(axis, 3, 'axis');
  finiteNumber(angle, 'angle');
  const n = Math.hypot(...axis);
  if (!Number.isFinite(n) || n < EPS) throw new RangeError('axis is too small');
  const s = Math.sin(angle / 2);
  return unitQuat([
    axis[0] / n * s, axis[1] / n * s,
    axis[2] / n * s, Math.cos(angle / 2)
  ]);
}
function rotateVector(q, v) {
  finiteArray(v, 3, 'vector');
  const u = unitQuat(q);
  const result = mul(mul(u, [...v, 0]), conjugate(u));
  return result.slice(0, 3);
}
function fromFixedXYZ(x, y, z) {
  // First fixed X, then fixed Y, finally fixed Z.
  const qx = axisAngle([1, 0, 0], x);
  const qy = axisAngle([0, 1, 0], y);
  const qz = axisAngle([0, 0, 1], z);
  return compose(qz, compose(qy, qx));
}
function orientationDistance(a, b) {
  const d = mul(conjugate(unitQuat(a)), unitQuat(b));
  // abs(w) treats q and -q as the same orientation.
  return 2 * Math.atan2(Math.hypot(d[0], d[1], d[2]), Math.abs(d[3]));
}
function slerp(a, b, t) {
  finiteNumber(t, 't');
  if (t < 0 || t > 1) throw new RangeError('t outside [0,1]');
  const qa = unitQuat(a);
  let qb = unitQuat(b);
  let d = dot4(qa, qb);
  if (d < 0) { qb = negate(qb); d = -d; }
  d = clamp(d, -1, 1);
  if (d > 0.9995) {
    return unitQuat(qa.map((v, i) => (1 - t) * v + t * qb[i]));
  }
  const theta = Math.acos(d);
  const sinTheta = Math.sin(theta);
  const aWeight = Math.sin((1 - t) * theta) / sinTheta;
  const bWeight = Math.sin(t * theta) / sinTheta;
  return unitQuat(qa.map((v, i) => aWeight * v + bWeight * qb[i]));
}
function fixedTransition(start, target, elapsed, duration) {
  finiteNumber(elapsed, 'elapsed');
  finiteNumber(duration, 'duration');
  if (elapsed < 0 || duration <= 0) throw new RangeError('invalid transition time');
  return slerp(start, target, Math.min(1, elapsed / duration));
}
function damp(current, target, lambda, dt) {
  finiteNumber(lambda, 'lambda');
  finiteNumber(dt, 'dt');
  if (lambda < 0 || dt < 0) throw new RangeError('negative damping input');
  const alpha = -Math.expm1(-lambda * dt);
  return slerp(current, target, alpha);
}
function constantSpeed(current, target, omega, dt) {
  finiteNumber(omega, 'omega');
  finiteNumber(dt, 'dt');
  if (omega < 0 || dt < 0) throw new RangeError('negative speed input');
  const distance = orientationDistance(current, target);
  if (distance < EPS) return unitQuat(target);
  return slerp(current, target, Math.min(1, omega * dt / distance));
}

function near(a, b, tolerance = 1e-9) {
  assert.ok(Math.abs(a - b) <= tolerance, `${a} is not near ${b}`);
}
function nearVec(a, b, tolerance = 1e-9) {
  a.forEach((v, i) => near(v, b[i], tolerance));
}
function sameOrientation(a, b, tolerance = 1e-9) {
  near(orientationDistance(a, b), 0, tolerance);
}
const qx90 = axisAngle([1, 0, 0], rad(90));
const qy90 = axisAngle([0, 1, 0], rad(90));
nearVec(rotateVector(IDENTITY, FORWARD), FORWARD);
nearVec(rotateVector(qy90, FORWARD), [-1, 0, 0]);
nearVec(rotateVector(compose(qy90, qx90), FORWARD), [0, 1, 0]);
nearVec(rotateVector(compose(qx90, qy90), FORWARD), [-1, 0, 0]);
sameOrientation(compose(qy90, conjugate(qy90)), IDENTITY);

const start = axisAngle([0, 1, 0], rad(170));
const target = axisAngle([0, 1, 0], rad(-170));
near(deg(orientationDistance(start, target)), 20);
const middle = fixedTransition(start, target, 0.5, 1);
nearVec(rotateVector(middle, FORWARD), [0, 0, 1]);
near(deg(orientationDistance(start, middle)), 10);
sameOrientation(fixedTransition(start, target, 3, 1), target);
sameOrientation(slerp(start, negate(start), 0.5), start);
near(Math.hypot(...slerp(start, target, 0.25)), 1);

// Gimbal-lock equivalence for this exact fixed-axis order.
const eulerA = fromFixedXYZ(rad(20), rad(90), rad(50));
const eulerB = fromFixedXYZ(rad(50), rad(90), rad(80));
sameOrientation(eulerA, eulerB);
for (const basisVector of [[1, 0, 0], [0, 1, 0], [0, 0, 1]]) {
  nearVec(rotateVector(eulerA, basisVector), rotateVector(eulerB, basisVector));
}

// Recover a local target under a rotated parent.
const parent = axisAngle([0, 1, 0], rad(30));
const desiredWorld = fromFixedXYZ(rad(15), rad(70), rad(10));
const localTarget = compose(conjugate(unitQuat(parent)), desiredWorld);
sameOrientation(compose(parent, localTarget), desiredWorld);

// Fixed target: compare two time partitions over one second.
function afterOneSecond(fps) {
  let q = [...IDENTITY];
  const fixedTarget = axisAngle([0, 1, 0], rad(90));
  for (let i = 0; i < fps; i++) q = damp(q, fixedTarget, 3, 1 / fps);
  return q;
}
sameOrientation(afterOneSecond(60), afterOneSecond(120), 1e-8);
const expectedError = rad(90) * Math.exp(-3);
near(orientationDistance(afterOneSecond(60), qy90), expectedError, 1e-8);
sameOrientation(constantSpeed(IDENTITY, qy90, rad(45), 2), qy90);
near(deg(orientationDistance(IDENTITY,
  constantSpeed(IDENTITY, qy90, rad(45), 1))), 45);

// A spin track retains its angle, unlike an endpoint orientation.
const accumulatedAngle = rad(720);
const spinEnd = axisAngle([0, 1, 0], accumulatedAngle);
sameOrientation(spinEnd, IDENTITY);
const spinQuarterTime = axisAngle([0, 1, 0], accumulatedAngle * 0.25);
nearVec(rotateVector(spinQuarterTime, FORWARD), [0, 0, 1]);
sameOrientation(slerp(IDENTITY, spinEnd, 0.25), IDENTITY);

assert.throws(() => unitQuat([0, 0, 0, 0]), RangeError);
assert.throws(() => unitQuat([0, 0, NaN, 1]), TypeError);
assert.throws(() => axisAngle([0, 0, 0], 0), RangeError);
assert.throws(() => slerp(start, target, 1.1), RangeError);
assert.throws(() => damp(start, target, 3, -0.1), RangeError);
nearVec(rotateVector(start, [0, 0, 0]), [0, 0, 0]);
sameOrientation(damp(start, target, 3, 0), start);

for (const elapsed of [0, 0.25, 0.5, 0.75, 1]) {
  const q = fixedTransition(start, target, elapsed, 1);
  const forward = rotateVector(q, FORWARD).map(x => Number(x.toFixed(6)));
  console.log(`t=${elapsed.toFixed(2)} forward=${JSON.stringify(forward)}`);
}
console.log('PASS: quaternion, frames, interpolation and boundary checks');
```

Đầu ra của phần trình diễn, bỏ qua khác biệt dấu của số 0 do làm tròn:

```text
t=0.00 forward=[-0.173648,0,0.984808]
t=0.25 forward=[-0.087156,0,0.996195]
t=0.50 forward=[0,0,1]
t=0.75 forward=[0.087156,0,0.996195]
t=1.00 forward=[0.173648,0,0.984808]
PASS: quaternion, frames, interpolation and boundary checks
```

### 7.3. Vì sao mô hình này đáp ứng yêu cầu?

**Tách biểu diễn nhập và tư thế.** Hàm `fromFixedXYZ` có tên nêu rõ quy ước, còn dữ liệu runtime là quaternion. Trong UI thật, người thiết kế có thể nhập độ rồi chuyển sang radian tại ranh giới. Mã không đọc lại Euler ở mỗi bước nội suy.

**Chọn dấu theo tư thế chứ không theo số.** Cặp yaw 170°/-170° có các quaternion mà cách chọn đại diện quan trọng với nội suy. `slerp` đổi dấu điểm cuối nếu cần, giữ nguyên tư thế đích và đi 20° thay vì 340°.

**Phép thử quan sát trục thật.** Hướng trước ở giữa đoạn là `+Z`; nó không đi qua `-Z` như một đường qua yaw 0°. Phép thử local/world cũng kiểm tra vector, giúp phát hiện lỗi thứ tự nhân mà nhìn bốn số quaternion khó thấy.

**Nghiệm thu thời gian theo ý định.** `fixedTransition` giữ hai đầu cho chuyển đúng một giây. `damp` giữ ý nghĩa sai lệch giảm theo thời gian, được kiểm tra ở hai cách chia bước. `constantSpeed` diễn đạt giới hạn tốc độ góc riêng. Ba hàm không được dùng thay nhau chỉ vì cùng gọi Slerp.

**Giữ track nhiều vòng riêng.** Biến `accumulatedAngle` biết 720°, dù `spinEnd` tương đương identity. Ở 1/4 thời gian của track hai vòng, hộp đã quay 180°, trong khi nội suy hai tư thế identity không tái dựng được ý định đó.

### 7.4. Phạm vi và các nhánh biên

Mã từ chối quaternion chuẩn quá nhỏ thay vì tự coi đó là identity. Trong game thật có thể giữ tư thế hợp lệ trước đó và ghi lỗi dữ liệu, hoặc từ chối toàn bộ gói cấu hình. Quyết định phải nằm ở lớp giao tiếp; đừng âm thầm thay thế dữ liệu sai nếu nó che mất nguyên nhân.

Khi hai tư thế gần nhau, nhánh Nlerp trả kết quả chuẩn hóa. Khi đầu cuối chỉ khác dấu, nó cũng không đi qua quaternion 0. Với t=1, kết quả có thể bằng `-target` theo thành phần nhưng vẫn là tư thế đích; vì vậy phép thử dùng khoảng cách tư thế.

Ở đúng góc chênh 180°, hàm chọn một đại diện theo dữ liệu và phép tính hiện có. Nếu thiết kế bắt buộc “quay bên trái” trong trường hợp đó, cần thêm hợp đồng đường đi; bộ kiểm tra không nên áp một chiều ưu tiên chưa được thiết kế.

Các hàm chỉ xử lý các dữ kiện hữu hạn và quy mô số học thông thường của game. Ngưỡng `EPS = 1e-12` là chính sách của mô phỏng JavaScript này, không phải ngưỡng phù hợp cho mọi độ chính xác hoặc mọi dữ liệu nén. Phải chọn dung sai theo kiểu số và phép đo của hệ thống đích.

## 8. Chọn biểu diễn theo nhu cầu của một game

| Tình huống | Dữ liệu tác giả/điều khiển | Dữ liệu runtime nên cân nhắc | Điều cần bảo vệ |
| --- | --- | --- | --- |
| Game 2D quay trên một mặt phẳng | Một góc có chiều dương xác định | Góc hoặc quaternion quanh một trục | Quấn góc, nhiều vòng nếu có |
| Camera ngang/ngẩng, không lăn | Yaw tích lũy và pitch có giới hạn | Tư thế dựng từ hai tham số hoặc hệ cha–con | Không cho roll ngoài ý định, tránh đọc Euler làm lịch sử |
| Vật thể 3D tự do | Tư thế hoặc delta theo trục đã chọn | Quaternion đơn vị | Không gian của delta, thứ tự ghép, chuẩn |
| Hoạt ảnh chuyển giữa các tư thế | Keyframe tư thế và đường thời gian | Quaternion cùng chính sách dấu/nội suy | Trường hợp 180°, nhánh chuyển và ý định đường đi |
| Bánh xe, núm vặn, vật quay nhiều vòng | Góc không quấn, số vòng, vận tốc góc | Track riêng cộng tư thế để hiển thị | Không mất tiến độ khi chuyển sang quaternion |
| Đồ họa cần transform đầy đủ | Vị trí, quay, tỷ lệ, quan hệ cha | Transform/ma trận phù hợp engine | Không nhét scale hoặc shear vào quaternion |

Một quy trình nhập dữ liệu thực dụng có thể là:

1. Tác giả nhập góc cùng đơn vị/thứ tự và xem gizmo trục.
2. Lớp import kiểm tra metadata quy ước, không tự đoán từ số.
3. Runtime dùng một nguồn tư thế có thẩm quyền.
4. Bộ điều khiển tạo delta hoặc đích trong không gian đúng.
5. Lớp trình bày đọc tư thế và có thể phân rã Euler chỉ để hiển thị.
6. Tệp lưu giữ track quay riêng nếu luật hoặc hoạt ảnh cần lịch sử.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa có thể kiểm tra |
| --- | --- | --- |
| Cộng một góc vào `q.y` | Hỏng ý nghĩa quaternion; không phải yaw | Tạo delta bằng trục–góc hoặc API quay và ghép đúng phía |
| Ghi `[0,0,0,0]` làm tư thế ban đầu | Chuẩn không hợp lệ, có thể gây NaN | Dùng identity của thư viện và kiểm tra khi nạp dữ liệu |
| Đổi thứ tự Euler để “hết mọi gimbal lock” | Chỉ chuyển vùng kỳ dị | Chọn mô hình điều khiển đúng bài toán; giữ tư thế bằng quaternion khi cần |
| So sánh bốn thành phần để quyết định “đã tới đích” | `q` và `-q` bị coi là khác | Dùng góc sai lệch hoặc phép so sánh tư thế của thư viện |
| Trộn độ từ UI với radian của công thức | Quay sai rất lớn nhưng số vẫn hữu hạn | Đổi đơn vị tại một ranh giới và kiểm thử 90°/π/2 |
| Dùng cùng phép nhân cho world và local | Cảm giác điều khiển thay đổi khi đối tượng đã quay | Chốt không gian trục và kiểm tra vector trên hai tư thế ban đầu |
| Slerp đầu/cuối rồi mong có hai vòng | Không có dữ kiện về số vòng | Giữ track góc hoặc keyframe trung gian có ý nghĩa |
| Chuẩn hóa quaternion lấy trực tiếp từ transform có shear | Không tự loại bỏ được mọi sai lệch của phép phân rã | Tách phần quay theo API/hợp đồng transform; kiểm tra trực chuẩn |

Không chép một quaternion giữa hai hệ khác quy ước bằng cách chỉ đổi thứ tự phần tử rồi cho là xong. Thứ tự thành phần chỉ là định dạng lưu trữ; đổi hệ trục hay đổi phép quay chủ động/thụ động là phép biến đổi ý nghĩa khác. Dùng một adapter và kiểm tra identity, từng trục 90°, một phép ghép hai trục và một trường hợp parent/local.

## Bài thực hành

### Bài 1. Nhận diện không giao hoán và không gian delta

Theo đúng hợp đồng của bài, vật thể ban đầu là identity, hướng trước `-Z`, hướng trên `+Y`.

1. Tính hướng trước sau khi quay X +90° rồi Y +90° quanh trục cố định.
2. Đổi thứ tự hai phép quay và tính lại.
3. Vật thể đã có yaw Y +90°. Tính hướng trước sau một delta X +90° trong local, rồi trong world.
4. Viết hai assertion vector có thể bắt lỗi người lập trình dùng cùng công thức cho cả hai trường hợp local và world.

Đầu ra: bốn vector kết quả, hai biểu thức tích và cặp assertion. Không được chỉ ghi rằng “thứ tự quan trọng”.

### Bài 2. Chuyển cảnh qua ranh giới góc

Một bệ dùng yaw 170° làm đầu và yaw -170° làm đích, cần đường ngắn trong 2 giây. Dùng hai đầu cố định và Slerp theo hợp đồng của mẫu.

1. Tính góc quay ngắn tổng cộng và sai lệch còn lại ở thời điểm 0,5 giây.
2. Tính hướng trước tại thời điểm 1 giây.
3. Một lập trình viên thay đích quaternion bằng dấu đối của nó. Điều gì phải giữ nguyên về đường tư thế và đầu cuối?
4. Nếu yêu cầu mới là quay dương 380° rồi kết thúc ở tư thế đích, vì sao hai đầu hiện tại không đủ? Nêu dữ liệu cần thêm.

Đầu ra: kết quả số, vector giữa đoạn và một mô tả dữ liệu đường hoạt ảnh mới. Phải phân biệt góc quaternion trả về theo đường ngắn với tiến độ quay có chiều.

### Bài 3. Chọn dữ liệu và kiểm thử hệ phân cấp

Một hộp nằm dưới cha có yaw world +30°. Đích world của hộp là yaw +80°. Chưa có scale/shear. Ngoài ra một núm ở cạnh hộp phải ghi nhận đã quay dương hai vòng để mở một khoang trang trí trong game.

1. Tính quaternion local đích của hộp dưới dạng tích và nêu yaw local tương ứng.
2. Nếu cha đổi yaw thành -20° trong khi vẫn muốn giữ đích world +80°, tính yaw local mới.
3. Đề xuất dữ liệu lưu cho núm sao cho tải lại không mất số vòng; không dùng một quaternion cuối làm toàn bộ trạng thái.
4. Nêu ba ca thử bao gồm trường hợp quaternion dấu đối và trạng thái dữ liệu không hợp lệ.

Đầu ra: hai giá trị góc local, hợp đồng dữ liệu núm và các ca thử với kết quả mong đợi.

### Bài 4. Chọn đúng lịch quay khi thay yêu cầu giữa đoạn

Một bệ độc lập bắt đầu ở identity, muốn tới yaw +90°. Dùng hợp đồng thuận tay phải, world Y, radian trong mã như bài; không có cha hoặc scale. Nhóm đang cân nhắc ba chính sách:

- **A:** chuyển giữa hai tư thế cố định trong 2 giây bằng Slerp, lấy hệ số từ tổng thời gian đã trôi.
- **B:** bám một đích cố định bằng suy giảm mũ, `lambda = ln(2)` mỗi giây.
- **C:** quay đường ngắn với tốc độ góc tối đa 30°/giây.

1. Với từng chính sách, lập bảng yaw đã đạt và góc còn lại ở giây 1 và giây 2. Nêu chính sách nào bảo đảm tới đích ở giây 2 theo dữ kiện này.
2. Riêng A, tại giây 1 nhóm đổi đích thành yaw +180° và yêu cầu hoàn tất đoạn mới sau đúng 1 giây nữa. Chốt đầu đoạn mới ở tư thế hiện tại; tính yaw ở giây 1,5 và giây 2. Viết giả mã hoặc đoạn gọi hàm của mẫu để thể hiện đầu đoạn được giữ cố định và đồng hồ đoạn được đặt lại, không dùng đầu identity cũ.
3. Đề xuất ba ca kiểm tra: tổng 2 giây được chia thành bước 0,5 hoặc 0,25 giây; đồng hồ không tiến khi game tạm dừng; và một `dt` âm do dữ liệu thời gian sai. Nêu kết quả mong đợi và chính sách từ chối cho mỗi ca. Không yêu cầu suy giảm mũ phải tới đích hữu hạn hoặc dùng `lambda` như độ/giây.

Đầu ra: hai bảng góc, đoạn mã tái lập A khi đổi đích và ba ca kiểm tra có điều kiện đạt rõ ràng. Các bảng chỉ xét mục tiêu cố định trong từng đoạn, không suy kết quả sang đích di chuyển liên tục.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** X rồi Y cho `(0,1,0)`; Y rồi X cho `(-1,0,0)`. Khi yaw đã là `qY90`, local X dùng `qY90 * qX90` nên hướng trước `(0,1,0)`, còn world X dùng `qX90 * qY90` nên hướng trước `(-1,0,0)`. Hai assertion cụ thể, dùng các hàm và biến `qx90`, `qy90` của mẫu:

```javascript
nearVec(rotateVector(compose(qy90, qx90), FORWARD), [0, 1, 0]);
nearVec(rotateVector(compose(qx90, qy90), FORWARD), [-1, 0, 0]);
```

Nếu cả hai đường local/world bị cài bằng cùng thứ tự, ít nhất một assertion thất bại. Kiểm tra thêm hướng trên giúp không chỉ nghiệm thu một vector trong một tình huống đặc biệt.

**Bài 2.** Đường ngắn tổng cộng 20°. Sau 0,5/2 = 1/4 đoạn, đã quay 5° và còn 15°. Ở 1 giây, yaw trên đường là 180° nên hướng trước `(0,0,1)`. Đổi dấu quaternion đích không đổi tư thế hay đường ngắn do thuật toán thống nhất bán cầu; thành phần kết quả có thể đổi dấu nhưng không được nghiệm thu bằng bằng nhau từng số. Yêu cầu dương 380° từ 170° kết thúc ở góc tích lũy 550°, tương đương yaw -170°. Cần track từ 170° tới 550° quanh world Y, giữ chiều và góc không quấn; dựng tư thế từ track thay vì Slerp chỉ hai đầu.

**Bài 3.** `qLocal = inverse(qParent) * qWorldTarget`. Với hai phép quay cùng world Y, yaw local là 80°−30° = 50°. Khi cha là -20°, yaw local là 100°. Với núm, một hợp đồng có thể giữ góc tích lũy radian quanh trục local xác định, tiến độ/điều kiện mở và phiên bản dữ liệu; hoặc giữ số vòng nguyên cùng phần góc lẻ theo quy ước rõ. Không coi quaternion identity là chứng cứ đã quay đủ hai vòng. Ba ca thử hợp lý: ghép cha 30°/con50° nhận world80°; đổi dấu tư thế đích vẫn có cùng trục world; nạp quaternion0 hoặc góc tích lũy không hữu hạn bị từ chối trước khi cập nhật trạng thái. Có thể thêm ca tải lại ở 1,75 vòng rồi quay tiếp 0,25 vòng chỉ mở khoang một lần.

**Bài 4.** A dùng cùng hai đầu cho mọi lần lấy mẫu; B có sai lệch ban đầu 90° và giảm một nửa mỗi giây; C chỉ tiến tối đa 30° mỗi giây. Vì các tư thế đều quanh cùng một trục và đoạn ngắn hơn 180°, có thể ghi kết quả thành yaw để kiểm tra:

| Chính sách | Yaw ở giây 1 | Sai lệch ở giây 1 | Yaw ở giây 2 | Sai lệch ở giây 2 |
| --- | ---: | ---: | ---: | ---: |
| A, thời lượng 2 giây | 45° | 45° | 90° | 0° |
| B, lambda = ln(2) | 45° | 45° | 67,5° | 22,5° |
| C, tối đa 30°/giây | 30° | 60° | 60° | 30° |

Chỉ A bảo đảm tới đích vào giây 2 trong tình huống này. B tiến tiệm cận; C sẽ cần 3 giây nếu đích không đổi. Chia bước nhỏ hơn không làm B hay C có cùng hợp đồng với A.

Khi đổi đích của A ở giây 1, đầu mới là yaw45°, không phải identity. Đoạn mới dài 135° trong một giây:

| Thời điểm toàn cục | Thời gian đoạn mới | Yaw mong đợi |
| --- | ---: | ---: |
| 1 giây | 0 giây | 45° |
| 1,5 giây | 0,5 giây | 112,5° |
| 2 giây | 1 giây | 180° |

Đoạn gọi dưới dùng lại các hàm của mẫu; hai biến `newStart` và `newTarget` là snapshot không đổi trong đoạn mới, mỗi lần lấy mẫu không thay đầu đoạn bằng kết quả trước đó:

```javascript
const originalTarget = axisAngle([0, 1, 0], rad(90));
const newStart = fixedTransition(IDENTITY, originalTarget, 1, 2);
const newTarget = axisAngle([0, 1, 0], rad(180));
const atOnePointFive = fixedTransition(newStart, newTarget, 0.5, 1);
const atTwo = fixedTransition(newStart, newTarget, 1, 1);
nearVec(rotateVector(atOnePointFive, FORWARD),
  [-Math.sin(rad(112.5)), 0, -Math.cos(rad(112.5))]);
sameOrientation(atTwo, newTarget);
```

Ba ca thử phải kiểm tra đúng chính sách:

- **Phân chia thời gian:** trước khi đổi đích, lấy A ở tổng `elapsed=2` sau bốn bước 0,5 hoặc tám bước 0,25; cả hai phải bằng tư thế yaw90°. Với B, sau tổng hai giây và đích cố định, hai cách chia phải xấp xỉ yaw67,5° theo dung sai của mẫu; không kỳ vọng đích yaw90°. C ở cả hai cách chia phải xấp xỉ yaw60°.
- **Tạm dừng:** nếu đồng hồ mô phỏng dừng ở giây 1, mọi lần vẽ trong thời gian pause dùng cùng `elapsed` hoặc `dt=0`; tư thế không đổi. Khi tiếp tục, chỉ cộng thời gian mô phỏng mới, không đưa toàn bộ thời gian treo vào một bước.
- **Thời gian sai:** `damp` và `constantSpeed` phải ném lỗi khi `dt<0`, trước khi người gọi gán lại tư thế. Với A, ranh giới đồng hồ cũng từ chối delta âm và không giảm `elapsed`; chỉ kiểm tra `elapsed>=0` trong `fixedTransition` chưa bắt được một bước đi lùi từ 1 xuống 0,9. Giữ tư thế hợp lệ trước đó và báo lỗi đồng hồ, không tự diễn giải delta âm thành quay ngược.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một vector hướng trước chưa đủ để xác định roll của vật thể?
2. Gimbal lock ở bộ góc có đồng nghĩa với việc vật thể không thể quay theo một trục vật lý nào nữa không?
3. Vì sao `slerp(current, target, 0.1)` mỗi frame không có cùng ý nghĩa với chuyển cố định trong một giây?
4. Tại sao chuẩn hóa một quaternion có chuẩn bằng 0 không phải một cách sửa dữ liệu quay hợp lệ?
5. Khi nào liên hợp quaternion bằng nghịch đảo, và vì sao không được chuẩn hóa quaternion thuần của vector ở giữa phép sandwich?
6. Khi hai tư thế chênh đúng 180°, vì sao chỉ hai đầu mút chưa đủ nghiệm thu yêu cầu “luôn quay bên trái”?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Vẫn có thể quay quanh chính vector hướng trước mà vector đó không đổi; cần dữ kiện về một hướng khác hoặc cả khung tư thế.
2. Không. Sự phụ thuộc nằm ở tham số Euler tại vùng kỳ dị; tư thế trong không gian vẫn có ba bậc tự do. Dùng quaternion không biến một bộ điều khiển cố ý hạn chế thành tự do, nhưng tránh phải đi qua bộ tham số kỳ dị để lưu/ghép tư thế.
3. Nó tiến một tỷ lệ sai lệch sau mỗi lời gọi, nên số lần gọi trong một giây ảnh hưởng kết quả. Chuyển cố định phải dùng điểm đầu giữ nguyên và thời gian đã trôi; bám đích theo suy giảm mũ lại là một yêu cầu khác.
4. Không tồn tại hướng của vector bốn chiều 0 để giữ lại khi chia cho chuẩn. Cần chính sách từ chối/khôi phục đã xác định, không coi kết quả NaN hoặc một identity tự sinh là phép quay vốn có của dữ liệu đó.
5. Với quaternion đơn vị, chuẩn bình phương bằng 1 nên nghịch đảo bằng liên hợp; với quaternion khác 0 nói chung còn phải chia cho chuẩn bình phương. Quaternion thuần của vector mang cả độ dài vector; chuẩn hóa trung gian đó sẽ làm mất độ dài, nên phép quay không còn bảo toàn đại lượng đầu vào.
6. Hai chiều quanh trục thích hợp đều có thể là đường ngắn 180°. Chọn dấu do số học hoặc thư viện không thay thế ý định thiết kế; cần thêm trục/chiều, một tư thế trung gian hoặc track, rồi kiểm tra đường đi chứ không chỉ tư thế cuối.

</details>

## Checklist nghiệm thu biểu diễn quay

- [ ] Ghi rõ hệ trục, hướng trước, đơn vị góc, thứ tự thành phần và nghĩa của phép nhân.
- [ ] Mỗi bộ Euler có thứ tự trục và quy ước cố định/nội tại, không chỉ ba số.
- [ ] Có phép thử hai thứ tự X/Y bằng vector để bắt lỗi không giao hoán.
- [ ] Phân biệt nguồn tư thế local/world và kiểm tra `qParent * qLocal` với đích world.
- [ ] Từ chối quaternion 0 hoặc không hữu hạn; không ghi NaN vào tư thế runtime.
- [ ] So sánh tư thế bằng sai lệch góc và kiểm tra cặp `q`/`-q`, không chỉ bốn thành phần.
- [ ] Giữ nguyên độ dài vector khi áp phép sandwich, chỉ chuẩn hóa dữ liệu phép quay.
- [ ] Chọn rõ chuyển đúng hạn, bám suy giảm mũ hay tốc độ góc tối đa và thử với hai cách chia thời gian.
- [ ] Chốt chính sách pause, delta thời gian âm và tái lập đầu đoạn khi đổi đích.
- [ ] Lưu track góc/số vòng riêng khi nhiều vòng là yêu cầu; thử tải lại giữa vòng và tránh cấp kết quả lặp.
- [ ] Nếu cần một chiều ở 180°, có dữ liệu đường đi bổ sung và ca thử; không suy scale/shear từ quaternion.

## Ghi nhớ

Euler hữu ích cho tham số có ý nghĩa và giới hạn rõ. Quaternion đơn vị hữu ích cho tư thế, ghép và nội suy khi quy ước đã chốt. Cả hai không thay thế dữ liệu thời gian hoặc lịch sử quay; hãy nghiệm thu bằng vector, đường đi và điều kiện biên của đúng yêu cầu.

## Tài liệu tham khảo

- [Godot Engine — Quaternion](https://docs.godotengine.org/en/stable/classes/class_quaternion.html): tra quaternion đơn vị, trục–góc, phép nhân và nội suy; đối chiếu quy ước Euler nội tại YXZ của API thay vì áp thứ tự fixed XYZ của ví dụ vào engine.
- [Godot Engine — Using 3D transforms](https://docs.godotengine.org/en/stable/tutorials/3d/using_transforms.html): đọc vấn đề thứ tự Euler, gimbal lock, phép quay trong không gian cha/local và độ trực chuẩn của transform. Các con số và mã bệ trưng bày là ví dụ riêng của bài.
- [Three.js — Quaternion](https://threejs.org/docs/pages/Quaternion.html): đối chiếu định dạng `[x,y,z,w]`, yêu cầu chuẩn hóa và các API ghép/nội suy; đọc hợp đồng mutating của từng phương thức khi chuyển mô hình hàm thuần sang thư viện.
- [Three.js — Euler](https://threejs.org/docs/pages/Euler.html): tra dữ liệu góc cùng thứ tự và việc mất thông tin số vòng khi đổi biểu diễn; không suy ra ý định hoạt ảnh chỉ từ tư thế hiện tại.
- [Unity 6.0 — Rotation and orientation in Unity](https://docs.unity3d.com/6000.0/Documentation/Manual/QuaternionAndEulerRotationsInUnity.html): ví dụ chính thức về sự khác nhau giữa góc hiển thị và tư thế lưu trữ; chú ý quy ước trục/đơn vị/thứ tự của Unity khác hợp đồng toán trong mã mẫu.
