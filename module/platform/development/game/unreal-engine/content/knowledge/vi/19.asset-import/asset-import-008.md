# Tổ chức pipeline nhập bằng Interchange và kiểm tra tùy chọn theo định dạng

> **Trọng tâm:** Một tệp được Unreal chấp nhận chưa chứng minh nó đã đi qua pipeline dự định. Cùng một thao tác Import có thể mở tập tùy chọn khác khi đổi định dạng, nội dung nguồn, stack hoặc phiên bản engine. Bài này tổ chức một trạm nhập tài nguyên bảo tàng ảo, nơi mỗi lượt có nguồn, tuyến xử lý, dự kiến đầu ra và bằng chứng đối chiếu rõ ràng.
>
> **Nguyên tắc cốt lõi:** Chốt hợp đồng trước khi nhập; đọc lại tuyến và tùy chọn hiệu lực trước khi xác nhận; kiểm tập asset thực sau khi hoàn tất. Không dùng tên preset, phần mở rộng tệp hoặc cửa sổ đã đóng thay cho bằng chứng về toàn bộ quá trình.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt translator, dữ liệu trung gian, pipeline, stack, factory và asset kết quả mà không coi chúng là các tên khác của một hộp thoại.
- Tách nhập nội dung vào Content Browser khỏi nhập một scene vào Level, chọn đường phù hợp với sản phẩm.
- Lập manifest theo bộ phiên bản và định dạng, giữ thứ tự stack cùng giá trị hiệu lực thay vì chỉ chụp vài checkbox.
- Chuẩn bị hai dạng đóng gói glTF của cùng một mẫu tự tạo và một ảnh màu đối chứng, không thay đổi nội dung rồi gán sai khác cho định dạng.
- Xác định tùy chọn bị ẩn, không áp dụng, khóa hoặc chưa được xác nhận; không tự điền giá trị mặc định.
- Kiểm asset, dependencies, kích thước, vật liệu và đường dẫn bằng ca độc lập; phân biệt import hoàn tất với artifact đã đủ điều kiện dùng.
- Tổ chức reimport, thử thay một tùy chọn và chuyển giao cấu hình mà không sửa tài nguyên dùng chung của project.

Bài thuộc chương **Nhập tài nguyên** của module Unreal Engine với Blueprint và C++. Sản phẩm dùng thao tác Editor và một collector Blueprint chỉ đọc, không cần viết một importer mới. Ví dụ là bục cùng dấu nhô trang trí trong bảo tàng ảo, không phải cơ cấu hay kích thước thiết kế ngoài đời.

**Giới hạn xác nhận:** đây là đặc tả để dựng lại. Chưa tạo tệp nguồn, export glTF, import Unreal, compile Blueprint hoặc chạy collector. Các bảng là dữ kiện thiết kế và tiêu chí; toàn bộ Observed bắt đầu **NOT RUN**. Không có số đo tốc độ, bộ nhớ hoặc bảo đảm tương thích mọi phiên bản kèm bài.

## 1. Hỏi đúng câu trước khi đặt tên pipeline

Nhóm mỹ thuật gửi cùng bục bằng GLB và glTF Separate rồi gửi thêm một PNG. Yêu cầu là nhập vào khu thử, không tự gộp, không tạo scene Actor và không để lựa chọn lượt trước đổi lượt sau. “Dùng Interchange, để mặc định” chưa đủ tái lập.

Mỗi lượt phải chỉ rõ **nguồn**, **tuyến thực**, **giá trị hiệu lực** và **đầu ra chấp nhận**. Phần mở rộng không cho biết số mesh; stack tên Museum không chứng minh bản pipeline còn nguyên. Tài nguyên được tạo chưa chắc đúng pivot, material hay dependencies.

Artifact gọi là Museum Interchange Qualification Desk. Qualification chỉ có nghĩa bộ nguồn/cấu hình đã qua các cổng trong môi trường ghi nhận, không phải chứng nhận Epic. Dựng đường thủ công rõ trước khi tự động hóa; batch script không giải thích hộ sai khác.

## 2. Mô hình tư duy: đường dữ liệu khác đường điều khiển

### 2.1. Năm vai trò cần giữ riêng

| Vai trò | Câu hỏi nó trả lời | Điều không được suy ra |
|---|---|---|
| Translator | Đọc loại nguồn này thành mô tả trung gian như thế nào? | Nhận ra tệp không bảo đảm mọi dữ liệu của tệp được dùng |
| Dữ liệu trung gian | Những đối tượng và thuộc tính nào được mô tả trước khi tạo asset? | Một node dự kiến không phải asset đã có |
| Pipeline | Các phép xử lý và tùy chọn nào được áp lên dữ liệu? | Đặt một checkbox không chứng minh kết quả đã dựng đúng |
| Pipeline Stack | Những pipeline nào tham gia và theo thứ tự nào? | Cùng tên stack không chứng minh cùng nội dung cấu hình |
| Factory và đầu ra | Asset nào được tạo hoặc cập nhật từ mô tả sau xử lý? | Asset được tạo không tự đạt hợp đồng sử dụng |

[Hướng dẫn Interchange của Epic, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/importing-assets-using-interchange-in-unreal-engine?application_version=5.6) mô tả luồng đọc nguồn, xử lý qua stack và tạo asset. Bài dùng mô hình ấy để đặt cổng bằng chứng, không triển khai lại phần nội bộ của engine.

Một pipeline xử lý mesh có thể không phải nơi quyết định mọi tùy chọn ảnh. Nếu một bản nguồn có cả mesh, material và texture, bảng cấu hình phải nêu phần nào thuộc policy hình học, phần nào thuộc policy shading. Không lấy hai mục cùng nằm trong một cửa sổ làm bằng chứng rằng chúng có cùng phạm vi tác động.

### 2.2. Ba cấp cấu hình

Tách cấu hình định tuyến của project, dữ liệu pipeline và giá trị hiệu lực của dialog hiện tại. Chúng có thể khớp nhưng phải đọc lại. Bài chỉ dùng project thử; không sửa default của project sản xuất. Khi lựa chọn cũ xuất hiện, lưu điều quan sát được thay vì kết luận mọi phiên bản đều nhớ options theo một cách.

### 2.3. Phạm vi format agnostic cần hiểu vừa đủ

Framework chung không có nghĩa mọi định dạng có cùng tính năng. Một nguồn ảnh không có skeleton để chọn; một mesh tĩnh không tự có animation để kiểm. “Tùy chọn không thấy” có ít nhất bốn khả năng: UI đang lọc; pipeline không phơi nó ra; nội dung không có phần liên quan; hoặc tuyến/phiên bản không hỗ trợ.

[Interchange Import Reference, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/interchange-import-reference-in-unreal-engine?application_version=5.6) đặt các tùy chọn trong quan hệ với định dạng và stack. Vì thế bài yêu cầu ghi trạng thái option thay vì chép một bảng checkbox chung cho tất cả tệp.

### 2.4. Nhập content không phải nhập scene

Bài chọn **Import vào Content Browser** để tạo asset kiểm riêng; Level thử được dựng thủ công sau đó. Không dùng Import Into Level làm bước thay thế rồi so số Actor với số asset. Nếu cần giữ bố cục scene từ nguồn, đó là một hợp đồng khác với inventory Actor, transform, scene import data và reimport riêng.

Nguồn glTF có thể dùng đường nhập asset hoặc scene, nhưng phải khai báo. [Importing glTF Files, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/importing-gltf-files-into-unreal-engine?application_version=5.6) trình bày hai lối vào này. Bài không lấy khả năng scene import của một định dạng để suy cho định dạng khác.

## 3. Phiên bản, độ hỗ trợ và bằng chứng UI

### 3.1. Bộ môi trường là một phần của đầu vào

Trước lần thử đầu, tạo phiếu MEnv:

| Trường | Nội dung phải ghi |
|---|---|
| Engine | Bản đầy đủ và build thực, không chỉ UE 5 |
| Project | Tên bản thử, revision và trạng thái không có công việc import khác |
| Plugins | Các plugin Interchange liên quan đang bật theo giao diện thực |
| Exporter | DCC, phiên bản, exporter và preset nguồn |
| Import mode | Content Browser, từng tệp một |
| Format route | Định dạng nào thực sự mở cấu hình Interchange trong bản đó |
| UI mode | Bộ lọc và layout đang dùng khi audit |
| Evidence | Ảnh cấu hình, log và manifest do người dựng thực tạo |
| Unknowns | Điều không đọc được hoặc chưa kiểm ở môi trường này |

