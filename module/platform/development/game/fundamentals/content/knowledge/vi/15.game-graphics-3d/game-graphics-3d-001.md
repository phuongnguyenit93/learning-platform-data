# Luồng dựng hình từ hình học đến khung hình

> **Trọng tâm bài học:** theo dấu một tam giác từ dữ liệu hình học qua biến đổi, clipping, rasterization và các phép kiểm tra để xác định đóng góp của nó vào khung hình. **Nguyên tắc cốt lõi:** mỗi giai đoạn có hợp đồng đầu vào, đầu ra và quy ước riêng; tìm lỗi bằng cách kiểm chứng ranh giới đầu tiên bị sai, thay vì thay đồng thời camera, shader và trạng thái vẽ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt dữ liệu mô phỏng với dữ liệu vẽ, và công việc theo đỉnh, theo primitive, theo fragment/mẫu ảnh.
- Tính vị trí một đỉnh qua local, world, view, clip, NDC và viewport với quy ước đã nêu.
- Giải thích vì sao clipping đi trước phép chia W và kiểm chứng tam giác cắt qua biên vùng nhìn.
- Tính UV đúng phối cảnh, đồng thời phân biệt nó với nội suy Z NDC trên màn hình.
- Kiểm chứng kết quả che khuất của hai tam giác đặc khi đảo thứ tự vẽ bằng mô hình JavaScript.
- Khoanh vùng lỗi hình ảnh theo transform, coverage, depth/blend hoặc đích xuất, và nêu giới hạn của phép thử CPU.

## 1. Vì sao một game cần hiểu đường đi của hình ảnh?

Trong một nguyên mẫu game xếp khối, trạng thái mô phỏng có thể chỉ nói: khối hộp ở vị trí nào, xoay bao nhiêu, đang được chọn hay không. Người chơi lại nhìn thấy các mặt hộp, cạnh bị khuất, màu vật liệu và giao diện. Khoảng cách giữa hai cách biểu diễn ấy được nối bằng **luồng dựng hình** hay **rendering pipeline**.

Bài này thuộc chương **Đồ họa 3D** của GAME_DEVELOPMENT_FUNDAMENTALS. Mục đích không phải học thuộc tên mọi bước của một API. Mục đích là theo được một tam giác từ dữ liệu trong bộ nhớ đến đóng góp của nó vào ảnh, rồi dùng đường đi ấy để xây dựng và sửa lỗi nguyên mẫu trò chơi.

Kiến thức đầu vào: vector, phép biến đổi cơ bản, vòng lặp cập nhật game và mảng JavaScript. Chưa cần từng viết shader. Các công thức trong bài dùng vector cột; ví dụ phần mềm dùng phép tính thành phần tương đương để người học không phải phụ thuộc thư viện ma trận.

**Phạm vi:** đây là pipeline rasterization cho hình học tam giác. Ray tracing, hệ vật liệu vật lý đầy đủ và chi tiết từng engine không được triển khai. Một game có thể kết hợp nhiều kỹ thuật, nhưng đường đi nền tảng này vẫn hữu ích khi đọc công cụ phân tích khung hình.

## 2. Nhìn toàn cảnh trước khi đi vào từng bước

