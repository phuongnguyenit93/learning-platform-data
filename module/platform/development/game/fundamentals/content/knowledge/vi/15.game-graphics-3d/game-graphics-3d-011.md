# Theo dấu một khung hình từ lúc gửi lệnh vẽ đến khi hiển thị bằng công cụ chụp khung hình

> **Trọng tâm bài học:** Theo dấu một khung hình bằng cách nối đúng draw call, trạng thái và tài nguyên với phần ảnh chúng tạo ra. **Nguyên tắc cốt lõi:** Tìm ranh giới đầu tiên lệch hợp đồng, thử một thay đổi có kiểm soát và chỉ kết luận trong phạm vi bằng chứng đã thu được; nhật ký ứng dụng, capture API và phép đo hiển thị không thay thế cho nhau.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt việc CPU gọi API, GPU thực thi, compositor nhận ảnh và màn hình phát sáng.
- Xác định khung hình cần bắt bằng cấu hình, số khung ứng dụng và trạng thái cảnh.
- Đọc thứ tự draw, framebuffer, shader, texture, viewport, depth và blending tại một sự kiện cụ thể.
- Đi ngược từ ảnh cuối tới tài nguyên trung gian, xác định pass đầu tiên lệch hợp đồng thay vì đoán từ hình thức lỗi.
- Viết kết luận gắn với mã capture, một thay đổi nhỏ và bằng chứng kiểm tra sau sửa.
- Liệt kê phần chưa kiểm chứng: biên dịch shader trên thiết bị, ảnh thực tế, thời gian GPU và hiển thị vật lý.

## 1. Bối cảnh và điều kiện chuẩn bị

Một khối hộp xuất hiện sai vị trí chưa chắc do ma trận sai. Có thể khối hộp được vẽ đúng vào một texture trung gian, nhưng bước ghép texture ra canvas vẫn dùng viewport của texture đó. Nếu chỉ nhìn ảnh cuối, ta rất dễ sửa nhầm camera. Chụp khung hình giúp đặt câu hỏi chính xác hơn: **lệnh nào tạo ra phần ảnh này, nó đọc và ghi tài nguyên nào, với trạng thái nào?**

Bài này thuộc phần Đồ họa 3D trong GAME_DEVELOPMENT_FUNDAMENTALS. Ta tự viết một cảnh WebGL 2 nhỏ, theo dấu ba bước vẽ của chính mình, chủ động tạo một lỗi viewport rồi đối chiếu với công cụ chụp khung hình. Không phân tích ứng dụng không có quyền truy cập, không coi nhật ký tự ghi là bằng chứng GPU đã chạy, và không dùng một bản capture để suy ra toàn bộ độ trễ từ thao tác đến màn hình.

Bạn nên biết khái niệm đỉnh, tam giác, vertex/fragment shader, framebuffer và depth buffer. Ví dụ có đủ mã để chạy độc lập; không cần engine, mô hình tải ngoài, ảnh tải mạng hoặc tài khoản dịch vụ. Cần trình duyệt hỗ trợ WebGL 2. Công cụ capture là một phần thực hành riêng, không phải điều kiện để hiểu mã kiểm thử thuần JavaScript.

### 1.1. Từ vựng dùng nhất quán

| Thuật ngữ | Nghĩa trong bài | Không được đánh đồng với |
|---|---|---|
| Khung ứng dụng | Một lần hàm `render` của ta chuẩn bị và gửi lệnh | Một lần quét vật lý của màn hình |
| Draw call | Lệnh yêu cầu vẽ hình học, như `drawElements` | Tất cả công việc cần để hoàn thành một khung |
| Pass | Nhóm công việc có mục đích, đích ghi và trạng thái liên quan | Một khái niệm được mọi API biểu diễn giống hệt nhau |
| Framebuffer | Tập attachment làm đích ghi của các thao tác phù hợp | Texture tự có khả năng xuất hiện trên màn hình |
| Capture | Bản ghi công cụ tạo ở tầng API/tài nguyên mà nó hỗ trợ | Video quay màn hình hoặc bộ đo độ trễ đầu-cuối |
| Replay | Công cụ dựng lại công việc từ bản ghi trong điều kiện được hỗ trợ | Chính phiên chạy gốc với lịch lập lịch giống từng thời điểm |
| Event ID | Định danh một sự kiện trong bản capture cụ thể | Số dòng nguồn, số draw hoặc mã ổn định giữa hai bản capture |
| Nhật ký ứng dụng | Dữ liệu ta chủ động ghi để mô tả ý định/trạng thái theo dõi | Bản capture độc lập của toàn bộ driver/GPU |

## 2. Một khung hình đi qua những ranh giới nào?

Trong một nguyên mẫu trò chơi, cập nhật luật chơi và điều khiển tạo ra trạng thái cần vẽ. Mã dựng hình biến trạng thái đó thành tham số camera, vật liệu và chuỗi lệnh. Nhưng kết thúc hàm JavaScript không có nghĩa là ảnh đã đến mắt người chơi.

```mermaid
flowchart LR
    A["Trạng thái trò chơi"] --> B["CPU chuẩn bị dữ liệu và gọi API"]
    B --> C["Trình triển khai và hàng đợi đồ họa"]
    C --> D["GPU ghi attachment trung gian"]
    D --> E["GPU tạo ảnh đầu ra canvas"]
    E --> F["Compositor của trình duyệt"]
    F --> G["Hệ thống trình bày và màn hình"]
    B -. Nhật ký của ứng dụng .-> L["Trace do ta tự ghi"]
    C -. Ranh giới phụ thuộc công cụ .-> H["Capture đồ họa"]
    D -. Tài nguyên và trạng thái .-> H
    E -. Kết quả dựng hình .-> H
```

Sơ đồ là mô hình trách nhiệm, **không phải biểu đồ thời gian chính xác**. Các khung có thể chồng lấp công việc; trình duyệt còn có quy trình và luồng riêng. Không được lấy chiều dài một mũi tên làm độ trễ.

