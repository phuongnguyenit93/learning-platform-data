# Ánh sáng trực tiếp, môi trường và bóng đổ

> **Trọng tâm bài học:** Tách đóng góp của từng nguồn trực tiếp, ánh sáng môi trường và bóng đổ để giải thích được vì sao một bề mặt sáng hoặc tối. **Nguyên tắc cốt lõi:** Tính phản xạ trong không gian tuyến tính và áp dụng khả kiến riêng cho từng nguồn; chỉ thay một biến mỗi lượt khi kiểm chứng, trước khi đánh giá ảnh cuối hoặc tăng ngân sách kết xuất.

## Mục tiêu học tập

- Phân biệt ánh sáng trực tiếp, ánh sáng môi trường, ánh sáng gián tiếp và vật liệu tự phát sáng.
- Chọn directional, point hoặc spot light cho một nhu cầu cụ thể, thay vì thêm đèn tùy ý.
- Tính đóng góp khuếch tán với normal, hướng tới đèn, khoảng cách và hệ số nhìn thấy nguồn sáng.
- Giải thích vì sao có đèn mà chưa có bóng, có bóng mà vùng tối vẫn nhìn thấy được.
- Mô tả shadow map, nhận diện răng cưa, shadow acne, bóng tách chân và bóng bị cắt.
- Thiết lập một thí nghiệm ánh sáng có biến kiểm soát, kết quả dự đoán và giới hạn hiệu năng.

## 1. Bài toán: cùng một mô hình, vì sao trông khác nhau?

Một khối hộp có thể đã có mesh đúng, normal đúng và material màu cam, nhưng khi đưa vào nguyên mẫu trò chơi lại gặp ba hiện tượng: không đọc được các mặt, có cảm giác lơ lửng trên sàn, hoặc sáng phẳng như một biểu tượng 2D. Sửa màu texture không nhất thiết giải quyết được chúng. Ta cần tách **nguồn sáng**, **phản ứng của bề mặt**, **đường truyền ánh sáng bị che**, và **cách ảnh được hiển thị**.

Trong phạm vi GAME_DEVELOPMENT_FUNDAMENTALS, ánh sáng không chỉ nhằm tạo ảnh đẹp. Nó giúp người chơi đọc hình khối, nhận biết bậc cao thấp, tìm khu vực tương tác và hiểu trạng thái của không gian. Một nguyên mẫu tốt cần vừa dễ đọc, vừa chạy ổn trên nền tảng dự kiến, không buộc người chơi phải tăng độ sáng màn hình để đoán luật chơi.

Bài này dùng cảnh đồ chơi gồm sàn, hộp và vài mẫu bề mặt. Không cần biết một engine cụ thể. Ví dụ JavaScript chạy bằng Node.js tính các thành phần ánh sáng và kiểm tra che khuất bằng hình học; nó **không dựng ảnh GPU**, không phải trình kết xuất PBR hoàn chỉnh và không thay thế việc quan sát cảnh trong engine.

### Kiến thức cần có

Bạn nên biết vector 3D, tích vô hướng, chuẩn hóa vector, hệ tọa độ world và ý nghĩa của normal bề mặt. Chỉ cần hiểu material cung cấp thông tin phản xạ; chưa cần tự viết shader. Nếu hai vector nằm ở hai không gian khác nhau, hãy đưa chúng về cùng một không gian trước khi tính tích vô hướng.

## 2. Bốn câu hỏi khác nhau tại một điểm bề mặt

Xét một điểm `P` trên mặt sàn, normal đơn vị `N`, camera quan sát theo một hướng nào đó. Trước khi tính màu pixel, hãy hỏi:

1. **Camera có nhìn thấy P không?** Đây là vấn đề xác định bề mặt nhìn thấy từ camera.
2. **Nguồn nào chiếu sáng P?** Bao gồm đèn có tham số, môi trường, ánh sáng đã được bake hoặc giải pháp gián tiếp khác.
3. **Đường từ P tới nguồn sáng có bị vật khác chặn không?** Đây là một phần của bài toán bóng đổ, độc lập với câu hỏi thứ nhất.
4. **P phản xạ ánh sáng về camera như thế nào?** Phụ thuộc material, normal và mô hình phản xạ.

Một vật nằm ngoài khung hình camera vẫn có thể che đèn và tạo bóng vào khung hình. Ngược lại, một vật ở trong khung hình không nhất thiết nhận được ánh sáng của mọi đèn. Vì vậy không được dùng tập vật camera đang nhìn thấy làm tập caster duy nhất một cách mù quáng.

```mermaid
flowchart LR
    A["Nguồn sáng trực tiếp"] --> B["Hướng, khoảng cách, cường độ"]
    C["Hình học che khuất"] --> D["Hệ số nhìn thấy nguồn sáng"]
    B --> E["Đáp ứng material tại P"]
    D --> E
    F["Môi trường hoặc dữ liệu gián tiếp"] --> E
    E --> G["Tổng màu tuyến tính HDR"]
    G --> H["Exposure và tone mapping"]
    H --> I["Mã hóa màu đầu ra"]
```

### 2.1 Tối do hướng bề mặt không giống tối do bị che

- Một mặt quay lưng với đèn có đóng góp khuếch tán trực tiếp bằng không, ngay cả khi không có vật nào ở giữa. Đây là thay đổi độ sáng theo hướng bề mặt, thường gọi là shading.
- Một mặt hướng về đèn nhưng bị hộp khác chắn cũng mất đóng góp trực tiếp từ đèn đó. Đây là cast shadow.
- Cùng một vật có thể tự che một phần của chính nó. Đó là self-shadowing, không phải lúc nào cũng là lỗi.

Không thể sửa normal bị đảo bằng cách tăng độ phân giải shadow map. Cũng không thể làm hộp tạo bóng lên sàn chỉ bằng việc gán normal đẹp hơn cho hộp.

### 2.2 Bóng không phải một lớp sơn đen

Trong mô hình đơn giản, bóng của đèn A làm giảm **đóng góp từ A** ở nơi A bị che. Nếu đèn B vẫn chiếu tới điểm đó, phần sáng từ B còn nguyên. Ánh sáng gián tiếp cũng có thể tới qua nhiều đường khác.

Cách làm sai thường gặp là tính xong toàn bộ màu rồi nhân với một mặt nạ bóng duy nhất. Nó khiến một chiếc hộp che đèn mặt trời lại làm tắt luôn đèn bàn hoặc màu tự phát sáng. Các kỹ thuật nghệ thuật có thể cố ý làm tối ảnh, nhưng phải gọi đúng đó là lựa chọn biểu đạt, không phải quy tắc truyền sáng tổng quát.

## 3. Ánh sáng trực tiếp: nguồn, hướng và suy giảm

Ánh sáng trực tiếp đi từ nguồn tới bề mặt mà không phản xạ qua một bề mặt khác trước đó. Một nguồn môi trường ở vô cực cũng có thể cung cấp ánh sáng trực tiếp theo nghĩa truyền sáng. Trong công việc engine, người ta thường tách nhóm “direct lights” có tham số ra khỏi “environment lighting” để dễ điều khiển và phân bổ chi phí; đây là cách tổ chức hệ thống, không phải ranh giới vật lý tuyệt đối.

### 3.1 Ba loại nguồn nhỏ thông dụng

| Loại | Mô hình hình học | Hướng tại P | Khoảng cách | Phù hợp trong nguyên mẫu |
|---|---|---|---|---|
| Directional | Nguồn rất xa, tia gần song song trong vùng đang xét | Gần như giống nhau toàn cảnh | Thường không suy giảm theo vị trí trong cảnh | Nắng hoặc nguồn chính phủ một sân chơi |
| Point | Nguồn điểm tỏa nhiều hướng | Từ P tới vị trí đèn | Có suy giảm | Đèn nhỏ cục bộ, đèn trang trí tương tác |
| Spot | Nguồn điểm giới hạn trong một nón | Từ P tới đèn, thêm hệ số góc nón | Có suy giảm | Đèn trần chiếu một khu vực, đèn sân khấu đồ chơi |

Directional không có nghĩa là “một point light đặt rất xa nhưng cứ giữ nguyên intensity”. Point light đặt xa vẫn có suy giảm trong mô hình của nó; directional là một mô hình khác.

Chuẩn glTF `KHR_lights_punctual` định nghĩa ba loại này. Trong chuẩn đó, màu đèn là RGB tuyến tính; point và spot dùng candela, directional dùng lux. Không nên mang một con số intensity từ chuẩn hoặc engine này sang engine khác rồi mặc định ảnh phải giống nhau. Cần kiểm tra đơn vị, scale cảnh, exposure và đường xử lý màu. Xem [đặc tả KHR_lights_punctual](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_lights_punctual/README.md).

### 3.2 Quy ước hướng phải được viết rõ

Bài này dùng:

- `N`: normal đơn vị hướng ra ngoài bề mặt.
- `L`: vector đơn vị **từ P hướng về phía nguồn sáng**.
- `dot(N, L)`: lớn nhất khi mặt hướng thẳng tới đèn.

Đối với point light tại `Q`:

```text
D = Q - P
r = độ dài(D)
L = D / r
```

Một số API lưu hướng đèn chiếu **từ đèn vào cảnh**, tức ngược với `L`. Nếu chép vector đó vào công thức mà không đổi dấu, mặt tối sẽ thành mặt sáng. Hãy kiểm tra bằng một mặt nằm ngang và đèn ở ngay phía trên: `dot(N, L)` phải bằng 1 với quy ước của bài này.

Trường hợp `P = Q` không có hướng xác định và công thức nguồn điểm có kỳ dị. Đừng để phép chia cho 0 lặng lẽ sinh `NaN`. Có thể cấm vị trí này trong dữ liệu thử, hoặc dùng mô hình nguồn có kích thước hữu hạn. Ví dụ thực hành chọn chặn khoảng cách nhỏ để ổn định số học và ghi rõ đó là xấp xỉ.

### 3.3 Lambert: một mô hình đủ nhỏ để hiểu

Với bề mặt khuếch tán lý tưởng có albedo RGB tuyến tính `ρ`, đóng góp của một đèn trong mô hình đang xét là:

```text
C_direct = (ρ / π) ⊙ E_perpendicular ⊙ max(dot(N, L), 0) × V
```

Ở đây:

