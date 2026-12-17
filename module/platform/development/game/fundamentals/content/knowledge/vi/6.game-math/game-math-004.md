# Tích vô hướng, góc nhìn và tích có hướng

> Trọng tâm của bài học là chuyển những câu hỏi hình học như “ở phía trước không?”, “lệch bao nhiêu?” và “mặt này hướng về đâu?” thành phép tính có hợp đồng rõ ràng. Nguyên tắc cốt lõi là xác định đúng vector, không gian và quy ước dấu trước khi so sánh kết quả; một con số hợp lệ về toán học chưa chắc trả lời đúng câu hỏi của luật chơi.

## Mục tiêu học tập

- Tính và diễn giải tích vô hướng trong quan hệ giữa hai hướng hoặc giữa một độ dời và một trục đơn vị.
- Xây dựng phép kiểm tra vùng nhìn từ vị trí, hướng nhìn, khoảng cách và góc mở toàn phần.
- Phân biệt góc không dấu, góc có dấu trên một mặt phẳng và góc mở của camera.
- Sử dụng tích có hướng để xác định pháp tuyến, phía tương đối và một cơ sở trực chuẩn.
- Kiểm chứng các trường hợp vector không, trùng vị trí, song song, ngược hướng và sát biên số thực.

## 1. Chọn đúng hai vector trước khi nhân

Một nhân vật đang đứng ở `P` và nhìn theo hướng `f`. Một bảng tương tác ở `Q`. Muốn biết bảng có nằm gần hướng nhìn không, ta cần so sánh:

- `f`: hướng nhìn của nhân vật, trong không gian thế giới.
- `d = Q - P`: độ dời **từ nhân vật tới bảng**, cũng trong không gian thế giới.

Không so sánh `f` trực tiếp với `Q`. `Q` là vị trí tính từ gốc thế giới, không phải hướng từ nhân vật. Cũng không dùng `P - Q`, vì đó là hướng từ bảng quay lại nhân vật.

Ví dụ nhân vật ở `(2, 1, 3)`, bảng ở `(2, 1, -1)` và hướng nhìn là `(0, 0, -1)`:

\[
\mathbf d=(2,1,-1)-(2,1,3)=(0,0,-4).
\]

Bảng nằm thẳng phía trước, cách 4 đơn vị. Nếu thay gốc tọa độ bằng một phép tịnh tiến chung, quan hệ này phải giữ nguyên. Phép trừ hai vị trí bảo vệ tính chất đó; tích trực tiếp của hai vị trí thường không bảo vệ được.

### Hợp đồng tọa độ dùng trong bài

Để tránh một dấu “trái/phải” mang hai nghĩa, mọi ví dụ 3D dưới đây dùng:

| Thành phần | Quy ước của ví dụ |
| --- | --- |
| Trục X dương | Sang phải khi nhìn theo hướng trước mặc định |
| Trục Y dương | Lên trên |
| Trục Z dương | Ra phía sau hướng trước mặc định |
| Hướng trước mặc định | `(0, 0, -1)` |
| Không gian tính toán | Thế giới, sau khi các dữ kiện đã được đổi về cùng không gian |
| Đơn vị khoảng cách | Một đơn vị thế giới; ví dụ quy ước 1 đơn vị tương ứng 1 mét |
| Góc trong hàm lượng giác | Radian |
| Góc trong hồ sơ thiết kế | Độ, chuyển đổi tại ranh giới API |

Đây là hợp đồng cho nguyên mẫu học tập, không phải yêu cầu mọi engine dùng cùng hướng trước. Trong dự án thật, hướng trước của mô hình nhập vào có thể khác hướng trước của node. Khi đó phải chọn đúng hướng gameplay, không lấy nhầm một trục chỉ vì hình ảnh hiện đang quay thuận mắt.

Trong 2D dùng tọa độ màn hình với Y dương đi xuống, chiều quay nhìn thấy có thể ngược chiều trên giấy. Hãy kiểm tra bằng một cặp vector mẫu đã biết, thay vì đổi dấu cho đến khi một tình huống tình cờ chạy đúng.

## 2. Tích vô hướng: một số chứa quan hệ về hướng và độ lớn

Với hai vector ba chiều:

\[
\mathbf a=(a_x,a_y,a_z),\qquad \mathbf b=(b_x,b_y,b_z),
\]

tích vô hướng, còn gọi là *dot product*, là:

\[
\mathbf a\cdot\mathbf b=a_xb_x+a_yb_y+a_zb_z.
\]

Kết quả là một số, không phải vector. Với hai vector khác không và góc nhỏ giữa chúng là \(\theta\in[0,\pi]\):

\[
\mathbf a\cdot\mathbf b=\|\mathbf a\|\,\|\mathbf b\|\cos\theta.
\]

Điều kiện “khác không” rất quan trọng. Vector không nhân vô hướng với mọi vector đều ra 0, nhưng nó không có hướng để tạo thành một góc 90 độ.

### 2.1. Đọc dấu trước, đọc giá trị sau

Với hai vector khác không:

| Dấu của tích vô hướng | Góc giữa hai vector | Diễn giải theo hướng nhìn |
| --- | --- | --- |
| Dương | Nhỏ hơn 90° | Có thành phần hướng về phía trước |
| Xấp xỉ 0 theo ngưỡng đã chọn | Gần 90° | Gần ngang với trục nhìn |
| Âm | Lớn hơn 90° | Có thành phần hướng về phía sau |

“Ở nửa không gian phía trước” không có nghĩa là “ở trong vùng nhìn 60°”. Một điểm lệch 85° vẫn có dot dương nhưng nằm ngoài một vùng nhìn hẹp.

Đổi thứ tự hai vector không đổi dot: \(\mathbf a\cdot\mathbf b=\mathbf b\cdot\mathbf a\). Tuy nhiên, thay `Q - P` bằng `P - Q` là đổi dấu một vector, không phải đổi thứ tự phép nhân. Kết quả sẽ đổi dấu.

### 2.2. Khi nào dot bằng cosine?

Khi **cả hai vector đều là vector đơn vị**, có thể dùng dot trực tiếp như cosine:

\[
\hat{\mathbf a}\cdot\hat{\mathbf b}=\cos\theta.
\]

Ví dụ:

- `a = (0, 0, -2)`.
- `b = (3, 0, -3)`.
- Dot thô bằng 6, không thể đưa trực tiếp vào `acos`.
- Độ dài lần lượt là 2 và \(3\sqrt2\).
- Cosine bằng \(6/(2\times3\sqrt2)=1/\sqrt2\).
- Góc bằng 45°.

Chuẩn hóa phù hợp khi câu hỏi chỉ phụ thuộc hướng. Nếu đang tính thành phần của vận tốc hoặc độ dời theo một trục, không được chuẩn hóa đại lượng có độ lớn rồi mong giữ lại đơn vị ban đầu.

### 2.3. Một dot có thể giữ đơn vị của độ dời

Cho trục trước đơn vị `f` và độ dời `d`, đại lượng:

