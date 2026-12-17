# Mô hình lưới, đỉnh, tam giác và pháp tuyến

> **Trọng tâm bài học:** Biểu diễn bề mặt trò chơi bằng bản ghi đỉnh và tam giác, rồi kiểm chứng hướng mặt cùng pháp tuyến trước khi đưa vào engine. **Nguyên tắc cốt lõi:** Vị trí, kết nối có thứ tự và hướng dùng để tô sáng là ba lớp dữ liệu khác nhau; sửa đúng lớp gây lỗi thay vì dùng vật liệu hai mặt hoặc làm trơn để che lỗi hình học.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt vị trí hình học, bản ghi đỉnh, cạnh, tam giác và mesh; đếm đúng phần tử của một triangle list.
- Tính pháp tuyến mặt bằng tích có hướng, diện tích tam giác và phát hiện trường hợp suy biến trước khi chuẩn hóa.
- Giải thích và lựa chọn việc tách đỉnh tại cạnh sắc hoặc đường nối UV, không gộp chỉ theo tọa độ.
- Phân biệt winding với normal tô sáng và chẩn đoán riêng lỗi mất mặt, cạnh tròn hoặc đường nối ánh sáng.
- Tạo lưới mặt dốc và hộp bằng JavaScript; kiểm chứng chỉ số, thuộc tính, diện tích và số byte bộ đệm bằng ca thử cụ thể.
- Kiểm chứng normal sau scale không đều và chính sách bù phản chiếu; tách kết quả kiểm thử dữ liệu khỏi nghiệm thu hiển thị trong engine.

## 1. Bài toán: một khối hộp có tám góc nhưng vì sao lại có 24 đỉnh?

Trong nguyên mẫu trò chơi, một bậc thềm có thể chỉ là khối hộp. Nhân vật cần nhìn thấy mặt trên để biết chỗ đáp xuống; người thiết kế cần phân biệt cạnh sắc với mặt cong. Tuy nhiên, cùng một khối hộp có thể được hiển thị với cạnh sắc rõ ràng, trông tròn như đồ chơi, hoặc mất hẳn một mặt khi xoay camera. Hình dạng bao ngoài chưa giải thích hết những khác biệt đó.

Để chẩn đoán, cần tách ba lớp dữ liệu:

1. **Vị trí và kết nối** quyết định bề mặt hình học nằm ở đâu.
2. **Thứ tự đỉnh của tam giác** quyết định hướng mặt theo quy ước của bộ dựng hình.
3. **Pháp tuyến dùng để tô sáng** quyết định bề mặt phản ứng với ánh sáng theo hướng nào.

Một góc hình học có thể cần nhiều bản ghi đỉnh vì các mặt gặp tại đó không dùng cùng pháp tuyến hoặc cùng tọa độ ảnh. Vì vậy, “đếm góc bằng mắt” không phải cách đáng tin để dự đoán số đỉnh trong bộ đệm đồ họa.

Bài này thuộc phạm vi xây dựng nguyên mẫu trò chơi: đọc và tạo lưới đơn giản, giữ bề mặt dễ nhận biết, phát hiện lỗi dữ liệu trước khi đưa vào engine. Không cần tự viết một bộ dựng hình hoàn chỉnh, không học tạo vật liệu PBR chuyên sâu và không thay thế bài toán lưới va chạm.

### 1.1. Kiến thức và quy ước

Bạn cần biết mảng, vòng lặp, hàm JavaScript, vector ba chiều, tích vô hướng và khái niệm không gian local/world. Phần tích có hướng được nhắc lại trong bài.

Các phép tính mẫu dùng hệ trục tay phải, tọa độ local, đơn vị quy ước là mét. Mảng vị trí lưu `[x, y, z]`. Chỉ số bắt đầu từ `0`. Khi tính pháp tuyến hình học, luôn dùng `(B - A) × (C - A)`. Đổi thứ tự tích có hướng sẽ đổi dấu kết quả.

Không suy ra quy ước mặt trước của mọi engine chỉ từ những quy ước toán học này. Ví dụ mặt phẳng XY của bài có người quan sát ở phía `+Z`, nhìn về gốc; thứ tự ngược chiều kim đồng hồ trong cách nhìn đó tương ứng pháp tuyến `+Z`. Mặt dốc trong chương trình lại nằm chủ yếu trên mặt phẳng XZ và hướng lên `+Y`.

## 2. Mesh là dữ liệu bề mặt, không phải toàn bộ đối tượng trò chơi

**Mesh**, hay mô hình lưới, biểu diễn một bề mặt rời rạc bằng các phần tử nhỏ. Trong bài này, phần tử là tam giác. Mesh thường chứa vị trí đỉnh, thuộc tính đỉnh và cách kết nối chúng thành tam giác. Một đối tượng được đặt trong màn chơi còn có thể có transform, vật liệu, hành vi, bộ phát âm thanh và thành phần va chạm.

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| Vị trí hình học | Điểm này ở đâu? | `[1, 0, -1]` trong local space |
| Bản ghi đỉnh để dựng hình | Tại điểm này cần những thuộc tính nào? | Vị trí, pháp tuyến, UV |
| Cạnh | Hai đầu mút nào nối với nhau? | Cạnh giữa chỉ số `0` và `1` |
| Tam giác | Ba bản ghi nào tạo thành một mặt nhỏ? | Bộ chỉ số `[0, 1, 2]` |
| Mesh | Tập dữ liệu hình học nào được dùng chung? | Lưới bậc thềm |
| Vật liệu | Tô bề mặt đó thế nào? | Màu đá, độ nhám |
| Đối tượng trong cảnh | Mesh nào ở vị trí nào? | Ba bậc thềm dùng cùng mesh |
| Hình dạng va chạm | Đối tượng vật lý va vào vùng nào? | Hộp va chạm đơn giản |

Một mesh không nhất thiết kín. Tấm biển, mặt đất một lớp và lá cây có thể có biên hở có chủ ý. Ngược lại, lưới vỏ của một vật thể đặc thường cần tính nhất quán chặt hơn. Không được coi mọi cạnh hở là lỗi mà chưa biết mục đích của tài sản.

Hai đối tượng có thể tham chiếu cùng dữ liệu mesh nhưng dùng transform khác nhau. Sửa trực tiếp dữ liệu dùng chung có thể làm cả hai thay đổi; đổi transform của một đối tượng không đồng nghĩa đã sửa các vị trí gốc trong mesh.

### 2.1. Luồng dữ liệu tối thiểu

```mermaid
flowchart LR
    P["Vị trí và thuộc tính đỉnh"] --> T["Lắp tam giác theo chỉ số"]
    I["Danh sách chỉ số"] --> T
    T --> X["Biến đổi sang không gian quan sát"]
    X --> C["Phân loại mặt trước và mặt sau"]
    C --> R["Raster hóa: tạo fragment"]
    N["Pháp tuyến tô sáng"] --> S["Tính màu với vật liệu và ánh sáng"]
    R --> S
    S --> O["Ảnh trên màn hình"]
```

Sơ đồ lược bỏ nhiều công đoạn như clipping và kiểm tra độ sâu để tập trung vào dữ liệu của bài. Nó cho thấy hai đường xử lý khác nhau: kết nối tam giác quyết định bề mặt được đưa vào dựng hình; pháp tuyến góp phần quyết định màu bề mặt.

## 3. Một đỉnh không chỉ có vị trí

Một bản ghi đỉnh có thể được hình dung như sau:

```text
vertex = {
  position: [x, y, z],
  normal:   [nx, ny, nz],
  uv:       [u, v]
}
```

Trong nhiều API, các thuộc tính được lưu thành những mảng song song thay vì từng object. Khi đó, `positions[i]`, `normals[i]` và `uvs[i]` vẫn cùng mô tả **một bản ghi đỉnh có chỉ số i**. Chỉ số `i` không thể chọn vị trí ở dòng này nhưng tự chọn pháp tuyến ở dòng khác.