- `⊙` là nhân từng kênh RGB, không phải tích vô hướng.
- `E_perpendicular` là mức chiếu tới tương ứng với mặt đặt vuông góc hướng sáng, trước hệ số cosine.
- `V` là mức nhìn thấy nguồn: 0 khi bị che hoàn toàn, 1 khi không bị che; có thể nằm giữa trong các xấp xỉ bóng mềm.
- `ρ / π` là BRDF Lambert. Việc chia `π` thuộc mô hình này, không phải hệ số tùy ý để làm ảnh tối.

Đối với mô hình vật liệu bóng hoặc kim loại, còn thành phần phản xạ gương và các tham số khác. Không được dùng công thức Lambert này để kết luận kim loại thực tế phải sáng như nhựa nhám. Khái niệm tổng ánh sáng phát ra và ánh sáng tới được phản xạ được trình bày trong [PBRT: The Light Transport Equation](https://www.pbr-book.org/4ed/Light_Transport_I_Surface_Reflection/The_Light_Transport_Equation); bài hiện tại chỉ giữ một trường hợp đơn giản để thực hành.

**Ví dụ số độc lập.** Một kênh có `ρ = 0,6`, `E_perpendicular = 3`, `dot(N,L) = 0,8`, `V = 1`:

```text
C_direct = 0,6 / π × 3 × 0,8 ≈ 0,45837
```

Nếu nguồn bị che hoàn toàn, thành phần này trở thành 0. Điều đó chưa nói tổng màu tại điểm là 0, vì môi trường hoặc đèn khác có thể còn đóng góp. Nếu normal nghiêng để cosine giảm từ `0,8` xuống `0,4`, đóng góp giảm một nửa khi các đại lượng khác giữ nguyên.

### 3.4 Suy giảm của point light

Ở ngoài vùng kỳ dị của nguồn điểm lý tưởng, giữ nguyên hướng bề mặt và cường độ nguồn thì mức chiếu sáng giảm theo nghịch đảo bình phương khoảng cách:

```text
E_perpendicular(r) ∝ I / r²
```

Từ 2 m tới 4 m, mức chiếu còn `1/4`, không phải `1/2`. So sánh này chỉ hợp lệ khi cosine và che khuất không đổi. Di chuyển điểm trên sàn theo phương ngang thường đồng thời thay đổi cả khoảng cách lẫn cosine; khi đó không được kiểm tra “đúng 1/4” trên tổng màu.

Trong engine có thể có thêm `range`, cutoff hoặc đường cong nghệ thuật. Cutoff giúp giới hạn ảnh hưởng và công việc cần xử lý; nó không phải bức tường vật lý làm photon dừng đột ngột. Khi cần đúng chuẩn trao đổi dữ liệu, tuân theo quy ước của chuẩn; khi dùng đường cong riêng, đặt tên rõ thay vì gọi mọi đường cong là nghịch đảo bình phương.

### 3.5 Spot light thêm một điều kiện góc

Spot light có hướng trục và nón chiếu. Tính góc giữa hướng từ đèn tới P với trục nón. Ngoài nón ngoài, đóng góp bằng 0; bên trong nón trong, đóng góp đầy đủ; vùng giữa thường có chuyển tiếp để tránh mép quá cứng.

Tốt hơn nên so sánh cosine thay vì tính `acos` ở mỗi điểm. Chú ý cosine giảm khi góc tăng, nên `cos(innerAngle)` lớn hơn `cos(outerAngle)`. Hướng dùng cho phép kiểm tra nón là **từ đèn tới P**, không phải `L` từ P tới đèn nếu chưa đảo dấu.

Độ mềm ở mép nón không đồng nghĩa độ mềm bóng đổ. Một spotlight có mép chiếu mờ vẫn có thể tạo bóng hình học sắc nếu nguồn sáng được coi là một điểm.

## 4. Ánh sáng môi trường: đừng đồng nhất với “tăng độ sáng nền”

### 4.1 Ambient hằng là một xấp xỉ tiện dụng

Có thể cộng một mức sáng nền như nhau vào mọi hướng bề mặt. Nó rẻ, dễ điều khiển và giúp thấy nội dung trong nguyên mẫu. Đổi lại, nó không biết cửa sổ ở đâu, tường dày bao nhiêu hay điểm đang nằm trong một hộp kín.

Tăng ambient quá mạnh làm các mặt trước/sau gần giống nhau, giảm khả năng đọc hình khối và khiến bóng trông nhạt. Đó không nhất thiết là shadow map hỏng: phần bị bóng chỉ mất đèn chính trong khi phần nền vẫn lớn.

Trong Three.js, AmbientLight không có hướng và không tạo bóng đổ. Đây là hành vi của lớp đèn đó, không phải khẳng định rằng ánh sáng từ môi trường thật không thể bị hình học che. Xem [tài liệu nguồn AmbientLight của Three.js](https://github.com/mrdoob/three.js/blob/dev/docs/pages/AmbientLight.html).

### 4.2 Hemisphere: phân biệt bầu trời và mặt đất

Một bước nâng cấp đơn giản là dùng hai màu môi trường: màu trời và màu đất. Với trục lên `U` đã chuẩn hóa:

```text
t = clamp((dot(N, U) + 1) / 2, 0, 1)
E_environment = mix(E_ground, E_sky, t)
C_environment = (ρ / π) ⊙ E_environment
```

Trong mô hình học tập này, hai màu được hiểu là hai mức chiếu môi trường hiệu dụng, không phải ảnh HDR đầy đủ. Mặt ngửa nhận màu trời, mặt úp nhận màu đất, mặt đứng nhận pha trộn. Không được thêm một lần `dot(N,L)` với một “hướng ambient” tùy tiện nữa.

Hemisphere vẫn không biết có mái nhà chắn phía trên. Một phòng kín và khoảng sân có cùng normal sẽ nhận cùng giá trị nếu dùng đúng công thức đơn giản này. Vì vậy nó thích hợp tạo cảm giác định hướng nền trong nguyên mẫu, chưa phải phép giải che khuất môi trường. [Tài liệu HemisphereLight](https://threejs.org/docs/pages/HemisphereLight.html) mô tả kiểu chiếu sáng chuyển giữa màu trời và màu đất và giới hạn không tạo bóng của lớp đèn tương ứng.

**Tính thử.** `E_sky = (0,12; 0,16; 0,24)`, `E_ground = (0,04; 0,03; 0,02)`, `U = (0;1;0)`:

- Mặt ngửa: `t = 1`, chọn màu trời.
- Mặt úp: `t = 0`, chọn màu đất.
- Mặt đứng: `t = 0,5`, được `(0,08; 0,095; 0,13)` trước khi nhân với `ρ/π`.

Nếu đổi hệ trục của cảnh từ Y-up sang Z-up mà quên đổi `U`, ánh sáng môi trường sẽ xoay sai so với hình học.

### 4.3 Environment map và IBL

Một ảnh panorama hoặc cubemap chứa thông tin theo hướng có thể dùng để chiếu sáng vật thể. Cách này thường được gọi là image-based lighting, viết tắt IBL. Phần khuếch tán cần tổng hợp ánh sáng tới trên nhiều hướng; phần phản xạ bóng cần xử lý phù hợp độ nhám. Việc chỉ lấy một texel của ảnh nền theo hướng phản xạ chưa mô tả đủ một vật liệu có roughness thay đổi.

Hai tùy chọn thường bị nhầm:

- **Background/skybox**: cái camera nhìn thấy ở nền.
- **Environment lighting/reflection**: dữ liệu dùng khi tính phản xạ bề mặt.

Một engine có thể cho dùng cùng texture cho cả hai, nhưng không có nghĩa cứ đặt skybox là mọi material tự được chiếu sáng. Hãy kiểm tra đường kết nối dữ liệu. Tổng quan [Khronos: PBR in glTF](https://www.khronos.org/gltf/pbr) giải thích vai trò của thuộc tính vật liệu và môi trường trong việc tạo ngoại hình nhất quán.

Trong thực tế có thể giữ nền ít chói nhưng dùng nguồn môi trường giàu dải sáng để tạo phản xạ. Khi làm vậy, cần đảm bảo hướng các điểm sáng phản xạ không mâu thuẫn khó hiểu với hướng nguồn chính trong cảnh, trừ khi đó là chủ đích nghệ thuật đã được đánh giá.

### 4.4 Gián tiếp, bake, probe và AO giải quyết các phần khác nhau

| Cách làm | Mô tả ngắn | Điểm cần kiểm tra |
|---|---|---|
| Lightmap | Lưu kết quả chiếu sáng đã tính trước lên dữ liệu bề mặt | UV, mật độ texel, vật thể/đèn có còn đúng cấu hình lúc bake không |
| Light probe | Lưu xấp xỉ ánh sáng tại những vị trí để vật di động lấy mẫu | Nội suy, vị trí probe, rò sáng giữa hai phòng |
| Giải pháp GI động | Ước lượng các đường phản xạ gián tiếp khi cảnh thay đổi | Chi phí, nhiễu, độ trễ, dữ liệu ngoài màn hình và giới hạn kỹ thuật |
| Ambient occlusion | Ước lượng mức che quanh một điểm để tăng dấu hiệu tiếp xúc | Bán kính, độ đậm, loại thành phần ánh sáng được điều chế |

AO không phải một ngọn đèn và cũng không thay thế bóng có hướng từ nguồn cụ thể. Nếu di chuyển một đèn mà vệt tối góc tường không đổi, đó có thể là đúng với AO. Nếu mong bóng hộp đổi hướng theo đèn, cần kỹ thuật bóng trực tiếp chứ không chỉ một bản đồ AO.

Trong mô hình đơn giản, người ta có thể dùng AO để điều chế phần môi trường khuếch tán. Không vì vậy mà nhân AO vào mọi thành phần, nhất là tự phát sáng. Tài liệu [GPU Gems: Ambient Occlusion](https://developer.nvidia.com/gpugems/gpugems/part-iii-materials/chapter-17-ambient-occlusion) cung cấp nền tảng về mức che môi trường; các engine hiện đại có thể triển khai và phối hợp AO khác nhau.

### 4.5 Vật liệu emissive không đồng nghĩa với nguồn chiếu sáng

Một bảng chỉ dẫn có thể có màu emissive nổi bật mà sàn bên dưới không sáng lên. Trong nhiều đường kết xuất thời gian thực, emissive chỉ làm tăng ánh sáng phát ra của chính bề mặt trong ảnh; muốn nó chiếu sang vật khác cần GI, bake hoặc một nguồn đèn đại diện. Bloom là hiệu ứng lan vùng sáng trong ảnh, không phải bằng chứng có chiếu sáng lên sàn.

Cũng cần tránh đếm hai lần: một bộ lightmap chứa cả direct lẫn indirect, rồi lại cộng đèn động có cùng đóng góp direct, có thể làm cảnh sáng quá. Trước khi ghép nhiều kỹ thuật, ghi rõ mỗi kỹ thuật đang đại diện cho phần nào của ánh sáng.

## 5. Bóng đổ: tính khả kiến đối với từng nguồn

### 5.1 Ba điều kiện tối thiểu

Để hộp tạo bóng trên sàn từ một đèn, cần đủ:

1. Nguồn đó có một kỹ thuật tính bóng được bật và được renderer hỗ trợ.
2. Hộp tham gia tạo bóng, tức là caster.
3. Sàn và material của nó tham gia nhận/áp dụng bóng, tức là receiver.

Ngoài ra, hộp và vùng sàn phải nằm trong phạm vi dữ liệu bóng hợp lệ. Một cờ `castShadow` không tự mở rộng shadow camera; một material unlit thường không phản ứng với đèn như material lit thông thường. Tên cờ và hỗ trợ cụ thể phụ thuộc engine, renderer và material.

### 5.2 Ý tưởng của shadow map

Hãy tưởng tượng một camera đặt ở phía đèn. Nó ghi độ sâu gần nhất của các bề mặt theo từng hướng hoặc vị trí trên bản đồ. Sau đó, khi tô màu điểm P trong ảnh chính:

1. Chuyển P sang không gian nhìn và chiếu của nguồn.
2. Tìm tọa độ tương ứng trên shadow map.
3. Lấy độ sâu đã ghi của vật gần đèn nhất.
4. So sánh với độ sâu của P: nếu P nằm phía sau một bề mặt khác, nguồn bị che tại P.

```text
Với quy ước depth tăng khi đi xa nguồn:
visible = receiverDepth <= storedDepth + bias
```

Công thức chỉ minh họa dấu so sánh trong quy ước vừa nêu. Khi dùng reversed depth, phép chiếu khác hoặc API có định nghĩa bias khác, phải theo đúng quy ước của pipeline, không chép dấu `+` hoặc `-` theo trí nhớ.

Các bản đồ bóng không phải ảnh màu của bóng để dán lên sàn. Chúng chủ yếu cung cấp dữ liệu phục vụ kiểm tra che khuất. Tài liệu [Three.js: Shadows](https://threejs.org/manual/pages/shadows.html) giải thích việc kết xuất từ phía đèn và những lựa chọn thay thế như bóng giả hoặc dữ liệu tính trước.

### 5.3 Phạm vi bóng và độ phân giải phải đi cùng nhau

Một shadow map `1024 × 1024` phủ vùng ngang 20 m có bước lấy mẫu xấp xỉ `20/1024 ≈ 0,0195 m` theo chiều đó nếu xét phép chiếu trực giao lý tưởng. Phủ 200 m với cùng số texel làm bước tăng khoảng 10 lần. Tăng kích thước vùng mà không tăng số texel làm bóng ở gần dễ thô hơn.

Đây chỉ là ước lượng theo trục trên mặt phẳng bản đồ. Kích thước bóng trên màn hình còn phụ thuộc hướng bề mặt, camera, phép chiếu và lọc. Nó giúp chọn tham số có lý do, không dự đoán chính xác mọi pixel.

Đối với directional light, thường dùng một vùng chiếu trực giao để tạo bản đồ bóng. Hãy bao đủ caster lẫn receiver quan trọng, nhưng đừng bao toàn thế giới chỉ vì camera chính có thể đi xa. Với không gian rộng, chia khoảng nhìn thành nhiều vùng chất lượng khác nhau, thường gọi cascaded shadow maps, là một hướng tiếp cận; nó thêm lượt xử lý, dữ liệu và việc kiểm soát chuyển tiếp. Xem [GPU Gems 3: Parallel-Split Shadow Maps](https://developer.nvidia.com/gpugems/gpugems3/part-ii-light-and-shadows/chapter-10-parallel-split-shadow-maps-programmable-gpus).

### 5.4 Acne và bóng tách chân

**Shadow acne** là các sọc/đốm tối do bề mặt tự bị coi như nằm sau chính nó, thường liên quan sai số biểu diễn và lấy mẫu. Điều chỉnh bias có thể giảm lỗi so sánh này.

**Peter panning** là cảm giác bóng tách khỏi vật thể. Bias quá lớn là một nguyên nhân thường gặp: ta đẩy điều kiện so sánh quá xa để trị acne và làm mất bóng sát chân.

Cách xử lý có thứ tự:

1. Kiểm tra scale cảnh và normal, bảo đảm không có hình học chồng nhau ngoài ý muốn.
2. Thu vùng shadow camera và khoảng near/far về mức cần thiết.
3. Xem bản đồ bóng/helper để chắc chắn vùng quan trọng có dữ liệu.
4. Bắt đầu bias nhỏ, thay đổi từng bước và quan sát cả mặt đón sáng lẫn mặt nghiêng.
5. Nếu pipeline hỗ trợ, tìm hiểu normal bias hoặc slope-aware bias; không coi chúng là cùng một núm.
6. Kiểm tra lại vật thể mỏng, chân hộp và góc nhìn camera khác sau mỗi thay đổi.

Không có một giá trị bias “chuẩn mọi dự án”. Một giá trị theo đơn vị depth không thể đọc như mét; một độ dịch theo normal lại có thể phụ thuộc scale thế giới. Những đánh đổi trong việc đặt bias và lọc bóng được bàn trong [GPU Gems: Perspective Shadow Maps, Care and Feeding](https://developer.nvidia.com/gpugems/gpugems/part-ii-lighting-and-shadows/chapter-14-perspective-shadow-maps-care-and-feeding).

### 5.5 Lọc bóng không giống nguồn sáng có diện tích

Nguồn điểm lý tưởng tạo ranh giới che khuất sắc trong mô hình hình học lý tưởng. Nguồn có diện tích tạo vùng nửa tối vì một phần nguồn bị che và phần còn lại vẫn nhìn thấy. Kích thước góc của nguồn và quan hệ khoảng cách giữa nguồn, vật chắn, nơi nhận quyết định đặc điểm bóng mềm.

PCF, tức percentage-closer filtering, lấy nhiều kết quả **so sánh độ sâu** rồi tổng hợp tỷ lệ nhìn thấy. Nó làm giảm răng cưa và có thể tạo mép mềm theo xấp xỉ. Không nên mô tả mọi PCF là mô phỏng vật lý đầy đủ của nguồn diện tích. [GPU Gems: Shadow Map Antialiasing](https://developer.nvidia.com/gpugems/gpugems/part-ii-lighting-and-shadows/chapter-11-shadow-map-antialiasing) trình bày nguyên lý lọc sau so sánh.

**Thí nghiệm số.** Bốn depth lân cận là `0,3; 0,4; 0,8; 0,9`, receiver depth `0,5`, bias bằng 0, depth tăng theo khoảng cách:

- So sánh riêng cho kết quả nhìn thấy `0; 0; 1; 1`.
- Trung bình các kết quả được `V = 0,5`.
- Nếu trung bình depth trước: `0,6`, rồi so sánh `0,5 <= 0,6`, kết quả là `1`.

Hai thao tác không tương đương. Kết quả `V = 0,5` ở đây là đầu ra phép lọc của ví dụ, chưa chứng minh đúng một nửa diện tích nguồn thật đang nhìn thấy.

### 5.6 Một bóng đẹp nhưng sai chuyển động vẫn gây khó đọc

Bóng giả dạng một đốm mờ dưới vật là lựa chọn hợp lý cho game nhỏ hoặc vật thể không quan trọng. Nó giúp thể hiện khoảng cách tới sàn với chi phí thấp. Tuy nhiên nó có thể không theo hướng đèn, không bám bậc thang, hoặc xuyên qua khe khi vật di chuyển. Hãy kiểm tra những tình huống người chơi dùng bóng để ra quyết định.

Nếu trạng thái tiếp đất là một phần luật chơi, bóng chỉ nên bổ trợ. Trạng thái vật lý, hoạt ảnh, âm thanh hoặc phản hồi điều khiển phải nhất quán. Không để một preset chất lượng thấp làm mất tín hiệu duy nhất báo người chơi đã đáp xuống nền.

## 6. Màu tuyến tính, exposure và ảnh cuối

Tăng intensity không phải phép sửa mọi cảnh tối. Nếu cộng ánh sáng trong dữ liệu sRGB phi tuyến, hoặc chuyển đổi đầu ra hai lần, các tỉ lệ sáng/tối sẽ sai ngay cả khi hướng đèn đúng.

Một đường xử lý được đơn giản hóa:

```text
Màu nguồn được giải mã đúng quy ước
    → tính phản xạ và cộng đèn trong không gian tuyến tính
    → giữ giá trị có thể lớn hơn 1 nếu dùng HDR
    → nhân exposure và tone mapping
    → chuyển đổi sang không gian/mã hóa đầu ra phù hợp
```

Color texture như base color thường có vai trò khác với dữ liệu normal, roughness hoặc depth. Không đánh dấu mọi texture là sRGB chỉ vì chúng đều là ảnh. Việc mã hóa đầu ra cũng chỉ nên được thực hiện ở đúng nơi trong pipeline, tránh vừa shader vừa framebuffer tự làm cùng phép chuyển đổi. Xem [Three.js: Color Management](https://threejs.org/manual/pages/color-management.html).

### 6.1 Một con số không phải độ sáng cảm nhận

Giá trị sRGB `0,5` khi giải mã đúng hàm truyền không tương đương mức tuyến tính `0,5`; nó khoảng `0,214`. Ngược lại, một mức tuyến tính `0,5` mã hóa sRGB xấp xỉ `0,735`. Đây là lý do không được lấy phép cộng trong ảnh đã mã hóa làm phép cộng năng lượng ánh sáng.

### 6.2 Không cắt về 1 quá sớm

Nếu cộng hai đèn cho giá trị tuyến tính `2,4`, cắt xuống `1` trước tone mapping sẽ làm mất thông tin. Một phép tone map minh họa đơn giản theo kênh là `x/(1+x)` với `x >= 0`. Nó đưa `2,4` về khoảng `0,706`, còn `1` về `0,5`; hai mức vẫn khác nhau trước mã hóa sRGB.

Phép này không phải giải pháp sản xuất mặc định: tone mapping theo từng kênh có thể làm đổi sắc độ khi chênh lệch kênh lớn. Bài dùng nó vì dễ kiểm tra. Khi so sánh thiết lập đèn trong engine, khóa tone mapper, exposure, white balance và hậu kỳ; nếu không, bạn đang thay nhiều biến cùng lúc.

### 6.3 Exposure không tạo lại bóng đã mất

Exposure nhân mức tín hiệu trước hiển thị; nó không thay đổi quan hệ che khuất hình học. Nếu cả mặt đón đèn và vùng bóng đều bị tăng sáng, nguyên nhân “bóng quá nhạt do ambient quá mạnh” vẫn tồn tại. Nếu vùng sáng đã bão hòa, điều chỉnh exposure có thể giúp nhìn lại chi tiết, nhưng không thay được việc đặt tỉ lệ nguồn chính/nền hợp lý.

## 7. Thiết kế cảnh kiểm chứng nhỏ

Trước khi thêm nhiều material và hiệu ứng, dựng một cảnh hiệu chuẩn:

| Thành phần | Dữ kiện của bài thực hành |
|---|---|
| Hệ tọa độ | World, Y-up; đơn vị chiều dài quy ước như mét |
| Sàn | Các điểm mẫu có normal `(0,1,0)` |
| Hộp chắn | `x,z ∈ [-0,4;0,4]`, `y ∈ [0;1,2]` |
| Nguồn chính | Directional, vector từ điểm tới đèn là chuẩn hóa `(1,2,0)` |
| Nguồn phụ | Point tại `(-2,2,1)` |
| Môi trường | Hemisphere hai màu, chỉ là xấp xỉ không có che khuất |
| Material | Khuếch tán Lambert, albedo tuyến tính `(0,6;0,5;0,4)` |
| Hiển thị | Exposure cố định 1; tone map minh họa rồi mã hóa sRGB |

Các hệ số nguồn trong code là **mức RGB tương đối dùng cho mô hình học tập**, không được gắn nhãn lux/candela. Giữ quy ước này tránh hiểu nhầm rằng code đang thực hiện phép đo quang học có hiệu chuẩn.

### Dự đoán trước khi chạy

- Điểm sàn ở `(-0,8;0;0)` nhìn về hướng nguồn chính sẽ gặp hộp, nên mất phần directional.
- Điểm sàn ở `(1,5;0;0)` không bị hộp che nguồn chính.
- Tắt nhận bóng ở điểm thứ nhất khôi phục phần directional, nhưng không thay normal hoặc cường độ môi trường.
- Bỏ hộp khỏi tập caster có cùng tác dụng với bóng của hộp, nhưng là thay đổi **đối tượng tạo bóng**, không phải thay đổi vật nhận bóng.
- Tắt nguồn phụ không làm thay đổi hệ số nhìn thấy nguồn chính.
- Một normal quay xuống không nhận diffuse trực tiếp từ hai đèn ở phía trên, dù không có vật chắn.

Các dự đoán là những mệnh đề có thể kiểm tra, không phải yêu cầu ảnh cuối phải “trông đẹp”.

## 8. Sản phẩm mẫu: phòng thí nghiệm JavaScript tách sáng nền và bóng từng đèn

**Đầu vào:** cảnh hiệu chuẩn ở mục 7, hai vị trí sàn được khai báo trong code và sáu cấu hình bật/tắt thành phần. **Đầu ra nghiệm thu:** một chương trình độc lập in đủ sáu dòng kết quả, kèm bộ kiểm tra tự động dừng ngay khi quan hệ đóng góp hoặc xử lý biên sai. Đây là sản phẩm đo số trên CPU, không phải ảnh chụp cảnh đã dựng.

### 8.1 Cách chạy và phạm vi

Dùng Node.js có hỗ trợ ES module và module chuẩn `node:assert/strict`. Lưu duy nhất đoạn JavaScript bên dưới thành `lighting-lab.mjs`, chạy:

```sh
node lighting-lab.mjs
```

Không cần cài package, tải model, texture hoặc truy cập mạng. Chương trình in bảng gồm hệ số nhìn thấy từng đèn, màu tổng tuyến tính và mã RGB sau bước hiển thị. Nó kết thúc bằng thông báo số kiểm tra thành công, hoặc dừng với assertion chỉ ra điều kiện thất bại.

Kiểm tra che khuất dùng tia với hộp AABB trên CPU. Đây là **cách tính V cho thí nghiệm**, không phải triển khai shadow map. Vì vậy ví dụ không có độ phân giải bản đồ, PCF, cascades hoặc lỗi acne của shadow map để bạn đánh giá. Hệ số dịch điểm bắt đầu tia chỉ phục vụ sai số hình học của thí nghiệm, không phải tham số shadow bias có thể sao chép vào engine.

### 8.2 Mã nguồn đầy đủ

```js
import assert from 'node:assert/strict';

const EPS = 1e-5;
const PI = Math.PI;
const add = (a, b) => a.map((v, i) => v + b[i]);
const sub = (a, b) => a.map((v, i) => v - b[i]);
const scale = (a, k) => a.map(v => v * k);
const mul = (a, b) => a.map((v, i) => v * b[i]);
const dot = (a, b) => a.reduce((s, v, i) => s + v * b[i], 0);
const clamp01 = x => Math.max(0, Math.min(1, x));
const mix = (a, b, t) => add(scale(a, 1 - t), scale(b, t));
const norm = a => {
  const length = Math.hypot(...a);
  if (!Number.isFinite(length) || length <= 0) {
    throw new Error('Vector hướng phải hữu hạn và khác zero');
  }
  return scale(a, 1 / length);
};

const BOX = { min: [-0.4, 0, -0.4], max: [0.4, 1.2, 0.4] };
const SKY = [0.12, 0.16, 0.24];
const GROUND = [0.04, 0.03, 0.02];
const UP = [0, 1, 0];
const SUN = { toLight: norm([1, 2, 0]), level: [2.4, 2.4, 2.4] };
const LAMP = { position: [-2, 2, 1], strength: [7, 5, 3] };
const ALBEDO = [0.6, 0.5, 0.4];

// Hướng d đã chuẩn hóa. t tính theo đơn vị chiều dài của cảnh.
// Slab test: giao khoảng tia với ba khoảng của hộp AABB.
function hitsBox(origin, d, maxT, box) {
  let enter = 0;
  let exit = maxT;
  for (let axis = 0; axis < 3; axis++) {
    const o = origin[axis];
    const v = d[axis];
    if (Math.abs(v) < 1e-12) {
      if (o < box.min[axis] || o > box.max[axis]) return false;
      continue;
    }
    let a = (box.min[axis] - o) / v;
    let b = (box.max[axis] - o) / v;
    if (a > b) [a, b] = [b, a];
    enter = Math.max(enter, a);
    exit = Math.min(exit, b);
    if (exit < enter) return false;
  }
  return exit > EPS && enter < maxT;
}

function visibility(p, n, toLight, maxDistance, casters, receiveShadow) {
  if (!receiveShadow) return 1;
  const origin = add(p, scale(n, EPS));
  // Với nguồn điểm, không xét vật nằm sau nguồn.
  // Khoảng cách được tính lại từ origin đã dịch để đoạn tia nhất quán.
  const endpoint = Number.isFinite(maxDistance)
    ? add(p, scale(toLight, maxDistance)) : null;
  const rayVector = endpoint ? sub(endpoint, origin) : toLight;
  const rayLength = endpoint ? Math.hypot(...rayVector) : Infinity;
  if (rayLength <= EPS) return 1;
  const direction = norm(rayVector);
  const limit = Number.isFinite(rayLength) ? rayLength - EPS : Infinity;
  return casters.some(box => hitsBox(origin, direction, limit, box)) ? 0 : 1;
}

function environment(n, gain) {
  const t = clamp01((dot(n, UP) + 1) / 2);
  return scale(mix(GROUND, SKY, t), gain);
}

// Clamp r tránh kỳ dị số học, không biến nguồn điểm thành nguồn diện tích.
function pointData(p, lamp) {
  const delta = sub(lamp.position, p);
  const r = Math.hypot(...delta);
  if (r <= EPS) throw new Error('Mẫu nằm trùng nguồn điểm');
  return {
    direction: scale(delta, 1 / r),
    distance: r,
    level: scale(lamp.strength, 1 / Math.max(r * r, 0.01))
  };
}

function shade(p, inputNormal, options = {}) {
  const {
    casters = [BOX], receiveShadow = true,
    sunGain = 1, lampGain = 1, environmentGain = 1,
    albedo = ALBEDO
  } = options;
  for (const gain of [sunGain, lampGain, environmentGain]) {
    assert.ok(Number.isFinite(gain) && gain >= 0);
  }
  assert.ok(albedo.length === 3 && albedo.every(v => v >= 0 && v <= 1));
  const n = norm(inputNormal);
  const lamp = pointData(p, LAMP);
  const sunV = visibility(p, n, SUN.toLight, Infinity, casters, receiveShadow);
  const lampV = visibility(p, n, lamp.direction, lamp.distance, casters, receiveShadow);
  const brdf = scale(albedo, 1 / PI);
  const indirect = mul(brdf, environment(n, environmentGain));
  const sun = mul(brdf, scale(SUN.level,
    sunGain * Math.max(dot(n, SUN.toLight), 0) * sunV));
  const point = mul(brdf, scale(lamp.level,
    lampGain * Math.max(dot(n, lamp.direction), 0) * lampV));
  return { indirect, sun, point, sunV, lampV, total: add(indirect, add(sun, point)) };
}

function linearToSrgb(x) {
  return x <= 0.0031308 ? 12.92 * x : 1.055 * x ** (1 / 2.4) - 0.055;
}
function display(rgb, exposure = 1) {
  assert.ok(Number.isFinite(exposure) && exposure >= 0);
  return rgb.map(v => {
    assert.ok(Number.isFinite(v) && v >= 0);
    const x = v * exposure;
    const mapped = x / (1 + x); // Tone map minh họa theo từng kênh.
    return Math.round(255 * clamp01(linearToSrgb(mapped)));
  });
}
const sum = rgb => rgb.reduce((a, b) => a + b, 0);
const rounded = rgb => rgb.map(v => Number(v.toFixed(6))).join(', ');

const pShadow = [-0.8, 0, 0];
const pLit = [1.5, 0, 0];
const shadow = shade(pShadow, UP);
const lit = shade(pLit, UP);
const noReceive = shade(pShadow, UP, { receiveShadow: false });
const noCaster = shade(pShadow, UP, { casters: [] });
const noLamp = shade(pShadow, UP, { lampGain: 0 });
const noEnvironment = shade(pShadow, UP, { environmentGain: 0 });
const cases = [
  ['Sàn trong bóng nguồn chính', shadow],
  ['Sàn ngoài bóng nguồn chính', lit],
  ['Tắt nhận bóng tại mẫu', noReceive],
  ['Bỏ hộp khỏi caster', noCaster],
  ['Tắt đèn điểm', noLamp],
  ['Tắt môi trường', noEnvironment]
];
console.table(cases.map(([name, value]) => ({
  name, sunV: value.sunV, lampV: value.lampV,
  linearRGB: rounded(value.total), displayRGB: display(value.total).join(', ')
})));

let checks = 0;
function check(condition, label) {
  assert.ok(condition, label);
  checks++;
}
function close(a, b, label) {
  check(Math.abs(a - b) < 1e-10, label);
}
check(shadow.sunV === 0, 'Hộp che nguồn chính tại mẫu bên trái');
check(lit.sunV === 1, 'Mẫu bên phải nhìn thấy nguồn chính');
check(shadow.lampV === 1, 'Đèn điểm không bị hộp che tại mẫu bên trái');
check(sum(shadow.sun) === 0, 'Bóng chỉ triệt đóng góp directional');
check(sum(shadow.total) > 0, 'Có bóng nguồn chính vẫn còn ánh sáng');
check(sum(noReceive.sun) > 0, 'Tắt nhận bóng phục hồi phần directional');
check(sum(noLamp.point) === 0, 'Gain 0 triệt riêng đèn điểm');
check(sum(noEnvironment.indirect) === 0, 'Gain 0 triệt riêng môi trường');
for (let k = 0; k < 3; k++) {
  close(noReceive.total[k], noCaster.total[k], 'Bỏ caster và tắt nhận bóng khớp ở mẫu này');
  close(shadow.indirect[k], noReceive.indirect[k], 'Bóng trực tiếp không tắt môi trường');
  close(shadow.total[k] - noLamp.total[k], shadow.point[k], 'Cộng thành phần tuyến tính');
  close(shadow.total[k] - noEnvironment.total[k], shadow.indirect[k], 'Tách phần môi trường');
}
const down = shade([2, 0, 2], [0, -1, 0]);
check(sum(down.sun) === 0 && sum(down.point) === 0, 'Mặt quay xuống không nhận đèn phía trên');
const near = pointData([0, 2, 0], { position: [0, 4, 0], strength: [8, 8, 8] });
const far = pointData([0, 0, 0], { position: [0, 4, 0], strength: [8, 8, 8] });
close(near.level[0] / far.level[0], 4, 'Khoảng cách 2 và 4 cho tỉ số 4');
check(!hitsBox([0, 2, 0], [1, 0, 0], Infinity, BOX), 'Tia song song nằm ngoài hộp');
check(hitsBox([-2, 0.5, 0], [1, 0, 0], 5, BOX), 'Tia đi qua hộp');
check(!hitsBox([-2, 0.5, 0], [1, 0, 0], 1, BOX), 'Hộp sau điểm kết thúc không che nguồn');
close(linearToSrgb(0), 0, 'Đầu đen của hàm mã hóa');
close(linearToSrgb(1), 1, 'Đầu trắng của hàm mã hóa');
assert.throws(() => norm([0, 0, 0])); checks++;
assert.throws(() => pointData(LAMP.position, LAMP)); checks++;
// Lưới mẫu ở ngoài footprint hộp: tính hữu hạn và tính cộng thành phần.
for (let ix = -12; ix <= 12; ix++) {
  for (let iz = -12; iz <= 12; iz++) {
    const p = [ix / 4, 0, iz / 4];
    if (Math.abs(p[0]) <= 0.4 && Math.abs(p[2]) <= 0.4) continue;
    const result = shade(p, UP);
    const brighterFill = shade(p, UP, { environmentGain: 2 });
    for (let k = 0; k < 3; k++) {
      check(Number.isFinite(result.total[k]) && result.total[k] >= 0, 'RGB tuyến tính hợp lệ');
      close(brighterFill.total[k] - result.total[k], result.indirect[k], 'Tăng nền chỉ cộng phần nền');
    }
    check(display(result.total).every(v => Number.isInteger(v) && v >= 0 && v <= 255), 'RGB hiển thị hợp lệ');
  }
}
console.log(`PASS: ${checks} kiểm tra; không dựng ảnh GPU.`);
```

### 8.3 Đọc kết quả như một phép đo

Với các hằng số giữ nguyên, kết quả đầy đủ để đối chiếu là:

| Trường hợp | sunV | lampV | Tổng RGB tuyến tính, làm tròn 6 chữ số | RGB hiển thị 8-bit |
|---|---|---|---|---|
| Sàn trong bóng nguồn chính | 0 | 1 | `(0,186525; 0,122850; 0,077302)` | `(110;93;76)` |
| Sàn ngoài bóng nguồn chính | 1 | 0 | `(0,432894; 0,367111; 0,303875)` | `(149;142;133)` |
| Tắt nhận bóng tại mẫu bên trái | 1 | 1 | `(0,596500; 0,464496; 0,350619)` | `(164;153;139)` |
| Bỏ hộp khỏi caster tại mẫu bên trái | 1 | 1 | `(0,596500; 0,464496; 0,350619)` | `(164;153;139)` |
| Tắt đèn điểm tại mẫu bên trái | 0 | 1 | `(0,022918; 0,025465; 0,030558)` | `(41;44;48)` |
| Tắt môi trường tại mẫu bên trái | 0 | 1 | `(0,163607; 0,097385; 0,046745)` | `(105;84;60)` |

Dòng cuối phải báo `PASS: 4341 kiểm tra; không dựng ảnh GPU.` Độ rộng cột và dấu phân cách của bảng console có thể khác theo terminal, nhưng các số và điều kiện kiểm tra không phụ thuộc việc căn bảng. Mẫu bên phải nằm trong bóng của đèn điểm dù không nằm trong bóng nguồn chính; đây là ví dụ cụ thể cho việc mỗi đèn cần V riêng.

Trong bảng:

- `sunV = 0` ở dòng đầu không có nghĩa màu toàn bộ bằng đen.
- Hai dòng “tắt nhận bóng” và “bỏ hộp khỏi caster” khớp tại mẫu đã chọn. Chúng không phải hai thao tác tương đương trên toàn bộ một cảnh nhiều vật.
- `lampV` được tính riêng, không lấy lại `sunV`. Một đèn có thể bị chắn trong khi đèn kia không bị chắn.
- `linearRGB` là tổng trước hiển thị. Dùng nó để đối chiếu phép cộng thành phần.
- `displayRGB` đã qua tone map, mã hóa sRGB và làm tròn. Không lấy hiệu hai số RGB 8-bit để khẳng định công thức tuyến tính đúng hay sai.

Hai kiểm tra lỗi bắt buộc là normal zero và mẫu trùng nguồn điểm. Chúng phải phát sinh lỗi có chủ ý, không được chuyển thành màu đen mà vẫn báo mọi thứ bình thường. Với dữ liệu từ asset thật, cần bổ sung kiểm tra kích thước vector, giá trị hữu hạn của vị trí, hộp có `min <= max`, và chính sách đối với normal/transform không hợp lệ; mã học tập giả định các hằng số hình học được khai báo hợp lệ.

### 8.4 Những gì ví dụ chưa chứng minh

Chương trình chứng minh tính nhất quán của mô hình nhỏ tại các điểm mẫu và trên một lưới hữu hạn. Nó không chứng minh mesh bất kỳ có bóng đúng, vật liệu trong suốt xử lý đúng, màu hiển thị trùng màn hình của bạn, hoặc cảnh đạt một mục tiêu FPS cụ thể. Nó không tính phản xạ gương, tán xạ dưới bề mặt, nhiều lần nảy sáng, nguồn diện tích hay giao tia với mesh tam giác.

Đặc biệt, hình hộp dùng cho che khuất phải là đại diện của vật thể trong thí nghiệm. Nếu thay mesh hình chữ L mà vẫn dùng AABB bao ngoài làm vật chắn, vùng rỗng có thể tạo bóng sai. Hộp bao là công cụ tăng tốc hoặc xấp xỉ, không tự là hình học chi tiết của mọi vật.

### 8.5 Phân tích các lựa chọn thiết kế

1. **Trả riêng `indirect`, `sun`, `point` thay vì chỉ trả màu cuối.** Khi tăng nền, ta kiểm tra đúng chênh lệch từng thành phần, không đoán từ ảnh đã tone map. Tên `indirect` trong code là tên biến cho xấp xỉ môi trường, không khẳng định mọi ánh sáng môi trường đều là gián tiếp theo vật lý.
2. **Tính `sunV` và `lampV` độc lập.** Hai vị trí đã chọn cố ý cho hai mẫu che khuất khác nhau; nếu dùng chung một V thì ít nhất một dòng kết quả sai. Với point light, giới hạn đoạn tia tại nguồn tránh cho hộp phía sau đèn tạo bóng giả.
3. **Chuẩn hóa normal ở cửa vào và từ chối hướng không xác định.** Normal có độ dài khác 1 không được làm tăng cosine ngoài ý muốn; normal zero và mẫu trùng nguồn phải báo lỗi thay vì sinh `NaN`. Clamp khoảng cách nhỏ chỉ hạn chế kỳ dị số học, không mô phỏng nguồn có diện tích.
4. **Tách hiển thị khỏi `shade`.** `shade` giữ số tuyến tính để kiểm thử tính cộng; `display` mới thực hiện exposure, tone map và mã hóa. Lưới kiểm tra hữu hạn bổ sung nhiều vị trí nhưng không thay việc thử cảnh trong engine và đo trên GPU mục tiêu.

## 9. Đưa mô hình vào một engine mà không lệ thuộc tên API

Thực hiện theo thứ tự sau trong cảnh mới, không sửa đồng thời nhiều hệ thống:

1. **Đặt sàn và hộp đơn giản.** Dùng material lit nhám, màu trung tính; tạm tắt normal map, transparency, emissive, bloom và hậu kỳ tạo kịch tính.
2. **Khóa camera và hiển thị.** Giữ exposure, tone mapper, thời điểm trong ngày và độ phân giải cố định cho một lượt so sánh.
3. **Bật một nguồn chính.** Xác minh mặt đón sáng đúng hướng khi chưa có bóng. Dùng gizmo/helper để kiểm tra hướng thực của đèn.
4. **Bật bóng cho nguồn đó.** Đánh dấu hộp tạo bóng, sàn nhận bóng; xem shadow camera hoặc bản đồ độ sâu nếu engine cung cấp.
5. **Thu phạm vi bóng.** Đảm bảo cả hộp và bóng nằm trong vùng hợp lệ ở các vị trí gameplay quan trọng, rồi mới tăng độ phân giải nếu cần.
6. **Thêm môi trường thấp.** Mục tiêu ban đầu là đọc được mặt khuất mà vẫn giữ rõ chênh lệch mặt sáng/tối, không phải làm mọi mặt bằng nhau.
7. **Thêm một nguồn cục bộ.** Cho nguồn này không tạo bóng trước. Sau đó bật bóng nếu lợi ích nhìn thấy rõ và chi phí chấp nhận được.
8. **Thử vật chuyển động.** Di chuyển hộp, đèn và camera theo ba lượt riêng để biết thay đổi nào gây nhảy bóng hoặc mất vùng bóng.
9. **Đo trên thiết bị mục tiêu.** Lưu thời gian CPU/GPU, preset, độ phân giải và tình huống nhiều caster nhất có khả năng gặp.
10. **Khôi phục phong cách nghệ thuật.** Thêm từng thành phần và kiểm tra khả năng đọc gameplay sau mỗi bước.

Tài liệu hoặc ví dụ của một renderer khác có thể dùng tên trường, đơn vị và thuật toán khác. Hãy đối chiếu phần ý nghĩa: nguồn nào, caster nào, receiver nào, dữ liệu bóng nào, đường màu nào. Không cần tìm bằng được một nút có tên giống hệt mới hiểu được hệ thống.

## 10. Ngân sách bóng và cách đánh đổi có lý do

Ánh sáng và bóng có thể tăng chi phí ở nhiều chỗ: chọn đèn ảnh hưởng đối tượng, cập nhật dữ liệu, dựng shadow map, lấy mẫu bóng, tính material và truy cập bộ nhớ. Không thể quy mọi thứ thành “mỗi đèn tốn thêm đúng X mili giây”.

### 10.1 Ước lượng bộ nhớ đơn giản

Giả sử một bản đồ depth `2048 × 2048`, lưu 4 byte mỗi texel, chưa tính lớp phụ và overhead:

```text
2048 × 2048 × 4 = 16.777.216 byte = 16 MiB
```

Ở cùng định dạng, giảm mỗi cạnh một nửa còn một phần tư số texel. Tăng mỗi cạnh gấp đôi làm số texel gấp bốn. Đây là ước lượng dữ liệu thô; cấp phát thực tế còn phụ thuộc định dạng, số mặt/lớp, bộ đệm tạm và renderer.

Trong cách shadow cubemap thông dụng, một point light phải bao nhiều hướng và có thể cần sáu mặt dữ liệu, nên không nên so số lượng light mà bỏ qua loại shadow. Thêm cascade cho directional light cũng thêm dữ liệu và công việc. Số lượt vẽ thực tế còn chịu ảnh hưởng culling, caching và kỹ thuật của renderer; kiểm tra profiler thay vì suy từ con số đèn duy nhất.

### 10.2 Thứ tự tối ưu thực dụng

| Vấn đề đo được | Thử thay đổi trước | Kiểm tra không được bỏ |
|---|---|---|
| Shadow pass đắt | Bớt nguồn tạo bóng không quan trọng; hạn chế caster nhỏ ở xa | Tín hiệu tiếp xúc của vật gameplay còn rõ không |
| Tốn bộ nhớ shadow | Giảm độ phân giải chọn lọc, phạm vi/cascade hợp lý | Chất lượng gần camera và mép chuyển vùng |
| Bóng nhảy khi camera đi | Kiểm tra ổn định vùng chiếu và phân bố texel | Không chỉ chụp ảnh đứng yên |
| Bóng tĩnh tính lại liên tục | Cân nhắc cache/bake nếu engine hỗ trợ | Đèn hoặc caster động có làm dữ liệu lỗi thời không |
| Nhiều đèn phụ ít tác dụng | So sánh ảnh/tính đọc khi tắt từng nguồn | Không xóa nguồn đang mang thông tin trạng thái |

Không cập nhật shadow của một đèn tĩnh không có nghĩa mọi bóng của nó đều tĩnh: nếu caster di chuyển, bản đồ cũ có thể sai. Ngược lại, cảnh đứng yên nhưng camera thay đổi vùng cascade có thể vẫn cần cập nhật dữ liệu theo kỹ thuật sử dụng.

### 10.3 Một hợp đồng chất lượng cho nguyên mẫu

Thay vì “bóng phải đẹp”, có thể đặt mục tiêu kiểm tra như sau:

- Người chơi phân biệt được hộp đang đặt sàn hay đang nhấc lên ở ba góc nhìn chính.
- Vùng tương tác không mất dấu khi đi vào bóng nguồn chính.
- Không có bóng bị cắt trong vùng đi lại đã thiết kế.
- Preset thấp giữ được dấu hiệu tiếp đất, dù dùng bóng giả thay bóng động cho vật phụ.
- GPU frame time không vượt ngân sách dự án trong cảnh thử được ghi lại.

Các ngưỡng cụ thể do dự án chọn theo thể loại, camera và thiết bị. Bài không đặt một con số FPS phổ quát cho mọi nền tảng.

## Lỗi thường gặp và cách sửa

Chẩn đoán theo dấu hiệu, không theo phỏng đoán. Mỗi hàng dưới đây là một nhóm lỗi cần phân biệt bằng phép thử cô lập; chỉ áp dụng cách sửa sau khi đã xác nhận nguyên nhân.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể, kèm kiểm tra |
|---|---|---|
| Mọi mặt sáng gần như nhau; cứ tăng đèn để đọc khối | Nền quá mạnh, material unlit hoặc normal sai làm mất tương phản định hướng | Tắt môi trường, dùng material lit chuẩn và một đèn; sửa normal nếu sai, sau đó tăng nền từng bước đến mức còn đọc được mặt sáng/tối |
| Có đèn nhưng hộp không tạo bóng; chỉ tăng intensity | Chưa bật hệ bóng, nguồn/caster/receiver không hỗ trợ hoặc ngoài vùng shadow; tăng đèn không tạo dữ liệu che khuất | Bật đúng đường bóng được renderer hỗ trợ, caster cho hộp và receiver cho sàn; dùng helper bao đủ cả hai rồi thử tắt/bật nhận bóng |
| Vật đen dù gần đèn | Mặt quay lưng, normal lỗi, material không nhận sáng hoặc nguồn không ảnh hưởng; khoảng cách gần không bảo đảm có diffuse | Xem normal và dấu hướng L, tạm tắt shadow và thay material lit chuẩn; sửa không gian vector hoặc lớp ảnh hưởng của đèn theo kết quả phép thử |
| Bóng có sọc lấm tấm; tăng bias rất lớn để che lỗi | Sai số shadow comparison hoặc hình học trùng gây acne; bias quá lớn sẽ làm mất tiếp xúc | Bỏ mặt chồng ngoài ý muốn, thu phạm vi chiếu và near/far, rồi tăng bias từ mức nhỏ; xem depth và kiểm tra cả mặt nghiêng sau mỗi bước |
| Bóng rời chân hộp | Bias quá lớn hoặc bóng giả đặt sai làm vật trông lơ lửng | Giảm bias từng bước nếu dùng shadow map; nếu là bóng giả, đặt lại độ cao tương đối với sàn; thử cả trạng thái tiếp đất và nhấc vật lên |
| Bóng biến mất theo một đường thẳng | Hết phạm vi bản đồ hoặc khoảng xử lý bóng làm receiver/caster không có dữ liệu hợp lệ | Vẽ volume, di chuyển qua ranh giới; nới đúng giới hạn hoặc điều chỉnh cascade rồi đo lại mật độ texel, không dùng bias để sửa clipping |
| Skybox sáng mà kim loại tối | Mới nối background hoặc dữ liệu môi trường sai nên thiếu phản xạ; tăng diffuse không giải quyết đúng phần này | Cấp môi trường cho đường lighting/reflection được material hỗ trợ, kiểm tra hướng và dữ liệu bằng vật liệu thử chuẩn độc lập với background |
| Phòng kín sáng như ngoài trời | Ambient/hemisphere không biết che, hoặc probe/lightmap rò sáng; không gian trong/ngoài mất khác biệt | Tắt từng đường nền để tìm nguồn; giảm xấp xỉ nền hoặc dùng dữ liệu gián tiếp có xét hình học; sửa bố trí probe/UV/bake và thử hai phía tường |
| Cảnh sáng hơn sau import | Đếm đôi direct trong đèn và bake, hoặc scale/đơn vị/exposure khác làm so sánh không còn tương đương | Ghi tổng nguồn, tắt từng nhóm và khóa đường hiển thị; bỏ đóng góp bị đếm hai lần hoặc chuyển đúng đơn vị theo tài liệu import trước khi chỉnh nghệ thuật |
| Tắt bóng mà cạnh vẫn tối; tiếp tục tăng intensity | AO, texture chứa bóng, normal/material hoặc GI vẫn làm tối; sửa nhầm hệ thống có thể cháy vùng khác | Xem riêng từng kênh, tạm bỏ AO và texture; sửa kênh hoặc dữ liệu gây tối sau khi xác nhận, rồi phục hồi các thành phần còn đúng |
| Bóng của vật trong suốt không đúng kỳ vọng | Shadow pass có thể không mô phỏng transmission như pass màu; độ trong suốt nhìn thấy chưa quyết định bóng | Kiểm tra hỗ trợ material/renderer; dùng phương án bóng hỗ trợ transmission hoặc xấp xỉ được ghi rõ, rồi thử vật liệu ở cùng ánh sáng với một vật đặc đối chứng |

### Một tình huống điều tra mẫu

**Hiện tượng:** sàn dưới hộp không đen hơn dù đèn chính đang tạo shadow map.

**Không làm ngay:** tăng cường độ đèn và độ phân giải bóng cùng lúc.

**Tiến trình hợp lý:**

1. Tắt môi trường và đèn phụ, giữ một nguồn chính để khuếch đại sự khác biệt.
2. Tắt/bật nhận bóng trên sàn. Nếu kết quả thay đổi, đường bóng có hoạt động; vấn đề có thể là tương phản tổng thể.
3. Nếu không thay đổi, xem hộp có trong shadow map không. Nếu không, kiểm tra caster và volume.
4. Nếu hộp có trong map, kiểm tra receiver/material và phép so sánh/depth của pipeline.
5. Sau khi xác nhận bóng đúng, khôi phục nền từng bước và đánh giá khả năng đọc.

Kết quả điều tra phải có quan sát như “tắt nền làm vùng bóng hiện rõ”, không chỉ kết luận “đã chỉnh ánh sáng”.

## Bài thực hành

Không cần đọc phần đối chiếu ngay. Ghi giả thuyết, biến cố định, kết quả dự kiến và cách bác bỏ giả thuyết trước khi sửa code hoặc cảnh.

### Bài 1. Phân loại nguồn đóng góp

Một phòng đồ chơi có cửa sổ, bảng điện tử emissive và sàn nhận vệt màu từ bức tường đỏ. Hãy phân loại: nắng tới sàn qua cửa sổ, màu đỏ hắt sang sàn, ảnh bầu trời sau cửa sổ, và bản thân bảng nhìn sáng. Đối với mỗi mục, nêu điều kiện để nó thực sự làm vật khác sáng lên trong một engine.

**Đầu ra:** bảng bốn hàng, mỗi hàng ghi loại đóng góp và một đường dữ liệu/kỹ thuật cần có; không giả định background hay emissive tự động chiếu sáng vật khác.

### Bài 2. Phép tính Lambert một kênh

Cho `ρ = 0,5`, `E_perpendicular = 4`, cosine bằng `0,6`. Tính phần trực tiếp khi `V = 1`, `V = 0,25`, `V = 0`. Nếu còn một phần môi trường độc lập bằng `0,03`, tổng mỗi trường hợp là bao nhiêu? Không tone map, không mã hóa sRGB ở bài này.

**Đầu ra:** bảng ba hàng gồm V, phần trực tiếp và tổng; ghi công thức trước khi làm tròn đến sáu chữ số thập phân.

### Bài 3. Khoảng cách và biến nhiễu

Một điểm nhận sáng đặt cách point light 3 m, điểm khác cách 6 m. Nêu điều kiện để kiểm tra phần trực tiếp có tỉ lệ 4:1. Giải thích vì sao tổng màu hai pixel trong ảnh cuối thường không có đúng tỉ lệ đó.

**Đầu ra:** danh sách biến phải cố định, phép tính tỉ lệ và ít nhất hai nguyên nhân khiến tỉ lệ ảnh cuối khác tỉ lệ direct.

### Bài 4. PCF và thứ tự thao tác

Bốn depth là `0,2; 0,6; 0,7; 0,9`, receiver depth `0,65`, bias bằng 0, depth tăng theo khoảng cách. Tính bốn kết quả nhìn thấy, V trung bình và kết quả nếu sai lầm trung bình depth trước. Hai cách có luôn khác nhau không?

**Đầu ra:** bốn bit so sánh, hai kết quả tổng hợp và một bộ depth đối chứng mà hai cách tình cờ cho cùng kết quả.

### Bài 5. Chọn biến trong code

Tại `pShadow`, tăng `environmentGain` từ 1 lên 2, giữ mọi thứ khác. Dự đoán `sunV`, `lampV`, `sun`, `point`, `indirect`, `total` thay đổi thế nào. Thêm một assertion kiểm tra một kênh mà không so sánh RGB sau hiển thị.

**Đầu vào độc lập:** dùng nguyên các hằng số và hàm của sản phẩm mẫu; `pShadow = [-0.8, 0, 0]`, normal `[0, 1, 0]`, các gain còn lại bằng 1. **Đầu ra:** sáu dự đoán kèm đoạn assertion và hai lệnh `shade` tạo dữ liệu cũ/mới.

### Bài 6. Caster phía sau nguồn

Tại sao không dùng một tia kéo dài vô hạn cho point light? Xây dựng một ví dụ gồm P, đèn và hộp thẳng hàng mà hộp ở phía sau đèn. Dự đoán kết quả đúng và kết quả sai nếu bỏ giới hạn khoảng cách.

**Đầu ra:** tọa độ P, đèn, min/max của hộp và khoảng cách tới nguồn; nêu hai giá trị V cho kiểm tra đoạn và kiểm tra tia vô hạn. Có thể dùng hộp của sản phẩm mẫu nhưng phải ghi lại số liệu để người khác kiểm chứng riêng.

### Bài 7. Lựa chọn bóng cho game nhỏ

Cảnh gồm một nhân vật đồ chơi nhảy qua bục, 30 đèn trang trí không thay đổi và camera nhìn gần. Đề xuất cách phân bổ bóng giữa nhân vật, đèn trang trí, môi trường và vật phụ. Nêu một lỗi gameplay phải kiểm tra khi hạ preset, một chỉ số cần đo và một trường hợp khiến dữ liệu bake không còn đúng.

**Đầu ra:** bảng phân bổ kỹ thuật theo bốn nhóm trên, một phép thử preset thấp, một mục profiler cần lưu và một điều kiện buộc bake/cập nhật lại. Không cần đo một GPU mà bạn chưa có.

### Bài 8. Hồ sơ điều tra ngắn

Bạn thấy bóng mất khi camera đi xa, tăng bias không giúp. Viết một kế hoạch tối đa sáu bước để phân biệt hết shadow distance, hết volume, chuyển cascade và sai tập caster. Không mặc định engine nào và không tăng mọi tham số lên mức tối đa.

**Đầu ra:** tối đa sáu bước có thứ tự; mỗi bước ghi quan sát cần thu hoặc giả thuyết bị loại. Giữ đèn và caster cố định khi kiểm tra tác động của camera.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở sau khi đã tự làm bài 1–4</summary>

**Bài 1.** Nắng tới sàn là trực tiếp; màu từ tường đỏ hắt sang là gián tiếp; ảnh trời nhìn qua cửa sổ có thể chỉ là background; bảng emissive phát sáng trên chính bề mặt. Màu hắt cần giải pháp truyền sáng gián tiếp hoặc dữ liệu tính trước. Background cần được cấp cho đường environment lighting nếu muốn dùng để chiếu sáng. Emissive cần GI/bake hoặc đèn đại diện để ảnh hưởng vật khác trong các pipeline không tự truyền năng lượng từ nó. Nắng cần nguồn, material và dữ liệu che khuất phù hợp.

**Bài 2.** Phần trực tiếp chưa che là `0,5/π × 4 × 0,6 = 1,2/π ≈ 0,381972`. Với `V = 0,25` còn `≈ 0,095493`; với `V = 0` là 0. Cộng nền `0,03` lần lượt được `≈ 0,411972; 0,125493; 0,03`. Không nhân nền với V của nguồn trực tiếp.

**Bài 3.** Giữ cùng cường độ nguồn, albedo, cosine, khả kiến và đường suy giảm nghịch đảo bình phương, không ở vùng clamp/cutoff. Phần trực tiếp của điểm gần gấp 4 điểm xa. Tổng có thể gồm nền và đèn khác; tone mapping và mã hóa đầu ra phi tuyến nên tỉ lệ giá trị ảnh cuối không còn là phép đo tỉ lệ năng lượng trực tiếp.

**Bài 4.** Các so sánh là `0; 0; 1; 1`, trung bình `V = 0,5`. Depth trung bình là `0,6`; so sánh `0,65 <= 0,6` cho 0. Hai cách không luôn khác nhau: với bốn depth đều bằng `0,9` và receiver vẫn `0,65`, cả hai cùng cho 1 vì mọi mẫu đều ở phía nhìn thấy. Một trường hợp khớp không chứng minh hai thuật toán tương đương.

</details>

<details>
<summary>Mở gợi ý bài 5–8</summary>

**Bài 5.** `sunV` và `lampV` không đổi, `sun` và `point` không đổi, `indirect` gấp đôi, `total` tăng thêm đúng phần `indirect` cũ theo từng kênh. Tạo `const oldValue = shade([-0.8, 0, 0], [0, 1, 0]);` và `const newValue = shade([-0.8, 0, 0], [0, 1, 0], { environmentGain: 2 });`, rồi dùng `close(newValue.total[0] - oldValue.total[0], oldValue.indirect[0], 'Nền tăng độc lập');` trong phạm vi chương trình mẫu. Chỉ gain nền đổi nên hiệu phải bằng nền cũ; không kiểm tra “RGB 8-bit gấp đôi”.

**Bài 6.** Lấy `P = (-2;0,5;0)`, đèn `(-1;0,5;0)`, hộp `min = (-0,4;0;-0,4)`, `max = (0,4;1,2;0,4)`. Đoạn P–đèn dài 1 không chạm hộp; tia kéo dài theo `+X` gặp mặt đầu của hộp ở khoảng cách `1,6` từ P. Vì vậy kiểm tra đoạn cho `V = 1`, còn kiểm tra tia vô hạn sai cho `V = 0`. Hộp không nằm giữa P và nguồn, nên không được coi là che nguồn. Việc giới hạn tia gần đèn trong code thực hiện đúng ý nghĩa đoạn đường này.

**Bài 7.** Một phương án hợp lý là ưu tiên bóng động từ nguồn chính cho nhân vật và bục quan trọng; dùng bake hoặc đóng góp nền cho phần tĩnh; đèn trang trí chủ yếu không tạo bóng nếu ảnh so sánh cho thấy ít lợi ích; bóng giả có thể dùng cho vật phụ. Preset thấp vẫn cần thể hiện tiếp đất hoặc có tín hiệu thay thế. Đo GPU frame time và chi phí shadow trong cảnh nhiều caster, ghi thiết bị và độ phân giải. Bake có thể sai khi chuyển vị trí đèn, thay hình học tĩnh hoặc mở một cánh cửa ảnh hưởng đường sáng mà dữ liệu bake không đại diện được.

| Nhóm | Kỹ thuật đề xuất | Vì sao |
|---|---|---|
| Nhân vật và bục tương tác | Bóng động từ một nguồn chính | Theo kịp chuyển động và giữ dấu hiệu khoảng cách đến bục |
| 30 đèn trang trí tĩnh | Không tạo shadow từng đèn; bake phần tĩnh nếu phù hợp | Tránh thêm nhiều pass cho hiệu quả thị giác nhỏ |
| Môi trường | Nền/GI/bake đúng vai trò, không tính đôi direct | Giữ mặt khuất đọc được mà không xóa hình khối |
| Vật phụ | Bóng giả hoặc tắt bóng chọn lọc | Dành ngân sách cho vật liên quan quyết định gameplay |

Phép thử preset thấp cụ thể: cho nhân vật đứng trên bục rồi nhảy, quan sát ba góc nhìn và xác nhận dấu hiệu tiếp đất vẫn thay đổi đúng; nếu bóng giả xuyên qua khe bục thì phải sửa hoặc dùng tín hiệu thay thế.

**Bài 8.** Một kế hoạch sáu bước:

1. Ghi vị trí camera và vị trí vệt bóng mất; khóa đèn/caster để cô lập ảnh hưởng camera.
2. Hiện volume bóng và đi qua ranh giới; nếu caster/receiver ra ngoài, đó là bằng chứng cần chỉnh phạm vi, không phải bias.
3. Hiện giới hạn shadow distance; đổi riêng giới hạn này và lặp cùng đường camera. Nếu điểm mất bóng dịch theo, ưu tiên giả thuyết khoảng xử lý.
4. Hiện các vùng cascade nếu có; xem điểm mất có trùng mép chia hay lỗi chuyển tiếp không, rồi thay một tham số chia vùng để kiểm chứng.
5. So caster list hoặc bản đồ bóng trước/sau; đặt một caster hộp lớn cùng vùng để phân biệt culling caster với receiver ra khỏi dữ liệu bóng.
6. Sửa đúng nhánh đã có quan sát xác nhận, chạy lại đường camera và đo chi phí; bảo đảm cải thiện không đổi lỗi mất bóng thành giảm mật độ texel quá mức.

Chỉ thay một giới hạn mỗi lượt. Bias chủ yếu điều chỉnh điều kiện so sánh, không sinh lại dữ liệu nằm ngoài volume.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mặt quay lưng với đèn và mặt bị một hộp chắn có thể đều tối nhưng không cùng nguyên nhân?
2. Nếu directional light bị che còn point light không bị che, vì sao không nhân cả màu cuối với `sunV`?
3. Một skybox HDR được camera nhìn thấy đã đủ chứng minh material nhận IBL chưa? Cần kiểm tra đường nào?
4. Vì sao tăng exposure không sửa được bóng bị cắt do shadow camera quá nhỏ?
5. PCF lọc kết quả nào, và vì sao không thể gọi mọi bóng PCF là bóng vật lý từ nguồn diện tích?
6. Bộ kiểm tra Node.js báo PASS có chứng minh cảnh hết acne và đạt ngân sách GPU không? Nêu đúng phạm vi của bằng chứng.

<details>
<summary>Đáp án câu hỏi tự kiểm tra 1–6</summary>

**Câu 1.** Mặt quay lưng mất diffuse do `max(dot(N,L),0)` bằng 0; mặt bị chắn mất đóng góp do V bằng 0 dù cosine có thể dương. Cần sửa normal/hướng hoặc vị trí nguồn ở trường hợp đầu, còn trường hợp sau phải kiểm tra hình học và dữ liệu bóng; tăng độ phân giải bóng không sửa normal.

**Câu 2.** `sunV` chỉ mô tả đường tới directional. Nhân màu cuối sẽ làm mất cả đèn điểm, môi trường và có thể emissive không hề bị chặn theo đường đó. Phải cộng các đóng góp đã được điều chế bởi khả kiến riêng của từng nguồn.

**Câu 3.** Chưa đủ: background và dữ liệu dùng cho phản xạ là hai vai trò khác nhau. Kiểm tra texture có được nối vào environment lighting/reflection của renderer và có được material lấy mẫu phù hợp roughness hay không; ảnh nền đẹp không thay kiểm tra ấy.

**Câu 4.** Exposure biến đổi tín hiệu màu nhưng không tạo thêm độ sâu của caster/receiver nằm ngoài bản đồ. Cần bao đủ vùng bóng hoặc điều chỉnh giới hạn/cascade, sau đó mới đánh giá mật độ texel và chi phí; tăng sáng chỉ làm các phần đã có cùng sáng hơn.

**Câu 5.** PCF tổng hợp nhiều kết quả so sánh receiver depth với depth từng mẫu. Độ mềm tạo ra phụ thuộc vùng lọc và dữ liệu shadow map, chưa tự mô tả kích thước góc nguồn hay quan hệ nguồn–caster–receiver; vì thế đó có thể chỉ là xấp xỉ chống răng cưa.

**Câu 6.** Không. PASS xác nhận các quan hệ số trong mô hình CPU, các biên đã nêu và lưới hữu hạn. Chương trình không rasterize shadow map nên chưa kiểm chứng acne, PCF hay cascade trên GPU; cũng không đo frame time trên thiết bị mục tiêu. Cần dựng và thử cảnh engine riêng để kết luận các điểm đó.

</details>

## Checklist trước khi xuất bản

- [ ] Tôi chỉ rõ vector đang hướng từ mặt tới đèn hay từ đèn vào cảnh.
- [ ] Normal và hướng sáng cùng không gian, được chuẩn hóa khi công thức yêu cầu.
- [ ] Tôi tách tối do cosine với tối do che khuất, không dùng một cách sửa cho cả hai.
- [ ] Bóng của từng nguồn không vô tình làm tắt mọi nguồn khác.
- [ ] Tôi biết background và environment lighting có đang dùng chung dữ liệu hay không.
- [ ] Môi trường đơn giản không bị quảng bá là GI có che khuất đầy đủ.
- [ ] Caster, receiver, loại material và vùng shadow đều được kiểm tra.
- [ ] Bias được thử cùng chất lượng tiếp xúc, không chỉ làm hết acne ở một góc.
- [ ] Cộng thành phần sáng trong không gian tuyến tính, không cắt HDR quá sớm.
- [ ] Exposure và hậu kỳ được khóa trong các ảnh so sánh tham số đèn.
- [ ] Cảnh đã được kiểm tra khi vật, camera và đèn di chuyển ở các lượt riêng.
- [ ] Tôi có số đo trên thiết bị mục tiêu và tín hiệu gameplay vẫn đọc được ở preset thấp.

## Tóm tắt mô hình tư duy

**Nguồn sáng cho biết ánh sáng đến từ đâu; material và normal cho biết bề mặt phản ứng ra sao; bóng cho biết đường nào bị che; môi trường và gián tiếp bổ sung những đường còn lại; đường hiển thị biến tín hiệu tuyến tính thành ảnh nhìn thấy.** Khi một phần sai, hãy cô lập đúng phần đó.

Bắt đầu bằng một nguồn chính, một nền có kiểm soát và một vật chắn đơn giản. Dự đoán trước khi chỉnh, kiểm tra từng thành phần trước khi đánh giá ảnh cuối, rồi mới tăng độ phức tạp. Cách làm này giúp vừa thiết kế trải nghiệm chơi rõ ràng, vừa giữ được ngân sách kết xuất khi nguyên mẫu phát triển thành một cảnh lớn hơn.

## Tài liệu tham khảo

1. [Khronos glTF — KHR_lights_punctual](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_lights_punctual/README.md): định nghĩa directional, point, spot, màu tuyến tính, đơn vị và suy giảm.
2. [PBRT 4 — The Light Transport Equation](https://www.pbr-book.org/4ed/Light_Transport_I_Surface_Reflection/The_Light_Transport_Equation): nền tảng ánh sáng phát ra, phản xạ và các đường truyền sáng, sâu hơn mô hình Lambert của bài.
3. [Three.js Manual — Shadows](https://threejs.org/manual/pages/shadows.html): shadow map, chi phí tạo bóng và một số cách xấp xỉ trong thực hành.
4. [Three.js Manual — Color Management](https://threejs.org/manual/pages/color-management.html): vai trò không gian màu đầu vào, tính toán và đầu ra.
5. [Three.js — HemisphereLight](https://threejs.org/docs/pages/HemisphereLight.html) và [nguồn tài liệu AmbientLight](https://github.com/mrdoob/three.js/blob/dev/docs/pages/AmbientLight.html): giới hạn các nguồn môi trường đơn giản của thư viện.
6. [Khronos — PBR in glTF](https://www.khronos.org/gltf/pbr): liên hệ vật liệu, chiếu sáng và hiển thị tài sản 3D.
7. [NVIDIA GPU Gems — Shadow Map Antialiasing](https://developer.nvidia.com/gpugems/gpugems/part-ii-lighting-and-shadows/chapter-11-shadow-map-antialiasing): nguyên tắc PCF và lọc ranh giới bóng.
8. [NVIDIA GPU Gems — Perspective Shadow Maps: Care and Feeding](https://developer.nvidia.com/gpugems/gpugems/part-ii-lighting-and-shadows/chapter-14-perspective-shadow-maps-care-and-feeding): các vấn đề bias và chất lượng shadow mapping.
9. [NVIDIA GPU Gems 3 — Parallel-Split Shadow Maps](https://developer.nvidia.com/gpugems/gpugems3/part-ii-light-and-shadows/chapter-10-parallel-split-shadow-maps-programmable-gpus): phân bố chất lượng bóng theo vùng nhìn.
10. [NVIDIA GPU Gems — Ambient Occlusion](https://developer.nvidia.com/gpugems/gpugems/part-iii-materials/chapter-17-ambient-occlusion): cơ sở che khuất môi trường, phân biệt với bóng từng nguồn.

Các chương GPU Gems được dùng cho nguyên lý thuật toán, không phải cam kết rằng API, giới hạn hoặc lời khuyên phần cứng trong tài liệu cũ là lựa chọn mặc định cho renderer hiện tại. Ví dụ Node.js của bài độc lập với các API engine nói trên.