\[
s=\mathbf d\cdot\hat{\mathbf f}
\]

là thành phần có dấu của độ dời dọc trục trước, có cùng đơn vị với `d`. Nếu `d = (3, 0, -4)` và `f = (0, 0, -1)`, ta có `s = 4`: điểm cách 4 đơn vị về phía trước theo trục, dù khoảng cách Euclid là 5.

Hai con số 4 và 5 trả lời hai câu hỏi khác nhau. Nếu luật quy định bán kính tương tác tối đa 4,5, điểm này nằm ngoài. Nếu luật chỉ giới hạn chiều sâu trước mặt 4,5 và có giới hạn ngang riêng, kết quả có thể khác.

Đây cũng là lý do không nên đặt tên biến chung chung `distance` cho một dot với trục. Tên như `forwardOffset` hoặc `signedDepth` giữ được ý nghĩa khi người khác đọc mã.

## 3. Góc nhìn: so cosine khi chỉ cần một quyết định

### 3.1. Góc mở toàn phần khác góc lệch tối đa

Giả sử thiết kế ghi vùng nhìn có **góc mở toàn phần 90°** đối xứng quanh hướng trước. Mỗi phía chỉ được lệch tối đa:

\[
\alpha=90^\circ/2=45^\circ.
\]

Với hướng trước đơn vị `f` và hướng từ người quan sát tới điểm đơn vị `u`, điểm nằm trong giới hạn góc khi:

\[
\hat{\mathbf f}\cdot\hat{\mathbf u}\ge\cos\alpha.
\]

Tại 90° toàn phần, ngưỡng là \(\cos45^\circ\approx0{,}70710678\). Đừng so với `cos(90°)`; phép so đó sẽ mở vùng nhìn thành một nửa không gian trước mặt.

Khi \(\theta\in[0,\pi]\), cosine giảm khi góc tăng. Vì thế góc nhỏ hơn hoặc bằng ngưỡng tương ứng dot lớn hơn hoặc bằng ngưỡng cosine. Chiều của bất đẳng thức không được đảo.

Trong nguyên mẫu, cấu hình chỉ chấp nhận góc mở toàn phần lớn hơn 0° và không vượt 180°. Đây là giới hạn chủ động của API. Một bài toán cần quan sát rộng hơn 180° phải mở rộng hợp đồng và kiểm tra riêng, không lén ép cấu hình về 180°.

### 3.2. Không cần gọi `acos` cho từng ứng viên

Nếu chỉ cần câu trả lời đúng/sai, phép so cosine là đủ. Tính góc chỉ phục vụ chẩn đoán, hiển thị số hoặc một luật thật sự dựa vào đại lượng góc.

Khi cần góc không dấu:

\[
\theta=\arccos\left(\operatorname{clamp}(\hat{\mathbf f}\cdot\hat{\mathbf u},-1,1)\right).
\]

Do sai số làm tròn, dot của hai vector đơn vị có thể nhỉnh hơn 1 một lượng nhỏ. Chặn miền trước `acos` xử lý sai số ấy. Nó không sửa được dữ liệu sai: một vector không hợp lệ hoặc dot thô bằng 6 vẫn phải bị phát hiện trước, không được “chữa” thành góc 0° bằng `clamp`.

Đổi từ độ sang radian bằng `degrees * Math.PI / 180`; đổi ngược bằng `radians * 180 / Math.PI`. Giữ tên biến có hậu tố `Deg` hoặc `Rad`, nhất là tại ranh giới với cấu hình.

### 3.3. Vùng nhìn không tự chứng minh khả năng quan sát

Một phép kiểm tra nhận biết đầy đủ thường có nhiều điều kiện độc lập:

```mermaid
flowchart TD
    A["Đọc vị trí và hướng cùng không gian"] --> B["Xác thực cấu hình và dữ liệu hữu hạn"]
    B --> C["Tính độ dời và khoảng cách"]
    C --> D{"Gần trùng vị trí?"}
    D -->|"Có"| E["Áp dụng chính sách không có hướng"]
    D -->|"Không"| F["Chuẩn hóa hướng tới điểm"]
    F --> G["So dot với cosine nửa góc mở"]
    G --> H["Kết hợp giới hạn tầm và bằng chứng che khuất"]
    E --> H
    H --> I["Trả kết quả cùng lý do"]
```

Dot không biết giữa hai điểm có bức tường hay không. Kiểm tra che khuất cần dữ kiện của cảnh, chẳng hạn truy vấn vật lý có mặt nạ lớp và điểm kết thúc phù hợp. Trong ví dụ của bài, dữ kiện che khuất được truyền sẵn bằng boolean; mã không giả vờ dựng một hệ raycast hoàn chỉnh.

Điểm nằm trong cone gameplay cũng chưa chắc nằm trong khung camera. Khung hình phối cảnh thường có dạng chóp cụt, tỷ lệ khung hình và hai biên ngang/dọc; một cone tròn chỉ là mô hình khác. Không lấy kết quả của hai hệ thống thay thế cho nhau nếu luật chưa định nghĩa mối quan hệ.

### 3.4. Cone 3D và góc nhìn trên mặt đất

Một cone 3D dùng đầy đủ `(x, y, z)`. Điểm ở cao phía trước có thể bị loại vì lệch hướng nhìn theo phương đứng.

Nếu luật của nhân vật chỉ quan tâm hướng trên mặt đất XZ, ta phải chiếu hướng trước và độ dời xuống mặt phẳng đó **trước khi chuẩn hóa**. Sau đó đặt thêm giới hạn độ cao nếu cần. Kết quả là một hình khác, không còn cùng phép kiểm tra 3D ban đầu.

Ví dụ `d = (0, 5, -3)`:

- Khoảng cách 3D là \(\sqrt{34}\approx5{,}831\).
- Góc với `(0, 0, -1)` xấp xỉ 59,04°: ngoài cone toàn phần 90°.
- Chiếu xuống XZ được `(0, 0, -3)`: góc ngang 0°.
- Nhân vật có được tương tác với điểm cao 5 đơn vị hay không là quyết định của luật, không phải một lỗi của dot.

## 4. Tích có hướng: hướng vuông góc và thứ tự có ý nghĩa

Với hai vector 3D, tích có hướng, còn gọi là *cross product*, là:

\[
\mathbf a\times\mathbf b=
(a_yb_z-a_zb_y,\;a_zb_x-a_xb_z,\;a_xb_y-a_yb_x).
\]

Kết quả là vector vuông góc với cả hai đầu vào khi chúng không song song. Độ lớn bằng:

\[
\|\mathbf a\times\mathbf b\|=\|\mathbf a\|\,\|\mathbf b\|\sin\theta.
\]

Vì vậy cross của hai vector đơn vị **không nhất thiết có độ dài 1**. Nó có độ dài 1 khi hai vector đơn vị vuông góc, nhỏ hơn khi góc gần 0° hoặc 180°.

### 4.1. Đổi thứ tự là đảo hướng