Trong WebGL, drawing buffer được đưa cho compositor của trang theo các quy tắc của trình triển khai và đặc tả. `preserveDrawingBuffer` điều khiển việc bảo toàn nội dung buffer, không biến canvas thành bộ đo thời điểm màn hình sáng. Điểm dừng của capture WebGL vì vậy không bao trùm mọi bước của hệ điều hành và màn hình. [Đặc tả WebGL: Drawing Buffer](https://registry.khronos.org/webgl/specs/latest/1.0/#THE_DRAWING_BUFFER)

### 2.1. Bốn câu hỏi, bốn loại bằng chứng

| Câu hỏi | Bằng chứng phù hợp ban đầu | Giới hạn cần ghi |
|---|---|---|
| Mã của ta có gọi nhánh vẽ HUD không? | Trace/điểm dừng trong mã của ta | Có thể ghi sai hoặc bỏ sót lời gọi ngoài wrapper |
| Draw HUD dùng framebuffer và blending nào? | Capture API với trạng thái tại draw | Chỉ trong phạm vi context/API và khung được bắt |
| Khung chậm do CPU hay GPU? | CPU profiler và công cụ đo GPU phù hợp | Cần mẫu lặp, điều kiện đo; capture có thể gây nhiễu |
| Từ bấm nút đến điểm ảnh sáng mất bao lâu? | Phương pháp đo độ trễ đầu-cuối phù hợp | Không suy ra chỉ từ timestamp CPU hoặc draw count |

Một lệnh vẽ có thể trở về nhanh trên CPU nhưng còn công việc chưa hoàn tất. `finish()` chặn cho đến khi các lệnh trước đó hoàn thành; chèn nó vào vòng lặp để “đo cho chắc” sẽ thay đổi cách chương trình vận hành. Nó cũng không chứng minh màn hình đã phát ra điểm ảnh. Trong bài này không cần gọi `finish()`. [MDN: `WebGLRenderingContext.finish()`](https://developer.mozilla.org/en-US/docs/Web/API/WebGLRenderingContext/finish)

## 3. Chọn công cụ theo tầng đang quan sát

Đối với ví dụ WebGL của bài, lựa chọn thực hành là **Spector.js**. Tài liệu của dự án mô tả việc bắt lệnh, trạng thái hình ảnh và thông tin WebGL context. Hãy dùng bản phát hành tương thích trình duyệt của bạn và đọc hướng dẫn cài từ dự án chính thức; đừng tải một extension có tên tương tự từ nguồn không rõ. [Spector.js: dự án chính thức](https://github.com/BabylonJS/Spector.js)

Đối với chương trình native do bạn xây dựng, RenderDoc là một lựa chọn khác khi API, nền tảng và cấu hình được hỗ trợ. Quy trình mở executable, bắt khung rồi dùng Event Browser, Pipeline State và Texture Viewer được mô tả trong hướng dẫn của dự án. Không mặc định rằng cách launch một executable áp dụng nguyên xi cho mọi trình duyệt hoặc mọi engine. [RenderDoc: Quick Start](https://github.com/baldurk/renderdoc/blob/v1.x/docs/getting_started/quick_start.rst)

| Bạn đang có gì? | Chọn đường đi | Đừng làm gì chỉ để được một file capture |
|---|---|---|
| Trang WebGL tự viết ở máy phát triển | Công cụ WebGL như Spector.js | Không nới bảo mật trình duyệt tùy tiện |
| Bản build native của chính dự án | Frame debugger tương thích API/build đó | Không giả định mọi backend đều hỗ trợ |
| Chỉ có ảnh chụp màn hình của một lỗi | Tạo ca tái hiện nhỏ trước | Không khẳng định shader hoặc driver có lỗi chỉ từ ảnh |
| Dự án có dữ liệu riêng tư | Cảnh thử nghiệm với tài nguyên tổng hợp | Không tải capture chứa texture/dữ liệu riêng lên nơi công cộng |
| Mục tiêu là đo hiệu năng | Tách lượt đo bình thường khỏi lượt capture | Không lấy độ trễ của lượt đang capture làm chuẩn phát hành |

**Phạm vi quyền truy cập:** chỉ bật công cụ trên trang, context hoặc tiến trình của chính bạn, hoặc nơi bạn được phép kiểm tra. Bản capture có thể chứa texture, hình học, shader và giá trị uniform. Trước khi chia sẻ, kiểm tra nội dung thực tế và người nhận; tên file “demo” không bảo đảm bên trong vô hại.

## 4. Thiết kế ca tái hiện: ba draw đủ đặt câu hỏi đúng

Ta dựng một khối hộp vào texture màu 320 × 180, sau đó ghép texture ra canvas 640 × 360 và vẽ thêm một tam giác vàng bán trong suốt làm HUD. Góc quay của khối hộp cố định; không có ngẫu nhiên, mạng hoặc mô phỏng vật lý. Khi bật lỗi, chỉ viewport của bước ghép bị sai.

```mermaid
flowchart TD
    A["SceneProgram + hình học khối hộp"] --> B["SceneFBO"]
    B --> C["SceneColor 320 x 180"]
    B --> D["SceneDepth 320 x 180"]
    C --> E["ComposeProgram"]
    E --> F["DefaultFramebuffer 640 x 360"]
    G["HudProgram + tam giác phủ"] --> F
    F --> H["Drawing buffer để compositor sử dụng"]
```

### 4.1. Hợp đồng mong đợi của một khung

| Bước | Lệnh vẽ | Đích | Viewport | Đọc | Trạng thái đáng kiểm tra |
|---|---|---|---|---|---|
| Scene | `drawElements`, 36 chỉ số | `SceneFBO` | 0, 0, 320, 180 | Hình học khối hộp | Depth bật; blending tắt |
| Compose | `drawArrays`, 3 đỉnh | Default framebuffer | 0, 0, 640, 360 | `SceneColor` ở texture unit 0 | Depth tắt; blending tắt |
| HUD | `drawArrays`, 3 đỉnh | Default framebuffer | 0, 0, 640, 360 | Không có texture | Depth tắt; blending bật |

Đây là **hợp đồng của ví dụ**, không phải quy tắc rằng pass nào cũng cần đúng một draw. `clear`, thay framebuffer, upload dữ liệu và đổi trạng thái là các sự kiện quan trọng nhưng không cộng vào ba draw trên. Số dòng lệnh trong công cụ thường lớn hơn ba.

### 4.2. Giả thuyết lỗi trước khi chạy

- Scene đúng, Compose sai viewport: ảnh khối hộp chỉ nằm trong vùng trái dưới bằng một phần tư diện tích canvas; phần còn lại mang màu clear của framebuffer mặc định.
- HUD đặt lại viewport đầy đủ nên vẫn xuất hiện ở góc phải trên. Đây là dấu hiệu giúp tách lỗi ghép ảnh khỏi camera của Scene.
- Đổi góc quay hoặc tọa độ đỉnh không phải cách sửa nguyên nhân này.
- Nếu ảnh khác mô tả, phải kiểm tra dữ kiện của phiên chạy; không ép mọi hình méo thành cùng một lỗi.

Viewport ánh xạ tọa độ chuẩn hóa sang vùng tọa độ cửa sổ. Đổi kích thước canvas hoặc đổi đích vẽ không thay thế trách nhiệm thiết lập viewport phù hợp. Trong bài ta gọi `viewport` tường minh cho mỗi pass để hợp đồng dễ đọc. [MDN: `viewport()`](https://developer.mozilla.org/en-US/docs/Web/API/WebGLRenderingContext/viewport)

## 5. Sản phẩm mẫu: cảnh của chính ta và một lỗi có công tắc

**Đầu vào cố định:** khối hộp tám đỉnh, 36 chỉ số, góc quay 0,55 rad; SceneColor 320 × 180, drawing buffer dự kiến 640 × 360 và ô chọn lỗi bật/tắt. **Sản phẩm đầu ra:** một trang HTML tự chứa, ba draw Scene → Compose → HUD mỗi lượt render và trace `frame-lab-v1` để đối chiếu; khi người học chạy công cụ, thêm một cặp capture A/B kèm biên bản chứng cứ. Ảnh dự kiến và các trường hợp dưới đây là hợp đồng để kiểm tra, không phải kết quả GPU đã đo sẵn.

Lưu đoạn sau thành `frame-lab.html` trong thư mục thực hành riêng của bạn. Mở bằng trình duyệt hỗ trợ WebGL 2; có thể dùng máy chủ phát triển cục bộ quen thuộc nếu công cụ capture yêu cầu ngữ cảnh trang phù hợp. Mã không tải tài nguyên mạng. Không cần đưa mã này vào dự án sản phẩm.

Đây là bản mẫu để người học chạy và bắt khung. Mục kiểm thử cuối bài phân biệt kiểm tra mã thuần JavaScript với việc thực sự chạy GPU; không hiểu rằng hình minh họa dự kiến đã được chụp sẵn.

```html
<!doctype html>
<meta charset="utf-8">
<title>Frame Lab - own WebGL2 scene</title>
<style>
  body { font: 16px system-ui; background: #222; color: #eee; }
  canvas { display: block; width: 640px; height: auto;
           max-width: 100%; border: 1px solid #888; }
  pre { white-space: pre-wrap; }
</style>
<label><input id="bug" type="checkbox"> Bật lỗi viewport ở Compose</label>
<canvas id="view" width="640" height="360"></canvas>
<pre id="note"></pre>
<script>
"use strict";
const canvas = document.querySelector("#view");
const bugBox = document.querySelector("#bug");
const note = document.querySelector("#note");
const gl = canvas.getContext("webgl2", {
  alpha: false, antialias: false, preserveDrawingBuffer: false
});
if (!gl) {
  note.textContent = "Không tạo được WebGL 2; chưa chạy được cảnh GPU.";
  throw new Error("WebGL2 unavailable");
}
let lost = false;
canvas.addEventListener("webglcontextlost", event => {
  event.preventDefault();
  lost = true;
  note.textContent = "Context đã mất. Tải lại trang trước khi thử tiếp.";
});
function need(value, label) {
  if (value === null) throw new Error("Không tạo được: " + label);
  return value;
}
function makeProgram(vertexSource, fragmentSource) {
  function compile(type, source) {
    const shader = need(gl.createShader(type), "shader");
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
      const message = gl.getShaderInfoLog(shader);
      gl.deleteShader(shader);
      throw new Error("Shader compile: " + message);
    }
    return shader;
  }
  const vs = compile(gl.VERTEX_SHADER, vertexSource);
  const fs = compile(gl.FRAGMENT_SHADER, fragmentSource);
  const program = need(gl.createProgram(), "program");
  gl.attachShader(program, vs);
  gl.attachShader(program, fs);
  gl.linkProgram(program);
  const ok = gl.getProgramParameter(program, gl.LINK_STATUS);
  const message = gl.getProgramInfoLog(program);
  gl.deleteShader(vs);
  gl.deleteShader(fs);
  if (!ok) {
    gl.deleteProgram(program);
    throw new Error("Program link: " + message);
  }
  return program;
}
const sceneProgram = makeProgram(`#version 300 es
layout(location=0) in vec3 aPosition;
uniform float uAngle;
out vec3 vColor;
void main() {
  float c = cos(uAngle), s = sin(uAngle);
  vec3 p = vec3(c*aPosition.x + s*aPosition.z,
                aPosition.y, -s*aPosition.x + c*aPosition.z);
  p.z -= 3.0;
  float nearZ = 0.1, farZ = 10.0;
  float f = 1.7320508;
  gl_Position = vec4(f*p.x/(16.0/9.0), f*p.y,
    ((farZ+nearZ)/(nearZ-farZ))*p.z
      + (2.0*farZ*nearZ)/(nearZ-farZ), -p.z);
  vColor = aPosition + vec3(0.5);
}`, `#version 300 es
precision highp float;
in vec3 vColor;
out vec4 outColor;
void main() { outColor = vec4(0.2 + 0.8*vColor, 1.0); }
`);
const composeProgram = makeProgram(`#version 300 es
out vec2 vUV;
void main() {
  vec2 p[3] = vec2[3](vec2(-1,-1), vec2(3,-1), vec2(-1,3));
  gl_Position = vec4(p[gl_VertexID], 0, 1);
  vUV = p[gl_VertexID]*0.5 + 0.5;
}`, `#version 300 es
precision highp float;
in vec2 vUV;
uniform sampler2D uScene;
out vec4 outColor;
void main() { outColor = texture(uScene, vUV); }
`);
const hudProgram = makeProgram(`#version 300 es
void main() {
  vec2 p[3] = vec2[3](vec2(0.45,0.5), vec2(0.95,0.5),
                     vec2(0.95,0.95));
  gl_Position = vec4(p[gl_VertexID], 0, 1);
}`, `#version 300 es
precision highp float;
out vec4 outColor;
void main() { outColor = vec4(1.0, 0.8, 0.1, 0.6); }
`);
const angleLocation = need(gl.getUniformLocation(sceneProgram, "uAngle"),
                           "uAngle");
const sceneLocation = need(gl.getUniformLocation(composeProgram, "uScene"),
                           "uScene");
const cubeVAO = need(gl.createVertexArray(), "cube VAO");
gl.bindVertexArray(cubeVAO);
const vertexBuffer = need(gl.createBuffer(), "vertex buffer");
gl.bindBuffer(gl.ARRAY_BUFFER, vertexBuffer);
gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([
  -0.5,-0.5,-0.5,  0.5,-0.5,-0.5,  0.5,0.5,-0.5, -0.5,0.5,-0.5,
  -0.5,-0.5, 0.5,  0.5,-0.5, 0.5,  0.5,0.5, 0.5, -0.5,0.5, 0.5
]), gl.STATIC_DRAW);
gl.enableVertexAttribArray(0);
gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
const indexBuffer = need(gl.createBuffer(), "index buffer");
gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, indexBuffer);
gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array([
  0,1,2, 0,2,3, 4,6,5, 4,7,6, 0,4,5, 0,5,1,
  3,2,6, 3,6,7, 1,5,6, 1,6,2, 0,3,7, 0,7,4
]), gl.STATIC_DRAW);
gl.bindVertexArray(null);
const emptyVAO = need(gl.createVertexArray(), "empty VAO");
const sceneSize = [320, 180];
const sceneColor = need(gl.createTexture(), "SceneColor");
gl.bindTexture(gl.TEXTURE_2D, sceneColor);
gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA8, ...sceneSize);
gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
const sceneDepth = need(gl.createRenderbuffer(), "SceneDepth");
gl.bindRenderbuffer(gl.RENDERBUFFER, sceneDepth);
gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT16, ...sceneSize);
const sceneFBO = need(gl.createFramebuffer(), "SceneFBO");
gl.bindFramebuffer(gl.FRAMEBUFFER, sceneFBO);
gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0,
                        gl.TEXTURE_2D, sceneColor, 0);
gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT,
                           gl.RENDERBUFFER, sceneDepth);
if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) {
  throw new Error("SceneFBO incomplete: dừng, không coi cảnh là đã vẽ.");
}
gl.bindFramebuffer(gl.FRAMEBUFFER, null);
gl.bindTexture(gl.TEXTURE_2D, null);
gl.disable(gl.CULL_FACE);
gl.disable(gl.SCISSOR_TEST);
gl.colorMask(true, true, true, true);
let frameNo = 0;
function render() {
  if (lost) return;
  const canvasSize = [gl.drawingBufferWidth, gl.drawingBufferHeight];
  const bug = bugBox.checked;
  const events = [];
  function record(label, target, viewport, program, count, indexed,
                  depthTest, blend, reads, writes) {
    // Nhật ký do ta tự ghi, KHÔNG phải bản đọc trạng thái GPU độc lập.
    events.push({label, target, viewport: [...viewport], program, count,
      indexed, depthTest, blend, reads: [...reads], writes: [...writes]});
  }
  const smallViewport = [0, 0, ...sceneSize];
  const fullViewport = [0, 0, ...canvasSize];
  gl.bindFramebuffer(gl.FRAMEBUFFER, sceneFBO);
  gl.viewport(...smallViewport);
  gl.enable(gl.DEPTH_TEST);
  gl.depthFunc(gl.LESS);
  gl.depthMask(true);
  gl.disable(gl.BLEND);
  gl.clearColor(0.03, 0.10, 0.18, 1);
  gl.clearDepth(1);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  gl.useProgram(sceneProgram);
  gl.uniform1f(angleLocation, 0.55);
  gl.bindVertexArray(cubeVAO);
  gl.drawElements(gl.TRIANGLES, 36, gl.UNSIGNED_SHORT, 0);
  record("Scene", "SceneFBO", smallViewport, "SceneProgram", 36,
         true, true, false, [], ["SceneColor", "SceneDepth"]);

  gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  // Lỗi có chủ đích: đổi framebuffer nhưng bỏ quên viewport mới.
  if (!bug) gl.viewport(...fullViewport);
  gl.disable(gl.DEPTH_TEST);
  gl.disable(gl.BLEND);
  gl.clearColor(0.12, 0.04, 0.05, 1);
  gl.clear(gl.COLOR_BUFFER_BIT);
  gl.useProgram(composeProgram);
  gl.bindVertexArray(emptyVAO);
  gl.activeTexture(gl.TEXTURE0);
  gl.bindTexture(gl.TEXTURE_2D, sceneColor);
  gl.uniform1i(sceneLocation, 0);
  gl.drawArrays(gl.TRIANGLES, 0, 3);
  record("Compose", "DefaultFramebuffer",
         bug ? smallViewport : fullViewport, "ComposeProgram", 3,
         false, false, false, ["SceneColor"], ["DefaultColor"]);

  gl.viewport(...fullViewport);
  gl.useProgram(hudProgram);
  gl.enable(gl.BLEND);
  gl.blendEquation(gl.FUNC_ADD);
  gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
  gl.drawArrays(gl.TRIANGLES, 0, 3);
  record("HUD", "DefaultFramebuffer", fullViewport, "HudProgram", 3,
         false, false, true, [], ["DefaultColor"]);
  gl.disable(gl.BLEND);
  gl.bindVertexArray(null);
  gl.bindTexture(gl.TEXTURE_2D, null);
  window.lessonTrace = {
    schema: "frame-lab-v1", frameNo: ++frameNo, bug,
    sceneSize: [...sceneSize], canvasSize, events
  };
  if (frameNo % 15 === 1) {
    note.textContent = "Khung ứng dụng " + frameNo + "; bug=" + bug +
      ". Trace: window.lessonTrace. Số khung này không phải mốc hiển thị vật lý.";
  }
  requestAnimationFrame(render);
}
requestAnimationFrame(render);
</script>
```

### 5.1. Những lựa chọn cố ý để việc quan sát dễ hơn

**Hình học thật nhưng cảnh nhỏ.** Scene có tám đỉnh và 36 chỉ số tạo 12 tam giác; vertex shader quay khối hộp rồi chiếu phối cảnh. Không có normal, ánh sáng vật lý, culling, texture vật liệu hay animation. Màu nội suy từ vị trí đỉnh đủ phân biệt các vùng. Depth buffer vẫn cần vì các mặt có thể che nhau.

**Hai độ phân giải khác nhau.** SceneColor có 320 × 180 texel, canvas có 640 × 360 pixel drawing buffer trong cấu hình ví dụ. Cả hai cùng tỷ lệ 16:9. CSS có thể thu nhỏ cách hiển thị canvas trên trang nhưng không đổi `canvas.width/height` trong mã. Không dùng kích thước CSS đo bằng mắt thay cho kích thước attachment trong capture.

**Không đọc ngược ảnh trong vòng lặp.** Mã không gọi `readPixels`, không lấy timestamp GPU, không đợi `finish`. Việc ghi `window.lessonTrace` là quan sát ở tầng ứng dụng, không có ảnh hay thời gian GPU đi kèm. Để xem pixel và trạng thái API, thực hiện capture ở mục tiếp theo.

**Không feedback texture đang làm đích ghi.** SceneColor chỉ được lấy mẫu sau khi đã chuyển khỏi SceneFBO. Không được chuyển bước Compose về SceneFBO rồi vừa lấy mẫu SceneColor vừa ghi chính attachment đó. Việc làm đúng trình tự không cần chèn `finish()` giữa hai bước của cùng context.

**Tên trong trace là tên do ta đặt.** Công cụ có thể hiển thị texture/program bằng mã nội bộ thay vì `SceneColor` hay `SceneProgram`. Hãy nhận diện bằng kích thước, định dạng, shader, attachment và thứ tự sử dụng. Không giả định chuỗi ghi trong JavaScript tự động trở thành marker của driver.

**Không tự phục hồi tài nguyên sau context loss.** Ví dụ dừng và yêu cầu tải lại trang. Đó là giới hạn có chủ ý để không trộn bài học về capture với vòng đời tài nguyên. Nếu context mất, ghi rõ phiên đó không tạo được bằng chứng cho ba pass bình thường.

### 5.2. Kiểm tra nhanh trước khi bật công cụ

1. Mở trang, xem lỗi compile/link/context trong console. Có lỗi thì giải quyết trước, chưa gọi đó là capture thành công.
2. Khi tắt ô lỗi, dự kiến khối hộp nằm giữa nền xanh đậm, HUD vàng ở phải trên.
3. Bật ô lỗi, dự kiến phần Scene bị thu vào vùng trái dưới; HUD vẫn ở phải trên.
4. Trong console, đọc `window.lessonTrace`. Phải thấy `schema`, `frameNo`, `bug`, hai kích thước và ba event theo thứ tự.
5. Có thể sao chép `JSON.stringify(window.lessonTrace, null, 2)` để lưu riêng vào ghi chép thực hành. Đó là trace tự ghi, không đổi phần mở rộng rồi gọi nó là file capture của công cụ.

### 5.3. Ngoại lệ không được báo thành thành công

- **Không tạo được WebGL 2:** trang ghi thông báo rồi ném lỗi trước khi tạo tài nguyên. Chưa có ba draw; chỉ có thể làm phần kiểm tra trace tổng hợp và ghi rõ giới hạn môi trường.
- **Framebuffer không hoàn chỉnh hoặc shader không biên dịch/liên kết được:** mã dừng tại bước kiểm tra tương ứng. Sửa điều kiện khởi tạo trong bản thực hành của mình trước; không thay một ảnh trống thành nhận định về viewport Compose.
- **Mất context trong khi chạy:** vòng render dừng, người học tải lại trang như thông báo. Không lấy trace cuối còn trên biến toàn cục làm bằng chứng rằng một khung mới sau context loss đã được dựng.

Ba nhánh này bảo vệ tính đúng của kết luận: một biên bản “chưa chạy được GPU vì bước X thất bại” có giá trị hơn một kết quả đạt được điền từ dữ liệu dự kiến.

## 6. Bắt đúng khung bằng Spector.js

Tên nút và cách chọn canvas có thể khác giữa các bản phát hành. Hướng dẫn extension chính thức mô tả thao tác kích hoạt theo dõi trang và bắt context/canvas. Chỉ cấp quyền cho môi trường thực hành của bạn; nếu extension cần tải lại trang, hãy làm trước khi tạo cặp capture so sánh. [Spector.js: hướng dẫn extension](https://github.com/BabylonJS/Spector.js/blob/master/documentation/extension.md)

### 6.1. Chuẩn bị một tờ dữ kiện tái hiện

Ghi lại trước khi bắt:

```text
Ca: frame-lab-v1 / viewport-compose
Nguồn: frame-lab.html do tôi tự tạo
Trình duyệt + phiên bản: điền từ phiên chạy
Hệ điều hành + GPU nếu biết: điền, không suy đoán
Công cụ capture + phiên bản: điền từ công cụ
Canvas được chọn: #view
Drawing buffer: đọc thực tế, dự kiến 640 x 360
SceneColor: dự kiến 320 x 180, RGBA8
Góc quay: 0.55 rad; cảnh không thay đổi theo thời gian
Ô lỗi: bật hoặc tắt
Khung ứng dụng gần lúc bắt: đọc trace, chỉ dùng để đối chiếu
Mã capture / tên file: điền sau khi công cụ tạo xong
```

Một `frameNo` tự ghi không bảo đảm trùng một-một với số khung mà công cụ đặt. Cảnh cố định giúp so sánh trạng thái dù bộ đếm đã tăng. Nếu cần bắt một khoảnh khắc gameplay ngắn, thêm cơ chế dừng mô phỏng/tái hiện xác định trong chính dự án thay vì đoán xem khung nào đang hiện.

### 6.2. Lượt A: bản lỗi

1. Mở trang của mình, bật lỗi viewport và giữ cửa sổ đủ ổn định.
2. Chọn đúng canvas/context của `#view` trong công cụ. Trang có nhiều canvas phải xác minh kích thước và nội dung, không mặc định phần tử đầu tiên là đúng.
3. Yêu cầu bắt một khung theo chức năng của bản công cụ đang dùng.
4. Chờ kết quả thực sự xuất hiện. Màn hình công cụ trống, chỉ có thông báo đang chờ hoặc chỉ có screenshot trang chưa đủ chứng minh có danh sách lệnh.
5. Xem số draw và chuỗi framebuffer. Nhận diện ba draw bằng shader/chỉ số/đích ghi, không dùng số event ví dụ ở nơi khác.
6. Ghi lại ảnh SceneColor sau Scene, trạng thái Compose và ảnh đầu ra sau HUD. Nếu công cụ/bản phát hành không cung cấp một loại view, ghi “không có ở lượt này” thay vì bịa kết quả.

### 6.3. Lượt B: bản sửa

1. Tắt ô lỗi, không đổi góc quay, độ phân giải hoặc shader.
2. Bắt một khung mới, ghi mã capture khác để không nhầm với bản A.
3. Tìm lại Compose bằng đặc trưng của nó. Event ID có thể thay đổi giữa hai capture.
4. Đối chiếu viewport đầy đủ và ảnh cuối. Số draw vẫn là ba; bản sửa không cần tăng số draw.
5. Nếu ảnh hết lỗi nhưng viewport trong capture chưa đổi, kiểm tra bạn có xem đúng capture/context không. Không kết luận từ một ảnh đúng duy nhất khi bằng chứng trạng thái mâu thuẫn.

### 6.4. Có bắt buộc nhúng thư viện capture vào mã không?

Không. Ví dụ HTML cố tình không tải Spector.js để cảnh không phụ thuộc mạng. Nếu sau này tích hợp thư viện vào bản debug, dùng API được dự án tài liệu hóa, chẳng hạn giao diện hiển thị và các thao tác capture trên canvas/context; xác minh chữ ký theo phiên bản bạn ghim. Không ghép cú pháp từ nhiều phiên bản. [Spector.js: API chính thức](https://github.com/BabylonJS/Spector.js/blob/master/documentation/apis.md)

Tích hợp tự động là một quyết định riêng: cần quản lý phiên bản, quyền truy cập dữ liệu và việc tắt công cụ trong bản sản phẩm. Chỉ để hoàn thành bài này, extension tương thích hoặc phương pháp chính thức tương đương đã đủ.

## 7. Đọc capture theo chuỗi phụ thuộc, không đọc như nhật ký văn bản

### 7.1. Bắt đầu ở đầu ra, rồi đi ngược

Câu hỏi đầu tiên không phải “có bao nhiêu lệnh?” mà là “attachment nào chứa hình cuối cần giải thích?”. Trong ca này, đó là màu của default framebuffer sau HUD.

- Chọn sự kiện HUD: có tam giác phủ lên kết quả Compose không?
- Lùi về Compose: trước và sau draw, vùng canvas nào thay đổi?
- Mở texture được sampler của Compose đọc: có đúng ảnh khối hộp không?
- Đi đến Scene tạo texture đó: hình học, shader, độ sâu và đích ghi có phù hợp không?

Nếu SceneColor đã đúng, không cần sửa ma trận Scene chỉ vì ảnh cuối nhỏ. Ngược lại, nếu SceneColor trống, sửa viewport Compose chưa giải thích được nguồn ảnh trống.

### 7.2. Phiếu quan sát cho mỗi draw

| Nhóm | Câu hỏi cụ thể |
|---|---|
| Nhận dạng | Đây là draw nào? Đang xem bản lỗi hay bản sửa? Có đúng context? |
| Đích ghi | Framebuffer nào đang bound? Attachment màu/depth nào, kích thước bao nhiêu? |
| Hình học | Vẽ indexed hay non-indexed? Bao nhiêu phần tử? Kiểu chỉ số và offset đúng không? |
| Chương trình | Vertex/fragment shader có đúng pass? Uniform có giá trị mong đợi? |
| Đầu vào | Texture unit, sampler, VAO và buffer đang trỏ đến tài nguyên nào? |
| Vùng ghi | Viewport và scissor có bó hẹp vùng không? Color mask có chặn kênh nào? |
| Phép thử | Depth test/write, depth function, stencil nếu có, culling có ngăn hình không? |
| Ghép màu | Blending bật không? Phương trình/hệ số có phù hợp dữ liệu màu không? |
| Kết quả | Sau event, attachment thay đổi ra sao? Đúng dữ kiện hay chỉ đúng giả thuyết? |

Không phải mọi công cụ đều cho xem mọi mục giống nhau. Nếu chỉ có tên lệnh mà thiếu tài nguyên, kết luận tương ứng phải hẹp lại. Khi debug native, việc chuyển giữa Event Browser, Pipeline State và Texture Viewer cũng phục vụ ba góc nhìn này: sự kiện, trạng thái, kết quả; không suy ra chúng luôn có giao diện hay tính năng giống công cụ WebGL.

### 7.3. Điểm quyết định của ca viewport

Giả sử lượt capture của người học xác nhận các quan sát sau. Bảng này là **mẫu lập luận cần kiểm chứng**, không phải báo cáo đo GPU sẵn có:

| Quan sát cần có | Ý nghĩa có thể suy ra | Chưa đủ để kết luận |
|---|---|---|
| Scene ghi vào texture 320 × 180, khối hộp đúng trong texture | Nguồn ảnh của Compose có nội dung hợp lý | Mọi pixel của Scene đã đúng với thiết kế sản phẩm |
| Compose ghi default framebuffer 640 × 360 | Đích đã đổi | Viewport cũng tự đổi |
| Viewport tại Compose vẫn 320 × 180 | Vùng ánh xạ hình học không phủ hết drawing buffer | GPU yếu hoặc camera sai |
| Sau Compose chỉ vùng trái dưới có Scene | Phù hợp hệ quả của viewport nhỏ | Mọi lỗi trong ứng dụng đều do viewport |
| Sau sửa, viewport 640 × 360 và ảnh Scene phủ khung | Thay đổi xử lý được ca tái hiện | Không còn lỗi resize ở mọi thiết bị |

`clear` không bị giới hạn bởi viewport theo cách hình học vẽ bị giới hạn; scissor và mask mới là những trạng thái cần kiểm tra khi vùng clear bất thường. Vì ví dụ tắt scissor, màu clear của default framebuffer có thể phủ toàn bộ canvas ngay cả khi viewport vẫn nhỏ. Đừng dùng vùng đã clear để suy ra viewport của draw sau đó.

## 8. Kiểm tra hợp đồng bằng JavaScript, nhưng không giả làm GPU capture

Trace ứng dụng hữu ích để phát hiện sai lệch sớm và để tập đọc bằng chứng. Nó có hai giới hạn căn bản:

1. Trace ghi theo biến và nhãn trong mã của ta, không tự phát hiện một thư viện khác đổi trạng thái GL ngoài chỗ được ghi.
2. Trace không chứa đầu ra shader, ảnh texture hay thời gian GPU. Một trace đúng có thể đi cùng một shader sai.

Đoạn sau chạy được bằng Node.js hoặc console trình duyệt. Nó kiểm tra **hợp đồng riêng của ca này**, không phải trình phân tích file Spector.js. Không truyền file capture thật vào hàm và mong rằng schema giống nhau.

```javascript
"use strict";
function auditFrame(t) {
  const errors = [];
  const positiveSize = a => Array.isArray(a) && a.length === 2 &&
    a.every(n => Number.isInteger(n) && n > 0);
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  if (!t || t.schema !== "frame-lab-v1") return ["schema không hỗ trợ"];
  if (!Number.isInteger(t.frameNo) || t.frameNo < 1) {
    errors.push("frameNo không hợp lệ");
  }
  if (!positiveSize(t.sceneSize) || !positiveSize(t.canvasSize)) {
    return [...errors, "kích thước không hợp lệ"];
  }
  if (!Array.isArray(t.events) || t.events.length !== 3) {
    return [...errors, "cần đúng ba draw theo hợp đồng"];
  }
  const rules = [
    {label: "Scene", target: "SceneFBO", size: t.sceneSize,
     program: "SceneProgram", count: 36, indexed: true,
     depthTest: true, blend: false, reads: [],
     writes: ["SceneColor", "SceneDepth"]},
    {label: "Compose", target: "DefaultFramebuffer", size: t.canvasSize,
     program: "ComposeProgram", count: 3, indexed: false,
     depthTest: false, blend: false, reads: ["SceneColor"],
     writes: ["DefaultColor"]},
    {label: "HUD", target: "DefaultFramebuffer", size: t.canvasSize,
     program: "HudProgram", count: 3, indexed: false,
     depthTest: false, blend: true, reads: [],
     writes: ["DefaultColor"]}
  ];
  for (let i = 0; i < rules.length; i++) {
    const r = rules[i], e = t.events[i];
    if (!e || typeof e !== "object") {
      errors.push(`draw ${i}: thiếu dữ liệu`);
      continue;
    }
    const tag = `draw ${i}/${r.label}`;
    for (const key of ["label", "target", "program", "count", "indexed",
                       "depthTest", "blend", "reads", "writes"]) {
      if (!same(e[key], r[key])) errors.push(`${tag}: sai ${key}`);
    }
    if (!same(e.viewport, [0, 0, ...r.size])) {
      errors.push(`${tag}: viewport không phủ đích theo hợp đồng`);
    }
    if (Array.isArray(e.reads) && Array.isArray(e.writes) &&
        e.reads.some(name => e.writes.includes(name))) {
      errors.push(`${tag}: đọc và ghi cùng tài nguyên`);
    }
  }
  return errors;
}
function sampleTrace(bug = false) {
  return {
    schema: "frame-lab-v1", frameNo: 1, bug,
    sceneSize: [320, 180], canvasSize: [640, 360],
    events: [
      {label: "Scene", target: "SceneFBO", viewport: [0,0,320,180],
       program: "SceneProgram", count: 36, indexed: true,
       depthTest: true, blend: false, reads: [],
       writes: ["SceneColor", "SceneDepth"]},
      {label: "Compose", target: "DefaultFramebuffer",
       viewport: bug ? [0,0,320,180] : [0,0,640,360],
       program: "ComposeProgram", count: 3, indexed: false,
       depthTest: false, blend: false,
       reads: ["SceneColor"], writes: ["DefaultColor"]},
      {label: "HUD", target: "DefaultFramebuffer", viewport: [0,0,640,360],
       program: "HudProgram", count: 3, indexed: false,
       depthTest: false, blend: true, reads: [], writes: ["DefaultColor"]}
    ]
  };
}
function assert(condition, message) {
  if (!condition) throw new Error(message);
}
const good = sampleTrace(false);
const bad = sampleTrace(true);
assert(auditFrame(good).length === 0, "bản đúng phải qua hợp đồng");
assert(auditFrame(bad).length === 1, "bản lỗi phải có một sai lệch");
assert(auditFrame(bad)[0].includes("Compose") &&
       auditFrame(bad)[0].includes("viewport"), "đúng vị trí sai");
const reordered = sampleTrace(false);
[reordered.events[0], reordered.events[1]] =
  [reordered.events[1], reordered.events[0]];
assert(auditFrame(reordered).length > 0, "phải phát hiện đổi thứ tự");
const feedback = sampleTrace(false);
feedback.events[1].writes = ["SceneColor"];
assert(auditFrame(feedback).some(s => s.includes("đọc và ghi")),
       "phải phát hiện feedback trong mô hình tên tài nguyên");
assert(auditFrame(null).length === 1, "không chấp nhận trace rỗng");
console.log("PASS: kiểm tra hợp đồng trace; chưa kiểm tra GPU hoặc pixel.");
```

### 8.1. Dùng với trace của trang

Trong console của trang, định nghĩa `auditFrame` rồi gọi `auditFrame(window.lessonTrace)`. Kết quả mong đợi:

- Tắt ô lỗi: mảng rỗng nếu trace đúng hợp đồng.
- Bật ô lỗi: một thông báo chỉ vào viewport của Compose.
- Không có `window.lessonTrace`: kiểm tra lỗi trước khi render; không thay bằng sample rồi tuyên bố trang đã chạy.

`sampleTrace` là dữ liệu tổng hợp để thử bộ kiểm tra. Kiểm thử mẫu tổng hợp cho thấy hàm kiểm tra phân biệt được các trường hợp đã viết; **không chứng minh trace ứng dụng phản ánh trung thực API**. Để nối hai lớp, so một số giá trị trace với capture thật: thứ tự draw, framebuffer, kích thước và viewport.

### 8.2. Điều bộ kiểm tra cố ý không biết

- Uniform `uAngle` có thực sự được driver nhận đúng không.
- Vertex shader có công thức chiếu phối cảnh phù hợp thiết kế không.
- Texture unit 0 có thực sự bound SceneColor tại thời điểm draw không.
- Scissor, color mask, depth function và blend factors có bị mã ngoài thay đổi không.
- Alpha và màu đầu ra có đúng trên các cấu hình màu của thiết bị không.
- GPU thực thi mất bao lâu và ảnh có được trình bày cho người dùng không.

Không mở rộng kết luận vượt dữ liệu đầu vào. Một bộ kiểm tra trace nhỏ đáng tin ở phạm vi hẹp tốt hơn một dòng “mọi thứ đều đúng” không có cơ sở.

## 9. Từ phát hiện đến bản sửa có thể bảo vệ bằng lập luận

### 9.1. Bản sửa tối thiểu

Trong mã ví dụ, bỏ nhánh lỗi và luôn đặt viewport khi bắt đầu Compose:

```javascript
// Trích đoạn thay cho nhánh if (!bug) trong hàm render của ví dụ HTML.
gl.bindFramebuffer(gl.FRAMEBUFFER, null);
gl.viewport(0, 0, gl.drawingBufferWidth, gl.drawingBufferHeight);
```

Bản sửa này là mã phụ thuộc biến `gl` trong ví dụ, không phải chương trình chạy độc lập. Cần giữ lại các thiết lập depth/blend/clear/useProgram và draw theo sau. Không xóa cả pass chỉ để ảnh có vẻ đúng.

### 9.2. Vì sao không “sửa” bằng các cách khác?

| Cách thử | Vì sao không giải quyết đúng nguyên nhân |
|---|---|
| Nhân tọa độ khối hộp lên hai lần | Can thiệp Scene dù SceneColor có thể đã đúng; có thể bị clip |
| Tăng canvas CSS lên gấp đôi | Đổi cách hiển thị, không bảo đảm đổi viewport GL |
| Gọi `clear` thêm lần nữa | Không đặt lại viewport cho draw |
| Gọi `finish` giữa hai pass | Thêm chờ nhưng không sửa trạng thái viewport |
| Chuyển SceneFBO sang 640 × 360 để bằng canvas | Có thể che lỗi trong ca này, vẫn hỏng khi hai đích khác cỡ |
| Tắt HUD vì nó ở chỗ khác Scene | Xóa bằng chứng phân biệt pass và làm mất chức năng |
| Chỉ sửa chuỗi `viewport` trong trace | Làm báo cáo đẹp hơn nhưng không thay lệnh GL |

### 9.3. Tiêu chí chấp nhận sau sửa

- Khung tắt lỗi có đủ Scene → Compose → HUD, không tăng/giảm draw ngoài chủ ý.
- SceneColor vẫn là 320 × 180; không đổi chất lượng Scene để né kiểm tra.
- Capture mới cho thấy viewport Compose phủ drawing buffer thực tế.
- HUD vẫn ở vị trí mong đợi; thứ tự phủ và độ trong suốt không bị phá.
- Trace và capture đồng ý ở các trường đã đối chiếu.
- Kiểm tra lại khi thay đổi kích thước drawing buffer có kiểm soát; nếu đổi tỷ lệ khung hình, phải đồng thời quyết định chính sách aspect/projection, không gọi phần kéo giãn đó là cùng một lỗi.

Đối với sản phẩm, một hàm bắt đầu pass có thể thiết lập tường minh các trạng thái cần thiết. Tuy nhiên, danh sách cần đặt tùy renderer; không có lời hứa rằng năm lời gọi trong ví dụ đủ bao phủ mọi material hoặc pipeline của một engine.

## 10. Đừng biến frame capture thành số liệu hiệu năng giả

### 10.1. Ba draw không có nghĩa ba đơn vị chi phí bằng nhau

Scene có 12 tam giác, Compose có một tam giác phủ toàn màn hình, HUD có một tam giác nhỏ. Đếm tam giác hay draw không trực tiếp cho biết thời gian. Compose ít đỉnh nhưng có thể xử lý nhiều fragment; số lần đọc texture, độ phân giải và tải băng thông còn ảnh hưởng. Trong một dự án khác, trạng thái driver, bộ nhớ và shader có thể đổi bức tranh hoàn toàn.

Bài không cung cấp mili giây đo được. Mọi số như 320 × 180, 640 × 360, 36 chỉ số và ba draw đều là dữ kiện thiết kế/mã, không phải benchmark phần cứng.

### 10.2. Quy trình đo riêng khi có câu hỏi hiệu năng

1. Viết câu hỏi: “Compose ở độ phân giải này có phải phần đáng tối ưu không?” thay vì “GPU có nhanh không?”.
2. Xác nhận ảnh đúng trước; tăng FPS nhờ mất một pass không phải tối ưu hợp lệ.
3. Đo phiên bình thường với công cụ phù hợp, lặp nhiều mẫu dưới điều kiện ghi rõ.
4. Dùng capture để giải thích shader, tài nguyên và vùng phủ, rồi đối chiếu số liệu đo riêng.
5. Báo cáo trung vị/phân bố nếu đã có đủ dữ liệu, không chọn một khung đẹp nhất.
6. Sau thay đổi, giữ cảnh và cấu hình tương đương; kiểm tra lại chất lượng hình.

Các truy vấn trạng thái hoặc thao tác đồng bộ có thể làm ảnh hưởng đường chạy. Hướng dẫn WebGL khuyến nghị tránh những điểm chờ không cần thiết trong đường nóng. Vì vậy, instrumentation phục vụ debug phải được phân biệt với cấu hình đo/phát hành. [MDN: WebGL best practices](https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API/WebGL_best_practices)

### 10.3. Mẫu phát biểu đúng mức

- Đúng: “Trong capture A của context #view, Compose dùng viewport 320 × 180 trong khi đích màu là 640 × 360.”
- Đúng: “Sau thay đổi duy nhất là đặt lại viewport, capture B và ảnh quan sát được không còn biểu hiện thu vào góc trong ca này.”
- Quá mức: “GPU render sai viewport.” Nếu ứng dụng đã gửi viewport nhỏ, lỗi trước hết nằm ở trạng thái ứng dụng.
- Quá mức: “Cảnh này chắc chắn chạy 60 FPS trên điện thoại.” Chưa có phép đo thiết bị đó.
- Quá mức: “Kết thúc `render()` là người chơi đã nhìn thấy khung.” Chưa đo đường trình bày/hiển thị.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa và kiểm chứng cụ thể |
|---|---|---|
| Không thấy shader của bài, draw count khác hoặc ảnh không có khối hộp nhưng vẫn sửa theo capture | Bắt nhầm canvas, trang hoặc trạng thái ô lỗi; mọi suy luận sau đó nói về một ca khác | Đối chiếu URL, canvas/context, kích thước, ô lỗi và mã capture trước; chỉ đọc tiếp khi dữ kiện khớp ca tái hiện |
| Dùng event 120 của lượt A để chỉ một draw ở lượt B | Event ID chỉ có nghĩa trong capture chứa nó, không phải nhãn nguồn ổn định; dễ so nhầm pass | Tìm draw bằng shader, hình học, tài nguyên, pass và vị trí trong chuỗi; ghi cả mã capture lẫn event ID |
| Gọi texture ở cuối khung là ảnh ngay sau draw đang điều tra | Attachment có thể bị ghi lại bởi draw sau; đánh đồng hai mốc làm sai thứ tự nguyên nhân | Gắn quan sát với sự kiện cụ thể: SceneColor sau Scene, default framebuffer sau Compose/HUD; không gộp thành một “ảnh GPU” |
| Viết lại shader ngay khi không thấy hình | Shader đúng vẫn có thể bị scissor rỗng, depth test, color mask hoặc framebuffer khác chặn đầu ra; sửa công thức không xử lý trạng thái đó | Dùng phiếu quan sát ở mục 7: kiểm đích ghi, viewport/scissor, mask và depth trước, rồi mới sửa công thức màu/ma trận nếu có bằng chứng |
| Màu HUD sai sau khi sao chép hệ số blend sang pipeline khác | Ví dụ xuất straight alpha với SRC_ALPHA/ONE_MINUS_SRC_ALPHA và yêu cầu canvas alpha:false; pipeline premultiplied có giả định khác | Xác nhận nguồn màu, phép ghép và cấu hình context trước khi chọn hệ số; khi so màu, ghi attachment và chế độ hiển thị kênh đang xem |
| API không báo lỗi nên tuyên bố viewport đã đúng | Viewport nhỏ là trạng thái hợp lệ; getError không biết ý định phủ đầy đích, nên không phát hiện lỗi hợp đồng này | Đối chiếu viewport tại Compose với kích thước drawing buffer và xem ảnh trung gian; không thay kiểm tra ý định bằng kết quả API |
| Chỉ giữ screenshot, bỏ phiên bản và cấu hình, hoặc chia sẻ capture ngay | Screenshot cho thấy biểu hiện nhưng không đủ tái hiện; capture có thể chứa texture và dữ liệu riêng tư | Giữ mã nguồn/phiên bản, cấu hình khung, mã capture và quan sát chính; chỉ chia sẻ bằng chứng cần thiết sau khi kiểm tra nội dung và người nhận |
| Vừa sửa viewport, đổi shader/độ phân giải và bỏ blending rồi nhận là tìm được nguyên nhân | Nhiều biến đổi đồng thời làm mất khả năng quy kết; ảnh đúng có thể chỉ do lỗi bị che | Giữ điều kiện khác cố định trong cặp A/B đầu tiên, chỉ đặt lại viewport; xác nhận SceneColor, HUD và số draw vẫn đúng rồi mới đánh giá cải tiến rộng hơn |

## 12. Bài thực hành

Tách phần đề khỏi phần tự đối chiếu. Với các bài có GPU, chỉ điền “đạt” khi bạn thực sự chạy và thu được bằng chứng tương ứng. Nếu môi trường không hỗ trợ, có thể giải phần lập luận và ghi “chưa thực hiện capture”.

### Bài 1 — Chọn bằng chứng đúng

Một bạn chạy `auditFrame(sampleTrace(false))`, nhận `[]`, rồi viết: “GPU đã vẽ khối hộp đúng và màn hình hiển thị trong 4 ms.” Hãy chỉ ra ba điều bộ kiểm tra chưa chứng minh. Viết lại kết luận trong tối đa hai câu.

### Bài 2 — Tìm điểm sai đầu tiên

Dữ liệu quan sát giả định:

| Mốc | Đích màu | Kích thước | Viewport | Nội dung |
|---|---|---|---|---|
| Sau Scene | SceneColor | 320 × 180 | 320 × 180 | Khối hộp đúng trong nền xanh |
| Sau Compose | DefaultColor | 640 × 360 | 320 × 180 | Ảnh Scene ở trái dưới |
| Sau HUD | DefaultColor | 640 × 360 | 640 × 360 | HUD ở phải trên, Scene vẫn nhỏ |

Nêu pass đầu tiên có bằng chứng lệch hợp đồng, một nguyên nhân phù hợp và một phép thử phân biệt nguyên nhân đó với ma trận Scene sai. Tại sao không sửa HUD?

### Bài 3 — Mở rộng kiểm thử trace

Từ `sampleTrace(false)`, tạo ba ca độc lập, không cộng dồn sửa đổi:

1. Bỏ event HUD.
2. Đổi `depthTest` của Scene thành `false`.
3. Đổi `reads` của Compose thành `['OtherTexture']`.

Với mỗi ca, dự đoán thông báo hoặc loại sai lệch rồi chạy kiểm tra. Sau đó giải thích vì sao việc đổi dữ liệu trace **không thực sự tắt depth test của GPU**.

### Bài 4 — Cặp capture A/B của chính bạn

Chạy HTML, bắt bản bật lỗi và bản tắt lỗi. Với mỗi bản, điền:

- Trình duyệt/công cụ/phiên bản và canvas được chọn.
- Mã capture, `frameNo` gần lúc bắt nếu có.
- Draw Scene: chỉ số, framebuffer, kích thước SceneColor.
- Draw Compose: texture đọc, framebuffer ghi và viewport.
- Draw HUD: thứ tự, trạng thái depth/blend quan sát được.
- Một ảnh trung gian hoặc mô tả quan sát gắn với sự kiện cụ thể.

Kết luận phải chứa ít nhất một quan sát đối chiếu giữa trace tự ghi và capture. Nếu không bắt được, ghi rõ bước thất bại, thông báo và phần nào vẫn làm được; không thay bằng số liệu mẫu.

### Bài 5 — Đường biên và resize

Trong bản thực hành riêng, đổi canvas drawing buffer thành 800 × 450 nhưng giữ SceneColor 320 × 180 và góc quay cũ. Không đổi tỷ lệ 16:9. Dự đoán viewport Compose đúng, số draw, biểu hiện bản lỗi và bản sửa. Tiếp theo, nếu đổi canvas thành 800 × 600, vì sao bài toán tỷ lệ khung hình phải được xét riêng với việc đặt viewport?

### Bài 6 — Capture không đồng nghĩa hiển thị

Một capture có đủ ba draw và ảnh cuối đúng. Người thử nghiệm vẫn nói đôi lúc thao tác điều khiển phản hồi muộn. Nêu hai lớp thông tin khác cần thu thập trước khi đổ lỗi cho draw cuối. Không yêu cầu chèn `finish()` vào bản sản phẩm để giải quyết cảm giác trễ.

## 13. Đáp án gợi ý cho bài thực hành

<details>
<summary>Bài 1 — Giới hạn bằng chứng</summary>

Bộ kiểm tra mới xác minh một trace tổng hợp theo schema tự đặt. Nó chưa chạy shader hay đọc ảnh GPU, chưa kiểm trình bày ra màn hình và chưa đo 4 ms ở bất cứ tầng nào. Có thể viết: “Dữ liệu mẫu vượt qua hợp đồng ba draw và trạng thái mà hàm kiểm tra biết. Cần chạy cảnh và đối chiếu capture/ảnh; chưa có số liệu thời gian hay độ trễ hiển thị.”

</details>

<details>
<summary>Bài 2 — Điểm sai đầu tiên</summary>

Compose là pass đầu tiên được bảng chứng minh lệch hợp đồng: đích 640 × 360 nhưng viewport 320 × 180. Nguyên nhân phù hợp là đổi framebuffer nhưng chưa đặt lại viewport. Giữ Scene không đổi, đặt viewport Compose thành 640 × 360 rồi bắt lại; nếu SceneColor vốn đúng và ảnh cuối phủ đúng sau thay đổi, bằng chứng ủng hộ lỗi viewport chứ không phải ma trận. HUD đã đặt viewport riêng đúng; sửa nó không thay đổi vùng mà draw Compose trước đó đã ghi.

</details>

<details>
<summary>Bài 3 — Ba ca độc lập</summary>

Bỏ HUD vi phạm số lượng ba draw; hàm trả thông báo về số draw trước khi kiểm chi tiết. Tắt depth trong trace Scene tạo sai `depthTest`. Đổi texture đọc tạo sai `reads` ở Compose. Dữ liệu trace chỉ là đối tượng JavaScript; muốn thay trạng thái GL phải có lời gọi API tương ứng. Cũng không được chỉnh trace để che một lời gọi API sai.

</details>

<details>
<summary>Bài 4 — Không có đáp án capture làm sẵn</summary>

Không có mã capture, event ID hay ảnh GPU chung cho mọi máy. Một bài đạt cần có bằng chứng lấy từ chính phiên của người học, đúng canvas và hai cấu hình. Kỳ vọng là SceneColor không đổi, viewport Compose khác giữa A/B, HUD giữ nguyên và ba draw chính vẫn còn. Nếu công cụ báo không hỗ trợ hoặc không thu được lệnh, kết quả hợp lệ là báo giới hạn đó, không nhận là đã capture.

</details>

<details>
<summary>Bài 5 — Kích thước và tỷ lệ</summary>

Với drawing buffer 800 × 450, Compose đúng dùng `[0,0,800,450]`, HUD cũng vậy và số draw vẫn là ba. Bản lỗi tiếp tục dùng `[0,0,320,180]` ở Compose: vùng Scene chỉ chiếm 40% chiều rộng và 40% chiều cao, tức 16% diện tích đích. Bản sửa phủ toàn đích theo hợp đồng. Khi đích 800 × 600 có tỷ lệ 4:3, kéo texture 16:9 phủ đích sẽ làm thay đổi hình dạng quan sát; cần quyết định kéo giãn, letterbox/crop hay dựng Scene với projection khác. Viewport hợp lệ về kích thước chưa bảo đảm đúng chính sách trình bày.

</details>

<details>
<summary>Bài 6 — Độ trễ ngoài một capture</summary>

Cần xem luồng xử lý input/cập nhật và CPU scheduling để biết dữ liệu điều khiển vào khung nào; đồng thời cần quan sát nhịp trình bày/độ trễ đầu-cuối bằng phương pháp phù hợp nếu câu hỏi là khi nào người dùng thấy ảnh. Một ảnh cuối đúng không đo được thời gian chờ trước khi gửi lệnh hoặc sau khi dựng hình. Có thể thu thập thêm mẫu hiệu năng GPU nếu nghi công việc GPU, nhưng không chọn draw cuối làm thủ phạm chỉ vì nó đứng cuối danh sách.

</details>

## 14. Câu hỏi tự kiểm tra

1. Một lời gọi draw đã trả về trên CPU chứng minh được điều gì, và chưa chứng minh được hai tầng nào phía sau?
2. Vì sao SceneColor đúng nhưng ảnh Scene trong canvas nhỏ lại là lý do kiểm Compose trước khi sửa camera?
3. Đổi framebuffer sang đích lớn hơn có tự đặt viewport tương ứng không? Sự khác nhau giữa kích thước drawing buffer và CSS có ý nghĩa gì khi đọc capture?
4. Vì sao nền clear phủ hết canvas vẫn không chứng minh draw Compose dùng viewport đầy đủ trong ca này?
5. Capture có đúng shader và ba draw nhưng trace ứng dụng không khớp viewport. Trước khi kết luận công cụ sai, cần kiểm tra những mối liên hệ nào?
6. Vì sao chèn finish vào giữa hai pass không phải cách sửa viewport và cũng không đo trực tiếp lúc người dùng thấy ảnh?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Nó cho biết lời gọi API đã trả quyền điều khiển cho CPU; không tự chứng minh GPU đã hoàn tất hay ảnh đã được trình bày trên màn hình. Muốn kết luận hai tầng đó cần bằng chứng đúng tầng, không chỉ điểm kết thúc hàm JavaScript.
2. SceneColor đúng cho thấy nguồn ảnh của Compose hợp lý trong quan sát đã có. Compose là nơi đổi đích và ánh xạ ảnh ra canvas, nên kiểm viewport/tài nguyên ở đây giúp tìm ranh giới sai đầu tiên thay vì làm hỏng camera vốn đang tạo ảnh đúng.
3. Không. Phải đặt viewport cho đích theo hợp đồng; drawing buffer là kích thước pixel để dựng hình còn CSS điều khiển cách canvas được hiển thị trên trang. Nhìn canvas thu nhỏ bằng CSS không đủ xác định viewport hoặc kích thước attachment.
4. Trong ví dụ đã tắt scissor, clear không bị giới hạn như phép ánh xạ hình học qua viewport. Vì vậy vùng nền có thể đầy đủ trong khi draw Compose tiếp theo chỉ phủ vùng trái dưới; phải đọc trạng thái tại chính draw đó.
5. Kiểm đúng trang/context, mã capture, cấu hình bật lỗi, khung hoặc trạng thái cảnh tương đương, rồi xác định lại draw bằng shader/tài nguyên/thứ tự. Trace do ta tự ghi có thể thiếu lời gọi đổi trạng thái hoặc ghi từ biến ý định; đối chiếu với mã và capture trước, không mặc định một bên đúng tuyệt đối.
6. finish chỉ ép chờ công việc trước đó hoàn thành ở tầng đồ họa; nó không đặt lại viewport và không chứng minh compositor/màn hình đã trình bày ảnh. Nó còn thay đổi đường chạy nên có thể làm nhiễu phép đo; bản sửa ở đây là đặt đúng trạng thái đầu pass Compose.

</details>

## 15. Mẫu biên bản kết luận ngắn

Dùng cấu trúc sau sau khi bạn đã có dữ liệu, không điền sẵn các giá trị dự kiến thành quan sát thực tế:

```text
Vấn đề: [biểu hiện và điều kiện tái hiện]
Phạm vi: [mã của tôi / build / trang / canvas / công cụ / phiên bản]
Bằng chứng A: [mã capture + sự kiện + attachment/trạng thái cụ thể]
Điểm lệch hợp đồng đầu tiên: [pass và trường dữ liệu]
Giả thuyết: [một nguyên nhân có thể kiểm tra]
Thay đổi duy nhất: [sửa chính xác điều gì]
Bằng chứng B: [capture mới và quan sát sau sửa]
Kiểm tra hồi quy: [những chức năng vẫn đúng]
Chưa kiểm chứng: [thiết bị khác / GPU time / compositor / màn hình vật lý...]
Kết luận: [chỉ trong phạm vi bằng chứng trên]
```

Ví dụ về độ cụ thể của một kết luận điều kiện: “Nếu A cho thấy Compose dùng viewport của SceneFBO và B xác nhận đặt lại viewport làm hết biểu hiện, ta có thể kết luận ca này được xử lý bằng sửa trạng thái đầu pass Compose.” Chỉ bỏ chữ “nếu” khi đã có quan sát thật.

## 16. Checklist nghiệm thu

- [ ] Tôi chỉ quan sát mã và tài nguyên mà mình có quyền kiểm tra.
- [ ] Tôi phân biệt số khung ứng dụng, event ID của capture và lần hiển thị vật lý.
- [ ] Tôi biết texture nào là ảnh Scene và framebuffer nào là đầu ra canvas.
- [ ] Tôi xác nhận thứ tự Scene → Compose → HUD bằng đặc trưng thực tế, không đoán event ID.
- [ ] Tôi đọc viewport tại draw Compose, không chỉ đọc sau draw HUD.
- [ ] Tôi kiểm tra trạng thái ảnh hưởng vùng ghi, depth và blending khi cần.
- [ ] Tôi tìm điểm sai đầu tiên trong chuỗi phụ thuộc, không sửa pass đúng để che pass sai.
- [ ] Tôi không gọi trace tự ghi hoặc sample tổng hợp là capture GPU.
- [ ] Tôi tách số liệu đo hiệu năng khỏi lượt bắt khung có instrumentation.
- [ ] Tôi ghi được điều đã kiểm chứng và điều chưa thực hiện.
- [ ] Tôi không chia sẻ file capture khi chưa xem xét tài nguyên và quyền của người nhận.

## 17. Tổng kết và giới hạn kiểm chứng

Đoạn kiểm tra trace là mã thuần JavaScript có thể chạy không cần GPU; dữ liệu `sampleTrace` là dữ liệu tổng hợp. Việc kiểm tra cú pháp JavaScript và các ca trace không tương đương biên dịch GLSL, chạy WebGL, render Mermaid, mở UI Spector.js/RenderDoc, tạo capture thật hoặc đo thời gian hiển thị. Người thực hành cần thực hiện các bước GPU trên môi trường của mình và ghi lại kết quả. Bài không đưa ra số mili giây đo GPU, hình chụp capture hay xác nhận hỗ trợ của một thiết bị cụ thể.

**Ý chính cần giữ:** frame capture có giá trị khi nối được ảnh với đúng draw, trạng thái và tài nguyên. Muốn sửa nhanh và đúng, hãy tìm ranh giới đầu tiên lệch hợp đồng, kiểm tra một thay đổi nhỏ, rồi kết luận trong giới hạn bằng chứng mình thực sự có.

## 18. Tài liệu tham khảo

- [Khronos: WebGL 1.0, The Drawing Buffer](https://registry.khronos.org/webgl/specs/latest/1.0/#THE_DRAWING_BUFFER): tra ranh giới drawing buffer/compositor và ý nghĩa preserveDrawingBuffer; không đồng nhất canvas rendering với màn hình vật lý. Trang latest là bản thảo đang được cập nhật, không phải một mốc đặc tả bất biến.
- [Khronos: WebGL 2.0 Specification](https://registry.khronos.org/webgl/specs/latest/2.0/): tra ngữ nghĩa API WebGL 2 và quan hệ kế thừa WebGL 1 của ví dụ; ghi phiên bản tham chiếu khi tái hiện vì trang latest có thể thay đổi.
- [Spector.js: kho chính thức](https://github.com/BabylonJS/Spector.js): tra phạm vi công cụ WebGL, cách dùng theo phiên bản và khả năng quan sát lệnh/tài nguyên.
- [Spector.js: hướng dẫn extension](https://github.com/BabylonJS/Spector.js/blob/master/documentation/extension.md): tra cách kích hoạt công cụ, chọn canvas/context và bắt khung; không suy đoán giao diện từ một bản phát hành khác.
- [Spector.js: tài liệu API](https://github.com/BabylonJS/Spector.js/blob/master/documentation/apis.md): tra API capture khi chủ động tích hợp vào bản debug, thay vì ghép cú pháp từ nhiều phiên bản.
- [RenderDoc: Quick Start trong kho chính thức](https://github.com/baldurk/renderdoc/blob/v1.x/docs/getting_started/quick_start.rst): tra quy trình cho ứng dụng native được hỗ trợ, Event Browser, Pipeline State và Texture Viewer; không coi đây là cam kết mọi trình duyệt dùng cùng cách.
- [MDN: WebGLRenderingContext.viewport()](https://developer.mozilla.org/en-US/docs/Web/API/WebGLRenderingContext/viewport): tra ánh xạ viewport, kích thước và trách nhiệm cập nhật khi canvas resize.
- [MDN: WebGLRenderingContext.finish()](https://developer.mozilla.org/en-US/docs/Web/API/WebGLRenderingContext/finish): tra tính chất chặn của finish và phân biệt hoàn thành lệnh với hiển thị vật lý.
- [MDN: WebGL best practices](https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API/WebGL_best_practices): tra các điểm chờ, truy vấn trạng thái và đọc ngược có thể ảnh hưởng debug hoặc đo hiệu năng.
