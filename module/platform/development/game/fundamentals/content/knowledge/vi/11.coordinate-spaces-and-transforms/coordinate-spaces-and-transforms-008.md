# Lựa chọn đơn vị, quy ước trục và kích thước thế giới

> **Trọng tâm bài học:** Chọn một hợp đồng không gian ghi rõ đơn vị, hệ trục và miền kích thước trước khi điều chỉnh số liệu hoặc mở rộng bản đồ. **Nguyên tắc cốt lõi:** Chỉ chuẩn hóa dữ liệu ở ranh giới đã xác định; tách tọa độ có thẩm quyền khỏi biểu diễn tương đối để đổi gốc hay làm tròn không thay đổi luật chơi.

## Mục tiêu học tập

- Viết được quy ước về độ dài, thời gian, góc, hướng lên và hướng tiến cho một nguyên mẫu.
- Phân biệt đổi đơn vị, đổi cơ sở tọa độ, đổi tỷ lệ đối tượng và đổi gốc biểu diễn.
- Chuyển dữ liệu tài nguyên có đơn vị và trục khác về một hợp đồng nội bộ, có kiểm tra đầu vào.
- Chọn phạm vi bản đồ và vùng hoạt động dựa trên độ chi tiết, hành vi và ngân sách cần giữ.
- Giải thích vì sao tọa độ xa gốc có thể mất độ chính xác và kiểm tra một phương án biểu diễn tương đối mà không đổi luật chơi.

Một chiếc xe cao `180` có thể là xe cao 180 cm, một mô hình khổng lồ cao 180 m, hoặc một ảnh cao 180 pixel. Không có phép nhân ma trận nào tự sửa được việc hai hệ thống đang hiểu khác nhau về con số ấy. Trước khi chọn công thức chuyển động hay mở rộng bản đồ, nhóm cần thống nhất **đại lượng, đơn vị, hướng trục, nguồn dữ liệu và miền kích thước mà từng hệ thống xử lý**.

Trong bài này, “thế giới” không chỉ là một khối hình học. Nó còn là hợp đồng giữa luật chơi, tài nguyên nhập vào, vật lý, camera, âm thanh, dữ liệu lưu và công cụ biên tập. Mục đích là chọn một hợp đồng đủ rõ để nguyên mẫu chạy đúng, đủ nhỏ để kiểm tra, và có đường mở rộng khi thật sự cần.

## 1. Một con số cần có hợp đồng về đại lượng

### Đơn vị không nằm sẵn trong kiểu vector

`Vector3(2, 0, 0)` chỉ là ba thành phần nếu chưa có quy ước đi kèm. Nó có thể là điểm cách gốc 2 m, độ dời 2 cm, vận tốc 2 m/s hoặc hướng không đơn vị. Các giá trị có cùng hình dạng dữ liệu không nhất thiết được cộng hoặc chuyển đổi giống nhau.

Một hợp đồng tối thiểu cho nguyên mẫu 3D có thể là:

| Đại lượng | Quy ước nội bộ của nguyên mẫu | Ví dụ tên trường |
| --- | --- | --- |
| Độ dài và vị trí | Mét | `positionM`, `radiusM` |
| Thời gian mô phỏng | Giây | `dtSec`, `elapsedSec` |
| Vận tốc | Mét/giây | `velocityMps`, `speedMps` |
| Gia tốc | Mét/giây² | `accelerationMps2` |
| Góc trong phép toán | Radian | `yawRad` |
| Góc người thiết kế nhập | Độ, đổi tại ranh giới cấu hình | `yawDeg` |
| Tỷ lệ hình học | Hệ số không đơn vị | `visualScale` |
| Điểm, số mạng, mã ô | Đại lượng rời rạc theo luật | `score`, `cellId` |

Tên biến giúp người đọc nhưng không tự tạo an toàn kiểu. Nếu `positionM` vẫn nhận dữ liệu centimet mà không đổi, tên trường chỉ đang che lỗi. Có thể dùng kiểu bao hoặc hệ thống đơn vị trong dự án lớn; với nguyên mẫu, bộ giải mã cấu hình và các ca kiểm tra cụ thể thường đã tạo được ranh giới hữu ích.

### Chọn đơn vị theo hành vi, không theo độ dài con số

Trong một sân chơi quanh nhân vật cao khoảng 1–2 m, mét thường giúp đọc vận tốc, bán kính và khoảng cách tự nhiên. Một game chiến thuật theo ô có thể chọn một ô làm đơn vị gameplay, nhưng vẫn phải nói một ô tương ứng bao nhiêu mét nếu nối với mô phỏng vật lý hoặc tài nguyên có kích thước thật. Game giao diện 2D có thể dùng pixel logic; pixel logic không phải kích thước vật lý cố định trên mọi màn hình.

Ví dụ, luật “đi 3 ô trong một lượt” không cần giả vờ là mô phỏng liên tục. Có thể lưu ô bằng số nguyên rồi để lớp hiển thị ánh xạ sang vị trí. Điều quan trọng là không dùng khoảng cách pixel sau khi camera zoom để quyết định người chơi có đủ tầm tương tác hay không.