\[
\mathbf b\times\mathbf a=-(\mathbf a\times\mathbf b).
\]

Theo công thức của bài:

- `(1, 0, 0) × (0, 1, 0) = (0, 0, 1)`.
- `(0, 1, 0) × (1, 0, 0) = (0, 0, -1)`.

Không nên nhớ “cross luôn cho vector bên phải”. Nó chỉ cho kết quả khi đã chốt thứ tự hai vector và hệ trục. Trong cùng một hệ trục, đổi thứ tự đủ để đổi dấu.

### 4.2. Pháp tuyến của một tam giác

Với các điểm `A`, `B`, `C` trong cùng không gian:

\[
\mathbf n_{raw}=(B-A)\times(C-A),\qquad
\hat{\mathbf n}=\mathbf n_{raw}/\|\mathbf n_{raw}\|.
\]

Nếu ba điểm thẳng hàng hoặc hai điểm trùng nhau, `n_raw` bằng 0: tam giác không xác định được hướng mặt từ công thức này. Không chuẩn hóa nó rồi chọn bừa `(0, 1, 0)` mà không báo cho bên gọi.

Đảo thứ tự `B` và `C` đảo pháp tuyến. Đây là một cơ sở để hiểu thứ tự đỉnh, mặt trước/mặt sau và hướng hình học của một mặt. Tuy nhiên, quy ước culling và cách tính normal của engine còn phải đọc theo đúng API. Mặt có biến đổi tỉ lệ âm hoặc có scale không đồng đều cũng không thể xử lý bằng cách tùy tiện biến đổi normal như một điểm.

Trong phạm vi bài này ta tính normal trực tiếp từ ba điểm thế giới đã biết, chưa triển khai pipeline shader, normal map hoặc chuyển normal giữa các không gian.

### 4.3. Dựng trục phải và trục lên

Cho hướng trước đơn vị `f` và gợi ý hướng lên đơn vị `uHint`, có thể dựng:

\[
\mathbf r=\operatorname{normalize}(\mathbf f\times\mathbf u_{Hint}),
\qquad
\mathbf u=\operatorname{normalize}(\mathbf r\times\mathbf f).
\]

Với `f = (0, 0, -1)` và `uHint = (0, 1, 0)`, kết quả là:

- `r = (1, 0, 0)`.
- `u = (0, 1, 0)`.
- Ba trục `r`, `u`, `-f` tạo thành cơ sở theo thứ tự X, Y, Z của hợp đồng.

Nếu `f` gần song song hoặc ngược hướng `uHint`, cross có độ lớn gần 0. Trục phải sẽ không ổn định. API mẫu báo lỗi để lớp điều khiển quyết định: giữ cơ sở hợp lệ ở khung trước, giới hạn hướng nhìn, hoặc chọn gợi ý lên khác theo một chính sách đã thử. Hàm toán học không tự đổi chính sách camera.

## 5. Góc có dấu cần một mặt phẳng và một chiều dương

### 5.1. Vì sao `acos` không cho biết trái hay phải?

Hai điểm đối xứng trái/phải quanh hướng trước có cùng cosine. Vì vậy `acos(dot)` trả cùng góc không dấu. Muốn phân biệt phía, cần thêm một trục pháp tuyến của mặt phẳng đang xét.

Với mặt đất có pháp tuyến đơn vị `n`, chiếu hai vector vào mặt phẳng:

\[
\mathbf a_p=\mathbf a-\mathbf n(\mathbf a\cdot\mathbf n),
\qquad
\mathbf b_p=\mathbf b-\mathbf n(\mathbf b\cdot\mathbf n).
\]

Nếu một hình chiếu gần 0, hướng trong mặt phẳng không xác định. Ví dụ một hướng nhìn thẳng đứng không cho biết góc quay ngang của nhân vật bằng phép chiếu này.

Sau khi chuẩn hóa hai hình chiếu:

\[
\phi=\operatorname{atan2}
\left(
\mathbf n\cdot(\hat{\mathbf a}_p\times\hat{\mathbf b}_p),
\hat{\mathbf a}_p\cdot\hat{\mathbf b}_p
\right).
\]

`atan2` nhận thành phần tương ứng sine trước, cosine sau. Nó giữ được góc phần tư, khác với lấy `atan(sine / cosine)`. Đầu ra nằm trong khoảng từ −π tới π theo quy ước của hàm; trong trường hợp ngược hướng đúng 180°, hướng quay ngắn nhất không duy nhất.

### 5.2. Ví dụ dấu cụ thể

Chọn `n = (0, 1, 0)` và `a = (0, 0, -1)`:

| Hướng `b` | Góc quanh +Y theo công thức | Diễn giải khi nhìn về −Z |
| --- | --- | --- |
| `(0, 0, -1)` | 0° | Thẳng trước |
| `(1, 0, 0)` | −90° | Sang phải |
| `(-1, 0, 0)` | +90° | Sang trái |
| `(0, 0, 1)` | Hai phía đều có thể là nửa vòng | Phía sau, không có bên quay ngắn nhất duy nhất |

Trong giao diện của nguyên mẫu, ta muốn **phải dương, trái âm**, nên `yawRightDeg = -phi * 180 / PI`. Dấu trừ là một phép đổi quy ước có chủ đích, không phải sửa một công thức cross bị sai.

Chỉ dùng dấu của `n · (a × b)` cũng phân biệt được phía khi hai vector không cùng đường thẳng. Nhưng giá trị bằng 0 không phân biệt thẳng trước và thẳng sau; phải đọc thêm dot. Gần 180°, nhiễu nhỏ có thể làm dấu qua lại. Một bộ điều khiển cần quay liên tục nên có quy tắc giữ chiều quay hoặc hướng trước đó, thay vì yêu cầu phép tính ở một khung tự giải quyết toàn bộ lịch sử.

## 6. Ví dụ hoàn chỉnh: đọc bảng tương tác ở “Sân đèn”

### 6.1. Luật hình học của nguyên mẫu

Trong game khám phá giả định, một nhân vật đứng ở sân và đọc những bảng có hướng gần trước mặt. Ví dụ chỉ xây **lõi truy vấn hình học**, không có engine, renderer hoặc dữ liệu vật lý thật.

Quy tắc:

1. Mỗi bảng được đại diện bằng một điểm thế giới, không phải toàn bộ khối va chạm.
2. Cone nhìn là cone 3D, góc mở toàn phần 90°, khoảng cách tối đa 6 đơn vị.
3. Điểm trên biên được chấp nhận với sai số tính toán nhỏ đã ghi rõ.
4. Điểm trong phạm vi `1e-6` đơn vị được coi là gần trùng vị trí: không tính góc, vẫn có thể đọc nếu không bị che. Đây là chính sách của ví dụ.
5. Hướng trước không hợp lệ luôn báo lỗi, kể cả khi điểm trùng vị trí.
6. Che khuất là boolean đầu vào đã được hệ thống khác xác định. Nó không được suy ra từ dot.
7. Hàm không phát sự kiện, không tăng tiến độ và không sửa dữ liệu đầu vào; nó chỉ trả kết quả cùng lý do.

