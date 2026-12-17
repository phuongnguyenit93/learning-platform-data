# Khái quát dựng hình dựa trên vật lý

> **Trọng tâm bài học:** đọc và kiểm chứng cách một vật liệu metallic–roughness chuyển ánh sáng tới thành ánh sáng hướng về camera, thay vì chỉnh texture để bù riêng cho từng cảnh. **Nguyên tắc cốt lõi:** tách thuộc tính vật liệu, điều kiện chiếu sáng và chuỗi tạo ảnh; tính toán trong miền tuyến tính, phân chia năng lượng phản xạ có chủ đích và chỉ kết luận trong giới hạn của mô hình đã kiểm tra.

## Mục tiêu học tập

- Giải thích quan hệ giữa vật liệu, ánh sáng, hướng nhìn và màu pixel.
- Phân biệt vai trò của base color, metallic, roughness, normal, AO và emissive.
- Áp dụng nguyên tắc bảo toàn năng lượng, Fresnel và mô hình vi diện để đọc một BRDF đơn giản.
- Mô tả luồng màu từ texture sRGB qua tính toán tuyến tính đến hình ảnh hiển thị.
- Chạy thí nghiệm số JavaScript và kiểm chứng các bất biến cơ bản của mô hình.
- Thiết kế một cảnh kiểm tra vật liệu, tách phép đo số khỏi việc kiểm tra hình ảnh trực tiếp.

## 1. Bài toán: cùng một vật liệu, nhiều điều kiện chiếu sáng

Trong một nguyên mẫu trò chơi khám phá, người chơi nhặt một chiếc hộp nhựa màu đỏ có khóa kim loại. Ngoài sân, hộp nhận ánh sáng trời. Trong phòng, nó chỉ được chiếu bởi đèn trần và ánh sáng hắt từ cửa. Khi xoay camera, vị trí vùng lóe sáng trên khóa thay đổi. Ta muốn hộp vẫn được nhận ra là nhựa và khóa vẫn là kim loại, thay vì phải tạo một bộ texture riêng cho từng phòng.

**Dựng hình dựa trên vật lý** (*physically based rendering*, PBR) là cách xây dựng mô hình ánh sáng và vật liệu dựa trên các nguyên tắc vật lý, đồng thời chấp nhận những xấp xỉ có kiểm soát để phù hợp ngân sách dựng hình. Mục tiêu thực dụng trong phát triển trò chơi là làm cho tham số có ý nghĩa, hành vi đủ nhất quán và việc chỉnh hình ảnh ít phụ thuộc những mẹo chỉ đúng trong một cảnh.

PBR không phải nút bật khiến mọi hình ảnh tự nhiên trở nên chân thực. Một mô hình đơn giản, thiếu ánh sáng môi trường hoặc sai giải mã màu vẫn có thể trông không thuyết phục dù shader được gắn nhãn PBR. Ngược lại, phong cách hoạt hình vẫn có thể dùng vật liệu PBR làm nền, rồi chủ động cách điệu màu sắc, hình khối và ánh sáng.

### Kiến thức nên có

Bạn cần biết vector ba chiều, tích vô hướng, chuẩn hóa vector, pháp tuyến và vai trò của fragment shader. Chưa cần viết một bộ dựng hình hoàn chỉnh. Các công thức dưới đây nhằm giải thích mô hình; ví dụ chạy bằng CPU không yêu cầu GPU, thư viện đồ họa hay engine.

**Giới hạn bài học:** trước hết xét bề mặt đục, đẳng hướng, không tự phát sáng trong phần phản xạ, dùng quy trình metallic–roughness. Kính, tóc, vải, da, lớp phủ và truyền sáng chỉ được giới thiệu để biết khi nào mô hình này không đủ. Không dùng mô hình phản xạ ánh sáng để suy ra ma sát hoặc va chạm của vật thể trong gameplay.

## 2. PBR nằm ở đâu trong quá trình dựng một khung hình?

Một pixel không chứa “màu thật của vật thể” theo nghĩa độc lập hoàn toàn với môi trường. Nó là kết quả của nhiều khâu:

```mermaid
flowchart LR
    A["Mesh, UV và pháp tuyến"] --> D["Điểm bề mặt được nhìn thấy"]
    B["Texture và tham số vật liệu"] --> E["Đánh giá mô hình phản xạ"]
    C["Đèn, môi trường và che khuất"] --> E
    D --> E
    E --> F["Ánh sáng tuyến tính HDR"]
    F --> G["Phơi sáng và tone mapping"]
    G --> H["Mã hóa cho màn hình"]
    H --> I["Pixel hiển thị"]
```

Có thể tách ba câu hỏi để tránh chỉnh sai chỗ:

1. **Hình học:** điểm nào được camera nhìn thấy, pháp tuyến của nó ra sao?
2. **Truyền và tương tác ánh sáng:** ánh sáng nào tới điểm đó, bề mặt chuyển nó về camera như thế nào?
3. **Tạo ảnh:** lượng ánh sáng tính được được biến đổi ra sao để vừa phạm vi màn hình?

PBR chủ yếu định hướng câu hỏi thứ hai, nhưng muốn kết quả hợp lý thì cả ba phải tương thích. Lỗi tangent hoặc giải mã sRGB có thể làm một công thức BRDF đúng cho ra hình ảnh sai.

### Không đồng nhất các khái niệm

| Khái niệm | Câu hỏi nó giải quyết | Có tự giải quyết vấn đề còn lại không? |
|---|---|---|
| PBR | Dùng mô hình ánh sáng, vật liệu và tham số như thế nào? | Không tự sinh chiếu sáng gián tiếp |
| Rasterization | Xác định đóng góp của hình học vào mẫu ảnh như thế nào? | Không quyết định vật liệu có dựa trên vật lý hay không |
| Ray tracing | Truy tìm giao điểm theo tia như thế nào? | Không bảo đảm BRDF hay màu sắc được thiết lập đúng |
| Global illumination | Tính tương tác ánh sáng giữa nhiều bề mặt ra sao? | Không thay thế việc tạo asset đúng |
| HDR | Lưu và xử lý phạm vi giá trị sáng rộng hơn đầu ra thông thường | Không tự tạo thêm chi tiết đã mất từ đầu vào |
| Tone mapping | Nén ánh sáng cảnh sang phạm vi đầu ra như thế nào? | Không sửa được mọi lỗi vật liệu hoặc chiếu sáng |

Một trò chơi rasterization có thể dùng PBR với lightmap và reflection probe. Một trình ray tracing cũng có thể dùng vật liệu tùy ý không bảo toàn năng lượng. Vì vậy, “PBR = ray tracing” là một kết luận sai ngay từ phân loại.

## 3. Ngôn ngữ tối thiểu để nói về ánh sáng

### 3.1 Bốn vector tại một điểm bề mặt

Trong toàn bài, các vector hướng đều trỏ **từ điểm bề mặt ra ngoài**:

- `n`: pháp tuyến đơn vị của bề mặt đang dùng để shading.
- `l`: hướng đơn vị từ điểm tới nguồn sáng.
- `v`: hướng đơn vị từ điểm tới camera.
- `h = normalize(l + v)`: vector nửa góc giữa `l` và `v`.

Nếu hướng truyền của tia đèn được lưu là từ đèn tới vật, bạn phải đổi dấu để lấy `l`. Quy ước này cần được ghi rõ trong code, không nên đoán từ tên `lightDirection`.

Ký hiệu `NoL = max(dot(n, l), 0)` mô tả hệ số chiếu nghiêng đối với mặt trước. Với cùng chùm sáng, mặt hứng vuông góc nhận nhiều năng lượng trên một đơn vị diện tích hơn mặt gần song song. Đây là yếu tố hình học, không phải roughness.

Mọi vector trong một phép tích vô hướng phải ở cùng hệ tọa độ. Không lấy pháp tuyến tangent-space từ normal map nhân trực tiếp với hướng sáng world-space. Cũng không dùng pháp tuyến chưa chuẩn hóa nếu công thức giả định vector đơn vị.

### 3.2 Radiance, irradiance và BRDF không phải cùng một đại lượng

| Đại lượng | Cách hiểu trong bài | Đơn vị vật lý thường dùng |
|---|---|---|
| Radiance `L` | Ánh sáng đi theo một hướng tại một điểm | W/(m²·sr) |
| Irradiance `E` | Tổng ánh sáng tới trên một đơn vị diện tích bề mặt | W/m² |
| BRDF `f_r` | Mức chuyển từ ánh sáng tới sang radiance phản xạ theo một cặp hướng | sr⁻¹ |
| Reflectance | Tỷ lệ năng lượng phản xạ trong một phép đo đã chỉ rõ | Không có đơn vị |

`sr` là steradian, đơn vị góc khối. Một BRDF có thể lớn hơn 1 mà không có nghĩa là vật liệu tự sinh năng lượng: nó mô tả **mật độ phân bố theo hướng**, không phải trực tiếp tỷ lệ tổng năng lượng. Muốn xét tổng năng lượng phải tích phân với yếu tố cosine trên các hướng.