Các dòng Engine và exporter không được điền từ tên đường dẫn tài liệu. Bài đối chiếu guide UE 5.6 và API UE 5.5 khi có ghi rõ; không biết engine người học đã cài. Khi bản đang dùng khác, tạo MEnv mới và qualification mới, không sửa ngày hoặc đổi nhãn bản cũ.

### 3.2. Giữ phạm vi được qualification

Guide UE 5.6 gắn caveat thử nghiệm cho tuyến FBX Interchange; baseline bài dùng glTF, không bật cờ để ép FBX. Không tắt cả hệ import hay sửa pipeline engine để làm hai UI giống nhau. Nguồn đều tự tạo, bình thường; đây không phải bài kiểm parser hoặc thử tệp hỏng.

### 3.3. Trạng thái của một option phải có tên

Dùng một trong các nhãn sau trong OptionRows:

| Nhãn | Nghĩa trong hồ sơ |
|---|---|
| VISIBLE_SET | Đã thấy, đã đặt và đã đọc lại giá trị |
| VISIBLE_LOCKED | Đã thấy nhưng lượt này không cho sửa |
| HIDDEN_BY_FILTER | Bật/tắt bộ lọc thích hợp cho thấy nó; có bằng chứng trước–sau |
| NOT_APPLICABLE | Hợp đồng nguồn không có dữ liệu tương ứng và đã xác nhận lý do |
| NOT_EXPOSED | Pipeline/tuyến này không cho thấy field cần kiểm sau audit UI |
| UNCONFIRMED | Chưa đủ dữ kiện để phân loại |

NOT_APPLICABLE không đồng nghĩa false. HIDDEN_BY_FILTER không đồng nghĩa không hỗ trợ. UNCONFIRMED không được chuyển thành VISIBLE_SET vì đồng đội nhớ bản trước có giá trị ấy.

Một hàng ghi OptionName, PipelinePath hoặc vùng cấu hình, State, Value, Why và EvidenceId. Nếu State không phải VISIBLE_SET/VISIBLE_LOCKED thì Value dùng NOT READ, không dùng số 0. Chỉ thêm giá trị có chứng cứ; từ “mặc định” phải đi cùng nơi và phiên bản đọc.

### 3.4. Cổng luồng và giới hạn

Preview là dự kiến; ActualInventory là đầu ra thật. Đổi options sau Preview làm bản dự kiến cũ hết hiệu lực.

```mermaid
flowchart TD
    A[Chốt nguồn và MEnv] --> B[Kiểm package và đích mới]
    B --> C{Nguồn rõ}
    C -->|Không| D[Dừng và ghi reason]
    C -->|Có| E[Mở Import Content]
    E --> F[Đọc route và stack]
    F --> G{Đúng tuyến}
    G -->|Không| D
    G -->|Có| H[Audit options theo format]
    H --> I{Đủ field bắt buộc}
    I -->|Không| D
    I -->|Có| J[Lưu preview current]
    J --> K[Gửi một import]
    K --> L[Quan sát trạng thái engine]
    L --> M[Inventory output]
    M --> N[Đọc bounds và kiểm hình]
    N --> O{Đủ bằng chứng}
    O -->|Không| P[NeedsReview hoặc NOT RUN]
    O -->|Có| Q[Qualification có phạm vi]
```

Các nhãn của sơ đồ thuộc protocol bài, không phải enum Interchange. Chưa chạy không đi qua cổng thực nghiệm bằng phép tính tay.

## 4. Sản phẩm mẫu: Museum Interchange Qualification Desk

### 4.1. Đầu vào và đầu ra

Artifact bàn giao gồm một nguồn DCC tự tạo, hai gói glTF cùng hình học, một ảnh đối chứng độc lập, ba profile manifest theo mục đích, một Level kiểm, collector chỉ đọc và bộ hồ sơ từng ca. Không có import tự động hay chức năng sửa asset sau kiểm.

```text
Mẫu nguồn
  MIQ_Source.blend hoặc nguồn DCC tương đương
  FixtureRevision = MIQ-R01

Gói hình học
  GLB_R01/MIQ_Podium.glb
  GLTF_R01/MIQ_Podium.gltf + tài nguyên do exporter xuất

Ảnh độc lập
  PNG_R01/MIQ_ColorCard.png

Project thử
  /Game/MIQ/Profiles
  /Game/MIQ/Runs/G01
  /Game/MIQ/Runs/G02
  /Game/MIQ/Runs/T01
  /Game/MIQ/Review
```

Đường dẫn trên là quy ước trong project học tập, không phải chỉ thị ghi vào kho bài. Mỗi ca có thư mục đích mới, trống và chỉ thuộc ca ấy. Không import đè asset của ca nền để tiết kiệm thời gian. Nếu engine sinh thêm cấu trúc con, giữ nguyên để inventory; không dọn trước khi ghi nhận.

Đầu ra thành công của đường hình học là một Static Mesh đủ hợp đồng và không có Actor được sinh vào Level bởi thao tác Import Content. Tập material/texture được kiểm theo profile cụ thể; không đặt một tổng asset cứng cho mọi pipeline. Một Preview còn dự kiến thứ chưa giải thích thì chưa đủ điều kiện bấm Import baseline.

### 4.2. Nguồn hình học bất đối xứng

Trong DCC tạo một object mesh tên MIQ_Podium từ hai phần box, một phần thân và một dấu nhô. Không đặt armature, animation, camera, light hoặc LOD. Gộp hai phần thành cùng một object nhưng không cần boolean union. Không có mặt bên trong được dùng làm tính năng; bài chỉ audit bounds và hình dấu.

Chọn hệ tọa độ nguồn mét, Z đứng trong nguồn DCC. Bảng là miền vertex của từng phần trước export, không phải transform của hai Actor ngoài scene:

| Phần | Min nguồn (m) | Max nguồn (m) | Vật liệu nguồn |
|---|---|---|---|
| Thân | (-0.30,-0.20, 0.00) | (0.30, 0.20, 1.00) | M_SourceBody |
| Dấu nhô | (0.30,-0.04, 0.70) | (0.45, 0.04, 0.85) | M_SourceMark |

Object origin tại (0, 0,0); location/rotation bằng không, scale bằng một. Hai vùng vật liệu là màu PBR phẳng khác nhau, không texture, không node thủ tục. Gán đúng face region trong DCC. Xuất normal/UV có trong nguồn, không thêm modifier sinh hình chưa áp.

Miền tổng có kích thước 0.75 × 0.40 × 1.00 m. Sau chuỗi chuyển đổi được qualification, ba cạnh của hộp local phải tương ứng 75, 40, 100 cm; khi sắp tăng dần là **40,75,100 cm**. Dung sai thiết kế của bài là 0.10 cm mỗi cạnh. Đây là oracle về kích thước, không tự kiểm hướng hoặc pivot.

Vì exporter/importer có phép đổi hệ trục, bài không đoán dấu của mọi trục chỉ từ tên format. Phiếu axis phải ghi hướng thân đứng, dấu nhô phía nào trong asset preview và ánh xạ đã được người dựng chốt. Chỉ ký profile khi hướng/pivot được kiểm riêng; một vector kích thước đã sort không chứng nhận orientation.

### 4.3. Tạo hai gói tương đương

Lưu MIQ-R01; cùng một object selection, exporter và options, chỉ đổi GLB sang glTF Separate. Không sửa geometry/origin/material giữa hai lần. Lưu export evidence. [glTF Support, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/gltf-file-format-support-in-unreal-engine?application_version=5.6) mô tả hai cách đóng gói; bài không suy chúng luôn tạo cùng asset path.