Các hằng sai số được tách theo đại lượng:

- `LENGTH_EPS`: đơn vị khoảng cách thế giới.
- `DIR_EPS`: ngưỡng độ lớn để xác nhận một vector định hướng có nghĩa trong API mẫu.
- `COS_EPS`: sai số không thứ nguyên khi so cosine.
- `AREA_EPS`: ngưỡng độ lớn của cross hai cạnh, đơn vị diện tích thế giới.

Không có một `epsilon` dùng đúng cho mọi thang đo. Các giá trị trong phòng thử nhỏ này phải được rà lại nếu thế giới chuyển từ đơn vị mét sang milimét hoặc có tọa độ rất lớn.

### 6.2. Chương trình Node.js tự chứa

Lưu toàn bộ khối dưới thành `san-den.cjs` rồi chạy `node san-den.cjs`. Chương trình không cần gói ngoài, không đọc tệp hay truy cập mạng. Phần kiểm tra ở cuối giúp người học đối chiếu mô hình trước khi ghép nó vào engine.

```javascript
"use strict";
const assert = require("node:assert/strict");

const LENGTH_EPS = 1e-6;
const DIR_EPS = 1e-10;
const COS_EPS = 1e-10;
const AREA_EPS = 1e-10;
const LIMIT = 1e9;
const UP = [0, 1, 0];
const deg = radians => radians * 180 / Math.PI;
const rad = degrees => degrees * Math.PI / 180;
const clamp = (x, lo, hi) => Math.max(lo, Math.min(hi, x));

function vector(v, name) {
  if (!Array.isArray(v) || v.length !== 3 ||
      ![0, 1, 2].every(i => Number.isFinite(v[i]) && Math.abs(v[i]) <= LIMIT)) {
    throw new TypeError(name + " must be a finite 3D vector in range");
  }
  return v;
}
function dot(a, b) {
  return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
}
function cross(a, b) {
  return [
    a[1] * b[2] - a[2] * b[1],
    a[2] * b[0] - a[0] * b[2],
    a[0] * b[1] - a[1] * b[0]
  ];
}
function sub(a, b) { return a.map((x, i) => x - b[i]); }
function scale(v, k) { return v.map(x => x * k); }
function length(v) { return Math.hypot(...v); }
function unit(v, name) {
  const size = length(v);
  if (!Number.isFinite(size) || size <= DIR_EPS) {
    throw new RangeError(name + " has no usable direction");
  }
  return scale(v, 1 / size);
}
function projectedUnit(v, n) {
  const p = sub(v, scale(n, dot(v, n)));
  const size = length(p);
  return size <= DIR_EPS ? null : scale(p, 1 / size);
}

function signedAngleOnPlane(a, b, normal) {
  const n = unit(vector(normal, "normal"), "normal");
  const aa = unit(vector(a, "a"), "a");
  const bb = unit(vector(b, "b"), "b");
  const pa = projectedUnit(aa, n);
  const pb = projectedUnit(bb, n);
  if (!pa || !pb) return null;
  const cosine = clamp(dot(pa, pb), -1, 1);
  const sine = dot(n, cross(pa, pb));
  // Near a half-turn, this API does not choose a preferred turn side.
  if (Math.abs(sine) <= COS_EPS && cosine < 0) return null;
  return Math.atan2(sine, cosine);
}

function makeBasis(forward, upHint) {
  const f = unit(vector(forward, "forward"), "forward");
  const hint = unit(vector(upHint, "upHint"), "upHint");
  const right = unit(cross(f, hint), "forward cross upHint");
  const up = unit(cross(right, f), "corrected up");
  return { right, up, forward: f };
}

function triangleNormal(a, b, c) {
  vector(a, "A"); vector(b, "B"); vector(c, "C");
  const raw = cross(sub(b, a), sub(c, a));
  const size = length(raw);
  return size <= AREA_EPS ? null : scale(raw, 1 / size);
}

function prepareObserver(observer, config) {
  if (!observer || !config) throw new TypeError("missing configuration");
  const position = [...vector(observer.position, "position")];
  const forward = unit(vector(observer.forward, "forward"), "forward");
  const { range, fullAngleDeg } = config;
  if (!Number.isFinite(range) || range <= 0 || range > LIMIT) {
    throw new RangeError("range must be in (0, LIMIT]");
  }
  if (!Number.isFinite(fullAngleDeg) ||
      fullAngleDeg <= 0 || fullAngleDeg > 180) {
    throw new RangeError("fullAngleDeg must be in (0, 180]");
  }
  const minCosine = Math.cos(rad(fullAngleDeg / 2));

  return function inspect(point, occluded = false) {
    vector(point, "point");
    if (typeof occluded !== "boolean") {
      throw new TypeError("occluded must be boolean evidence");
    }
    const delta = sub(point, position);
    const distance = length(delta);
    if (distance > range + LENGTH_EPS) {
      return { accepted: false, reason: "out_of_range", distance,
        cosine: null, angleDeg: null, yawRightDeg: null };
    }
    if (distance <= LENGTH_EPS) {
      return { accepted: !occluded,
        reason: occluded ? "occluded" : "coincident", distance,
        cosine: null, angleDeg: null, yawRightDeg: null };
    }
    const direction = scale(delta, 1 / distance);
    const cosine = clamp(dot(forward, direction), -1, 1);
    const angleDeg = deg(Math.acos(cosine));
    const signed = signedAngleOnPlane(forward, direction, UP);
    const yawRightDeg = signed === null ? null : -deg(signed);
    if (cosine + COS_EPS < minCosine) {
      return { accepted: false, reason: "outside_angle", distance,
        cosine, angleDeg, yawRightDeg };
    }
    return { accepted: !occluded,
      reason: occluded ? "occluded" : "in_cone", distance,
      cosine, angleDeg, yawRightDeg };
  };
}

const observer = { position: [2, 1, 3], forward: [0, 0, -5] };
const config = { range: 6, fullAngleDeg: 90 };
const inspect = prepareObserver(observer, config);
const boards = [
  { id: "A", p: [2, 1, -1] },
  { id: "B", p: [5, 1, 0] },
  { id: "C", p: [6, 1, 3] },
  { id: "D", p: [2, 1, 5] },
  { id: "E", p: [2, 1, -4] },
  { id: "F", p: [2, 6, 0] },
  { id: "G", p: [2, 1, 0], blocked: true },
  { id: "H", p: [2, 1, 3] },
  { id: "I", p: [0, 1, 0] }
];
const results = boards.map(b => ({ id: b.id, ...inspect(b.p, !!b.blocked) }));
console.table(results.map(r => ({
  id: r.id, accepted: r.accepted, reason: r.reason,
  angleDeg: r.angleDeg === null ? null : +r.angleDeg.toFixed(2),
  yawRightDeg: r.yawRightDeg === null ? null : +r.yawRightDeg.toFixed(2)
})));

assert.deepEqual(results.filter(r => r.accepted).map(r => r.id),
  ["A", "B", "H", "I"]);
assert.equal(results[2].reason, "outside_angle");
assert.equal(results[3].yawRightDeg, null);
assert.equal(results[4].reason, "out_of_range");
assert.equal(results[5].reason, "outside_angle");
assert.equal(results[6].reason, "occluded");
assert.equal(results[7].angleDeg, null);
assert(Math.abs(results[1].angleDeg - 45) < 1e-8);
assert(Math.abs(results[1].yawRightDeg - 45) < 1e-8);
assert(results[8].yawRightDeg < 0);
assert.throws(() => prepareObserver({ position: [0, 0, 0],
  forward: [0, 0, 0] }, config), RangeError);
assert.throws(() => prepareObserver(observer,
  { range: 6, fullAngleDeg: 360 }), RangeError);
assert.throws(() => inspect([NaN, 0, 0]), TypeError);
assert.throws(() => inspect([0, 0, 0], "false"), TypeError);

const basis = makeBasis([0, 0, -1], UP);
const nearVector = (actual, expected) =>
  actual.forEach((x, i) => assert(Math.abs(x - expected[i]) < 1e-8));
nearVector(basis.right, [1, 0, 0]);
nearVector(basis.up, UP);
nearVector(cross(basis.right, basis.up), [0, 0, 1]);
assert.throws(() => makeBasis(UP, UP), RangeError);
nearVector(triangleNormal([0, 0, 0], [1, 0, 0], [0, 1, 0]), [0, 0, 1]);
nearVector(triangleNormal([0, 0, 0], [0, 1, 0], [1, 0, 0]), [0, 0, -1]);
assert.equal(triangleNormal([0, 0, 0], [1, 0, 0], [2, 0, 0]), null);
assert.equal(signedAngleOnPlane(UP, [0, 0, -1], UP), null);
console.log("PASS: cone, signed angle, basis and triangle normal");
```