Một mesh không tự trở thành ảnh chỉ vì đã được tải vào GPU. Ứng dụng phải cung cấp dữ liệu, chương trình shader, đích vẽ và trạng thái như kiểm tra độ sâu. Pipeline kết hợp các bước lập trình được với những bước do hệ thống đồ họa thực hiện. Tổng quan của Khronos mô tả chuỗi xử lý đỉnh, xử lý primitive, rasterization, shader fragment và các thao tác đầu ra trong OpenGL. [Khronos: Rendering Pipeline Overview](https://wikis.khronos.org/opengl/Rendering_Pipeline_Overview).

```mermaid
flowchart TD
    A[Trang thai mo phong] --> B[Anh chup du lieu de ve]
    B --> C[Chon mesh vat lieu camera va dich ve]
    C --> D[Doc thuoc tinh dinh va chay vertex shader]
    D --> E[Lap rap tam giac va clipping]
    E --> F[Chia phoi canh va viewport]
    F --> G[Rasterization va noi suy]
    G --> H[Fragment shader]
    H --> I[Depth stencil va blending]
    I --> J[Color attachment]
    J --> K[Hau ky giao dien va anh xuat]
    K --> L[Trinh bay len man hinh]
```

Sơ đồ là **mô hình phụ thuộc dữ liệu**, không phải cam kết rằng GPU thực hiện mỗi ô xong hoàn toàn rồi mới sang ô tiếp theo. Các công việc có thể chồng lấp; kiểm tra độ sâu có thể loại công việc sớm khi điều kiện cho phép. Một frame thực tế còn có nhiều pass, mỗi pass có thể chạy lại phần lớn chuỗi trên.

### 2.1. Sáu từ cần phân biệt

| Thuật ngữ | Ý nghĩa trong bài | Không nên nhầm với |
|---|---|---|
| Vertex, đỉnh | Một bộ thuộc tính đầu vào như vị trí, pháp tuyến, UV | Một pixel trên ảnh |
| Primitive | Đơn vị hình học như tam giác sau khi ghép các đỉnh | Một đối tượng gameplay hoàn chỉnh |
| Fragment | Ứng viên đóng góp vào ảnh do rasterization tạo ra | Pixel chắc chắn được hiển thị |
| Sample, mẫu | Một vị trí lấy mẫu coverage/depth trong pixel | Một texel của texture |
| Draw call | Lệnh yêu cầu xử lý một tập hình học với cấu hình hiện tại | Toàn bộ frame |
| Render pass | Một nhóm thao tác vẽ vào các attachment với vòng đời phù hợp | Một lần gọi shader duy nhất |

Ở cấu hình một mẫu mỗi pixel, có thể dùng tâm pixel để giảng giải rasterization. Tuy vậy, nhiều tam giác vẫn có thể tạo nhiều fragment cạnh tranh cùng vị trí. Với multisampling, một pixel có nhiều mẫu coverage/depth; số lần chạy fragment shader cũng không nhất thiết bằng số mẫu. Vì thế câu “fragment shader tô mỗi pixel đúng một lần” là một trực giác sai. [Khronos: Fragment](https://wikis.khronos.org/opengl/Fragment).

### 2.2. Một frame không nhất thiết là một ảnh vẽ thẳng lên màn hình

Ví dụ nguyên mẫu xếp khối có thể dùng:

1. Pass dựng bóng nhìn từ đèn, chỉ cần độ sâu.
2. Pass chính nhìn từ camera người chơi, vẽ các khối đặc.
3. Pass vẽ vật thể bán trong suốt, chẳng hạn khối xem trước vị trí đặt.
4. Pass hậu kỳ và giao diện, xuất ảnh phù hợp đích trình bày.

Bóng và camera người chơi không dùng chung ma trận nhìn. Khối đang được chọn có thể được vẽ thêm một lần để tạo viền. Vì thế đếm “100 đối tượng” chưa cho biết frame có bao nhiêu lượt xử lý hình học hoặc fragment.

## 3. CPU chuẩn bị điều gì, GPU xử lý điều gì?

### 3.1. Từ trạng thái gameplay đến dữ liệu để vẽ

Trạng thái gameplay có thể chứa máu, điểm, thời gian hồi và kết quả va chạm. Phần dựng hình thường chỉ cần một ảnh chụp gồm transform, mesh, vật liệu, dữ liệu hoạt ảnh và camera. Ví dụ:

```text
Gameplay:  id=42, position=(2,0,-4), selected=true, health=80
Render:    mesh=cube, modelMatrix=M42, material=stone, outline=true
```

Không nên để shader quyết định khối đã được đặt hợp lệ hay chưa. Luật chơi quyết định trước; renderer biểu diễn kết quả. Khi một điểm ảnh bị depth test loại, đối tượng gameplay không vì thế biến mất khỏi mô phỏng.

Với mô phỏng fixed-step, renderer có thể nhận transform đã nội suy giữa hai trạng thái. Nội suy ấy phục vụ độ mượt của hình ảnh, không thay đổi kết quả vật lý. Trong game nhiều người, dữ liệu hiển thị cũng có thể là trạng thái nội suy từ snapshot mạng thay vì trạng thái mô phỏng mới nhất.

### 3.2. Các loại dữ liệu phổ biến

| Dữ liệu | Thay đổi điển hình | Vai trò |
|---|---|---|
| Vertex/index buffer | Khi tải hoặc chỉnh mesh | Lưu thuộc tính và cách nối đỉnh |
| Transform mỗi đối tượng | Khi đối tượng di chuyển | Đưa hình học local đến world |
| Camera và phép chiếu | Mỗi frame hoặc khi đổi camera | Xác định góc nhìn |
| Texture và sampler | Khi đổi tài nguyên/cấu hình | Cung cấp dữ liệu bề mặt và cách lấy mẫu |
| Tham số vật liệu | Theo loại vật liệu hoặc đối tượng | Màu, độ nhám, hệ số phát sáng |
| Color/depth attachment | Được đọc/ghi trong pass | Lưu kết quả trung gian hoặc kết quả cuối |

Một mesh hộp có tám vị trí hình học khác nhau, nhưng có thể cần nhiều hơn tám bản ghi vertex. Hai mặt chung một góc có thể cần pháp tuyến hoặc UV khác nhau. Index tham chiếu **cả bộ thuộc tính vertex**, không chỉ tọa độ vị trí. Đây là lý do “gộp tất cả đỉnh trùng vị trí” có thể làm hỏng cạnh cứng hoặc đường nối texture.

### 3.3. Lệnh vẽ và hoàn thành vẽ là hai thời điểm khác nhau

CPU có thể chuẩn bị lệnh của frame tiếp theo trong khi GPU còn xử lý frame trước. Việc gọi một hàm vẽ không có nghĩa ảnh đã hiện lên màn hình ngay khi hàm trả về. Đọc ngược kết quả GPU về CPU hoặc đợi đồng bộ không cần thiết có thể làm mất khả năng chồng lấp công việc.

Trong thực hành, hãy phân biệt:

- Thời gian CPU xây dựng trạng thái và gửi lệnh.
- Thời gian GPU thực thi công việc.
- Thời điểm hệ thống trình bày ảnh lên màn hình.

Đo thời gian quanh một lời gọi gửi lệnh không tự động đo được toàn bộ thời gian GPU. Bài này không cung cấp benchmark GPU; mô hình JavaScript phía dưới chạy hoàn toàn trên CPU.

## 4. Từ đỉnh local đến tọa độ clip

### 4.1. Bốn không gian đầu tiên

Chọn quy ước minh họa: hệ nhìn thuận tay phải, camera nhìn theo trục âm Z, trục Y hướng lên. Với vị trí local đồng nhất `p_local = (x, y, z, 1)`:

```text
p_world = M × p_local
p_view  = V × p_world
p_clip  = P × p_view
        = P × V × M × p_local
```

- `M`, model matrix: đặt một bản sao mesh vào thế giới.
- `V`, view matrix: biểu diễn thế giới trong hệ tọa độ camera.
- `P`, projection matrix: đưa không gian nhìn sang tọa độ clip đồng nhất.

Thứ tự trên gắn với **vector cột**. Một thư viện dùng vector hàng có thể viết thứ tự ngược mà vẫn biểu diễn cùng phép biến đổi. Cách lưu các phần tử ma trận trong mảng và cách nhân vector là hai vấn đề liên quan nhưng không đồng nghĩa. Đừng sửa lỗi bằng cách đảo thứ tự ngẫu nhiên.

Camera không nhất thiết làm mọi vật thực sự dịch chuyển trong thế giới. Nếu camera có transform từ hệ camera sang world là `C`, thì về toán học `V = inverse(C)`. Camera tăng X một đơn vị khiến một vật đứng yên xuất hiện lệch về phía X âm trong view space.

### 4.2. Vertex shader làm gì?

Một vertex shader tối thiểu biến vị trí thành tọa độ clip và chuyển tiếp các thuộc tính cần nội suy. Đoạn GLSL ES 3.00 sau chỉ minh họa hợp đồng giữa các giai đoạn, **không phải ứng dụng WebGL hoàn chỉnh**:

```glsl
#version 300 es
precision highp float;
layout(location = 0) in vec3 aPosition;
layout(location = 1) in vec2 aUV;
uniform mat4 uModel;
uniform mat4 uView;
uniform mat4 uProjection;
out vec2 vUV;
void main() {
    gl_Position = uProjection * uView * uModel * vec4(aPosition, 1.0);
    vUV = aUV;
}
```

`gl_Position` là tọa độ clip bốn thành phần, không phải tọa độ pixel. Shader này chưa tự chia X, Y, Z cho W. Vertex shader cũng không tự lặp qua mọi pixel của tam giác; công việc ấy thuộc giai đoạn sau.

Không nên dựa vào giả định một vertex shader luôn chạy đúng một lần cho mỗi chỉ số trong index buffer. Cơ chế tái sử dụng kết quả và cách thực thi là chi tiết hệ thống. Hãy viết phép biến đổi theo hợp đồng đầu vào/đầu ra, thay vì dùng số lần gọi shader làm bộ đếm gameplay.

### 4.3. Tại sao phải có W?

Với phép chiếu phối cảnh được dùng trong bài, `w_clip = -z_view`. Vật xa hơn có W lớn hơn. Phép chia sau đó khiến cùng một độ dài theo X hoặc Y chiếm ít diện tích ảnh hơn.

W không phải “alpha” và không phải độ sâu đã chuẩn hóa. Tự gán W bằng 1 cho mọi đỉnh sau phép chiếu sẽ làm mất thông tin cần cho phối cảnh và nội suy đúng phối cảnh.

Với phép chiếu trực giao thông thường, W có thể giữ bằng 1. Đó là một phép chiếu khác, không phải phép sửa tạm cho phối cảnh đang sai.

## 5. Clipping trước, chia phối cảnh sau

### 5.1. Ghép đỉnh thành tam giác

Từ index buffer `[0,1,2, 0,2,3]`, chế độ triangle list tạo hai tam giác. Một mesh có thể gồm hàng nghìn tam giác; một tam giác lại có thể chỉ phủ vài mẫu hoặc gần kín màn hình.

**Back-face culling** loại mặt quay lưng theo quy ước winding và trạng thái culling. Nó khác **frustum culling**, thường loại toàn bộ đối tượng/cụm hình học ngoài vùng nhìn, và khác **clipping**, vốn cắt primitive theo biên vùng hợp lệ. Một mặt trước vẫn có thể bị vật khác che; culling mặt sau không thay thế depth buffer.

### 5.2. Vùng clip đồng nhất

Theo quy ước OpenGL/WebGL truyền thống dùng trong ví dụ:

```text
-w ≤ x_clip ≤ w
-w ≤ y_clip ≤ w
-w ≤ z_clip ≤ w
```

Một tam giác cắt qua biên có thể trở thành đa giác với các đỉnh mới, rồi được chia lại thành tam giác. Không thể chỉ bỏ từng đỉnh nằm ngoài: cả ba đỉnh đều có thể nằm ngoài trong khi phần giữa tam giác vẫn đi qua vùng nhìn. Các thuộc tính tại giao điểm cũng phải được tạo bằng nội suy thích hợp trong bước cắt. [Khronos: Vertex Post-Processing](https://wikis.khronos.org/opengl/Perspective_Divide).

Ví dụ một đỉnh ở bên trái màn hình không có nghĩa cả tam giác vô hình. Cắt cạnh tại biên trái giữ lại phần nhìn thấy. Ngược lại, chia cho W trước khi xử lý tam giác đi qua camera có thể dẫn đến tọa độ cực lớn hoặc đảo hình.

**Quy ước không hoàn toàn giống nhau giữa các API:** WebGPU dùng miền độ sâu clip `0 ≤ z_clip ≤ w`, tương ứng NDC Z từ 0 đến 1. Đừng bê nguyên ma trận chiếu và kiểm tra Z của ví dụ OpenGL sang WebGPU mà không chuyển đổi. [W3C WebGPU: Coordinate Systems](https://www.w3.org/TR/webgpu/#coordinate-systems).

### 5.3. Chia phối cảnh và viewport

Sau clipping, với W hợp lệ:

```text
x_ndc = x_clip / w_clip
y_ndc = y_clip / w_clip
z_ndc = z_clip / w_clip
```

Đối với ảnh phần mềm có gốc ở trên trái, rộng `Wpx`, cao `Hpx`, viewport phủ toàn ảnh:

```text
x_screen = (x_ndc + 1) × Wpx / 2
y_screen = (1 - y_ndc) × Hpx / 2
depth    = (z_ndc + 1) / 2       // quy ước OpenGL của bài
```

X bằng `Wpx` nằm trên biên phải, không phải một chỉ số mảng hợp lệ. Pixel được đánh chỉ số từ `0` đến `Wpx - 1`; ví dụ lấy mẫu ở `(x + 0.5, y + 0.5)`. Chỉ số pixel và tọa độ liên tục trên viewport không phải cùng một thứ.

### 5.4. Theo dấu một đỉnh bằng số

Dùng FOV dọc 90°, tỉ lệ khung hình 2, near = 1, far = 9. Model dịch mesh theo Z một lượng -4; camera ở `(0,0,1)` và không xoay. Xét đỉnh local `(1,1,0,1)`:

| Bước | Kết quả |
|---|---|
| Model | World `(1,1,-4,1)` |
| View | View `(1,1,-5,1)` |
| Projection | Clip `(0.5,1,4,5)` |
| Chia W | NDC `(0.1,0.2,0.8)` |
| Viewport 800 × 400, gốc trên trái | Screen `(440,160)`, depth `0.9` |

Với cùng camera, điểm tại `z_view = -1` nằm ở mặt near có NDC Z = -1; điểm tại `z_view = -9` ở mặt far có NDC Z = 1. Depth không phải khoảng cách Euclid đến camera, cũng không tuyến tính theo khoảng cách nhìn trong phép chiếu phối cảnh này.

## 6. Rasterization: từ tam giác liên tục đến các mẫu rời rạc

### 6.1. Coverage khác màu sắc

Rasterizer xét vùng tam giác trên màn hình và xác định mẫu nào được phủ. Một cách học đơn giản là đi qua bounding box, lấy tâm mỗi pixel, rồi kiểm tra tâm ấy có nằm trong tam giác hay không.

Tọa độ barycentric `(λ0, λ1, λ2)` mô tả vị trí bên trong tam giác:

```text
λ0 + λ1 + λ2 = 1
p = λ0 × p0 + λ1 × p1 + λ2 × p2
```

Với quy ước dấu nhất quán, ba hệ số không âm nghĩa là điểm nằm trong hoặc trên biên. Diện tích có hướng gần bằng 0 báo tam giác suy biến; không nên chia cho diện tích ấy.

Hệ thống thật còn quy định cách sở hữu cạnh chung để hai tam giác kề nhau không cùng nhận hoặc cùng bỏ một mẫu trên cạnh. Ví dụ CPU của bài dùng phép kiểm tra có dung sai, chưa triển khai quy tắc cạnh tương đương API. Vì vậy nó hữu ích để hiểu coverage nhưng không phải bộ kiểm chứng ảnh khớp từng bit với GPU.

### 6.2. Thuộc tính cần được nội suy đúng không gian

Giả sử mỗi đỉnh mang UV. Nội suy tuyến tính UV trực tiếp theo barycentric màn hình làm texture méo trên mặt nghiêng khi W khác nhau. Với thuộc tính vô hướng `a` cần nội suy phối cảnh:

```text
a = (λ0 × a0/w0 + λ1 × a1/w1 + λ2 × a2/w2)
    / (λ0/w0 + λ1/w1 + λ2/w2)
```

Áp dụng riêng cho U, V hoặc từng thành phần thuộc tính thích hợp. Ví dụ `λ = (0.25,0.25,0.5)`, `w = (1,2,4)`, `u = (0,1,1)`:

- Nội suy màn hình ngây thơ cho U = 0.75.
- Tử số hiệu chỉnh là `0 + 0.125 + 0.125 = 0.25`.
- Mẫu số là `0.25 + 0.125 + 0.125 = 0.5`.
- U đúng phối cảnh bằng 0.5.

**Không áp dụng công thức ấy lần thứ hai cho depth đã là Z sau chia W.** Trong mô hình này, Z NDC được nội suy tuyến tính theo barycentric màn hình, sau đó ánh xạ sang depth. Nhầm hai loại nội suy làm phép kiểm tra che khuất sai dù UV có vẻ đúng. Đặc tả GLSL ES dẫn đến quy tắc nội suy phối cảnh cho các đầu ra shader có kiểu nội suy phù hợp. [Khronos: OpenGL ES Shading Language 3.20](https://registry.khronos.org/OpenGL/specs/es/3.2/GLSL_ES_Specification_3.20.html).

Một số thuộc tính không được nội suy như UV. Ví dụ mã định danh vật liệu dạng số nguyên thường phải giữ giá trị rời rạc theo primitive, thay vì tạo “vật liệu 1.37”. Normal được nội suy cũng thường cần chuẩn hóa lại trước khi tính ánh sáng.

## 7. Fragment shader, vật liệu và texture

Fragment shader nhận những thuộc tính đã nội suy cùng các tài nguyên liên quan, rồi tạo đầu ra như màu. Một mẫu caro theo UV có thể giúp kiểm tra phối cảnh mà không tải ảnh texture.

Với ánh sáng khuếch tán đơn giản, một mô hình giảng giải là:

```text
L = normalize(huong tu be mat den den)
N = normalize(phap tuyen be mat)
cuong_do = max(dot(N, L), 0)
mau_linear = mau_nen_linear × (anh_sang_nen + cuong_do × mau_den)
```

Đây không phải mô hình vật lý đầy đủ. Điều quan trọng đầu tiên là `N` và `L` cùng hệ tọa độ. Normal không biến đổi như vị trí có W = 1. Khi model có scale không đều, ma trận normal liên quan đến chuyển vị của nghịch đảo phần tuyến tính của phép biến đổi; dùng nguyên ma trận model cho normal có thể làm ánh sáng sai.

Texture không chỉ là ảnh màu. Nó có thể chứa normal, roughness, mặt nạ hoặc dữ liệu độ sâu. Sampler xác định cách lọc và cách xử lý UV vượt miền. Khi một pixel phủ nhiều texel, chỉ lấy một texel gần nhất dễ gây nhấp nháy; mipmap và cách lọc phù hợp giải quyết bài toán lấy mẫu, không phải tăng số tam giác một cách mù quáng.

Một fragment shader trả về alpha 0 chưa chắc làm fragment “không tồn tại”. Nếu không cấu hình blending hoặc discard phù hợp, đầu ra vẫn đi qua các thao tác tiếp theo; depth write cũng là trạng thái riêng. Hãy quyết định rõ vật liệu là đặc, cắt ngưỡng hay bán trong suốt.

## 8. Fragment nào được giữ lại?

### 8.1. Depth test và depth write là hai điều khác nhau

Ở cấu hình thông thường của bài: depth gần bằng 0, xa bằng 1, clear depth = 1, phép so sánh là `LESS`. Fragment chỉ qua khi độ sâu mới nhỏ hơn giá trị đã lưu. Nếu depth write bật, giá trị mới được lưu để fragment tiếp theo so sánh. Tắt depth write vẫn có thể giữ depth test để vật thể bán trong suốt không vẽ đè lên vật đặc phía trước. [Khronos: Depth Test](https://wikis.khronos.org/opengl/Depth_Test).

Ví dụ một mẫu ảnh nhận lần lượt depth 0.8, 0.3, 0.6. Với test và write như trên, cuối cùng mẫu giữ phần ở 0.3. Đảo thứ tự vẽ không đổi bề mặt gần nhất trong ví dụ các mặt đặc có độ sâu khác nhau.

Điều này không bảo đảm thứ tự luôn vô nghĩa: hai mặt đồng phẳng, độ sâu bằng nhau, hiệu ứng blend hoặc shader có tác dụng phụ cần được xét riêng. `LESS` loại fragment bằng depth đã lưu; `LEQUAL` lại chấp nhận bằng. Hai lựa chọn không chữa được mọi hiện tượng z-fighting.

Depth buffer có độ chính xác hữu hạn. Đặt near quá sát 0 và far quá xa có thể gây khó khăn cho khả năng phân biệt các bề mặt gần nhau, tùy phép chiếu và định dạng. Hãy chọn vùng nhìn theo nhu cầu game trước khi tăng chi tiết mesh. Bài dùng depth thường, không triển khai reversed-Z.

### 8.2. Stencil và scissor

Stencil là bộ đệm giá trị rời rạc cùng các phép so sánh/cập nhật, hữu ích cho mặt nạ hoặc một số kiểu viền chọn. Scissor giới hạn hình chữ nhật được phép tác động. Chúng không thay thế clipping hình học hay phép chọn vật thể gameplay.

Một cảnh toàn đen có thể chỉ do scissor hoặc stencil còn sót trạng thái từ pass trước. Khi kiểm tra pipeline, đừng chỉ nhìn mã vertex/fragment shader; đầu ra còn phụ thuộc trạng thái pass.

### 8.3. Blending và vật thể bán trong suốt

Với màu nguồn không nhân alpha trước, blend source-over trên nền đặc có dạng:

```text
C_out = C_src × alpha_src + C_dst × (1 - alpha_src)
```

Nếu RGB nguồn đã được nhân alpha trước, phần nguồn của phương trình không được nhân alpha lần nữa. Dữ liệu và hệ số blend phải khớp nhau. [Khronos: Blending](https://wikis.khronos.org/opengl/Draw_Buffer_Blend).

Vật thể bán trong suốt thường được vẽ sau vật đặc, giữ depth test, tắt depth write và sắp xếp từ xa đến gần ở mức phù hợp. Đây là phương pháp cơ bản, không phải lời giải chính xác cho mọi trường hợp hình học giao nhau hoặc thứ tự thay đổi bên trong cùng mesh.

Ví dụ nền đen, một lớp đỏ alpha 0.5 và một lớp xanh lam alpha 0.5. Đỏ rồi xanh cho RGB `(0.25,0,0.5)`; xanh rồi đỏ cho `(0.5,0,0.25)`. Khác biệt này đến từ phép kết hợp màu, không phải một lỗi của depth buffer.

## 9. Từ attachment đến ảnh người chơi nhìn thấy

Color attachment có thể chỉ là ảnh trung gian. Một pipeline có thể vẽ vào ảnh HDR, áp dụng tone mapping, ghép giao diện rồi xuất sang đích trình bày. Không nên kẹp mọi màu về 0..1 ngay khi tính ánh sáng nếu pipeline sau còn cần dải sáng lớn hơn.

Tính ánh sáng và phối màu cần quy ước màu nhất quán. Với đích sRGB được cấu hình đúng, hệ thống có thể chuyển màu lưu trữ sang linear để blend rồi mã hóa kết quả trở lại. Tránh mã hóa gamma hai lần hoặc coi texture dữ liệu như roughness là ảnh màu sRGB. Chi tiết phụ thuộc định dạng và API đang dùng. [Khronos: Framebuffer](https://wikis.khronos.org/opengl/Framebuffer).

Độ phân giải render target cũng khác kích thước giao diện theo đơn vị CSS hoặc kích thước cửa sổ logic. Nếu thay đổi kích thước ảnh nhưng quên cập nhật aspect ratio của camera, hình tròn có thể thành hình elip. Nếu quên resize depth attachment tương ứng, pass có thể không hợp lệ hoặc cho kết quả ngoài ý muốn.

Cuối cùng, **present** đưa ảnh đến hệ thống trình bày; nó không đồng nghĩa mô phỏng vừa hoàn thành một bước mới. Một game có thể cập nhật mô phỏng nhiều lần trước một lần dựng hình, hoặc dựng hình từ trạng thái nội suy. Nắm được ranh giới này giúp tránh gắn tốc độ game vào tốc độ màn hình.

## 10. Ví dụ hoàn chỉnh: một pipeline tam giác bằng JavaScript

### 10.1. Mục tiêu và giới hạn

Chương trình dưới đây chạy bằng Node.js, không cần package và không cần GPU. Nó có hai tam giác đặc mang mẫu caro UV, xoay trong local, dịch ra world, đổi sang view, chiếu phối cảnh, cắt sáu mặt, rasterize rồi ghi color/depth/ID. Kết quả ảnh là các ký tự `A`, `a`, `B`, `b` và dấu chấm nền.

**Dữ kiện đầu vào của ca mẫu:** target 64 × 32, FOV dọc 90°, near 0.5, far 12, camera `(0,0,0.5)` không xoay. Mesh có ba đỉnh `(-0.9,-0.65,0)`, `(0.9,-0.65,0)`, `(0,0.85,0)` cùng UV lần lượt `(0,0)`, `(1,0)`, `(0.5,1)`. B xoay Y -0.4 radian rồi dịch `(-0.4,0.1,-3)`; A xoay Y 0.45 radian rồi dịch `(0.25,-0.1,-2)`. Lệnh vẽ ban đầu gửi B trước A, không blend, clear depth 1 và test `LESS`.

Lưu **toàn bộ** khối JavaScript thành `pipeline-demo.cjs` ở máy thực hành của bạn, rồi chạy:

```sh
node pipeline-demo.cjs
```

Đây là hướng dẫn để người học tự chạy; bài không đòi hỏi engine, tài khoản, dữ liệu bên ngoài hoặc thiết bị điều khiển. Bộ kiểm tra tự động đi cùng mã xác minh các quan hệ toán học và kết quả mô hình CPU. Nó không chứng minh shader, driver hoặc ảnh GPU thật hoạt động đúng.

Giới hạn được chủ ý giữ rõ:

- Chỉ hình học tam giác và vật liệu đặc; không có texture ảnh, ánh sáng, blend, stencil hay MSAA.
- Phép nhìn chỉ hỗ trợ camera tịnh tiến, không xoay; model chỉ xoay Y rồi tịnh tiến.
- Không cull mặt sau; cả hai winding đều được rasterize.
- Coverage dùng tâm pixel và dung sai, chưa có quy tắc cạnh khớp GPU.
- Độ sâu dùng số JavaScript trong `Float64Array`, không mô phỏng độ chính xác depth texture thực tế.
- Ảnh ký tự là công cụ đọc dữ liệu; tỉ lệ ô chữ trên terminal có thể làm hình trông khác ảnh pixel vuông.

### 10.2. Mã hoàn chỉnh

```javascript
'use strict';

function check(condition, message) {
  if (!condition) throw new Error(message);
}
function close(a, b, epsilon = 1e-10) {
  return Math.abs(a - b) <= epsilon;
}

const WIDTH = 64;
const HEIGHT = 32;
const CAMERA = [0, 0, 0.5];
const NEAR = 0.5;
const FAR = 12;
const FOV_Y = Math.PI / 2;
const ASPECT = WIDTH / HEIGHT;
check(NEAR > 0 && FAR > NEAR && ASPECT > 0, 'Projection invalid');

// Model: rotate Y, then translate. View: inverse camera translation.
function vertexStage(vertex, object) {
  const [x, y, z] = vertex.position;
  const c = Math.cos(object.angle);
  const s = Math.sin(object.angle);
  const world = [
    c * x + s * z + object.translation[0],
    y + object.translation[1],
    -s * x + c * z + object.translation[2]
  ];
  const [vx, vy, vz] = world.map((value, i) => value - CAMERA[i]);
  const f = 1 / Math.tan(FOV_Y / 2);
  const p = [
    f * vx / ASPECT,
    f * vy,
    (FAR + NEAR) / (NEAR - FAR) * vz
      + 2 * FAR * NEAR / (NEAR - FAR),
    -vz
  ];
  check(p.every(Number.isFinite), 'Non-finite clip coordinate');
  return { p, uv: [...vertex.uv] };
}

// Inside each homogeneous clipping half-space means distance >= 0.
const PLANES = [
  p => p[3] + p[0], p => p[3] - p[0],
  p => p[3] + p[1], p => p[3] - p[1],
  p => p[3] + p[2], p => p[3] - p[2]
];
function mixVertex(a, b, t) {
  return {
    p: a.p.map((v, i) => v + t * (b.p[i] - v)),
    uv: a.uv.map((v, i) => v + t * (b.uv[i] - v))
  };
}
function clipPolygon(input) {
  let polygon = input;
  for (const distance of PLANES) {
    if (polygon.length === 0) break;
    const output = [];
    let previous = polygon[polygon.length - 1];
    let dp = distance(previous.p);
    for (const current of polygon) {
      const dc = distance(current.p);
      const previousInside = dp >= 0;
      const currentInside = dc >= 0;
      if (previousInside !== currentInside) {
        // dp + t * (dc - dp) = 0.
        output.push(mixVertex(previous, current, dp / (dp - dc)));
      }
      if (currentInside) output.push(current);
      previous = current;
      dp = dc;
    }
    polygon = output;
  }
  return polygon;
}
function toScreen(vertex) {
  const [x, y, z, w] = vertex.p;
  check(w > 0, 'Clip before dividing by w');
  const invW = 1 / w;
  return {
    x: (x * invW + 1) * WIDTH / 2,
    y: (1 - y * invW) * HEIGHT / 2,
    z: z * invW,
    invW,
    uOverW: vertex.uv[0] * invW,
    vOverW: vertex.uv[1] * invW
  };
}
function edge(a, b, p) {
  return (b.x - a.x) * (p.y - a.y)
       - (b.y - a.y) * (p.x - a.x);
}
function interpolateUV(vertices, lambda) {
  let denominator = 0;
  let u = 0;
  let v = 0;
  for (let i = 0; i < 3; i++) {
    denominator += lambda[i] * vertices[i].invW;
    u += lambda[i] * vertices[i].uOverW;
    v += lambda[i] * vertices[i].vOverW;
  }
  check(denominator > 0, 'Invalid perspective denominator');
  return [u / denominator, v / denominator];
}
function makeTarget() {
  return {
    depth: new Float64Array(WIDTH * HEIGHT).fill(1),
    ids: new Uint8Array(WIDTH * HEIGHT),
    color: new Array(WIDTH * HEIGHT).fill('.'),
    coveredSamples: 0,
    depthPasses: 0,
    rasterTriangles: 0
  };
}
function rasterize(vertices, object, target) {
  const [a, b, c] = vertices;
  const area = edge(a, b, c);
  if (Math.abs(area) < 1e-10) return;
  target.rasterTriangles++;
  const minX = Math.max(0, Math.floor(Math.min(a.x, b.x, c.x)));
  const maxX = Math.min(WIDTH - 1, Math.ceil(Math.max(a.x, b.x, c.x)));
  const minY = Math.max(0, Math.floor(Math.min(a.y, b.y, c.y)));
  const maxY = Math.min(HEIGHT - 1, Math.ceil(Math.max(a.y, b.y, c.y)));
  for (let y = minY; y <= maxY; y++) {
    for (let x = minX; x <= maxX; x++) {
      const sample = { x: x + 0.5, y: y + 0.5 };
      const lambda = [
        edge(b, c, sample) / area,
        edge(c, a, sample) / area,
        edge(a, b, sample) / area
      ];
      if (lambda.some(value => value < -1e-10)) continue;
      target.coveredSamples++;
      // NDC z is screen-linear here. Do not perspective-correct it again.
      const zNdc = lambda[0] * a.z + lambda[1] * b.z + lambda[2] * c.z;
      const depth = Math.max(0, Math.min(1, (zNdc + 1) / 2));
      const index = y * WIDTH + x;
      if (!(depth < target.depth[index])) continue;
      const [u, v] = interpolateUV(vertices, lambda);
      const checker = (Math.floor(u * 6) + Math.floor(v * 6)) & 1;
      target.depth[index] = depth;
      target.ids[index] = object.id;
      target.color[index] = checker ? object.symbol.toLowerCase() : object.symbol;
      target.depthPasses++;
    }
  }
}
const mesh = [
  { position: [-0.9, -0.65, 0], uv: [0, 0] },
  { position: [ 0.9, -0.65, 0], uv: [1, 0] },
  { position: [ 0,    0.85, 0], uv: [0.5, 1] }
];
const objects = [
  { id: 2, symbol: 'B', angle: -0.4, translation: [-0.4, 0.1, -3] },
  { id: 1, symbol: 'A', angle:  0.45, translation: [0.25, -0.1, -2] }
];
function render(order) {
  const target = makeTarget();
  for (const object of order) {
    const polygon = clipPolygon(mesh.map(vertex => vertexStage(vertex, object)));
    for (let i = 1; i + 1 < polygon.length; i++) {
      rasterize([polygon[0], polygon[i], polygon[i + 1]].map(toScreen), object, target);
    }
  }
  return target;
}

// A. All six planes: a crossing triangle survives, but a fully outside one does not.
function cv(x, y, z, w = 1, u = 0, v = 0) {
  return { p: [x, y, z, w], uv: [u, v] };
}
const crossing = clipPolygon([
  cv(-2, -0.5, -2, 1, 0, 0),
  cv(0.8, -0.5, 0, 1, 1, 0),
  cv(0, 0.8, 0, 1, 0.5, 1)
]);
check(crossing.length >= 3, 'Crossing triangle must not disappear');
check(crossing.every(v => PLANES.every(d => d(v.p) >= -1e-10)), 'Clipping failed');
check(clipPolygon([cv(2, 0, 0), cv(3, 0, 0), cv(2, 1, 0)]).length === 0,
      'Fully outside triangle must disappear');

// B. Perspective interpolation differs from naive screen-linear interpolation.
const uvTest = interpolateUV([
  { invW: 1, uOverW: 0, vOverW: 0 },
  { invW: 0.5, uOverW: 0.5, vOverW: 0 },
  { invW: 0.25, uOverW: 0.25, vOverW: 0 }
], [0.25, 0.25, 0.5]);
check(close(uvTest[0], 0.5), 'Perspective UV must be 0.5, not 0.75');

// C. For this opaque scene, reversing draw order must not change the final image.
const image = render(objects);
const reversed = render([...objects].reverse());
check(image.color.join('') === reversed.color.join(''), 'Draw order changed color');
check(image.ids.every((id, i) => id === reversed.ids[i]), 'Draw order changed IDs');
check(image.depth.every((d, i) => close(d, reversed.depth[i])), 'Depth mismatch');
const countA = image.ids.filter(id => id === 1).length;
const countB = image.ids.filter(id => id === 2).length;
check(countA > 0 && countB > 0, 'Both objects must remain partly visible');
check(image.ids.some(id => id === 0), 'Background must remain visible');
check(image.depth.every(d => Number.isFinite(d) && d >= 0 && d <= 1), 'Invalid depth');

for (let y = 0; y < HEIGHT; y++) {
  console.log(image.color.slice(y * WIDTH, (y + 1) * WIDTH).join(''));
}
console.log('PASS: clipping, perspective UV, opaque order and finite depth');
console.log({ countA, countB, coveredSamples: image.coveredSamples,
              depthPasses: image.depthPasses, rasterTriangles: image.rasterTriangles });
```

### 10.3. Cách đọc kết quả

Ảnh sẽ có hai vùng tam giác giao nhau, vùng của A gần hơn che một phần B; mỗi vùng có chữ hoa/chữ thường để biểu diễn caro UV. Sau ảnh, chương trình in `PASS: clipping, perspective UV, opaque order and finite depth` nếu toàn bộ kiểm tra đi qua.

Với nguyên bộ dữ kiện và mã trên, bảng tổng hợp sau ảnh phải là:

| Đại lượng đầu ra | Giá trị | Điều cần đối chiếu |
|---|---:|---|
| `countA` | 50 | Số mẫu cuối cùng giữ ID 1 |
| `countB` | 15 | Số mẫu cuối cùng giữ ID 2 |
| `coveredSamples` | 75 | Số lượt được coverage nhận, không phải số pixel duy nhất |
| `depthPasses` | 75 | Số lượt qua depth test trong thứ tự B rồi A |
| `rasterTriangles` | 2 | Hai tam giác không suy biến đi vào rasterization |

Đảo thứ tự thành A rồi B vẫn giữ 50 mẫu A, 15 mẫu B và cùng ảnh/depth cuối, nhưng `depthPasses` còn 65 vì các mẫu B bị A che đã bị loại trước khi ghi. Các số này là kết quả xác định của mô hình CPU và lưới mẫu trong bài, không phải dự đoán số lần shader GPU thực thi.

`countA` và `countB` đếm số mẫu cuối cùng thuộc mỗi đối tượng, không phải số fragment đã xử lý. `coveredSamples` đếm số lần coverage nhận mẫu, gồm cả phần sau này bị depth test loại. `depthPasses` đếm số lần ghi sau khi qua test; nó có thể khác khi đảo thứ tự vẽ dù ảnh cuối giống nhau. Đó là ví dụ nhỏ của khác biệt giữa **đúng kết quả** và **lượng công việc để đạt kết quả**.

Hai tam giác chính không chủ ý cắt qua near plane. Vì vậy có kiểm tra clipping riêng với đầu vào clip-space đi qua cả biên trái và mặt near. Đừng coi việc ảnh chính trông đúng là bằng chứng mọi nhánh clipping đã được dùng.

### 10.4. Những chi tiết mã cần hiểu trước khi sửa

1. `vertexStage` vẫn giữ UV nguyên gốc; clipping sinh UV tại đỉnh giao mới trước khi `toScreen` tính `uv/w`.
2. `clipPolygon` cắt một đa giác lồi lần lượt qua sáu nửa không gian. Sau cắt, render dùng tam giác quạt; cách này phù hợp vì kết quả vẫn lồi.
3. `toScreen` chỉ chia W sau clipping. Đảo thứ tự sẽ phá trường hợp hình học đi qua camera.
4. `rasterize` chia edge function cho diện tích có hướng, vì vậy nhận được cả hai winding khi không cull.
5. `zNdc` nội suy tuyến tính trên màn hình; UV dùng mẫu số nội suy `1/w`.
6. Màu chỉ ghi sau khi qua depth test. Việc thực hiện test trước tính caro là tối ưu thủ công hợp lệ cho mô hình thuần này, không có shader gây tác dụng phụ.
7. Clear depth = 1 và so sánh nhỏ hơn nghĩa là mẫu đúng depth 1 không vượt qua. Đây là hệ quả trạng thái được chọn, không phải lý do để đổi far plane tùy tiện.

Lưu ý biên số học: “đúng depth 1” nói về giá trị được đem so sánh. Trong mô hình dùng số thực dấu phẩy động, tổng barycentric có thể lệch rất nhỏ khỏi 1; một mẫu hình học trên far plane có thể được tính thành `0.9999999999999999` và qua `LESS`. Không dùng mô hình này để chứng minh quy tắc biên hoặc độ chính xác depth của GPU; khi kiểm thử, phân biệt sai lệch làm tròn với sai quy ước phép chiếu và dùng ca có giá trị biểu diễn chính xác để kiểm tra riêng phép so sánh.

Ba quyết định thiết kế đáng giữ khi mở rộng là: **tách vertex stage và rasterizer** để có thể kiểm tra clip-space mà chưa cần nhìn ảnh; **lưu ID bên cạnh màu/depth** để đo che khuất không bị mẫu caro làm nhiễu; **so sánh cả hai thứ tự vẽ** để kiểm tra tính bất biến của kết quả cảnh đặc, nhưng không ép bộ đếm công việc phải bằng nhau. Nhánh biên đã có đầu vào riêng: tam giác cắt đồng thời biên trái và near phải còn đa giác hợp lệ; tam giác hoàn toàn ngoài mặt phải phải cho danh sách rỗng. Ngoài ra, diện tích màn hình gần 0 được bỏ trước phép chia barycentric để tránh tạo NaN. Đó là ba loại kết quả khác nhau: giữ phần hợp lệ, loại hoàn toàn và bỏ primitive suy biến.

## 11. Một quy trình tìm lỗi theo đúng đường đi dữ liệu

Giả sử khối xem trước trong game xếp khối biến mất khi camera tiến gần. Đừng thay vật liệu ngẫu nhiên. Hãy đi từ tín hiệu cụ thể:

| Hiện tượng | Giả thuyết cần kiểm tra | Thử nghiệm nhỏ có giá trị |
|---|---|---|
| Không có đối tượng nào xuất hiện | Camera, projection, target, viewport hoặc shader sai | Vẽ một tam giác màu cố định trong clip space để tách lỗi transform |
| Có hình nhưng ở sai vị trí | Nhầm hệ tọa độ, thứ tự nhân hoặc camera inverse | Theo dấu một đỉnh qua từng không gian bằng số |
| Tam giác vỡ khi đi sát camera | Chia W trước clipping hoặc xử lý near sai | Cho đúng một tam giác cắt qua near và kiểm tra không có NaN |
| Mặt trước mất, mặt sau hiện | Winding/culling hoặc scale âm | Tạm tắt culling để xác định nguyên nhân, rồi sửa quy ước |
| Texture trượt/méo trên mặt nghiêng | Nội suy UV không đúng phối cảnh | Dùng caro và đặt các đỉnh có W khác nhau |
| Vật xa vẽ đè vật gần | Thiếu depth attachment, test/write/clear sai | Vẽ hai tam giác đặc giao nhau, đảo thứ tự vẽ |
| Kính che mất cảnh sau nó | Depth write hoặc blend sai | Tách pass đặc và bán trong suốt, kiểm tra từng trạng thái |
| Hình kéo giãn khi resize | Aspect hoặc viewport chưa đổi | So sánh tỉ lệ target với camera sau resize |
| Màu quá tối hoặc bạc | Sai linear/sRGB hoặc mã hóa hai lần | Kiểm tra định dạng texture và đích xuất, không chỉ hệ số đèn |

Thử nghiệm clip-space màu cố định chỉ giúp khoanh vùng. Nó bỏ qua một phần đường đi nên không xác minh model/view/projection đã đúng. Tương tự, tắt depth test để nhìn thấy vật không có nghĩa nên bỏ depth test khỏi bản hoàn chỉnh.

## 12. Liên hệ với hiệu năng và trải nghiệm chơi

Pipeline giúp diễn giải vì sao một cảnh ít tam giác vẫn có thể chậm. Một tam giác khổng lồ với fragment shader phức tạp, nhiều texture và nhiều lớp trong suốt có thể tốn hơn hàng trăm tam giác nhỏ có vật liệu đơn giản. Ngược lại, hàng nghìn đối tượng nhỏ có thể làm CPU tốn thời gian chuẩn bị lệnh và thay trạng thái.

Hãy nêu giả thuyết theo tài nguyên bị giới hạn:

- **CPU/submission:** nhiều draw nhỏ, cập nhật tài nguyên liên tục, đồng bộ đợi GPU.
- **Xử lý hình học:** quá nhiều đỉnh, nhiều pass vẽ lại mesh, biến dạng vertex nặng.
- **Fragment/fill:** độ phân giải cao, overdraw, shader phức tạp, bán trong suốt chồng lớp.
- **Băng thông/bộ nhớ:** texture lớn, attachment nhiều, đọc/ghi ảnh trung gian dày đặc.

Giảm độ phân giải render chỉ là một phép thử. Nếu GPU fragment-bound, nó có thể giúp nhiều; nếu CPU-bound, kết quả có thể rất ít thay đổi. Không kết luận từ FPS duy nhất, và không dùng thời gian chạy renderer CPU trong bài để suy ra GPU thật sẽ nhanh hay chậm thế nào.

Với mục tiêu 60 frame/giây, khoảng thời gian trung bình giữa các frame là khoảng 16.67 ms. Đây không phải “ngân sách 16.67 ms riêng cho mỗi hệ thống” để rồi cộng mọi hệ thống lên. Cần nhìn frame time và cách các công việc chồng lấp, đồng thời kiểm tra những frame chậm bất thường.

Chất lượng hình ảnh phục vụ luật chơi. Vật phẩm tương tác cần phân biệt được với nền; khối đang đặt phải hiển thị trạng thái hợp lệ rõ ràng; camera không nên cắt mất thông tin quan trọng. Tối ưu làm mất tín hiệu gameplay có thể tăng FPS nhưng giảm trải nghiệm.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể và phép thử xác nhận |
|---|---|---|
| Vật đứng yên chạy cùng chiều camera; đảo ma trận ngẫu nhiên để chữa | Dùng camera-to-world thay cho view hoặc trộn quy ước vector; vị trí clip sai ngay từ transform | Dùng `V = inverse(C)` với quy ước vector cột và `P × V × M × p`. Dịch camera +1 theo X, xác nhận X view của điểm world cố định giảm 1. |
| Tam giác nổ thành vệt lớn khi gần camera; bỏ cả tam giác nếu một đỉnh ở ngoài | Chia W trước clipping hoặc loại quá sớm; gây chia gần 0 hoặc mất phần vẫn thấy được | Cắt primitive trong clip-space rồi mới chia W, nội suy thuộc tính tại đỉnh giao. Thử riêng tam giác cắt near và kiểm tra mọi đỉnh kết quả thỏa sáu bất đẳng thức clip. |
| Caro méo trên tam giác nghiêng dù vị trí các đỉnh đúng | Nội suy trực tiếp UV bằng barycentric màn hình khi W khác nhau; texture không theo phép chiếu | Nội suy `u/w`, `v/w`, `1/w` rồi chia cho mẫu số chung. Dùng dữ kiện mục 6.2 để thu U = 0.5 thay vì 0.75; không áp dụng lại phép hiệu chỉnh đó lên Z NDC. |
| Vật xa ghi đè vật gần; đảo draw order đổi ảnh của hai mặt đặc có độ sâu khác nhau | Thiếu depth attachment, clear sai, tắt test hoặc write; không giữ được bề mặt gần nhất | Tạo depth target, clear 1, bật test `LESS` và write cho cấu hình depth thường của bài. Đảo thứ tự A/B, so sánh màu, ID và depth cuối, không đòi `depthPasses` giống nhau. |
| Khói thành ô đặc hoặc vùng alpha 0 vẫn che vật sau | Không bật blend/cutout phù hợp, hoặc để fragment trong suốt ghi depth; alpha không tự vô hiệu hóa mọi thao tác | Chọn rõ cutout hay bán trong suốt. Với source-over cơ bản, cấu hình blend khớp alpha, vẽ sau vật đặc, giữ depth test và tắt depth write; thử trên nền caro có một vật đặc phía trước. |
| Mặt hộp mất sau scale âm | Scale âm có thể đảo winding; culling loại mặt khác dự kiến, không phải mesh tự mất vertex | Tạm tắt culling để khoanh vùng, rồi điều chỉnh quy ước mặt trước hoặc dữ liệu winding theo phép biến đổi thực tế. Kiểm tra cả scale dương và âm, không để tắt culling che lỗi vô thời hạn. |
| Hình tròn kéo thành elip sau resize; sửa bằng tăng độ phân giải texture | Aspect/viewport hoặc kích thước attachment không khớp target; phép chiếu biến dạng dù texture tốt | Resize color/depth target đồng bộ, đặt viewport đúng vùng mới, tính lại aspect từ kích thước render target. Vẽ hình chuẩn trước/sau resize và so tỉ lệ, không lấy kích thước CSS thay vô điều kiện cho kích thước pixel. |

## Bài thực hành

Bốn bài độc lập: mỗi bài bắt đầu từ dữ kiện gốc đã nêu, không giữ các thay đổi thử nghiệm của bài trước. Đầu ra cần nộp là phép tính, bảng quan sát hoặc bản sửa cục bộ có giải thích, không chỉ ảnh “trông có vẻ đúng”.

### Bài 1: Theo dấu đỉnh và độ sâu

Dùng FOV dọc 90°, aspect 2, near 1, far 9; model dịch Z -4; camera ở `(0,0,1)` không xoay; viewport 800 × 400, gốc trên trái. Đỉnh local là `(0,0,0,1)`.

1. Tính world, view, clip, NDC, screen và depth.
2. Giữ X local = 1, so sánh screen X khi Z view là -3 và -6.
3. Giải thích vì sao không thể lấy depth nhân far để ra khoảng cách camera trong ví dụ này.

**Đầu ra:** một bảng sáu giai đoạn cho đỉnh tâm, hai giá trị screen X cho `X view = 1`, và một câu giải thích tính phi tuyến của depth.

### Bài 2: Kiểm tra che khuất

Trong chương trình, chỉ thay Z translation của A từ -2 thành -5, giữ các thông số khác.

1. Dự đoán đối tượng nào nằm trước ở phần giao nhau; xét cả độ nghiêng của các tam giác.
2. Chạy lại kiểm tra đảo thứ tự vẽ. Ảnh cuối có nên vẫn giống nhau không?
3. Tạm bỏ điều kiện depth test trong một bản sao thực hành. Điều gì thay đổi khi đảo thứ tự?

Không dùng việc B hiện lên để kết luận A đã rời mô phỏng. Ta chỉ thay dữ liệu dựng hình.

**Đầu ra:** bảng dự đoán và quan sát cho hai thứ tự vẽ, số mẫu A/B cuối cùng khi còn depth test, cùng kết luận riêng cho bản bỏ test. Ở bản bỏ test, tạm bỏ riêng các assertion đòi hai ảnh giống nhau để quan sát sự khác biệt có chủ ý; không sửa bản gốc đang dùng làm mốc đúng.

### Bài 3: Chủ động làm lỗi UV

Thay việc tính UV trong `rasterize` bằng nội suy trực tiếp UV theo barycentric màn hình. Muốn làm phép so sánh này rõ ràng, giữ lại UV gốc trong dữ liệu screen và tăng độ nghiêng quanh Y nhưng tránh làm tam giác gần như nhìn nghiêng thành đường thẳng.

Đầu vào kiểm tra số độc lập là `lambda = (0.25,0.25,0.5)`, `u = (0,1,1)`, lần lượt dùng `w = (1,2,4)` và `w = (2,2,2)`.

1. Kiểm tra công thức số ở mục 6.2 để thấy hai kết quả khác nhau trước khi nhìn ảnh.
2. Quan sát caro; vì sao ảnh ký tự độ phân giải thấp có thể khó lộ lỗi?
3. Nếu tất cả W bằng nhau, hai công thức còn khác nhau không?

**Đầu ra:** bảng U ngây thơ/U đúng cho hai bộ W; chỉ rõ dữ liệu UV bổ sung ở screen, công thức dùng để gây lỗi và giới hạn khi đánh giá caro bằng ảnh ký tự. Nếu thay hàm `interpolateUV` vốn có bài kiểm tra đúng, giữ lại bản đúng và tạo nhánh thử riêng để assertion U = 0.5 không bị hiểu nhầm là lỗi không mong đợi.

### Bài 4: Phân loại sự cố pipeline

Một nguyên mẫu có ba lỗi độc lập: mặt hộp mất sau khi scale X = -1; khói vẽ thành tấm vuông đặc; hình tròn thành elip khi đổi cửa sổ. Với mỗi lỗi, chỉ ra giai đoạn hoặc trạng thái cần kiểm tra trước. Không dùng một lời giải chung “tăng độ phân giải”.

**Đầu ra:** bảng ba hàng gồm triệu chứng, giả thuyết, một thử nghiệm cô lập và tiêu chí xác nhận sau sửa. Thiết kế thử nghiệm chỉ thay một nhóm trạng thái mỗi lần để kết luận nguyên nhân có ý nghĩa.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1:** tâm local thành world `(0,0,-4,1)`, view `(0,0,-5,1)`, clip `(0,0,4,5)`, NDC `(0,0,0.8)`, screen `(400,200)`, depth 0.9. Với X view = 1, clip X = 0.5: tại Z view = -3, screen X xấp xỉ 466.67; tại -6 là 433.33. Độ lệch khỏi tâm giảm một nửa khi khoảng cách theo trục nhìn tăng gấp đôi. Depth là kết quả ánh xạ phép chiếu có phép chia theo W, không phải khoảng cách tuyến tính.

**Bài 2:** khi A lùi về Z translation = -5, mọi điểm của A trong mesh này đều xa hơn mọi điểm của B theo hướng nhìn; B che A tại phần giao. Xoay Y làm Z thay đổi theo X, nhưng biên dao động chưa đủ đảo kết luận ấy. Với cảnh đặc và độ sâu không bằng nhau, đảo thứ tự vẫn không đổi ảnh cuối: còn 6 mẫu A và 25 mẫu B trong cả hai thứ tự. Bỏ test khiến lệnh vẽ sau ghi đè vùng giao: B rồi A sẽ để A phủ phần giao dù A xa hơn, còn A rồi B để B phủ phần giao. Vì thế thứ tự trở nên quyết định; bộ kiểm tra ảnh bất biến của bản gốc phải bị tách khỏi thử nghiệm gây lỗi này.

**Bài 3:** với `w = (1,2,4)`, nội suy ngây thơ cho U = 0.75 còn đúng phối cảnh cho U = 0.5. Với `w = (2,2,2)`, cả hai cho U = 0.75 vì hệ số W chung triệt tiêu. Để gây lỗi có kiểm soát, `toScreen` giữ thêm `u: vertex.uv[0]`, `v: vertex.uv[1]`; nhánh thử trong rasterizer lấy `u = lambda.reduce((sum, value, i) => sum + value * vertices[i].u, 0)` và tương tự cho V, thay vì chia các tổng `u/w`, `v/w` cho tổng `1/w`. Giữ hàm đúng để phép kiểm tra số gốc vẫn có giá trị. Ký tự không phải ảnh texture độ phân giải cao; khác biệt nhỏ có thể bị lượng tử hóa bởi mẫu caro hoặc lưới hiển thị, nên dùng kết quả số làm bằng chứng trước khi kết luận từ ảnh.

**Bài 4:** bảng đối chiếu có thể là:

| Triệu chứng | Giả thuyết và thử nghiệm cô lập | Tiêu chí sau sửa |
|---|---|---|
| Mất mặt sau scale X = -1 | Scale âm đảo winding; tạm tắt culling, không đổi camera hay mesh | Cấu hình mặt trước/winding đúng làm mặt cần thấy hiện ở cả scale dương và âm khi bật lại culling |
| Khói là tấm vuông | Alpha bị bỏ qua hoặc blend/cutout sai; kiểm tra alpha mẫu rồi thử pass trong suốt trên nền caro | Nền hiện qua vùng trong suốt, vật đặc phía trước vẫn che khói; không có depth write vô tình từ vùng alpha 0 |
| Tròn thành elip | Aspect/viewport/target chưa resize đồng bộ; vẽ hình chuẩn và ghi kích thước từng thành phần | Target và depth khớp kích thước, aspect đúng tỉ lệ target, hình chuẩn giữ tỉ lệ sau resize |

Đây là ba lớp nguyên nhân khác nhau; mỗi phép thử chỉ là bước khoanh vùng, không phải bằng chứng toàn pipeline đã đúng.

</details>

## Câu hỏi tự kiểm tra

Trước khi coi mình hiểu luồng dựng hình, hãy tự nói thành lời đường đi của **một** đỉnh và **một** fragment, thay vì chỉ liệt kê thuật ngữ.

1. Một fragment bị depth test loại có làm đối tượng tương ứng biến mất khỏi mô phỏng không? Vì sao?
2. Vì sao mesh hộp có tám vị trí hình học vẫn có thể cần nhiều hơn tám bản ghi vertex?
3. Culling đối tượng, culling mặt sau và clipping primitive khác nhau ở đơn vị bị loại hoặc bị sửa như thế nào?
4. Một draw call có đồng nghĩa một render pass hoặc một frame không? Nêu một trường hợp đối tượng được xử lý nhiều lần trong frame.
5. Nếu fragment shader xuất alpha 0, có thể mặc nhiên kết luận nó không tác động lên depth không? Vì sao?
6. Vì sao thời gian CPU đo quanh lời gọi gửi lệnh vẽ không đủ để kết luận GPU đã dựng xong ảnh? Có thể dùng thời gian mô hình JavaScript này làm benchmark GPU không?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. **Không.** Depth test chỉ quyết định đóng góp ở đích dựng hình. Đối tượng và luật chơi vẫn tồn tại trong trạng thái mô phỏng, trừ khi logic gameplay riêng thay đổi chúng.
2. **Vì index tham chiếu toàn bộ bộ thuộc tính.** Cùng vị trí nhưng cần normal khác để giữ cạnh cứng, hoặc UV khác tại đường nối, thì phải có bản ghi vertex riêng; gộp chỉ theo position sẽ làm mất thông tin bề mặt.
3. **Culling đối tượng** có thể loại toàn bộ đối tượng/cụm ngoài vùng nhìn; **culling mặt sau** loại primitive theo hướng mặt/winding; **clipping** giữ và cắt phần primitive trong vùng hợp lệ, có thể sinh đỉnh mới. Chúng không thay thế lẫn nhau hoặc thay depth test.
4. **Không.** Draw call là một yêu cầu vẽ với cấu hình cụ thể; một pass có thể chứa nhiều draw, một frame có nhiều pass. Cùng khối hộp có thể được vẽ vào shadow pass, pass chính và pass viền chọn nên số đối tượng không bằng số draw hay số lần xử lý hình học.
5. **Không.** Alpha, blend, discard, depth test và depth write là các phần khác nhau của hợp đồng vẽ. Nếu fragment không bị loại và write còn bật, vùng màu trong suốt vẫn có thể ghi depth; cần chọn rõ chiến lược vật liệu và trạng thái pass.
6. **Gửi lệnh và hoàn tất là hai mốc khác nhau.** CPU/GPU có thể làm việc chồng lấp nên lời gọi trả về không bảo đảm GPU đã xong hoặc ảnh đã present. Cần công cụ đo GPU/đồng bộ phù hợp với API và hiểu chi phí phép đo; renderer JavaScript chỉ đo công việc CPU của mô hình giảng giải, không đại diện driver, shader hay phần cứng GPU.

</details>

## Checklist trước khi xuất bản

- [ ] Tách được snapshot dữ liệu vẽ khỏi luật gameplay; kiểm tra việc không hiện trên ảnh không tự sửa trạng thái mô phỏng.
- [ ] Ghi rõ quy ước vector, trục camera và thứ tự `P × V × M`; đối chiếu được bảng số local → screen ở mục 5.4.
- [ ] Xác nhận vertex stage xuất clip-space bốn thành phần, clipping xảy ra trước phép chia W và không tạo NaN với ca cắt near.
- [ ] Chạy cả ca tam giác cắt biên lẫn ca hoàn toàn ngoài; phân biệt clipping với culling đối tượng và culling mặt sau.
- [ ] Kiểm tra primitive có diện tích gần 0 được bỏ trước phép chia barycentric, và bounding box không truy cập ngoài target.
- [ ] Đối chiếu UV đúng phối cảnh bằng phép tính U = 0.5; không hiệu chỉnh phối cảnh thêm lần nữa cho Z NDC.
- [ ] Clear depth, phép so sánh và depth write nhất quán; đảo thứ tự cảnh đặc không đổi màu, ID hoặc depth cuối trong ca mẫu.
- [ ] Nếu thêm vật liệu trong suốt, kiểm tra blend khớp quy ước alpha, thứ tự vẽ và chính sách depth write bằng cảnh có nền và vật che.
- [ ] Khi resize hoặc thêm pass, kiểm tra camera aspect, viewport, color/depth target và quy ước linear/sRGB ở từng đích.
- [ ] Lưu kết quả số, giả thuyết hiệu năng và giới hạn phép đo; không dùng riêng FPS, số tam giác hoặc kết quả CPU để khẳng định chất lượng/hiệu năng GPU.

## Tổng kết

Một cách nhớ ngắn: **chuẩn bị dữ liệu → biến đổi hình học → giữ phần hợp lệ → lấy mẫu → tính màu → quyết định đóng góp → xuất ảnh**. Khi một frame sai, hãy hỏi dữ liệu bắt đầu lệch ở ranh giới nào. Khi một frame chậm, hãy hỏi lượng công việc đang tăng ở giai đoạn nào. Cùng một mô hình tinh thần phục vụ cả tính đúng, tốc độ và khả năng đọc được của trò chơi.

## Tài liệu tham khảo

1. [Khronos OpenGL Wiki — Rendering Pipeline Overview](https://wikis.khronos.org/opengl/Rendering_Pipeline_Overview). Tra cứu vai trò và quan hệ giữa vertex processing, rasterization, fragment shader và các thao tác đầu ra; dùng để đối chiếu sơ đồ tổng quan, không coi sơ đồ là lịch thực thi tuần tự của GPU.
2. [Khronos OpenGL Wiki — Vertex Post-Processing](https://wikis.khronos.org/opengl/Perspective_Divide). Tra cứu clipping, perspective divide và viewport transform theo quy ước OpenGL; đặc biệt phân biệt clip-space với NDC và window coordinates.
3. [Khronos — OpenGL ES Shading Language 3.20, mục 4.5 Interpolation Qualifiers](https://registry.khronos.org/OpenGL/specs/es/3.2/GLSL_ES_Specification_3.20.html). Tra cứu ý nghĩa `smooth`, `flat` và liên hệ với nội suy phối cảnh; snippet trong bài dùng cú pháp GLSL ES 3.00, không dùng các tính năng chỉ có ở 3.20.
4. [Khronos OpenGL Wiki — Depth Test](https://wikis.khronos.org/opengl/Depth_Test). Tra cứu điều kiện depth test, depth write và khả năng kiểm tra sớm; đối chiếu trạng thái thay vì suy luận từ việc fragment shader có xuất màu.
5. [Khronos OpenGL Wiki — Blending](https://wikis.khronos.org/opengl/Draw_Buffer_Blend). Tra cứu phương trình/hệ số blend, alpha và xử lý màu đích sRGB; dùng khi chuyển từ hai tam giác đặc sang vật liệu bán trong suốt.
6. [W3C — WebGPU, mục 3.3 Coordinate Systems và Primitive Clipping](https://www.w3.org/TR/webgpu/#coordinate-systems). Tra cứu các miền tọa độ và quy ước clip Z `0 ≤ z ≤ w` của WebGPU để không sao chép nguyên phép chiếu OpenGL sang một API có hợp đồng khác.