Một số công cụ có quy ước riêng. Tài liệu Unreal nêu centimet cho khoảng cách mặc định và hỗ trợ thiết lập cách hiển thị đơn vị. Đây không phải giấy phép giả định mọi API, mọi plugin và mọi dữ liệu xuất đều tự đổi đúng. Khi tích hợp, đọc hợp đồng của trường hoặc API đang dùng, không suy từ nhãn trong một ô Inspector. [Epic Games: Units of Measurement](https://dev.epicgames.com/documentation/en-us/unreal-engine/units-of-measurement-in-unreal-engine).

### Hai tình huống dễ bị gọi chung là “scale”

**Đổi đơn vị biểu diễn cùng một chuyển động:** Một vật đi 2 m trong 1 s. Khi biểu diễn độ dài bằng centimet, vị trí và độ dời nhân 100; vận tốc thành 200 cm/s; gia tốc 9,81 m/s² thành 981 cm/s². Thời gian vẫn tính bằng giây. Chuyển động vật lý không đổi.

**Làm một vật trong game lớn gấp đôi:** Đây là thay đổi thiết kế hình học, không phải đổi cách ghi đơn vị. Có giữ vận tốc, khối lượng, tầm tương tác, thời gian hoạt ảnh và trọng lực hay không là các quyết định riêng. Không thể kết luận chỉ bằng cách nhân `transform.scale` với 2.

Nếu đổi hệ số độ dài mà giữ đơn vị thời gian, những đại lượng chứa lũy thừa độ dài phải được xét đúng thứ nguyên. Diện tích, thể tích, mật độ và mômen không có cùng hệ số chuyển đổi. Không cần xây mô phỏng khoa học cho mọi game, nhưng cần ghi rõ đại lượng nào là quy tắc giả lập và đại lượng nào cần nhất quán vật lý.

## 2. Chốt hệ trục và hướng đối tượng độc lập với camera

### Hướng lên, tính thuận và hướng tiến là các lựa chọn khác nhau

Bản quy ước của bài dùng:

- Hệ 3D thuận tay phải.
- `+X` là bên phải của hệ chuẩn.
- `+Y` hướng lên.
- Mặt đất nằm trên mặt phẳng `XZ`.
- Một đối tượng có tư thế chuẩn được nhóm quy ước nhìn về `-Z`.
- Góc trong phép toán dùng radian; thứ tự quay phải được ghi riêng nếu dùng Euler.

“Tư thế chuẩn nhìn về `-Z`” là quy ước của **mẫu trong bài**, không phải định lý bắt buộc của mọi định dạng hoặc mọi mesh. Một camera đang nhìn từ bên hông cũng không làm `+X` thế giới đổi nghĩa. Tương tự, một mesh có mặt trước quay theo `+Z` có thể cần một transform con để khớp với root gameplay nhìn về `-Z`.

Ba câu hỏi cần trả lời riêng:

1. Hệ tọa độ đang dùng trục nào làm hướng lên, và có tính thuận nào?
2. Mesh hoặc socket được tác giả coi hướng nào là mặt trước?
3. Lệnh “đi tới” dùng hướng của root, hướng camera hay một hướng thế giới cố định?

Unreal dùng hệ trái tay, trục `Z` hướng lên, `X` tiến và `Y` sang phải trong quy ước Editor được tài liệu mô tả. Vì vậy không thể chép trực tiếp ba thành phần từ dữ liệu khác chỉ vì cả hai đều có trường `x/y/z`. [Epic Games: Coordinate System and Spaces](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinate-system-and-spaces-in-unreal-engine).

### Đổi cơ sở không phải đổi tên trục tùy ý

Giả sử dữ liệu tác giả khai báo hệ thuận tay phải:

- `x` sang phải;
- `y` hướng tiến;
- `z` hướng lên;
- vị trí tính bằng centimet.

Để đưa sang hệ chuẩn riêng của bài, một độ dời được đổi bằng:

```text
xM =  xNguon * 0.01
yM =  zNguon * 0.01
zM = -yNguon * 0.01
```

Đổi chỗ hai trục mà không đổi dấu thích hợp có thể tạo một phép phản chiếu. Việc nhìn một điểm “có vẻ đã đứng đúng” chưa chứng minh hướng quay, pháp tuyến và thứ tự đỉnh tam giác cũng đúng. Với tài nguyên 3D thật, kiểm tra đồng thời hình bất đối xứng, mặt trước/mặt sau, animation, socket và collider. Nếu phép đổi có phản chiếu, cần xử lý đúng hợp đồng winding/tangent của pipeline chứ không tùy tiện đảo riêng một normal.

Đối với hướng không đơn vị, chỉ đổi cơ sở; không nhân centimet thành mét. Đối với vận tốc có đơn vị cm/s, đổi cơ sở và hệ số độ dài, giữ giây. Đối với điểm tương đối một gốc nhập, đổi cơ sở/đơn vị rồi mới cộng gốc tương ứng. Không cộng gốc vào vector hướng.

### Dùng vật chuẩn bất đối xứng

Một khối lập phương không đánh dấu dễ che lỗi. Thay vào đó, tạo một vật kiểm tra có:

- cạnh dài đúng 1 m;
- mũi tên lên trên;
- mặt trước có chữ hoặc hình khác mặt sau;
- điểm neo ở chân;
- một socket lệch sang bên phải.

Sau nhập, kiểm tra số đo và ba hướng độc lập. Nếu collider cao 1,8 m nhưng mesh cao 180 m, đừng chữa bằng việc làm camera lùi ra xa. Camera có thể khiến hình vừa khung, nhưng va chạm, ánh sáng, âm thanh và tốc độ vẫn đang dùng hai hợp đồng khác nhau.

## 3. Xác định ai chuyển đổi và chuyển ở đâu

### Một ranh giới chuẩn hóa, nhiều hệ thống cùng đọc

Một luồng dữ liệu có thể được thiết kế như sau:

```mermaid
flowchart TD
    A["Tài nguyên và cấu hình nguồn"] --> B["Đọc đơn vị, trục và phiên bản"]
    B --> C{"Hợp đồng được hỗ trợ?"}
    C -- "Không" --> D["Từ chối kèm lỗi, không cập nhật dở"]
    C -- "Có" --> E["Đổi một lần sang mét và hệ chuẩn"]
    E --> F["Kiểm tra kích thước và miền hoạt động"]
    F --> G["Luật và dữ liệu có thẩm quyền"]
    G --> H["Tạo snapshot tương đối theo gốc hiển thị"]
    H --> I["Renderer, camera và hiệu ứng"]
    G --> J["Lưu và truyền dữ liệu kèm schema"]
```

Điểm quan trọng không phải số hộp mà là quyền sở hữu:

- Importer nhận dữ liệu có nhãn nguồn, trả dữ liệu chuẩn hoặc lỗi.
- Luật không tự nhân `0.01` tùy nơi gọi.
- Renderer không được lấy tọa độ đã làm tròn để ghi ngược vào luật.
- Dữ liệu lưu có phiên bản quy ước; không ghi một mảng ba số rồi trông chờ người đọc tự đoán.

### Phân biệt ứng dụng tác giả với định dạng đã xuất

Một công cụ tạo hình dùng `Z-up` không có nghĩa mọi tệp nó xuất đều giữ nguyên `Z-up`. Exporter có thể đã chuyển đổi sang quy ước của định dạng, hoặc đặt một transform gốc. Importer tiếp theo cũng có thể áp quy tắc riêng.

Đặc tả glTF quy định độ dài theo mét, góc theo radian và hệ thuận tay phải, với `+Y` hướng lên. Mặt trước tài nguyên của định dạng không nên bị đánh đồng với hướng tiến gameplay tự chọn. Khi đọc glTF, bắt đầu từ hợp đồng glTF và transform được lưu, không tự đổi lại chỉ vì biết ứng dụng tác giả từng dùng centimet. [Khronos: glTF 2.0, Coordinate System and Units](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#coordinate-system-and-units).

Một bảng trách nhiệm nhập/xuất hữu ích hơn một lời dặn “nhớ đúng scale”:

| Ranh giới | Đầu vào | Đầu ra | Bằng chứng |
| --- | --- | --- | --- |
| Công cụ tạo hình → tệp trao đổi | Đơn vị và trục của dự án tác giả | Quy ước định dạng hoặc transform xuất rõ ràng | Vật chuẩn đo được trong tệp nhập lại |
| Tệp → asset engine | Hợp đồng tệp cùng thiết lập importer | Mesh/collider chuẩn của dự án | Chiều cao, mặt trước, socket khớp |
| Cấu hình ngoài → lõi luật | Giá trị có nhãn `cm`, `km/h`, phiên bản | Mét, giây và schema nội bộ | Ca đổi 100 cm → 1 m; 7,2 km/h → 2 m/s |
| Luật → hiển thị | Trạng thái chuẩn có revision | Tọa độ tương đối đúng gốc | Đổi gốc không đổi khoảng cách luật |
| Lưu/mạng → phiên mới | Schema, đơn vị, định danh không gian | Dữ liệu đã xác minh | Không đọc nhầm bản centimet là mét |

## 4. Kích thước bản đồ, vùng hoạt động và miền biểu diễn không giống nhau

### Ít nhất có bốn kích thước cần nói riêng

| Phạm vi | Câu hỏi thiết kế | Ví dụ tự đặt cho một nguyên mẫu |
| --- | --- | --- |
| Không gian gameplay của một khu | Người chơi cần đi, quan sát và tương tác trong vùng nào? | Một sân 64 m × 64 m |
| Phần được mô phỏng tích cực | Có bao nhiêu đối tượng, collider và tác vụ chạy cùng lúc? | Xe, hai bến và vật cản quanh sân |
| Phần được tải vào bộ nhớ | Những khu nào cần sẵn để chuyển tiếp? | Sân hiện tại và một khu kế bên |
| Miền tọa độ/lưu trữ | Vị trí toàn cục lớn tới đâu và cần độ phân giải nào? | Mã khu cùng gốc mét toàn cục |

Tải theo vùng giảm bộ nhớ và công việc đang hoạt động, nhưng **không tự đưa tọa độ của các vật đang chạy về gần 0**. Ngược lại, đổi gốc có thể cải thiện biểu diễn gần người chơi nhưng không làm một triệu collider rẻ hơn. Cần giải quyết đúng loại giới hạn.

Camera cũng có phạm vi riêng. Tăng `far plane` không làm vật thể được tải, không tăng độ chính xác vật lý và có thể tạo thêm vấn đề về phân bố độ sâu. Chỉ đặt tầm nhìn dài khi cảnh và cách chơi cần nó; đo trên cấu hình đích. Đừng mở rộng toàn bộ phạm vi chỉ để che một tài nguyên bị nhập sai đơn vị.

### Chọn kích thước từ một vòng chơi đo được

Bắt đầu bằng một lát chơi:

1. Nhân vật hoặc xe có kích thước bao nhiêu?
2. Tốc độ thường dùng và tốc độ cực đại là bao nhiêu?
3. Một tương tác nhỏ nhất cần phân biệt được dài bao nhiêu?
4. Một hành trình có ý nghĩa mất bao lâu?
5. Có cần nhiều khu cùng hoạt động hay chỉ cần nhìn xa?

Nếu xe đi 2 m/s, tuyến 40 m mất khoảng 20 s khi không có cản trở. Đây là dữ kiện về nhịp chơi; chưa bao gồm thời gian lựa chọn và tương tác. Nếu đổi tuyến thành 4 km mà giữ tốc độ ấy, hành trình thành khoảng 33 phút 20 giây. Việc bản đồ chứa vừa con số 4000 không có nghĩa trải nghiệm đã hợp lý.

Với hình học va chạm, cần biết kích thước collider nhỏ nhất, độ dày vật cản, tốc độ và bước mô phỏng. Với điều khiển, cần biết độ tinh của hành động người chơi. Không có một bán kính thế giới “an toàn cho mọi game” độc lập khỏi các yêu cầu này.

### Tọa độ lớn và sai số

Số thực dấu phẩy động không chia trục số thành các bước đều nhau. Với binary32 thông thường, khoảng cách giữa hai số liên tiếp tăng khi độ lớn tăng. Trong một khoảng có cùng số mũ, bước gần đúng có thể đọc bằng:

```text
bước binary32 ≈ 2^(floor(log2(abs(x))) - 23)
```

Công thức này dùng để hiểu các số chuẩn hóa hữu hạn, không thay cho xử lý riêng 0, số dưới chuẩn hoặc vô cực. Ví dụ ở phía trên `2^20 = 1.048.576`, khoảng cách binary32 là 0,125 đơn vị; quanh 10.000.000 là 1 đơn vị. Nếu một đơn vị là mét, chi tiết vài centimet không còn được lưu đáng tin chỉ bằng một vị trí binary32 toàn cục ở đó.

Đổi đơn vị từ mét sang kilomet làm con số nhỏ hơn nhưng cũng làm một centimet trở thành `0.00001` kilomet. Khi quy đổi về độ dài vật lý, giới hạn tỷ lệ tương đối của cùng kiểu số không tự biến mất. Đổi đơn vị không phải cách chữa phổ quát cho mất chính xác.

Tài liệu Godot về large world nêu tác động của độ chính xác xa gốc, khác biệt độ chính xác theo kiểu dữ liệu và chi phí của lựa chọn tăng độ chính xác. Hãy dùng nó để xác định phép thử trên cấu hình cụ thể, không biến một mốc khoảng cách thành bảo đảm cho mọi renderer hoặc plugin. [Godot: Large world coordinates](https://docs.godotengine.org/en/stable/tutorials/physics/large_world_coordinates.html).

### Các lựa chọn mở rộng

- **Giữ nguyên mẫu nhỏ, gần gốc:** ít cơ chế nhất nếu toàn bộ trải nghiệm nằm trong một khu nhỏ.
- **Lưu toàn cục chính xác hơn, hiển thị tương đối:** trừ một gốc gần camera trước khi chuyển sang kiểu chính xác thấp hơn. Phải giữ phép trừ ở miền chính xác đủ tốt.
- **Khu/ô lớn + tọa độ cục bộ:** lưu định danh khu và độ lệch nhỏ; cần quy tắc biên khu, so khoảng cách và dịch chuyển liên khu.
- **Đổi gốc toàn bộ vùng mô phỏng:** với engine vật lý dùng tọa độ cục bộ, phải đổi đồng bộ các body, joint, snapshot trước/sau, hạt, trail và dữ liệu truy vấn liên quan; chỉ dời camera không đủ.
- **Tính năng large world của engine:** kiểm tra cả API mở rộng, shader, physics và nền tảng đích; không giả định bật một tùy chọn thì mọi hệ thống tự có cùng độ chính xác.

Mỗi cách tạo thêm chi phí kiểm chứng. Chọn cách đơn giản nhất vượt được yêu cầu thật, rồi ghi điều kiện khiến nhóm phải xem lại.

## 5. Ví dụ hoàn chỉnh: hợp đồng không gian cho “Sân thư hai bến”

### Bối cảnh và đầu ra

Đội muốn một xe thư đi từ điểm xuất phát tới bến nhận trong một sân nhỏ. Dữ liệu đặt bến do công cụ tác giả cung cấp bằng centimet, hệ `X phải/Y tiến/Z lên`. Bản đồ tổng có gốc khu rất xa gốc toàn cục, nhưng sân hoạt động chỉ rộng 64 m. Người học cần kiểm tra việc đổi đơn vị/trục, khoảng cách luật và gốc trình bày mà không cần một engine đồ họa.

Dữ liệu và chính sách của **mẫu dạy học tự xây dựng**:

- Gốc khu toàn cục: `(10.000.000, 0, 20.000.000)` mét.
- Xe ở độ lệch nguồn `(100, 200, 0)` cm, bến ở `(100, 600, 0)` cm.
- Sau chuẩn hóa: xe lệch `(1, 0, -2)` m; bến lệch `(1, 0, -6)` m.
- Xe đi 7,2 km/h, tức 2 m/s, hướng về bến; mỗi lệnh mô phỏng nhận `0 < dtSec <= 1`.
- Bến nhận khi tâm xe cách tâm bến không quá 0,25 m; điểm tăng đúng một lần.
- Xe có bán kính dấu chân 0,3 m; toàn bộ dấu chân phải nằm trong sân có nửa cạnh 32 m.
- Lõi luật dùng `Number` JavaScript, giữ tọa độ toàn cục bằng binary64 trong miền giới hạn của mẫu. Snapshot trình bày trừ gốc rồi mới làm tròn binary32.
- Đổi gốc chỉ đổi biểu diễn cho view, không sửa tọa độ có thẩm quyền hay mô phỏng một bước mới.

Đây **không phải** bộ đổi gốc cho physics engine, không mô phỏng va chạm và không có renderer thật. Nó thể hiện đủ đường từ dữ liệu nguồn đến chuyển động và snapshot để kiểm tra hợp đồng. Không lấy kết quả của chương trình làm benchmark large world cho một engine.

Lưu mã dưới đây thành `san-thu.cjs`, dùng Node.js có hỗ trợ private fields và chạy `node san-thu.cjs`. Không cần gói ngoài.

```javascript
"use strict";
const assert = require("node:assert/strict");

const BASIS = "RH_X_RIGHT_Y_UP_FORWARD_NEG_Z";
const SOURCE = "RH_X_RIGHT_Y_FORWARD_Z_UP";
const METRES_PER_UNIT = Object.freeze({ mm: 0.001, cm: 0.01, m: 1, km: 1000 });
const SPEED_TO_MPS = Object.freeze({ "m/s": 1, "cm/s": 0.01, "km/h": 1 / 3.6 });

function finite(value, label) {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new TypeError(`${label}: expected finite number`);
  }
  return value;
}
function vec3(value, label) {
  if (!Array.isArray(value) || value.length !== 3) {
    throw new TypeError(`${label}: expected three components`);
  }
  return value.map((x, i) => finite(x, `${label}[${i}]`));
}
function positive(value, label) {
  finite(value, label);
  if (!(value > 0)) throw new RangeError(`${label}: must be positive`);
  return value;
}
function factor(table, unit) {
  if (!Object.hasOwn(table, unit)) throw new RangeError(`unsupported unit: ${unit}`);
  return table[unit];
}
function lengthM(value, unit) {
  return finite(finite(value, "length") * factor(METRES_PER_UNIT, unit), "metres");
}
function speedMps(value, unit) {
  return positive(positive(value, "speed") * factor(SPEED_TO_MPS, unit), "m/s");
}
function changeBasis(v, basis) {
  const [x, y, z] = vec3(v, "vector");
  if (basis === BASIS) return [x, y, z];
  if (basis === SOURCE) return [x, z, -y];
  throw new RangeError(`unsupported basis: ${basis}`);
}
function importOffset(record) {
  if (record?.schema !== 1 || record.space !== "SITE_OFFSET") {
    throw new TypeError("expected schema 1, SITE_OFFSET");
  }
  const k = factor(METRES_PER_UNIT, record.lengthUnit);
  return changeBasis(record.value, record.basis).map(x => finite(x * k, "offsetM"));
}
function add(a, b) { return a.map((x, i) => x + b[i]); }
function sub(a, b) { return a.map((x, i) => x - b[i]); }
function distance(a, b) { return Math.hypot(...sub(a, b)); }
function frozenVec(v) { return Object.freeze([...v]); }
function nextRevision(value) {
  if (!Number.isSafeInteger(value) || value >= Number.MAX_SAFE_INTEGER) {
    throw new RangeError("revision exhausted");
  }
  return value + 1;
}

class DeliveryWorld {
  #session;
  #anchor;
  #player;
  #target;
  #origin;
  #speed;
  #score = 0;
  #done = false;
  #simRevision = 0;
  #viewRevision = 0;
  #originEpoch = 0;
  #halfExtentM = 32;
  #bodyRadiusM = 0.3;
  #receiveRadiusM = 0.25;

  constructor({ sessionId, anchorGlobalM, spawn, target, speed }) {
    if (typeof sessionId !== "string" || !sessionId.trim()) {
      throw new TypeError("nonempty sessionId required");
    }
    const anchor = vec3(anchorGlobalM, "anchorGlobalM");
    if (anchor.some(x => Math.abs(x) > 30_000_000)) {
      throw new RangeError("anchor outside the teaching model domain");
    }
    const p = importOffset(spawn);
    const q = importOffset(target);
    for (const offset of [p, q]) {
      if (offset[1] !== 0 || [offset[0], offset[2]].some(
        x => Math.abs(x) + this.#bodyRadiusM > this.#halfExtentM
      )) throw new RangeError("footprint outside site or not on ground plane");
    }
    const v = speedMps(speed?.value, speed?.unit);
    if (v > 10) throw new RangeError("speed exceeds prototype budget");
    this.#session = sessionId;
    this.#anchor = anchor;
    this.#player = add(anchor, p);
    this.#target = add(anchor, q);
    this.#origin = [...anchor];
    this.#speed = v;
  }

  authority() {
    return Object.freeze({
      sessionId: this.#session,
      playerGlobalM: frozenVec(this.#player),
      targetGlobalM: frozenVec(this.#target),
      simRevision: this.#simRevision,
      score: this.#score,
      done: this.#done
    });
  }

  step(dtSec) {
    finite(dtSec, "dtSec");
    if (!(dtSec > 0 && dtSec <= 1)) throw new RangeError("0 < dtSec <= 1 required");
    if (this.#done) return Object.freeze({ kind: "IGNORED", reason: "FINISHED" });
    const d = sub(this.#target, this.#player);
    const remaining = Math.hypot(...d);
    const travel = this.#speed * dtSec;
    const next = remaining <= travel
      ? [...this.#target]
      : this.#player.map((x, i) => x + d[i] / remaining * travel);
    const offset = sub(next, this.#anchor);
    if ([offset[0], offset[2]].some(
      x => Math.abs(x) + this.#bodyRadiusM > this.#halfExtentM
    )) throw new RangeError("next footprint outside site");
    const done = distance(next, this.#target) <= this.#receiveRadiusM;
    const simRevision = nextRevision(this.#simRevision);
    const viewRevision = nextRevision(this.#viewRevision);
    // All validation above; commit the accepted result once.
    this.#player = next;
    this.#done = done;
    this.#score += done ? 1 : 0;
    this.#simRevision = simRevision;
    this.#viewRevision = viewRevision;
    return Object.freeze({ kind: done ? "DELIVERED" : "MOVED", score: this.#score });
  }

  rebaseViewNearPlayer() {
    if (this.#origin.every((x, i) => x === this.#player[i])) return false;
    const epoch = nextRevision(this.#originEpoch);
    const viewRevision = nextRevision(this.#viewRevision);
    this.#origin = [...this.#player];
    this.#originEpoch = epoch;
    this.#viewRevision = viewRevision;
    return true;
  }

  frame() {
    // Subtract in binary64 FIRST, then narrow the small relative values.
    const relative = p => sub(p, this.#origin).map(Math.fround);
    return Object.freeze({
      schema: "VIEW_METRES_V1",
      basis: BASIS,
      sessionId: this.#session,
      simRevision: this.#simRevision,
      viewRevision: this.#viewRevision,
      originEpoch: this.#originEpoch,
      originGlobalM: frozenVec(this.#origin),
      playerRelativeM: frozenVec(relative(this.#player)),
      targetRelativeM: frozenVec(relative(this.#target)),
      score: this.#score,
      done: this.#done
    });
  }
}

class ViewMailbox {
  #session;
  #lastRevision = -1;
  #frame = null;
  constructor(sessionId) { this.#session = sessionId; }
  accept(frame) {
    if (frame.sessionId !== this.#session ||
        frame.schema !== "VIEW_METRES_V1" || frame.basis !== BASIS ||
        !Number.isSafeInteger(frame.viewRevision) || frame.viewRevision < 0 ||
        frame.viewRevision <= this.#lastRevision) return false;
    // The producer is DeliveryWorld; its frames and nested vectors are frozen.
    this.#frame = frame;
    this.#lastRevision = frame.viewRevision;
    return true;
  }
  current() { return this.#frame; }
}

const sourcePoint = value => ({
  schema: 1, space: "SITE_OFFSET", lengthUnit: "cm", basis: SOURCE, value
});
const config = {
  sessionId: "MAIL-01",
  anchorGlobalM: [10_000_000, 0, 20_000_000],
  spawn: sourcePoint([100, 200, 0]),
  target: sourcePoint([100, 600, 0]),
  speed: { value: 7.2, unit: "km/h" }
};

assert.deepEqual(importOffset(config.spawn), [1, 0, -2]);
assert.deepEqual(importOffset(config.target), [1, 0, -6]);
assert.equal(lengthM(100, "cm"), 1);
assert.equal(speedMps(7.2, "km/h"), 2);
assert.deepEqual(changeBasis([0, 1, 0], SOURCE), [0, 0, -1]);
assert.throws(() => importOffset({ ...config.spawn, lengthUnit: "unknown" }));
assert.throws(() => importOffset({ ...config.spawn, space: "GLOBAL" }));

const world = new DeliveryWorld(config);
const view = new ViewMailbox("MAIL-01");
const start = world.authority();
assert.equal(distance(start.playerGlobalM, start.targetGlobalM), 4);
assert(view.accept(world.frame()));
assert.equal(world.step(1).kind, "MOVED");
const beforeShift = world.authority();
const oldFrame = world.frame();
assert.deepEqual(oldFrame.playerRelativeM, [1, 0, -4]);
assert(view.accept(oldFrame));
assert(world.rebaseViewNearPlayer());
assert.deepEqual(world.authority(), beforeShift);
const shiftedFrame = world.frame();
assert.deepEqual(shiftedFrame.playerRelativeM, [0, 0, 0]);
assert.deepEqual(shiftedFrame.targetRelativeM, [0, 0, -2]);
assert(view.accept(shiftedFrame));
assert.equal(view.accept(oldFrame), false);
assert.equal(world.step(1).kind, "DELIVERED");
assert.equal(world.step(1).kind, "IGNORED");
assert.equal(world.authority().score, 1);
assert(view.accept(world.frame()));
assert.deepEqual(view.current().playerRelativeM, [0, 0, -2]);
const finalState = world.authority();
assert.throws(() => world.step(NaN));
assert.deepEqual(world.authority(), finalState);
assert(Object.isFrozen(finalState.playerGlobalM));

const tooFar = { ...config, target: sourcePoint([3200, 0, 0]) };
assert.throws(() => new DeliveryWorld(tooFar));
const lostDetail = Math.fround(10_000_000 + 0.1) - Math.fround(10_000_000);
const relativeDetail = Math.fround((10_000_000 + 0.1) - 10_000_000);
assert.equal(lostDetail, 0);
assert(relativeDetail > 0.09 && relativeDetail < 0.11);
console.log(JSON.stringify({
  startDistanceM: 4,
  afterShiftDistanceM: distance(beforeShift.playerGlobalM, beforeShift.targetGlobalM),
  finalScore: finalState.score,
  finalRelativeM: view.current().playerRelativeM,
  lostDetail,
  relativeDetail,
  result: "PASS"
}, null, 2));
```

### Dấu vết nghiệm thu

| Mốc | Độ lệch xe so với gốc khu, m | Khoảng cách tới bến, m | Tọa độ xe trong frame, m | Điểm |
| --- | --- | --- | --- | --- |
| Bắt đầu | `(1, 0, -2)` | 4 | `(1, 0, -2)` | 0 |
| Sau 1 s | `(1, 0, -4)` | 2 | `(1, 0, -4)` | 0 |
| Đổi gốc view về xe | Không đổi | 2 | `(0, 0, 0)` | 0 |
| Sau thêm 1 s | `(1, 0, -6)` | 0 | `(0, 0, -2)` | 1 |
| Gửi thêm bước sau khi xong | Không đổi | 0 | Không đổi | 1 |

Hai frame trước và sau đổi gốc có thể mang cùng `simRevision` nhưng khác `viewRevision`. View nhận frame mới trước rồi gặp frame cũ phải từ chối frame cũ. Nếu không, hình có thể giật ngược dù luật không hề đổi. Định danh phiên ngăn frame của một lượt chơi khác được nhận chỉ vì có revision lớn.

### Vì sao chọn những ranh giới này?

1. **Đổi đơn vị và cơ sở tại đầu vào:** toàn bộ phép đo luật phía sau dùng mét; không có nhánh centimet bên trong chuyển động.
2. **Gốc khu khác gốc hiển thị:** bounds thuộc sân, không trôi theo camera hay thao tác đổi gốc view.
3. **Tọa độ có thẩm quyền không lấy từ binary32:** phần làm tròn chỉ nằm ở snapshot; renderer không trở thành nơi quyết định khoảng cách nhận thư.
4. **Đổi gốc có revision riêng:** không giả một bước vật lý, không chạy thưởng, vẫn loại được frame cũ.
5. **Kiểm tra toàn dấu chân:** giới hạn một sân không chỉ là tâm xe nằm trong khoảng; xe bán kính 0,3 m đặt tâm ở `x = 32` m phải bị từ chối.
6. **Điểm đi cùng chuyển trạng thái đã chốt:** sau `done`, gửi lại `step` không cộng thêm điểm. Việc view đổi gốc hay bỏ frame không liên quan quyền nhận điểm.

Mẫu dùng cú pháp và các cấu trúc tự viết cho dễ quan sát, không mô phỏng importer glTF thật. `SOURCE` là tên một hợp đồng nguồn giả định; không phải lời khẳng định mọi tệp từ một công cụ bất kỳ đều có quy ước đó.

### Những biên cần thử khi ghép vào engine

- Dữ liệu đã được importer đổi sang mét phải không bị đổi lần nữa.
- Một vật ở rìa vùng hoạt động phải dùng cùng quy tắc bounds với collider thực.
- Sau đổi gốc, kiểm tra cả snapshot trước/sau của nội suy. Trộn hai snapshot khác gốc làm hình đi qua một quãng không có thật.
- Nếu vật lý dùng float cục bộ, dời đồng bộ cả vùng mô phỏng tại một mốc an toàn; mã trên chỉ dời view nên chưa giải quyết bước đó.
- Với mạng, gói tin phải nói rõ nó mang vị trí toàn cục, khu+cục bộ hay tương đối một gốc có ID. Không gửi “tọa độ hiện tại của client” mà bỏ thông tin gốc.
- Với lưu trữ, lưu vị trí có nghĩa theo schema và định danh khu; không dùng vị trí view như nguồn chuẩn cho lần tải sau.

## 6. Đưa quyết định đơn vị và kích thước vào quy trình làm việc

### Một phiếu quy ước ngắn

Thay vì tản mát trong tên hàm, giữ một phiếu thuộc tài liệu dự án:

```yaml
spatialContract: MAIL_WORLD_V1
lengthUnit: metre
timeUnit: second
angleUnitInMath: radian
basis: right_handed_y_up
gameplayForward: negative_z
sourceOffsets:
  schema: 1
  lengthUnit: centimetre
  basis: right_handed_z_up_y_forward
activeSite:
  widthM: 64
  depthM: 64
smallestRelevantDetailM: 0.05
presentation:
  usesRelativeOrigin: true
  frameCarriesOriginEpoch: true
```

Đây là ví dụ phiếu, không phải một chuẩn YAML mà engine tự đọc. Nếu dự án dùng nó làm cấu hình thật, phải có validation và người chịu trách nhiệm cập nhật. `smallestRelevantDetailM` là yêu cầu cần thử, không phải một thuộc tính tự khiến engine giữ đúng 5 cm.

### Từ phiếu tới bằng chứng

Chọn một cảnh kiểm tra nhỏ có xe, vật chuẩn, bến và vật cản. Thử lần lượt:

1. Đo chiều cao/chiều rộng tài nguyên sau import bằng công cụ đo của engine.
2. Đi đúng 2 m trong 1 s thời gian mô phỏng theo cấu hình, đối chiếu với thước trong scene.
3. Quay về ba hướng khác nhau để phát hiện đảo trục hoặc mặt trước bị bù hai lần.
4. Đặt cùng tương tác ở gần gốc và tại vị trí xa nhất dự kiến, không đổi các tham số còn lại.
5. Thử ở rìa khu, khi chuyển khu và sau tải lại dữ liệu.
6. Đối chiếu bản chạy độc lập trên nền tảng đích, không chỉ hình trong Editor.

Ghi phiên bản engine, thiết lập precision, renderer, plugin vật lý và bản xuất. Nếu dùng nhánh tài liệu `stable`, cần chốt phiên bản thực của dự án để báo cáo sau này không lẫn với tài liệu đã thay đổi.

### Khi nào phải xem lại quy ước?

Xem lại khi có bằng chứng như: game thêm phương tiện nhanh hơn đáng kể; người chơi cần tương tác với chi tiết nhỏ hơn; mở rộng bản đồ nhiều bậc độ lớn; thêm mô phỏng trên máy chủ; đổi định dạng asset; hay một nền tảng dùng precision khác. Không âm thầm đổi từ mét sang centimet giữa dự án vì một scene đang trông “quá nhỏ”.

Một thay đổi hợp đồng cần kế hoạch chuyển dữ liệu: phiên bản cũ được đọc thế nào, ai đổi save/config, tài nguyên nào phải import lại, bản mạng nào không còn tương thích và ca kiểm tra nào chứng minh chuyển xong. Đổi một nhãn không phải là chuyển dữ liệu.

## Lỗi thường gặp và cách sửa

| Cách làm hoặc biểu hiện | Vì sao gây sai | Hướng xử lý cụ thể |
| --- | --- | --- |
| Mesh lệch scale nên sửa bằng cách lùi camera | Chỉ che khác biệt hiển thị; vật lý, khoảng cách và ánh sáng vẫn không cùng tỷ lệ | Đo vật chuẩn, tìm ranh giới đổi đơn vị và sửa đúng importer/cấu hình |
| Cả importer lẫn script cùng nhân `0.01` | Một kích thước 100 cm có thể thành 0,01 m | Giao một nơi chuẩn hóa; lưu trạng thái hợp đồng sau chuẩn hóa và test 100 cm → 1 m |
| Chỉ đổi nhãn `cm` thành `m` trong dữ liệu | Giá trị số không thay đổi nhưng ý nghĩa thay đổi 100 lần | Chuyển dữ liệu có phiên bản, kiểm tra chiều dài và tốc độ mẫu |
| Đổi `Y-up` sang `Z-up` bằng một phép hoán đổi không kiểm dấu | Có thể làm phản chiếu mặt và đảo hướng quay | Viết ánh xạ cơ sở; thử vật bất đối xứng, winding và socket |
| Chuẩn hóa vector vị trí để “đúng hướng” | Mất độ lớn khoảng cách | Tách điểm, độ dời và hướng; chỉ chuẩn hóa hướng khi hợp đồng cần |
| Đưa tọa độ toàn cục vào float trước rồi mới trừ camera | Chi tiết đã mất trước phép trừ | Trừ gốc trong miền đủ chính xác rồi mới thu hẹp kiểu |
| Streaming đã bật nên bỏ kiểm tra precision | Vật đang hoạt động vẫn có thể mang tọa độ rất lớn | Kiểm tra tọa độ thực và dấu vết ở biên xa; chọn chiến lược gốc/precision riêng |
| Đổi gốc nhưng chỉ cập nhật transform hiện tại | Nội suy, trail hoặc truy vấn cũ có thể còn ở gốc trước | Đổi đồng bộ dữ liệu liên quan, đánh dấu epoch và reset lịch sử khi cần |
| Giới hạn tâm trong sân nhưng bỏ bán kính vật | Hình hoặc collider chui ra ngoài dù tâm hợp lệ | Kiểm tra toàn footprint theo luật và hình collider cần bảo vệ |

## Bài thực hành

### Bài 1. Đổi đơn vị hay thay đổi thiết kế?

Một cấu hình nguồn ghi chiều cao xe 160 cm, tốc độ 540 cm/s, gia tốc tối đa 120 cm/s² và cooldown 250 ms. Lõi mới dùng mét và giây. Hãy ghi đủ bốn giá trị sau đổi. Sau đó nhóm muốn làm hình xe lớn gấp đôi nhưng giữ tốc độ vật lý cũ: nêu ít nhất ba quyết định không được tự suy từ thay đổi mesh scale.

### Bài 2. Đổi cơ sở có hướng

Dùng đúng quy ước `SOURCE` trong mẫu và gốc khu `(1000, 0, -500)` m. Một bến có độ lệch nguồn `(250, -400, 100)` cm. Một hướng không đơn vị trong hệ nguồn là `(0, 1, 0)`.

Tính điểm bến toàn cục theo hệ chuẩn của bài và hướng sau đổi. Giải thích vì sao hướng không được cộng gốc hoặc nhân `0.01`. Chỉ ra một phép kiểm tra với vật bất đối xứng để xác nhận mặt trước và socket không bị đảo.

### Bài 3. Đổi gốc không được đổi cuộc chơi

Khởi tạo một `DeliveryWorld(config)` mới với cấu hình của mẫu, chưa chạy bước nào; dùng một `ViewMailbox` mới cùng phiên. Gọi theo thứ tự: `step(1)`, giữ frame A, `rebaseViewNearPlayer()`, giữ frame B, `step(1)`, giữ frame C. View nhận lần lượt B, A, C, B.

Lập bảng cho bốn lần nhận: frame nào được nhận/từ chối, tọa độ xe mà view giữ sau lần đó và điểm được hiển thị. Nêu dữ liệu nào của luật phải không đổi tại riêng bước rebase, và vì sao `Math.fround(global)` trước phép trừ không tương đương với làm tròn độ lệch.

### Bài 4. Nghiệm thu một đợt nhập tài nguyên hỗn hợp

Một khu mới có gốc toàn cục `(10000000, 0, 20000000)` m, nửa chiều rộng/sâu 8 m và footprint tròn bán kính 0,4 m. Quy tắc nghiệm thu yêu cầu toàn footprint nằm trong khu, giữ chi tiết 0,05 m và không cập nhật kho tài nguyên nếu bất kỳ bản ghi nào của lô bị từ chối. Đây là dữ liệu độc lập với `DeliveryWorld`; hãy dùng các giới hạn vừa cho, không dùng giới hạn 32 m của mẫu.

Mỗi bản ghi sau mang độ lệch so với gốc khu, không phải điểm toàn cục. `RAW_V1` quy định đơn vị cm và cơ sở `SOURCE`; `CANONICAL_V1` quy định đơn vị m và cơ sở chuẩn của bài. Mọi schema khác đều chưa được hỗ trợ.

| Bản ghi | Schema | Giá trị độ lệch |
| --- | --- | --- |
| R1 | `RAW_V1` | `(750, 100, 0)` |
| R2 | `CANONICAL_V1` | `(7.5, 0, -1)` |
| R3 | `RAW_V1` | `(780, 0, 0)` |
| R4 | `LEGACY_UNKNOWN` | `(100, 0, 0)` |

Nộp bảng cho từng bản ghi: độ lệch chuẩn nếu xác định được, kết quả kiểm footprint và quyết định của cả lô. Đề xuất trình tự xử lý để R2 không bị đổi đơn vị lần nữa và lô lỗi không ghi dở. Sau đó đánh giá cách lưu vị trí toàn cục trực tiếp bằng binary32 so với lưu toàn cục binary64 và tạo view tương đối, với yêu cầu chi tiết 0,05 m; nêu ít nhất ba ca hồi quy và một nguyên tắc chuyển schema khi sau này đổi hợp đồng.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** Chiều cao `1,6 m`; tốc độ `5,4 m/s`; gia tốc `1,2 m/s²`; cooldown `0,25 s`. Đây là cùng các đại lượng được ghi bằng đơn vị khác. Khi phóng to mesh, phải chốt lại collider/footprint, độ cao camera hoặc vị trí socket, tầm tương tác và khả năng đi qua cửa. Khối lượng hoặc hoạt ảnh cũng không tự được quyết định bởi scale. Nếu chỉ đổi visual child, tốc độ luật có thể vẫn 5,4 m/s nhưng cần thử khả năng đọc chuyển động và va chạm.

**Bài 2.** Độ lệch chuẩn là `(2,5, 1, 4)` m, nên điểm toàn cục là `(1002,5, 1, -496)` m. Hướng nguồn trở thành `(0, 0, -1)`, không có đơn vị độ dài. Cộng gốc sẽ biến nó thành điểm; nhân hệ số centimet làm thay đổi độ dài hướng mà không phải phép đổi đơn vị phù hợp. Thử một mesh có mũi tên mặt trước và socket ở phía phải, rồi xác nhận cả hướng tiến và vị trí socket sau import; chỉ thử tâm hoặc khối đối xứng không đủ.

**Bài 3.** A có `viewRevision = 1`, origin epoch 0, xe `(1, 0, -4)` so với gốc khu và điểm 0. B có `viewRevision = 2`, origin epoch 1, xe tương đối `(0, 0, 0)`, điểm 0. C có `viewRevision = 3`, xe tương đối `(0, 0, -2)`, điểm 1.

| Thứ tự nhận | Kết quả | Tọa độ view giữ | Điểm view |
| --- | --- | --- | --- |
| B | Nhận, revision 2 mới | `(0, 0, 0)` | 0 |
| A | Từ chối, revision 1 cũ | `(0, 0, 0)` | 0 |
| C | Nhận, revision 3 mới | `(0, 0, -2)` | 1 |
| B | Từ chối, revision 2 cũ | `(0, 0, -2)` | 1 |

Tại rebase, tọa độ toàn cục xe/bến, khoảng cách còn lại 2 m, điểm, `done` và `simRevision` đều phải giữ nguyên. Chỉ thông tin biểu diễn thay đổi. Làm tròn global trước có thể xóa chênh lệch nhỏ ở độ lớn hàng triệu; trừ gốc sau không khôi phục được phần đã mất. Mẫu chứng minh bằng hai phép tính riêng, không dựa vào việc hình “có vẻ mượt”.

**Bài 4.** Bảng kiểm trên từng bản ghi như sau; “đạt” không có nghĩa được ghi riêng khi cả lô còn lỗi.

| Bản ghi | Độ lệch chuẩn (m) | Kiểm footprint / kết quả |
| --- | --- | --- |
| R1 | `(7.5, 0, -1)` | `7.5 + 0.4 = 7.9 ≤ 8` và `1 + 0.4 = 1.4 ≤ 8`: đạt |
| R2 | `(7.5, 0, -1)` | Giữ nguyên vì đã đúng hợp đồng; kiểm giống R1: đạt |
| R3 | `(7.8, 0, 0)` | `7.8 + 0.4 = 8.2 > 8`: từ chối vì footprint ra ngoài |
| R4 | Không xác định | Từ chối schema không hỗ trợ, không đoán đơn vị hoặc trục |

Cả lô bị từ chối nên kho cũ phải giữ nguyên, kể cả R1 và R2. Trình tự hợp lý: phân loại schema → kiểm cấu trúc/số hữu hạn → chuyển đúng adapter vào vùng tạm chuẩn → kiểm footprint và toàn bộ lô → commit nguyên lô. Dữ liệu chuẩn trong vùng tạm có nhãn riêng, không đi lại qua adapter nguồn; không tự gắn nhãn chuẩn lên số chưa chuyển.

Ở thành phần cỡ `10000000` m, bước binary32 là 1 m, lớn hơn chi tiết 0,05 m; ở `20000000` m bước còn lớn hơn. Vì vậy lưu trực tiếp toàn cục bằng binary32 không đạt yêu cầu. Với binary64 cho mô hình có thẩm quyền, lấy độ lệch so với gốc gần trước rồi mới `Math.fround` cho view giữ được các độ lệch nhỏ trong phạm vi khu này; vẫn phải thử renderer và vật lý thật, không suy từ kiểu số JavaScript rằng engine đã đạt. Ba ca hồi quy tối thiểu: R1/R2 phải cho cùng vị trí chuẩn và cùng bounds; R3 hoặc R4 lỗi phải giữ kho nguyên vẹn; hai điểm cách nhau 0,05 m gần gốc và ở gốc xa phải giữ được khoảng cách luật và biểu diễn theo ngân sách đã chốt. Khi đổi hợp đồng, tạo schema mới và adapter chuyển có kiểm chứng; không đổi nhãn schema của save cũ rồi coi số cũ là dữ liệu mới.

</details>

## Câu hỏi tự kiểm tra

1. Đổi số đo từ centimet sang mét khác gì với phóng mesh lớn gấp hai? Vì sao collider không được quyết định chỉ bằng hình nhìn thấy?
2. Biết một hệ là tay phải và Y-up đã đủ để suy hướng tiến của gameplay, mặt trước mesh và hướng nhìn camera chưa?
3. Tài nguyên được tác giả dựng bằng centimet nhưng xuất thành glTF hợp lệ. Có nên luôn nhân vị trí đọc được từ tệp với `0.01` không? Cần kiểm tra ranh giới nào?
4. Vì sao bật streaming cho bản đồ lớn không tự bảo đảm vật đang hoạt động giữ được chi tiết va chạm nhỏ?
5. Hai biểu thức `Math.fround(global - origin)` và `Math.fround(global) - Math.fround(origin)` khác nhau ở đâu? Khi nào phần sai khác đã không thể khôi phục?
6. Một frame có `simRevision` không đổi nhưng `viewRevision` và `originEpoch` tăng có hợp lệ không? Nội suy giữa hai epoch cần xử lý thế nào?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Đổi đơn vị giữ nguyên đại lượng vật lý bằng một giá trị số khác; phóng mesh là thay đổi kích thước hình hoặc đối tượng. Collider, footprint và socket có thể nằm ở các nhánh transform khác nhau, nên phải đo và chọn chúng có đổi cùng hay không; camera không chứng minh được kích thước va chạm.
2. Chưa đủ. Tay phải và trục lên không chốt mọi quy ước semantic về mặt trước; mesh còn có transform import và camera có hướng riêng. Phải khai báo các hướng đó, rồi thử vật bất đối xứng cùng socket thay vì chỉ nhìn một khối lập phương.
3. Không. glTF quy định mét cho độ dài; exporter có thể đã chuyển số hoặc đặt transform để thể hiện đúng kích thước. Cần kiểm tra tệp sau xuất, transform và importer có áp dụng chuyển đổi nào, rồi đo vật chuẩn sau import. Nhân thêm theo đơn vị tác giả có thể đổi hai lần.
4. Streaming chủ yếu quyết định phần dữ liệu được tải/hoạt động; nó không nhất thiết làm nhỏ tọa độ mà vật lý và renderer sử dụng. Phải đo precision ở vùng xa đang thực sự mô phỏng, rồi chọn biểu diễn cục bộ, đổi gốc hoặc precision thích hợp cho các hệ cần nó.
5. Biểu thức đầu giữ chênh lệch trong miền đủ chính xác trước khi thu hẹp; biểu thức sau có thể làm hai số lớn thành cùng giá trị binary32 trước phép trừ. Phần chi tiết đã bị làm tròn mất không thể lấy lại bằng phép trừ tiếp theo; cũng cần bảo đảm `global`/`origin` đầu vào chưa mất chi tiết trước đó.
6. Hợp lệ khi chỉ đổi gốc view: trạng thái luật không chạy thêm bước nhưng snapshot mới phải có thứ tự riêng. Trước nội suy, đưa cả hai snapshot về cùng gốc trong miền đủ chính xác, hoặc reset lịch sử tại epoch mới; không trộn trực tiếp tọa độ cục bộ khác gốc. Với producer tin cậy trong mẫu, mailbox chọn cả frame mới theo `viewRevision`, không ráp rời các trường từ hai frame.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ đơn vị độ dài, thời gian, góc và các đại lượng dẫn xuất của từng ranh giới API.
- [ ] Khai báo tay hệ trục, trục lên, hướng tiến gameplay, mặt trước asset và hướng camera mà không suy chúng là một.
- [ ] Xác nhận đúng một adapter chuẩn hóa nguồn; test 100 cm thành 1 m và dữ liệu đã chuẩn không bị nhân lần nữa.
- [ ] Dùng vật chuẩn bất đối xứng để kiểm chiều dài, hướng quay, socket và winding sau import.
- [ ] Kiểm toàn footprint tại bốn mép/góc của vùng hoạt động, không chỉ kiểm tâm đối tượng.
- [ ] Đo quãng đường/thời gian của một vòng chơi cụ thể trước khi chốt kích thước bản đồ và ngân sách vùng tải.
- [ ] Thử cùng chi tiết nhỏ nhất ở gần gốc và vị trí xa nhất dự kiến trên nền tảng đích, ghi sai lệch đo được.
- [ ] Chứng minh phép trừ gốc diễn ra trước khi thu hẹp precision; không đưa tọa độ binary32 đã mất chi tiết về làm dữ liệu luật.
- [ ] Kiểm đổi gốc không đổi điểm, vị trí luật hoặc revision mô phỏng; snapshot mới mang schema, phiên, revision và epoch cần thiết.
- [ ] Thử frame cũ/trùng/sai phiên, nội suy qua epoch và lịch sử hiệu ứng; xác minh không trộn dữ liệu khác gốc.
- [ ] Từ chối số không hữu hạn, schema/đơn vị không hỗ trợ và lô lỗi mà không ghi dở trạng thái; có kế hoạch chuyển save khi đổi hợp đồng.
- [ ] Ghi phiên bản engine, physics và thiết lập precision đã kiểm; phân biệt bằng chứng của mẫu Node với kết quả tích hợp renderer/vật lý thật.

## Ghi nhớ khi chọn một quy ước không gian

- Ghi rõ đại lượng và đơn vị trước khi sửa số.
- Tách hệ trục, mặt trước của asset và hướng tiến của gameplay.
- Chuẩn hóa ở một ranh giới có chủ sở hữu; không đổi lần nữa ở nơi sử dụng.
- Kích thước bản đồ, vùng hoạt động, vùng tải và miền precision là những quyết định khác nhau.
- Chọn phạm vi từ một vòng chơi có thể đo; mở rộng khi có nhu cầu và bằng chứng.
- Đổi gốc là đổi cách biểu diễn, không phải phần thưởng, bước vật lý hay dịch chuyển gameplay.
- Dữ liệu lưu, mạng và snapshot phải mang đủ phiên bản/không gian để người nhận không đoán.

## Tài liệu tham khảo

- [Khronos — glTF 2.0: Coordinate System and Units](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#coordinate-system-and-units): đối chiếu đơn vị độ dài/góc và hệ tọa độ của tệp trao đổi; không suy quy ước tệp chỉ từ ứng dụng tác giả.
- [Epic Games — Units of Measurement](https://dev.epicgames.com/documentation/en-us/unreal-engine/units-of-measurement-in-unreal-engine): tra đại lượng và thiết lập đơn vị được Unreal mô tả; kiểm tra hợp đồng API cụ thể khi chuyển giá trị.
- [Epic Games — Coordinate System and Spaces](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinate-system-and-spaces-in-unreal-engine): đối chiếu hệ trái tay, trục Z-up và các hướng của Editor trước khi nhập dữ liệu từ một cơ sở khác.
- [Godot Engine — Large world coordinates](https://docs.godotengine.org/en/stable/tutorials/physics/large_world_coordinates.html): tra nguyên nhân giảm precision xa gốc, kiểu số, chi phí và giới hạn khi chọn giải pháp large world. Chốt tài liệu theo phiên bản engine thực dùng vì nhánh `stable` có thể đổi.
- [Godot Engine — Importing 3D scenes](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_3d_scenes/index.html): điểm vào tài liệu định dạng, quy ước xuất và cấu hình importer; dùng để xác định nơi chịu trách nhiệm chuyển đổi và kiểm tra tài nguyên.