### 6.3. Đọc kết quả, không chỉ nhìn chữ PASS

| Bảng | Độ dời từ nhân vật | Kết quả | Ý nghĩa |
| --- | --- | --- | --- |
| A | `(0, 0, -4)` | Chấp nhận | Thẳng trước, còn trong tầm |
| B | `(3, 0, -3)` | Chấp nhận | Đúng biên góc 45°, phía phải |
| C | `(4, 0, 0)` | Ngoài góc | Ngang bên phải, dù vẫn gần |
| D | `(0, 0, 2)` | Ngoài góc | Thẳng sau; không chọn một chiều quay 180° |
| E | `(0, 0, -7)` | Ngoài tầm | Hướng đúng nhưng khoảng cách quá lớn |
| F | `(0, 5, -3)` | Ngoài góc | Góc ngang 0° không đủ cho cone 3D |
| G | `(0, 0, -3)` | Bị che | Phép thử hình học qua, bằng chứng che khuất loại |
| H | `(0, 0, 0)` | Gần trùng | Áp dụng chính sách riêng, không báo góc bằng 0° |
| I | `(-2, 0, -3)` | Chấp nhận | Lệch trái khoảng 33,69° |

Nhân vật có hướng thô dài 5 thay vì 1 nhưng kết quả không bị mở rộng. `prepareObserver` chuẩn hóa nó một lần và chốt cấu hình trong closure. Nếu vị trí, hướng hoặc cấu hình thay đổi, bên gọi phải chuẩn bị lại truy vấn ở thời điểm thích hợp. Việc chụp một snapshot nhỏ giúp mỗi đợt truy vấn dùng cùng một trạng thái quan sát, không trộn vị trí cũ với hướng mới.

### 6.4. Những quyết định thiết kế cần giữ khi tích hợp

**Một là tách “không có hướng” khỏi “góc bằng 0”.** Tại H, khoảng cách gần 0 không tạo ra hướng để chuẩn hóa. Hợp đồng cho phép đọc bảng gần trùng nhưng để hai giá trị góc là `null`. Nếu UI cần chỉ dẫn trái/phải, nó không được diễn giải `null` thành phải 0° rồi phát mũi tên.

**Hai là không trộn che khuất với phép đo góc.** Cùng điểm G có thể qua giới hạn góc nhưng không được đọc. Khi thay boolean bằng truy vấn vật lý thật, phải giữ kết quả theo cùng snapshot hoặc ghi rõ độ trễ chấp nhận được. Một boolean được lưu từ quá lâu không còn là bằng chứng cho cảnh hiện tại.

**Ba là có thứ tự trả lý do.** Ngoài tầm được báo trước ngoài góc. Điều này giảm công việc và giữ một lý do chính nhất quán, nhưng không có nghĩa điểm ngoài tầm chắc chắn nằm trong góc. Các trường góc là `null` trong nhánh đó vì mẫu không tính chúng. Công cụ chẩn đoán muốn mọi nguyên nhân phải dùng một API khác trả đủ điều kiện, không đổi cách đọc `null`.

**Bốn là phân biệt góc không dấu với góc quay ngang.** F có góc 3D gần 59,04° nhưng yaw ngang 0°. Hướng thẳng đứng có thể nằm trong một cone nhìn đứng, nhưng không có yaw ngang xác định. Hai giá trị này phục vụ hai kiểu quan sát khác nhau.

**Năm là cơ sở suy biến phải hiện ra thành một ca có thể kiểm tra.** `makeBasis(UP, UP)` báo lỗi vì không có trục phải duy nhất từ hai hướng song song. Một bộ điều khiển có lịch sử có thể giữ trục phải trước đó; lõi toán không tự tạo thông tin lịch sử mà nó không được nhận.

### 6.5. Phạm vi số và các ca biên

Mẫu giới hạn từng thành phần đầu vào trong `[-1e9, 1e9]` để loại dữ liệu ngoài hợp đồng trước khi nhân. Đây không phải lời hứa mọi game có thể dùng tọa độ lớn đó mà vẫn giữ độ chính xác cần thiết. Các engine và kiểu số khác nhau có độ chính xác khác nhau; một bài toán cần phân biệt hai điểm cực sát nhau ở rất xa gốc nên xử lý thang đo và gốc tọa độ của chính dự án.

Hai cách dùng sai số được ghi riêng:

- `distance <= range + LENGTH_EPS` chấp nhận một dải rất mỏng ngoài giới hạn lý tưởng.
- `cosine + COS_EPS >= minCosine` chấp nhận một dải cosine quanh biên góc.

`COS_EPS` cố định không tương ứng một độ rộng theo độ cố định tại mọi góc. Nếu thiết kế muốn một độ rộng rõ, chẳng hạn cho phép thêm 0,1°, hãy biến nó thành một tham số góc rồi tính lại cosine. Nếu muốn tránh nhấp nháy khi điểm dao động ở biên, dùng **hysteresis**: ngưỡng để bắt đầu nhìn thấy hẹp hơn ngưỡng để tiếp tục nhìn thấy, với trạng thái trước được quản lý ngoài hàm thuần. Không phóng to epsilon để giả vờ có bộ nhớ.