BRDF mô tả phản xạ cục bộ; BTDF mô tả truyền qua và BSDF bao gồm cả hai. Những vật liệu có vận chuyển ánh sáng đáng kể giữa các vị trí khác nhau trên bề mặt cần mô hình rộng hơn phản xạ tại một điểm. Phân biệt này quan trọng khi chuyển từ hộp nhựa đục sang da hoặc sáp. [Nguồn: PBRT, Surface Reflection](https://pbr-book.org/4ed/Radiometry,_Spectra,_and_Color/Surface_Reflection).

### 3.3 Phương trình dựng hình ở mức khái niệm

Với bề mặt đục và xét nửa không gian phía trước, có thể viết:

\[
L_o(x,v)=L_e(x,v)+\int_{\Omega^+} f_r(x,l,v)\,L_i(x,l)\,\max(n\cdot l,0)\,d\omega_l.
\]

Trong đó:

- `L_o`: ánh sáng rời điểm `x` theo hướng camera.
- `L_e`: phần bề mặt tự phát ra theo hướng đó.
- `L_i`: ánh sáng tới từ mỗi hướng.
- `f_r`: phản ứng vật liệu đối với hướng tới và hướng nhìn.
- Tích phân: cộng đóng góp của toàn bộ các hướng phía trước, không chỉ một bóng đèn.

`L_i` đã phụ thuộc cảnh: một hướng có thể nhìn ra trời, nhìn vào một bề mặt được chiếu sáng, hoặc bị vật tối chắn. Bởi vậy ánh sáng gián tiếp không xuất hiện chỉ từ base color và roughness. Phương trình truyền ánh sáng liên kết các bề mặt với nhau; thuật toán dựng hình chọn cách xấp xỉ lời giải của nó. [Nguồn: PBRT, The Light Transport Equation](https://pbr-book.org/4ed/Light_Transport_I_Surface_Reflection/The_Light_Transport_Equation).

Trong renderer thời gian thực, ta thường thấy cấu trúc gần đúng:

```text
ánh sáng ra = tự phát sáng
             + tổng đèn trực tiếp có xét che khuất
             + ánh sáng gián tiếp xấp xỉ hoặc đã tính trước
```

Đây là cách tổ chức tính toán, không phải ba loại vật chất khác nhau. Cần tránh tính một đóng góp hai lần, chẳng hạn vừa dùng lightmap đã chứa đèn tĩnh vừa cộng lại đầy đủ chính đèn đó.

## 4. Ba nguyên tắc giúp mô hình không trở thành tập hợp mẹo

### 4.1 Không tạo năng lượng từ phản xạ thụ động

Với một hướng tới cố định, tổng phần phản xạ ra mọi hướng không được vượt năng lượng tới đối với một bề mặt thụ động:

\[
\int_{\Omega^+} f_r(l,v)\,\max(n\cdot v,0)\,d\omega_v \leq 1.
\]

Điều kiện này xét riêng từng bước sóng trong mô hình phổ; ví dụ RGB chỉ là xấp xỉ ba kênh. Vật phát sáng có thêm nguồn năng lượng riêng, không phải ngoại lệ cho phép phần **phản xạ** tự nhân năng lượng.

Hệ quả thực dụng: không cộng một diffuse đầy đủ với một specular đầy đủ như hai ngân sách độc lập. Phần năng lượng phản xạ ngay tại bề mặt không còn toàn bộ để đi vào vật liệu và tạo diffuse.

Tuy nhiên, thấy một pixel HDR bằng `3.0` chưa đủ kết luận vi phạm. Đèn có thể rất mạnh, nhiều đèn có thể cộng lại, và phản xạ có thể tập trung vào một vùng hướng nhỏ. Phải phân biệt **giá trị radiance** với **tỷ lệ năng lượng tích phân**.

### 4.2 Tính thuận nghịch của phản xạ

Với các vật liệu thuận nghịch thường xét trong bài, đổi hướng tới và hướng nhìn không làm thay đổi giá trị BRDF:

\[
f_r(l,v)=f_r(v,l).
\]

Đây không có nghĩa rằng pixel sáng như nhau khi đổi chỗ đèn và camera trong mọi cảnh. Khoảng cách, công suất đèn, diện tích nguồn sáng, cosine và che khuất vẫn có thể khác. Chỉ chính hàm phản xạ tại điểm đang được so sánh.

Một phép thử code hữu ích là lấy cùng `n`, cùng vật liệu, hoán đổi `l` và `v`, rồi so hai giá trị **BRDF trước khi nhân ánh sáng và NoL**. So màu cuối cùng sẽ trộn lẫn điều kiện hình học vào phép kiểm tra.

### 4.3 Tham số phải có ý nghĩa ổn định

Nếu “độ bóng” vừa đổi chiều cao highlight, vừa thêm màu, vừa sửa exposure một cách không được ghi lại, artist khó đoán tác động của một lần chỉnh. Metallic–roughness tách những quyết định chính để giảm kiểu phụ thuộc đó.

Dù vậy, cùng số roughness trong hai engine chưa chắc cho hình ảnh giống hệt: cách remap, phân bố vi diện, bù đa tán xạ, lọc texture và xử lý ánh sáng có thể khác. Muốn trao đổi asset đáng tin cậy phải thống nhất **mô hình và quy ước**, không chỉ thống nhất tên trường dữ liệu.

## 5. Tách phản xạ khuếch tán và phản xạ gương

### 5.1 Diffuse: xấp xỉ ánh sáng tán xạ rộng

Một mô hình diffuse đơn giản là Lambert:

\[
f_d=\frac{\rho}{\pi},\qquad 0\leq\rho\leq1.
\]

`ρ` là hệ số phản xạ khuếch tán theo kênh màu của mô hình. Tại một điểm, BRDF Lambert không đổi theo hướng nhìn; điều này **không** nói rằng cả vật thể có màu pixel phẳng. Ánh sáng tới, pháp tuyến và bóng vẫn thay đổi giữa các điểm.

Vì sao cần chia cho `π`? Nếu cả nửa cầu có radiance không đổi `L`, thì:

\[
L_o=\frac{\rho}{\pi}L\int_{\Omega^+}\cos\theta\,d\omega
=\frac{\rho}{\pi}L\pi=\rho L.
\]

Bỏ `1/π` làm kết quả tăng `π` lần trong phép thử này. Với `ρ = 0.7`, ta nhận khoảng `2.199L` thay vì `0.7L`: một ví dụ cụ thể của lỗi chuẩn hóa năng lượng.

Lambert là mô hình nền dễ hiểu, không phải mô tả hoàn hảo mọi bề mặt mờ. Một số mô hình diffuse khác xử lý độ nhám và góc xiên tốt hơn. [Nguồn: PBRT, Diffuse Reflection](https://pbr-book.org/4ed/Reflection_Models/Diffuse_Reflection).

### 5.2 Specular: không chỉ dành cho kim loại

Nhựa, gỗ có phủ, gốm và nhiều vật liệu không kim loại vẫn có phản xạ specular. “Không phải kim loại” không đồng nghĩa “không phản chiếu”. Với điện môi phổ biến trong mô hình đơn giản, phần specular thường có màu gần trung tính, còn màu đặc trưng của vật nằm chủ yếu trong diffuse.

Ở kim loại trần, ánh sáng nhìn thấy không tạo diffuse kiểu nhựa trong mô hình metallic–roughness cơ bản. Màu kim loại được biểu diễn chủ yếu qua phản xạ specular có màu. Điều này giải thích vì sao một vật kim loại chỉ có một đèn nhỏ, không có môi trường để phản xạ, có thể trông gần đen ở phần lớn bề mặt.

Đó không phải bằng chứng rằng metallic bị hỏng. Một gương trong phòng tối không tự sáng vì ta biết nó là gương.

### 5.3 Fresnel: phản xạ thay đổi theo góc

`F0` là phản xạ tại góc tới vuông góc với mặt phân cách. Với hai điện môi không hấp thụ ở góc này:

\[
F_0=\left(\frac{\eta_2-\eta_1}{\eta_2+\eta_1}\right)^2.
\]

Ví dụ toán học với `η1 = 1`, `η2 = 1.5` cho `(0.5 / 2.5)² = 0.04`. Đây là lý do giá trị `0.04` thường xuất hiện trong mô hình điện môi đơn giản; không nên coi nó là hằng số đúng cho mọi vật liệu hoặc mọi môi trường tiếp xúc.

Phản xạ Fresnel còn phụ thuộc góc và tính chất quang học của vật liệu. Kim loại cần cách mô tả quang học khác điện môi; một màu RGB `F0` là tham số hóa tiện dụng, không phải đầy đủ tính chất phổ của kim loại. [Nguồn: PBRT, Specular Reflection and Transmission](https://pbr-book.org/4ed/Reflection_Models/Specular_Reflection_and_Transmission).

Trong ví dụ học tập, dùng xấp xỉ Schlick theo từng kênh:

\[
F(c)=F_0+(1-F_0)(1-c)^5,\qquad c=\max(v\cdot h,0).
\]

Với `F0 = 0.04`:

| `c` | Giá trị `F(c)` từ công thức | Cách đọc |
|---:|---:|---|
| 1 | 0.04 | Gần hướng vuông góc vi diện |
| 0.5 | 0.07 | Phản xạ tăng so với F0 |
| 0.1 | 0.6068704 | Góc rất xiên làm phần phản xạ lớn |
| 0 | 1 | Giới hạn của xấp xỉ |

Ở mô hình vi diện, `c` dùng góc với **pháp tuyến vi diện `h`**, không tùy ý thay bằng `n·v`. Các con số trên mô tả xấp xỉ sử dụng trong bài, không thay cho phép đo vật liệu thật.

## 6. Vi diện: diễn tả độ nhám mà không dựng hàng tỷ gờ nhỏ

### 6.1 Ba thang chi tiết không nên đánh đồng

- **Mesh:** xác định hình khối, silhouette và hình học có thể che khuất nhau.
- **Normal map:** thay đổi pháp tuyến shading ở quy mô texture, không tự làm silhouette phồng ra.
- **Roughness:** mô tả phân bố thống kê của những hướng vi diện nhỏ hơn mức được biểu diễn trực tiếp.

Một mặt phẳng có normal map vẫn có thể có roughness cao hoặc thấp. Một quả cầu mesh trơn vẫn có thể biểu diễn sơn mờ. Không nên thay roughness bằng thêm nhiễu mạnh vào normal map rồi kỳ vọng hành vi giống nhau ở mọi khoảng cách.

Mô hình vi diện xem bề mặt gồm nhiều mảnh gương rất nhỏ. Phân bố hướng của chúng và việc chúng che nhau quyết định vùng phản xạ rộng hay hẹp; không cần lưu từng mảnh thành tam giác. Những hiện tượng quan trọng gồm che khuất theo hướng nhìn, che ánh sáng tới và các lần phản xạ giữa vi diện. [Nguồn: PBRT, Roughness Using Microfacet Theory](https://pbr-book.org/4ed/Reflection_Models/Roughness_Using_Microfacet_Theory).

### 6.2 D, F và G trong một BRDF phổ biến

Một dạng phản xạ vi diện thường gặp:

\[
f_s(l,v)=\frac{D(n,h)\,F(v,h)\,G(n,l,v)}{4(n\cdot l)(n\cdot v)},
\]

chỉ đánh giá khi hai hướng nằm phía trước bề mặt.

| Thành phần | Câu hỏi trực giác | Sai lầm cần tránh |
|---|---|---|
| `D` | Có bao nhiêu vi diện có hướng phù hợp để phản xạ ánh sáng từ `l` tới `v`? | Hiểu D như tỷ lệ năng lượng phải nhỏ hơn 1 |
| `F` | Phần ánh sáng bị phản xạ ở mặt phân cách của vi diện là bao nhiêu? | Cho vật liệu không kim loại có specular bằng 0 |
| `G` | Những vi diện phù hợp có thật sự thấy được cả đèn lẫn camera không? | Bỏ G rồi chỉ clamp kết quả cuối |
| Mẫu số | Chuyển quan hệ hình học vi diện về bề mặt lớn | Thêm epsilon lớn tùy ý làm đổi diện mạo |

Ví dụ này chọn GGX đẳng hướng cho `D`. Nếu `r` là roughness người dùng, ta quy ước `α = r²`, rồi:

\[
D=\frac{\alpha^2}{\pi\left[(n\cdot h)^2(\alpha^2-1)+1\right]^2}.
\]

Như vậy code có `alpha = r*r` và `a2 = alpha*alpha`. Đây không phải lỡ bình phương hai lần: hai biến có ý nghĩa khác nhau. Một renderer khác có thể nhận trực tiếp `α`; chép remap thêm một lần sẽ gây sai.

Để ví dụ khép kín, dùng Smith tách rời:

\[
G_1(c)=\frac{2c}{c+\sqrt{\alpha^2+(1-\alpha^2)c^2}},\quad G=G_1(n\cdot l)G_1(n\cdot v).
\]

Không trộn tùy ý `D` của một mô hình với `G` được suy ra cho một mô hình khác rồi gọi kết quả là vật lý chính xác.

### 6.3 Roughness không phải nút giảm độ phản xạ theo mọi hướng

Giảm roughness thường làm phản xạ tập trung hơn: đỉnh highlight có thể cao, vùng sáng hẹp. Tăng roughness phân tán đóng góp ra nhiều hướng hơn: đỉnh thường thấp và vùng rộng hơn. Nhưng không được suy ra rằng tại **mọi pixel** roughness cao đều cho giá trị thấp hơn. Một pixel đang ngoài vùng lóe hẹp có thể sáng lên khi vùng phản xạ rộng ra.

Ở mô hình chỉ tính một lần phản xạ giữa các vi diện, vật nhám còn có thể mất năng lượng so với mô hình có nhiều lần phản xạ. Các renderer sản xuất có thể dùng bù năng lượng. Vì vậy kiểm tra bảo toàn và độ ổn định phải xem toàn mô hình, không chỉ nhìn hình dạng một highlight. Tài liệu Filament trình bày riêng các thành phần BRDF và vấn đề năng lượng, cho thấy mô hình thời gian thực có những lựa chọn kỹ thuật cụ thể. [Nguồn: Filament, Physically Based Rendering](https://google.github.io/filament/main/filament.html).

## 7. Quy trình metallic–roughness: các texture thật sự chứa gì?

### 7.1 Ba tham số chính

Trong mô hình tối giản của bài:

\[
F_0=\operatorname{mix}((0.04,0.04,0.04),\ C,\ m),
\]

với `C` là base color **tuyến tính**, `m` là metallic. Phần diffuse dùng hệ số gần đúng:

\[
k_d=(1-F)(1-m),\qquad f_d=k_d\frac{C}{\pi}.
\]

Đây là một **mô hình dạy học thông dụng**, không phải cam kết trùng từng phép tính với mọi engine hoặc mô hình lớp vật liệu. Nhân `1-F` thể hiện việc phân chia ngân sách phản xạ, nhưng riêng công thức gộp này và vài test điểm không tạo thành chứng minh bảo toàn năng lượng cho mọi hướng.

| Tham số | Ý nghĩa trong phạm vi bài | Không nên dùng để |
|---|---|---|
| Base color | Màu diffuse của điện môi hoặc màu phản xạ của kim loại | Vẽ sẵn highlight và bóng của một cảnh |
| Metallic | Chọn hành vi giữa điện môi và kim loại trong mô hình cơ bản | Làm mọi thứ sáng hoặc tối hơn theo cảm tính |
| Roughness | Điều khiển phân bố hướng phản xạ vi diện | Sửa độ sáng toàn cảnh hoặc thay thế shadow map |

Đối với một vùng vật chất thuần, metallic thường gần 0 hoặc 1. Giá trị giữa có thể xuất hiện ở ranh giới được lọc, hỗn hợp không phân giải được hoặc cách pha trộn asset. Nó không nên được hiểu là thanh trượt “kim loại mạnh 37%” của một miếng vật liệu thuần. Mô hình vật liệu và các thuộc tính bổ sung cũng quyết định cách diễn giải. [Nguồn: Filament Materials Guide](https://google.github.io/filament/main/materials.html).

### 7.2 Ví dụ tham số để học, không phải bảng đo vật liệu thật

Giả sử đã có base color tuyến tính `C = (0.5, 0.1, 0.03)`:

- Với `m = 0`, `F0 = (0.04, 0.04, 0.04)`. Vật có diffuse đỏ cam và phản xạ bề mặt gần trung tính.
- Với `m = 1`, `F0 = (0.5, 0.1, 0.03)`. Phần diffuse bằng 0; màu sắc đến từ phản xạ specular có màu.
- Đổi roughness không đổi trực tiếp `C` hoặc `F0` trong mô hình này.

Dùng cùng một `C` giúp cô lập tác động của metallic, chứ không chứng minh hai bộ số là vật liệu thật có sẵn ngoài đời. Khi sản xuất asset, cần tài liệu đo đạc hoặc tham chiếu được hiệu chuẩn, thay vì lấy màu từ ảnh chụp có ánh sáng không rõ.

### 7.3 Các map phụ trợ

| Map | Nội dung | Quy tắc diễn giải |
|---|---|---|
| Normal | Mã hóa hướng pháp tuyến chi tiết | Là dữ liệu vector; giải mã và đưa về đúng không gian |
| AO | Mức che khuất xấp xỉ cho ánh sáng môi trường/gián tiếp | Không thay mọi bóng trực tiếp và không nhân đen cả emissive |
| Emissive | Phần tự phát sáng của bề mặt | Vật trông sáng chưa chắc chiếu sáng được vật khác nếu GI không hỗ trợ |
| Height/displacement | Độ cao dùng cho kỹ thuật biến đổi hình học hoặc dịch vị trí mẫu | Không tương đương normal map; hiệu quả phụ thuộc kỹ thuật |
| Opacity/alpha | Thông tin độ phủ hoặc trong suốt theo chế độ vật liệu | Không tự tạo khúc xạ hoặc kính đúng vật lý |

Nên tách “texture màu” khỏi “texture dữ liệu”. Một ảnh PNG không tự nói cho renderer biết kênh trong đó là màu sRGB, roughness tuyến tính hay vector. Vai trò của slot vật liệu và thiết lập nhập quyết định cách đọc.

### 7.4 Một quy ước cụ thể: glTF 2.0

Khi trao đổi asset bằng glTF 2.0 cơ bản, RGB của base color texture mang mã hóa sRGB; metallic và roughness là dữ liệu tuyến tính. Trong texture metallic–roughness, roughness nằm ở kênh G và metallic ở kênh B. Occlusion đọc kênh R của texture occlusion; dùng chung một ảnh kiểu ORM là cách đóng gói có thể thực hiện, không phải yêu cầu mọi asset bắt buộc dùng cùng một ảnh. Hệ số base color nhân với mẫu đã đưa về tuyến tính. [Nguồn: glTF 2.0 Specification, Materials](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#materials).

Ví dụ một texel dữ liệu đóng gói có `R=0.8, G=0.6, B=1.0` có thể biểu diễn AO `0.8`, roughness `0.6`, metallic `1.0` khi material gán đúng các texture/slot tương ứng. Không giải mã sRGB lên cả ba kênh đó. Nếu giải mã nhầm `0.6` thành khoảng `0.319`, ta đã làm bề mặt bóng hơn đáng kể trước cả khi chạy shader.

Không suy quy ước kênh này cho mọi engine. Có hệ dùng smoothness, có hệ đóng gói khác. Nếu tài liệu định nghĩa `smoothness = 1 - roughness`, hãy đổi theo định nghĩa đó; đừng mặc định mọi tham số có chữ gloss đều chuyển đổi bằng một phép trừ.

## 8. Màu tuyến tính, HDR và đầu ra màn hình

### 8.1 Vì sao không cộng ánh sáng ngay trên sRGB?

sRGB là cách mã hóa tín hiệu màu cho lưu trữ/hiển thị thông dụng; giá trị mã không tỷ lệ tuyến tính với lượng ánh sáng. Trong phạm vi bài, ta giữ cùng hệ màu cơ sở sRGB và chỉ phân biệt **giá trị mã sRGB** với **giá trị tuyến tính ánh sáng**.

Một kênh sRGB `0.5` giải mã được xấp xỉ `0.214041`, không phải `0.5` tuyến tính. Nếu shader hiểu nhầm `0.5` là tuyến tính, lượng phản xạ đầu vào lớn hơn khoảng `2.34` lần so với giá trị đã giải mã đúng. Chỉnh exposure để giấu lỗi đó sẽ làm những vật liệu đúng khác sai theo.

Với `s` trong `[0,1]`, dùng chuyển đổi từng kênh:

\[
c_{lin}=\begin{cases}
s/12.92 & s\leq0.04045,\\
((s+0.055)/1.055)^{2.4} & s>0.04045.
\end{cases}
\]

Phép ngược cũng có hai nhánh; `pow(x, 1/2.2)` chỉ là gần đúng thường thấy, không phải công thức sRGB chính xác. Các hàm minh họa của bài chỉ xử lý miền không âm phù hợp với thí nghiệm này. [Nguồn: W3C, CSS Color 4, Sample Code for Color Conversions](https://www.w3.org/TR/css-color-4/#color-conversion-code).

### 8.2 Phân biệt các thao tác trong chuỗi tạo ảnh

```text
texture màu sRGB
    -> giải mã sang tuyến tính
    -> đánh giá vật liệu và cộng ánh sáng trong tuyến tính
    -> giữ kết quả HDR, có thể lớn hơn 1
    -> áp dụng exposure đã chọn
    -> tone mapping về phạm vi đầu ra
    -> mã hóa đầu ra sRGB cho màn hình SDR trong ví dụ
```

Texture dữ liệu không đi qua bước giải mã sRGB như texture màu. Alpha cũng không mặc nhiên được xử lý như ba kênh màu. Nếu phần cứng/engine đã tự giải mã khi lấy mẫu texture, shader không được giải mã thêm lần nữa.

**Exposure** thay đổi lượng sáng của ảnh theo cách tương ứng hệ số nhân trong miền tuyến tính. Với quy ước hệ số sáng của ví dụ là `2^e`, tăng `e` thêm 1 nhân đôi kết quả trước tone mapping. Dấu của tham số EV trong một engine cụ thể có thể khác quy ước điều khiển này; hãy đọc nhãn và tài liệu của hệ đang dùng.

**Tone mapping** là phép biến đổi để phạm vi sáng cảnh phù hợp phạm vi đầu ra. Ví dụ dùng `x/(1+x)` từng kênh vì đơn giản. Đây không phải quy trình quản lý màu chuẩn cho mọi dự án; làm riêng từng kênh có thể đổi sắc và độ bão hòa. Nó cũng không tương đương triển khai ACES đầy đủ.

**Mã hóa sRGB** là bước chuyển giá trị tuyến tính trong phạm vi đầu ra thành tín hiệu mã. Nó không thay thế tone mapping. Không thể lấy radiance HDR tùy ý, clamp xuống 1 rồi mong lấy lại chi tiết vùng sáng ở bước sau.

### 8.3 Một ví dụ lỗi dễ kiểm tra

Giả sử hai đóng góp sáng tuyến tính mỗi đóng góp là `0.25`. Cộng đúng cho `0.5` tuyến tính, tương ứng mã sRGB khoảng `0.735357` trước các phép xử lý khác. Nếu mã hóa từng `0.25` trước rồi cộng hai mã sRGB, tổng có thể vượt 1 và bị cắt, làm vùng đó trắng sai.

Thao tác “nhìn có vẻ giống” ở một vật không đủ. Khi debug, cần nhìn được giá trị trước tone mapping hoặc dùng chế độ xem tuyến tính để xác định lỗi phát sinh ở đâu.

## 9. Ánh sáng trực tiếp, môi trường và bóng

### 9.1 Trực tiếp không có nghĩa là đã đủ môi trường

Đèn định hướng hoặc đèn điểm cung cấp một phần ánh sáng tới. Shadow map hoặc phép kiểm tra tia có thể quyết định phần đó bị che hay không. BRDF chỉ mô tả phản ứng khi ánh sáng tới; nó không biết một bức tường khác đang chắn nguồn nếu renderer không cung cấp thông tin.

Với một nguồn điểm lý tưởng trong khoảng cách phù hợp mô hình, đóng góp giảm theo bình phương khoảng cách. Tuy vậy, không nên áp dụng `1/r²` lần nữa nếu API đèn đã làm suy giảm đó. Đèn định hướng được mô hình như nguồn ở xa, không dùng khoảng cách tới một vị trí đèn hữu hạn theo cùng cách.

### 9.2 IBL: cho bề mặt thấy môi trường để phản xạ

*Image-based lighting* sử dụng dữ liệu môi trường theo hướng để xấp xỉ ánh sáng tới. Trực giác:

- Diffuse cần tổng hợp đóng góp rộng trên nửa cầu.
- Specular cần thông tin hướng phản xạ và độ nhám.
- Bề mặt rất trơn cần giữ chi tiết hướng nhỏ; bề mặt nhám cần tích hợp vùng hướng rộng hơn.

Để dùng hiệu quả thời gian thực, một pipeline có thể tiền xử lý môi trường cho nhiều mức roughness và dùng bảng tra phần tích phân BRDF. Không phải chỉ lấy một cubemap mip bất kỳ là tự động đúng: kernel, mapping roughness và mô hình BRDF cần tương thích.

Reflection probe ở một vị trí chỉ xấp xỉ ánh sáng tại khu vực quanh nó. Đối tượng chuyển động, phản xạ gần và vật chắn mới có thể làm kết quả thiếu chính xác. Dùng IBL không có nghĩa là đã giải toàn bộ GI động.

### 9.3 AO không phải lớp sơn đen

AO có ích khi xấp xỉ việc các khe, góc nhận ít ánh sáng môi trường hơn. Nhưng một đèn trực tiếp chiếu vào khe không nhất thiết phải bị nhân tối bởi AO đã bake như thể nó bị chặn. Một bề mặt emissive cũng không cần bị tắt chỉ vì nằm trong hốc.

Để debug, thử tắt riêng AO, bóng trực tiếp và IBL. Nếu tất cả nằm chung một phép nhân màu cuối, việc biết ai đang gây tối trở nên khó khăn. Áp dụng occlusion cho diffuse gián tiếp và xử lý specular occlusion là các quyết định cần thiết kế riêng, không chỉ nối một kênh AO vào toàn bộ kết quả.

## 10. Ví dụ hoàn chỉnh: một điểm shading bằng JavaScript

### 10.1 Mục đích và giả định

Chương trình sau không vẽ quả cầu. Nó đánh giá một điểm có pháp tuyến xác định, in các giá trị và chạy kiểm tra tự động. Mục tiêu là làm lộ dữ liệu trung gian để kiểm tra mô hình trước khi đối mặt thêm với mesh, texture và driver GPU.

Quy ước:

- JavaScript chạy bằng Node.js có hỗ trợ `node:assert/strict`; không cần gói bên ngoài.
- Mọi màu vật liệu bên trong đều tuyến tính, trong `[0,1]`.
- `Eperp` là trọng số irradiance RGB của một chùm sáng định hướng trên mặt vuông góc với chùm. Nó đã đại diện đóng góp nguồn sáng tích phân theo hướng, **không** phải mẫu radiance tùy ý bị thiếu trọng số góc khối.
- Đóng góp trực tiếp là `BRDF * Eperp * NoL`; ánh sáng dùng đơn vị cảnh tương đối nhất quán, không phải phép đo màu/đèn đã hiệu chuẩn SI.
- Bề mặt một mặt; bỏ qua trường hợp hướng tới hoặc hướng nhìn nằm sau mặt.
- Roughness được chặn dưới ở `0.05` để tránh giới hạn gương lý tưởng trong demo số. Đây là quyết định của chương trình, không phải giới hạn vật lý của mọi vật liệu.
- Không có texture sampling, bóng, IBL, GI, truyền sáng hay bù đa tán xạ. Không dùng kết quả để kết luận renderer sản xuất đạt độ chính xác vật lý đầy đủ.

**Hợp đồng đầu vào–đầu ra:** trường hợp chính dùng `n = l = v = [0,0,1]`, base color tuyến tính `[0.5,0.1,0.03]`, roughness `0.4`, lần lượt metallic `0` và `1`, cùng `Eperp = [4,4,4]`. Chương trình xuất riêng F0, radiance HDR và mã hiển thị 8-bit; nhựa cho HDR xấp xỉ `[1.108514,0.619590,0.534028]`, rồi `[192,166,159]` sau chuỗi tạo ảnh đã chọn. Dòng `PASS checks: 10115` xác nhận các assertion của ví dụ hoàn tất; toàn bộ log chuẩn nằm ở mục 10.2 để đối chiếu đầu-cuối.

**Bốn quyết định thiết kế cần giữ khi chuyển sang nguyên mẫu:**

1. **Tách `evaluateBRDF`, `shadeDirect` và `toDisplay8`:** có thể kiểm tra tính thuận nghịch trước cosine, tính tuyến tính theo đèn trước tone mapping và mã hiển thị sau cùng. Gộp ba tầng sẽ làm một phép so đúng bị áp dụng nhầm đại lượng.
2. **Nhận base color tuyến tính một cách tường minh:** test số không phụ thuộc texture importer. Khi tích hợp texture, chỉ thêm giải mã tại ranh giới nhập dữ liệu, không đổi bản chất BRDF để bù lỗi màu.
3. **Dùng `Eperp` với nghĩa đã công bố:** phép nhân `BRDF × Eperp × NoL` có hợp đồng rõ thay vì gọi mọi RGB đầu vào là radiance. Nếu đổi sang đèn điểm hoặc lấy mẫu môi trường, phải thiết kế trọng số nguồn và tích phân tương ứng.
4. **Kiểm tra bất biến thay vì chỉ chốt một màu:** cùng một màu output có thể là kết quả của hai lỗi bù nhau. Test F0, diffuse kim loại, hướng sau mặt và hoán đổi hướng bóc tách những trách nhiệm độc lập.

**Các nhánh biên/lỗi của sản phẩm:**

| Đầu vào | Hành vi chủ đích | Vì sao không âm thầm sửa mọi thứ? |
|---|---|---|
| Roughness `0` hợp lệ | Đánh giá bằng sàn demo `0.05` | Giới hạn gương lý tưởng không phải một lobe hữu hạn thông thường; cần công bố xấp xỉ |
| Đèn hoặc camera sau mặt | Trả BRDF/đóng góp bằng 0 theo quy ước một mặt | Không đổi dấu cosine để vô tình biến thành vật liệu hai mặt |
| Vector `[0,0,0]`, metallic `2`, sRGB `NaN`, hoặc ánh sáng âm | Ném lỗi có kiểu rõ ràng, được test trong code | Clamp dữ liệu hỏng sẽ che nguyên nhân từ hệ nhập hoặc scene |
| Exposure gây overflow | Từ chối đầu ra thay vì xuất `NaN` | Lỗi cấu hình phải được phát hiện trước khi lượng tử hóa thành pixel |

Lưu phần code vào `pbr-point.cjs`, rồi chạy `node pbr-point.cjs` trong môi trường học tập của bạn:

```javascript
'use strict';
const assert = require('node:assert/strict');
const PI = Math.PI;
const MIN_ROUGHNESS = 0.05;
let checks = 0;

function check(condition, message) {
  checks++;
  assert.ok(condition, message);
}
function near(a, b, eps = 1e-10) {
  check(Math.abs(a - b) <= eps, `${a} != ${b}`);
}
function unitInterval(x, name) {
  if (!Number.isFinite(x) || x < 0 || x > 1) {
    throw new RangeError(`${name} must be finite and in [0, 1]`);
  }
  return x;
}
function vector3(a, name) {
  if (!Array.isArray(a) || a.length !== 3 ||
      !a.every(Number.isFinite)) {
    throw new TypeError(`${name} must contain three finite numbers`);
  }
  return a;
}
function color01(a, name) {
  vector3(a, name);
  return a.map((x, i) => unitInterval(x, `${name}[${i}]`));
}
function dot(a, b) {
  return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
}
function normalize(a) {
  vector3(a, 'direction');
  const len = Math.hypot(...a);
  if (!(len > 0) || !Number.isFinite(len)) {
    throw new RangeError('direction must have finite nonzero length');
  }
  return a.map(x => x / len);
}
function sat(x) {
  return Math.max(0, Math.min(1, x));
}
function add(a, b) {
  return a.map((x, i) => x + b[i]);
}
function scale(a, k) {
  return a.map(x => x * k);
}
function srgbToLinear(s) {
  unitInterval(s, 'sRGB');
  return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
}
function linearToSrgb(c) {
  unitInterval(c, 'display-linear');
  return c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055;
}
function material(baseColorLinear, metallic, roughness) {
  return {
    base: color01(baseColorLinear, 'baseColorLinear'),
    metallic: unitInterval(metallic, 'metallic'),
    roughness: unitInterval(roughness, 'roughness')
  };
}
function f0Of(m) {
  return m.base.map(c => 0.04 * (1 - m.metallic) + c * m.metallic);
}
function schlick(cosine, f0) {
  const t = (1 - sat(cosine)) ** 5;
  return f0.map(f => f + (1 - f) * t);
}
function ggxD(NoH, alpha) {
  const a2 = alpha * alpha;
  const q = NoH * NoH * (a2 - 1) + 1;
  return a2 / (PI * q * q);
}
function smithG1(c, alpha) {
  if (c <= 0) return 0;
  const a2 = alpha * alpha;
  return 2 * c / (c + Math.sqrt(a2 + (1 - a2) * c * c));
}
function evaluateBRDF(normal, lightDir, viewDir, m) {
  const n = normalize(normal);
  const l = normalize(lightDir);
  const v = normalize(viewDir);
  const NoL = sat(dot(n, l));
  const NoV = sat(dot(n, v));
  const f0 = f0Of(m);
  if (NoL === 0 || NoV === 0) {
    return { diffuse: [0, 0, 0], specular: [0, 0, 0],
             total: [0, 0, 0], f0, NoL };
  }
  const h = normalize(add(l, v));
  const NoH = sat(dot(n, h));
  const VoH = sat(dot(v, h));
  const r = Math.max(MIN_ROUGHNESS, m.roughness);
  const alpha = r * r;
  const F = schlick(VoH, f0);
  const D = ggxD(NoH, alpha);
  const G = smithG1(NoL, alpha) * smithG1(NoV, alpha);
  const specular = F.map(f => D * f * G / (4 * NoL * NoV));
  const diffuse = m.base.map((c, i) =>
    (1 - F[i]) * (1 - m.metallic) * c / PI);
  return { diffuse, specular, total: add(diffuse, specular), f0, NoL };
}
function shadeDirect(normal, lightDir, viewDir, m, Eperp) {
  vector3(Eperp, 'Eperp');
  if (Eperp.some(x => x < 0)) throw new RangeError('negative light');
  const b = evaluateBRDF(normal, lightDir, viewDir, m);
  return b.total.map((f, i) => f * Eperp[i] * b.NoL);
}
function toDisplay8(hdr, exposureStops = 0) {
  vector3(hdr, 'HDR');
  if (hdr.some(x => x < 0) || !Number.isFinite(exposureStops)) {
    throw new RangeError('invalid display input');
  }
  const gain = 2 ** exposureStops;
  const exposed = hdr.map(x => x * gain);
  if (!exposed.every(Number.isFinite)) {
    throw new RangeError('exposure overflow');
  }
  return exposed.map(x => {
    const mapped = x / (1 + x); // illustrative per-channel tone mapping
    return Math.round(255 * linearToSrgb(mapped));
  });
}
function lambertUniformEnvironment(rho, steps = 4096, divideByPi = true) {
  unitInterval(rho, 'rho');
  if (!Number.isInteger(steps) || steps < 1) throw new RangeError('steps');
  const brdf = divideByPi ? rho / PI : rho;
  let sum = 0;
  // mu = cos(theta), dOmega = dPhi * dMu.
  // With constant environment radiance 1, phi integrates to 2*PI.
  for (let i = 0; i < steps; i++) {
    const mu = (i + 0.5) / steps;
    sum += brdf * mu * (2 * PI / steps);
  }
  return sum;
}
function fmt(a) {
  return a.map(x => Number(x.toFixed(6))).join(', ');
}

const n = [0, 0, 1];
const front = [0, 0, 1];
const base = [0.5, 0.1, 0.03]; // Already linear; not an sRGB texel.
const plastic = material(base, 0, 0.4);
const metal = material(base, 1, 0.4);

// Conversion round trips over valid display values.
for (let i = 0; i <= 1000; i++) {
  const s = i / 1000;
  near(linearToSrgb(srgbToLinear(s)), s, 1e-7);
}
near(srgbToLinear(0.5), 0.21404114048223255);
near(schlick(1, [0.04, 0.04, 0.04])[0], 0.04);
near(schlick(0.5, [0.04, 0.04, 0.04])[0], 0.07);
near(schlick(0, [0.04, 0.04, 0.04])[0], 1);
for (let i = 0; i < 3; i++) {
  near(f0Of(plastic)[i], 0.04);
  near(f0Of(metal)[i], base[i]);
}
const metalB = evaluateBRDF(n, front, front, metal);
check(metalB.diffuse.every(x => x === 0), 'pure metal has no diffuse here');
const back = shadeDirect(n, [0, 0, -1], front, plastic, [4, 4, 4]);
check(back.every(x => x === 0), 'back-side light contributes zero');
const backView = evaluateBRDF(n, front, [0, 0, -1], plastic);
check(backView.total.every(x => x === 0), 'back-side view rejected');
const blackLight = shadeDirect(n, front, front, plastic, [0, 0, 0]);
check(blackLight.every(x => x === 0), 'no incoming light means no reflection');

// Reciprocity concerns BRDF, not the already-cosine-weighted output.
for (const metallic of [0, 0.35, 1]) {
  for (const roughness of [0, 0.1, 0.4, 0.8, 1]) {
    const m = material(base, metallic, roughness);
    for (let i = 0; i < 101; i++) {
      const l = normalize([0.1 + i * 0.03, -0.3, 0.02 + i / 100]);
      const v = normalize([-0.2, 0.1 + i * 0.02, 1]);
      const a = evaluateBRDF(n, l, v, m).total;
      const b = evaluateBRDF(n, v, l, m).total;
      for (let c = 0; c < 3; c++) {
        check(Number.isFinite(a[c]) && a[c] >= 0, 'finite nonnegative BRDF');
        near(a[c], b[c], 1e-8 * Math.max(1, a[c], b[c]));
      }
    }
  }
}
const narrow = evaluateBRDF(n, front, front, material(base, 0, 0.2));
const broad = evaluateBRDF(n, front, front, material(base, 0, 0.8));
check(narrow.specular[0] > broad.specular[0], 'normal-incidence peak changes');
const hdr = shadeDirect(n, front, front, plastic, [4, 4, 4]);
const hdrDouble = shadeDirect(n, front, front, plastic, [8, 8, 8]);
for (let c = 0; c < 3; c++) near(hdrDouble[c], 2 * hdr[c]);
near(lambertUniformEnvironment(0.7), 0.7, 1e-10);
near(lambertUniformEnvironment(0.7, 4096, false), 0.7 * PI, 1e-10);
assert.throws(() => normalize([0, 0, 0]), RangeError);
assert.throws(() => material(base, 2, 0.5), RangeError);
assert.throws(() => srgbToLinear(NaN), RangeError);
assert.throws(() => shadeDirect(n, front, front, plastic, [-1, 0, 0]), RangeError);
checks += 4;

console.log('sRGB 0.5 -> linear:', srgbToLinear(0.5).toFixed(6));
console.log('F0 plastic:', fmt(f0Of(plastic)));
console.log('F0 metal:  ', fmt(f0Of(metal)));
console.log('Plastic HDR:', fmt(hdr));
console.log('Plastic display8:', toDisplay8(hdr).join(', '));
console.log('Metal HDR:', fmt(shadeDirect(n, front, front, metal, [4, 4, 4])));
console.log('Lambert correct:', lambertUniformEnvironment(0.7).toFixed(6));
console.log('Lambert missing 1/pi:',
  lambertUniformEnvironment(0.7, 4096, false).toFixed(6));
console.log('PASS checks:', checks);
```

### 10.2 Đọc kết quả đúng tầng

Ở trường hợp nhìn và chiếu sáng vuông góc:

- `NoL = NoV = NoH = VoH = 1`.
- `r = 0.4`, nên `α = 0.16`, `α² = 0.0256`.
- `D = 1/(π·0.0256) ≈ 12.43398`, `G = 1`.
- Với nhựa, specular mỗi kênh xấp xỉ `12.43398·0.04/4 ≈ 0.12434`.
- Diffuse kênh đỏ là `0.96·0.5/π ≈ 0.15279`.
- Nhân `Eperp = 4` và `NoL = 1` cho radiance đỏ khoảng `1.108514`.

Vì thế kênh đỏ HDR lớn hơn 1 ở ví dụ không phải tự động sai. Chương trình giữ nó đến bước tạo ảnh. Nếu clamp HDR trước tone mapping, ta sẽ xóa bớt quan hệ cường độ cần quan sát.

Các dòng số làm mốc đối chiếu gồm:

```text
sRGB 0.5 -> linear: 0.214041
F0 plastic: 0.04, 0.04, 0.04
F0 metal:   0.5, 0.1, 0.03
Plastic HDR: 1.108514, 0.61959, 0.534028
Plastic display8: 192, 166, 159
Metal HDR: 6.21699, 1.243398, 0.373019
Lambert correct: 0.700000
Lambert missing 1/pi: 2.199115
PASS checks: 10115
```

Bộ kiểm tra có chủ ý tách **tính đúng của code theo mô hình đã chọn** khỏi **tính đầy đủ của mô hình**:

| Kiểm tra | Điều được xác nhận | Điều chưa được xác nhận |
|---|---|---|
| sRGB khứ hồi | Hai hàm chuyển đổi tương thích trong miền kiểm tra | Màn hình/texture importer đã hiệu chuẩn |
| F0 ở hai đầu metallic | Công thức pha tham số chạy như mô tả | Bộ số mô phỏng đúng một kim loại thật |
| Kim loại không diffuse | Đúng giới hạn của mô hình cơ bản | Mọi bề mặt có kim loại ngoài đời đều không có lớp sơn |
| Hoán đổi l và v | BRDF đối xứng trên các mẫu đã chọn | Toàn renderer có tính thuận nghịch ở mọi đường truyền |
| Nhân đôi ánh sáng | Phần chiếu sáng tuyến tính trước tone mapping | Giá trị pixel sau tone mapping cũng nhân đôi |
| Lambert trong môi trường đều | Chuẩn hóa `1/π` đúng với phép tích phân này | BRDF gộp GGX–diffuse được chứng minh bảo toàn mọi hướng |
| Đầu vào lỗi | Một số trường hợp lỗi bị từ chối rõ | Không thể có lỗi tích hợp khác |

Chưa có kiểm chứng bằng GPU, shader của engine, ảnh render hoặc thiết bị màn hình trong thí nghiệm số này. Để kết luận hình ảnh không nhấp nháy hoặc normal map không đảo chiều, phải có bài kiểm tra trực quan riêng.

### 10.3 Ba thay đổi để tự quan sát

1. Đổi hướng sáng thành `normalize([1,0,1])`, giữ camera cố định. Ghi cả diffuse và specular bằng `evaluateBRDF`; đừng chỉ ghi màu đã tone map.
2. Thử roughness `0.2`, `0.4`, `0.8` ở hai cấu hình: `l=v=n` và `l` lệch mạnh. Đừng đòi cùng một quan hệ tăng/giảm tại mọi cấu hình.
3. Đổi `exposureStops` từ `0` sang `1`. Giá trị trước tone mapping tăng gấp đôi, nhưng mã 8-bit không tăng gấp đôi vì hai bước phi tuyến phía sau.

Muốn chuyển sang shader, trước hết tái hiện cùng một điểm test bằng số thực của GPU và so sai số cho phép. Sau đó mới thêm từng nguồn phức tạp: nội suy pháp tuyến, texture, bóng và IBL. Cách thêm dần giúp biết lỗi đầu tiên xuất hiện ở khâu nào.

## 11. Quy trình dựng một cảnh kiểm tra vật liệu trong nguyên mẫu

### 11.1 Dựng một phòng thử nhỏ, không chỉ một screenshot đẹp

Dùng các hình học dễ so sánh:

- Một quả cầu để nhìn liên tục các góc phản xạ.
- Một mặt phẳng để phát hiện UV và normal map sai.
- Một khối có cạnh vát để phân biệt silhouette với chi tiết shading.
- Một tấm xám tham chiếu cố định để biết toàn cảnh bị thay ánh sáng hay riêng vật liệu bị thay.

Khóa những thứ không phải đối tượng thí nghiệm: camera, exposure, cân bằng trắng, môi trường, đèn và hậu kỳ. Nếu auto exposure tự thay đổi giữa hai lần chụp, việc so roughness dựa trên ảnh sẽ bị nhiễu.

Tạo lưới vật liệu với hàng là metallic `0`/`1`, cột là roughness `0.15`/`0.4`/`0.8`; giữ màu cơ sở tuyến tính cố định. Đây là dãy kiểm tra tác động tham số, không phải bảng phân loại tên vật liệu ngoài đời.

### 11.2 Đổi môi trường, không sửa vật liệu để bù ngay

Lần lượt xem cùng asset trong ba điều kiện:

1. Một đèn có vị trí và cường độ rõ ràng, môi trường tối để tách phản xạ trực tiếp.
2. Môi trường trung tính có cấu trúc sáng/tối để quan sát phản xạ.
3. Cảnh gameplay thật, có bóng, chuyển động camera và hậu kỳ.

Nếu kim loại trông đen ở điều kiện 1 nhưng hợp lý ở điều kiện 2, đó có thể là do không có ánh sáng tới phù hợp, không phải lỗi base color. Nếu mọi asset đều bạc màu ở cả ba điều kiện, ưu tiên kiểm tra pipeline màu và exposure.

### 11.3 Kiểm tra động thay vì chỉ đứng yên

Cho camera hoặc vật chuyển động chậm. Quan sát:

- Highlight có di chuyển liên tục hay vỡ thành chấm nhấp nháy?
- Chi tiết roughness và normal có biến mất ổn định theo khoảng cách không?
- Reflection probe có đổi đột ngột khi đi qua ranh giới khu vực?
- Vật liệu có trở nên sáng/tối bất thường ở góc xiên?
- Đường nối UV có lộ qua hướng phản xạ dù base color trông liền?

Một screenshot tĩnh có thể giấu specular aliasing, lỗi lọc mip hoặc thay probe đột ngột. Chỉ bật khử răng cưa rồi tuyên bố xong không đủ để biết nguyên nhân đã được xử lý.

## Lỗi thường gặp và cách sửa

Không dùng một triệu chứng để chốt ngay nguyên nhân. Giữ phép kiểm tra phân biệt trong bảng, chỉ áp dụng cách sửa sau khi đã cô lập khâu gây lỗi.

| Triệu chứng / cách làm sai | Nguyên nhân và hệ quả cần kiểm tra | Phép kiểm tra phân biệt | Cách sửa cụ thể |
|---|---|---|---|
| Mọi vật liệu đều sáng bệt | Giải mã màu, exposure hoặc tone mapping sai làm mất quan hệ sáng tối | So số trước/sau chuyển màu; khóa exposure | Đảm bảo texture màu được giải mã đúng một lần, cộng đèn trong tuyến tính và dùng một chuỗi đầu ra nhất quán; không giảm mọi base color để bù |
| Nhựa nhìn như kim loại | Metallic map hoặc kênh đóng gói sai làm diffuse bị triệt và specular đổi màu | Ép metallic về 0, xem riêng từng kênh | Gán lại slot theo tài liệu định dạng; với glTF, đọc metallic ở B, roughness ở G và không giải mã sRGB cho map dữ liệu |
| Kim loại gần đen | Thiếu môi trường/nguồn để phản xạ hoặc base color quá tối; tăng ambient tùy tiện che thiếu sáng | Dùng môi trường thử trung tính có vùng sáng lớn | Nếu phản xạ trở lại, sửa ánh sáng/probe phù hợp cảnh; nếu chưa, kiểm tra base color tuyến tính với tham chiếu tin cậy trước khi chỉnh |
| Mặt bóng thành mờ hoặc ngược lại | Nhầm smoothness–roughness hoặc giải mã sRGB làm thay lobe phản xạ | Thử giá trị hằng 0.2 và 0.8; tắt map | Chuyển đổi đúng định nghĩa của công cụ nguồn, đặt map dữ liệu ở chế độ tuyến tính và chỉ remap roughness một lần theo hợp đồng shader |
| Gờ normal bị lõm | Sai trục/green channel hoặc tangent frame khiến hướng sáng trên gờ đảo | Dùng normal phẳng rồi map kiểm tra hướng chuẩn | Thống nhất tangent basis, quy ước map và UV; chỉ đảo kênh có bằng chứng lệch quy ước, không đảo ngẫu nhiên cả map |
| Vệt sáng bám texture khi xoay đèn | Highlight bake trong base color bị coi là thuộc tính vật liệu | Xem base color dưới unlit, kiểm tra ảnh nguồn | Loại chiếu sáng phụ thuộc cảnh khỏi asset nguồn, giữ phản xạ ở shader; không làm mờ roughness để giấu vệt |
| Hốc đen ngay cả khi đèn soi vào | AO bị nhân vào mọi ánh sáng làm tắt cả đóng góp không bị che | Tắt AO rồi tách đóng góp trực tiếp/gián tiếp | Áp AO vào thành phần gián tiếp phù hợp thiết kế, giữ bóng trực tiếp và emissive riêng; xử lý specular occlusion theo renderer |
| Specular chấm sáng nhấp nháy | Normal/roughness tần số cao và lọc không phù hợp gây aliasing khi chuyển động | So khoảng cách, mip và normal phẳng | Dùng lọc/mip, LOD vật liệu hoặc biện pháp lọc specular mà renderer hỗ trợ; xác minh bằng video cùng quỹ đạo thay vì chỉ tăng AA |
| Một số pixel vô cực/NaN | Vector không hợp lệ, mẫu số sát 0 hoặc giới hạn gương không được xử lý làm hỏng pass sau | Bật kiểm tra số hữu hạn và log đầu vào | Từ chối vector rỗng/không hữu hạn, chuẩn hóa hướng, loại hướng sau mặt trước phép chia và công bố nhánh roughness rất thấp; không clamp màu cuối để che NaN |
| Asset khác nhau giữa công cụ | Khác môi trường, quản lý màu, mô hình hoặc import làm phép so không cùng điều kiện | Đưa về cùng scene test và kiểm tra từng slot | Đồng nhất ánh sáng, camera, exposure, texture encoding và quy ước kênh trước; ghi lại khác biệt BRDF còn lại thay vì đòi hai renderer trùng pixel |

Không sửa tất cả bằng một hằng số `ambient = 0.2`. Hằng số đó có thể làm ảnh dễ nhìn hơn nhưng che mất các lỗi khác nhau và khiến vật liệu khó chuyển sang cảnh mới. Trong nguyên mẫu, một ambient đơn giản có thể được dùng có chủ đích; hãy ghi rõ nó là xấp xỉ chiếu sáng, không phải thuộc tính vật liệu.

### Một ca chẩn đoán mẫu

**Hiện tượng:** khóa kim loại trên hộp trông đen, nhưng nhựa đỏ vẫn rõ hình khối.

**Dữ kiện:** cả hai dùng cùng shader; metallic của khóa bằng 1; không có IBL; một đèn nhỏ ở phía bên trái.

**Suy luận:** diffuse của nhựa nhận ánh sáng trên vùng rộng. Khóa chỉ có specular trong mô hình, nên phần lớn góc nhìn không bắt được nguồn sáng nhỏ. Chưa có bằng chứng cần tăng base color đến trắng.

**Thử có kiểm soát:** giữ material, thêm môi trường thử có vùng sáng lớn hoặc một tấm nguồn sáng diện tích nếu renderer hỗ trợ. Nếu hình dạng khóa hiện ra qua phản xạ, vấn đề nằm ở điều kiện chiếu sáng/nguồn phản xạ. Sau đó thiết kế ánh sáng gameplay sao cho người chơi vẫn đọc được vật quan trọng, thay vì phá vật liệu để giấu thiếu sáng.

## 12. Chọn mức phức tạp phù hợp ngân sách trò chơi

PBR là mục tiêu về tính nhất quán, không phải yêu cầu mọi bề mặt chạy mô hình đắt nhất. Với một nguyên mẫu, giá trị lớn nhất thường đến từ quy ước asset rõ, pipeline màu đúng và ánh sáng kiểm tra ổn định.

### 12.1 Những chi phí cần phân biệt

| Thành phần | Chi phí có thể phát sinh | Cách quyết định hợp lý |
|---|---|---|
| BRDF và số đèn | Tính toán mỗi pixel, lặp qua đèn | Đo tại độ phân giải và cảnh đại diện |
| Texture | Băng thông, bộ nhớ, lọc và cache | Chỉ thêm map khi thay đổi hình ảnh đáng kể |
| Bóng | Render thêm góc nhìn hoặc truy tia | Ưu tiên nguồn sáng/bề mặt quan trọng |
| IBL/probe | Bộ nhớ, tiền xử lý, cập nhật probe | Phân biệt cảnh tĩnh với đối tượng động |
| Lớp vật liệu | Nhiều lobe phản xạ, thêm sampling | Không dùng clearcoat cho mọi vật theo mặc định |
| Trong suốt | Sắp xếp, overdraw và giới hạn truyền sáng | Tách khỏi vật liệu đục khi lập ngân sách |

Đóng gói AO, roughness và metallic có thể giảm số texture cần quản lý/lấy mẫu nếu chúng dùng chung UV và yêu cầu phù hợp. Nhưng không phải miễn phí: khác độ phân giải mong muốn, kiểu nén hoặc tần số thay đổi có thể làm phương án dùng chung kém hiệu quả. Cần đo trên nền tảng mục tiêu thay vì chỉ đếm tên file.

### 12.2 LOD của vật liệu cũng quan trọng

Khi vật ở xa, một vết xước nhỏ hơn pixel không nên gây một đốm lóe ngẫu nhiên. Lọc màu đúng vẫn chưa đủ giải quyết mọi aliasing specular do normal map tạo ra. Có thể cần phương pháp lọc/điều chỉnh roughness dựa trên biến thiên pháp tuyến và chiến lược LOD của renderer.

Đừng hạ roughness toàn bộ vật liệu để “trông nét” trong một ảnh gần rồi bỏ qua chuyển động ở xa. Đánh đổi độ sắc phản xạ lấy độ ổn định có thể làm trải nghiệm chơi tốt hơn, đặc biệt khi người chơi xoay camera nhanh.

Một cách đo có ý nghĩa là ghi cả thời gian GPU của pass, mức sử dụng bộ nhớ và video chuyển động ở cảnh đại diện. FPS trung bình của cảnh rỗng không đủ để kết luận lựa chọn vật liệu phù hợp.

## 13. Khi metallic–roughness cơ bản chưa đủ

| Loại bề mặt/hiệu ứng | Điều mô hình cơ bản bỏ sót | Hướng mở rộng |
|---|---|---|
| Sơn bóng hoặc vecni phủ nền | Có lớp phản xạ ngoài tách với nền | Clearcoat/layered material |
| Kim loại xước có hướng | Phản xạ thay đổi theo hướng sợi/xước | Anisotropic BRDF và hướng tangent |
| Da, sáp | Ánh sáng đi vào rồi ra ở vị trí khác | Subsurface scattering |
| Vải, nhung | Phản xạ sợi và phần sáng ở góc xiên | Mô hình vải/sheen thích hợp |
| Kính, chất lỏng | Truyền, khúc xạ, hấp thụ theo chiều dày | Transmission, volume, IOR |
| Màng mỏng đổi màu | Hiệu ứng bước sóng/giao thoa | Mô hình iridescence |

Bề mặt một chiếc xe sơn không đơn giản là “metallic = 0.7” chỉ vì thân xe làm bằng kim loại. Ánh sáng tương tác với lớp ở ngoài và những lớp bên dưới. Một lớp phủ trong suốt có thể tạo lobe specular riêng, còn nền có tính chất khác. glTF có mở rộng clearcoat để mô tả kiểu phân lớp này thay vì bắt metallic cơ bản gánh mọi hiệu ứng. [Nguồn: Khronos, KHR_materials_clearcoat](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_materials_clearcoat/README.md).

Mở rộng không chỉ là cộng thêm một highlight. Lớp trên phản xạ và làm suy giảm ánh sáng đi đến/đi ra lớp dưới, nên cần xử lý phân chia năng lượng tương ứng. Nếu engine hỗ trợ mô hình đã được thiết kế sẵn, nên dùng nó thay vì tự cộng hai vật liệu đầy đủ rồi clamp.

Tương tự, alpha thấp làm vật nhìn xuyên qua không đồng nghĩa với kính có khúc xạ và hấp thụ đúng. Cần xác định hiệu ứng thật sự cần cho gameplay, rồi chọn mô hình và kỹ thuật có khả năng biểu diễn nó.

## Bài thực hành

Hãy làm đề trước khi mở phần tự đối chiếu. Các bài tập dùng đúng giả định đơn giản của bài, không yêu cầu dữ liệu vật liệu thật.

### Bài 1 — Cơ bản: phân loại lỗi

Một texture base color chứa cả bóng đổ của cây lên mặt hộp. Sau khi mang hộp vào phòng, bóng cây vẫn ở nguyên trên hộp. Bạn nên sửa metallic, roughness, ánh sáng hay asset đầu vào? Giải thích vì sao.

### Bài 2 — Cơ bản: tính F0 theo metallic

Cho base color tuyến tính `C = (0.3, 0.6, 0.8)`. Tính F0 của mô hình trong bài tại `m = 0`, `m = 1` và `m = 0.5`. Giá trị `m = 0.5` có chứng minh vật là một loại kim loại thuần “nửa mạnh” không?

### Bài 3 — Vận dụng: chuẩn hóa Lambert

Cho một môi trường có radiance đều `L = 2` trên nửa cầu và vật Lambert `ρ = 0.6`. Không có tự phát sáng. Tính `L_o`. Nếu quên chia `π` trong BRDF, kết quả sai là bao nhiêu?

### Bài 4 — Vận dụng: tránh nhầm sRGB với dữ liệu

Một texel base color có mỗi kênh mã sRGB bằng `0.5`. Một texel roughness có giá trị dữ liệu `0.5`. Giá trị nào phải giải mã trước khi dùng? Nếu giải mã cả roughness như sRGB, bề mặt sẽ có xu hướng trơn hơn hay nhám hơn trong mô hình này?

### Bài 5 — Xử lý biên: thiết kế kiểm tra phần mềm

Bạn được giao kiểm tra một hàm `evaluateBRDF(n,l,v,material)` trả diffuse, specular và tổng BRDF, dùng GGX–Schlick một mặt; vật liệu có base color tuyến tính trong `[0,1]`, metallic/roughness trong `[0,1]`, roughness được chặn dưới `0.05`. Hãy lập bảng ít nhất bốn bất biến khác nhau, mỗi hàng có cấu hình đầu vào và điều kiện phải đạt; thêm một trường hợp đầu vào hỏng cần từ chối. Nêu rõ vì sao phép thử “mọi giá trị BRDF nhỏ hơn hoặc bằng 1” không phải một bất biến đúng.

### Bài 6 — Thiết kế: lập phép thử tích hợp

Một vật liệu nhìn đúng khi camera đứng yên nhưng phản xạ nhấp nháy ở xa. Hãy đề xuất một phép thử thay đổi từng yếu tố, tối thiểu gồm normal map, roughness, khoảng cách và khử răng cưa. Điều gì vẫn không thể kết luận từ việc chạy chương trình Node.js trong bài?

### Bài 7 — Tổng hợp: năng lượng và tone mapping

Xét vật liệu có base color tuyến tính `[0.5,0.1,0.03]`, metallic `0`, roughness `0.4`; `n=l=v=[0,0,1]`, `Eperp=[4,4,4]`. Renderer tính `hdr = BRDF × Eperp × NoL`, sau đó nhân exposure, dùng tone mapping `x/(1+x)`, mã hóa sRGB và làm tròn 8-bit. Giữ nguyên mọi tham số trừ việc nhân `Eperp` gấp đôi. Hãy dự đoán và giải thích:

1. `hdr` mới so với cũ.
2. Mã `display8` mới có bắt buộc gấp đôi không?
3. Nếu đã clamp `hdr` trước khi nhân exposure, thông tin gì có thể bị mất?

<details>
<summary>Tự đối chiếu sau khi làm bài</summary>

**Bài 1:** Lỗi nằm ở asset base color đã chứa chiếu sáng phụ thuộc cảnh. Cần tách/xử lý dữ liệu đó để base color biểu diễn đặc tính vật liệu thay vì bóng cây. Đổi roughness chỉ thay phân bố phản xạ, không xóa có nguyên tắc bóng đã vẽ vào texture. Nếu cố chiếu đèn bù, bóng giả vẫn đi theo vật và sẽ sai ở điều kiện khác.

**Bài 2:** Với `m = 0`, `F0 = (0.04, 0.04, 0.04)`. Với `m = 1`, `F0 = (0.3, 0.6, 0.8)`. Với `m = 0.5`, lấy trung bình từng kênh cho `(0.17, 0.32, 0.42)`. Giá trị giữa mô tả pha trộn của tham số hóa, không tự chứng minh một vật chất thuần có tính chất quang học như vậy.

**Bài 3:** `L_o = ρL = 1.2`. Nếu thiếu `1/π`, nhận `ρLπ = 1.2π ≈ 3.769911`. `L_o = 1.2` ở trường hợp đúng không vi phạm vì radiance môi trường đầu vào đã bằng 2; không nên dùng mốc 1 của định dạng ảnh để thay thế kiểm tra năng lượng.

**Bài 4:** Giải mã base color thành khoảng `0.214041` mỗi kênh. Roughness giữ `0.5` vì đó là dữ liệu tuyến tính theo quy ước. Giải mã nhầm nó thành `0.214041` làm roughness thấp hơn và `α = r²` giảm từ `0.25` xuống khoảng `0.0458146`; phản xạ trở nên tập trung hơn. Tránh kết luận mọi pixel đều sáng hơn vì hình dạng lobe mới quyết định pixel nào nhận đóng góp.

**Bài 5:** Một bảng test đạt yêu cầu có thể gồm:

| Cấu hình đầu vào độc lập | Điều kiện phải đạt và lý do |
|---|---|
| `n=v=[0,0,1]`, `l=[0,0,-1]`, material hợp lệ | Tổng BRDF bằng 0 do hướng sáng sau mặt |
| `n=[0,0,1]`, `l=[1,0,1]`, `v=[0,1,1]`, roughness `0.4` | Đổi chỗ `l,v` giữ tổng BRDF trong sai số; kiểm tra thuận nghịch trước khi nhân cosine |
| Base `[0.3,0.6,0.8]`, metallic `1`, hai hướng phía trước | Diffuse bằng 0 theo mô hình kim loại cơ bản |
| Cùng base trên, lần lượt metallic `0` và `1` | F0 lần lượt là `[0.04,0.04,0.04]` và base; kiểm tra pha tham số |
| `n=l=v=[0,0,1]`, roughness `0` và `0.05` | Kết quả hữu hạn, không âm và bằng nhau do cùng sàn roughness của demo |
| Bất kỳ material hợp lệ, `n=[0,0,0]` | Từ chối rõ vì không thể chuẩn hóa vector không có hướng |

BRDF là mật độ theo hướng nên đỉnh có thể lớn hơn 1. Muốn xét bảo toàn năng lượng phải tích phân có cosine và dùng phép kiểm tra hội tụ thích hợp; các test điểm trên chưa thay thế phép tích phân đó.

**Bài 6:** Khóa camera/exposure/đèn cho một chuỗi lặp lại; so normal gốc với normal phẳng; thử roughness hằng vừa phải; đưa vật qua cùng các khoảng cách; bật/tắt phương pháp AA trong cùng điều kiện. Ghi video và thời gian GPU, không chỉ so ảnh tĩnh. Nếu normal phẳng làm hết nhấp nháy, đó là bằng chứng biến thiên normal góp phần gây aliasing, chưa xác định duy nhất thuật toán sửa. Demo CPU không kiểm tra sampling texture, mip, shader precision, lịch sử temporal hay renderer thực.

**Bài 7:** Trước các bước tạo ảnh phi tuyến, phản xạ trực tiếp tăng đúng gấp đôi theo mô hình vì chỉ đổi cường độ nguồn sáng. `display8` không bắt buộc gấp đôi do tone mapping, mã hóa và làm tròn. Clamp trước có thể làm nhiều giá trị HDR khác nhau cùng thành 1, mất quan hệ cường độ và chi tiết vùng sáng; giảm exposure sau đó không khôi phục được thông tin đã bị xóa.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao bật ray tracing không tự bảo đảm vật liệu là PBR đúng?
2. `NoL` và roughness cùng làm thay đổi vùng sáng; chúng mô tả hai điều gì khác nhau?
3. Khi kiểm tra tính thuận nghịch, vì sao so BRDF thay vì so màu đã nhân cosine và tone mapping?
4. Bề mặt nhựa có cần phản xạ specular không, và Fresnel làm phản xạ thay đổi theo góc nào trong mô hình vi diện?
5. IBL và AO có thay thế toàn bộ GI và shadow map không? Nêu giới hạn riêng của mỗi thứ.
6. Tone mapping và mã hóa sRGB khác nhau ở mục đích nào? Vì sao đổi thứ tự có thể làm sai ảnh?

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Ray tracing là cách tìm giao điểm và đường truyền; BRDF, quy ước texture, năng lượng và pipeline màu vẫn có thể sai. PBR nói về mô hình vật liệu/ánh sáng có nguyên tắc, không phải tên thuật toán xác định bề mặt được nhìn thấy.
2. `NoL` là cosine hình học giữa pháp tuyến bề mặt và hướng tới đèn, điều chỉnh lượng ánh sáng tới trên một diện tích. Roughness mô tả phân bố hướng vi diện và hình dạng lobe phản xạ; tăng roughness không tương đương xoay bề mặt khỏi đèn.
3. Thuận nghịch là thuộc tính của chính `f_r(l,v)`. Cosine của hướng tới thường khác cosine của hướng nhìn, còn tone mapping là phi tuyến; đưa chúng vào phép so sẽ kiểm tra thêm những khâu không có điều kiện đối xứng đó.
4. Có: điện môi vẫn phản xạ tại mặt phân cách, dù metallic bằng 0. Trong Schlick của lobe vi diện ở bài, góc được tính giữa `v` và `h`; dùng tùy tiện góc với pháp tuyến lớn `n` sẽ đổi mô hình, không chỉ đổi ký hiệu.
5. Không. IBL xấp xỉ ánh sáng tới theo hướng từ dữ liệu môi trường/probe, có giới hạn về vị trí và vật động; nó không giải mọi tương tác ánh sáng trong cảnh. AO xấp xỉ che khuất môi trường, không quyết định mọi bóng của từng đèn; cần thông tin che khuất trực tiếp riêng.
6. Tone mapping đưa phạm vi sáng cảnh HDR vào phạm vi đầu ra; mã hóa sRGB biểu diễn tín hiệu tuyến tính đầu ra bằng mã phi tuyến. Theo chuỗi của demo, tone map rồi mã hóa một lần; đưa mã sRGB vào phép cộng đèn hay tone map như radiance sẽ xử lý nhầm đại lượng và không thể sửa chỉ bằng exposure.

</details>

## Checklist trước khi xuất bản

- [ ] Xem base color dưới unlit và xác nhận không còn highlight hoặc bóng phụ thuộc cảnh đã vẽ sẵn.
- [ ] Ghi rõ base color đầu vào là sRGB hay tuyến tính; đối chiếu importer để xác nhận chỉ giải mã đúng một lần.
- [ ] Kiểm tra riêng từng kênh map dữ liệu với quy ước nguồn; xác nhận roughness/metallic/AO không qua giải mã sRGB.
- [ ] Kiểm tra `n`, `l`, `v` cùng hệ tọa độ, có độ dài đơn vị trong sai số đã chọn và đúng quy ước dấu.
- [ ] Đối chiếu metallic với lớp bề mặt nhìn thấy; vùng sơn phủ không bị gán kim loại chỉ vì vật nền là kim loại.
- [ ] Ghi lại chiều roughness/smoothness, remap, sàn số và cách lọc; thử hai giá trị hằng để xác nhận hành vi đúng chiều.
- [ ] Xem vật trong môi trường thử có cấu trúc sáng/tối; xác nhận kim loại có nguồn để phản xạ trước khi sửa màu.
- [ ] Bật/tắt riêng bóng trực tiếp, AO và chiếu sáng gián tiếp để xác nhận mỗi thành phần tác động đúng phạm vi.
- [ ] Kiểm tra số HDR trước tone mapping; không có clamp sớm nhằm giấu lỗi hoặc xóa chênh lệch cường độ.
- [ ] Khóa exposure, camera và hậu kỳ khi so các biến thể; ghi cùng thiết lập với ảnh/video đối chiếu.
- [ ] Xem vật ở nhiều góc, khoảng cách và khi chuyển động; ghi lại kết quả kiểm tra nhấp nháy, đường nối UV và đổi probe.
- [ ] Ghi thời gian GPU và bộ nhớ ở cảnh đại diện trên nền tảng mục tiêu, không chỉ FPS của cảnh rỗng.
- [ ] Ghi giới hạn mô hình đang dùng và chỉ rõ bề mặt nào cần lớp phủ, truyền sáng hoặc SSS thay vì ép metallic–roughness cơ bản.

## Tóm tắt và hướng đọc tiếp

PBR không phải một texture pack hay một công thức duy nhất. Nó là cách tổ chức mô hình để vật liệu phản ứng với ánh sáng theo nguyên tắc rõ ràng. BRDF mô tả phân bố phản xạ; bảo toàn năng lượng xét tổng phân bố chứ không chỉ một giá trị pixel. Fresnel làm phản xạ phụ thuộc góc, còn roughness mô tả vi cấu trúc ảnh hưởng phân bố hướng. Metallic–roughness là một quy trình hữu ích cho nhiều bề mặt đục, không bao phủ mọi vật liệu.

Trong công việc phát triển trò chơi, ba thói quen mang lại lợi ích trực tiếp: giữ quy ước dữ liệu nhất quán, debug theo từng tầng và đánh giá trong nhiều điều kiện sáng. Một vật liệu trông đẹp nhờ bù lỗi ở duy nhất một góc camera thường khó tái sử dụng hơn một vật liệu đơn giản nhưng được thiết lập đúng.

## Tài liệu tham khảo

Các liên kết dưới đây dùng để tra mô hình và quy ước, không hàm ý mọi công thức demo trùng hoàn toàn với mọi renderer:

1. [PBRT 4e — Surface Reflection](https://pbr-book.org/4ed/Radiometry,_Spectra,_and_Color/Surface_Reflection): định nghĩa BRDF, BTDF và những giới hạn của phản xạ cục bộ.
2. [PBRT 4e — The Light Transport Equation](https://pbr-book.org/4ed/Light_Transport_I_Surface_Reflection/The_Light_Transport_Equation): quan hệ giữa ánh sáng tới, phát xạ và tương tác toàn cảnh.
3. [PBRT 4e — Diffuse Reflection](https://pbr-book.org/4ed/Reflection_Models/Diffuse_Reflection): mô hình diffuse và cơ sở cho việc chuẩn hóa.
4. [PBRT 4e — Specular Reflection and Transmission](https://pbr-book.org/4ed/Reflection_Models/Specular_Reflection_and_Transmission): Fresnel và mặt phân cách quang học.
5. [PBRT 4e — Roughness Using Microfacet Theory](https://pbr-book.org/4ed/Reflection_Models/Roughness_Using_Microfacet_Theory): mô hình vi diện và các hiệu ứng hình học liên quan.
6. [Filament — Physically Based Rendering](https://google.github.io/filament/main/filament.html): ví dụ thiết kế hệ dựng hình PBR thời gian thực và những đánh đổi của mô hình.
7. [Filament — Materials Guide](https://google.github.io/filament/main/materials.html): ý nghĩa các thuộc tính vật liệu trong một triển khai cụ thể.
8. [Khronos — glTF 2.0 Specification, Materials](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#materials): quy ước trao đổi dữ liệu metallic–roughness và các texture.
9. [W3C — CSS Color 4, Color Conversion Code](https://www.w3.org/TR/css-color-4/#color-conversion-code): tham khảo hàm chuyển đổi sRGB/tuyến tính; không thay toàn bộ hệ quản lý màu của engine.
10. [Khronos — KHR_materials_clearcoat](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_materials_clearcoat/README.md): ví dụ về mở rộng mô hình lớp phủ ngoài metallic–roughness cơ bản.