Tài liệu chính thức của Three.js nhấn mạnh rằng một đỉnh là tổ hợp thuộc tính. Nếu một thuộc tính cần giá trị khác thì phải dùng bản ghi đỉnh khác trong biểu diễn đó. Đây là nguyên nhân cần tách đỉnh tại cạnh sắc hoặc đường nối UV, dù vị trí không đổi. Xem [Custom BufferGeometry](https://threejs.org/manual/pages/custom-buffergeometry.html).

### 3.1. Ví dụ tại góc khối hộp

Ở góc `[1, 1, 1]`, ba mặt ngoài của khối hộp có các hướng vuông góc:

| Bản ghi | Vị trí | Pháp tuyến | Mục đích |
|---|---|---|---|
| A | `[1, 1, 1]` | `[1, 0, 0]` | Mặt bên phải |
| B | `[1, 1, 1]` | `[0, 1, 0]` | Mặt trên |
| C | `[1, 1, 1]` | `[0, 0, 1]` | Mặt phía `+Z` |

Ba bản ghi cùng tọa độ nhưng không thể gộp thành một nếu muốn giữ ba hướng pháp tuyến sắc riêng biệt.

- Khối hộp có **8 vị trí góc khác nhau**.
- Sáu mặt vuông, mỗi mặt cần 4 bản ghi riêng để giữ cạnh sắc: **24 bản ghi đỉnh**.
- Mỗi mặt vuông chia thành 2 tam giác: **12 tam giác**.
- Danh sách tam giác có `12 × 3 = 36` phần tử chỉ số.

24 không phải quy luật áp dụng cho mọi cách dựng khối hộp. Nếu không dùng chỉ số, có thể lưu 36 bản ghi; nếu chủ ý làm trơn mọi cạnh và không có thuộc tính buộc tách, có thể dùng ít bản ghi hơn. Mục đích hiển thị quyết định dữ liệu phù hợp.

### 3.2. Tách đỉnh không nhất thiết tạo khe hở

Hai bản ghi có cùng vị trí nhưng pháp tuyến khác nhau vẫn nằm sát nhau về hình học. Chúng tạo cạnh sắc trong ánh sáng, không tự tạo khoảng trống. Khe hở xuất hiện nếu vị trí không khớp, biến dạng không nhất quán hoặc quá trình dựng hình có vấn đề khác.

Ngược lại, hai bản ghi tình cờ trùng vị trí chưa chắc nên gộp. Chúng có thể thuộc hai tấm bề mặt độc lập, hai vùng UV hoặc hai nhóm làm trơn khác nhau. **Weld theo tọa độ** là một quyết định về ý nghĩa dữ liệu, không chỉ là phép xóa bản sao.

## 4. Tam giác và danh sách chỉ số

Ba điểm không thẳng hàng xác định một mặt phẳng, nên tam giác là đơn vị thuận tiện để nội suy thuộc tính và dựng bề mặt. Bề mặt cong được xấp xỉ bởi nhiều tam giác, không phải vì mỗi tam giác tự cong.

### 4.1. Một hình vuông cụ thể

Xét hình vuông trên mặt phẳng `z = 0`:

| Chỉ số | Vị trí | UV |
|---|---|---|
| 0 | `[-1, -1, 0]` | `[0, 0]` |
| 1 | `[1, -1, 0]` | `[1, 0]` |
| 2 | `[1, 1, 0]` | `[1, 1]` |
| 3 | `[-1, 1, 0]` | `[0, 1]` |

```text
3 -------- 2
|        / |
|      /   |
|    /     |
|  /       |
0 -------- 1

indices = [0, 1, 2, 0, 2, 3]
```

Với chế độ **triangle list**, cứ ba chỉ số liên tiếp tạo một tam giác:

- Tam giác thứ nhất: `0 → 1 → 2`.
- Tam giác thứ hai: `0 → 2 → 3`.
- Hai tam giác dùng chung cạnh đường chéo `0–2`.
- Có 4 bản ghi đỉnh, 6 chỉ số, 2 tam giác; không phải 6 tam giác.

Không dùng công thức `indexCount / 3` cho mọi topology. Triangle strip và triangle fan có quy tắc lắp tam giác khác. Toàn bộ chương trình bên dưới chỉ hỗ trợ triangle list.

Theo đặc tả glTF, một primitive có thể tham chiếu thuộc tính và mảng chỉ số; khi không có mảng chỉ số thì thứ tự dữ liệu thuộc tính quyết định các đỉnh được lấy. glTF cũng định nghĩa `POSITION`, `NORMAL` và các tập tọa độ ảnh. Xem [glTF 2.0, Geometry](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#geometry).

### 4.2. Indexed và non-indexed

**Indexed mesh** lưu bản ghi đỉnh rồi dùng chỉ số tham chiếu lại. **Non-indexed mesh** trong chế độ danh sách tam giác lưu liên tiếp ba bản ghi cho mỗi tam giác.

Với hình vuông trên:

```text
Indexed:
  vertices: v0, v1, v2, v3
  indices:  0, 1, 2, 0, 2, 3

Non-indexed:
  vertices: v0, v1, v2, v0, v2, v3
  không có mảng chỉ số
```

Nếu một đỉnh có vị trí 3 số, pháp tuyến 3 số, UV 2 số, mỗi số là float 32-bit:

`bytesPerVertex = (3 + 3 + 2) × 4 = 32 byte`

Giả sử mỗi chỉ số dùng 2 byte:

| Cách lưu hình vuông | Dữ liệu đỉnh | Dữ liệu chỉ số | Tổng thô |
|---|---:|---:|---:|
| Indexed | `4 × 32 = 128` | `6 × 2 = 12` | 140 byte |
| Non-indexed | `6 × 32 = 192` | 0 | 192 byte |

Đây là kích thước các bộ đệm thô theo giả định, không phải kích thước toàn bộ file hoặc mức dùng bộ nhớ của object JavaScript. Chưa tính metadata, căn chỉnh, màu, tangent, skinning hay dữ liệu nén.

Chỉ số có lợi khi thực sự tái sử dụng được **toàn bộ bản ghi**. Mesh có rất nhiều đường nối thuộc tính có thể cần nhiều bản sao đỉnh. Ngoài dung lượng, thứ tự chỉ số và khả năng tái sử dụng kết quả xử lý đỉnh cũng ảnh hưởng hiệu năng, nhưng không thể suy ra số khung hình mỗi giây từ một phép đếm đỉnh đơn lẻ.

### 4.3. Chia một tứ giác không phẳng

Nếu bốn góc không cùng một mặt phẳng, hai cách chọn đường chéo tạo hai bề mặt khác nhau. Đổi đường chéo có thể đổi silhouette ở góc nhìn nghiêng, hướng pháp tuyến và phân bố ánh sáng. Vì vậy:

- Chọn đường chia phù hợp với hình dạng mong muốn.
- Kiểm tra tứ giác bị xoắn trong công cụ tạo tài sản.
- Không coi đường chéo là “chỉ số nội bộ không ảnh hưởng hình ảnh”.

## 5. Pháp tuyến mặt: tính bằng tích có hướng

Pháp tuyến là vector vuông góc với một mặt phẳng hoặc với mặt tiếp xúc tại một điểm. **Pháp tuyến mặt hình học** của tam giác được suy ra từ ba vị trí, khác với pháp tuyến do họa sĩ tùy chỉnh để tô sáng.

Với ba điểm có thứ tự `A`, `B`, `C`:

```text
e1 = B - A
e2 = C - A
q  = e1 × e2
n  = q / |q|, nếu |q| đủ lớn
```

Nếu `e1 = (a, b, c)` và `e2 = (d, e, f)`:

```text
e1 × e2 = (b*f - c*e, c*d - a*f, a*e - b*d)
```

Hai tính chất hữu ích:

- `q · e1 = 0` và `q · e2 = 0`, bỏ qua sai số số thực.
- `|q| = 2 × diện tích tam giác`.

### 5.1. Tính tay một tam giác

Lấy `A = (0, 0, 0)`, `B = (2, 0, 0)`, `C = (0, 1, 0)`:

```text
e1 = (2, 0, 0)
e2 = (0, 1, 0)
q  = (0, 0, 2)
|q| = 2
n  = (0, 0, 1)
diện tích = 2 / 2 = 1 m²
```

Đổi B và C cho `q = (0, 0, -2)`. Vị trí bề mặt không đổi, nhưng hướng có thứ tự bị đảo.

### 5.2. Tam giác suy biến

Tam giác suy biến khi không có diện tích, chẳng hạn:

- Lặp chỉ số: `[0, 0, 1]`.
- Ba chỉ số khác nhau nhưng hai vị trí trùng nhau.
- Ba vị trí thẳng hàng.

Không thể chuẩn hóa vector không. Thao tác chia cho độ dài bằng không có thể tạo `NaN`, rồi làm hỏng cả mảng pháp tuyến hoặc kết quả ánh sáng. Không “sửa” bằng cách âm thầm trả về `[0, 1, 0]` cho mọi trường hợp, vì cách đó che mất lỗi dữ liệu.

Trong sản phẩm thực tế, ngưỡng suy biến cần liên hệ với quy mô tọa độ và yêu cầu hình học. Độ dài tích có hướng có đơn vị diện tích, nên không sao chép bừa ngưỡng dành cho độ dài cạnh. Chương trình mẫu dùng ngưỡng tuyệt đối rất nhỏ cho dữ liệu local cỡ mét; đó không phải bộ kiểm tra CAD hay bộ xử lý tài sản ở mọi tỷ lệ.

## 6. Thứ tự quấn, mặt trước và mặt sau

**Winding order**, hay thứ tự quấn, là thứ tự các đỉnh khi đi quanh một tam giác. Cùng ba điểm có hai hướng đi: `A → B → C` và `A → C → B`.

Bộ dựng hình sử dụng quy ước mặt trước và kết quả sau biến đổi để phân loại mặt. Khi bật loại bỏ mặt sau, tam giác được xem là quay lưng có thể không được vẽ. Pháp tuyến thuộc tính không phải thứ dùng để sửa thứ tự chỉ số của một tam giác.

| Thao tác | Thay đổi hình học có thứ tự? | Thay đổi pháp tuyến tô sáng? |
|---|---|---|
| Đổi hai chỉ số trong tam giác | Có, đảo winding | Không tự động nếu mảng normal giữ nguyên |
| Đổi dấu các normal đã lưu | Không | Có |
| Bật vật liệu hai mặt | Không sửa dữ liệu winding | Cách chiếu sáng mặt sau tùy renderer |
| Tách đỉnh nhưng giữ nguyên vị trí | Không tự đổi bề mặt | Có thể cho phép normal khác nhau |

Một phép thử chẩn đoán hữu ích là tạm tắt culling. Nếu mặt xuất hiện trở lại, hãy kiểm tra winding và transform. Đó là cách khoanh vùng lỗi, không phải lý do giữ mọi vật liệu hai mặt mãi mãi.

Không áp dụng một quy ước theo trí nhớ cho mọi công cụ. Chẳng hạn, tài liệu [Godot ArrayMesh](https://docs.godotengine.org/en/stable/classes/class_arraymesh.html) nêu quy ước mặt trước theo chiều kim đồng hồ cho các primitive tam giác. Khi chuyển dữ liệu giữa công cụ, cần xét cả quy ước trục và cách nhập tài sản, không chỉ đảo một công tắc.

Phép phản chiếu, như scale `[-1, 1, 1]`, còn làm đảo định hướng. glTF mô tả mối liên hệ giữa dấu định thức transform toàn cục và winding khi khởi tạo mesh. Xem [glTF, Instantiation](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#instantiation). Engine có thể tự bù khi vẽ; nếu tự biến đổi rồi ghi lại tọa độ vào mesh, bạn phải quyết định rõ ai chịu trách nhiệm bù để tránh đảo hai lần.

## 7. Pháp tuyến đỉnh và vẻ ngoài trơn hay sắc

### 7.1. Ba khái niệm không được trộn lẫn

1. **Pháp tuyến mặt hình học:** tính từ một tam giác cụ thể.
2. **Pháp tuyến đỉnh dùng để tô sáng:** thuộc tính được lưu hoặc tạo ra tại các bản ghi đỉnh.
3. **Pháp tuyến tại fragment:** kết quả nội suy, chuẩn hóa và có thể còn được vật liệu điều chỉnh.

Pháp tuyến đỉnh không bắt buộc vuông góc với mọi tam giác dùng đỉnh đó. Khi muốn bề mặt trông cong, ta chủ động chọn hướng trung gian. Lưới vẫn gồm các tam giác phẳng; điều thay đổi là hướng dùng trong phép tính ánh sáng.

### 7.2. Flat shading

Để một tam giác trông phẳng, cả ba góc có thể dùng cùng pháp tuyến mặt. Hai tam giác đồng phẳng trên một mặt hộp dùng cùng hướng, nên đường chéo không nhất thiết lộ ra chỉ vì có hai tam giác.

Tại cạnh giữa hai mặt vuông góc, mỗi bên cần normal riêng nếu muốn cạnh sắc. Có thể thực hiện bằng cách tách bản ghi đỉnh theo mặt hoặc bằng cơ chế flat interpolation của hệ thống shader. Bài này dùng cách tách đỉnh để dữ liệu dễ quan sát.

### 7.3. Smooth shading

Một cách tạo pháp tuyến trơn là cộng các hướng mặt kề nhau theo nhóm làm trơn rồi chuẩn hóa:

```text
normal tại đỉnh = normalize(tổng các đóng góp mặt kề)
```

Nhưng “trung bình” cần có quy tắc rõ ràng:

- Cộng **pháp tuyến đơn vị**: mỗi mặt đóng góp trọng số như nhau.
- Cộng **tích có hướng chưa chuẩn hóa**: mặt lớn có trọng số lớn hơn, vì độ dài của nó bằng hai lần diện tích.
- Có thể dùng trọng số góc ở góc tam giác hoặc pháp tuyến tùy chỉnh theo quy trình tài sản.

Các cách này không luôn cho cùng kết quả. Chương trình của bài cộng tích có hướng chưa chuẩn hóa, tức dùng **trọng số diện tích**. Nó không phải thuật toán duy nhất hoặc luôn tốt nhất cho mọi mô hình.

Tài liệu [Three.js BufferGeometry](https://threejs.org/docs/pages/BufferGeometry.html) mô tả `computeVertexNormals()` theo việc các mặt có chia sẻ đỉnh hay không: lưới indexed có thể tích lũy pháp tuyến qua đỉnh chung; lưới non-indexed không chia sẻ các bản ghi nên nhận hướng mặt tại từng tam giác. Chỉ gọi hàm tính lại normal không tự khôi phục mọi quan hệ làm trơn đã mất khi xuất dữ liệu.

### 7.4. Nhóm làm trơn không đồng nghĩa trùng tọa độ

Giả sử hai mặt tạo góc 90°. Nếu dùng cùng một bản ghi ở cạnh, thuật toán cộng normal tạo hướng trung gian. Nếu tách bản ghi và giữ mỗi nhóm riêng, hai mặt vẫn có cạnh sắc.

Với một bề mặt trơn có đường nối UV, bạn có thể cần hai bản ghi cùng vị trí và **cùng normal** nhưng khác UV. Tính lại normal độc lập theo chỉ số sau khi tách có thể gây đường nối ánh sáng. Cách xử lý là bảo toàn normal đã tạo đúng hoặc tính bằng quan hệ lân cận/nhóm làm trơn rồi phân phối lại cho các bản sao phù hợp. Không gộp UV chỉ để che đường nối ánh sáng.

Một mesh có tám đỉnh góc dùng chung cho khối hộp cũng có một chi tiết dễ bỏ sót: trọng số diện tích phụ thuộc cách chia tam giác. Ở một góc, đường chéo của một mặt có thể làm góc đó xuất hiện trong hai tam giác thay vì một. Vì vậy, normal cộng được chưa chắc hướng đúng theo đường chéo khối hộp. Nếu muốn hiệu ứng khối hộp bo tròn đối xứng, hãy chủ động chọn normal hoặc tạo hình học phù hợp, không giả định mọi phép tính trung bình đều cho kết quả đó.

### 7.5. Nội suy cần chuẩn hóa lại

Với trọng số barycentric `a + b + c = 1`, một hướng tô sáng có thể được tính theo ý tưởng:

```text
n_raw = a * nA + b * nB + c * nC
n     = normalize(n_raw)
```

Ba normal đầu vào có độ dài 1 không bảo đảm tổng có trọng số cũng dài 1. Ví dụ trộn đều `(1, 0, 0)` và `(0, 1, 0)` cho `(0.5, 0.5, 0)`, dài khoảng `0.7071`. Bỏ chuẩn hóa có thể làm độ sáng bị thay đổi không đúng với mô hình mong muốn. Trong phép chiếu phối cảnh, renderer còn cần nội suy thuộc tính theo cách phù hợp; công thức trên chỉ minh họa việc trộn hướng, không phải toàn bộ công thức rasterizer.

Với minh họa Lambert đơn giản, đặt `L` là vector đơn vị **từ bề mặt hướng về nguồn sáng**:

`độ sáng khuếch tán = max(0, dot(n, L))`

Công thức này không tính bóng đổ, ánh sáng môi trường, phản xạ gương hay hiệu chỉnh màu. Nó đủ để thấy normal sai có thể làm một mặt tối dù hình học vẫn ở đúng chỗ.

### 7.6. Normal không tạo thêm hình học

Thay đổi normal có thể làm vùng bên trong mặt trông trơn hơn, nhưng không tự:

- Làm silhouette của đa giác ít cạnh trở thành đường cong thật.
- Thêm bậc thềm để chân nhân vật đứng lên.
- Thay đổi lưới va chạm.
- Thêm chi tiết che khuất đúng như một khối hình học mới.

Normal map còn có thể điều chỉnh hướng tô sáng ở mức chi tiết hơn, nhưng không nên dùng nó để che lỗi winding hoặc tam giác suy biến.

## 8. Khi biến đổi mesh, normal phải được xử lý khác vị trí

### 8.1. Tịnh tiến và xoay

Vị trí chịu tịnh tiến; hướng pháp tuyến không được cộng thêm vị trí của đối tượng. Nếu cộng `[10, 0, 0]` vào một normal chỉ vì đã dời mesh sang phải 10 mét, hướng tô sáng sẽ bị sai.

Với phép xoay thuần túy, có thể xoay normal bằng cùng phần xoay rồi chuẩn hóa khi cần. Nhưng quy tắc “nhân giống vị trí, bỏ tịnh tiến” chưa đủ cho phép co giãn không đều.

### 8.2. Vì sao cần nghịch đảo chuyển vị?

Gọi `M` là phần tuyến tính 3×3 khả nghịch của phép biến đổi local sang không gian đang dùng để tô sáng. Tiếp tuyến `t` biến thành `M t`. Ta muốn normal mới `n'` vẫn thỏa:

`dot(n', M t) = 0`

Nếu normal cũ thỏa `dot(n, t) = 0`, chọn:

`n' = normalize((M^-1)^T n)`

Khi chưa chuẩn hóa, tích vô hướng trở thành `n^T M^-1 M t = n^T t = 0`. Đây là lý do toán học của **normal matrix**. Tài liệu [Three.js Matrix3.getNormalMatrix](https://threejs.org/docs/pages/Matrix3.html#getNormalMatrix) cũng định nghĩa thao tác lấy nghịch đảo chuyển vị của phần 3×3.

Chỉ xét scale không bằng không `S = (sx, sy, sz)`, công thức rút gọn thành:

```text
vị trí mới = (x*sx, y*sy, z*sz)
normal mới = normalize(nx/sx, ny/sy, nz/sz)
```

Ví dụ `t = (1, -1, 0)`, `n = normalize(1, 1, 0)` và `S = (2, 1, 1)`:

- `t' = (2, -1, 0)`.
- Hướng normal đúng tỷ lệ với `(0.5, 1, 0)`, tích vô hướng với `t'` bằng `0`.
- Nếu nhân normal giống tiếp tuyến, hướng tỷ lệ với `(2, 1, 0)`, tích vô hướng với `t'` bằng `3`, không vuông góc.

Scale bằng không làm ma trận không khả nghịch; bài này từ chối trường hợp đó. Đối tượng bị ép phẳng cần chính sách riêng, không thể tiếp tục chia cho `0`.

### 8.3. Phản chiếu và đảo winding khi ghi biến đổi vào đỉnh

Với scale có `sx * sy * sz < 0`, phép biến đổi đảo định hướng. Nếu muốn giữ mặt ngoài sau khi đã ghi scale vào vị trí:

1. Biến đổi vị trí.
2. Biến đổi normal bằng nghịch đảo chuyển vị và chuẩn hóa.
3. Đổi hai chỉ số của **mỗi** tam giác để bù winding.

Đây là chính sách của chương trình mẫu, không phải chỉ dẫn phải tự đảo thêm trong mọi engine. Nếu vẫn giữ scale âm trên đối tượng và renderer đã xử lý, tự đảo thêm có thể gây lỗi. Phải tách rõ **biến đổi ở đối tượng** và **bake biến đổi vào dữ liệu mesh**.

## Sản phẩm mẫu: mặt dốc và khối hộp kiểm chứng được

### Bối cảnh, đầu vào và giới hạn

Một nguyên mẫu vượt chướng ngại cần một mặt dốc để người chơi nhận ra hướng đi lên và một bậc hộp có cạnh sắc. Đầu vào local cỡ mét: mặt dốc rộng 2 theo Z, chạy 2 theo X và cao 1; hộp có tâm tại gốc, cạnh dài 2. Dữ liệu dùng triangle list, mỗi bản ghi có vị trí, normal và UV; bộ đóng gói dùng float 32-bit và chỉ số 16-bit.

Chương trình sau chạy trong Node.js, không cài gói ngoài. Nó tạo:

- Một mặt dốc phẳng có 4 đỉnh, 2 tam giác, normal dùng chung.
- Một khối hộp cạnh dài 2, có 24 đỉnh để giữ cạnh sắc.
- Các bộ đệm float và chỉ số có kích thước kiểm tra được.
- Phiên bản scale không đều/phản chiếu, cùng các mẫu lỗi có chủ ý.

Đây là **kiểm tra toán và dữ liệu CPU**, không mở cửa sổ 3D, không đo FPS, không kiểm thử GPU, shader, engine hay việc hiển thị của sơ đồ Mermaid. Các hình dạng nhỏ nằm quanh gốc; ngưỡng số thực trong mã chỉ phục vụ quy mô đó.

Tạo một file học tập tên `mesh-lab.cjs`, chép toàn bộ khối mã và chạy:

```bash
node mesh-lab.cjs
```

### Mã hoàn chỉnh

```javascript
'use strict';
const assert = require('node:assert/strict');

const EPS_AREA2 = 1e-10; // Ngưỡng cho |cross|, không phải độ dài cạnh.
const EPS_UNIT = 1e-6;
let checks = 0;

const add = (a, b) => a.map((x, i) => x + b[i]);
const sub = (a, b) => a.map((x, i) => x - b[i]);
const mul = (a, s) => a.map(x => x * s);
const dot = (a, b) => a.reduce((s, x, i) => s + x * b[i], 0);
const cross = (a, b) => [
  a[1] * b[2] - a[2] * b[1],
  a[2] * b[0] - a[0] * b[2],
  a[0] * b[1] - a[1] * b[0]
];
const length = a => Math.hypot(...a);

function unit(a) {
  const len = length(a);
  if (!Number.isFinite(len) || len < 1e-12) {
    throw new Error('Không chuẩn hóa được vector gần không hoặc không hữu hạn');
  }
  return mul(a, 1 / len);
}

function vectorOK(v, size) {
  return Array.isArray(v) && v.length === size && v.every(Number.isFinite);
}

function faceCross(mesh, offset) {
  const [ia, ib, ic] = mesh.indices.slice(offset, offset + 3);
  return cross(sub(mesh.p[ib], mesh.p[ia]), sub(mesh.p[ic], mesh.p[ia]));
}

// Validator riêng cho dữ liệu nhỏ của bài; chưa kiểm tra manifold hay tự cắt.
// checkHemisphere là chính sách cho normal của các mặt mẫu này,
// không phải ràng buộc phổ quát với mọi normal tùy chỉnh trong sản phẩm.
function validateMesh(mesh, checkHemisphere = true) {
  const count = mesh.p.length;
  if (count === 0 || mesh.n.length !== count || mesh.uv.length !== count) {
    throw new Error('Số bản ghi thuộc tính không khớp');
  }
  mesh.p.forEach(v => {
    if (!vectorOK(v, 3)) throw new Error('Vị trí không hợp lệ');
  });
  mesh.n.forEach(v => {
    if (!vectorOK(v, 3) || Math.abs(length(v) - 1) > EPS_UNIT) {
      throw new Error('Normal phải hữu hạn và có độ dài 1');
    }
  });
  mesh.uv.forEach(v => {
    if (!vectorOK(v, 2)) throw new Error('UV không hợp lệ');
  });
  if (mesh.indices.length === 0 || mesh.indices.length % 3 !== 0) {
    throw new Error('Triangle list phải có số chỉ số là bội dương của 3');
  }
  mesh.indices.forEach(i => {
    if (!Number.isInteger(i) || i < 0 || i >= count) {
      throw new Error('Chỉ số ngoài phạm vi');
    }
  });
  let area = 0;
  for (let k = 0; k < mesh.indices.length; k += 3) {
    const q = faceCross(mesh, k);
    const area2 = length(q);
    if (!Number.isFinite(area2) || area2 <= EPS_AREA2) {
      throw new Error('Tam giác suy biến');
    }
    const faceN = mul(q, 1 / area2);
    if (checkHemisphere) {
      for (const i of mesh.indices.slice(k, k + 3)) {
        if (dot(faceN, mesh.n[i]) <= 0) {
          throw new Error('Normal không cùng bán cầu với hướng mặt');
        }
      }
    }
    area += area2 / 2;
  }
  return { vertices: count, triangles: mesh.indices.length / 3, area };
}

// Cộng vector cross chưa chuẩn hóa: trọng số theo diện tích tam giác.
// Dùng index như nhóm làm trơn; không tìm và weld các tọa độ trùng nhau.
function computeSmoothNormals(mesh) {
  const sums = mesh.p.map(() => [0, 0, 0]);
  for (let k = 0; k < mesh.indices.length; k += 3) {
    const q = faceCross(mesh, k);
    if (length(q) <= EPS_AREA2) throw new Error('Tam giác suy biến');
    for (const i of mesh.indices.slice(k, k + 3)) {
      sums[i] = add(sums[i], q);
    }
  }
  mesh.n = sums.map(unit);
  return mesh;
}

function makeRamp() {
  return computeSmoothNormals({
    p: [[-1, 0, -1], [-1, 0, 1], [1, 1, 1], [1, 1, -1]],
    n: [],
    uv: [[0, 0], [0, 1], [1, 1], [1, 0]],
    indices: [0, 1, 2, 0, 2, 3]
  });
}

function makeBox() {
  const mesh = { p: [], n: [], uv: [], indices: [] };
  // Với mỗi mặt: cross(u, v) hướng ra ngoài.
  const faces = [
    { c: [0, 0, 1],  u: [1, 0, 0],  v: [0, 1, 0] },
    { c: [0, 0, -1], u: [-1, 0, 0], v: [0, 1, 0] },
    { c: [1, 0, 0],  u: [0, 0, -1], v: [0, 1, 0] },
    { c: [-1, 0, 0], u: [0, 0, 1],  v: [0, 1, 0] },
    { c: [0, 1, 0],  u: [1, 0, 0],  v: [0, 0, -1] },
    { c: [0, -1, 0], u: [1, 0, 0],  v: [0, 0, 1] }
  ];
  const corners = [[-1, -1], [1, -1], [1, 1], [-1, 1]];
  const uvs = [[0, 0], [1, 0], [1, 1], [0, 1]];
  for (const { c, u, v } of faces) {
    const base = mesh.p.length;
    const n = unit(cross(u, v));
    corners.forEach(([su, sv], i) => {
      mesh.p.push(add(c, add(mul(u, su), mul(v, sv))));
      mesh.n.push([...n]);
      mesh.uv.push([...uvs[i]]);
    });
    mesh.indices.push(base, base + 1, base + 2, base, base + 2, base + 3);
  }
  return mesh;
}

// Bake scale vào tọa độ. Sau hàm này, không áp lại cùng scale lên đối tượng.
function bakeScale(mesh, scale) {
  if (!vectorOK(scale, 3) || scale.some(s => Math.abs(s) < 1e-8)) {
    throw new Error('Scale không hợp lệ hoặc gần không');
  }
  const out = {
    p: mesh.p.map(p => p.map((x, i) => x * scale[i])),
    n: mesh.n.map(n => unit(n.map((x, i) => x / scale[i]))),
    uv: mesh.uv.map(uv => [...uv]),
    indices: [...mesh.indices]
  };
  if (scale[0] * scale[1] * scale[2] < 0) {
    for (let k = 0; k < out.indices.length; k += 3) {
      [out.indices[k + 1], out.indices[k + 2]] =
        [out.indices[k + 2], out.indices[k + 1]];
    }
  }
  return out;
}

function packSmallMesh(mesh) {
  validateMesh(mesh);
  // Mẫu dùng Uint16Array, cố ý giới hạn nhỏ; không phải exporter glTF.
  if (mesh.p.length > 65535) throw new Error('Vượt giới hạn của bộ đóng gói mẫu');
  return {
    positions: new Float32Array(mesh.p.flat()),
    normals: new Float32Array(mesh.n.flat()),
    uvs: new Float32Array(mesh.uv.flat()),
    indices: new Uint16Array(mesh.indices)
  };
}

function byteCount(buffers) {
  return Object.values(buffers).reduce((s, b) => s + b.byteLength, 0);
}
function check(condition, label) {
  assert.ok(condition, label);
  checks++;
}
function near(a, b, label) {
  check(Math.abs(a - b) < 1e-6, label);
}
function mustThrow(action, pattern) {
  assert.throws(action, pattern);
  checks++;
}

const ramp = makeRamp();
const box = makeBox();
const rampInfo = validateMesh(ramp);
const boxInfo = validateMesh(box);
check(rampInfo.vertices === 4 && rampInfo.triangles === 2, 'Số phần tử mặt dốc');
check(boxInfo.vertices === 24 && boxInfo.triangles === 12, 'Số phần tử hộp');
near(rampInfo.area, 2 * Math.sqrt(5), 'Diện tích mặt dốc');
near(boxInfo.area, 24, 'Diện tích hộp cạnh 2');
near(ramp.n[0][0], -1 / Math.sqrt(5), 'Normal dốc: x');
near(ramp.n[0][1], 2 / Math.sqrt(5), 'Normal dốc: y');
check(new Set(box.p.map(p => p.join(','))).size === 8, 'Chỉ có 8 vị trí góc');
check(byteCount(packSmallMesh(ramp)) === 140, 'Số byte mặt dốc');
check(byteCount(packSmallMesh(box)) === 840, 'Số byte hộp');

// Độc lập với mesh: kiểm tra normal sau scale vẫn vuông góc tiếp tuyến.
const tangentAfter = [2, -1, 0];
const normalAfter = unit([0.5, 1, 0]);
near(dot(tangentAfter, normalAfter), 0, 'Nghịch đảo chuyển vị');

// 54 tổ hợp scale, gồm cả phản chiếu một trục.
for (const sx of [0.25, 1, 3]) {
  for (const sy of [0.25, 1, 3]) {
    for (const sz of [0.25, 1, 3]) {
      for (const sign of [-1, 1]) {
        const scaled = bakeScale(box, [sign * sx, sy, sz]);
        const info = validateMesh(scaled);
        const expectedArea = 8 * (sx * sy + sy * sz + sx * sz);
        near(info.area, expectedArea, 'Diện tích sau scale');
      }
    }
  }
}

mustThrow(() => {
  const bad = makeRamp(); bad.indices[0] = 99; validateMesh(bad);
}, /Chỉ số ngoài phạm vi/);
mustThrow(() => {
  const bad = makeRamp(); bad.indices[1] = bad.indices[0]; validateMesh(bad);
}, /Tam giác suy biến/);
mustThrow(() => {
  const bad = makeRamp(); bad.n[0] = [0, 0, 0]; validateMesh(bad);
}, /Normal phải hữu hạn/);
mustThrow(() => {
  const bad = makeRamp(); bad.indices.splice(0, 3, 0, 2, 1); validateMesh(bad);
}, /Normal không cùng bán cầu/);
mustThrow(() => bakeScale(box, [1, 0, 1]), /Scale không hợp lệ/);

console.log('ramp:', rampInfo.vertices, 'vertices,', rampInfo.triangles,
  'triangles, area =', rampInfo.area.toFixed(6));
console.log('ramp normal:', ramp.n[0].map(x => x.toFixed(6)).join(', '));
console.log('box:', boxInfo.vertices, 'vertices,', boxInfo.triangles,
  'triangles, area =', boxInfo.area.toFixed(6));
console.log('packed bytes:', byteCount(packSmallMesh(ramp)),
  byteCount(packSmallMesh(box)));
console.log('PASS:', checks, 'checks');
```

### Kết quả và cách giải thích

Đầu ra mong đợi:

```text
ramp: 4 vertices, 2 triangles, area = 4.472136
ramp normal: -0.447214, 0.894427, 0.000000
box: 24 vertices, 12 triangles, area = 24.000000
packed bytes: 140 840
PASS: 69 checks
```

Đối với tam giác dốc đầu tiên:

```text
A = (-1, 0, -1)
B = (-1, 0, 1)
C = (1, 1, 1)
e1 = (0, 0, 2)
e2 = (2, 1, 2)
e1 × e2 = (-2, 4, 0)
n = (-1, 2, 0) / sqrt(5)
```

Hai tam giác đồng phẳng nên cả bốn normal giống nhau sau khi cộng và chuẩn hóa. Diện tích của cả mặt dốc là chiều dài theo Z bằng `2` nhân độ dài cạnh dốc bằng `sqrt(2² + 1²) = sqrt(5)`.

Khối hộp có diện tích `6 × 2 × 2 = 24`. Mỗi mặt được tạo từ tâm `c` và hai hướng `u`, `v`; hướng `cross(u, v)` đã được chọn ra ngoài. Normal không được lấy bằng cách chuẩn hóa vị trí góc, vì cách đó sẽ cho hiệu ứng làm trơn không phù hợp với hộp cạnh sắc.

Số `69` là số xác nhận cấp cao trong chương trình, gồm 54 ca scale. Mỗi lần `validateMesh()` còn đi qua nhiều đỉnh và tam giác; không cộng các bước nội bộ đó thành những ca thử độc lập để làm phồng kết quả.

### Các quyết định thiết kế và nhánh ngoại lệ

1. **Dùng chỉ số trong từng mặt:** hai tam giác tái sử dụng các bản ghi có cùng toàn bộ thuộc tính, nên mặt dốc chỉ cần 4 bản ghi và 140 byte thô. Đây là lựa chọn dữ liệu kiểm chứng được, không phải lời hứa tăng FPS.
2. **Tách 4 bản ghi cho mỗi mặt hộp:** giữ normal và UV riêng ở các cạnh sắc. Chỉ có 8 vị trí góc nhưng cần 24 bản ghi; gộp theo vị trí sẽ làm mất ý đồ tô sáng/ánh xạ.
3. **Cộng cross chưa chuẩn hóa cho mặt dốc:** dùng trọng số diện tích với quan hệ chia sẻ chỉ số rõ ràng. Vì hai tam giác đồng phẳng và cùng hướng, mọi normal sau chuẩn hóa phải bằng nhau; điều này tạo một chuẩn đối chiếu toán học đơn giản.
4. **Đóng gói sau khi kiểm tra và bù phản chiếu tại một chỗ:** từ chối dữ liệu hỏng trước khi chuyển sang typed array; `bakeScale()` chịu trách nhiệm đổi winding khi định hướng âm. Sau khi bake, không áp lại cùng scale ở đối tượng.

**Nhánh ngoại lệ:** chỉ số 99 ở mặt dốc bị từ chối trước khi truy cập đỉnh; chỉ số lặp bị chặn vì diện tích bằng không; normal bằng không bị chặn trước phép tính ánh sáng. Scale có thành phần bằng không bị từ chối vì ma trận không khả nghịch; thành phần khác không nhưng quá nhỏ cũng bị từ chối theo ngưỡng bảo vệ phép chia của mẫu. Mỗi nhánh có `mustThrow()` riêng trong mã, thay vì âm thầm thay normal bằng một hướng mặc định rồi báo dữ liệu đạt. Nếu cần vật thể ép phẳng trong trò chơi, phải thiết kế tài sản/chính sách khác, không bỏ điều kiện kiểm tra này.

### Điều mà chương trình chưa chứng minh

- Nó chưa kiểm tra cạnh có đúng hai mặt kề cho một vỏ kín.
- Nó chưa phát hiện mọi cặp tam giác tự giao hoặc mặt trùng lặp.
- Nó chưa chứng minh UV không chồng lấn; chồng UV còn có thể là chủ ý.
- Nó chưa kiểm tra tangent, normal map, animation hoặc biến dạng da xương.
- Nó chưa xác nhận dữ liệu đã nhập đúng trong một engine cụ thể.
- Nó chưa đánh giá độ dễ đọc của bề mặt khi nhân vật chạy, nhảy hoặc camera di chuyển.

`computeSmoothNormals()` được gọi trên dữ liệu do bài tự tạo và có kết nối hợp lệ. Nếu đọc file bên ngoài, cần kiểm tra cấu trúc vị trí/chỉ số trước khi tích lũy, rồi mới kiểm tra normal được tạo. Đừng dùng nguyên hàm nhỏ này như một bộ nhập file không tin cậy.

## 9. Đưa dữ liệu vào quy trình nguyên mẫu

Không phải lúc nào cũng cần tạo mesh bằng code. Bạn có thể nhận mesh từ công cụ dựng hình, nhưng vẫn cần cùng một cách kiểm tra.

### 9.1. Một vòng kiểm tra có chủ đích

1. **Xác định công dụng:** đây là nền để đứng lên, đồ trang trí hay tấm bề mặt hai mặt có chủ ý?
2. **Kiểm tra hình dạng không chiếu sáng:** dùng màu đơn giản để tách lỗi silhouette khỏi lỗi vật liệu.
3. **Xem wireframe:** tìm tam giác dài mảnh, đường chéo không phù hợp và mật độ không cần thiết.
4. **Hiện normal:** phân biệt hướng mặt hình học với normal tô sáng được lưu.
5. **Kiểm tra culling:** quan sát cả hai phía theo đúng ý đồ, không chỉ một góc camera.
6. **Thử ánh sáng xiên:** cạnh sắc, đường nối và normal sai thường lộ rõ hơn.
7. **Thử transform thực:** xoay, scale không đều hoặc phản chiếu nếu màn chơi có dùng.
8. **Thử trong trải nghiệm chơi:** xác nhận mặt có thể đứng lên vẫn dễ nhận ra khi nhân vật chuyển động.
9. **Kiểm tra hiệu năng bằng công cụ đo:** xem tài sản trong cảnh đại diện, không suy đoán từ số tam giác riêng lẻ.

### 9.2. Mesh hiển thị và hình dạng va chạm

Mặt dốc trong mã là một bề mặt hình học để minh họa đồ họa. Nó không tự có va chạm. Khi dùng trong trò chơi, chọn collider theo yêu cầu của engine và trò chơi: có thể là một hình đơn giản, một vỏ phù hợp hoặc một biểu diễn khác.

Nếu hình ảnh cho thấy mặt dốc nhưng collider vẫn là hộp phẳng, nhân vật có thể đứng lệch so với hình. Ngược lại, chia thêm rất nhiều tam giác chỉ để làm trơn ánh sáng có thể không đem lại lợi ích va chạm nào. Kiểm tra riêng hai biểu diễn, rồi kiểm tra sự ăn khớp trong trải nghiệm.

### 9.3. Tối ưu mà không phá ý đồ

| Quyết định | Có thể giúp | Rủi ro cần kiểm tra |
|---|---|---|
| Tái sử dụng bản ghi đỉnh hợp lệ | Giảm dữ liệu lặp | Làm mất cạnh sắc hoặc đường nối UV nếu gộp sai |
| Giảm tam giác ở vùng gần phẳng | Giảm lượng hình học | Đổi silhouette, biến dạng hoặc chất lượng nội suy |
| Dùng lại cùng mesh cho nhiều đối tượng | Giảm dữ liệu hình học lặp | Sửa dữ liệu dùng chung ngoài ý muốn |
| Dùng normal để làm trơn bề mặt | Cải thiện ánh sáng mà không thêm nhiều hình | Không cải thiện silhouette hoặc collider |
| Tách nhiều vùng vật liệu | Phù hợp thiết kế bề mặt | Có thể tăng số lượt vẽ tùy cách tổ chức renderer |
| Bật hai mặt có chủ đích | Phù hợp tấm mỏng cần thấy hai phía | Không tự chữa dữ liệu sai; có thể tăng chi phí dựng hình |

Không có ngưỡng “bao nhiêu tam giác là tốt” dùng chung cho điện thoại, máy tính và mọi cảnh chơi. Cần xem cả số đối tượng, vật liệu, vùng màn hình bị phủ, số lần vẽ và chi phí shader.

## Lỗi thường gặp và cách sửa

| Hiện tượng | Giả thuyết đầu tiên cần thử | Cách kiểm tra | Hướng sửa đúng phạm vi |
|---|---|---|---|
| Một mặt biến mất khi nhìn từ ngoài | Winding đảo hoặc transform phản chiếu chưa bù | Tạm tắt culling, xem chỉ số và dấu định thức | Sửa chỉ số hoặc chính sách transform, không đảo normal tùy tiện |
| Mặt vẫn hiện nhưng tối bất thường | Normal sai, chưa chuẩn hóa hoặc sai không gian | Hiện mũi tên normal; kiểm tra độ dài và hướng ánh sáng | Tính/nhập lại normal đúng, đưa các hướng về cùng không gian |
| Hộp trông như bị bo tròn | Đã dùng chung normal qua cạnh sắc | So sánh bản ghi ở cùng vị trí góc | Tách đỉnh hoặc giữ nhóm làm trơn phù hợp |
| Đường nối ánh sáng trên bề mặt cong | UV seam chia đỉnh rồi tính normal tách biệt | So sánh normal ở các bản sao cùng vị trí | Phân phối normal theo nhóm trơn, không xóa UV seam |
| Tam giác kéo dài bất thường | Chỉ số sai nhưng vẫn trong phạm vi | Log bộ ba và vị trí thật; xem wireframe | Sửa kết nối, không chỉ kiểm tra giới hạn chỉ số |
| Dữ liệu chứa `NaN` sau tính normal | Chuẩn hóa vector không hoặc dữ liệu vô hạn | Kiểm tra diện tích và tính hữu hạn trước phép chia | Từ chối/sửa tam giác suy biến theo chính sách nhập |
| Scale một chiều làm ánh sáng méo | Dùng ma trận vị trí cho normal | Kiểm tra normal còn vuông góc tiếp tuyến hay không | Dùng normal matrix, chuẩn hóa lại |
| Vật thể phản chiếu bị lộn mặt | Hai nơi cùng bù hoặc không nơi nào bù winding | Phân biệt scale đối tượng và scale đã bake | Chỉ định đúng một nơi xử lý định hướng |
| Hình dốc đúng nhưng nhân vật nổi/lún | Collider không khớp mesh hiển thị | Bật hiển thị va chạm riêng | Điều chỉnh biểu diễn va chạm, không chữa bằng normal |

Một chỉ số nằm trong phạm vi chưa có nghĩa là đúng về mặt kết nối. Một normal dài 1 cũng chưa có nghĩa hướng của nó đúng. Validator số học là tầng bảo vệ đầu tiên, không thay thế việc xem tài sản và chơi thử.

## Bài thực hành

Làm phần đề trước khi mở lời giải. Các bài độc lập; không cần có engine để giải các bài 1–5. Với mỗi bài, nộp phép tính hoặc bảng kết quả kèm giải thích; bài 6 nộp gói kiểm chứng như yêu cầu riêng bên dưới.

### Bài 1. Đọc dữ liệu và tính dung lượng

Có 4 bản ghi đỉnh của hình vuông ở mục 4, với `indices = [0, 1, 2, 0, 2, 3]`. Mỗi đỉnh có vị trí, normal và UV bằng float 32-bit; chỉ số dùng 16-bit.

1. Có bao nhiêu tam giác và bao nhiêu phần tử chỉ số?
2. Có bao nhiêu byte bộ đệm thô khi dùng chỉ số?
3. Nếu triển khai non-indexed, số bản ghi và tổng byte là bao nhiêu?
4. Tại sao không được dùng số byte đó làm kích thước file cuối cùng?

### Bài 2. Pháp tuyến và đảo thứ tự

Cho `A = (0, 0, 0)`, `B = (3, 0, 0)`, `C = (0, 2, 0)`.

1. Tính `q = (B - A) × (C - A)`.
2. Tính normal đơn vị và diện tích.
3. Khi đổi tam giác thành `[A, C, B]`, những đại lượng nào đổi, đại lượng nào giữ nguyên?
4. Nếu chỉ đổi dấu mảng normal mà không đổi chỉ số, winding có đổi không?

### Bài 3. Tách đỉnh cho hộp cạnh sắc

Bạn cần một khối hộp có 6 mặt phẳng, mỗi mặt có UV riêng, giữ cạnh sắc. Chia mỗi mặt thành 2 tam giác và tái sử dụng đỉnh trong từng mặt.

1. Cần bao nhiêu vị trí góc khác nhau, bản ghi đỉnh, tam giác và chỉ số?
2. Tính bộ đệm thô với định dạng 32 byte/đỉnh và 2 byte/chỉ số.
3. Một đồng đội muốn gộp toàn bộ đỉnh theo vị trí để chỉ còn 8 bản ghi. Điều gì có thể bị phá?

### Bài 4. Độ sáng của mặt dốc

Cho tam giác dốc `A = (-1, 0, -1)`, `B = (-1, 0, 1)`, `C = (1, 1, 1)` và hướng sáng đơn vị `L = (0, 1, 0)` từ bề mặt hướng về nguồn sáng. Dùng phép tính Lambert đơn giản của bài, không giả định thêm nguồn sáng khác.

1. Tính normal và giá trị `max(0, dot(n, L))`.
2. Nếu đảo normal, giá trị minh họa thành bao nhiêu?
3. Có thể kết luận mặt đó chắc chắn đen hoàn toàn trong một engine thực tế không? Giải thích.

### Bài 5. Kiểm tra normal sau scale

Cho tiếp tuyến `t = (1, -1, 0)`, normal cùng hướng `(1, 1, 0)` và scale `(2, 1, 1)`.

1. Tính tiếp tuyến mới.
2. So sánh hướng normal có được bằng cách nhân scale với cách chia từng thành phần cho scale.
3. Dùng tích vô hướng để chọn hướng đúng.
4. Nếu scale là `(-2, 1, 1)` và đã bake vào vị trí, ngoài normal cần xét điều gì?

### Bài 6. Thử nguyên mẫu có quan sát

Tạo độc lập một mặt dốc với bốn vị trí `[[-1,0,-1],[-1,0,1],[1,1,1],[1,1,-1]]`, chỉ số `[0,1,2,0,2,3]` và hộp tâm gốc cạnh 2, giữ normal riêng từng mặt. Đưa chúng vào engine bạn đang dùng. Nếu chưa có engine, lập kế hoạch kiểm tra và thực hiện phần kiểm thử dữ liệu bằng mã; ghi rõ phần hiển thị chưa được xác minh.

- Dùng vật liệu đơn giản để không che lỗi hình học.
- Quan sát với ánh sáng xiên và từ nhiều phía.
- Thử ít nhất một scale không đều; thử phản chiếu nếu hệ thống có dùng.
- Nếu gắn collider, quan sát đồng thời hình hiển thị và hình va chạm.
- Ghi kết quả đã quan sát, lỗi đã gặp và điều chưa kiểm tra được. Không ghi “đạt GPU” chỉ vì chương trình Node đã chạy.

**Sản phẩm cần nộp:** dữ liệu hoặc script tạo mesh, kết quả kiểm tra đếm phần tử/normal, và một ghi chú ngắn về kiểm thử hiển thị. Ảnh hoặc video chỉ bắt buộc khi bạn thật sự có môi trường hiển thị để chạy.

## Đáp án gợi ý cho bài thực hành

<details>
<summary>Bài 1: số phần tử và bộ đệm</summary>

1. Hai tam giác, sáu phần tử chỉ số.
2. `4 × 32 + 6 × 2 = 140 byte`.
3. Sáu bản ghi, `6 × 32 = 192 byte`, không có index buffer.
4. File có thể chứa metadata, nhiều mesh, vật liệu, căn chỉnh hoặc dữ liệu nén. Object JavaScript cũng có chi phí riêng. Phép tính chỉ cộng các thành phần bộ đệm đã nêu.

</details>

<details>
<summary>Bài 2: pháp tuyến có hướng</summary>

`B - A = (3, 0, 0)`, `C - A = (0, 2, 0)`. Tích có hướng là `(0, 0, 6)`, normal đơn vị `(0, 0, 1)`, diện tích `6 / 2 = 3`.

Đổi B và C làm tích có hướng và normal đổi dấu, winding đảo. Độ lớn tích có hướng, diện tích và tập điểm trên bề mặt giữ nguyên. Chỉ đổi dấu thuộc tính normal không thay thứ tự chỉ số, nên không tự đổi winding.

</details>

<details>
<summary>Bài 3: khối hộp và thuộc tính đỉnh</summary>

Có 8 vị trí góc, 24 bản ghi đỉnh, 12 tam giác và 36 chỉ số. Dung lượng là `24 × 32 + 36 × 2 = 840 byte`.

Gộp chỉ theo vị trí khiến một góc không còn lưu được ba normal mặt khác nhau và có thể không lưu được các UV khác nhau. Kết quả có thể làm trơn sai cạnh, sai ánh xạ ảnh hoặc cả hai. Muốn giảm dữ liệu phải bảo toàn tổ hợp thuộc tính cần thiết, không chỉ tọa độ.

</details>

<details>
<summary>Bài 4: mặt dốc và mô hình chiếu sáng nhỏ</summary>

Normal là `(-1, 2, 0) / sqrt(5)`. Với L hướng lên, tích vô hướng bằng `2 / sqrt(5)`, khoảng `0.894427`.

Đảo normal làm tích vô hướng âm; sau `max(0, ...)`, kết quả bằng `0`. Điều đó chỉ nói đóng góp khuếch tán của nguồn sáng trong mô hình minh họa bằng không. Engine có thể có ánh sáng môi trường, emissive, phản xạ, nhiều nguồn sáng và cách xử lý mặt sau khác. Không thể kết luận màu pixel cuối cùng chỉ từ phép tính này.

</details>

<details>
<summary>Bài 5: giữ tính vuông góc và định hướng</summary>

Tiếp tuyến mới là `(2, -1, 0)`. Nhân normal giống vị trí cho hướng `(2, 1, 0)`, có tích vô hướng `4 - 1 = 3`, sai yêu cầu vuông góc. Dùng nghịch đảo chuyển vị cho hướng `(0.5, 1, 0)`, có tích vô hướng `1 - 1 = 0`. Sau đó chuẩn hóa hướng đúng.

Với `(-2, 1, 1)`, tích các thành phần scale âm nên định hướng bị đảo. Nếu bake biến đổi và muốn bảo toàn mặt ngoài theo chính sách của bài, cần đổi hai chỉ số trong mỗi tam giác. Nếu renderer đã bù khi dùng transform đối tượng thì không tự bù thêm lần nữa.

</details>

<details>
<summary>Bài 6: tiêu chí quan sát, không có một ảnh đáp án duy nhất</summary>

Một kết quả đạt phải phân biệt được: dữ liệu hợp lệ; cạnh hộp vẫn sắc; dốc không có đường nối ánh sáng bất thường; mặt ngoài không tự mất sau transform được dùng; hình va chạm ăn khớp với chủ đích nếu đã gắn collider.

Báo cáo tốt nêu cả giới hạn. Ví dụ: “Đã kiểm tra dữ liệu bằng Node; chưa chạy trong engine nên chưa xác nhận culling, shader và hiển thị thực.” Nếu có lỗi, ghi được phép thử giúp khoanh vùng và phần dữ liệu đã sửa có giá trị hơn một câu “đã tối ưu”.

</details>

## Câu hỏi tự kiểm tra

Trả lời bằng một hoặc hai câu, không chỉ nhớ từ khóa:

1. Vì sao hai bản ghi có cùng vị trí vẫn có thể không gộp được?
2. Với triangle list, 30 chỉ số hợp lệ mô tả bao nhiêu tam giác?
3. Vì sao ba chỉ số khác nhau chưa đủ bảo đảm tam giác có diện tích?
4. Chuẩn hóa tích có hướng của tam giác có thể thất bại khi nào?
5. Đảo normal và đảo winding khác nhau thế nào?
6. Tại sao tính normal trơn có thể làm hộp cạnh sắc trông tròn?
7. Tại sao nội suy các normal đơn vị vẫn cần chuẩn hóa lại?
8. Normal map có làm collider chi tiết hơn không?
9. Tại sao scale không đều cần normal matrix?
10. Chạy thành công mã kiểm thử dữ liệu có xác nhận hình ảnh trong engine không?

<details>
<summary>Đáp án câu hỏi tự kiểm tra 1–10</summary>

1. Vì normal, UV hoặc thuộc tính khác có thể khác nhau tại cùng một vị trí.
2. 10 tam giác vì mỗi bộ ba liên tiếp tạo một tam giác: `30 / 3 = 10`. Kết luận này yêu cầu topology đúng là triangle list; không áp dụng nguyên công thức cho strip/fan.
3. Hai vị trí có thể trùng nhau hoặc cả ba điểm thẳng hàng, dù ba chỉ số khác nhau. Khi đó tích có hướng bằng không nên diện tích vẫn bằng không.
4. Khi vector cross bằng/gần không hoặc dữ liệu không hữu hạn; không được chia trực tiếp cho độ dài đó.
5. Đảo normal thay hướng tô sáng; đảo winding thay thứ tự có hướng của tam giác. Một việc không tự thực hiện việc kia.
6. Normal được chia sẻ qua cạnh tạo hướng trung gian dù bề mặt hình học vẫn gồm những mặt phẳng.
7. Tổng có trọng số của các vector đơn vị không luôn có độ dài 1. Chuẩn hóa lại giúp phép tính ánh sáng phụ thuộc hướng thay vì bị thay đổi thêm bởi độ dài nội suy.
8. Không; normal map điều chỉnh hướng dùng để tô sáng, không tự thay biểu diễn va chạm.
9. Để normal vẫn vuông góc với các tiếp tuyến sau biến đổi; nhân cùng phần scale như vị trí thường không bảo toàn tính chất này.
10. Không; còn cần kiểm tra quy ước, culling, shader, vật liệu và việc hiển thị thật ở môi trường đích.

</details>

## Checklist nghiệm thu

- [ ] Tôi đếm riêng vị trí khác nhau, bản ghi đỉnh, chỉ số và tam giác.
- [ ] Tôi xác định topology trước khi dùng công thức đếm tam giác.
- [ ] Chỉ số là số nguyên trong phạm vi và các mảng thuộc tính cùng số bản ghi.
- [ ] Tôi chặn dữ liệu không hữu hạn và tam giác suy biến trước khi chuẩn hóa.
- [ ] Tôi giải thích được vì sao hộp cạnh sắc trong bài có 24 bản ghi đỉnh.
- [ ] Tôi không gộp đỉnh qua UV seam hoặc nhóm làm trơn chỉ vì cùng tọa độ.
- [ ] Tôi kiểm tra winding riêng với normal tô sáng.
- [ ] Tôi biết chỗ nào xử lý phản chiếu để không bù hai lần.
- [ ] Tôi dùng cùng không gian cho normal và hướng sáng trong phép tính.
- [ ] Tôi không dùng normal để thay cho hình học hoặc collider còn thiếu.
- [ ] Tôi tách kết quả kiểm thử CPU khỏi kiểm thử hiển thị và hiệu năng.

## Tài liệu tham khảo

- [Khronos glTF 2.0 Specification, Geometry](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#geometry): tra cấu trúc mesh primitive, thuộc tính và chỉ số khi làm việc với tài sản glTF.
- [Khronos glTF 2.0 Specification, Instantiation](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#instantiation): đối chiếu transform, định hướng và việc dùng một mesh trong nhiều node.
- [Three.js Custom BufferGeometry](https://threejs.org/manual/pages/custom-buffergeometry.html): xem quan hệ giữa các thuộc tính trong một bản ghi đỉnh và việc tách đỉnh.
- [Three.js BufferGeometry](https://threejs.org/docs/pages/BufferGeometry.html): tra chỉ số, thuộc tính và phương thức tính normal theo API đang sử dụng.
- [Three.js Matrix3](https://threejs.org/docs/pages/Matrix3.html): tra `getNormalMatrix()` khi cần chuyển normal giữa các không gian.
- [Godot ArrayMesh](https://docs.godotengine.org/en/stable/classes/class_arraymesh.html): đối chiếu cách dựng bề mặt từ mảng và quy ước winding của Godot.

Đối chiếu phiên bản engine và trình nhập đang dùng trước khi chuyển mã API từ tài liệu vào dự án. Các phép tính của thí nghiệm là độc lập với API dựng hình; việc đưa bộ đệm lên GPU cần thêm mã tích hợp và kiểm thử ở môi trường đích.