Phép `triangleNormal` dùng ngưỡng theo diện tích. Một tam giác rất nhỏ nhưng còn hợp lệ về hình học có thể bị API mẫu coi là suy biến. Khi kích thước mặt thay đổi lớn, nên xác định chính sách tương đối theo chiều dài cạnh và góc giữa cạnh, thay vì sao chép nguyên `AREA_EPS`.

## 7. Từ công thức tới các phép kiểm tra đáng tin

### 7.1. Kiểm tra tính chất, không chỉ các điểm minh họa

Các ví dụ cụ thể dễ đọc, nhưng chưa đủ bảo vệ trước việc đổi một dấu trong công thức. Một số tính chất có thể dùng cho kiểm thử:

- Dot giao hoán: `dot(a, b)` gần `dot(b, a)` trong sai số đã chọn.
- Cross phản giao hoán: `cross(a, b)` gần `-cross(b, a)`.
- `dot(a, cross(a, b))` và `dot(b, cross(a, b))` gần 0 khi dữ kiện không suy biến.
- Độ lớn cross bình phương gần `|a|²|b|² - dot(a,b)²`; chọn miền số vừa phải để phép kiểm tra không bị triệt tiêu số học áp đảo.
- Nhân hai hướng với hệ số dương đủ lớn để vượt ngưỡng vector không không được đổi kết quả cone.
- Tịnh tiến người quan sát và điểm bằng cùng một vector không đổi kết quả tương đối, miễn dữ kiện vẫn thuộc miền API.
- Điểm đúng biên, hơi trong và hơi ngoài phải có kết quả theo đúng chính sách sai số.
- Đảo thứ tự hai cạnh tam giác phải đảo normal, không đổi độ lớn của normal hợp lệ.

Không dùng ngẫu nhiên không seed rồi chỉ báo “PASS một lần”. Có thể dùng lưới nhỏ có chủ đích, hoặc một bộ sinh đã ghi seed và giữ ca lỗi nhỏ nhất. Mục tiêu là lưu lại được dữ kiện tái hiện khi phép kiểm tra phát hiện vấn đề.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả quan sát được | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng vị trí bảng làm hướng tới bảng | Vùng nhìn thay đổi khi dịch cả cảnh | Lấy `Q - P` trong cùng không gian |
| So dot thô với cosine | Hướng dài hơn làm thay đổi kết quả | Chuẩn hóa hai hướng, hoặc dùng công thức có đủ độ dài |
| Dùng toàn bộ FOV làm góc lệch | Vùng nhìn rộng gấp ý định | Chuyển `fullAngleDeg / 2` sang radian trước khi tính cosine |
| Lấy `acos` rồi đoán dấu từ X thế giới | Nhân vật quay hướng khác là trái/phải sai | Chọn mặt phẳng và pháp tuyến, dùng cross cùng dot |
| Chuẩn hóa vector gần không | Xuất hiện NaN, hướng giật hoặc mặc định không được định nghĩa | Nhánh riêng cho trùng vị trí và hướng suy biến |
| Cho cross đổi thứ tự tùy nơi | Normal và cơ sở quay ngược nhau | Ghi thứ tự vector trong hợp đồng, kiểm tra cặp cơ sở đơn giản |
| Qua cone là chắc chắn nhìn thấy | Bảng sau tường vẫn đọc được | Tách bằng chứng che khuất và khung camera khi luật cần |
| Ép góc 180° thành một chiều quay “đúng” | Hướng quay đổi liên tục vì nhiễu nhỏ | Trả trường hợp mơ hồ; lớp có lịch sử quyết định chiều |

Trong engine, lỗi còn có thể đến từ không gian chứ không phải phép nhân. Một vector hướng local đi cùng độ dời world có thể cho số rất “hợp lý” ở góc quay 0° rồi sai sau khi node cha xoay. Hãy vẽ gizmo hai vector ở đúng không gian và in cả độ dài, không chỉ in góc cuối.

## Bài thực hành

### Bài 1. Đọc dot, tầm và nửa góc mở

Một nhân vật ở `(1, 0, 2)`, nhìn theo `(0, 0, -3)`, vùng nhìn 3D toàn phần 60°, tầm 5 đơn vị. Không có che khuất. Ba điểm:

- A ở `(1, 0, -2)`.
- B ở `(3, 0, -1)`.
- C ở `(1, 0, -4)`.

Với từng điểm, tính độ dời, khoảng cách, cosine với hướng trước và kết luận. Giải thích vì sao không được dùng dot thô làm cosine. Dùng giới hạn lý tưởng ở đây; các điểm không sát biên sai số.

### Bài 2. Trái, phải và hướng không xác định

Giữ hợp đồng X phải, Y lên, hướng trước −Z. Từ hướng `a = (0, 0, -1)`, xét:

- B ở hướng `(2, 0, -2)`.
- C ở hướng `(-2, 0, -2)`.
- D ở hướng `(0, 0, 5)`.
- E ở hướng `(0, 5, 0)`.

Tính góc có dấu quanh +Y khi có nghĩa, rồi đổi thành `yawRightDeg` theo nguyên mẫu. Giải thích tại sao D và E không nên bị gán chung một góc 0°.

### Bài 3. Thứ tự đỉnh và cơ sở camera

Cho tam giác `A = (1, 0, 1)`, `B = (3, 0, 1)`, `C = (1, 0, -2)`.

1. Tính `AB × AC`, độ lớn của nó và normal đơn vị.
2. Đổi thứ tự B/C rồi tính lại normal.
3. Dựng cơ sở từ `forward = (0, 0, -2)` và `upHint = (0, 4, 0)`.
4. Thay forward thành `(0, 3, 0)`. Nêu dữ kiện nào thiếu để có một trục phải duy nhất và đề xuất cách lớp camera xử lý mà không giấu lỗi.

### Bài 4. Giữ bảng đang đọc mà không nhấp nháy ở biên

Một bảng J có trạng thái `readable` riêng, ban đầu là `false`. Mỗi dòng dưới là một snapshot mới, nhân vật luôn ở `(0, 0, 0)`, nhìn theo `(0, 0, -2)`. Chốt chính sách:

- Nếu chưa đọc được: bắt đầu đọc khi khoảng cách không quá 4 và góc lệch 3D không quá 30°.
- Nếu đã đọc được: tiếp tục đọc khi khoảng cách không quá 4,5 và góc lệch 3D không quá 40°.
- Bị che khuất thì trả `false` ngay, không giữ trạng thái trước.
- Gần trùng vị trí trong `LENGTH_EPS` thì trả `false` vì bài thực hành này yêu cầu một hướng xác định. Đây là chính sách mới, khác nhánh cho phép đọc gần trùng của nguyên mẫu chính.
- Dùng sai số nhỏ đã công bố trong nguyên mẫu; không mở rộng chúng để thay cho hai ngưỡng. Dữ liệu bảng ở dưới đều hợp lệ và không sát biên sai số.

