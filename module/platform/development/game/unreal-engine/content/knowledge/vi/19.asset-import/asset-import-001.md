# Chuẩn bị tỷ lệ, trục tọa độ và quy ước xuất tài nguyên từ công cụ bên ngoài

> **Trọng tâm:** Một bục trưng bày có kích thước đúng trong phần mềm dựng hình vẫn có thể vào Unreal với chiều cao sai, mặt trước quay lệch hoặc điểm đặt nằm giữa vật thể. Chuẩn bị tài nguyên không kết thúc ở việc tạo được tệp FBX. Cần một hợp đồng về đơn vị, hướng, origin, phạm vi xuất và cách kiểm lại kết quả.
>
> **Nguyên tắc cốt lõi:** Chỉ có một chuỗi chuyển đổi đã được kiểm chứng cho một loại tài nguyên và một bộ phiên bản. Không dùng Scale của Actor, một lần xoay tay trong level hoặc đổi tên “final” để che sai khác trong nguồn hay thiết lập xuất–nhập.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt kích thước mong muốn, tọa độ trong mesh, transform của object và đơn vị hiển thị.
- Mô tả hướng trước, phải, trên bằng dấu và trục thay vì chỉ nói “dựng đứng”.
- Chuẩn bị origin và hình học để tài nguyên đặt lên sàn mà không cần offset bù không được ghi.
- Dựng bộ mẫu bất đối xứng, đủ để phát hiện sai tỷ lệ, đổi trục, đảo dấu và lệch điểm đặt.
- Xuất một object mỗi tệp, chốt rõ exporter, định dạng, phiên bản và các lựa chọn có thể làm thay đổi dữ liệu.
- Nhập vào vùng thử của Unreal, kiểm local bounds ở scale đơn vị và tách kiểm hình học khỏi chất lượng hình ảnh.
- Bàn giao một preset có bằng chứng, cùng source, manifest và giới hạn áp dụng; từ chối mở rộng sang cả thư viện khi mẫu chưa đạt.

Đây là bài **Nhập tài nguyên** trong module phát triển trò chơi bằng Unreal Engine với Blueprint và C++. Ví dụ chọn Blender 4.5 làm DCC và Unreal Editor làm đích. Người dùng công cụ khác vẫn có thể giữ hợp đồng đầu ra, nhưng phải tạo một hồ sơ xuất riêng, không chép tên nút của Blender sang phần mềm khác.

**Giới hạn xác nhận:** nội dung là đặc tả để dựng lại. Chưa tạo tệp Blender, xuất FBX, nhập Unreal, biên dịch Blueprint hay đo dữ liệu của bộ mẫu này. Tất cả hàng thực nghiệm bắt đầu bằng **NOT RUN**. Giá trị kỳ vọng là oracle của bài, không phải log đã chạy. Tài nguyên chỉ là đồ trang trí trong bảo tàng ảo, không phải bản vẽ chế tạo ngoài đời.

## 1. Bốn câu hỏi phải trả lời trước khi mở hộp thoại Export

### 1.1. “Cao một mét” nằm ở lớp nào?

Câu “cao một mét” có thể chỉ một con số trên thanh Dimensions, một chiều dài giữa hai đỉnh, một object đã bị scale bởi parent hoặc một hình ảnh cạnh nhân vật. Bốn bằng chứng ấy không thay thế nhau.

Với fixture không có parent, modifier hay animation của bài, độ dài object-space được nhân bởi scale của object, qua quy ước đơn vị và chuyển đổi của pipeline, rồi qua transform của instance trong Unreal. Nếu chỉ nhìn kết quả cuối, nhiều lỗi có thể bù nhau: mesh lớn gấp 100 nhưng Actor nhỏ 0,01 vẫn có vẻ vừa.

Tài liệu [Units of Measurement, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/units-of-measurement-in-unreal-engine?application_version=5.6) cho biết đơn vị khoảng cách mặc định là centimet. Bài chốt đầu ra theo cm, không đổi phần hiển thị Units để hợp thức hóa dữ liệu nhập sai.

Hợp đồng đơn giản của một thanh dài 1 m là: khi thành asset Unreal, với instance scale (1,1,1), khoảng cách tương ứng phải là 100 cm. Đây là yêu cầu chấp nhận, chưa là khẳng định exporter đang thực hiện đúng.

### 1.2. “Đứng đúng” chưa đủ để biết mặt trước

Một khối hộp đều có thể trông đúng sau nhiều phép xoay khác nhau. Một bảng vuông, hai mặt giống nhau cũng có thể bị quay lưng mà người kiểm không nhận ra. Vì vậy cần vật mẫu có ba phương khác nhau và dấu âm/dương rõ.

Theo [Coordinate System and Spaces, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinate-system-and-spaces-in-unreal-engine?application_version=5.6), Unreal dùng Z-up, hệ tọa độ thuận tay trái; +X là trước, +Y là phải và +Z là trên. Đó là quy ước của đích. Nó không tự cho biết một exporter cụ thể sẽ chuyển mesh Blender của bạn thế nào.

Trong source của bài, ta **tự quy ước** phía trước của đồ trưng bày là -Y, bên phải là +X và trên là +Z. Đây là mô tả hình học được chọn cho fixture, không phải cam kết mọi file Blender đều có mặt trước ấy. Khi nhìn asset Unreal ở transform đơn vị, yêu cầu là thanh FRONT hướng +X, RIGHT hướng +Y, UP hướng +Z.

### 1.3. “Pivot ở chân” là một yêu cầu về nguồn, không phải mẹo kéo gizmo

Origin của object, tâm bounding box và vị trí đặt trong level có thể khác nhau. Bục lệch mặt trên của bài cố ý có tâm bounds lệch khỏi chân. Nếu bấm Origin to Geometry chỉ vì thấy tiện, bạn đã đổi hợp đồng.

