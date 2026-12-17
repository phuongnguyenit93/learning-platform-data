# Trong suốt, độ sâu và thứ tự dựng hình

> **Trọng tâm bài học:** phân biệt phép kiểm tra độ sâu, quyền ghi độ sâu và phép trộn màu để chẩn đoán đúng lỗi của các lớp trong suốt. **Nguyên tắc cốt lõi:** với source-over thông thường, dựng nền opaque/cutout trước, giữ depth test cho transparent, thường tắt depth write và trộn xa → gần; khóa theo tâm đối tượng vẫn chỉ là một xấp xỉ khi hình học giao nhau.

## Mục tiêu học tập

- Phân biệt alpha, độ sâu camera và giá trị lưu trong depth buffer.
- Giải thích vì sao vật thể đặc thường không cần thứ tự vẽ chính xác, còn alpha blending thông thường thì cần.
- Cấu hình riêng **depth test**, **depth write** và **blending**, thay vì coi chúng là một công tắc.
- Tính màu của hai hoặc nhiều lớp trong suốt, kể cả khi đổi thứ tự.
- Chọn giữa opaque, alpha cutout, alpha blending và những phương án xấp xỉ khác.
- Chỉ ra giới hạn của sắp xếp theo tâm đối tượng, độ ưu tiên dựng hình và depth pre-pass.
- Tạo một cảnh thử nhỏ để phân biệt lỗi sorting, z-fighting, alpha sai quy ước và overdraw.

Một tấm kính có thể nhìn đúng từ phía trước nhưng đột ngột che mất tấm kính khác khi camera xoay. Một hình chiếc lá có nền alpha bằng 0 vẫn có thể để lại một hình chữ nhật vô hình chặn cảnh. Hai mặt sàn đặc có thể nhấp nháy dù chúng không dùng alpha. Ba hiện tượng này trông giống lỗi “vật ở sau hiện ra trước”, nhưng không có cùng nguyên nhân.

Bài học thuộc chương **Đồ họa 3D**, trong phạm vi xây dựng nguyên mẫu trò chơi: đọc đúng trạng thái dựng hình, chọn cách biểu diễn vật liệu phù hợp, thử nghiệm có kiểm soát và đánh giá chi phí trên nền tảng đích. Mục tiêu không phải tìm một nút “sửa transparency”, mà xây dựng mô hình đủ rõ để biết đang sai ở phép kiểm tra độ sâu, phép trộn màu hay đơn vị sắp xếp.

**Kiến thức cần có:** tam giác và fragment, phép biến đổi world–view–clip, màu RGB trong khoảng 0–1, ý nghĩa cơ bản của shader. Bài không đòi hỏi đã sử dụng một engine cụ thể. Các đoạn JavaScript chạy bằng Node.js dùng để kiểm tra mô hình số; ví dụ HTML/WebGL dùng để tự quan sát trên trình duyệt có hỗ trợ WebGL.

## 1. Ba câu hỏi độc lập tại một vị trí trên màn hình

Hãy tưởng tượng một tia nhìn đi qua một điểm ảnh, gặp ba mảnh hình học. Với mỗi fragment được rasterizer tạo ra, ta cần trả lời:

1. **Fragment có được xét tiếp không?** Nó có nằm trong vùng cắt, có bị shader loại bỏ, có vượt qua các phép kiểm tra như depth test không?
2. **Nếu được xét, màu mới kết hợp với màu đang có như thế nào?** Thay thế hoàn toàn hay dùng công thức trộn?
3. **Nó có được ghi độ sâu để chặn fragment đến sau không?** Đây là quyết định depth write, không phải quyết định blending.

Trong bài, “điểm ảnh” được dùng để trình bày dễ đọc. Khi bật đa lấy mẫu, độ sâu và độ phủ có thể được quản lý theo sample; không được suy luận rằng mỗi pixel chỉ có đúng một phép kiểm tra trong mọi pipeline.

```mermaid
flowchart TD
    A["Hình học sau biến đổi và cắt"] --> B["Raster hóa thành fragment"]
    B --> C["Shader tạo màu và alpha"]
    C --> D{"Fragment còn hiệu lực?"}
    D -->|Không| X["Không đóng góp"]
    D -->|Có| E{"Vượt depth test?"}
    E -->|Không| X
    E -->|Có| F["Thay màu hoặc blending"]
    F --> G["Ghi color buffer theo color mask"]
    F --> H{"Depth write bật?"}
    H -->|Có| I["Cập nhật depth buffer"]
    H -->|Không| J["Giữ nguyên depth buffer"]
```