| Snapshot | Vị trí bảng J | Bị che khuất |
| --- | --- | --- |
| 1 | `(0, 0, -3)` | Không |
| 2 | `(2, 0, -3)` | Không |
| 3 | `(3, 0, -3)` | Không |
| 4 | `(2, 0, -3)` | Không |
| 5 | `(1, 0, -3)` | Không |
| 6 | `(0, 0, -4.3)` | Không |
| 7 | `(0, 0, -4.3)` | Có |
| 8 | `(0, 0, -4.3)` | Không |
| 9 | `(0, 0, 0)` | Không |

Nộp bảng `readable` sau từng dòng, kèm khoảng cách/góc đủ để giải thích quyết định. Viết hàm cập nhật sử dụng `prepareObserver` ở nguyên mẫu chính; giữ trạng thái bên ngoài hàm truy vấn. Nêu cách quản lý trạng thái khi có hai bảng J/K và khi thay toàn bộ phiên chơi, để trạng thái J không làm K được đọc nhầm.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Hướng trước đơn vị là `(0, 0, -1)`. Nửa góc mở 30°, ngưỡng cosine \(\sqrt3/2\approx0{,}8660254\).

| Điểm | Độ dời | Khoảng cách | Cosine | Kết luận |
| --- | --- | --- | --- | --- |
| A | `(0, 0, -4)` | 4 | 1 | Trong tầm và góc |
| B | `(2, 0, -3)` | \(\sqrt{13}\approx3{,}6056\) | \(3/\sqrt{13}\approx0{,}83205\) | Trong tầm nhưng ngoài góc |
| C | `(0, 0, -6)` | 6 | 1 | Hướng đúng nhưng ngoài tầm |

Góc của B xấp xỉ 33,69°, lớn hơn 30°. Nếu dùng hướng thô dài 3, dot thô tương ứng A/B/C là 12, 9, 18. Chúng chứa cả độ dài, không nằm trong miền cosine và không được đưa thẳng vào `acos`.

**Bài 2.** Với n là +Y, B có góc −45°, C có góc +45°. Đổi sang phải dương, B là +45°, C là −45°. D nằm ngược hướng: góc không dấu 180°, nhưng hai chiều quay một nửa vòng đều ngắn như nhau; API mẫu trả `null` cho góc có dấu tại nhánh này. E chiếu xuống mặt đất thành vector không, nên yaw không xác định dù góc 3D giữa E và a là 90°. D thiếu một lựa chọn chiều quay, còn E thiếu hướng ngang; cả hai khác trạng thái “thẳng trước”.

**Bài 3.** `AB = (2, 0, 0)`, `AC = (0, 0, -3)`. Cross là `(0, 6, 0)`, độ lớn 6 và normal `(0, 1, 0)`. Đổi thứ tự tạo `(0, -6, 0)`, normal `(0, -1, 0)`. Cơ sở từ hai vector ban đầu là phải `(1, 0, 0)`, lên `(0, 1, 0)`, trước `(0, 0, -1)` sau chuẩn hóa. Khi forward cùng hướng upHint, cross bằng 0; chưa có phương ngang để chọn trục phải. Lớp camera có thể giữ một cơ sở trước đã xác minh, hoặc dùng một upHint thay thế được chọn theo chính sách có test. Cần ghi rõ thời điểm khôi phục quy ước cũ để tránh góc quay bất ngờ, thay vì cho hàm luôn trả một vector X mặc định mà không báo tình trạng suy biến.

**Bài 4.** Giới hạn đầu vào của `prepareObserver` là góc mở **toàn phần**: dùng 60° để bắt đầu và 80° để tiếp tục. Hai con số 30°/40° trong đề là góc lệch tối đa, không truyền trực tiếp làm `fullAngleDeg`.

| Snapshot | Khoảng cách | Góc lệch 3D | Trước → sau | Lý do quyết định |
| --- | --- | --- | --- | --- |
| 1 | 3 | 0° | Sai → Đúng | Qua ngưỡng bắt đầu |
| 2 | √13 ≈ 3,606 | ≈ 33,690° | Đúng → Đúng | Ngoài ngưỡng bắt đầu nhưng còn trong ngưỡng tiếp tục |
| 3 | √18 ≈ 4,243 | 45° | Đúng → Sai | Vượt 40°, dù khoảng cách còn dưới 4,5 |
| 4 | √13 ≈ 3,606 | ≈ 33,690° | Sai → Sai | Đã mất trạng thái; phải đạt lại ngưỡng bắt đầu 30° |
| 5 | √10 ≈ 3,162 | ≈ 18,435° | Sai → Đúng | Đạt lại cả hai điều kiện bắt đầu |
| 6 | 4,3 | 0° | Đúng → Đúng | Còn trong tầm tiếp tục 4,5 |
| 7 | 4,3 | 0° | Đúng → Sai | Che khuất buộc mất trạng thái ngay |
| 8 | 4,3 | 0° | Sai → Sai | Hết che khuất nhưng chưa vào lại tầm bắt đầu 4 |
| 9 | 0 | Không xác định | Sai → Sai | Chính sách mới từ chối hướng không xác định |

Đoạn mở rộng dưới đây đặt sau các hàm của `san-den.cjs`. Nó không sửa lõi toán để nhét lịch sử vào một phép đo:

```javascript
function updateReadable(previous, point, occluded) {
  if (typeof previous !== "boolean") {
    throw new TypeError("previous must be boolean");
  }
  const query = prepareObserver(
    { position: [0, 0, 0], forward: [0, 0, -2] },
    { range: previous ? 4.5 : 4, fullAngleDeg: previous ? 80 : 60 }
  );
  const result = query(point, occluded);
  return result.accepted && result.reason !== "coincident";
}
const snapshotsJ = [
  { point: [0, 0, -3], blocked: false },
  { point: [2, 0, -3], blocked: false },
  { point: [3, 0, -3], blocked: false },
  { point: [2, 0, -3], blocked: false },
  { point: [1, 0, -3], blocked: false },
  { point: [0, 0, -4.3], blocked: false },
  { point: [0, 0, -4.3], blocked: true },
  { point: [0, 0, -4.3], blocked: false },
  { point: [0, 0, 0], blocked: false }
];
let readableJ = false;
const actualJ = snapshotsJ.map(snapshot => {
  readableJ = updateReadable(readableJ, snapshot.point, snapshot.blocked);
  return readableJ;
});
assert.deepEqual(actualJ,
  [true, true, false, false, true, true, false, false, false]);
```