Tài liệu [Object Origin của Blender](https://docs.blender.org/manual/nb/4.5/scene_layout/object/origin.html) phân biệt việc dời geometry với dời origin. Trong fixture, origin ở (0,0,0) và đáy hình học ở Z=0. Không dùng Origin to Geometry sau khi đã chốt bảng tọa độ.

Ở Unreal, kéo pivot offset của một Actor không phải bằng chứng origin của Static Mesh đã đúng cho mọi instance. Bài không dùng pivot offset để sửa asset. Bất kỳ thao tác sửa nguồn hay nhập làm đổi pivot đều cần lượt kiểm mới.

### 1.4. “Xuất đúng file” chưa có nghĩa xuất đúng tập đối tượng

Tệp có thể chứa cả camera, mặt sàn tham chiếu, bản high-poly, một bản backup ẩn hoặc nhiều object với transform khác nhau. Một ảnh DCC đẹp không chứng minh Selection Only đang chứa đúng thứ.

Fixture yêu cầu mỗi FBX có **một mesh object**, không parent, không armature, không helper, không collision tự đặt tên và không texture nhúng. Dùng object riêng cho từng mẫu, nhưng từng object được biên soạn ở gốc. Không dịch bốn mẫu ra bốn góc trong source rồi quên đưa về khi xuất.

Mục tiêu đầu tiên là kiểm chuỗi hình học cơ bản. Vật liệu nâng cao, lightmap, LOD, animation, rig và custom collision là các hợp đồng khác; chúng không được ngầm coi là đã qua kiểm tra bởi bài này.

## 2. Mô hình dữ liệu: nguồn, tệp trao đổi, asset và instance

### 2.1. Tách năm lớp thông tin

| Lớp | Câu hỏi | Dữ kiện cần giữ |
|---|---|---|
| Ý định | Vật phải lớn và hướng thế nào? | Kích thước, trước/phải/trên, điểm đặt |
| Source DCC | Đỉnh và object đang lưu gì? | Mesh, origin, transform, scene units |
| Export | Phạm vi nào được đổi và ghi? | Object được chọn, axes, scale, định dạng |
| Import | Unreal diễn giải tệp thế nào? | Importer thật, conversion, offset, build options |
| Instance | Đang xem asset ở transform nào? | Asset ref, relative transform, Actor transform |

Bản ghi thiếu lớp nào thì kết luận phải thu hẹp tương ứng. Chẳng hạn, có ảnh FBX Export và ảnh Actor đúng chiều cao nhưng thiếu scale Actor thì chưa đủ ký tỷ lệ asset.

Không dùng từ “scale” đứng một mình trong báo cáo. Ghi **Scene Unit Scale**, **Object Scale**, **Export Global Scale**, **Import Uniform Scale** hay **Actor Scale**. Tên dài hơn nhưng giúp tránh sửa nhầm tầng.

### 2.2. Đơn vị hiển thị khác dữ liệu đã được chuẩn hóa

Blender cho phép cấu hình cách biểu diễn đơn vị. Tài liệu [Scene Properties, Blender 4.5](https://docs.blender.org/manual/id/4.5/scene_layout/scene/properties.html) mô tả Unit Scale trong phần Units; một thay đổi hiển thị không nên được hiểu như lệnh làm toàn bộ dữ liệu đã phù hợp pipeline.

Bài chọn Metric, Unit Scale=1, Length=Meters. Tất cả tọa độ source dưới đây dùng mét theo hợp đồng ấy. Không đổi Unit Scale giữa chừng. Nếu project nguồn trước đó dùng một quy ước khác, tạo bản chuyển đổi và kiểm riêng thay vì chỉ thay dropdown rồi tiếp tục.

Trong source sạch của bài, Object Location=(0,0,0), Rotation=(0,0,0), Scale=(1,1,1), không delta transform, không parent. Hình học lệch khỏi origin ở đâu phải do tọa độ mesh được chủ ý dựng ở đó.

### 2.3. Apply Transform không phải nút “sửa mọi lỗi”

Apply Rotation/Scale thay cách biểu diễn transform của object. Nó có thể hữu ích khi chuẩn bị bản xuất, nhưng cũng có thể tác động workflow có modifier, constraint hoặc animation. [Blender Apply](https://docs.blender.org/manual/en/4.5/scene_layout/object/editing/apply.html) là tài liệu để đối chiếu thao tác, không phải lý do apply hàng loạt lên source sản xuất.

Fixture tránh vấn đề ấy bằng cách tạo hình trong Edit Mode với object identity ngay từ đầu. Nếu người học đã dựng bằng Object Mode, chỉ làm sạch trên bản export copy, ghi before/after, rồi đối chiếu lại tọa độ đỉnh, origin và kích thước. Không apply Location chỉ để ba ô hiện 0 mà không hiểu geometry đã dịch ra sao.

### 2.4. Một preset là một hợp đồng có phạm vi

Preset cần chỉ rõ DCC, phiên bản, exporter, loại mesh, pipeline nhập và các cờ chuyển đổi. “Blender sang Unreal” là phạm vi quá rộng: cùng hai ứng dụng nhưng đổi importer hoặc đổi export scale đã là một đường dữ liệu khác.

Bài dùng họ FBX Static Mesh của Epic để giải thích trường nhập. [FBX Static Mesh Pipeline, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-static-mesh-pipeline-in-unreal-engine?application_version=5.6) ghi pipeline dựa trên FBX 2020.2. Không suy từ đó rằng exporter đang cài cũng phát đúng phiên bản ấy; cần ghi thông tin thực có thể đọc được và giữ mọi cảnh báo tương thích.

Nếu Editor của bạn mở giao diện Interchange khác hộp thoại được mô tả, không ghi “Legacy FBX” theo tên file. Dừng phần qualification, ghi importer thực và tạo profile riêng có các lựa chọn tương đương được xác nhận. Không thay cvar hay tắt plugin trong project chung chỉ để giống ảnh.

## 3. Quy trình chuẩn bị có cổng dừng

```mermaid
flowchart TD
    A[Chốt ý định đơn vị và hướng] --> B[Tạo source sạch]
    B --> C[Dựng bộ mẫu bất đối xứng]
    C --> D[Kiểm mesh origin và transform]
    D --> E{Nguồn khớp bảng?}
    E -->|Không| F[Sửa bản nguồn và tăng revision]
    F --> C
    E -->|Có| G[Chốt một Export Profile]
    G --> H[Xuất từng mesh riêng]
    H --> I[Kiểm tên tập object và tệp]
    I --> J[Nhập vào thư mục thử mới]
    J --> K[Đọc asset ở scale đơn vị]
    K --> L{Bounds hướng và điểm đặt đạt?}
    L -->|Không| M[Giữ mismatch không bù Actor]
    M --> N[Đổi đúng một biến hoặc dừng]
    N --> G
    L -->|Có| O[Nhập lại độc lập cùng profile]
    O --> P{Kết quả cùng hợp đồng?}
    P -->|Không| M
    P -->|Có| Q[Bàn giao profile và bằng chứng]
    Q --> R[Chỉ áp dụng trong phạm vi đã kiểm]
```

Đường quay lại không phải vòng thử vô hạn. Mỗi thay đổi có ProfileId và lý do riêng. Nếu sau các ca có kế hoạch vẫn không khớp, kết quả đúng là **NO_QUALIFIED_PROFILE**, kèm dữ kiện còn thiếu; không chọn bản nhìn “gần đúng nhất” rồi đánh PASS.

## 4. Sản phẩm mẫu: Museum Asset Convention Kit

### 4.1. Đầu vào và đầu ra

Bộ kit gồm bốn mesh trang trí: khối đo một mét, bộ ba thanh định hướng, bục mặt trên lệch phải và bảng thông tin có dấu mặt trước. Các hình là dữ kiện mới của bài, không sao chép asset có sẵn trong thư viện.

| Thành phần | Nơi biên soạn | Đầu ra bàn giao |
|---|---|---|
| MAC_Source.blend | Blender | Bốn object identity, mesh theo bảng |
| Một FBX cho mỗi object | Thư mục export thử | File không lẫn helper hay bản backup |
| Bốn Static Mesh | Vùng thử Unreal | Asset refs và Import ProfileId |
| BP_ConventionAudit | Unreal Editor | Báo cáo local bounds có AttemptSerial |
| L_ConventionAudit | Unreal Editor | Một instance inspector, không gameplay |
| Phiếu qualification | Văn bản/bảng của người dựng | Nguồn, profile, kết quả và Unknowns |

Đầu ra đạt không chỉ là bốn thumbnail. Người nhận cần lần từ SourceRevision qua bốn FBX tới bốn asset và report. Mọi cờ “đã audit” phải dẫn tới một phiếu thực, không phải Boolean được bật để cho graph đi tiếp.

### 4.2. Quy ước source và đích

Chốt SourceRevision=MAC-R01. Tọa độ source tính bằng m, không parent hay modifier. Trước=-Y, phải=+X, trên=+Z. Mỗi object có origin ở chân tại (0,0,0).

Yêu cầu coordinate của đầu ra theo cm:

```text
UE_X = -100 * Source_Y
UE_Y =  100 * Source_X
UE_Z =  100 * Source_Z
```

Đây là **oracle mong muốn của kit**, không phải phát biểu rằng mọi FBX exporter tự thực hiện ba dòng ấy. Chính bộ mẫu và qualification kiểm xem profile thực có đạt oracle hay không.

Khi tạo bảng bounds, biến đổi cả min và max đúng dấu. Nếu Source_Y từ -0.26 tới +0.26 thì UE_X từ -26 tới +26; không nhân min với -100 rồi giữ nguyên thứ tự mà sinh MinX lớn hơn MaxX.

### 4.3. Hình học của bốn mesh

Mỗi hàng là một hộp kín với tâm và kích thước đầy đủ, không phải half extent. Những hộp cùng object được giữ như các đảo mesh; không cần Boolean union vì không mô phỏng vật lý.

| Object / phần | Tâm source (m) | Kích thước đầy đủ (m) |
|---|---|---|
| M_CalibrationCube / khối | (0,0,0.50) | (1.00,1.00,1.00) |
| M_AxisProbe / FRONT | (0,-0.50,0.03) | (0.04,1.00,0.06) |
| M_AxisProbe / RIGHT | (0.35,0,0.03) | (0.70,0.08,0.06) |
| M_AxisProbe / UP | (0,0,0.20) | (0.12,0.12,0.40) |
| M_OffsetPedestal / thân | (0,0,0.45) | (0.60,0.40,0.90) |
| M_OffsetPedestal / nắp | (0.06,0,0.925) | (0.72,0.52,0.05) |
| M_InfoSign / chân | (0,0,0.025) | (0.30,0.20,0.05) |
| M_InfoSign / cột | (0,0,0.225) | (0.04,0.04,0.35) |
| M_InfoSign / bảng | (0,0,0.60) | (0.80,0.04,0.40) |
| M_InfoSign / dấu nổi | (0.25,-0.025,0.65) | (0.10,0.01,0.10) |

Dấu nổi nằm ở mặt trước và nửa phải của bảng; chân bảng sâu hơn chính tấm bảng. Vì vậy bounds của cả M_InfoSign không thể dùng để suy độ dày riêng của tấm bảng. Hình ảnh và bảng cấu tạo bổ sung cho phép đo toàn object.

### 4.4. Oracle local bounds trong Unreal

Các giá trị dưới đây tính từ bảng source và phép đổi ở mục 4.2. ExpectedMin/Max là **local mesh bounds**, không phải Actor world bounds, không phải collision bounds.

| ID | ExpectedMin cm | ExpectedMax cm | Kích thước cm |
|---|---|---|---|
| CUBE | (-50,-50,0) | (50,50,100) | (100,100,100) |
| AXIS | (-6,-6,0) | (100,70,40) | (106,76,40) |
| POD | (-26,-30,0) | (26,42,95) | (52,72,95) |
| SIGN | (-10,-40,0) | (10,40,80) | (20,80,80) |

Tất cả origin source ở gốc. Bounds POD có tâm Y=6 cm dù chân thân đối xứng quanh Y=0. Chính độ lệch này giúp phát hiện việc tự center origin; nếu chỉ kiểm Dimensions=(52,72,95), một pivot sai vẫn có thể lọt.

Dùng sai số tuyệt đối 0.10 cm cho từng tọa độ min/max khi đọc ở fixture này. Đây là dung sai dạy học được chọn, không phải bảo đảm về mọi exporter hoặc tiêu chuẩn sản xuất. Khi pipeline có precision khác, tạo revision với lý do, không nới sau khi đã nhìn kết quả.

Đạt sáu tọa độ bounds chưa chứng minh mọi tam giác đúng, vật liệu đúng hay mesh không mirror nội bộ. Nó là một cổng hữu hạn; dấu nổi và các hình orthographic vẫn cần kiểm riêng.

### 4.5. Vì sao dùng bộ mẫu này?

| Quyết định | Lý do | Đổi lại |
|---|---|---|
| CUBE 1 m | Dễ nhận sai bậc 10/100 mà không phụ thuộc phối cảnh | Không đủ phân biệt xoay |
| AXIS ba thanh không bằng nhau | Lộ đổi trục và dấu ở bounds cùng hình ảnh | Không phải asset mỹ thuật đẹp |
| POD lệch nắp | Tách kiểm kích thước khỏi origin | Cần giữ min/max thay chỉ Dimensions |
| SIGN có dấu nổi | Lộ mặt trước và trái/phải trên hình | Bounds không kiểm được dấu nổi bên trong |
| Bốn file một object | Giảm nhập nhằng hierarchy và Combine | Có thêm thao tác xuất |
| Một collector chỉ đọc | Không “sửa hộ” dữ liệu trước khi báo | Người dựng phải quay lại nguồn khi sai |
| Hai lượt nhập độc lập | Phân biệt profile lặp lại với asset đã sửa tay | Tốn thêm một vùng thử, không đè bản chuẩn |

Ngoại lệ có đầu ra rõ: profile cho cube đúng nhưng AXIS sai không được ký cả kit. Một asset xuất thiếu dấu nổi phải trả về nguồn, không dùng material Unreal vẽ thêm rồi coi là cùng file. Nếu importer không nhận định dạng, kết quả là ImportFailed, chưa có row số đo; không ghi min/max bằng 0.

### 4.6. Cổng bàn giao của sản phẩm đầu-cuối

Các mục 5–10 triển khai cùng một Museum Asset Convention Kit: source đã chốt → một tệp mỗi object → import cách ly → capture chỉ đọc → đối chiếu hình → lặp lại độc lập → quyết định phạm vi. Người nhận cần dựng được cả đường từ bốn bảng hình học đến phiếu qualification, không chỉ nhận một ảnh cube đúng kích thước.

| Cổng bàn giao | Bằng chứng phải nối được với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn | MAC-R01, bốn object, tọa độ/origin/transform và quy ước trục cùng manifest | Sửa nguồn rồi audit lại; không dùng Dimensions hay ảnh DCC thay toàn bộ hợp đồng |
| Export | Một object được chọn, đúng profile, tệp của lượt và thông tin exporter thực | Giữ lỗi/hủy/tệp chưa xác nhận; file cũ cùng tên không trở thành sản phẩm mới |
| Import | Đúng importer, bốn asset mới, cờ conversion/offset và warnings của cùng bộ tệp | Giữ ImportFailed hoặc ứng viên chưa đủ dữ kiện; không lấy asset đã sửa tay bù một ID |
| Capture | AttemptSerial, metadata/ref, đủ bốn row và hai lượt đọc khớp trước commit | Giữ READ_REJECTED và bLastUsable=false; không ghép ba row mới với một row cũ |
| Hình và lặp lại | Bounds, dấu nổi, hướng nhìn, điểm đặt và lượt import độc lập cùng profile | Giữ từng cổng chưa đạt; MatchCount=4 không bù thiếu dấu hoặc thiếu lượt độc lập |
| Quyết định và chuyển giao | Source/tệp/asset/report cùng revision, phạm vi qualified và Unknowns rõ | Chưa thực hiện giữ NOT RUN/UNQUALIFIED; không mở rộng tới rig hay importer chưa kiểm |

Bảy quyết định ở mục 4.5 có dấu vết cần bảo vệ: CUBE qua tỷ lệ local; AXIS qua hướng và bounds; POD qua Min/Max; SIGN qua ảnh có view direction; một object qua phạm vi tệp; collector chỉ đọc qua graph; lặp lại qua hai lượt import thực sự độc lập. Mỗi dấu vết chỉ chứng minh đúng lớp của nó, không thay sáu lớp còn lại.

**Ngoại lệ cần bàn giao rõ:** lượt P0/I1 có đủ bốn row hợp lệ và bounds khớp, nhưng export copy của SIGN thiếu dấu nổi. Đây là capture thành công của một bộ chưa qualified. Giữ report và lỗi visual riêng, không đổi COLLECTED thành lỗi công cụ hay thêm dấu trong Unreal để hợp thức hóa tệp đã xuất. Lượt sửa cần source/tệp mới có truy nguyên và kiểm lại toàn bộ kit.

## 5. Chuẩn bị source Blender không có transform bù

### 5.1. Dựng trong một scene thử riêng

Tạo một file thử mới khi thực sự triển khai; không xóa scene đang chứa tài nguyên sản xuất. Đặt Units theo mục 2.2, lưu tên source và phiên bản Blender đầy đủ vào manifest. Chọn trục gizmo World để nhập số, đặt 3D Cursor ở world origin.

Xóa camera/light mặc định khỏi **scene thử của kit**, hoặc giữ chúng trong collection không xuất và xác minh Selection Only. Bài ưu tiên scene chỉ có bốn mesh để người mới không phải dựa vào nhiều lớp visibility.

Các object không có parent, constraint, driver, animation, shape key hoặc linked mesh data. Nếu bạn duplicate một object để tạo mẫu khác, make single-user trước khi sửa mesh; chỉnh một bản không được âm thầm đổi bản kia. Không thêm Empty làm “gốc chung” vì bài đang cô lập tác động của hierarchy.

### 5.2. Recipe tạo một hộp theo tâm và kích thước

Dùng Edit Mode để bảo toàn object identity. Với object mới có cube cạnh 2 đơn vị tại gốc:

1. Kiểm Object Location=0, Rotation=0, Scale=1 trước khi Tab vào Edit Mode.
2. Chọn toàn bộ tám đỉnh của cube mới, scale từng trục bằng một nửa kích thước đầy đủ trong bảng.
3. Dịch phần geometry bằng tâm source đã cho, vẫn ở Edit Mode.
4. Với hộp tiếp theo của cùng object, bỏ chọn phần cũ, Add Cube ở cursor origin; chỉ geometry vừa thêm được chọn.
5. Scale và dịch hộp mới theo cùng quy tắc. Không scale lại toàn object để sửa một phần.
6. Chọn toàn bộ, rà geometry/origin, sau đó triangulate trên bản export copy có revision.

Ví dụ thân POD từ cube cạnh 2: scale X=0.30, Y=0.20, Z=0.45, rồi move Z=0.45. Nắp được Add Cube mới, scale X=0.36, Y=0.26, Z=0.025 rồi move (0.06,0,0.925). Giá trị nhập là theo trục source, không phải trục UE sau chuyển đổi.

Đối với CUBE: scale geometry đồng đều 0.5 rồi move Z=0.5. Không nhập Dimensions=1 m cho cả object sau khi đã dựng nhiều phần vì thao tác ấy có thể làm thay đổi mọi phần theo tỷ lệ của bounds, không theo từng hàng.

### 5.3. Kiểm mesh và origin trong DCC

Với từng object:

- Trong Object Mode, đọc Location, Rotation, Scale và delta transforms. Đảm bảo không có parent.
- Kiểm origin ở world origin bằng tọa độ, không chỉ vòng tròn nhỏ có vẻ gần đáy.
- Trong Edit Mode, kiểm min/max của các phần chính; dùng các góc cụ thể từ tâm ± nửa kích thước.
- Kiểm các mặt kín và normal hướng ra ngoài; không dùng Scale âm làm phép mirror cuối cùng.
- Đảm bảo không còn geometry của object khác, camera/helper hay bản high-poly trong selection xuất.

Blender có lệnh tính lại normal ngoài cho khối kín; với fixture, từng phần là hộp kín nên dễ kiểm hơn mặt mỏng. Nếu sau thao tác vẫn có mặt đảo, kiểm geometry chồng/degenerate thay vì bật vật liệu hai mặt để giấu nó. Bài không yêu cầu loại mọi mặt bên trong của các đảo giao nhau; cần giữ đúng cấu tạo và không lấy kit làm ví dụ tối ưu topology cho sản xuất.

### 5.4. Source copy và export copy

Giữ source thiết kế và bản chuẩn bị xuất thành hai revision có tên rõ, không ghi đè bản duy nhất. Trong bài, MAC-R01 chỉ gồm hộp nên không cần modifier. Dùng bản export copy để triangulate và xác minh transform.

Đặt tên mesh object theo bảng. Prefix M_ ở đây chỉ là quy ước source của kit, còn asset Unreal dùng SM_. Đừng đặt tên source bằng UCX_ hoặc SOCKET_ cho geometry trang trí: các prefix có ý nghĩa đặc biệt với FBX pipeline. Bài chưa tạo custom collision hay socket.

## 6. Export Profile: ghi đủ để người khác lặp lại

### 6.1. Hồ sơ ứng viên P0

P0 là **cấu hình ứng viên để kiểm**, không phải preset đã được tác giả chạy thành công. Các tên tương ứng Blender 4.5 FBX; nếu UI khác, ghi trường thực và đối chiếu [Export Scene Operators 4.5](https://docs.blender.org/api/4.5/bpy.ops.export_scene.html). Không suy tên từ ảnh của phiên bản khác.

| Trường | Giá trị ứng viên |
|---|---|
| Format | FBX của exporter đang cài |
| Selected Objects / use_selection | true |
| Object Types | Chỉ Mesh; không camera/light/armature/empty |
| Global Scale | 1.0 |
| Apply Unit | true |
| Apply Scalings | FBX Units Scale / FBX_SCALE_UNITS |
| Forward | -Y |
| Up | Z |
| Use Space Transform | true |
| Apply Transform / bake_space_transform | false |
| Apply Modifiers | false, vì nguồn kit không có modifier |
| Bake Animation | false |
| Embed Textures | false |
| Batch Mode | Off; xuất từng object thủ công |

Không có armature nên các tùy chọn bone không thuộc phạm vi qualification của kit.

Không cộng thêm Export Scale=100 chỉ vì source dùng mét và UE dùng centimet. Profile đã có đường đơn vị tường minh; phép đo CUBE sẽ kiểm chuỗi thực. Nếu kết quả sai bậc 100, điều tra chỗ chuyển đổi, không thêm hai hệ số nghịch nhau để ảnh cuối vừa.

Một số exporter không cho chọn phiên bản FBX trong UI. Ghi “exporter quản lý, chưa xác minh version tệp” nếu đó là điều bạn biết. Không ghi FBX 2020.2 chỉ vì đó là phiên bản pipeline Epic dùng. Cảnh báo import là dữ kiện của lượt, không được xóa khỏi hồ sơ.

### 6.2. Xuất đúng một object

Với từng ID theo thứ tự CUBE, AXIS, POD, SIGN:

1. Về Object Mode, deselect tất cả.
2. Chọn đúng object mục tiêu, xác minh tên và kiểm các object khác không được chọn.
3. Đọc lại profile P0, đặc biệt selection, axes và scale; preset nhớ từ lần trước không được xem là bằng chứng.
4. Xuất vào thư mục thử riêng với tên MAC_R01_P0_CUBE.fbx hoặc ID tương ứng.
5. Ghi tệp vừa xuất, source path/revision, object name, thời điểm và profile.
6. Không di chuyển source object ra chỗ dễ nhìn trước lượt xuất tiếp theo.

Tệp 0 byte, Export lỗi, đường dẫn nhầm hoặc người dùng hủy hộp thoại đều là **không có sản phẩm xuất được xác nhận**. Đừng nhập tệp cùng tên còn lại từ hôm trước rồi ghi là kết quả lượt mới.

### 6.3. Chọn một biến khi cần điều tra

Sau lượt P0, nếu scale và pivot đúng nhưng axes không khớp, I1 trong kế hoạch chỉ đổi **Force Front XAxis ở phía nhập**; các FBX của P0 vẫn giữ nguyên. I1 không phải đổi Export Forward cùng lúc. Nếu cần thử một Export Profile khác, đặt P2 với bản tệp mới và nêu đúng một biến được thử.

Chỉ khi một profile đạt toàn bộ kit mới có vòng lặp lại độc lập. Không chọn CUBE từ P0, AXIS từ P1, POD từ P2 rồi ký một preset tưởng tượng chưa từng tạo đủ bốn asset.

Không có cam kết rằng I0 hoặc I1 phù hợp với mọi kết hợp Blender/exporter/importer. Nếu cả hai không đạt, dừng batch, giữ bảng mismatch, kiểm nguồn/metadata/conversion cùng người sở hữu pipeline. Việc dừng ấy là một kết quả hữu ích của bộ qualification, không phải lý do bỏ oracle.

### 6.4. Các trường của manifest

```text
KitId = MuseumAssetConventionKit
SourceRevision = MAC-R01
DCCVersion = giá trị thực khi triển khai
ExporterIdAndVersion = giá trị thực hoặc NOT AVAILABLE
SourceUnitContract = Metric / UnitScale 1 / meter
SourceSemanticAxes = Front -Y / Right +X / Up +Z
ExportProfileId = P0
SelectedObject = đúng một tên
ExportFile = đường dẫn tệp thực
ExportFileHash = giá trị thực hoặc NOT RECORDED
UEVersion = giá trị thực
ImporterId = importer thực quan sát được
ImportProfileId = I0 hoặc I1
GeometryEvidence = refs tới bảng/ảnh
ImportEvidence = NOT RUN trước khi thực hiện
Qualification = UNQUALIFIED trước khi đủ cổng
```

## 7. Nhập vào Unreal mà không bù trên Actor

### 7.1. Vùng thử cách ly

Tạo thư mục Content thử của kit và một map trống riêng khi triển khai. Không nhập đè vào asset đang được màn chơi dùng. Import từng FBX vào thư mục P0/I0 mới để quan sát tên và loại asset tạo ra.

Đọc giao diện nhập thực. Các trường ở đây đối chiếu [FBX Import Options Reference, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-import-options-reference-in-unreal-engine?application_version=5.6). Convert Scene, Convert Scene Unit và Force Front XAxis có vai trò khác nhau; offset nhập cũng khác transform instance. Nếu không tìm thấy chúng trong importer hiện hành, chưa coi I0 đã được dựng.

| Nhóm | Import Profile I0 của kit |
|---|---|
| Loại nội dung | Static Mesh; không Skeletal Mesh, không animation |
| Combine Meshes | false; mỗi tệp vốn chỉ có một mesh |
| Import Translation | (0,0,0) |
| Import Rotation | (0,0,0) |
| Import Uniform Scale | 1.0 |
| Convert Scene | true |
| Convert Scene Unit | true |
| Force Front XAxis | false ở I0; true là ứng viên I1 riêng |
| Transform Vertex to Absolute | true trong fixture object-at-origin |
| Bake Pivot in Vertex | false |
| Import Mesh LODs | false |
| Auto Generate Collision | false |
| Normal Import Method | Compute Normals cho khối chẩn đoán |
| Material Import Method | Do Not Create Material |
| Import Textures | false |
| Nanite | tắt nếu UI có trường tương ứng; ghi giá trị thực |

### 7.2. Kiểm đầu ra trước khi đặt vào map

Khi import báo lỗi, không tiếp tục collector bằng một asset cũ có tên giống. Ghi status ImportFailed và đường tệp; nếu có warnings, giữ nguyên nội dung và phân loại điều gì có thể ảnh hưởng phép kiểm.

Với import nhận được, mở Static Mesh Editor: kiểm đúng asset path, LOD0, hình FRONT/RIGHT/UP, dấu nổi SIGN và origin. Chờ mọi công việc build/compile asset liên quan xong trước lượt đo của kit. Một checkbox “đã chờ” chỉ là lời xác nhận của người dựng, không phải API đo tự động của bài.

Không bật Nanite, chỉnh Build Scale, dời pivot trong Modeling Mode hoặc sửa vertices sau import rồi tiếp tục báo đây là đầu ra nguyên bản. Các sửa ấy là revision khác. Nếu có nhu cầu chỉnh trong Unreal, lưu nó như nhánh workflow riêng với bằng chứng trước/sau.

Đặt material chẩn đoán một màu trong level nếu cần nhìn mặt. Material override dùng để đọc hình, không được biến mất geometry thành “đúng”. Kiểm với backface culling bình thường; vật liệu hai mặt không phải cách chứng minh normals.

### 7.3. Vì sao không dùng world bounds để ký asset?

Một Actor quay 45 độ có world AABB lớn hơn hình hộp local. Một component nằm dưới root scale 2 có thể làm bounds world tăng dù mesh asset không đổi. Vì vậy collector ở mục 8 đọc Get Local Bounds của từng StaticMeshComponent và kiểm transform riêng.

## 8. BP_ConventionAudit: đọc giới hạn, không sửa dữ liệu

### 8.1. Phạm vi của công cụ

Công cụ phụ trợ chỉ giúp đọc local bounds nhất quán cho bốn asset. Nó không export, import, reimport, đổi pivot, đổi scale, tạo collision hay tự chọn profile. Kết quả của nó là **số liệu quan sát có nguồn**, không phải giấy chứng nhận toàn pipeline.

Tạo Blueprint từ Actor thường, đặt tên BP_ConventionAudit. Tick tắt, Construction Script không có logic, BeginPlay không có logic. Không bind phím hay timer. Mọi capture được gọi thủ công trong Editor bằng hàm không có input, bật Call in Editor theo [hướng dẫn UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/calling-blueprints-in-the-unreal-editor?application_version=5.6).

### 8.2. Component tree cố định

```text
BP_ConventionAudit
  SceneRoot
    CubeView       RelativeLocation (0,0,0)
    AxisView       RelativeLocation (250,0,0)
    PodView        RelativeLocation (0,250,0)
    SignView       RelativeLocation (250,250,0)
```

Bốn thành phần View là StaticMeshComponent. Relative Rotation=(0,0,0), Relative Scale=(1,1,1), Collision Preset=NoCollision, Simulate Physics=false. Gán đúng bốn asset vừa nhập của cùng profile. Root/Actor Rotation=(0,0,0), Scale=(1,1,1). Location Actor tùy chỗ đặt trong map thử nhưng phải được ghi vào report.

Không gắn inspector dưới Actor có scale khác 1. Dùng một instance duy nhất cho một bộ profile đang quan sát. Không thêm StaticMeshComponent trang trí vào cùng Blueprint vì preflight yêu cầu đúng bốn component.

Get Local Bounds của StaticMeshComponent có hai output Min/Max; API [UStaticMeshComponent, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UStaticMeshComponent?application_version=5.5) liệt kê hàm này. Lấy hai vector một lần rồi lưu biến local trước khi tính. Không dùng nhiều node pure nối rải rác như thể chúng tự tạo snapshot.

### 8.3. Schema để dựng graph

Tạo Enum E_ConventionReadState với Ready, Reading, Closed. Không dùng một Boolean Pass để kiêm trạng thái đang đọc và kết quả qualification.

Struct ST_ConventionRow gồm:

| Field | Kiểu / vai trò |
|---|---|
| Id | Name: CUBE/AXIS/POD/SIGN |
| AssetPath | String để đọc báo cáo, lấy từ asset ref của lượt |
| ObservedMin, ObservedMax | Vector local cm |
| ExpectedMin, ExpectedMax | Vector từ bảng 4.4 |
| Size | Vector = Max - Min |
| MaxCoordinateError | Float, sai khác lớn nhất trong sáu tọa độ |
| bBoundsMatch | Boolean sau khi tính bằng dữ liệu thật |
| bReadValid | Boolean, chỉ true khi số và range hợp lệ |
| Reason | String, không để chuỗi rỗng cho hàng lỗi |

Biến Actor:

- State=Ready; AttemptSerial=0; MaxAttempts=100; bLastUsable=false.
- LastRows là array ST_ConventionRow, ban đầu rỗng; LastOutcome=NONE.
- SourceRevision, ExportProfileId, ImportProfileId, ImporterId, EvidenceId là String instance editable, ban đầu chưa điền.
- ExpectedCube/Axis/Pod/Sign là Static Mesh object reference, gán asset mục tiêu. Chúng dùng để kiểm View đang trỏ đúng asset, không dùng để thay asset hộ component.
- ToleranceCm=0.10 là hằng của graph; không cho thay theo kết quả.
- LastMetadata là bản sao giá trị chuỗi và transform khi capture; không lưu component tùy ý từ ngoài world.

Nguồn dữ liệu kỳ vọng được dựng trong MakeSpecs, không đọc từ số đo rồi tự học. Hàm trả array bốn spec gồm Id, Component, ExpectedAsset và Min/Max theo bảng. Component là ref trực tiếp của tree, không tìm theo tên chứa chuỗi hay quét tất cả Actor.

### 8.4. Các hàm nhỏ có hợp đồng

**ValidateNumberRange(Min,Max)** trả true khi cả sáu tọa độ nằm trong [-1000000,1000000] và MinX≤MaxX, MinY≤MaxY, MinZ≤MaxZ; cả ba Size dương. Thực hiện bằng các phép so có kết quả true rõ ràng. NaN hoặc vô cực không được mặc định đổi thành zero; nếu các cổng không đạt, trả INVALID_BOUNDS.

**MaxError(ObservedMin,ObservedMax,ExpectedMin,ExpectedMax)** lấy Abs của sáu hiệu rồi Max dồn. bBoundsMatch chỉ true khi MaxCoordinateError≤0.10. Không dùng vector Equals với tolerance dạng độ dài rồi gọi đó là sai số từng tọa độ.

**ValidateTree** kiểm bốn component hợp lệ, owner==self, attach parent==SceneRoot, đúng ExpectedAsset, đúng bốn StaticMeshComponent của Actor, không có simulate và transform theo mục 8.2. Đối với Rotation, kiểm mỗi trục gần 0 trong 0.001 độ theo biểu diễn đã chuẩn hóa; scale gần1 trong 0.00001. Không normalize hoặc SetRelativeTransform để làm input đạt.

**ReadOne(Spec)** trả Row và bOk. Đầu tiên kiểm component/asset, gọi GetLocalBounds, gán Min/Max vào local, kiểm range rồi mới tính Size/Error. AssetPath dùng Get Path Name của asset reference, không lấy label Actor. Mismatch hình học vẫn là một hàng đọc hợp lệ với bBoundsMatch=false; không coi nó là exception để bỏ hàng.

Những tên MakeSpecs, ValidateTree, ReadOne và MaxError là hàm do người học dựng theo recipe, không phải lời khẳng định có sẵn node trùng tên trong Unreal.

### 8.5. CaptureBounds: một lần bấm, một candidate đầy đủ

Tạo Function CaptureBounds không input, Call in Editor=true. Luồng exec tuần tự:

1. Nếu State==Closed, chỉ in REJECT_CLOSED rồi return. Nếu Reading, chỉ in REJECT_BUSY, không sửa report đang có.
2. Nếu AttemptSerial≥100, in REJECT_ATTEMPT_LIMIT rồi return. Không cho integer tăng vô hạn.
3. Tăng AttemptSerial, State=Reading, bLastUsable=false. Report trước, nếu có, là dữ kiện lịch sử không còn usable cho lần hiện tại.
4. Kiểm metadata không rỗng, SourceRevision=MAC-R01, bốn ExpectedAsset khác None và khác nhau. Chưa có bằng chứng import thì người dựng không được điền EvidenceId như thể đã kiểm.
5. Gọi ValidateTree; nếu sai, đi FinishRejected với reason cụ thể. Không đi tiếp để tạo bốn hàng zero.
6. Lưu Before gồm metadata, Actor transform, asset refs và relative transforms. Tạo CandidateRows rỗng.
7. ForLoop i=0..3: ReadOne trên spec cố định. Nếu bOk=false, đánh candidate lỗi và kết thúc vòng qua nhánh break của ForLoopWithBreak. Không commit mảng ngắn.
8. Nếu đủ bốn hàng, đọc lại tree, metadata và bốn ref; đọc lại Min/Max lần hai. So mỗi tọa độ với lần đầu trong 0.0001 cm. Sai khác dẫn tới SOURCE_CHANGED_DURING_READ.
9. Chỉ khi toàn candidate hợp lệ mới gán LastRows=CandidateRows, LastMetadata=Before, bLastUsable=true, LastOutcome=COLLECTED. In từng hàng cùng AttemptSerial.
10. State=Ready ở cả nhánh hoàn tất và từ chối. Không tự gọi CaptureBounds lại.

Graph không có Delay, latent action, Tick hay thao tác nhập giữa hai lượt đọc. Hai lần đọc giảm nguy cơ vô tình ghép trạng thái khi người dựng sửa graph; nó không phải hàng rào khóa importer. Nếu asset đang rebuild hay reimport, chờ công việc ấy xong, tạo attempt mới và ghi lý do.

**FinishRejected** không đặt LastRows=CandidateRows dở. Nó giữ dữ liệu lịch sử nếu có nhưng bLastUsable=false, LastOutcome=READ_REJECTED và Reason của attempt mới. In một SUMMARY bị từ chối; không xuất bBoundsMatch=false cho bốn hàng chưa được đo.

Một candidate đủ bốn hàng nhưng POD lệch sẽ có LastOutcome=COLLECTED, bLastUsable=true, MatchCount<4. Điều này rất quan trọng: công cụ đã đọc thành công và phát hiện mismatch, không phải “lỗi công cụ”. Qualification bên ngoài vẫn chưa đạt.

### 8.6. Report và Close

Format mỗi hàng:

```text
KIT=MAC-R01
ATTEMPT=<serial> ID=<CUBE|AXIS|POD|SIGN>
EXPORT=<profile> IMPORT=<profile> IMPORTER=<actual>
ASSET=<path>
MIN=<observed> MAX=<observed> SIZE=<computed>
MAX_COORD_ERROR_CM=<computed>
READ_VALID=<true|false> BOUNDS_MATCH=<true|false>
VISUAL_CHECK=NOT RECORDED BY THIS COLLECTOR
```

Các dấu ngoặc nhọn là vị trí điền dữ liệu khi thực sự chạy, không phải kết quả ví dụ. Báo cáo không có field bPipelineQualified vì nó không biết source file, dấu nổi, tệp xuất có selection đúng hay warnings đã được xử lý chưa.

Tạo Function CloseAudit không input và Call in Editor. Nếu Closed thì in ALREADY_CLOSED. Nếu Reading thì từ chối BUSY; không cắt ngang một graph đồng bộ đang đọc. Ở Ready, đặt Closed, bLastUsable=false, LastOutcome=CLOSED; không xóa asset hoặc thay component mesh.

Close chỉ đóng công cụ quan sát của instance này. Các component vẫn giữ mesh để xem trong Editor; không có tuyên bố giải phóng memory. Muốn một phiên mới, đặt instance inspector mới với manifest đúng; không mở lại Closed rồi dùng AttemptSerial cũ cho profile khác.

Bài không có callback/timer, nên EndPlay không cần hủy tác vụ nền. Tuy vậy, không dùng report của instance bị xóa như snapshot hiện thời. Phiếu xuất ra ngoài có thể giữ làm lịch sử cùng EvidenceId.

## 9. Đối chiếu kết quả và sửa đúng lớp

### 9.1. Bảng sai khác có ích hơn phỏng đoán

Sau capture, lập một bảng chung cho cả bốn ID. Với mỗi hàng, ghi Expected/Observed, field sai, lớp nghi vấn và một phép kiểm tiếp theo. Không kết luận ngay “Blender scale sai” chỉ từ thumbnail nhỏ.

| Dấu hiệu | Giả thuyết để kiểm, chưa phải kết luận |
|---|---|
| Cả ba Size CUBE cùng nhân 100 | Chuỗi units/global scale/import scale có hệ số dư |
| CUBE đúng nhưng AXIS min/max đổi trục | Profile hướng hoặc source axes khác hợp đồng |
| Size POD đúng nhưng Min/Max dịch | Origin/translation/bake khác, không phải lỗi kích thước |
| Local bounds đúng, hình trong level lớn | Instance/root transform hoặc nhầm asset hiển thị |
| Dấu nổi SIGN biến mất | Export selection/geometry/shading cần kiểm riêng |
| Hai lần nhập khác nhau | Profile thực, source revision hoặc sửa hậu kỳ không đồng nhất |

Tách “đã quan sát” với “có thể gây ra”. Muốn xác định nguyên nhân, thay đúng một biến rồi chạy lại cả bộ có kế hoạch. Một sai khác biến mất sau khi đổi ba cờ không xác định được cờ nào thực sự cần.

### 9.2. Kiểm hướng bằng AXIS và SIGN

CUBE chỉ kiểm scale. AXIS phải có đoạn dài nhất theo +X, đoạn thứ hai theo +Y, trụ theo +Z ở instance identity. Bounds bất đối xứng giúp phát hiện phần lớn đổi trục/dấu, còn các ảnh Front/Side/Top cho phép xác nhận thanh nào đang được nhìn.

SIGN có dấu nổi ở mặt trước, nửa phải khi nhìn trực diện theo quy ước đã khai báo. Không xoay camera tùy ý rồi nói “nó ở bên phải” mà thiếu view direction. Chụp một ảnh có gizmo trục và một ảnh cận mặt trước; dùng geometry, không chỉ màu.

Nếu profile làm hình đối xứng ở bounds nhưng mirror nội bộ, dấu nổi là dữ kiện phân biệt. Không sửa bằng material two-sided, negative Actor scale hoặc mirror trong level rồi giữ tên profile cũ.

### 9.3. Kiểm điểm đặt bằng POD

Ở instance identity, origin POD nằm trên mặt phẳng đáy Z=0; nắp lệch về +Y trong UE. Hai khoảng MinY=-30 và MaxY=42 phải được giữ. Center Y=6 là thuộc tính geometry của mẫu, không phải translation Actor.

Dời inspector lên cao hoặc sang ngang không làm thay local bounds. Nhưng nếu tự gắn mesh dưới component offset để đáy chạm sàn, bạn có thể che pivot asset sai khi chỉ nhìn ảnh. Vì vậy kiểm tree và báo cáo trước, hình đặt cạnh sàn sau.

Một lỗi import translation thường làm cả Min/Max dịch trong khi Size giữ nguyên. Một lỗi scale làm khoảng cách giữa Min/Max đổi. Có thể có cả hai cùng lúc; tính riêng shift và ratio, không ép mọi sai khác vào một nguyên nhân.

### 9.4. Lặp lại độc lập và reimport có phạm vi

Khi profile đạt cả cổng source, tệp, collector và visual, nhập lại bốn FBX vào **thư mục mới** cùng profile. Không duplicate bốn asset đã qua sửa tay. So kết quả hai lượt theo Id, source hash nếu có và profile thực.

Reimport là ca khác: tạo một copy source R02 chỉ đổi chiều cao thân POD theo kế hoạch, xuất/nhập vào bản thử riêng, kiểm field nào đổi và field nào phải giữ. Không reimport bừa lên asset đang được nhóm khác dùng. Bài chuẩn bị đường dữ liệu; nó không tự cho phép cập nhật toàn thư viện.

Nếu phiên bản phần mềm thay đổi, qualification cũ là bằng chứng lịch sử. Có thể dùng để chọn ca hồi quy, không mặc định còn hiệu lực. Chạy bộ kit mới trước khi batch tài nguyên quan trọng.

## 10. Chạy một vòng đầu-cuối có thể bàn giao

Người dựng thực hiện theo thứ tự: chốt MAC-R01 → dựng bốn object → audit transform/geometry → xuất P0 → nhập I0 → gán collector → CaptureBounds → kiểm hình → ghi quyết định. Nếu chưa chạy được, bàn giao đặc tả cùng NOT RUN, không điền report dự kiến vào ô Observed.

Khi một cổng thất bại, giữ artifact lỗi đủ để tái hiện nhưng không biến nó thành preset production. Gắn nhãn FAILED_CANDIDATE hoặc UNQUALIFIED, lưu nguyên file nguồn của lần ấy. Sửa ở bản mới hoặc nhánh thử, không xóa bằng chứng rồi dùng lại cùng EvidenceId.

Hồ sơ tối thiểu:

- Một manifest với phiên bản thực và đường source/tệp/asset.
- Bảng source bốn object, các phần, origin và transform.
- Ảnh export/import của đúng lượt, không ảnh preset trong tài liệu khác.
- Bốn row collector cùng serial, cùng profile, và giới hạn của phép đo.
- Ảnh AXIS/POD/SIGN có hướng nhìn và trục, cùng note mismatch.
- Một quyết định QUALIFIED_FOR_THIS_SCOPE hoặc NO_QUALIFIED_PROFILE, với Unknowns và điều kiện chạy lại.

Không dùng một hàng PASS bù một hàng NOT RUN. Chưa kiểm dấu nổi thì visual chưa xong; chưa kiểm source selection thì file-scope chưa xong; chưa có lặp lại độc lập thì chưa tuyên bố profile có thể bàn giao cho người khác lặp.

## 11. Ma trận nghiệm thu độc lập

Mỗi ca bắt đầu từ nguồn MAC-R01 đã audit, trừ chuỗi được ghi rõ. Sau ca âm, phục hồi baseline trước ca tiếp theo. Toàn bộ Observed hiện là **NOT RUN**.

| Ca | Điều kiện / thao tác | Tiêu chí cần đối chiếu |
|---|---|---|
| A01 | Rà bốn source object | Geometry theo bảng; transform identity, không parent |
| A02 | Xuất CUBE | Một mesh, đúng file/profile; không camera/helper |
| A03 | Nhập cả kit I0 | Bốn asset mới, warnings được giữ, chưa tự ký preset |
| A04 | Capture baseline | Đủ bốn row có ref/serial và số thực, không placeholder |
| A05 | Cố tình Actor Scale=2 | Preflight từ chối; không sửa scale hộ |
| A06 | AxisView nhận nhầm CUBE | ASSET_MISMATCH; không dùng bounds cube ký AXIS |
| A07 | POD có pivot bị center | Size có thể đúng nhưng min/max không khớp oracle |
| A08 | Import Uniform Scale=100 ở bản thử | Ghi mismatch thực; không bù Actor=0.01 |
| A09 | Đổi đúng Force Front XAxis | Profile I1 riêng, cùng FBX; so đầy đủ bốn ID |
| A10 | Bỏ dấu nổi SIGN ở export copy | Visual gate phát hiện dù bounds có thể không đổi |
| A11 | Capture thiếu metadata | READ_REJECTED, bLastUsable=false; không tạo row zero |
| A12 | Gán bốn ExpectedAsset trùng một ref | Preflight từ chối trước đọc |
| A13 | Thêm component trang trí vào inspector | Tree không còn đúng bốn View; từ chối |
| A14 | Hai lần đọc phát hiện drift | Không commit candidate; report trước chỉ còn lịch sử |
| A15 | Close rồi Capture | REJECT_CLOSED, không mở lại hay đổi báo cáo thành PASS |
| A16 | Nhập lại độc lập cùng profile | So đủ tập theo Id/ref/profile, không duplicate asset cũ |
| A17 | Đổi phiên bản importer | Qualification cũ không tự bao phủ; cần ca hồi quy |
| A18 | Hủy hộp thoại Export | Không dùng file cũ cùng tên làm kết quả mới |

A14 có thể kiểm nhánh bằng dữ liệu giả trong harness của người dựng, nhưng phải gắn nhãn logic-only; nó không chứng minh đã xảy ra asset rebuild đồng thời. Không chủ ý phá project hoặc gây lỗi Editor để hoàn thành ca âm.

Với mỗi ca, ghi SourceRevision, Export/Import ProfileId, CaseId, AttemptSerial nếu có, Expected, Observed, Result và EvidenceReference. **FAIL** là có quan sát trái tiêu chí; **INCONCLUSIVE** là dữ liệu chưa đủ; **NOT RUN** là chưa làm. Không chuyển thiếu ảnh thành số 0, không đổi oracle sau khi đã thấy đầu ra.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể có và hệ quả | Cách sửa / kiểm lại |
|---|---|---|
| Asset nhỏ nhưng Actor vừa | Actor Scale đang bù lỗi nhập, khiến thư viện không còn cùng đơn vị | Về bản thử scale 1, kiểm CUBE và chuỗi units trước khi batch |
| Cao đúng nhưng quay lưng | Mẫu đối xứng hoặc chỉ kiểm Z che sai front, nên profile có thể được ký dù mặt dùng sai hướng | Dùng AXIS và dấu nổi SIGN ở instance identity, ghi đúng view direction và so cả ba trục |
| Size POD đúng nhưng đặt xuyên sàn | Origin/translation sai trong khi Dimensions giữ nguyên, làm điểm đặt không còn đúng hợp đồng | So cả Min/Max và source origin; thử instance scale 1, không kéo component lên để che |
| Đổi Unit Scale rồi tin đã sửa | Nhầm hiển thị với geometry có thể thêm hệ số không được ghi, khiến profile không tái hiện được | Đọc tọa độ/transform trước–sau và chạy đủ kit từ bản nguồn có revision |
| Một FBX chứa nhiều bản mesh | Selection scope sai làm importer tạo/ghép dữ liệu ngoài ý định | Deselect, chọn đúng một object, kiểm manifest và nhập vùng mới |
| Hình chỉ đúng khi mirror Actor | Conversion hoặc source semantic axes sai có thể bị instance bù, nên ảnh cuối không còn xác nhận asset gốc | Giữ scale dương 1; kiểm marker và thay đúng một biến ở profile riêng rồi nhập lại |
| Dùng world bounds ký asset | Rotation/root scale làm AABB đổi, kết luận nhầm mesh | Đọc local bounds và kiểm transform riêng |
| Một row lỗi bị bỏ khỏi report | Công cụ lọc mismatch để lấy trung bình đẹp, mất phạm vi tập | Giữ đủ bốn ID; rejected candidate không usable |
| Nhập cảnh báo nhưng ký ngay | Tương thích/geometry chưa được điều tra khiến một ứng viên thiếu bằng chứng bị dùng như preset ổn định | Lưu warnings theo tệp/lượt, xét tác động và giữ UNQUALIFIED khi chưa rõ |
| Origin to Geometry làm nắp cân | Center tự động đổi quan hệ geometry–origin, làm POD mất điểm đặt dù kích thước vẫn đúng | Trở về nguồn chuẩn, dựng origin theo ý định rồi đọc lại Min/Max, không chỉ Dimensions |
| Hai lần import khác dù cùng tên | File/profile/revision thực khác hoặc có sửa hậu kỳ làm hai lượt không còn cùng điều kiện | So manifest, path/hash nếu có và nhập độc lập; giữ sai khác theo ID, không đo thumbnail |
| Blueprint tự sửa rồi báo đạt | SetScale/pivot trong đường đọc làm mất bằng chứng lỗi nguồn | Collector chỉ đọc; sửa ở nguồn mới và capture attempt mới |

Bảng là hướng khoanh vùng, không phải danh sách nguyên nhân đã được đo. Với một mismatch cụ thể, lưu ít nhất một giả thuyết cạnh tranh và phép kiểm phân biệt. Ví dụ, chiều cao gấp100 có thể đến từ nguồn, export hoặc import; chỉ ảnh cuối không chỉ ra tầng nào.

## 13. Bài thực hành

Mỗi đề dùng dữ kiện riêng, không cộng dồn thay đổi. Nộp phép tính hoặc bảng quyết định trước khi mở đáp án.

**Bài 1 — Đơn vị và phép bù.** CUBE có local Size=(10000,10000,10000) cm, Actor Scale=(0.01,0.01,0.01). Người dựng nói asset đạt 1 m vì nhìn cạnh lưới đúng. Phân loại điều đã đúng, điều sai hợp đồng và ba trường cần kiểm tiếp.

**Bài 2 — Origin khác kích thước.** POD đọc Min=(-26,-36,0), Max=(26,36,95), trong khi oracle là bảng 4.4. Tính Size và tâm bounds của cả hai. Có đủ dữ kiện kết luận scale sai không? Đề xuất một kiểm nguồn không sửa Actor.

**Bài 3 — Hai cổng không bù nhau.** Một lượt có bốn row bounds khớp, nhưng dấu nổi SIGN không hiện; source export copy thiếu phần dấu. Lập quyết định qualification và cách tạo lượt sửa có truy nguyên.

**Bài 4 — Collector đọc dở.** Report cũ usable có bốn row. Attempt mới đọc được CUBE/AXIS/POD, rồi SIGN mất asset trước lượt đọc lại. Nêu trạng thái candidate, report cũ và field mà UI/báo cáo phải dùng để không công bố thành công cũ như kết quả mới.

**Bài 5 — Bàn giao preset.** Hai ứng viên: P0/I0 cho cube đúng nhưng axes sai; P0/I1 cho đủ kit đúng ở lượt đầu, chưa nhập lại độc lập. Viết bảng ba hàng: P0/I0 hiện tại, P0/I1 hiện tại và P0/I1 sau một lượt độc lập giả định đạt đủ cổng. Mỗi hàng nêu quyết định, bằng chứng được dùng và giới hạn vẫn còn. Chưa có lượt độc lập thực thì hàng cuối chỉ là điều kiện dự kiến, không phải kết quả.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

**Bài 1.** Instance đang bù để kích thước world có vẻ đúng, nhưng asset không đạt cổng scale 1. Không ký preset. Kiểm Source Unit/Object Scale, Export Global Scale/Apply Unit và Import Uniform Scale/Convert Scene Unit cùng metadata thực. Không suy nguyên nhân duy nhất từ hệ số 100.

**Bài 2.** Cả hai Size=(52,72,95). Tâm expected=(0,6,47.5), observed=(0,0,47.5). Dữ kiện phù hợp với một dịch local Y=-6 cm nhưng chưa chỉ ra khâu tạo dịch. Kiểm origin/source min-max và import translation/bake; không đủ kết luận scale sai vì Size không đổi.

**Bài 3.** Chưa qualified: bounds là cổng cần nhưng không đủ. Giữ row/ảnh và manifest của lần lỗi. Phục hồi dấu trên export copy có revision, xuất tệp mới, nhập vùng thử mới, kiểm lại toàn kit cùng profile rồi lặp độc lập. Không thêm dấu trong Unreal và gán kết quả cho FBX cũ.

**Bài 4.** Candidate bị từ chối, không commit ba row. Report cũ có thể giữ làm lịch sử nhưng bLastUsable=false; LastOutcome=READ_REJECTED với AttemptSerial/reason mới. Người đọc phải kiểm usable và serial trước khi dùng LastRows; mảng còn đủ bốn phần tử không chứng minh attempt mới thành công.

**Bài 5.** Một bảng quyết định phù hợp là:

| Trạng thái | Quyết định và bằng chứng | Giới hạn |
|---|---|---|
| P0/I0 hiện tại | Chưa qualified; giữ cube đúng và AXIS sai như hai dữ kiện riêng của cùng lượt | Không dùng cube ký hướng hay chọn AXIS từ profile khác ghép vào |
| P0/I1 hiện tại | Giữ là ứng viên đạt lượt đầu nếu đủ source/tệp/collector/visual/warnings; lên kế hoạch nhập độc lập bốn tệp | Chưa xác nhận tính lặp lại, chưa batch thư viện |
| P0/I1 sau lượt độc lập giả định đạt | Chỉ khi có bằng chứng thật mới ký QUALIFIED_FOR_THIS_SCOPE theo cùng source/profile/phiên bản | Không bao phủ rig, animation, collision riêng, importer hoặc DCC khác |

Lý do không ký sớm là asset đã sửa tay hoặc lượt nhập phụ thuộc bản trước không kiểm được khả năng tái hiện của đường dữ liệu. Hàng cuối là điều kiện cho bước sau; thiếu lượt thực phải giữ NOT RUN, không điền số dự kiến thay kết quả.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao thay đơn vị hiển thị không đủ chứng minh geometry đã đúng tỷ lệ?
2. Tại sao cube 1 m không thay được AXIS?
3. Size đúng nhưng min/max sai gợi ý điều gì, và chưa chứng minh điều gì?
4. Vì sao REJECT không được tự sửa transform rồi tiếp tục đọc?
5. P0/I1 và P2/I0 khác nhau ở cách quản lý bằng chứng thế nào?
6. Chưa chạy Unreal thì người viết có thể bàn giao gì và không được tuyên bố gì?

<details>
<summary>Tự đối chiếu câu trả lời</summary>

1. Hiển thị, dữ liệu đỉnh và các hệ số của object/export/import là những lớp khác nhau. Phải đọc nguồn và đầu ra ở transform đã chốt, không dùng nhãn m/cm đứng riêng.
2. Khối đều không phân biệt nhiều phép đổi trục và dấu. AXIS có ba thanh khác độ dài; SIGN thêm dấu nội bộ để kiểm mặt trước.
3. Có thể có dịch origin/offset hoặc cách bake khác mà kích thước giữ nguyên. Chưa đủ để xác định chính xác khâu gây lỗi; cần source và import profile.
4. Tự sửa làm mất dữ liệu đầu vào cần chẩn đoán, rồi báo đúng cho một trạng thái khác. Collector chỉ từ chối; sửa được ghi thành revision/attempt mới.
5. I1 chỉ đổi một biến nhập với cùng file P0; P2 tạo file xuất mới nên phải giữ nguồn/profile/tệp tương ứng. Không ghép các asset đạt riêng lẻ thành một profile chưa từng chạy đủ.
6. Có thể bàn giao đặc tả, geometry oracle, graph dự kiến, nguồn tài liệu và kế hoạch nghiệm thu. Mọi import, số đo, hình, lặp lại và qualification chưa thực hiện giữ NOT RUN/UNQUALIFIED.

</details>

## 15. Checklist nghiệm thu / rà soát

- [ ] Source và đích có đơn vị, trước/phải/trên được ghi bằng trục và dấu.
- [ ] Bốn source object đúng bảng, origin gốc, transform identity, không parent.
- [ ] POD giữ độ lệch có chủ đích; không tự center geometry.
- [ ] Export copy và source có revision, không lẫn helper/backup.
- [ ] Mỗi FBX đúng một mesh; profile và tệp của lượt được ghi thật.
- [ ] Importer thực được nhận diện, không suy từ đuôi FBX.
- [ ] Không bù bằng Actor Scale, pivot offset hoặc import offset bí mật.
- [ ] Collector kiểm đúng bốn ref và giữ số đo trước khi so oracle.
- [ ] Candidate đọc dở không usable; mismatch hợp lệ không bị bỏ hàng.
- [ ] Bounds, hướng, dấu nổi và origin có bằng chứng riêng.
- [ ] Warnings và các giới hạn định dạng/phiên bản được giữ.
- [ ] Hai lượt nhập độc lập dùng cùng hợp đồng trước khi ký preset.
- [ ] Không lấy thành công Static Mesh bao phủ rig/animation/collision khác.
- [ ] Mọi phần chưa thực hiện giữ NOT RUN, chưa qualified ghi đúng trạng thái.
- [ ] COLLECTED và MatchCount được đọc riêng; đủ row không tự cấp quyền qualification.
- [ ] Phiếu bàn giao nối source/tệp/profile/report/visual theo cùng revision, không ghép ID giữa các lượt.

## 16. Tài liệu tham khảo

- [Coordinate System and Spaces — Epic, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinate-system-and-spaces-in-unreal-engine?application_version=5.6): trục và hệ không gian.
- [Units of Measurement — Epic, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/units-of-measurement-in-unreal-engine?application_version=5.6): đơn vị mặc định.
- [FBX Static Mesh Pipeline — Epic, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-static-mesh-pipeline-in-unreal-engine?application_version=5.6): phạm vi FBX, origin và định dạng.
- [FBX Import Options — Epic, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-import-options-reference-in-unreal-engine?application_version=5.6): các cờ chuyển đổi/offset.
- [UStaticMeshComponent — Epic, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UStaticMeshComponent?application_version=5.5): GetLocalBounds với Min/Max.
- [Calling Blueprints in the Editor — Epic, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/calling-blueprints-in-the-unreal-editor?application_version=5.6): nút Call in Editor.
- [Export Scene Operators — Blender 4.5](https://docs.blender.org/api/4.5/bpy.ops.export_scene.html): schema exporter FBX.
- [Apply — Blender 4.5](https://docs.blender.org/manual/en/4.5/scene_layout/object/editing/apply.html): chuẩn hóa transform có phạm vi.
- [Scene Properties — Blender 4.5](https://docs.blender.org/manual/id/4.5/scene_layout/scene/properties.html): Unit Scale và đơn vị.
- [Object Origin — Blender 4.5](https://docs.blender.org/manual/nb/4.5/scene_layout/object/origin.html): origin khác geometry.

Các trang Epic được đối chiếu ở nhánh đã ghim; manual Blender liên kết có trang bản dịch vì bản tiếng Anh không đọc được đầy đủ qua công cụ tra cứu, còn schema FBX được kiểm từ API 4.5 chính thức. Không lấy phiên bản tài liệu làm phiên bản project. Bộ kit và dung sai là thiết kế của bài, không phải kết quả được các nguồn chứng nhận.