Nếu dùng Blender 4.5, đối chiếu [manual glTF](https://docs.blender.org/manual/en/4.5/addons/import_export/scene_gltf2.html) về selection/data/Y Up. Không đổi trục hai lần; qualification bằng dấu nhô, không bằng tên preset. Chép nguyên bộ thư mục Separate do exporter tạo, giữ quan hệ tệp .gltf/.bin/tài nguyên rời; không rename riêng dependency hay sửa byte. Đây chỉ là nguồn tự tạo bình thường.

### 4.4. Ảnh đối chứng và giới hạn so sánh

Tự tạo MIQ_ColorCard.png 256×256, bốn góc mỗi góc 128×128: đỏ, xanh lá, xanh dương, xám trung tính. Không có alpha, không normal map, không metadata đặc biệt hay đường dẫn ngoài. Ghi đây là ảnh màu được chủ ý dùng như color, không phải mask tuyến tính.

Ảnh này được nhập độc lập để kiểm đường texture và option theo format. Nó **không** là texture đang tham gia material của MIQ_Podium; không ghép hai bài toán rồi nói GLB mất ảnh vì ca PNG có màu khác.

Hồ sơ ảnh kiểm Source dimensions= 256×256, asset class Texture2D, sRGB/compression theo policy đã xác nhận và xem bốn vùng bằng preview. Không lấy độ phân giải mip đang hiển thị làm dimensions của nguồn. Không dùng số byte tệp PNG để dự đoán memory GPU.

### 4.5. Quyết định thiết kế

| Quyết định | Lý do | Đánh đổi cần chấp nhận |
|---|---|---|
| Một mesh bất đối xứng | Kích thước và dấu nhô phát hiện nhiều lỗi mà cube đều không cho thấy | Không đại diện skeleton, animation hay scene phức tạp |
| Hai gói từ cùng revision | Cô lập đóng gói khỏi thay đổi nguồn | Cần giữ nguyên thư mục dependencies và chứng cứ export |
| PNG độc lập | Buộc audit tuyến ảnh mà không lẫn material từ mesh | Chưa đánh giá material graph có texture |
| Đích mới mỗi ca | Không cho rename/overwrite cũ che nguồn gốc | Sinh nhiều asset thử, cần dọn có kế hoạch sau kiểm |
| Manifest thay “preset đúng cho mọi thứ” | Ghi đúng điều đã qualification ở bộ phiên bản cụ thể | Mất công đọc lại options thay vì import mù |
| Collector chỉ đọc bounds | Có dữ liệu định lượng mà không tự vá output | Không thay kiểm face region, source data hay render |
| Manual trước automation | Dễ lần lại một lựa chọn có hậu quả gì | Không đo throughput batch trong bài này |

Ngoại lệ phải có đường dừng. Nếu profile Geom không xác định được cách tắt import vật liệu, không tự dùng một checkbox khác để thay. Đặt Gate=UNCONFIRMED và chọn giữ materials như một biến thể mới có inventory riêng, hoặc điều tra đúng tuyến trước khi tiếp tục. Không đổi oracle của baseline sau khi đã thấy đầu ra.

### 4.6. Cổng bàn giao của sản phẩm đầu-cuối

Người nhận phải lần được từ một gói nguồn đến một kết luận có phạm vi mà không hỏi lại “ảnh này của lượt nào?”. Vì vậy, Museum Interchange Qualification Desk không kết thúc ở việc tạo ba profile. Nó nối các phần 5–10 thành một hồ sơ theo chuỗi dưới đây; mỗi hàng phải có EvidenceId thật hoặc ghi rõ phần chưa thực hiện.

| Cổng bàn giao | Artifact được giữ | Điều kiện qua cổng và lý do |
|---|---|---|
| Nguồn và môi trường | MIQ-R01, inventory từng gói, selection/export settings và MEnv | GLB/glTF phải xuất từ cùng hiện trạng; nhờ vậy khác biệt sau nhập mới có thể được khoanh vùng theo đóng gói hoặc tuyến, thay vì trộn thay đổi mỹ thuật |
| Tuyến và policy | Entry point thực, ordered pipeline paths/revision và OptionRows của từng run | Những field bắt buộc phải có trạng thái và giá trị đọc được; tên stack giống nhau không đủ vì asset pipeline hoặc thứ tự có thể đã đổi |
| Kế hoạch và request | PlannedInventory, PreviewEvidenceId của cấu hình cuối, RunId và đích mới | Preview còn hiệu lực trước một request duy nhất; tách đích giúp không nhầm asset cũ là đầu ra của ca hiện tại |
| Đầu ra và phép đọc | ActualInventory, warning/log thật, report collector gắn đúng run/ref/revision | Có đủ dữ kiện mới ghi OutputAudited; Captured chỉ xác nhận phép đọc hoàn chỉnh, còn SizeMatchCount trả lời riêng về oracle kích thước |
| Đủ dùng và kiểm lặp | Audit dấu nhô/origin/face region, so G01/G02 và G03/G04 độc lập | Ba cạnh đạt không thay thế hướng, pivot hoặc policy vật liệu; lượt độc lập giúp tránh lấy trạng thái reimport làm bằng chứng cho fresh import |
| Kết luận và chuyển giao | Kết quả từng tiêu chí, unknowns, phạm vi MEnv/source/profile và nơi giữ báo cáo | Chỉ Qualified trong miền đã kiểm; người nhận phải thấy phần nào NOT RUN, FAIL hay INCONCLUSIVE và bước nhỏ nhất để tiếp tục |

Một gói bàn giao trước khi mở DCC/Unreal chỉ có thể chứa đặc tả nguồn, manifest mẫu, thuật toán collector và kế hoạch kiểm. Khi đó, các EvidenceId quan sát chưa có phải được ghi “chưa tạo”, không điền đường dẫn trông có vẻ thật. Kết quả phép tính tay của oracle không được chuyển vào cột Actual. Thời gian import, mức dùng bộ nhớ và throughput vẫn **NOT MEASURED**.

Ví dụ ngoại lệ: G02 có report Captured và ba hàng đạt kích thước, nhưng hồ sơ glTF Separate chưa xác nhận đủ package hoặc chưa có ảnh dấu nhô của chính G02. Giữ nguyên report như bằng chứng bounds của lượt đó, còn cổng qualification ở NeedsReview. Không lấy ảnh GLB của G01 điền thay; quay lại gói nguồn nếu inventory chưa rõ, hoặc bổ sung audit hình của đúng asset nếu phần nguồn đã đạt. Sau thay đổi nguồn phải tăng revision và làm lại các cổng bị ảnh hưởng, không sửa nhãn báo cáo cũ.

Trước chuyển giao, lưu report lịch sử ra hồ sơ có revision rồi mới Clear/Close collector theo phần 8. Clear không xóa import evidence, Close không hủy engine import. Cách chia cổng này giữ được cả kết quả có ích lẫn giới hạn của nó: người nhận biết phải bổ sung phép kiểm nào, không phải làm lại mọi thứ hoặc tin một dòng “đã import xong”.

## 5. Tổ chức profile và stack mà không sửa nguồn dùng chung

### 5.1. Ba profile có phạm vi cụ thể

Profile là **gói chính sách của bài**, không phải lời khẳng định một asset engine sẽ có tên đúng như bảng. Nó có manifest và trỏ tới tuyến đã xác nhận trong project thử:

| ProfileId | Nguồn | Mục đích | Đầu ra dự định |
|---|---|---|---|
| P_GEOM_R01 | GLB hoặc glTF cùng MIQ-R01 | Hình học tĩnh, không nạp material/texture nếu các cổng này thật sự được phơi và đã tắt | Một Static Mesh, material sử dụng sau do Level thử gán |
| P_SHADE_R01 | GLB hoặc glTF cùng MIQ-R01 | Hình học và hai material nguồn; không texture vì nguồn không có | Static Mesh cùng materials được preview xác nhận |
| P_COLOR_R01 | PNG color card | Texture màu riêng, không nội dung mesh/scene | Một Texture2D |

P_GEOM_R01 là ứng viên cấu hình, không được gọi “qualified” trước G01/G02 và ca lặp độc lập. Khi material import bị tắt mà engine còn tạo hỗ trợ nào đó, giữ ActualInventory và kiểm nguồn; không xóa hỗ trợ trước để có một hàng đẹp.

Đối với P_SHADE_R01, không dự đoán tên/lớp material cụ thể theo trí nhớ. Chốt lựa chọn import material được thấy, rồi Preview PlannedInventory. Nếu chọn material instance, ghi parent policy; nếu chọn material riêng, ghi lớp thật sau import. Hai lựa chọn là hai profile khác nhau, không cùng một baseline.

### 5.2. Bản đồ cấu hình project

Trong project thử mở Project Settings, tìm Interchange, đọc các stack cho Import Content và phần override theo translator nếu bản ấy phơi. Chụp vị trí, tên stack, ordered entries và loại nguồn áp dụng. Không kết luận default route chỉ từ thứ tự những dòng trông nổi bật.

Nếu muốn dùng asset pipeline riêng, sao chép pipeline được phép chỉnh vào /Game/MIQ/Profiles theo cách Editor hỗ trợ và lưu đường dẫn mới. **Không sửa trực tiếp asset trong Engine/Plugins.** Trước khi trỏ stack tới bản sao, ghi ordered list ban đầu để có thể phục hồi. Nếu bản sao không giữ lớp/options cần thiết, không tiếp tục gán hàng loạt.

Bản nền của bài có thể hoàn thành bằng lựa chọn stack sẵn có trong dialog và manifest mỗi lượt, không bắt buộc thêm pipeline tùy biến. “Tổ chức pipeline” bao gồm chốt route, phạm vi, thứ tự và evidence; không đồng nghĩa phải override một hàm C++.

### 5.3. Thứ tự và revision

Ghi ordered paths thật; nếu hai pipeline tác động cùng miền, chưa có bằng chứng thì không đoán cái nào thắng. ProfileId không thay RunOptions. Đổi thứ tự, asset pipeline hoặc property phải tăng policy revision và kiểm lại.

Không thêm pipeline bù scale để làm oracle đạt. Điều tra source–export–conversion trước. Chuyển profile sang project/plugin/bản khác tạo một MEnv chưa qualification, dù asset copy được và icon bình thường.

## 6. Ma trận tùy chọn theo định dạng

### 6.1. Đọc cửa sổ như một tập điều kiện, không như checklist chung

Mỗi lần import, trước khi bấm nút xác nhận, lưu ít nhất bốn ảnh hoặc bản ghi tương đương: nguồn/đích; stack đã chọn; những nhóm option liên quan; Preview sau chỉnh. Nếu UI có ít nhiều trang hơn, EvidenceId có thể trỏ nhiều ảnh nhưng không được bỏ những field quyết định hợp đồng.

Bảng dưới là **yêu cầu audit của artifact**, không khẳng định mọi ô luôn hiện trong mọi phiên bản:

| Miền chính sách | GLB/glTF hình học | PNG độc lập | Hành động khi chưa xác nhận |
|---|---|---|---|
| Loại import | Content, không scene | Content, không scene | Dừng, chọn lại entry point |
| Chọn mesh tĩnh | Xác nhận ở tuyến đang dùng | Không áp dụng với nguồn ảnh | Không lấy “Force” thay hiểu nguồn |
| Gộp mesh | Không chủ động gộp nguồn khác; nguồn nền chỉ một mesh | Không áp dụng | Ghi option phơi thực, không suy từ count 1 |
| Offset hình học | Không bù translation/rotation/scale sau nguồn | Không áp dụng | Giữ giá trị đọc lại và lý do |
| Material | Tắt ở P_GEOM; bật và chốt cách tạo ở P_SHADE | Không áp dụng | Nếu không phơi, chưa qualification profile này |
| Texture từ nguồn mesh | Tắt ở P_GEOM; nguồn P_SHADE không chứa ảnh | Texture là nội dung chính | Kiểm actual output, không đồng nhất hai vai trò |
| Normal/tangent | Chốt cách dùng dữ liệu nguồn hay dựng lại | Không áp dụng | Giữ policy và kiểm hình ở Static Mesh Editor |
| LOD/Nanite/lightmap | Không bật thử để “tối ưu” baseline | Không áp dụng | Ghi giá trị thực; không đo chi phí ở bài này |
| Color space/compression | Không có texture nguồn nền | Audit như color card | Không tự coi thiếu field là false |

Một field false có thể được lưu khác với không áp dụng. Ví dụ Import Materials=false ở P_GEOM là quyết định có thể ảnh hưởng nguồn; “Skeleton không áp dụng” là giải thích vì sao nguồn không có skeleton. Dùng chung ô false sẽ làm người đọc tưởng đã có một phép kiểm mà thực ra không tồn tại.

### 6.2. Những điều bảng option chưa chứng minh

Ghi filter/layout; field bị lọc không phải false. Không ghép ảnh của hai dialog. Nếu nguồn đổi khi dialog đang mở, hủy lượt trước request và tạo RunId mới.

Normal/tangent policy cần hình kiểm riêng; bounds không chứng minh shading. Không áp quy ước UCX từ workflow khác vào glTF rồi tự nhận custom collision được hỗ trợ. Collision/Nanite/LOD nếu xuất hiện cần ghi giá trị thật, nhưng bài chưa nghiệm thu movement hay chi phí.

Với PNG đọc Source dimensions, color properties và compression trong Texture Editor; ghi channel/mip preview. Thumbnail không phải phép đo màu, mip hiển thị không phải độ phân giải nguồn và byte PNG không phải memory GPU.

## 7. Protocol một lượt import có thể lặp lại

### 7.1. RunId và trạng thái

Tạo bảng RunRegister do người dựng quản lý. Các trạng thái là thuật ngữ của bài, không phải enum nội bộ Interchange:

```text
Planned
  → SourceChecked
  → RouteChecked
  → OptionsChecked
  → PreviewChecked
  → ImportRequested
  → EngineObserved
  → OutputAudited
  → Qualified hoặc NeedsReview

Nhánh dừng trước request: Rejected hoặc CancelledBeforeImport
Nhánh sau request thiếu bằng chứng: Incomplete
```

Chỉ một hàng đang làm việc. Không dùng cùng RunId cho lần retry. Trước request có thể hủy sạch về quy trình của bài; sau request không được nói “đã hủy engine” chỉ vì người dựng đóng cửa sổ ghi chép. Xem trạng thái thực trong Editor và giữ những asset đã tạo để inventory.

RunId dùng G01, G02, S01, T01; khi thử lại dùng G01_A02, không ghi đè G01. Folder đích cũng khác. Những suffix này là quy ước người học, không phải auto-generated job ID của engine.

### 7.2. SourceChecked

1. Đóng công việc import khác trong project thử; lưu trạng thái nguồn và project cần giữ.
2. Xác nhận file do mình tạo, đúng revision và đúng dạng gói.
3. Với glTF Separate, kiểm inventory package: đường dẫn .gltf, .bin và dữ liệu rời được exporter ghi; giữ quan hệ thư mục.
4. Ghi exporter/preset/selection và số object dự định, không dựa vào file size để suy số mesh.
5. Xác nhận thư mục đích mới, không có asset của lượt cũ; nếu có, chọn đích khác, không tự overwrite.
6. Ghi SourceEvidenceId; nguồn chưa rõ thì dừng trước mở dialog.

Bài không yêu cầu kiểm bằng sửa JSON hoặc nhị phân. Một package có cấu trúc không giống manifest là lỗi nguồn cần quay lại exporter. Chỉ dùng tệp bình thường đã tự tạo, không tạo missing dependency nhân tạo để đánh giá độ bền engine.

### 7.3. RouteChecked và OptionsChecked

Mở Import vào đúng folder trong Content Browser. Xem giao diện thực: có phải cấu hình Interchange không, stack nào đang được chọn, có override dự kiến nào khác không. Nếu thực tế mở một importer khác, ghi RouteMismatch; hủy trước request và điều tra phiên bản/plugin/format, không đặt tên hồ sơ là Interchange vì đề bài muốn như vậy.

Đọc lại nhóm phù hợp profile. Với mỗi field quyết định, tạo OptionRow. Không có đủ evidence cho một field bắt buộc thì giữ OptionsChecked=false. Người dựng chỉ được chọn một trong hai đường: giải thích và xác nhận field đúng, hoặc khai báo profile khác trước khi nhập.

Đối với một mesh đơn, việc tắt Combine rồi vẫn có một mesh không kiểm được “không gộp” trong trường hợp nhiều mesh. Đó là lý do ca mở rộng có hai object riêng ở mục 11. Hợp đồng nền chỉ nói source có một mesh và actual set phải phù hợp source đó.

### 7.4. PreviewChecked

Lưu PlannedInventory theo loại/tên/đường dẫn dự kiến khi tuyến cung cấp. Không phơi thông tin bắt buộc thì ghi UNAVAILABLE và chưa qualification, không bịa từ thumbnail. Baseline chọn tuyến có thể kiểm kế hoạch.

Sửa option sau preview làm evidence cũ hết hiệu lực; tạo bản mới cho configuration cuối. Planned không được ghi đè bằng actual sau import.

### 7.5. ImportRequested và EngineObserved

Bấm Import một lần, theo dõi thông báo/log thật; không dùng Delay cố định hay thời gian bấm tay làm dấu hoàn tất. Chưa rõ thì Incomplete, không retry song song.

Giữ error/warning cùng run; warning ảnh hưởng hợp đồng thì chưa qualification, warning khác cần lý do phân loại. Đóng sổ hoặc dialog không tự chứng nhận engine đã hủy công việc.

### 7.6. OutputAudited

1. Lập ActualInventory từ đúng folder và các tài nguyên liên quan của lượt.
2. Đếm theo lớp; giữ danh sách assets bất ngờ thay vì chỉ tổng.
3. Mở từng mesh, ghi import source thông tin mà Editor phơi, bounds/pivot và material slots thật.
4. Mở ảnh của ca T01 và đọc properties như mục 6.2.
5. Xác nhận Import Content không tự làm scene Actor xuất hiện trong Level do chính thao tác ấy; Actor collector tạo thủ công là bước khác.
6. So Planned với Actual, chốt difference theo loại và giữ warning evidence.
7. Chỉ sau audit mới đặt mesh vào Level thử và chạy collector; không sửa build scale, vertex hoặc source data của asset để ép collector đạt.

Asset helper/import data do engine tạo phải được phân biệt với asset người học mong dùng. Nếu nó có trong inventory và giải thích được bằng route, đưa vào documented support set. Không biến “một Static Mesh gameplay” thành “toàn bộ folder chỉ được có một object bất kể importer”.

## 8. Level kiểm và collector Blueprint chỉ đọc

### 8.1. Vì sao cần một bộ đọc nhỏ?

Việc ghi bounds bằng tay có ích nhưng dễ chép nhầm một component sang dòng khác. Bộ đọc của bài chỉ gom ba mesh kết quả vào ba row và tính cạnh hộp local. Nó không import, không tự chấp nhận pipeline, không sửa mesh và không chứng minh orientation/material/dependencies.

Dùng [UStaticMeshComponent, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UStaticMeshComponent?application_version=5.5) để đối chiếu hàm GetLocalBounds. Đọc bounds từ component gắn mesh đúng; không thay bằng Actor bounds chứa cả những component trang trí khác. Hợp đồng Blueprint dưới đây là thuật toán do bài định nghĩa, các tên CaptureBounds/ValidateSources không phải node engine có sẵn.

### 8.2. Tạo nguồn Level

Tạo L_MIQReview và BP_MIQCollector từ Actor: SceneRoot với SlotG01, SlotG02, SlotS01 là StaticMeshComponent, No Collision, không simulate/tick. Relative rotation 0, scale 1; vị trí lần lượt (0, 0,0), (200, 0,0), (400, 0,0)cm.

Gán đúng ba asset của ba run. Ba biến StaticMesh reference Instance Editable ExpectedG01/ExpectedG02/ExpectedS01 cũng trỏ đúng yêu cầu, không phải evidence importer. Audit path/source thủ công trong manifest.

Không BeginPlay, timer, input, widget hay auto-capture trong Construction Script. Hàm tác vụ Call In Editor do người dựng bấm sau compile. Có thể gán material kiểm trung tính cho G01/G02 như component override và ghi rõ; S01 không override khi audit vật liệu nguồn. Không dùng count material của component suy default asset.

### 8.3. Schema dữ liệu

```text
E_MIQCaptureOutcome
  NoCapture, Captured, Rejected

ST_MIQBoundsRow
  RowId: Name
  MeshIdentity: StaticMesh reference
  MinLocal: Vector
  MaxLocal: Vector
  SizeLocal: Vector
  ShortCm: Float
  MiddleCm: Float
  LongCm: Float
  bGeometrySizeMatches: Boolean

ST_MIQBoundsReport
  AttemptSerial: Integer
  FixtureRevision: String
  EnvironmentId: String
  RunG01: String
  RunG02: String
  RunS01: String
  bReadCompleted: Boolean
  Rows: array ST_MIQBoundsRow
  SizeMatchCount: Integer
  Outcome: E_MIQCaptureOutcome
  Reason: String
```

BP có ConfigRevision mặc định MIQ-R01; EnvironmentId và ba RunId string phải được người dựng điền từ hồ sơ. AttemptSerial ban đầu0, bBusy=false, bClosed=false, bLastUsable=false, LastReport NoCapture. Không tự set bLastUsable=true trong Details để dùng report cũ.

Expected sizes là hằng của collector: Short 40, Middle 75, Long 100 cm, tolerance 0.10 cm. Audit transform dùng sai số 0.001 cho từng thành phần location/rotation/scale; không bù transform trong hàm đọc. Không cho biến ExpectedSize nhận từ chính bounds đọc, vì như vậy phép kiểm luôn đúng. Nếu đổi nguồn, cần revision và expected mới trước ca, không sửa expected sau thấy mismatch.

### 8.4. ValidateSources và ReadOne

ValidateSources là hàm pure theo nghĩa không mutation: kiểm Actor chưa Closed; metadata không rỗng; ba component hợp lệ; mesh từng slot khác None và đúng Expected tương ứng; ba Expected refs khác nhau; rotation/scale slot đúng hợp đồng. Không cần cùng một mesh asset để chứng minh nguồn tương đương: G01/G02/S01 là ba asset path riêng do ba lượt tạo.

ReadOne nhận RowId và component. Lưu mesh identity đầu; gọi Get Local Bounds một lần vào Min/Max tạm. Kiểm mỗi giá trị hữu hạn, Max>=Min mỗi trục và cả ba cạnh >0. Không gọi getter nhiều lần trực tiếp trong biểu thức rồi ghép dữ liệu khác mốc. Size=Max-Min.

Sort ba cạnh bằng ba phép so–đổi chỗ cố định:

```text
a = Size.X; b = Size.Y; c = Size.Z
nếu a > b: đổi a và b
nếu b > c: đổi b và c
nếu a > b: đổi a và b
Short=a; Middle=b; Long=c
Match = abs(a-40)<= 0.10
     và abs(b-75)<= 0.10
     và abs(c-100)<= 0.10
```

Đọc lại mesh reference cuối và đòi đúng đầu. Không đọc giá trị Match từ TextBlock hoặc từ manifest tự khai. Hàm trả bReadOK, Reason và CandidateRow; false thì row chưa được đưa vào report. **bReadOK không đồng nghĩa Match=true**: một asset đúng ref nhưng cao sai vẫn có thể được đọc hoàn chỉnh và phải xuất mismatch.

Sort cạnh cố ý bỏ thông tin thứ tự trục để cô lập scale khỏi orientation. Hệ quả quan trọng là collector không chứng minh dấu nhô hướng đúng. Cổng orientation vẫn cần ảnh/Editor audit. Đừng biến phần bị bỏ qua trong thuật toán thành một “test đã pass”.

### 8.5. CaptureBounds: candidate trước, commit sau

Hàm Call In Editor CaptureBounds thực hiện đồng bộ, không Delay, không timer, không bắt đầu import khác trong nó. Thứ tự graph:

1. Nếu bBusy=true, trả BUSY qua log riêng và không sửa report/counter của lượt đang làm.
2. Tăng AttemptSerial đúng một lần; đặt bLastUsable=false trước mọi guard có thể thất bại, giữ LastReport trước là lịch sử.
3. Nếu bClosed hoặc ValidateSources thất bại, tạo report Rejected của attempt mới, bReadCompleted=false, Rows rỗng, Reason cụ thể; log và return.
4. Đặt bBusy=true. Chụp metadata/ref đầu vào thành local variables; tạo CandidateRows rỗng, capacity logic đúng 3.
5. Gọi ReadOne lần lượt G01/G02/S01 theo ba lời gọi hữu hạn. Bất kỳ bReadOK=false thì bỏ candidate đang dở, LastReport=Rejected của attempt mới, bLastUsable=false, bBusy=false rồi return.
6. Đòi CandidateRows có đúng 3 RowId duy nhất. Không pad một row bằng (0, 0,0).
7. Đọc lại metadata, three refs và component transform; phải bằng snapshot đầu theo tolerance đã khai. Nếu đổi, reject SOURCE_DRIFT dù ba row riêng đều đọc được.
8. Tính SizeMatchCount từ ba flag; đặt bReadCompleted=true, Outcome=Captured, Reason=READ_COMPLETE. Copy CandidateRows vào LastReport bằng một lần commit rồi bLastUsable=true, bBusy=false.
9. Print String với Print to Log cho header và ba row, gắn cùng AttemptSerial. Report chỉ chứng nhận capture bounds, không ghi PROFILE_PASS.

Captured với SizeMatchCount= 2 là kết quả đọc hợp lệ nhưng không đạt oracle kích thước toàn bộ. Nó khác Rejected do source missing. Giữ hai loại này trong hồ sơ để người dựng biết phải sửa công cụ hay điều tra pipeline.

Tất cả đường sau bBusy=true phải đặt lại bBusy=false trước return. Blueprint không có exception handler tự chữa ở đây; người dựng phải nối các nhánh thất bại tường minh. Nếu compile hỏng thì dừng, ghi thông báo thật, không điền ba row expected.

### 8.6. Clear và Close có phạm vi

ClearReport Call In Editor từ chối nếu Busy; nếu không, bLastUsable=false, LastReport=NoCapture, không reset AttemptSerial. Không xóa mesh hoặc asset; không sửa source và không xóa log. Việc report trống không chứng minh asset chưa từng được import.

CloseCollector từ chối khi Busy, còn lại đặt bClosed=true, bLastUsable=false và clear refs của output report nếu không cần giữ; ba component có thể được người dựng gỡ thủ công sau lưu hồ sơ. Nó không xóa asset trong Content Browser và không hủy import engine nào vì collector không sở hữu import.

Muốn mở phiên collector mới, dùng instance mới từ class đã audit, không bật bClosed=false bằng tay để báo sequence mới. LastReport lịch sử phải được lưu vào hồ sơ trước Close nếu cần dùng; một struct trong Actor chưa được serialize thành báo cáo bên ngoài chỉ vì đã Print to Log.

## 9. Tách cổng “đã nhập” khỏi “đủ dùng”

### 9.1. Bảng kết luận theo lớp

| Lớp | Bằng chứng tối thiểu | Chưa chứng minh |
|---|---|---|
| Route | MEnv, entry point, stack và dialog/evidence của đúng run | Output đã đúng |
| Options | Giá trị hiệu lực và trạng thái từng field bắt buộc | Engine đã áp đúng mọi giá trị |
| Import | Thông báo/log cùng ActualInventory | Kích thước/hướng/slots đủ dùng |
| Bounds | Collector read-complete, row cùng run/ref và oracle | Orientation, pivot, shading, collision |
| Visual/source | Dấu nhô, origin, slot-region và source record đúng revision | Hiệu năng hoặc tất cả góc nhìn |
| Repetition | Lượt độc lập cùng cấu hình, điều kiện nguồn và output đối chiếu | Tính xác định mọi tệp/phiên bản |

Với P_GEOM, material kiểm gán trong Level không thể chứng minh import material bị tắt. Bằng chứng phải ở Options, Preview và ActualInventory/default asset. Với P_SHADE, hai slot không chứng minh face region đúng; phải xem dấu nhô/thân có đúng vùng vật liệu nguồn.

### 9.2. Chuỗi ca nền và giới hạn

G01=GLB/P_GEOM, G02=glTF/P_GEOM, S01=GLB/P_SHADE, T01=PNG/P_COLOR; G03/G04 là fresh import độc lập lặp G01/G02 ở đích mới. Mọi nguồn giữ MIQ-R01. Collector đọc G01/G02/S01; bộ lặp dùng instance collector khác cùng schema, gán đúng ba run/ref có ghi rõ.

So loại nội dung, oracle và evidence, không đòi tên generated asset giống nhau. Same name có thể khác nguồn; khác path có thể cùng hợp đồng. Nếu bounds sai, giữ raw rồi điều tra source/export/conversion, không bù Actor scale. Hình material phải audit không che bằng override.

Tuyến khác dự định là RouteMismatch của protocol, không chứng minh format không nhập được. Bài không đo chi phí; số pipeline, file size hay thời gian thao tác tay không thay benchmark.

## 10. Reimport và thay đổi pipeline có kiểm soát

Reimport khác fresh import vì asset có history/import data. [UInterchangeTranslatorBase::SetSettings, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/InterchangeCore/UInterchangeTranslatorBase/SetSettings?application_version=5.5) ghi quan hệ settings với reimport; project default hiện tại không đủ mô tả asset cũ.

Dùng asset riêng, không G01/G02 đang đối chứng. Ghi path/ref và data trước, đọc route/options được phơi. Nguồn R02 chỉ tăng thân từ 1.00 lên 1.10 m, giữ dấu nhô, pivot, slots và packaging. Oracle sorted sau chuỗi đã qualification là 40/75/110 cm. Xuất copy mới rồi reimport đúng route.

Same ref xác nhận identity, không chứng minh mọi data còn đúng. Report R01 không usable cho R02; cần capture mới, warnings, hình vùng nguồn/material và instance.

Phục hồi bằng source R01 rồi đúng reimport route, đọc lại40/75/100 và cổng hình/material. Undo đứng riêng không chứng minh phục hồi đủ. Không xóa asset rồi import lại cùng tên để giả giữ reference. Mỗi thử đổi một yếu tố, không đồng thời nâng engine/exporter/options.

## 11. Ma trận nghiệm thu độc lập

Mỗi ca bắt đầu từ MIQ-R01 và MEnv đã ghi, world/project thử không có import song song, trừ ca nêu rõ chuỗi. Các thay đổi phá baseline phải phục hồi trước ca tiếp theo. Toàn bộ Observed hiện **NOT RUN**; Expected là hợp đồng để kiểm chứ không phải kết quả đã xảy ra.

| Mã | Điều kiện và thao tác | Tiêu chí cần đối chiếu |
|---|---|---|
| A01 | Audit nguồn một object và hai vùng | Miền kích thước, origin, selection và không có dữ liệu ngoài hợp đồng |
| A02 | G01 GLB P_GEOM | Route/options/preview đúng; actual inventory giải thích được; mesh đạt oracle |
| A03 | G02 glTF Separate P_GEOM | Cùng policy, dependencies đúng gói; không dùng file cùng tên từ lượt khác |
| A04 | So G01/G02 | Kích thước và hình dấu tương đương có chứng cứ, không đòi generated names giống nhau |
| A05 | S01 P_SHADE | Material policy khác có chủ ý; default asset và face region đúng, không che bằng override |
| A06 | T01 PNG | Tuyến texture thật, source256² và color properties đọc lại phù hợp policy |
| A07 | Đổi filter UI trước audit | OptionRows phân biệt hidden bởi filter với không phơi/không áp dụng |
| A08 | Đổi option sau Preview | Preview trước bị đánh hết hiệu lực; phải có bản mới trước request |
| A09 | G03/G04 independent fresh import | Source/policy khớp, folder khác, output đối chiếu được không dựa reimport cũ |
| A10 | Collector mesh slot trống | Rejected, Rows rỗng, last usable false, không chép expected làm actual |
| A11 | Collector slot G02 trỏ G01 | Reference guard từ chối trước commit, không báo ba hàng độc lập |
| A12 | Collector kích thước sai nhưng đọc được | Captured và SizeMatchCount<3, không đổi thành read failure hoặc PROFILE_PASS |
| A13 | Clear rồi Capture lại | AttemptSerial không quay lại0; Clear không xóa asset/import evidence |
| A14 | Close rồi Capture | Rejected vì closed, không mở lại phiên bằng action mới |
| A15 | Fresh source mở rộng hai mesh | Audit Combine policy thực; preview/actual count theo nguồn mới, không lấy ca một mesh chứng minh |
| A16 | Reimport nguồn R02 riêng | Identity/reference và dữ liệu mới được kiểm riêng, bounds theo oracle40/75/110 |
| A17 | Phục hồi R01 sau A16 | Source/options/readback trở lại R01 trước dùng lại baseline |
| A18 | Chuyển profile sang MEnv khác | Qualification cũ không tự được kế thừa; route/options thử lại có hồ sơ riêng |

A15 dùng nguồn tự tạo copy: thêm một box thứ hai tên riêng, đặt cách vật đầu một khoảng biết trước, không hierarchy/animation mới. Đây là kiểm giới hạn policy nhiều mesh, không test parser. Trước import chốt số mesh dự kiến theo lựa chọn đang audit, rồi kiểm Preview; không ép một tổng chung cho cả Combine=true/false.

Đối với A12, có thể gán một asset calibration khác được tạo bình thường trong ca riêng để kiểm logic collector. Ghi LogicOnly nếu chỉ dùng dữ liệu dựng/asset kiểm thay thế. Nó không chứng minh Interchange đã tạo ra asset sai. Không tạo malformed input để làm ca âm.

Hồ sơ mỗi ca gồm CaseId, MEnv, source/profile/run revision, entry point/stack, OptionRows, PreviewEvidenceId, ActualInventory, cảnh báo, bounds report nếu có và ảnh audit. Mọi reference tới ảnh/log phải do người dựng thực tạo; đường dẫn ví dụ không phải bằng chứng có sẵn.

PASS chỉ thuộc từng tiêu chí có đủ dữ kiện. FAIL là quan sát trái hợp đồng. INCONCLUSIVE là dữ liệu chưa phân biệt được các giải thích. NOT RUN là chưa thực hiện. Một ca được skip có lý do vẫn không được tính như PASS.

Bàn giao có thể ghi “đã hoàn tất đặc tả và kế hoạch qualification”; khi chưa chạy không được ghi “pipeline đã ổn định”. Chỉ một dòng profile Qualified sau này cũng phải chỉ rõ phạm vi môi trường, nguồn và các mục đã kiểm, cùng những miền không được bao phủ.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân khả dĩ và hệ quả | Cách khoanh vùng/sửa đúng lớp |
|---|---|---|
| Đổi format nhưng giữ nguyên mọi checkbox theo trí nhớ | Coi framework chung là feature set giống nhau; policy bị thiếu field bắt buộc nên kết quả không còn được kiểm theo cùng hợp đồng | Audit route và nhóm option từ đầu; dùng State/Why thay bảng false chung |
| Chỉ có tên preset, không có ordered paths | Asset preset hoặc route có thể đã đổi; tên không xác định cấu hình nên đồng đội không tái lập được cùng phép thử | Ghi stack thứ tự, pipeline path/revision và effective values của run |
| Import xong nhưng thiếu phần nội dung | Nguồn/dependency hoặc policy có thể đã loại phần đó; hiểu completed thành đủ dùng khiến nội dung thiếu lọt qua nghiệm thu | So source inventory→preview→actual; giữ warning và mở đúng tầng sai |
| GLB đúng, glTF Separate khác | Hai gói có thể không cùng revision hoặc tài nguyên rời không đúng bộ; đổ lỗi cho format lúc này sẽ dẫn đến sửa nhầm pipeline | Kiểm export evidence/package inventory trước kết luận translator khác |
| Không thấy field nên ghi false | Filter/UI/pipeline chưa được phân loại; ghi false tạo bằng chứng giả và có thể cho qua một field bắt buộc chưa kiểm | Ghi UNCONFIRMED, mở bộ lọc đúng rồi xác nhận State; không đoán |
| Kích thước đạt nhưng hướng sai | Sort cạnh cố ý bỏ thông tin trục; chỉ dựa oracle bounds sẽ chấp nhận asset xoay sai dù độ lớn ba cạnh đúng | Kiểm dấu nhô, origin và axis mapping riêng, không xoay Actor để ký nguồn |
| Material nhìn đúng sau override | Sửa presentation của instance che default asset/region nguồn sai; asset dùng ở Level khác sẽ không có lớp che ấy | Gỡ override trong ca audit riêng; so source, asset và instance từng lớp |
| Đổi options sau Preview nhưng import luôn | Kế hoạch cũ không thuộc cấu hình mới; comparison sai mốc khiến asset hợp lệ bị báo thừa hoặc asset thiếu bị bỏ sót | Tạo PreviewEvidenceId mới và nối với configuration cuối |
| Retry đè run cũ | History nguồn/đích bị trộn; không biết asset nào được thử nên lượt sau không còn là phép lặp độc lập | RunId/folder mới, giữ attempt lỗi; reimport phải có protocol riêng |
| Collector báo thành công nên ký profile | Capture hoàn chỉnh bị nhầm qualification; bỏ các cổng route/hình/material khiến một report đọc được xác nhận quá phạm vi | Chỉ ghi Captured và match count; qualification do bảng bằng chứng quyết định |
| Reimport đổi kết quả dù project default không đổi | Settings gắn asset hoặc source có thể đã khác; chỉ nhìn default hiện tại sẽ bỏ sót nguyên nhân và dùng lại report cũ cho dữ liệu mới | Đọc reimport route/options và source data được phơi, so manifest trước–sau |
| Đọc tài liệu bản mới rồi hứa bản cũ hỗ trợ | Đánh đồng trang đang mở với engine cài, làm kế hoạch không tái lập | Chốt MEnv và pinned refs; thiếu dữ kiện thì qualification có điều kiện hoặc hoãn |

Mỗi nguyên nhân là hướng điều tra, chưa phải chẩn đoán đã xác nhận. Sửa source hoặc policy phải tăng revision, không giữ MIQ-R01 cho hai hiện trạng.

## 13. Bài thực hành

Mỗi đề bắt đầu từ dữ kiện riêng, không cộng dồn sửa của bài trước. Viết bảng quyết định và bằng chứng cần có trước khi mở đáp án; không cần chạy engine để giải các câu logic này.

### Bài 1 — Hai ảnh chụp không cùng một cấu hình

Run G10 có Preview lúc MaterialImport=false. Sau đó người dựng bật nó, bấm Import và nhận mesh cùng hai material. Họ so với Preview cũ rồi báo engine tạo asset thừa. Hãy phân loại dữ kiện hiện có, điều chưa được phép kết luận và bước thử lại nhỏ nhất.

### Bài 2 — Hộp đúng nhưng hướng chưa biết

Collector của G01/G02/S01 trả ba cạnh đã sort40.02,74.97,100.04 cm cho cả ba row, metadata/ref guards đều đạt. Chưa có ảnh dấu nhô và pivot. Nêu outcome của collector, size match count theo dung sai bài và qualification nào vẫn phải chờ.

### Bài 3 — Từ một mesh sang hai mesh

Nguồn copy có hai mesh độc lập, cùng format và exporter bản nền. Nhóm chỉ có bằng chứng Combine option=false của ca một mesh. Viết kế hoạch một biến để xác định policy nhiều mesh mà không đoán số asset từ phần mở rộng; chỉ rõ cần chốt gì trước Import.

### Bài 4 — Reimport và báo cáo cũ

Asset riêng R01 đã capture40/75/100. Nguồn R02 tăng thân lên 1.10 m, reimport hoàn tất theo thông báo. Mesh reference vẫn cùng object, report cũ vẫn usable trong sổ ghi tay. Có được báo đã bảo toàn cả identity lẫn dữ liệu đúng không? Đề xuất hồ sơ trước–sau và điều kiện phục hồi.

### Bài 5 — Chuyển môi trường

Profile P_GEOM_R01 được kiểm ở MEnv_A với GLB/glTF một mesh. Sang MEnv_B, PNG đi qua dialog khác và một option geometry bị khóa. Trưởng nhóm muốn bỏ audit vì stack tên không đổi. Lập bảng ba hàng về phạm vi qualification, tuyến PNG và field geometry bị khóa; mỗi hàng có ba cột: điều đã biết, quyết định hiện tại, bằng chứng để mở lại cổng. Thêm một kết luận chuyển giao nêu việc nào còn được giữ từ A và việc nào phải kiểm ở B. Đầu ra đạt khi không có ô chưa đọc bị biến thành false và không dùng cùng tên stack thay cho ordered paths. Không kết luận MEnv_B hỏng chỉ từ khác UI.

<details>
<summary>Đáp án tự đối chiếu bài thực hành</summary>

**Bài 1.** Actual là mesh và hai material của cấu hình sau, còn Preview thuộc cấu hình trước. Chưa có comparison cùng mốc nên chưa chứng minh asset thừa do engine. Giữ cả evidence với nhãn thời điểm; chạy một fresh run cùng source/đích mới, chốt option cuối, preview lại rồi so actual với bản ấy. Không xóa hai material để khớp kế hoạch cũ.

**Bài 2.** Ba sai số tuyệt đối là 0.02, 0.03, 0.04 cm, đều không vượt 0.10. Nếu mọi guard đọc đã đạt như đề, outcome Captured, bReadCompleted=true, SizeMatchCount= 3. Nhưng profile chưa được qualification orientation/pivot, route/options/material/dependencies hoặc repeat chỉ nhờ ba vector này. Sort đã bỏ thứ tự trục; cần ảnh và audit theo từng cổng.

**Bài 3.** Giữ bản source hai mesh như một revision mới, không thêm animation/material mới. Trước request ghi selected policy, option State/Value, stack và expected planned inventory từ preview. Nhập thư mục mới và so actual theo loại; nếu muốn thử Combine=true thì là một run tiếp theo cùng source chỉ đổi field ấy, phục hồi mọi biến khác. Ca một mesh không phân biệt hai chính sách về gộp, nên bằng chứng cũ chỉ xác nhận đã thấy option, không xác nhận tác dụng đa mesh.

**Bài 4.** Same ref hỗ trợ identity còn giữ; nó không xác nhận bounds/hướng/slots sau reimport. Report R01 phải được gắn revision cũ, không usable cho R02. Capture mới phải đọc40/75/110 theo sort và giữ source/options/warnings, ảnh vùng nguồn/instance. Phục hồi bằng source R01 đúng route rồi kiểm lại oracle cùng cổng hình/material; thông báo hoặc Undo đứng riêng chưa đủ.

**Bài 5.** Một bảng hợp lệ như sau:

| Điều đã biết | Quyết định hiện tại | Bằng chứng để mở lại cổng |
|---|---|---|
| MEnv_A đã kiểm một phạm vi GLB/glTF một mesh; MEnv_B là môi trường khác | Giữ hồ sơ A làm lịch sử và kế hoạch tham chiếu, chưa gắn Qualified cho B | MEnv_B thực, baseline source, entry point, ordered paths/revision và các ca nền/lặp phù hợp |
| PNG ở B mở dialog khác | Ghi RouteMismatch so với protocol dự định; chưa kết luận PNG không nhập được | Xác nhận tuyến thực và policy texture ở B, rồi preview/actual properties của nguồn PNG độc lập theo tuyến đã chốt |
| Một field geometry bị khóa | Ghi VISIBLE_LOCKED khi thấy field và đọc được giá trị; nếu chưa đọc được thì giữ Value=NOT READ và chưa qua cổng bắt buộc | Giá trị, lý do khóa có căn cứ và evidence option/preview/actual của ca geometry; nếu policy không đáp ứng thì đề xuất profile mới, không sửa baseline sau quan sát |

Kết luận chuyển giao: giữ được hợp đồng fixture, oracle và lịch sử A vì chúng vẫn giải thích câu hỏi cần kiểm; không giữ được lời khẳng định B đã được qualification. Tên stack không chứng minh ordered paths hay giá trị hiệu lực, còn dialog khác không tự chứng minh thiếu tính năng. Không tự mở khóa hoặc chỉnh engine asset để ép giống A. Chỉ mở lại từng cổng bằng bằng chứng đúng nguồn, đúng run và đúng môi trường, vì sao chép nhãn Qualified sẽ che mất phần chưa biết.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao “Interchange hỗ trợ nhiều định dạng” không tạo một bảng option phổ quát?
2. PlannedInventory và ActualInventory cần tách dù tên asset có thể giống nhau để làm gì?
3. Một field không hiện trong UI có thể được ghi false ngay không?
4. Sort ba cạnh giúp kiểm điều gì và cố ý không kiểm điều gì?
5. Vì sao reimport không thay thế lượt fresh import độc lập trong kiểm lặp lại?
6. Chưa thực hiện import trong engine thì sản phẩm bàn giao được phép khẳng định tới đâu?

<details>
<summary>Đáp án tự kiểm tra có giải thích</summary>

1. Framework là đường tổ chức chung, còn format/nội dung/stack/version quyết định miền dữ liệu và field phơi. Phải kiểm route và trạng thái mỗi field, không suy dữ liệu skeleton từ PNG hay scene support từ mesh.
2. Planned là dự kiến ở cấu hình trước request; Actual là những object thật sau xử lý. Giữ chúng riêng mới phát hiện thiếu/thừa/cấu hình sai mốc. Ghi đè planned bằng actual làm comparison luôn có vẻ khớp.
3. Không. Chưa xác nhận dùng UNCONFIRMED; sau audit mới phân biệt filter, khóa, không áp dụng hay không phơi. False là một giá trị cụ thể cần evidence.
4. Nó đối chiếu độ lớn ba cạnh và scale với oracle trong fixture, không phụ thuộc thứ tự trục. Vì thế nó bỏ orientation/sign/pivot và không kiểm vùng material, collision hay dependencies.
5. Reimport có asset/import history và có thể dùng dữ liệu gắn với asset. Fresh import vào đích mới giúp quan sát cùng nguồn/chính sách mà không dựa trạng thái cũ. Hai loại đều hữu ích nhưng không cùng câu hỏi.
6. Có thể bàn giao đặc tả, source contract, thuật toán collector, oracle số học, ca kiểm và các tài liệu đã đọc. Tệp/import/compile/render/reimport chưa làm phải NOT RUN; qualification vẫn chưa hoàn tất, chi phí NOT MEASURED.

</details>

## 15. Checklist nghiệm thu / rà soát

- [ ] MEnv ghi engine/exporter/plugin thật; tài liệu không được dùng thay dữ kiện môi trường.
- [ ] GLB và glTF Separate cùng nguồn MIQ-R01, cùng selection và khác duy nhất dạng đóng gói.
- [ ] Package dependencies được kiểm kê nguyên bộ, không ghép tệp cùng tên của lượt khác.
- [ ] Import Content và scene import không bị nhập thành một protocol.
- [ ] Profile có ordered stack paths/revision và từng run có values hiệu lực riêng.
- [ ] Mỗi option bắt buộc có State, Value hoặc NOT READ, lý do và evidence.
- [ ] Preview cùng cấu hình cuối; sửa option làm preview cũ hết hiệu lực.
- [ ] ActualInventory theo lớp/path và warning được giữ, không dọn trước để ép count.
- [ ] Collector có đúng ba slot/ref, bounds local và candidate đủ tập trước commit.
- [ ] Captured khác Qualified; mismatch size được giữ, không dùng read failure để che.
- [ ] Dấu nhô, pivot và face region được audit riêng khỏi vector cạnh đã sort.
- [ ] Reimport, identity và dữ liệu sau reimport có hồ sơ riêng; baseline được phục hồi.
- [ ] Lượt độc lập mới và environment mới không kế thừa qualification không có chứng cứ.
- [ ] Báo cáo bàn giao nối source/MEnv → RunId/profile → preview → actual → collector; không có EvidenceId mượn từ ca khác.
- [ ] Clear/Close chỉ diễn ra sau lưu lịch sử cần giữ; thiếu bằng chứng được ghi unknown kèm bước kiểm tiếp, không sửa expected cho khớp actual.
- [ ] Mọi phần chưa thực hiện giữ NOT RUN; không có benchmark hay bảo đảm cooked import ngầm.

**Kết luận:** Một pipeline nhập tốt không chỉ tạo ra asset. Nó giúp người khác giải thích từ nguồn nào, qua tuyến nào, bằng cấu hình nào và dựa vào bằng chứng nào để dùng kết quả. Sự khác nhau theo định dạng là dữ kiện cần ghi nhận, không phải thứ phải xóa đi để có một preset đẹp.

## 16. Tài liệu tham khảo

- [Interchange overview — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/importing-assets-using-interchange-in-unreal-engine?application_version=5.6): luồng, stack và preview.
- [Import Reference — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/interchange-import-reference-in-unreal-engine?application_version=5.6): miền option theo nguồn/pipeline.
- [Importing glTF — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/importing-gltf-files-into-unreal-engine?application_version=5.6): content khác scene.
- [glTF Support — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/gltf-file-format-support-in-unreal-engine?application_version=5.6): package và giới hạn định dạng.
- [UStaticMeshComponent — API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UStaticMeshComponent?application_version=5.5): GetLocalBounds của collector.
- [Translator SetSettings — API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/InterchangeCore/UInterchangeTranslatorBase/SetSettings?application_version=5.5): settings khi reimport.
- [glTF — Blender 4.5](https://docs.blender.org/manual/en/4.5/addons/import_export/scene_gltf2.html): selection/data/up-axis nếu dùng Blender.

Epic được đối chiếu ở nhánh 5.6/5.5 ghi rõ; Blender 4.5 qua chỉ mục chính thức khi mở trực tiếp không trả nội dung. Không nguồn nào là bằng chứng đã chạy fixture. Bản engine thực khác thì qualification lại, không điền hộ option từ tài liệu bản mới.