Lưu trạng thái theo định danh bảng trong đúng phiên, chẳng hạn khóa `(sessionId, boardId)`; trạng thái trước của K không lấy từ J. Khi bắt đầu phiên mới hoặc bảng bị thay thế theo hợp đồng vòng đời, khởi tạo lại trạng thái tương ứng, không giữ kết quả cũ vì tên hiển thị trùng nhau. Nếu dữ liệu lỗi, hàm báo lỗi thay vì tự coi lỗi là một quyết định hình học hợp lệ; lớp gọi cần xử lý lỗi mà không công bố kết quả cũ như snapshot mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao dot bằng 0 chưa đủ kết luận hai dữ kiện tạo thành góc 90°?
2. Một điểm nằm trong cone 3D và không bị che khuất có chắc nằm trong khung camera phối cảnh không? Cần biết thêm điều gì?
3. Vì sao `acos(dot)` của hai hướng đơn vị đối xứng trái/phải cho cùng một số, còn `atan2` với một pháp tuyến có thể phân biệt chúng?
4. Vì sao chuẩn hóa `a × b` có thể làm mất thông tin cần dùng khi đánh giá một tam giác gần suy biến?
5. Tại sao kết quả `yawRightDeg = null` không được thay bằng 0 cho mọi bảng, kể cả khi UI muốn một mũi tên hướng dẫn?
6. Tăng `COS_EPS` có thay thế được hysteresis không? Việc tịnh tiến cả người quan sát và bảng có được đổi kết quả truy vấn không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Cần xác nhận cả hai vector có hướng hợp lệ.** Vector không cũng có dot bằng 0 với mọi vector, nhưng không định nghĩa một góc. Với vector gần không phải áp dụng ngưỡng hợp đồng trước, rồi mới diễn giải quan hệ vuông góc trong sai số cho phép.
2. **Không chắc.** Cone tròn gameplay và chóp cụt camera là hai hình khác nhau. Muốn kết luận xuất hiện trong ảnh cần xét phép chiếu, biên ngang/dọc, tỷ lệ khung và khoảng cắt gần/xa của camera tương ứng; bằng chứng che khuất cũng phải thuộc đúng snapshot.
3. **Cosine không giữ dấu quay.** Hai góc ±φ có cùng cosine; `acos` chỉ trả góc không dấu. Thành phần `n · (a × b)` bổ sung dấu theo pháp tuyến đã chọn, còn `atan2(sine, cosine)` giữ góc phần tư. Tại 180° vẫn phải có chính sách riêng vì hai chiều nửa vòng là lựa chọn ngang nhau về độ dài.
4. **Độ lớn cross mang thông tin diện tích.** Với hai cạnh, nó bằng hai lần diện tích tam giác. Chuẩn hóa một cross rất nhỏ mà bỏ phép kiểm tra trước sẽ che dấu sự suy biến hoặc khuếch đại nhiễu. Giữ độ lớn để quyết định hợp lệ theo thang đo, rồi chỉ chuẩn hóa khi cần hướng normal.
5. **Các trường hợp thiếu thông tin không đồng nghĩa thẳng trước.** Một điểm gần trùng không có hướng; một hướng thẳng đứng không có yaw ngang; thẳng sau không có chiều quay ngắn nhất duy nhất trong chính sách mẫu. UI phải ẩn mũi tên, dùng ký hiệu khác hoặc hỏi lớp điều khiển có lịch sử, không tự bịa một hướng từ `null`.
6. **Không thay thế được.** Epsilon chỉ mở một dải sai số của phép so hiện tại, còn hysteresis dùng hai ngưỡng tùy trạng thái trước nên cần bộ nhớ. Tịnh tiến chung không đổi `Q - P` và phải giữ kết quả tương đối trong miền số phù hợp; nếu không, cần kiểm tra đã trộn vị trí với hướng, snapshot hoặc sai số thang đo hay chưa.

</details>

## Checklist nghiệm thu phép đo góc và tích vector

- [ ] Vị trí người quan sát, điểm xét và hướng trước đã được đổi về cùng không gian, cùng snapshot.
- [ ] Độ dời được tính đúng chiều `Q - P`, không dùng trực tiếp tọa độ Q làm hướng.
- [ ] Mọi đầu vào hữu hạn, thuộc miền số; hướng trước gần không bị từ chối trước khi truy vấn.
- [ ] Góc mở toàn phần và góc lệch tối đa có tên/đơn vị riêng, chuyển độ sang radian đúng một lần.
- [ ] Dot dùng cho cosine đã có hai hướng đơn vị; `acos` chỉ nhận giá trị trong [-1, 1] sau khi xác thực.
- [ ] Biên tầm và biên góc được kiểm tra với sai số theo đúng đại lượng, có ca ở trong/đúng biên/ngoài.
- [ ] Trùng vị trí, hướng thẳng đứng và ngược hướng có kết quả/giá trị góc theo chính sách riêng, không đổi `null` thành 0 tùy tiện.
- [ ] Thứ tự cross được ghi và có ca mẫu xác nhận trục phải, normal đảo khi đổi thứ tự đỉnh.
- [ ] Hướng trước song song upHint và tam giác suy biến có nhánh báo lỗi hoặc kết quả thiếu hướng rõ ràng.
- [ ] Che khuất và khung camera không bị suy ra từ dot; dữ kiện bổ sung có thời điểm và nguồn xác nhận.
- [ ] Nếu dùng hysteresis, trạng thái trước gắn đúng đối tượng/phiên và được đặt lại khi vòng đời kết thúc.

## Ghi nhớ khi đưa phép tính vào luật chơi

Một truy vấn hướng tốt giữ được chuỗi ý nghĩa: vị trí tạo độ dời; độ dời và hướng nhìn cùng không gian tạo quan hệ góc; cấu hình định nghĩa hình cần kiểm tra; những bằng chứng khác mới hoàn tất điều kiện nhận biết của game.

Dot trả một số và hữu ích cho mức cùng hướng, thành phần theo trục, phép so giới hạn góc. Cross trả vector và hữu ích cho hướng vuông góc, thứ tự mặt và dấu quay theo một pháp tuyến. Cả hai đều cần được dùng đúng đại lượng và quy ước; không phép nào tự biết điều người chơi nhìn thấy trên màn hình.

Khi một kết quả sai, hãy ghi đủ vị trí quan sát, hướng trước, điểm xét, không gian, đơn vị, góc mở toàn phần, ngưỡng sai số và thời điểm bằng chứng che khuất. Một dòng “góc đang là 42°” không đủ tái hiện việc lấy sai gốc, đảo độ dời hoặc trộn hai snapshot.

## Tài liệu tham khảo

- [Godot Engine — Vector math](https://docs.godotengine.org/en/stable/tutorials/math/vector_math.html): tài liệu chính thức để đối chiếu dot, cross và các ứng dụng vector; chọn đúng quy ước không gian của dự án thay vì sao chép hướng từ hình minh họa.
- [Godot Engine — Vector3](https://docs.godotengine.org/en/stable/classes/class_vector3.html): tra API `dot`, `cross`, `angle_to`, `signed_angle_to` và các điều kiện khi chuẩn hóa. Chú ý kiểu số và đơn vị góc của đúng phiên bản engine đang dùng.
- [MDN — Math.atan2()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Math/atan2): tra thứ tự hai tham số và miền góc radian của hàm JavaScript được dùng trong phép đo góc có dấu; không thay nó bằng phép chia rồi gọi `atan`.