Đây là **mô hình logic**, không phải lời khẳng định thứ tự thực thi vật lý của mọi GPU. GPU có thể kiểm tra độ sâu sớm để bỏ công việc; việc shader dùng `discard`, ghi độ sâu hay có tác dụng phụ ảnh hưởng khả năng tối ưu. Khi gỡ lỗi, hãy phân biệt kết quả bắt buộc của API với cách GPU đạt kết quả đó. [Tổng quan pipeline của Khronos](https://wikis.khronos.org/opengl/Rendering_Pipeline_Overview).

### 1.1. Alpha không phải “khoảng cách đến camera”

Trong ví dụ trộn thông thường:

- Alpha bằng 1: lớp nguồn che hoàn toàn màu phía sau theo mô hình đang dùng.
- Alpha bằng 0: lớp nguồn không đóng góp màu khi dùng đúng công thức source-over.
- Alpha nằm giữa 0 và 1: lớp nguồn và nền cùng đóng góp.

Alpha có thể mô tả độ phủ hình học ở biên, độ mờ của sprite hoặc một xấp xỉ mức che phủ. Không được mặc định rằng alpha 0,5 luôn nghĩa là “ánh sáng qua một khối kính thật còn đúng 50%”. Khúc xạ, độ dày, hấp thụ theo bước sóng và phản xạ góc nhìn là vấn đề khác. Một tấm kính PBR truyền sáng có thể đi qua đường dựng hình riêng, không đồng nghĩa với một mesh chỉ giảm opacity. Ví dụ, Khronos tách `KHR_materials_transmission` khỏi alpha-as-coverage của glTF. [Đặc tả transmission của Khronos](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_materials_transmission/README.md).

### 1.2. Depth test không phải depth write

| Trạng thái | Câu hỏi nó trả lời | Khi tắt |
|---|---|---|
| Depth test | Fragment mới có vượt phép so sánh với độ sâu đã lưu không? | Không còn dùng depth buffer để loại fragment bị vật khác che |
| Depth write | Fragment hợp lệ có được cập nhật vào depth buffer không? | Depth buffer cũ vẫn có thể được dùng để kiểm tra |
| Blending | Màu nguồn kết hợp với màu đích theo phép toán nào? | Thường là ghi đè màu, theo color mask |
| Culling | Mặt hướng nào bị loại theo quy ước winding? | Cả hai hướng tam giác có thể được xét |

**Cặp quan trọng:** bật depth test nhưng tắt depth write. Vật trong suốt vẫn bị bức tường đặc che, nhưng bản thân nó không ghi một độ sâu duy nhất để loại toàn bộ các lớp trong suốt ở sau.

Trong WebGL/OpenGL, `depthMask(false)` tắt ghi độ sâu, không tắt depth test. Ngược lại, tắt depth test cũng làm các draw tương ứng không cập nhật depth buffer, dù mask ghi đang bật. Muốn một pass luôn ghi độ sâu trong API này, cần bật test và chọn điều kiện phù hợp, không chỉ bật mask. [Tham chiếu chính thức `glDepthMask`](https://github.com/KhronosGroup/OpenGL-Refpages/blob/main/es2.0/glDepthMask.xml).

## 2. Depth buffer thực sự đang giữ gì?

### 2.1. Quy ước cụ thể của các ví dụ

Để tránh nói “Z nhỏ là gần” một cách thiếu điều kiện, các ví dụ dùng quy ước sau:

- Giá trị độ sâu sau ánh xạ vào depth buffer nằm trong khoảng 0–1.
- 0 ở phía gần, 1 ở phía xa.
- Xóa depth buffer về 1 đầu frame.
- Dùng phép so sánh `LESS`: fragment mới thắng khi `depthMới < depthĐãLưu`.
- Bật depth write cho phần hình học đặc.

Đó là quy ước thông thường của ví dụ WebGL trong bài, **không phải quy luật của mọi engine**. Engine dùng reversed-Z thường đảo gần/xa, đổi giá trị clear và đổi chiều so sánh. Các quyết định đó phải nhất quán với projection và với mọi pass đọc độ sâu.

Một giá trị như `0.8` trong depth buffer **không có nghĩa** là cách camera 0,8 mét. Nó cũng không nhất thiết bằng 80% khoảng cách near–far khi dùng phối cảnh. Muốn tính hiệu ứng theo mét, cần khôi phục độ sâu tuyến tính hoặc dùng dữ liệu view-space phù hợp.

### 2.2. Vật đặc: vật gần nhất thắng

Giả sử một điểm ảnh bắt đầu với depth bằng 1. Ba fragment đặc có độ sâu 0,7; 0,2; 0,5 lần lượt được nộp:

| Bước | Depth mới | Depth đã lưu | Kết quả `LESS` | Sau bước này |
|---|---:|---:|---|---|
| Ban đầu | — | 1,0 | — | Chưa có vật |
| Vật A | 0,7 | 1,0 | Qua | Màu A, depth 0,7 |
| Vật B | 0,2 | 0,7 | Qua | Màu B, depth 0,2 |
| Vật C | 0,5 | 0,2 | Trượt | Vẫn màu B, depth 0,2 |

Nếu nộp B đầu tiên, A và C đều trượt. Nếu nộp C rồi A rồi B, kết quả cuối vẫn là B. Với độ sâu khác nhau, shader không có tác dụng phụ và cấu hình đặc như trên, thứ tự không thay đổi bề mặt cuối cùng nhìn thấy.

Điều đó không có nghĩa thứ tự không ảnh hưởng **hiệu năng**. Vẽ vật gần trước có thể giúp loại bớt fragment ở sau; gom theo material lại giảm thay đổi trạng thái. Renderer cần cân bằng hai lợi ích bằng đo đạc. Hai mặt đồng phẳng, phép so sánh bằng nhau, stencil hoặc shader có tác dụng phụ nằm ngoài ví dụ tối giản này.

### 2.3. Độ chính xác hữu hạn và z-fighting

Nếu hai mặt gần như trùng nhau, hai độ sâu có thể bị lượng tử hóa thành cùng hoặc gần cùng giá trị. Khi camera chuyển động, mặt nào thắng có thể thay đổi, tạo nhấp nháy hoặc vân giao thoa. Đó là **z-fighting**, kể cả khi không có một vật trong suốt nào.

Cách tiếp cận:

1. Loại bỏ mặt trùng không cần thiết trong asset.
2. Dùng cơ chế decal hoặc depth bias đúng mục đích, thay vì đặt hai mặt bất kỳ sát nhau.
3. Đặt near xa hơn nếu trải nghiệm cho phép; đừng đặt cực nhỏ chỉ “cho chắc không bị cắt”.
4. Giảm far về phạm vi cần thiết; kiểm tra lại vật gần camera và cảnh ở xa.
5. Với renderer tự viết, nghiên cứu định dạng depth và reversed-Z như một thiết kế toàn pipeline.

Với phối cảnh thông thường, độ phân giải depth không phân bố đều theo khoảng cách; tỷ lệ near–far quá rộng làm tình hình xấu hơn, đặc biệt khi near quá sát 0. [Giải thích độ chính xác depth của Khronos](https://wikis.khronos.org/opengl/Depth_Buffer_Precision).

Reversed-Z phát huy lợi ích nổi bật khi kết hợp depth dấu phẩy động và quy ước projection/clip phù hợp; chỉ thay `LESS` bằng `GREATER` sẽ không tự sửa được mọi cảnh. Bài này giữ quy ước thông thường, không triển khai reversed-Z. [Phân tích gốc từ NVIDIA](https://developer.nvidia.com/blog/visualizing-depth-precision/).

## 3. Phép trộn màu: vì sao thứ tự quan trọng?

### 3.1. Source và destination là vai trò theo từng draw

- **Source:** màu fragment mới đang được xử lý.
- **Destination:** màu đã nằm trong color buffer tại vị trí đó.
- “Vật ở phía trước” không tự động là source nếu chương trình nộp nó trước. Source là dữ liệu của thao tác đang chạy.

Với nền hoàn toàn đục, straight alpha và phép source-over:

\[
C_{out}=\alpha_s C_s+(1-\alpha_s)C_d
\]

Trong đó màu là vector RGB. Khi đích cũng có alpha, cách viết tổng quát rõ ràng hơn là dùng màu đã nhân alpha, ký hiệu \(c=\alpha C\):

\[
c_{out}=c_s+(1-\alpha_s)c_d
\]

\[
\alpha_{out}=\alpha_s+(1-\alpha_s)\alpha_d
\]

Nếu cần màu không nhân alpha, chia \(c_{out}\) cho \(\alpha_{out}\) khi alpha lớn hơn 0. Không chia ở alpha bằng 0. Đây là phép **source-over**; tên blending của engine có thể bao gồm các chế độ khác, nên không áp dụng công thức này cho mọi lựa chọn. [Công thức compositing của W3C](https://www.w3.org/TR/compositing-1/#simplealphacompositing).

### 3.2. Tính tay hai lớp

Nền đen: \(C_b=(0,0,0)\). Tấm xanh ở xa: \(C_x=(0,0,1),\alpha_x=0.5\). Tấm đỏ ở gần: \(C_đ=(1,0,0),\alpha_đ=0.5\).

Vẽ xa trước:

\[
C_1=0.5(0,0,1)+0.5(0,0,0)=(0,0,0.5)
\]

\[
C_2=0.5(1,0,0)+0.5(0,0,0.5)=(0.5,0,0.25)
\]

Nếu vẽ đỏ trước rồi xanh:

\[
C'_2=0.5(0,0,1)+0.5(0.5,0,0)=(0.25,0,0.5)
\]

Cùng hai màu, cùng alpha, cùng hình học nhưng màu sau cùng khác. Phép source-over **không giao hoán**.

Trong các công thức màu, dấu chấm biểu thị phần thập phân và dấu phẩy ngăn các kênh RGB. Hai kết quả theo cú pháp JavaScript là `[0.5, 0, 0.25]` và `[0.25, 0, 0.5]`. Phép tính dùng RGB tuyến tính trong mô hình bài học, không phải lấy trung bình trực tiếp các byte của một ảnh sRGB.

### 3.3. Nhiều lớp và phần nền còn lại

Nếu đi từ gần ra xa, ba lớp có alpha \(\alpha_1,\alpha_2,\alpha_3\) để lại tỷ lệ nền:

\[
T=(1-\alpha_1)(1-\alpha_2)(1-\alpha_3)
\]

Đóng góp màu của lớp thứ hai bị nhân thêm bởi độ truyền qua của lớp thứ nhất. Với ba lớp alpha 0,5, nền còn hệ số 0,125, không phải âm 0,5 và cũng không phải 0. Alpha không cộng tuyến tính theo số lớp.

Đây là lý do chồng nhiều sprite khói làm cảnh đặc dần. Muốn giảm độ đặc phải xem cả mật độ lớp, không chỉ giảm kích thước hoặc đổi texture.

### 3.4. Straight alpha và premultiplied alpha

| Quy ước | Một màu đỏ alpha 0,25 được lưu như | Hệ số RGB source-over thường dùng |
|---|---|---|
| Straight/unassociated | `(1, 0, 0, 0.25)` | Source `SRC_ALPHA`, destination `ONE_MINUS_SRC_ALPHA` |
| Premultiplied/associated | `(0.25, 0, 0, 0.25)` | Source `ONE`, destination `ONE_MINUS_SRC_ALPHA` |

Nếu đưa premultiplied RGB vào công thức straight, màu bị nhân alpha lần thứ hai, thường tạo viền tối. Nếu đưa straight RGB vào công thức premultiplied, màu đóng góp quá mạnh. Với alpha bằng 0, một texel straight vẫn có thể chứa RGB khác 0; các giá trị đó có thể gây viền khi lọc texture. Cần một quy ước nhất quán từ tạo ảnh, import, mipmap đến shader và blend state.

Với source straight và destination lưu theo compositing thông thường, WebGL có thể dùng:

```js
// Minh họa cấu hình, phải có WebGLRenderingContext tên gl.
gl.enable(gl.BLEND);
gl.blendEquation(gl.FUNC_ADD);
gl.blendFuncSeparate(
  gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, // RGB
  gl.ONE,       gl.ONE_MINUS_SRC_ALPHA  // alpha đích
);
```

Dùng `blendFunc(SRC_ALPHA, ONE_MINUS_SRC_ALPHA)` cho cả RGB lẫn alpha sẽ tính alpha nguồn thành \(\alpha_s^2\), không phải phương trình alpha source-over ở trên. Điều đó có thể không lộ ngay khi chỉ nhìn RGB trên một canvas đục, nhưng lộ khi render vào texture RGBA rồi compositing tiếp. API cho phép thiết lập hệ số RGB và alpha riêng. [Đặc tả OpenGL về `BlendFuncSeparate`](https://registry.khronos.org/OpenGL/specs/gl/glspec20.pdf).

Premultiplied alpha giúp biểu diễn và lọc/composite nhất quán hơn, **không** làm phép over trở nên giao hoán. Vẫn cần xử lý thứ tự các lớp.

### 3.5. Không gian màu và phạm vi của phép tính

Các con số trong bài là giá trị màu tuyến tính lý tưởng để tách riêng vấn đề thứ tự. Renderer dùng ánh sáng tuyến tính thường giải mã texture màu sRGB, tính sáng và blending trong không gian thích hợp, rồi mã hóa khi xuất. Alpha là dữ liệu độ phủ/độ mờ, không áp dụng đường cong gamma màu lên alpha.

Nếu hai bản dựng lệch độ sáng nhưng có cùng thứ tự, kiểm tra định dạng render target, chuyển đổi sRGB và tone mapping trước khi sửa sort. Trong phần WebGL nhỏ ở dưới, màu là giá trị thử trực tiếp trong framebuffer; nó không triển khai quản lý màu HDR, tone mapping hay pipeline ánh sáng hoàn chỉnh. Không dùng hình chụp của ví dụ đó để kết luận chất lượng kính PBR.

## 4. Chọn đúng loại vật liệu trước khi sửa thứ tự

### 4.1. Opaque: không cần alpha blending

Tường, sàn, thân hộp và phần lớn vật rắn dùng đường opaque. Một texture PNG có kênh alpha không bắt buộc mesh phải đi vào transparent pass. Phân loại vật liệu phụ thuộc ý nghĩa hình ảnh, không phải chỉ phụ thuộc định dạng tệp.

Khi nhân vật cần mờ dần lúc gần camera, hãy xác định đây là thay đổi tạm thời hay đặc tính vật liệu. Đưa toàn bộ nhân vật vào alpha blend có thể tạo tự chồng lớp giữa da, áo và tóc, ngay cả khi opacity đang gần 1.

### 4.2. Alpha cutout/mask: tồn tại hoặc không tồn tại

Một lá cây trên quad thường có hai vùng: lá và không có lá. Nếu không cần thấy xuyên qua phần lá, có thể dùng ngưỡng:

```glsl
// Mảnh minh họa trong fragment shader; alpha và cutoff đã được khai báo.
if (alpha < cutoff) {
    discard;
}
// Fragment còn lại được dựng như bề mặt đặc theo pass đã cấu hình.
```

Phần bị loại không ghi màu hay độ sâu trong cấu hình thông thường của ví dụ. Phần còn lại có thể tham gia depth test/write như opaque. Vì thế cutout tránh nhiều vấn đề sắp xếp lớp so với alpha blending, nhưng biên nhị phân dễ răng cưa, nhấp nháy khi nhỏ lại hoặc thay đổi hình dạng với mipmap.

Ngưỡng 0,5 không phải giá trị đúng cho mọi asset. Hãy xem ở khoảng cách chơi thật, có minification, chuyển LOD và bóng đổ. Mipmap làm thay đổi phân bố alpha; một pipeline giữ độ phủ alpha qua mipmap có thể cần thiết cho tán lá dày đặc. Chỉ sửa ngưỡng ở LOD gần có thể làm lá biến mất ở LOD xa.

Trong glTF 2.0, `OPAQUE` bỏ qua alpha để quyết định độ phủ, `MASK` dùng `alphaCutoff`, còn `BLEND` dùng compositing. Đây là ba chế độ dữ liệu khác nhau, không phải ba tên của cùng một cách vẽ. [Đặc tả glTF, Alpha Coverage](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#alpha-coverage).

### 4.3. Alpha blending: cần các lớp ở phía sau

Màn vải mỏng, sprite khói và mặt phẳng mờ chuyển tiếp thường cần alpha blending. Khi ấy một độ sâu duy nhất không đủ đại diện cho toàn bộ đóng góp ở một điểm ảnh.

Ví dụ, mặt trước alpha 0,2 phải để lộ các lớp phía sau. Nếu mặt trước ghi depth như vật đặc và được vẽ trước, lớp sau bị loại trước khi có cơ hội đóng góp màu. Giảm alpha của mặt trước xuống 0 không sửa được vấn đề depth write: một hình “không màu” vẫn có thể che mất lớp sau bằng độ sâu.

### 4.4. Những phương án gần đúng có chủ đích

| Kỹ thuật | Phù hợp khi | Đánh đổi cần quan sát |
|---|---|---|
| Alpha-to-coverage | Biên cutout với MSAA, cỏ/lá tùy renderer | Độ phủ lượng tử theo sample; không thay thế kính nhiều lớp tổng quát |
| Dither/alpha hash | Fade nhân vật, tán lá hoặc chuyển LOD | Mẫu hạt, nhiễu hay bóng mờ; chất lượng phụ thuộc temporal filtering và chuyển động |
| Additive | Vệt sáng, điểm phát sáng cách điệu | Không làm nền tối đi; khó đọc trên nền sáng, không phù hợp khói hấp thụ |
| Tách phần đặc và phần blend | Asset chỉ có một vùng nhỏ bán trong suốt | Tăng quản lý material/draw nhưng tránh đưa toàn bộ asset vào đường blend |
| Truyền sáng/khúc xạ riêng | Kính/nước cần đặc tính vật lý hơn | Cần dữ liệu nền, giới hạn renderer, chi phí và thứ tự pass riêng |

Với additive RGB kiểu `source * alpha + destination`, các lớp additive cùng loại có phép cộng giao hoán trong mô hình số lý tưởng; tuy vậy vẫn có depth test, giới hạn chính xác, saturation/tone mapping và tương tác với lớp source-over. Không suy ra rằng toàn bộ hệ hiệu ứng không cần thứ tự.

## 5. Pipeline nền tảng cho alpha blending thông thường

Đối với renderer nhỏ dùng quy ước depth đã nêu, có thể bắt đầu từ cấu hình sau:

| Nhóm/pass | Blending | Depth test | Depth write | Thứ tự khởi điểm |
|---|---|---|---|---|
| Hình học đặc | Tắt | Bật | Bật | Có thể ưu tiên gần → xa, hoặc gom trạng thái có cân nhắc |
| Cutout | Tắt; shader loại theo alpha | Bật | Bật cho phần sống sót | Theo chiến lược opaque của renderer |
| Alpha blend source-over | Bật | Bật | Thường tắt | Xa → gần |
| Overlay màn hình chủ ý | Tùy nhu cầu | Thường tắt hoặc dùng pass riêng | Thường tắt | Theo thứ bậc giao diện |

“Thường” quan trọng: đây là cấu hình xuất phát, không phải lệnh cấm renderer có transparent depth pass hay compositing chuyên biệt.

Quy trình một frame giản lược:

1. Thiết lập render target, viewport và các mask cần thiết.
2. Bật depth write trước khi clear depth; xóa color/depth theo thiết kế frame.
3. Vẽ opaque và cutout để hình thành nền màu cùng lớp che khuất đặc.
4. Tạo danh sách transparent cho **camera đang vẽ**, sau cập nhật transform.
5. Sắp xếp xa → gần theo khóa chiều sâu đã chọn.
6. Bật blending đúng quy ước alpha, giữ depth test và tắt depth write.
7. Vẽ transparent; sau đó thiết lập lại trạng thái cho pass kế tiếp.

Trong API có state tồn tại giữa các draw, việc quên phục hồi mask rất dễ tạo lỗi “frame đầu đúng, frame sau sai”. `clear` cũng chịu ảnh hưởng của các write mask liên quan; không dựa vào trạng thái còn sót lại từ cuối frame trước. WebGL công bố riêng các thao tác clear, depth mask, depth function và blending. [Đặc tả WebGL 1.0.3](https://registry.khronos.org/webgl/specs/1.0.3/).

### 5.1. Vì sao không tắt depth test cho toàn bộ transparent?

Tắt depth test sẽ làm một sprite nằm sau tường vẫn trộn lên màu của tường. Cách này có thể đúng nếu hiệu ứng được thiết kế để nhìn xuyên tường, nhưng sai nếu mục tiêu là một lớp khói bình thường trong không gian 3D.

Cấu hình đúng cho trường hợp nền tảng là:

- Dùng depth của opaque để chặn phần transparent ở phía sau tường.
- Không cho transparent thông thường thay depth đó thành một lớp “đặc giả”.
- Dùng thứ tự blend để tích lũy các lớp transparent còn thấy được.

### 5.2. Tại sao alpha bằng 1 vẫn có thể có vấn đề?

Nếu vật liệu vẫn ở transparent pass với depth write tắt, nó vẫn phụ thuộc thứ tự của pass đó. Shader trả alpha 1 không tự động chuyển draw sang hàng đợi opaque. Engine thường quyết định hàng đợi, biến thể shader và trạng thái từ material trước khi biết alpha tại từng pixel.

Ngược lại, trả alpha nhỏ hơn 1 trong shader nhưng material vẫn không bật blending có thể chỉ làm thay kênh alpha lưu xuống target, còn RGB vẫn ghi đè. Thay một biến màu không đồng nghĩa với đổi đủ render state.

## 6. Sắp xếp theo đối tượng chỉ là một xấp xỉ

### 6.1. Chọn khóa độ sâu cho đúng camera

Để định nghĩa rõ, gọi \(p\) là tâm đối tượng trong world space, \(c\) là vị trí camera, \(f\) là vector hướng nhìn đơn vị hướng về phía trước:

\[
d=(p-c)\cdot f
\]

Đây là độ sâu dọc hướng nhìn, không phải khoảng cách Euclid. Với camera nhìn theo trục view \(-Z\), có thể dùng \(-z_{view}\). Sắp xếp xa → gần nghĩa là `d` lớn trước, trong quy ước này.

```js
// Hàm tiện ích độc lập; forward phải là vector đơn vị.
function viewDepth(center, camera, forward) {
  return (center[0] - camera[0]) * forward[0]
       + (center[1] - camera[1]) * forward[1]
       + (center[2] - camera[2]) * forward[2];
}
```

Một tâm ở rất xa về bên phải nhưng chỉ sâu 2 mét có thể có khoảng cách Euclid lớn hơn tâm nằm thẳng trước camera, sâu 5 mét. Dùng bán kính khoảng cách có thể đảo thứ tự mong muốn, đặc biệt với các mesh lớn có phần phủ lên nhau. Dù vậy, dùng độ sâu dọc view cũng vẫn chỉ là khóa đại diện cho **tâm**, chưa phải chứng minh mọi fragment đều theo cùng thứ tự.

Mỗi camera cần danh sách/khóa riêng: camera chính, gương, ảnh preview hoặc hai mắt XR không được mặc định dùng lại cùng kết quả sort. Với camera cố định, có thể khai thác cấu trúc cảnh, nhưng cần ghi rõ giả định.

### 6.2. Tâm mesh không đại diện cho mọi tam giác

Một cửa kính dài có thể có tâm ở xa hơn tâm một hạt khói nhưng đầu cửa gần camera lại ở trước hạt. Không có một số đơn lẻ luôn mô tả đúng toàn bộ quan hệ che phủ của hai hình lớn.

Tình huống khó hơn là hai mặt phẳng xuyên nhau:

- Ở vùng trái ảnh: A ở trước B.
- Ở vùng phải ảnh: B ở trước A.
- Vẽ cả A trước B sai vùng trái.
- Vẽ cả B trước A sai vùng phải.

Không có thứ tự **theo hai draw nguyên khối** nào giải được cả hai vùng. Cần chia hình học để thay đổi đơn vị sort, dùng phương pháp xử lý theo fragment/lớp hoặc chấp nhận xấp xỉ.

Tự giao nhau trong một mesh, tóc nhiều lớp và nhiều mặt tạo thành chu trình che phủ cũng gặp giới hạn tương tự. Sắp xếp tam giác có thể giảm lỗi nhưng không tự giải được mọi giao cắt, và làm tăng chi phí cập nhật, chỉ số cùng khả năng mất batching. [Giới hạn và cách tiếp cận sorting của Khronos](https://wikis.khronos.org/opengl/Transparency_Sorting).

### 6.3. Tie-break, batching và priority

Nếu hai khóa bằng hoặc rất gần nhau, thứ tự có thể đổi theo frame nếu chương trình dựng lại danh sách không ổn định. Có thể dùng ID cố định làm tie-break để tránh nhấp nháy do hòa điểm. Biện pháp này làm kết quả **ổn định**, không làm hình học giao cắt trở nên đúng.

Không tùy tiện gom tất cả transparent cùng material để giảm draw nếu việc đó phá thứ tự xa → gần. Một renderer có thể phải hy sinh batching cho đúng hình; hoặc chọn kỹ thuật transparency khác để phù hợp ngân sách.

Render priority, sorting layer hay sorting offset hữu ích cho các lớp có chủ đích, như nhãn thế giới hoặc hiệu ứng cố định. Chúng sửa khóa/thứ bậc vẽ, không đổi vị trí vật lý và không cung cấp thêm lớp cho depth buffer. Tên và quy tắc cụ thể tùy engine.

Ví dụ, tài liệu Godot mô tả transparent được vẽ sau opaque, với khóa dựa trên vị trí node; `Render Priority` và `Sorting Offset` có thể hỗ trợ nhưng không chữa mọi chồng lấn. Khi dùng engine khác, hãy kiểm tra khóa thực tế thay vì suy diễn từ tên mesh. [Godot: Transparency sorting](https://docs.godotengine.org/en/stable/tutorials/3d/3d_rendering_limitations.html#transparency-sorting).

## 7. Ví dụ hoàn chỉnh: mô phỏng một điểm ảnh bằng JavaScript

Đoạn này là mô hình CPU tự chứa, không cần thư viện. Nó mô phỏng **một sample**, source-over trên nền đen đục và depth chuẩn `LESS`. Nó không mô phỏng rasterization, độ chính xác GPU, MSAA hay không gian màu màn hình.

Trong một phòng thử của nguyên mẫu game, cần biết tường đặc có che đúng ba lớp mờ hay không trước khi sửa asset. Đầu vào cố định tại sample chung gồm tường RGB `(0.2, 0.2, 0.2)`, depth `0.5`; lam RGB `(0, 0, 1)`, depth `0.7`; lục RGB `(0, 1, 0)`, depth `0.4`; đỏ RGB `(1, 0, 0)`, depth `0.2`. Cả ba lớp có alpha `0.5`; nền đen đục, clear depth `1` và test `LESS`. Đầu ra cần bàn giao là chương trình tự chạy, in hai màu đối chiếu và dừng bằng lỗi nếu bất biến bị vi phạm.

Chép nguyên khối vào `depth-model.js` và chạy bằng Node.js. Các dữ liệu `d` là giá trị depth buffer đã được chuẩn hóa, không phải số mét. Mục đích của mã là chứng minh quan hệ trạng thái và thứ tự bằng các phép tính có thể kiểm tra.

```js
// CPU_DEPTH_LAB: mô hình số độc lập, không truy cập DOM hoặc GPU.
"use strict";
let checks = 0;
function assert(ok, label) {
  checks++;
  if (!ok) throw new Error(label);
}
function closeArray(a, b, eps = 1e-10) {
  return a.length === b.length &&
    a.every((v, i) => Math.abs(v - b[i]) <= eps);
}
function overRGB(src, alpha, dst) {
  return src.map((v, i) => v * alpha + dst[i] * (1 - alpha));
}
function toPM(rgb, a) {
  return [...rgb.map(v => v * a), a];
}
function overPM(src, dst) {
  const k = 1 - src[3];
  return [src[0] + dst[0] * k, src[1] + dst[1] * k,
          src[2] + dst[2] * k, src[3] + dst[3] * k];
}
function farToNear(items) {
  return [...items].sort((a, b) =>
    b.d - a.d || a.id.localeCompare(b.id));
}
function renderPixel(fragments, options = {}) {
  const { depthTest = true, writeTransparent = false,
          cutoff = 0.5 } = options;
  let rgb = [0, 0, 0];
  let depth = 1;
  const accepted = [];
  for (const f of fragments) {
    if (f.kind === "mask" && f.a < cutoff) continue;
    if (depthTest && !(f.d < depth)) continue;
    const solid = f.kind === "opaque" || f.kind === "mask";
    rgb = solid ? [...f.rgb] : overRGB(f.rgb, f.a, rgb);
    // Khi depth test tắt, mô hình cũng không ghi depth.
    if (depthTest && (solid || writeTransparent)) depth = f.d;
    accepted.push(f.id);
  }
  return { rgb, depth, accepted };
}
const wall = { id: "wall", d: 0.5, rgb: [0.2, 0.2, 0.2],
               a: 1, kind: "opaque" };
const blue = { id: "blue", d: 0.7, rgb: [0, 0, 1],
               a: 0.5, kind: "blend" };
const green = { id: "green", d: 0.4, rgb: [0, 1, 0],
                a: 0.5, kind: "blend" };
const red = { id: "red", d: 0.2, rgb: [1, 0, 0],
              a: 0.5, kind: "blend" };
const layers = [red, blue, green];
const sorted = farToNear(layers);
const correct = renderPixel([wall, ...sorted]);
assert(closeArray(correct.rgb, [0.55, 0.30, 0.05]), "đúng màu");
assert(correct.depth === 0.5, "transparent không đổi depth tường");
assert(!correct.accepted.includes("blue"), "xanh lam sau tường bị che");
const reversed = renderPixel([wall, ...[...sorted].reverse()]);
assert(closeArray(reversed.rgb, [0.30, 0.55, 0.05]), "đảo thứ tự đổi màu");
const badWrite = renderPixel([wall, red, green], { writeTransparent: true });
assert(closeArray(badWrite.rgb, [0.6, 0.1, 0.1]), "depth write làm mất lớp");
const noTest = renderPixel([wall, ...sorted], { depthTest: false });
assert(noTest.accepted.includes("blue"), "tắt test làm hiện lớp sau tường");
assert(noTest.depth === 1, "test tắt thì không ghi depth");
const invisible = { ...red, id: "invisible", a: 0 };
const hidden = renderPixel([invisible, blue], { writeTransparent: true });
assert(closeArray(hidden.rgb, [0, 0, 0]), "alpha 0 vẫn chặn nếu ghi depth");
const hole = { ...invisible, kind: "mask" };
const throughHole = renderPixel([hole, blue]);
assert(closeArray(throughHole.rgb, [0, 0, 0.5]), "mask loại không chặn nền");
const edge = { ...hole, a: 0.5 };
assert(renderPixel([edge]).depth === 0.2, "alpha bằng cutoff được giữ");
const a = toPM([1, 0, 0], 0.5);
const b = toPM([0, 0, 1], 0.5);
assert(!closeArray(overPM(a, b), overPM(b, a)), "PM không giao hoán");
assert(closeArray(overPM(a, [0, 0, 0, 0]), a), "nền trong suốt PM");
// PRNG cố định để kiểm tra lặp lại được, không dùng Math.random().
let seed = 123456789;
function random() {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return seed / 4294967296;
}
function rgbaPM() {
  return toPM([random(), random(), random()], random());
}
function shuffle(items) {
  const out = [...items];
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}
for (let k = 0; k < 500; k++) {
  const x = rgbaPM(), y = rgbaPM(), z = rgbaPM();
  assert(closeArray(overPM(x, overPM(y, z)), overPM(overPM(x, y), z)),
         "over PM kết hợp trong sai số số thực");
  const solid = [0.1, 0.3, 0.6, 0.9].map((d, i) => ({
    id: `solid${i}`, d, rgb: [random(), random(), random()],
    a: 1, kind: "opaque"
  }));
  assert(closeArray(renderPixel(shuffle(solid)).rgb, solid[0].rgb),
         "opaque khác depth không phụ thuộc thứ tự");
  assert(closeArray(renderPixel([wall, ...farToNear(shuffle(layers))]).rgb,
                    correct.rgb), "sort khôi phục thứ tự lớp phẳng");
  const src = [random(), random(), random()], alpha = random();
  const dst = [random(), random(), random()];
  assert(closeArray(overRGB(src, alpha, dst),
                    overPM(toPM(src, alpha), toPM(dst, 1)).slice(0, 3)),
         "straight và PM tương đương khi dùng đúng quy ước");
}
console.log("correct RGB:", correct.rgb.map(v => v.toFixed(2)).join(", "));
console.log("reversed RGB:", reversed.rgb.map(v => v.toFixed(2)).join(", "));
console.log("PASS", checks, "checks");
```

Kết quả kỳ vọng:

```text
correct RGB: 0.55, 0.30, 0.05
reversed RGB: 0.30, 0.55, 0.05
PASS 2012 checks
```

### 7.1. Phân tích thiết kế và kết quả

| Quyết định thiết kế | Vì sao chọn như vậy | Cách kiểm chứng trong sản phẩm |
|---|---|---|
| Tách sort khỏi `renderPixel` | Có thể giữ nguyên phép trộn và chỉ đổi thứ tự, không đánh đồng lỗi sort với lỗi alpha | So `correct` với `reversed` |
| Tường được dựng trước, transparent giữ test nhưng không ghi depth | Vẫn chặn lam sau tường, đồng thời giữ đóng góp của cả lục lẫn đỏ ở trước tường | Depth cuối `0.5`, không có `blue` trong danh sách nhận |
| Dùng quy ước straight RGB trên nền đục, kèm hàm PM độc lập | Tránh dùng lẫn hai biểu diễn; cho phép kiểm tra tính tương đương trong điều kiện rõ ràng | 500 bộ số cố định đối chiếu `overRGB` và `overPM` |
| PRNG có seed và phép so với epsilon | Tái hiện cùng dữ liệu, không nhầm sai số dấu phẩy động với sai thuật toán | Chạy lại phải cho cùng tổng `2012 checks` |

**Nhánh biên:** mã thử alpha `0` với ghi depth bật để chứng minh fragment vô hình vẫn có thể chặn lớp sau; mã cũng kiểm tra alpha đúng bằng cutoff `0.5` được giữ vì điều kiện loại là `<`, không phải `<=`. Đây là các đầu vào kiểm thử có chủ đích, không đổi quy tắc material giữa chừng.

**Trường hợp đúng:** tường sâu 0,5 đã ghi depth. Lớp xanh lam sâu 0,7 trượt test, nên không đóng góp. Xanh lá 0,4 được trộn lên tường, rồi đỏ 0,2 trộn lên kết quả đó. Depth cuối vẫn là 0,5.

**Đảo thứ tự nhưng không ghi depth:** cả đỏ lẫn xanh lá đều vượt độ sâu tường. Hai lớp không loại nhau nhưng được trộn sai thứ tự, tạo sai màu chứ không nhất thiết mất hẳn một hình.

**Vẽ đỏ trước và bật ghi depth:** đỏ ghi 0,2; xanh lá 0,4 trượt test, biến mất khỏi phép trộn. Đây là sai che khuất, không chỉ sai hệ số alpha.

Mã thử còn thể hiện một phản ví dụ quan trọng: alpha 0 không tự ngăn ghi depth. Nếu muốn không tồn tại tại vị trí đó, hãy chọn cơ chế phù hợp, chẳng hạn mask; đừng suy luận từ màu nhìn thấy.

### 7.2. Điều kiểm thử này không chứng minh

2.012 kiểm tra số không chứng minh mọi cảnh 3D sẽ đúng. Các lớp trong mô hình cùng phủ một sample, có depth vô hướng đã biết, không giao cắt. Việc `sort` khôi phục kết quả đúng trong tập dữ liệu đó không chứng minh khóa tâm mesh đủ cho mọi tam giác.

Tính kết hợp của over trong biểu diễn premultiplied cũng không cho phép đảo thứ tự lớp. Nó chỉ nói có thể nhóm phép tính cùng thứ tự, trong điều kiện mô hình phù hợp; framebuffer có lượng tử hóa sẽ đưa thêm sai số.

## 8. Thí nghiệm WebGL nhỏ: bật từng lỗi một

Ví dụ sau dùng bốn hình chữ nhật ở độ sâu khác nhau. Đây là các mặt phẳng trong clip space với `w = 1`, tương đương một thí nghiệm chiếu trực giao đơn giản, **không** phải cảnh phối cảnh có camera đầy đủ.

Lưu khối dưới thành `depth-lab.html` và mở bằng trình duyệt bật WebGL. Không tải texture, thư viện hay dữ liệu mạng. Canvas được tạo với `alpha: false` để tách phép trộn giữa các mặt khỏi phép compositing canvas với trang HTML. Tùy chọn này không tắt blending giữa các draw trong WebGL.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Thử nghiệm depth và transparency</title>
<style>
  body { margin: 24px; font: 16px system-ui; background: #eee; color: #171717; }
  label { display: block; margin: 10px 0; }
  canvas { display: block; width: min(100%, 720px); height: auto; border: 1px solid; }
  pre { white-space: pre-wrap; }
</style>
<h1>Depth và thứ tự blend</h1>
<label><input id="wrongOrder" type="checkbox">Đảo thứ tự: gần → xa</label>
<label><input id="writeDepth" type="checkbox">Cho transparent ghi depth</label>
<label><input id="noDepthTest" type="checkbox">Tắt depth test</label>
<canvas id="screen" width="720" height="420"></canvas>
<pre id="info"></pre>
<script>
"use strict";
const canvas = document.getElementById("screen");
const info = document.getElementById("info");
const controls = Object.fromEntries(
  ["wrongOrder", "writeDepth", "noDepthTest"].map(id =>
    [id, document.getElementById(id)])
);
const gl = canvas.getContext("webgl", {
  alpha: false, depth: true, antialias: false
});
if (!gl) {
  info.textContent = "Không tạo được WebGL context trên trình duyệt này.";
} else {
  try {
    start(gl);
  } catch (error) {
    info.textContent = String(error);
  }
}
function start(gl) {
  function shader(type, source) {
    const s = gl.createShader(type);
    if (!s) throw new Error("Không tạo được shader");
    gl.shaderSource(s, source);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {
      throw new Error(gl.getShaderInfoLog(s) || "Lỗi compile shader");
    }
    return s;
  }
  const vs = shader(gl.VERTEX_SHADER, `
    attribute vec2 a_xy;
    uniform vec4 u_rect;
    uniform float u_depth;
    void main() {
      vec2 xy = a_xy * u_rect.zw + u_rect.xy;
      gl_Position = vec4(xy, u_depth * 2.0 - 1.0, 1.0);
    }
  `);
  const fs = shader(gl.FRAGMENT_SHADER, `
    precision mediump float;
    uniform vec4 u_color;
    void main() { gl_FragColor = u_color; }
  `);
  const program = gl.createProgram();
  if (!program) throw new Error("Không tạo được program");
  gl.attachShader(program, vs);
  gl.attachShader(program, fs);
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    throw new Error(gl.getProgramInfoLog(program) || "Lỗi link program");
  }
  gl.useProgram(program);
  const buffer = gl.createBuffer();
  if (!buffer) throw new Error("Không tạo được vertex buffer");
  gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([
    -1, -1, 1, -1, -1, 1,
    -1, 1, 1, -1, 1, 1
  ]), gl.STATIC_DRAW);
  const xy = gl.getAttribLocation(program, "a_xy");
  const rect = gl.getUniformLocation(program, "u_rect");
  const depth = gl.getUniformLocation(program, "u_depth");
  const color = gl.getUniformLocation(program, "u_color");
  gl.enableVertexAttribArray(xy);
  gl.vertexAttribPointer(xy, 2, gl.FLOAT, false, 0, 0);
  const wall = { id: "tường", d: 0.5,
    rect: [0.4, 0, 0.35, 0.7], color: [0.2, 0.2, 0.2, 1] };
  const layers = [
    { id: "lam", d: 0.7, rect: [-0.2, 0, 0.6, 0.6], color: [0, 0, 1, 0.5] },
    { id: "lục", d: 0.4, rect: [-0.05, 0, 0.6, 0.55], color: [0, 1, 0, 0.5] },
    { id: "đỏ", d: 0.2, rect: [0.1, 0, 0.6, 0.5], color: [1, 0, 0, 0.5] }
  ];
  function draw(item) {
    gl.uniform4fv(rect, item.rect);
    gl.uniform1f(depth, item.d);
    gl.uniform4fv(color, item.color);
    gl.drawArrays(gl.TRIANGLES, 0, 6);
  }
  function render() {
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.depthMask(true); // Quan trọng: phục hồi trước khi clear.
    gl.colorMask(true, true, true, true);
    gl.disable(gl.SCISSOR_TEST);
    gl.clearColor(0, 0, 0, 1);
    gl.clearDepth(1);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.depthFunc(gl.LESS);
    if (controls.noDepthTest.checked) gl.disable(gl.DEPTH_TEST);
    else gl.enable(gl.DEPTH_TEST);
    gl.disable(gl.BLEND);
    draw(wall);
    const ordered = [...layers].sort((a, b) => b.d - a.d);
    if (controls.wrongOrder.checked) ordered.reverse();
    gl.enable(gl.BLEND);
    gl.blendEquation(gl.FUNC_ADD);
    gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA,
                         gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.depthMask(controls.writeDepth.checked);
    ordered.forEach(draw);
    gl.depthMask(true);
    gl.disable(gl.BLEND);
    const sample = new Uint8Array(4);
    // NDC x = 0.25, y = 0: nằm trong cả bốn hình.
    const px = Math.floor((0.25 + 1) * 0.5 * canvas.width);
    const py = Math.floor(0.5 * canvas.height);
    gl.readPixels(px, py, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, sample);
    info.textContent = "Draw: tường → " + ordered.map(x => x.id).join(" → ") +
      "\nRGBA8 tại mẫu chung: " + [...sample].join(", ") +
      "\nMặc định: RGB xấp xỉ 140, 77, 13; alpha 255." +
      "\nGL error: " + gl.getError();
  }
  Object.values(controls).forEach(el => el.addEventListener("change", render));
  canvas.addEventListener("webglcontextlost", event => {
    event.preventDefault();
    info.textContent = "WebGL context bị mất. Tải lại trang để tạo lại tài nguyên.";
  });
  render();
}
</script>
</html>
```

### 8.1. Trình tự quan sát

1. **Không đánh dấu gì:** xanh lam ở sau tường bị tường che tại vùng giao nhau; lục và đỏ vẫn thấy. Mẫu chung có RGB chuẩn hóa gần `(0.55, 0.30, 0.05)`; byte có sai khác nhỏ do lượng tử hóa.
2. **Chỉ đảo thứ tự:** vùng chồng đỏ–lục đổi sắc; cả hai vẫn có thể đóng góp do không ghi depth. Đây là sai blend order.
3. **Đảo thứ tự và cho transparent ghi depth:** đỏ được vẽ sớm, ghi độ sâu gần, làm nhiều phần lục/lam bị loại. Đây là sai che khuất do depth write.
4. **Tắt hai ô đầu, chỉ tắt depth test:** phần lam đằng sau tường có thể trộn lên tường. Đây là mất che khuất bởi opaque.
5. **Chỉ bật ghi depth, vẫn xa → gần:** ba mặt phẳng song song có thể trông vẫn đúng. Không được từ đó kết luận ghi depth cho mọi transparent là an toàn; cảnh này có thứ tự toàn cục đặc biệt đơn giản.

`readPixels` dùng để đối chiếu trong phòng thử, không nên để trong vòng lặp game chỉ để theo dõi màu; thao tác đọc ngược GPU có thể gây đồng bộ. Chương trình chỉ vẽ lại khi đổi checkbox, không phải benchmark GPU.

Ví dụ cung cấp mã nguồn và cách kiểm tra; việc JavaScript chạy được về cú pháp không thay thế việc kiểm tra shader, ảnh hiển thị và driver trên trình duyệt thật. Nếu context không tạo được, đọc thông báo trước, không suy luận rằng nguyên lý transparency sai.

## 9. Tại sao một số cách “sửa nhanh” chỉ chữa được một cảnh?

### 9.1. Buộc tất cả transparent ghi depth

Có thể làm mặt gần chặn mặt xa và che bớt tự chồng lớp, nhưng đồng thời loại những đóng góp vốn phải nhìn xuyên qua. Nếu một mesh có nhiều lớp, kết quả còn phụ thuộc thứ tự tam giác bên trong draw.

Một depth pass riêng có thể là quyết định có chủ đích, chẳng hạn muốn nhân vật fade nhưng vẫn giữ hình khối dễ đọc. Khi ấy cần gọi nó là xấp xỉ thiết kế và thử ở các góc nhìn, không gọi là transparency chính xác.

### 9.2. Depth pre-pass không tạo một danh sách đầy đủ các lớp

Một pass chỉ ghi độ sâu thường giữ một lớp theo điều kiện test đã chọn. Nó không bỗng lưu được mọi lớp kính ở một pixel. Nếu ghi toàn bộ bề mặt bán trong suốt ở lần đầu, các bề mặt sau có thể bị loại ở lần blend.

Một số engine có chế độ transparent depth pre-pass xử lý phần gần đục trước, rồi blend phần còn lại. Cách này có thể giúp một số asset, không phải lời giải tổng quát cho mọi alpha mềm hoặc mặt giao nhau. Tên “pre-pass” cần được hiểu theo triển khai engine. Tài liệu Godot mô tả chế độ Depth Pre-Pass vẽ phần hoàn toàn đục trước rồi alpha blend phần còn lại. [Godot: StandardMaterial3D, Transparency](https://docs.godotengine.org/en/stable/tutorials/3d/standard_material_3d.html#transparency).

### 9.3. Vẽ mặt sau rồi mặt trước của vật kín

Với một vật **lồi**, hình học đơn giản và điều kiện vật liệu phù hợp, vẽ mặt quay xa rồi mặt quay gần có thể cho xấp xỉ trực quan tốt hơn một draw hai mặt tùy ý. Nhưng nó không giải quyết được vật lõm, tự giao, nhiều vỏ kính lồng nhau hay thứ tự giữa các đối tượng.

Tắt culling để “nhìn được từ trong” có thể khiến số lớp blend tăng gấp đôi và làm vật tối/đặc hơn dự kiến. Hãy xác định vật là một mặt mỏng hai phía hay một thể tích có vỏ trước–sau. Hai ý nghĩa đó cần thiết kế khác nhau.

### 9.4. Tăng render priority thật lớn

Priority có thể ép một hiệu ứng luôn được nộp sau hiệu ứng khác, nhưng khi camera đi vòng ra sau, quan hệ hình học có thể đảo. Nó cũng không bắt buộc fragment thắng depth test nếu cấu hình vẫn kiểm tra tường.

Dùng priority như một quy tắc nghệ thuật rõ ràng, không dùng như một con số ngẫu nhiên được tăng dần mỗi khi xuất hiện lỗi mới.

### 9.5. Polygon offset không chữa blend order

Depth bias/offset phù hợp một số vấn đề đồng phẳng, nhất là decal hoặc shadow map với cấu hình riêng. Nó thay quan hệ depth theo một quy tắc, không làm source-over giao hoán. Nếu dùng để đẩy một lớp trong suốt xuyên qua tường, bạn có thể đổi một lỗi thành một lỗi khác.

## 10. Khi sắp xếp không đủ: hiểu đúng OIT

**Order-independent transparency** là nhóm phương pháp giảm hoặc bỏ phụ thuộc vào thứ tự nộp các primitive transparent ở mức ứng dụng, bằng dữ liệu và phép xử lý bổ sung. Không có nghĩa mọi phương pháp mang tên OIT đều cho kết quả giống việc sắp chính xác tất cả lớp rồi source-over.

### 10.1. Depth peeling

Ý tưởng là bóc các lớp theo độ sâu qua nhiều lượt, thay vì giữ duy nhất lớp gần nhất. Các lớp thu được có thể được compositing đúng thứ tự. Chi phí tăng với số lượt và số lớp; nếu dừng sớm khi vẫn còn lớp, kết quả không còn đầy đủ. Bộ nhớ trung gian, băng thông và cảnh có nhiều lớp phải được đưa vào ngân sách. [Tài liệu kỹ thuật NVIDIA về depth peeling/OIT](https://developer.download.nvidia.com/assets/gamedev/docs/order_independent_transparency.pdf).

### 10.2. Weighted blended OIT

Nhóm phương pháp này tích lũy màu/độ phủ theo trọng số rồi resolve, tránh phải sort từng đối tượng cho trường hợp được thiết kế. Đây là **xấp xỉ**: nó ổn định hơn cho một số khói/hạt nhưng có thể sai màu hoặc quan hệ lớp với opacity lớn và độ tương phản cao. Không được hứa rằng nó tái tạo chính xác mọi lớp kính.

Khi đánh giá, so với một cảnh tham chiếu đã biết thứ tự, thử alpha nhỏ/lớn, màu sáng/tối và nhiều lớp. Đọc các giới hạn, công thức và cấu hình render target trong công trình gốc thay vì tự chép một hệ số “weight” không rõ ý nghĩa. [McGuire và Bavoil, Weighted Blended Order-Independent Transparency](https://www.jcgt.org/published/0002/02/09/).

### 10.3. Lưu danh sách fragment theo pixel

Một số renderer lưu nhiều fragment rồi sắp hoặc resolve sau. Cách này cần quản lý bộ nhớ, đồng bộ và tình huống vượt dung lượng. Khả năng hỗ trợ tùy API/GPU. Đối với nguyên mẫu game, chọn kỹ thuật đơn giản hơn nhưng hợp đặc điểm asset thường hiệu quả hơn việc triển khai ngay một hệ OIT phức tạp.

Cả các kỹ thuật trên vẫn cần định nghĩa quan hệ với opaque, không gian màu, MSAA, refraction và hậu xử lý. Đổi thuật toán transparency không xóa các quyết định pipeline khác.

## 11. Transparency trong toàn bộ khung hình game

### 11.1. Depth texture dùng cho hiệu ứng chưa chắc có transparent

Nhiều pipeline tạo depth texture chủ yếu từ opaque/cutout. Vì vậy một lớp kính có thể hiện trong ảnh màu nhưng không xuất hiện trong dữ liệu dùng cho soft particle, depth of field, SSAO hoặc screen-space effect. Có renderer thêm transparent depth pass; có renderer không, hoặc chỉ hỗ trợ một tập material.

Khi hiệu ứng sai quanh kính, hãy kiểm tra **depth texture mà chính hiệu ứng đang đọc**, không chỉ depth attachment tại thời điểm cuối frame. Hai tài nguyên đó không nhất thiết là cùng một ảnh hoặc cùng thời điểm.

Tương tự, shadow pass có thể dùng alpha cutout, dither hoặc một quy tắc khác với color pass. Kính alpha 0,3 không bảo đảm bóng nhận được đúng độ sáng 0,7. Phải kiểm tra chế độ đổ bóng của material và renderer.

### 11.2. Soft particles và giao với bề mặt đặc

Sprite hạt cắt vào sàn tạo đường nối cứng. Một kỹ thuật phổ biến là so độ sâu hạt với độ sâu cảnh, rồi giảm alpha gần chỗ giao. Muốn so khoảng cách có ý nghĩa, hai độ sâu phải cùng không gian/tuyến tính hóa đúng quy ước; không lấy trực tiếp hai giá trị depth phối cảnh rồi coi hiệu là mét.

Kỹ thuật này làm mềm giao tuyến với hình học có trong depth cảnh. Nó không tự sắp đúng các hạt với nhau, cũng không biết các lớp transparent bị thiếu khỏi depth texture.

### 11.3. Mặt nước, kính khúc xạ và scene color

Một shader khúc xạ thường lấy màu cảnh đã dựng ở bước trước rồi lấy mẫu lệch theo normal. Nếu ảnh đó được chụp trước transparent, nó không chứa những lớp transparent khác. Hai tấm kính có thể nhìn đúng riêng nhưng không thấy nhau qua khúc xạ.

Đây là giới hạn dữ liệu/thứ tự pass, không nhất thiết là lỗi sort vật thể đơn giản. Trước khi tăng priority, hỏi: “Shader đang đọc ảnh nào, ảnh ấy được tạo lúc nào, và có chứa vật tôi muốn thấy không?”.

### 11.4. UI và nhãn trong thế giới

Một thanh máu trên đầu nhân vật có thể được thiết kế bị tường che hoặc luôn nhìn thấy. Đó là hai yêu cầu khác nhau:

- Bị tường che: cần kiểm tra độ sâu hoặc một cơ chế che khuất tương đương.
- Luôn nhìn thấy: dùng pass overlay/thiết kế UI chủ đích.

Đừng tắt depth test cho mọi hiệu ứng thế giới chỉ vì một nhãn cần overlay. Tách quy tắc hiển thị theo nhóm nội dung giúp tránh hiệu ứng dây chuyền.

## 12. Chi phí: số lớp trên màn hình quan trọng hơn tên hiệu ứng

Transparent thường tốn kém khi nhiều fragment cùng phủ một vùng và vẫn cần shading/blending. Một mesh chỉ hai tam giác nhưng phủ toàn màn hình có thể tốn hơn nhiều mesh nhỏ bị che sớm.

### 12.1. Ước lượng overdraw để đặt câu hỏi

Nếu vùng hiệu ứng chiếm 25% màn hình 1920 × 1080 và trung bình có 12 lớp, số fragment được phủ danh nghĩa là:

\[
1920\times1080\times0,25\times12=6.220.800
\]

Đây không phải số lần shader thực thi chính xác, vì có cắt, depth rejection, MSAA, quad scheduling và tối ưu GPU. Nó là ước lượng đủ để thấy “mỗi sprite chỉ có hai tam giác” không chứng minh hiệu ứng rẻ.

Nếu giảm lớp từ 12 xuống 6, phần phủ danh nghĩa giảm một nửa. Nếu chỉ giảm số đỉnh mỗi sprite vốn đã rất ít, có thể không tác động tới nút thắt fragment. Cần dùng GPU profiler trên thiết bị đích để xác định fill-rate, bandwidth, shader hay CPU sorting đang chi phối.

### 12.2. Những thay đổi nên thử có đo đạc

- Cắt bớt phần rỗng quanh texture thay vì để quad rất lớn với nhiều alpha 0.
- Giới hạn số hạt/lớp khi camera đi vào giữa hiệu ứng, không chỉ khi nhìn từ xa.
- Chuyển phần có thể biểu diễn nhị phân sang cutout nếu hình ảnh cho phép.
- Tách vùng opaque khỏi vùng blend ở asset lớn.
- Giảm độ phân giải hiệu ứng mềm trong pass riêng nếu chấp nhận được lỗi biên.
- Dùng LOD theo diện tích trên màn hình và mật độ lớp, không chỉ khoảng cách.
- Kiểm tra chi phí sort và sự đánh đổi batching; không chỉ đếm draw call.

Mỗi thay đổi cần một cặp ảnh hoặc video quan sát cùng camera, cùng thời điểm, cùng số đối tượng, cùng mức chất lượng. Đo frame time/GPU time thay vì chỉ nhìn FPS vốn có quan hệ nghịch đảo và dễ che bớt thay đổi nhỏ.

## Lỗi thường gặp và cách sửa

Mỗi hàng dưới đây nối dấu hiệu nhìn thấy với nguyên nhân có thể kiểm tra và cách sửa có điều kiện. Không áp dụng tất cả cách sửa cùng lúc: một ảnh nhìn giống nhau có thể đến từ những trạng thái khác nhau.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Phép thử và cách sửa cụ thể |
|---|---|---|
| Hai mặt đặc nhấp nháy khi camera dịch nhẹ; cố sửa bằng blend order | Hai mặt đồng phẳng hoặc độ chính xác depth không đủ gây z-fighting, không phải source-over sai | Loại mặt trùng, dùng decal/bias đúng mục đích; tăng near hoặc giảm far trong phạm vi chơi được rồi kiểm tra camera gần/xa |
| Hai lớp mờ nhảy lớp khi xoay camera; tăng priority tùy ý | Khóa theo tâm đại diện sai quan hệ fragment; một thứ tự draw không giải được mặt giao nhau | Hiện tâm/khóa sort, chia mesh thử; nếu quan hệ đảo theo vùng thì chia hình học, đổi asset hoặc đánh giá OIT thay vì tiếp tục tăng priority |
| Vùng alpha 0 tạo hình chữ nhật vô hình chặn lớp sau | Transparent ghi depth dù không đóng góp màu, làm lớp sau trượt test | Giữ test nhưng tắt write cho blend thông thường; nếu lỗ phải không tồn tại thì dùng mask/discard đúng pass và thử alpha 0 cùng cutoff |
| Khói sau tường vẫn xuất hiện | Test bị tắt, thiếu depth attachment hoặc đang đọc/ghi target khác nên opaque không che được hiệu ứng | Xác nhận attachment của draw, dựng opaque trước và bật depth test; chỉ dùng overlay khi đó là yêu cầu hiển thị đã định |
| Viền sprite tối hoặc sáng quá mức | Dữ liệu straight/PM không khớp blend factor hoặc RGB ở texel biên bị lọc; màu bị nhân alpha hai lần hay đóng góp quá mạnh | Thử texture có quy ước biết trước trên nền đen và trắng; ghép straight với SRC_ALPHA, PM với ONE, cùng ONE_MINUS_SRC_ALPHA cho destination và kiểm tra import/mipmap |
| Biên hạt cắt cứng vào sàn; lấy hiệu depth rồi coi là mét | Giao hình học chưa làm mềm hoặc hai giá trị depth khác không gian/phi tuyến, khiến fade sai theo khoảng cách | Đối chiếu depth cảnh thực dùng, đưa về cùng view-space/tuyến tính hóa, fade theo khoảng cách đã định; nhớ đây không sửa sorting giữa các hạt |
| Giảm tam giác nhưng GPU time không giảm | Diện tích phủ, nhiều lớp và blending có thể đang chi phối hơn vertex count; tiếp tục tối ưu mesh không chạm nút thắt | Giữ camera/số hạt, giảm riêng lớp hoặc diện tích và đo GPU time; nếu cải thiện thì giảm overdraw, cân nhắc LOD hay pass độ phân giải thấp |
| Frame đầu đúng, frame sau sai | Depth write mask còn tắt khi clear hoặc state/target bị rò giữa pass, khiến depth cũ và màu mới không còn tương ứng | Thiết lập target, viewport, mask và clear rõ ở đầu pass; phục hồi depthMask trước clear rồi thử nhiều frame và đổi thứ tự các hiệu ứng |

## 13. Quy trình gỡ lỗi không đoán mò

### Bước 1: Thu nhỏ cảnh nhưng giữ lại điều kiện gây lỗi

Giữ một camera, một bề mặt đặc và hai bề mặt transparent. Tắt các hiệu ứng không liên quan. Ghi lại góc nhìn làm sai, hướng chuyển động và vật liệu từng bề mặt. Nếu lỗi chỉ xuất hiện trong một mesh, giữ mesh đó thay vì thay bằng hai quad quá đơn giản rồi kết luận đã hết lỗi.

### Bước 2: Phân biệt loại sai

Dùng bảng lỗi ngay phía trên để chọn một giả thuyết, rồi thực hiện đúng một phép thử phân biệt. Giữ cả trạng thái trước và sau phép thử để biết lỗi thuộc depth, blending, hình học hay chi phí fragment.

### Bước 3: Ghi lại trạng thái của đúng draw bị sai

Tối thiểu cần biết render target, depth attachment, thứ tự draw, cull mode, depth function, depth write, blend equation/factors và shader đầu ra alpha. Đừng chỉ chụp Inspector của một material rồi bỏ qua override của pass hoặc renderer.

### Bước 4: Thay một yếu tố mỗi lần

Ví dụ, thử tắt depth write nhưng giữ nguyên depth test và thứ tự. Sau đó khôi phục và chỉ đảo thứ tự. Nếu đổi cả ba cùng lúc, ảnh đẹp hơn nhưng bạn không biết giả thuyết nào đúng, dễ tái phát ở camera khác.

### Bước 5: Quay lại cảnh thật và điều kiện xấu

Kiểm tra camera phía trước/phía sau, góc xiên, camera đi vào vật, vật giao nhau, màn hình nhỏ/lớn, MSAA bật/tắt, nền sáng/tối và số lớp lớn nhất có thể xuất hiện. Với game nhiều người, kiểm tra các hiệu ứng do nhiều người chơi tạo đồng thời, không chỉ một bản phát mẫu.

## Bài thực hành

### Bài 1: Tính màu và alpha, không nhìn mã

Nền trong suốt có premultiplied RGBA `(0, 0, 0, 0)`. Lớp xa là xanh lam straight RGB `(0, 0, 1)`, alpha 0,4. Lớp gần là đỏ straight RGB `(1, 0, 0)`, alpha 0,25.

1. Tính premultiplied RGBA cuối khi vẽ đúng xa → gần.
2. Chuyển kết quả sang straight RGB nếu cần.
3. Nếu đổi thứ tự, alpha cuối có đổi không? RGB có đổi không?
4. Vì sao alpha cuối giống nhau không chứng minh màu cuối đúng?

### Bài 2: Chẩn đoán cảnh lá cây

Một quad lá có alpha 0 ở phần nền, 1 ở phần lá và một dải alpha mềm rất hẹp ở mép. Khi có nhiều lá, cảnh bị nhảy lớp; đổi sang mask làm hết nhảy nhưng lá ở xa bị mỏng đi.

1. Chọn cấu hình khởi điểm và nêu rõ điều gì bị đánh đổi.
2. Vì sao không chỉ tăng render priority của toàn bộ tán lá?
3. Những dữ liệu nào cần kiểm tra khi lá thay đổi độ phủ theo khoảng cách?
4. Chọn hai camera test và một phép đo hiệu năng để so sánh.

### Bài 3: Hai mặt phẳng xuyên nhau

Hai tấm mờ A và B giao nhau. Ở vùng trái, A gần hơn B; ở vùng phải, B gần hơn A. Mỗi tấm là một draw và dùng source-over.

1. Chứng minh bằng lời rằng không tồn tại thứ tự hai draw đúng ở cả hai vùng.
2. Nêu một phương án thay đổi asset, một phương án thuật toán và một phương án chấp nhận xấp xỉ nghệ thuật.
3. Tại sao đổi sang premultiplied alpha không giải bài toán thứ tự này?

### Bài 4: Mở rộng thí nghiệm có kiểm soát

Dùng một thí nghiệm độc lập với nền đen đục, clear depth `1`, test `LESS`, tường RGB `(0.2, 0.2, 0.2)` tại depth `0.5` vẽ trước; ba lớp lam/lục/đỏ tại depth `0.7/0.4/0.2`, RGB lần lượt `(0, 0, 1)/(0, 1, 0)/(1, 0, 0)`, cùng alpha ban đầu `0.5`. Cho cả bốn hình phủ sample đang đo. Có thể dùng HTML trong bài hoặc mô hình số đã cung cấp. Đổi alpha của lớp đỏ về 0, bật ghi depth và chọn gần → xa. Dự đoán vùng xanh lá nào biến mất trước khi mở trình duyệt. Sau đó so với hai thử nghiệm độc lập:

- Giữ alpha 0, chỉ tắt depth write.
- Trả alpha về 0,5, chỉ đổi thứ tự về xa → gần.

Đầu ra là bảng ba cấu hình gồm thứ tự draw, RGB dự đoán tại sample chung, depth cuối, quan sát và kết luận nguyên nhân. Nếu không có WebGL, đối chiếu bằng mô hình CPU và ghi rõ chưa quan sát GPU; không ghi kết quả mô phỏng như ảnh đã dựng. Không dùng ảnh chụp đúng một cấu hình để suy ra cấu hình nào đúng cho toàn bộ mesh trong game.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án và giải thích cho Bài 1–4</summary>

#### Bài 1

Sau lớp xa: PM RGBA `(0, 0, 0.4, 0.4)`. Lớp gần có PM RGB `(0.25, 0, 0)`; nhân lớp xa với 0,75 rồi cộng:

- PM RGB cuối: `(0.25, 0, 0.30)`.
- Alpha cuối: `0.25 + 0.75 × 0.4 = 0.55`.
- Straight RGB: xấp xỉ `(0.454545, 0, 0.545455)`.

Nếu đảo thứ tự, PM RGB là `(0.15, 0, 0.4)`, alpha vẫn `0.55`. Công thức alpha gộp hai lớp đối xứng theo tích phần còn lại, nhưng màu gán vào từng vị trí trước/sau có hệ số khác nhau.

#### Bài 2

Mask là khởi điểm hợp lý nếu phần lá không cần bán trong suốt thật, với depth test/write bật cho phần sống sót. Chấp nhận biên nhị phân; xem xét alpha-to-coverage hoặc kỹ thuật dither nếu renderer phù hợp. Kiểm tra import alpha, cutoff, mipmap/giữ độ phủ, minification, LOD và bóng. Priority cố định không biết các lá giao nhau và quan hệ gần–xa đổi theo camera. Thử góc xiên xuyên nhiều lá và góc xa làm lá nhỏ lại; đo GPU time trong cùng điều kiện, kèm ảnh đánh giá biên.

#### Bài 3

Nếu A được nộp sau B, vùng A ở trước đúng nhưng vùng B ở trước sai; đảo lại chỉ đổi vùng sai. Có thể chia mesh tại vùng giao để sort đơn vị nhỏ hơn, dùng một phương pháp OIT phù hợp với ngân sách/độ chính xác, hoặc thay bố cục/hiệu ứng để tránh giao cắt khó nhận thấy. Premultiplied alpha thay biểu diễn RGB, không cung cấp thứ tự fragment.

#### Bài 4

Khi đỏ alpha 0 được vẽ trước và ghi độ sâu gần, nó không thêm màu nhưng vẫn chặn các lớp sâu hơn ở phần phủ của nó. Tắt ghi depth cho phép các lớp sau vượt depth của opaque nếu phù hợp. Đổi sang xa → gần có thể làm trường hợp các mặt phẳng này trông đúng ngay cả khi ghi depth; đó là hệ quả của dữ liệu thử đơn giản, không phải bằng chứng cấu hình ấy tổng quát.

Tại sample chung, ba cấu hình cho kết quả lý tưởng như sau. RGB byte khi chạy WebGL có thể lệch do lượng tử hóa.

| Cấu hình | RGB sau cùng | Depth cuối | Lý do |
|---|---|---|---|
| Đỏ alpha 0, gần → xa, write bật | (0.2, 0.2, 0.2) | 0.2 | Đỏ không đổi màu tường nhưng ghi depth, lục và lam đều trượt |
| Giữ đỏ alpha 0, gần → xa, chỉ tắt write | (0.1, 0.6, 0.1) | 0.5 | Lục vẫn vượt tường, lam sau tường bị loại; đỏ không chặn lục nữa |
| Đỏ alpha 0.5, xa → gần, write bật | (0.55, 0.30, 0.05) | 0.2 | Lam bị tường chặn, lục rồi đỏ lần lượt vượt test; chỉ đúng cho bố trí đơn giản này |

</details>

## Câu hỏi tự kiểm tra

1. Tại sao thay alpha đầu ra từ 1 xuống 0.3 trong shader chưa bảo đảm vật liệu được trộn với nền?
2. Trong WebGL/OpenGL, bật depth write mask nhưng tắt depth test có tạo được pass luôn ghi độ sâu không? Cần cấu hình gì nếu chủ đích là luôn ghi?
3. Tính kết hợp của source-over trong biểu diễn PM cho phép nhóm phép tính và đảo thứ tự lớp giống nhau hay khác nhau?
4. Vì sao một depth pre-pass thông thường không thay thế được danh sách mọi lớp kính tại một pixel?
5. Kính hiện đúng trong color buffer nhưng không ảnh hưởng soft particle: trước tiên cần xem tài nguyên nào và ở thời điểm nào?
6. Một sprite chỉ có hai tam giác nhưng phủ gần cả màn hình, chồng nhiều lớp. Vì sao đếm tam giác hay draw call riêng lẻ không đủ kết luận chi phí thấp?

<details>
<summary>Mở đáp án và giải thích cho Câu 1–6</summary>

1. **Alpha và blend state là hai phần khác nhau.** Nếu pass không bật blending, RGB thường vẫn ghi đè; material còn cần được đưa vào đúng hàng đợi và dùng blend factor tương ứng với straight/PM.
2. **Không.** Khi test tắt, các draw ấy không cập nhật depth buffer. Muốn pass luôn ghi depth, cần có depth attachment phù hợp, bật depth test, dùng điều kiện ALWAYS và bật depth write mask; chỉ dùng cấu hình đó khi chủ đích thực sự là ghi bất kể che khuất.
3. **Khác nhau.** Có thể nhóm các phép over cùng thứ tự trong mô hình phù hợp, nhưng không được tráo lớp vì over không giao hoán; lượng tử hóa framebuffer còn có thể tạo chênh lệch nhỏ giữa các nhóm tính.
4. **Depth buffer thường chỉ giữ một giá trị depth mỗi sample.** Nó không lưu đồng thời màu, alpha và thứ tự của mọi lớp phía sau; cần thêm dữ liệu/pass như peeling hoặc một xấp xỉ có chủ đích.
5. **Xem đúng depth texture mà soft particle đang đọc và pass tạo ra nó.** Nó có thể chỉ chứa opaque/cutout và được tạo trước transparent; ảnh màu cuối đúng không chứng minh hiệu ứng có đủ dữ liệu kính.
6. **Chi phí có thể nằm ở số fragment, shader và băng thông blending.** Nhiều lớp diện tích lớn vẫn phải xử lý dù ít đỉnh; giảm riêng diện tích/lớp rồi đo GPU time mới giúp xác định nút thắt.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ quy ước depth: near/far, clear depth, phép so sánh và ánh xạ projection khớp nhau.
- [ ] Phân loại từng material theo ý nghĩa opaque, mask, blend hoặc kỹ thuật riêng; không chọn transparent chỉ vì ảnh có kênh alpha.
- [ ] Kiểm tra opaque/cutout tạo đủ màu và depth trước pass blend, trên đúng render target và camera.
- [ ] Kiểm tra blend thông thường giữ depth test, thường tắt depth write, với thứ tự xa → gần theo khóa đã ghi rõ.
- [ ] Thử alpha 0, alpha 1 và alpha đúng cutoff; xác nhận quy tắc ghi depth không bị suy ra chỉ từ màu thấy được.
- [ ] Đối chiếu quy ước straight/PM, blend factor RGB/alpha, texture import và mipmap trên cả nền đen lẫn trắng.
- [ ] Xoay camera qua trước/sau và góc xiên; lưu một ca mesh giao nhau để phân biệt giới hạn sort với state bị sai.
- [ ] Xác nhận mask/target/viewport được thiết lập trước clear; chạy nhiều frame và đổi thứ tự hiệu ứng để phát hiện state rò.
- [ ] Kiểm tra depth texture, scene color và shadow pass tại đúng thời điểm nếu soft particle, khúc xạ hay bóng khác ảnh màu.
- [ ] Đo GPU time ở camera có diện tích/lớp tối đa trên thiết bị đích; ghi rõ điều gì mới kiểm bằng CPU và điều gì đã quan sát WebGL.

## 14. Những điều nên nhớ khi quay lại dự án

1. **Độ sâu quyết định ai được xét; blending quyết định màu được trộn thế nào; depth write quyết định ai bị chặn ở các draw sau.**
2. Với source-over nền tảng: opaque/cutout trước; transparent sau, depth test bật, depth write thường tắt, sort xa → gần.
3. Alpha 0 không đồng nghĩa fragment không ghi depth. Alpha 1 không tự chuyển material sang opaque.
4. Premultiplied alpha sửa sự nhất quán biểu diễn, không sửa giao cắt hình học hoặc loại bỏ nhu cầu thứ tự.
5. Tâm mesh là khóa xấp xỉ. Một draw có thể cần hai thứ tự khác nhau tại hai vùng màn hình.
6. Cutout, dither, additive, pre-pass và OIT đều có điều kiện áp dụng. Chọn theo ý nghĩa hình ảnh và giới hạn đo được.
7. Xem đúng tài nguyên ở đúng thời điểm: ảnh màu, depth buffer, depth texture và ảnh scene color không mặc định chứa cùng nội dung.
8. Dùng cảnh nhỏ để kiểm tra giả thuyết, rồi quay lại tình huống nhiều lớp nhất của trò chơi trên nền tảng đích.

## Tài liệu tham khảo

- [Khronos — WebGL 1.0.3 Specification](https://registry.khronos.org/webgl/specs/1.0.3/): API depth, clear, blend và hành vi context. Ví dụ dùng WebGL 1, không yêu cầu extension OIT.
- [Khronos — Rendering Pipeline Overview](https://wikis.khronos.org/opengl/Rendering_Pipeline_Overview): mô hình pipeline và các giai đoạn xử lý.
- [Khronos — `glDepthMask`, OpenGL ES 2.0 reference source](https://github.com/KhronosGroup/OpenGL-Refpages/blob/main/es2.0/glDepthMask.xml): phân biệt ghi độ sâu với kiểm tra độ sâu.
- [Khronos — OpenGL 2.0 Specification](https://registry.khronos.org/OpenGL/specs/gl/glspec20.pdf): phép blending và hệ số RGB/alpha riêng; dùng làm tham chiếu khái niệm tương ứng của WebGL.
- [W3C — Compositing and Blending Level 1, Simple alpha compositing](https://www.w3.org/TR/compositing-1/#simplealphacompositing): source-over và biểu diễn premultiplied.
- [Khronos — glTF 2.0, Alpha Coverage](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#alpha-coverage): phân biệt OPAQUE, MASK và BLEND.
- [Khronos — KHR_materials_transmission](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_materials_transmission/README.md): phân biệt alpha coverage với truyền sáng vật lý.
- [Khronos — Transparency Sorting](https://wikis.khronos.org/opengl/Transparency_Sorting): thứ tự các lớp và giới hạn hình học; trang có phần API OpenGL cũ, không sao chép API legacy vào WebGL.
- [Khronos — Depth Buffer Precision](https://wikis.khronos.org/opengl/Depth_Buffer_Precision): near/far và độ chính xác hữu hạn.
- [NVIDIA — Visualizing Depth Precision](https://developer.nvidia.com/blog/visualizing-depth-precision/): giải thích reversed-Z và mối liên hệ với depth dấu phẩy động.
- [Godot — 3D rendering limitations](https://docs.godotengine.org/en/stable/tutorials/3d/3d_rendering_limitations.html#transparency-sorting): ví dụ giới hạn sorting của engine; liên kết stable có thể thay đổi theo phiên bản, cần đối chiếu bản dự án đang dùng.
- [Godot — StandardMaterial3D, Transparency](https://docs.godotengine.org/en/stable/tutorials/3d/standard_material_3d.html#transparency): các lựa chọn alpha và pre-pass trong engine đó.
- [NVIDIA — Interactive Order-Independent Transparency](https://developer.download.nvidia.com/assets/gamedev/docs/order_independent_transparency.pdf): nền tảng depth peeling.
- [Morgan McGuire và Louis Bavoil — Weighted Blended Order-Independent Transparency, JCGT 2013](https://www.jcgt.org/published/0002/02/09/): thuật toán xấp xỉ và các giới hạn cần cân nhắc.
