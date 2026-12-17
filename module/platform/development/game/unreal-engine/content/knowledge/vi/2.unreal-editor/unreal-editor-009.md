# Dùng công cụ kiểm tra để tìm Actor, tham chiếu và tài nguyên đang sử dụng

> **Trọng tâm bài học:** truy từ một Actor đã xác nhận đến Component, đường dẫn asset và quan hệ có hướng, rồi chọn bằng chứng đúng cho câu hỏi về tài nguyên. **Nguyên tắc cốt lõi:** mỗi kết luận phải kèm phạm vi và mốc quan sát; một đường tham chiếu, một asset đã tải và một đối tượng được render không phải ba cách nói của cùng một sự việc.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Tìm một Actor trong đúng World, xác nhận Component và tài nguyên nó sử dụng.
- Phân biệt nhãn Actor, đường dẫn asset, package và tài nguyên render.
- Đọc đúng chiều quan hệ: “A dùng B” khác “B đang được A dùng”.
- Điều chỉnh phạm vi tìm kiếm để kiểm tra một kết quả âm tính.
- Viết báo cáo không đánh đồng tham chiếu, tải vào bộ nhớ và xuất hiện trên hình.
- Dùng một kết quả công cụ để đề xuất bước kiểm chứng tiếp theo, không biến nó thành quyền xóa dữ liệu.

## 1. Bối cảnh và giới hạn của cuộc kiểm tra

Một khối trong Viewport có thể là một Actor của màn chơi, sử dụng một mesh dùng chung, mang material riêng ở Component và gián tiếp kéo theo nhiều tài nguyên khác. Bốn điều đó không có cùng danh tính và không được kiểm chứng bằng cùng một cửa sổ.

Bài học này xây dựng một cuộc kiểm tra nhỏ có đầu vào rõ ràng. Mục đích là đi từ câu hỏi “vật này dùng gì?” đến một kết luận có đường dẫn, phạm vi và bằng chứng, thay vì đoán theo thumbnail hoặc xóa thứ không tìm thấy.

Cần biết chọn Actor, đọc Details, tạo material cơ bản và lưu Level. Ví dụ dùng giao diện UE 5.6 trên Windows; menu có thể đổi giữa các phiên bản. Khi không thấy đúng tên công cụ, đối chiếu tài liệu theo bản engine đang dùng, không cài thêm công cụ hoặc thay cấu hình dự án chỉ để làm giống ảnh.

Bài không yêu cầu C++, chạy script trong Unreal hay tối ưu hóa dự án. Các kết quả mẫu dưới đây là suy luận từ cấu hình được nêu, không phải biên bản đã chạy Editor. Số byte GPU, số draw call và thời gian khung hình phải đo trong môi trường thực tế, không có giá trị cố định để chép từ bài.

## 2. Bốn lớp danh tính phải tách riêng

### 2.1. Actor là một bản đặt trong World

Nhãn như `Exhibit_West` giúp người làm tìm đối tượng trong cảnh. Nó không phải tên mesh. Hai Actor khác nhãn có thể cùng dùng một Static Mesh; ngược lại, hai đối tượng nhìn giống nhau có thể dùng hai asset khác nhau.

Outliner phục vụ tìm và chọn Actor trong ngữ cảnh cảnh hiện tại. Nhập một phần tên là bước định vị, chưa phải bằng chứng đầy đủ về danh tính. Chọn dòng, xác nhận ở Viewport và đọc đầu Details trước khi ghi kết quả. Tài liệu [Outliner](https://dev.epicgames.com/documentation/en-us/unreal-engine/outliner-in-unreal-engine?application_version=5.6) mô tả các khả năng tìm và lọc này.

Đừng đổi nhãn, kéo hierarchy hay di chuyển vật để “thử xem đúng chưa” trong lượt thu bằng chứng. Những thao tác đó biến quan sát thành chỉnh sửa và có thể làm mất mốc so sánh.

### 2.2. Asset là nguồn có đường dẫn

Một asset được nhận diện tốt hơn bằng đường dẫn đầy đủ, không chỉ tên ngắn.

Ví dụ:

```text
Tên ngắn:
MI_Accent

Package:
 /Game/ExhibitAudit/Materials/MI_Accent

Object path:
 /Game/ExhibitAudit/Materials/MI_Accent.MI_Accent
```

Khoảng trắng đầu dòng ở ví dụ chỉ để dễ đọc; nó không thuộc đường dẫn. Package và object path không phải hai bản sao của material. Chúng mô tả hai cấp nhận diện của cùng nội dung trong ví dụ một asset chính mỗi package. Một số loại package có cấu trúc phức tạp hơn, vì vậy không tự nối chuỗi để suy mọi loại object path. Xem [Working with Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-assets-in-unreal-engine?application_version=5.6).

Khi cần lưu bằng chứng, dùng Copy Reference hoặc đường dẫn do Editor hiển thị. Nếu kết quả có cả tên loại như `MaterialInstanceConstant'...'`, giữ nguyên bản sao đó trong ghi chú; khi tìm bằng đường dẫn package, tách phần package có chủ đích.

### 2.3. Tham chiếu là một quan hệ có hướng

Quy ước trong bài:

```text
A --> B  nghĩa là A tham chiếu hoặc phụ thuộc vào B.
```

Nếu `MI_Blue --> M_Base`, `M_Base` là dependency của `MI_Blue`; `MI_Blue` là referencer của `M_Base`. Không đảo câu chỉ vì vừa đổi asset nằm ở giữa graph.

Reference Viewer thể hiện bên tham chiếu và bên được tham chiếu của một asset. Mũi tên hướng về đối tượng được dùng; thao tác bắt đầu từ asset được chọn trong Content Browser. Đây là quan hệ asset/package, không phải một danh sách mọi Actor hiện đang vẽ. Xem [Reference Viewer](https://dev.epicgames.com/documentation/en-us/unreal-engine/reference-viewer-in-unreal-engine?application_version=5.6).

### 2.4. Có tên trong dự án không đồng nghĩa đang được render

Hãy dùng những câu cụ thể thay cho từ “đang dùng” đứng một mình:

| Câu chính xác hơn | Bằng chứng cần tìm |
|---|---|
| Asset được Editor biết tới | Có trong kết quả tìm đúng phạm vi |
| Component của Actor đang tham chiếu asset | Đọc đúng trường của đúng instance |
| Một package có đường phụ thuộc tới asset | Graph hoặc danh sách tham chiếu, kèm phạm vi |
| Asset đã được tải trong phiên này | Kiểm tra tải/bộ nhớ phù hợp với phiên |
| Có tài nguyên GPU gắn với asset tại một thời điểm | Snapshot tài nguyên và Owner phù hợp |
| Đối tượng góp vào hình ảnh ở một tình huống chơi cụ thể | Kiểm tra tình huống đó, không suy từ danh sách file |

Asset Registry có thể cung cấp metadata của asset chưa được tải. Vì vậy tìm thấy asset trong Content Browser không chứng minh nó đã trở thành một đối tượng đang chạy hoặc đang xuất hiện trong khung hình. Xem [Asset Registry](https://dev.epicgames.com/documentation/en-us/unreal-engine/asset-registry-in-unreal-engine?application_version=5.6).

## 3. Chọn công cụ theo câu hỏi

Không cần mở mọi cửa sổ cùng lúc. Chọn điểm xuất phát:

| Câu hỏi | Điểm xuất phát | Điều chưa được chứng minh |
|---|---|---|
| Vật nào trong cảnh là cái đang cần xem? | Outliner và Viewport | Asset nguồn hoặc phạm vi ảnh hưởng của nó |
| Một Component đang dùng mesh/material nào? | Details của instance đã xác nhận | Mọi nơi khác trong dự án dùng asset đó |
| Những package nào liên quan đến một asset? | Reference Viewer | Những Actor đang có mặt trong World hiện tại |
| Nhóm nội dung nào cần xem xét về dung lượng? | Size Map hoặc Audit Assets | FPS, VRAM thực tế hoặc độ an toàn khi xóa |
| Những render resource nào đang có cấp phát? | Render Resource Viewer | Chúng đều xuất hiện trên hình, hoặc đều thuộc lượt chơi đang xét |

Nếu báo cáo viết “đã kiểm tra resource”, phải nói rõ resource ở cột nào: asset nguồn, UObject, render buffer hay kết quả đóng gói. Một từ giống nhau không làm các phép đo trở nên tương đương.

Một tuyến làm việc có thể đi như sau:

```mermaid
flowchart TD
    Q["Viết câu hỏi và phạm vi"] --> W["Xác nhận World và thời điểm"]
    W --> A["Tìm Actor rồi xác nhận instance"]
    A --> C["Đọc đúng Component và material slot"]
    C --> P["Chép asset path từ Editor"]
    P --> G["Kiểm tra quan hệ package theo chiều"]
    G --> F["Ghi filter, độ sâu và giới hạn"]
    F --> D{"Cần kết luận về runtime?"}
    D -->|Không| R["Báo cáo quan hệ đã thấy"]
    D -->|Có| S["Lấy bằng chứng phiên chạy hoặc snapshot mới"]
    S --> L["Ghi giới hạn của phép kiểm"]
    L --> R
    R --> N["Đề xuất bước tiếp theo, chưa tự xóa"]
```

## 4. Tìm từ Actor tới đúng asset

### 4.1. Bắt đầu bằng một mốc có thể gọi tên

Ghi trước:

- Tên Level hoặc đường dẫn map.
- Đang ở Editor hay một World chạy thử.
- Nhãn Actor cần tìm.
- Câu hỏi cụ thể: mesh nguồn, material hiệu lực hay nơi khác tham chiếu cùng asset?

Trong Outliner, ghi chuỗi search và những filter đang bật. Nếu không thấy Actor, bỏ các giới hạn hiển thị có liên quan rồi tìm lại; đừng vội tạo thêm một bản thay thế. Khi có nhiều World hoặc nội dung được tải theo vùng, phải xác định đúng ngữ cảnh trước khi diễn giải danh sách.

Ví dụ báo cáo tốt:

> Trong Level L_ExhibitAudit ở chế độ chỉnh sửa, chọn Exhibit_East. Mục tiêu là xác định material của slot 0 trên StaticMeshComponent, không phải material mặc định của mesh nguồn.

Ví dụ chưa đủ:

> Tìm thấy khối màu cam.

### 4.2. Đọc Details theo ngữ cảnh

Chỉ chọn một Actor để tránh làm mờ sự khác biệt giữa nhiều instance. Xem tiêu đề và Component đang được chọn, rồi đọc:

1. Static Mesh.
2. Material slot có liên quan.
3. Giá trị riêng của instance, nếu có.
4. Trạng thái search của Details.

Details hiển thị dữ liệu theo selection và có bộ lọc thuộc tính; xóa search nếu trường cần tìm bị che. Tài liệu [Level Editor Details Panel](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-editor-details-panel-in-unreal-engine?application_version=5.6) giải thích vai trò này.

Từ đúng ô tham chiếu, dùng thao tác Browse tới asset trong Content Browser. Không kéo một asset đang chọn ngược vào ô: đó là thao tác gán, không phải tra cứu.

Lúc này có hai con đường khác nhau:

- Từ ô Static Mesh đi tới nguồn hình học.
- Từ ô material trên Component đi tới material mà bản đặt đang dùng.

Đi theo đường thứ nhất rồi chỉ xem material mặc định trên mesh có thể bỏ sót override của instance. Đó chính là khác biệt mà ca thực hành ở phần sau cố ý tạo ra.

### 4.3. Chốt danh tính bằng đường dẫn

Bảng ghi tối thiểu:

| Actor | Component/trường | Tên ngắn | Đường dẫn do Editor cung cấp |
|---|---|---|---|
| Exhibit_East | StaticMeshComponent / Static Mesh | SM_DisplayBlock | Chép sau khi Browse |
| Exhibit_East | StaticMeshComponent / Materials / slot 0 | MI_Accent | Chép sau khi Browse |

Chưa điền đường dẫn thì chưa kết thúc việc xác minh. Thumbnail cùng màu hoặc tên `MI_Accent` không đủ khi thư mục khác có asset trùng tên ngắn.

## 5. Điều tra tham chiếu mà không đọc graph quá mức

### 5.1. Đổi gốc có chủ đích

Từ asset đã xác nhận, mở Reference Viewer. Viết ra câu hỏi trước khi mở rộng:

- Chọn mesh để hỏi nguồn này còn phụ thuộc vào gì.
- Chọn material để hỏi package nào dẫn tới nó.
- Chọn map để hỏi nội dung map kéo theo.

Nếu cần đọc tiếp một quan hệ, đặt asset đó làm gốc mới và ghi lại đường dẫn gốc mới. Khi chụp ảnh, để người khác biết ảnh đang trả lời câu hỏi nào; một graph đẹp nhưng không rõ gốc rất khó kiểm chứng.

Graph thu nhỏ có thể được chép bằng quy ước của bài:

```text
L_ExhibitAudit --> SM_DisplayBlock --> M_Neutral
L_ExhibitAudit --> MI_Accent trong Materials --> M_TintBase
L_ExhibitAudit --> MI_Accent trong Archive   --> M_TintBase
```

Đây là các nhánh cần đối chiếu của fixture, không phải cam kết graph thực chỉ có những node này. Level mặc định, engine content và cấu hình dự án còn có thể mang theo nội dung khác.

### 5.2. Độ sâu là khoảng đi theo quan hệ, không phải độ sâu thư mục

Với chuỗi giả định `A --> B --> C`:

- Kiểm tra dependency trực tiếp của A để thấy B.
- Muốn lần tiếp tới C phải mở rộng quan hệ hoặc chuyển gốc sang B.
- B và C có thể nằm trong cùng một folder; điều đó không thay khoảng cách trong chuỗi.

Ngược lại, A có thể tham chiếu B ở folder rất xa mà B vẫn chỉ là một bước quan hệ. Đừng sửa cấu trúc thư mục để “làm graph sâu hơn”.

Độ sâu, giới hạn số nhánh và các filter cần được ghi cùng ảnh. Nếu kết quả thiếu, thay từng giới hạn rồi quan sát lại, không thay toàn bộ và bỏ mất nguyên nhân. Các tùy chọn này được mô tả trong [Reference Viewer](https://dev.epicgames.com/documentation/en-us/unreal-engine/reference-viewer-in-unreal-engine?application_version=5.6).

### 5.3. Phân biệt hard, soft và phạm vi chưa kiểm tra

Hard reference có thể làm asset được tham chiếu được tải cùng phía tham chiếu. Soft reference giữ một cách chỉ tới asset gián tiếp để việc tải có thể được quyết định sau. Một soft reference không có nghĩa “không cần asset”, cũng không có nghĩa “asset chưa từng tải trong phiên”.

Ngoài quan hệ được lưu, ứng dụng có thể chọn nội dung từ dữ liệu hoặc tính đường dẫn lúc chạy. Nếu chưa đọc cơ chế đó, hãy ghi “chưa kiểm tra tuyến tải động”, không sửa thành “không có tuyến tải động”. Tài liệu [Referencing Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/referencing-assets-in-unreal-engine?application_version=5.6) trình bày sự khác biệt này.

Chỉ cần hiểu ý nghĩa ở bài này; chưa có lý do đổi hàng loạt property từ hard sang soft. Thay cách tham chiếu còn kéo theo thiết kế tải, cook, báo lỗi và vòng đời, vượt ngoài nhiệm vụ tìm đúng tài nguyên.

### 5.4. Kết quả âm phải có phạm vi

Câu hợp lệ:

> Chưa thấy đường tới asset X ở graph hiện tại, với gốc Y và các giới hạn đã ghi.

Câu không được suy ngay:

> X không còn được dùng ở toàn bộ dự án.

Trước khi dùng kết quả âm để quyết định, kiểm tra tối thiểu gốc có đúng không, search/filter có che mất gì không, phần graph có bị giới hạn không, dữ liệu mới nhất đã được lưu chưa và còn tuyến tải nào chưa xét.

Bài này không thực hiện dọn asset. Không dùng Force Delete để “xem có lỗi không”, không xóa `.uasset` trong File Explorer và không coi hộp thoại xóa là công cụ thí nghiệm trên dự án thật.

## 6. Đọc dung lượng và snapshot đúng ý nghĩa

### 6.1. Size Map là điểm điều tra, không phải bản án hiệu năng

Có thể mở Size Map từ asset đang xem để thấy một biểu diễn kích thước của nó cùng các dependency; Audit Assets giúp kiểm tra thuộc tính theo bảng. Hãy ghi loại kích thước, nền tảng hoặc nguồn dữ liệu mà công cụ đang sử dụng, thay vì chỉ chép một con số. Đây là các công cụ liên quan được giới thiệu trong [Reference Viewer](https://dev.epicgames.com/documentation/en-us/unreal-engine/reference-viewer-in-unreal-engine?application_version=5.6).

Một ô lớn là lý do để hỏi tiếp, không đủ để kết luận vật đó gây giật hoặc phải xóa. Trong fixture không đặt ngân sách MB tùy ý. Bạn chỉ thực hành truy ngược từ một ô tới đúng asset và mô tả phạm vi của con số.

Ví dụ kết luận cần tránh:

> Mesh được dùng ba lần, vậy dung lượng nguồn tăng gấp ba.

Ba Actor có thể cùng chia sẻ một nguồn mesh. Đồng thời, một nguồn mesh duy nhất cũng không hứa hẹn chỉ một draw call. Số instance, số nguồn duy nhất, dữ liệu riêng của instance và công việc render là những đại lượng khác nhau.

### 6.2. Render Resource Viewer trả lời một câu hỏi hẹp hơn

Render Resource Viewer lấy snapshot các cấp phát tài nguyên GPU trong phiên Editor. Mở từ menu Tools; dùng Refresh để lấy mốc mới. Đọc Resource Name, loại, Size và Owner, kèm trạng thái lọc. Owner có thể thiếu hoặc chứa chỉ số LOD; Browse chỉ có ích khi dòng có đường dẫn asset phù hợp. Xem [Render Resource Viewer](https://dev.epicgames.com/documentation/en-us/unreal-engine/render-resource-viewer-in-unreal-engine?application_version=5.6).

Thực hành đúng ở đây là nối được một dòng tài nguyên về một asset, không phải cộng mọi dòng rồi gọi đó là bộ nhớ của ba Actor trong bài.

Một snapshot có asset không chứng minh asset đang nhìn thấy trên màn hình: phiên làm việc còn có nội dung đã tải, cửa sổ preview hoặc tài nguyên dùng ở ngữ cảnh khác. Ngược lại, không có dòng tìm được chưa chứng minh asset không liên quan; có thể đang đọc sai Owner, sai bộ lọc hoặc một loại resource không được theo dõi như mong đợi.

Đừng hứa tài nguyên chắc chắn được giải phóng ngay khi đóng một asset editor. Muốn so hai mốc, ghi chính xác thao tác giữa hai mốc và chỉ kết luận điều thực sự quan sát được.

### 6.3. Chuẩn hóa nhãn bằng chứng

Dùng bốn nhãn đơn giản:

- `OBSERVED`: đã thực hiện và có bằng chứng khớp.
- `EXPECTED`: kết quả dự kiến từ đầu vào đã nêu.
- `NOT RUN`: chưa thực hiện phép kiểm.
- `INCONCLUSIVE`: đã thử nhưng bằng chứng chưa đủ để kết luận.

Đừng dùng `OBSERVED` cho bảng đáp án của bài. Cũng đừng đổi một phép kiểm không có công cụ hỗ trợ thành PASS để làm báo cáo đẹp.

## 7. Sản phẩm mẫu: truy vết bộ trưng bày ba khối

### 7.1. Bài toán và đầu ra

Một nhóm có ba khối trưng bày. Hai khối xanh, một khối cam. Hai material khác đường dẫn nhưng cố ý cùng tên ngắn `MI_Accent`. Cả ba Actor dùng một mesh nguồn, trong khi material mặc định của mesh lại là màu trung tính.

Nhiệm vụ:

1. Tìm đúng từng Actor và tài nguyên hiệu lực.
2. Giải thích vì sao xem mesh nguồn không trả lời hết câu hỏi material của instance.
3. Tìm các quan hệ asset cần giữ khi thay đổi nội dung sau này.
4. Lập báo cáo phân biệt quan hệ package với dữ liệu quan sát trong phiên.

Đầu ra gồm một bảng instance, một bảng quan hệ và bản kết luận có giới hạn. Không có bước xóa, thay tham chiếu hay tối ưu hóa sau khi thu bằng chứng.

Làm trong dự án luyện tập riêng hoặc bản sao có thể bỏ. Nếu đường dẫn dưới đây đã có nội dung thật, không ghi đè; dùng dự án trống. Không chuyển đổi thiết lập World Partition của một dự án đang làm chỉ để khớp fixture.

### 7.2. Cấu trúc asset của fixture

Dùng các đường dẫn:

```text
/Game/ExhibitAudit/Maps/L_ExhibitAudit
/Game/ExhibitAudit/Maps/L_Backroom
/Game/ExhibitAudit/Meshes/SM_DisplayBlock
/Game/ExhibitAudit/Materials/M_Neutral
/Game/ExhibitAudit/Materials/M_TintBase
/Game/ExhibitAudit/Materials/MI_Accent
/Game/ExhibitAudit/Archive/MI_Accent
```

Hai `MI_Accent` không phải hai nhãn của cùng asset. Một cái nằm ở `Materials`, cái kia ở `Archive`. Cả hai vẫn dùng chung parent `M_TintBase`.

Chọn Level luyện tập thông thường không dùng streaming hay external actor để phần quan hệ map dễ đối chiếu. Nếu môi trường chỉ có World Partition/external actors, ghi rõ sự khác biệt: các package Actor bên ngoài có thể xuất hiện trên tuyến tham chiếu. Không ép câu “map có cạnh trực tiếp” lên graph của một mô hình lưu trữ khác.

### 7.3. Tạo nguồn dùng chung mà không sửa Engine content

1. Tạo các folder của fixture bằng Content Browser.
2. Đặt một Cube tạm từ nhóm Shapes của Place Actors.
3. Chọn nó, đọc ô Static Mesh và Browse tới asset nguồn.
4. Hiển thị nguồn Engine content nếu cần để thấy asset đó.
5. Copy asset qua Content Browser vào `/Game/ExhibitAudit/Meshes`; dùng lựa chọn Copy, không Move nguồn Engine.
6. Đổi tên bản nằm trong folder dự án thành `SM_DisplayBlock`.
7. Kiểm tra lại đường dẫn bắt đầu bằng `/Game/ExhibitAudit/` rồi mới chỉnh bản sao.
8. Dùng bản sao này cho mọi khối của fixture.

Bản sao cần có một material slot dùng cho toàn bộ khối. Nếu nguồn bạn chọn có nhiều slot hoặc không phải khối mong muốn, dừng và ghi lại khác biệt, không tiếp tục với giả định một slot. Vị trí và kích thước không phải trọng tâm bài; không cần đo số tam giác hay tự thay LOD.

Cách này tách phạm vi rõ: nhóm được phép chỉnh nguồn của fixture, còn asset Engine gốc không bị đổi. Không sao chép `.uasset` bằng File Explorer để làm bước 5.

### 7.4. Tạo hai nguồn material và hai biến thể cùng tên

Tạo `M_Neutral` trong folder Materials. Cho một giá trị RGB xám như `(0.5, 0.5, 0.5)` vào Base Color, Apply rồi Save. Đây là vật liệu mặc định riêng cho mesh thử nghiệm.

Tạo `M_TintBase`:

```text
Vector Parameter "Tint", mặc định (1, 1, 1)
                 RGB --> Base Color
```

Từ parent này tạo hai Material Instance. Đặt đường dẫn và override:

| Material Instance | Parent | Tint cần bật override |
|---|---|---|
| /Game/ExhibitAudit/Materials/MI_Accent | M_TintBase | (0.05, 0.30, 0.80) |
| /Game/ExhibitAudit/Archive/MI_Accent | M_TintBase | (0.90, 0.25, 0.03) |

Mỗi instance được tạo từ parent rồi đưa về đúng folder và đặt đúng tên trong Editor. Không Copy Reference của một cái rồi dán vào cả hai ô vì tên ngắn giống nhau.

Material Instance kế thừa parent; tham số muốn chỉnh phải được parent mở dưới dạng parameter và được bật override ở instance. Quy trình tạo và chỉnh được mô tả trong [Creating and Using Material Instances](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-and-using-material-instances-in-unreal-engine?application_version=5.6).

Mở `SM_DisplayBlock` của fixture, gán `M_Neutral` làm material mặc định của slot 0 rồi Save. Kiểm tra lại rằng asset đang sửa là bản `/Game/`, không phải nguồn `/Engine/`.

### 7.5. Đặt ba Actor và lưu trạng thái đích

Lưu Level đầu thành `/Game/ExhibitAudit/Maps/L_ExhibitAudit`. Có thể giữ sàn và ánh sáng của Level luyện tập; chúng không thuộc số lượng ba khối kiểm tra.

Tạo ba Actor mesh riêng, không attach vào nhau. Dùng cùng `SM_DisplayBlock`, Scale `(1, 1, 1)`, Rotation `(0, 0, 0)`; đặt theo bảng:

| Nhãn Actor | Location | Override slot 0 trên Component |
|---|---|---|
| Exhibit_West | (-240, 0, 50) | Materials/MI_Accent |
| Exhibit_East | (240, 0, 50) | Archive/MI_Accent |
| Exhibit_Center | (0, 300, 50) | Materials/MI_Accent |

Các tọa độ chỉ để tìm và phân biệt đối tượng. Nếu khối nguồn có kích thước khác, không diễn giải Z = 50 là bằng chứng tiếp xúc sàn; việc nhận diện tài nguyên không cần khẳng định đó.

Kiểm tra đường dẫn ở từng ô tham chiếu. Sau khi ba Actor đúng, lưu map và những asset vừa tạo. Ghi mốc “Fixture saved”, chưa chạy PIE.

### 7.6. Thêm một referencer ngoài Level đang mở

Tạo và lưu Level thứ hai `L_Backroom` trong cùng folder Maps. Đặt một Actor `Backroom_Reserve` sử dụng `SM_DisplayBlock`, override slot 0 bằng `Materials/MI_Accent`. Lưu rồi mở lại `L_ExhibitAudit`; không stream hai map cùng nhau.

Mục đích của map thứ hai là tạo tình huống:

- Trong World đang kiểm tra có ba khối của fixture.
- Trong nội dung đã lưu có thêm một nơi tham chiếu cùng mesh.
- Danh sách referencer không thể được đọc thành số Actor của World hiện tại.

Không cộng Actor ở map khác vào số ba của lượt kiểm tra chỉ vì tên map xuất hiện trong graph.

### 7.7. Lượt A: thu bảng instance

Bắt đầu từ `L_ExhibitAudit` ở chế độ chỉnh sửa. Lần lượt chọn `Exhibit_West`, `Exhibit_East`, `Exhibit_Center` bằng Outliner; với mỗi Actor, Browse từ ô mesh rồi từ ô material slot 0 để chép đường dẫn.

Bảng đáp án cấu hình của fixture:

| Actor | Mesh nguồn | Material hiệu lực tại slot 0 |
|---|---|---|
| Exhibit_West | /Game/ExhibitAudit/Meshes/SM_DisplayBlock | /Game/ExhibitAudit/Materials/MI_Accent |
| Exhibit_East | /Game/ExhibitAudit/Meshes/SM_DisplayBlock | /Game/ExhibitAudit/Archive/MI_Accent |
| Exhibit_Center | /Game/ExhibitAudit/Meshes/SM_DisplayBlock | /Game/ExhibitAudit/Materials/MI_Accent |

Đây là bảng trạng thái đích, không thay cho thao tác tự kiểm tra. Nếu kết quả thực tế khác, ghi sai khác trước khi sửa; không sửa thẳng rồi báo rằng lượt thu đầu đã đúng.

Từ bảng, suy ra trong ba Actor được kiểm tra:

- Số instance mesh là 3.
- Số asset mesh nguồn khác nhau là 1.
- Số Material Instance hiệu lực khác nhau ở slot 0 là 2.
- Số lần slot 0 dùng `M_Neutral` là 0.

Phép đếm cuối chỉ áp dụng cho ba Component đã xét. Nó không chứng minh toàn bộ dự án không dùng `M_Neutral`.

### 7.8. Lượt B: kiểm tra ba câu hỏi quan hệ

**Câu 1: mesh nguồn phụ thuộc vào material nào?**

Chọn `SM_DisplayBlock` làm gốc. Kiểm tra material mặc định và đường phụ thuộc tới `M_Neutral`. Hai override `MI_Accent` thuộc các Component đã lưu trong map; không vì chúng hiện trên ba khối mà tự kết luận chúng là mặc định của mesh.

**Câu 2: vì sao map có material ngoài nhánh mesh?**

Chọn `L_ExhibitAudit` làm gốc. Đối chiếu các tuyến dẫn tới mesh và hai Material Instance. Cần kiểm tra đủ phạm vi mới diễn giải phần thiếu; Level còn chứa sàn, ánh sáng hoặc nội dung mặc định, nên không yêu cầu tổng node bằng một con số của bài.

**Câu 3: dùng chung parent có đồng nghĩa dùng chung instance không?**

Chọn từng `MI_Accent` riêng và kiểm tra parent. Hai asset có cùng parent vẫn có đường dẫn và giá trị Tint riêng. Sau đó kiểm tra từ mesh hoặc material xanh để tìm sự liên quan của `L_Backroom` trong nội dung đã lưu.

Mẫu bảng quan hệ cần xác minh:

| Từ | Tới | Cách kiểm tra bổ sung |
|---|---|---|
| SM_DisplayBlock | M_Neutral | Default slot 0 của mesh nguồn |
| Materials/MI_Accent | M_TintBase | Parent và Tint trong instance |
| Archive/MI_Accent | M_TintBase | Parent và Tint trong instance |
| L_ExhibitAudit | Các asset được ba Component dùng | Bảng instance của lượt A |
| L_Backroom | SM_DisplayBlock và material xanh | Mở map riêng nếu cần đối chiếu, rồi trở lại mốc |

Một đường package không luôn giữ tên Actor dễ đọc trên graph. Muốn xác định instance, quay về World và bảng A; không cố đoán `Exhibit_West` từ một node package.

### 7.9. Lượt C: tự tạo một kết quả âm có kiểm soát

Không thay nội dung. Chỉ thay trạng thái tìm:

1. Trong Content Browser chọn folder Archive và tìm `MI_Accent`.
2. Ghi rằng phạm vi này tìm thấy biến thể cam.
3. Chuyển phạm vi sang Materials, giữ nguyên chuỗi và tìm lại.
4. Ghi rằng kết quả bây giờ là biến thể xanh.
5. Trở về phạm vi gốc của fixture để xác nhận cả hai.

Hai lượt đầu không mâu thuẫn; chúng trả lời hai câu hỏi có phạm vi khác nhau. Filter và Collection của từng Content Browser có thể khác, như mô tả trong [Filters and Collections](https://dev.epicgames.com/documentation/en-us/unreal-engine/filters-and-collections-in-unreal-engine?application_version=5.6).

Trong graph, có thể tập giảm phạm vi mở rộng một quan hệ rồi tăng trở lại. Lưu cả hai cấu hình và nêu sự khác biệt. Không xóa asset để tạo “trường hợp bị mất”.

### 7.10. Lượt D: thêm bằng chứng tài nguyên nhưng giữ giới hạn

Nếu bản Editor và nền tảng hỗ trợ, đóng các asset preview không cần thiết, giữ `L_ExhibitAudit` làm mốc rồi mở Render Resource Viewer. Refresh và tìm theo Owner của `SM_DisplayBlock`; ghi nguyên đường dẫn thực được hiển thị.

Biên bản cần có:

```text
World được quan sát: L_ExhibitAudit ở chế độ Editor
Mốc: sau khi mở map và đóng các preview đã ghi
Snapshot: ghi thời điểm lấy thực tế
Search: ghi chuỗi đã dùng
Resource flags/filter: ghi trạng thái thực tế
Owner: chép từ dòng tìm được
Resource type và Size: chép giá trị thực, không điền số mẫu
Kết luận được phép: các dòng đã quan sát thuộc snapshot này
Kết luận chưa có: FPS, draw calls và VRAM của bản game trên thiết bị đích
```

Nếu không có dòng phù hợp, ghi `INCONCLUSIVE` và điều đã thử. Các lượt A–C vẫn có giá trị khi lượt D chưa thực hiện. Không mượn một con số trên máy khác để điền vào bảng.

## 8. Viết kết luận có thể bàn giao

### 8.1. Một kết luận mẫu từ cấu hình bài

Kết luận suy luận đúng:

> Ba Actor của bộ trưng bày cùng dùng SM_DisplayBlock. Material hiệu lực ở slot 0 có hai đường dẫn MI_Accent khác nhau; không thể nhận diện chỉ bằng tên ngắn. M_Neutral vẫn là mặc định của mesh nguồn, nhưng không phải material hiệu lực của slot 0 trên ba Component đã cấu hình. L_Backroom là một ngữ cảnh sử dụng khác, không nằm trong số ba Actor của World đang kiểm tra. Chưa có phép đo runtime hoặc bản đóng gói.

Kết luận quá mức:

> M_Neutral không cần nữa và có thể xóa; chỉ một mesh nên có một draw call; mọi dữ liệu GPU trong cửa sổ đều do ba khối gây ra.

Ba mệnh đề sau không được suy ra từ bảng instance hoặc graph. Sự thận trọng ở đây không phải né kết luận, mà là giữ đúng câu hỏi mà bằng chứng có khả năng trả lời.

### 8.2. Mẫu báo cáo tham chiếu

Có thể dùng cấu trúc sau. Đây là bản kế hoạch đã điền theo fixture; trạng thái `NOT RUN` cố ý giữ nguyên cho tới khi người học tự làm:

```json
{
  "question": "Ba Actor đang tham chieu mesh va material nao?",
  "fixture": "ExhibitAudit",
  "scope": {
    "world": "/Game/ExhibitAudit/Maps/L_ExhibitAudit",
    "mode": "Editor",
    "actors": ["Exhibit_West", "Exhibit_East", "Exhibit_Center"]
  },
  "checks": {
    "instance_paths": "NOT RUN",
    "mesh_default_material": "NOT RUN",
    "saved_package_relationships": "NOT RUN",
    "search_scope_comparison": "NOT RUN",
    "render_resource_snapshot": "NOT RUN"
  },
  "expected_unique_meshes_in_scope": 1,
  "expected_distinct_effective_material_instances_in_scope": 2,
  "destructive_changes_authorized": false
}
```

Khi thực hiện, bổ sung phiên bản engine thật, dấu mốc lưu, ảnh hoặc danh sách đường dẫn cùng trạng thái của từng phép kiểm. Đừng chỉ thay `NOT RUN` bằng `OBSERVED`; phải có kết quả để người khác kiểm lại.

Bộ bàn giao hợp lý gồm:

- Bảng ba instance, có ô Component và đường dẫn riêng.
- Bảng quan hệ có gốc, chiều, phạm vi và ngày lấy.
- Một ảnh hoặc biên bản so sánh hai phạm vi tìm kiếm.
- Biên bản snapshot nếu thực hiện, hoặc lý do chưa có.
- Kết luận hai phần: điều đã biết và điều chưa chứng minh.

### 8.3. Bản bàn giao tham chiếu đầu-cuối

Bảng sau điền sẵn **kết quả kỳ vọng từ cấu hình** để người học có chuẩn đối chiếu. Nó không đổi trạng thái của các phép kiểm trong JSON thành đã chạy. Mỗi hàng chỉ chuyển sang `OBSERVED` sau khi có đường dẫn, ảnh hoặc biên bản của chính lượt làm; ghi sai khác hoặc `INCONCLUSIVE` nếu bằng chứng không đủ.

| Mã | Đầu ra tham chiếu | Bằng chứng cần bàn giao và giới hạn |
|---|---|---|
| EA-01 | Ba dòng `Exhibit_West`, `Exhibit_East`, `Exhibit_Center` khớp bảng 7.7 | Với từng dòng, ghi đúng World, mesh Component, slot 0 và đường dẫn Browse; không gộp bằng ảnh màu |
| EA-02 | Một nguồn mesh, hai đường dẫn Material Instance hiệu lực trong ba slot đã xét | Đếm đường dẫn duy nhất từ bảng instance; không suy ra số draw call, byte GPU hay kết quả của map khác |
| EA-03 | `SM_DisplayBlock` giữ default slot 0 là `M_Neutral`; cả hai `MI_Accent` giữ parent `M_TintBase` | Đối chiếu trường nguồn và bảng quan hệ 7.8, ghi root, chiều cạnh và các giới hạn graph |
| EA-04 | `L_Backroom` có nơi tham chiếu mesh và material xanh riêng | Đối chiếu trong map riêng rồi trở về mốc; không tính `Backroom_Reserve` vào ba Actor của World đang báo cáo |
| EA-05 | Cùng tên tìm `MI_Accent`, phạm vi Archive trả biến thể cam, Materials trả biến thể xanh | Ghi cả folder, Collection, filter và search của hai lượt; kết quả khác nhau là do phạm vi, không phải asset tự đổi |
| EA-06 | Lượt snapshot có biên bản riêng hoặc giữ `NOT RUN`/`INCONCLUSIVE` | Chép thời điểm Refresh, filter, Owner và số thực nếu có; không điền số dự kiến cho một cấp phát chưa đo |
| EA-07 | Kết luận nhận diện tài nguyên, không yêu cầu sửa hoặc xóa | Giữ nguyên Transform/tham chiếu của fixture và nêu phần chưa kiểm tra: tải động, runtime, nền tảng đích |

**Quyết định bàn giao:** chấp nhận phần nhận diện instance khi EA-01–EA-05 có bằng chứng khớp; nếu một hàng chưa được xác minh, giữ riêng hàng đó chưa đạt thay vì ký hoàn tất toàn bộ. EA-06 chưa chạy không làm các quan sát A–C vô hiệu, nhưng chặn mọi kết luận về cấp phát GPU. EA-07 luôn giới hạn quyền của báo cáo: kiểm tra được quan hệ chưa phải phê duyệt cleanup.

### 8.4. Tiêu chí hoàn thành của bài thực hành

Bài đạt khi người khác có thể dùng báo cáo để tìm lại đúng asset, không cần hỏi “cái màu cam là cái nào”.

Cụ thể:

1. Đúng ba Actor của `L_ExhibitAudit` được ghi riêng.
2. Mesh nguồn của cả ba có cùng đường dẫn.
3. Hai material cùng tên ngắn được tách bằng đường dẫn.
4. Mặc định của mesh và override hiệu lực của instance được ghi thành hai việc khác nhau.
5. `L_Backroom` được xem là nơi sử dụng khác, không phải Actor thứ tư trong World hiện tại.
6. Mọi kết quả không thấy đều kèm phạm vi tìm.
7. Không có số FPS, draw call hoặc byte GPU được bịa.
8. Thu bằng chứng không làm thay đổi asset hoặc Transform của fixture.
9. Phần chưa kiểm tra được giữ là chưa kiểm tra.
10. Không có thao tác xóa hoặc thay tham chiếu từ kết luận của bài.

### 8.5. Vì sao dựng bài theo cách này?

1. **Dùng chung mesh nhưng override material riêng** tạo một đối chứng: nguồn hình học giống nhau, phần trình bày của instance khác nhau. Người học phải đọc đúng phạm vi thay vì chỉ mở một cửa sổ quen thuộc.

2. **Cố ý trùng tên ngắn** buộc quy trình dựa vào đường dẫn. Nếu tất cả tên đều khác hẳn nhau, một quy trình tìm bằng màu vẫn có thể vô tình cho đáp án đúng.

3. **Có map thứ hai nhưng không stream nó vào lượt kiểm tra** làm lộ sự khác nhau giữa phạm vi World và phạm vi nội dung đã lưu. Nó ngăn việc chuyển số package thành số Actor.

4. **Không đặt sẵn con số bộ nhớ** giữ bài kiểm tra công cụ, không biến số mẫu thành bằng chứng. Thiết bị, RHI, trạng thái Editor và tài nguyên đã tải có thể làm kết quả khác nhau.

**Nhánh ngoại lệ:** nếu môi trường không đáp ứng giả định một slot, Level thông thường hoặc công cụ snapshot, ghi khác biệt và thu hẹp kết luận, không sửa dự án thật để ép nó khớp bài. Với mesh nhiều slot, bảng ba dòng của bài chưa đủ: phải thêm hàng cho từng slot liên quan trước khi đếm material hiệu lực. Với external actor, giữ các package trung gian trong tuyến đã thấy thay vì buộc chúng thành cạnh trực tiếp map–asset. Chưa có snapshot thì giữ EA-06 là `NOT RUN`, không thay bằng số từ Size Map.

## 9. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần kiểm tra | Hệ quả | Cách sửa cụ thể |
|---|---|---|---|
| Hai material “giống hệt tên” | Chỉ ghi short name | Báo cáo trỏ nhầm biến thể | Browse từ đúng trường và chép đường dẫn của cả hai |
| Mở mesh thấy xám nhưng Actor màu xanh | Component có override | Sửa nguồn sai phạm vi | So default slot của mesh với slot của từng instance |
| Details không đổi khi chọn vật khác | Bảng bị khóa hoặc đang đọc nhầm cửa sổ | Ghi dữ liệu của Actor cũ | Đọc tiêu đề, chọn riêng một Actor và xác nhận lại selection |
| Không thấy trường material | Search Details đang che hoặc chọn sai Component | Tưởng Actor không có material | Xóa search và đọc đúng mesh Component |
| Không thấy asset trong Content Browser | Folder, Collection hoặc filter không đúng | Tạo bản sao thừa hoặc kết luận mất nội dung | Ghi giới hạn, nới từng phần rồi xác nhận bằng đường dẫn |
| Graph chỉ cho thấy một đoạn | Phạm vi mở rộng bị giới hạn | Bỏ sót quan hệ gián tiếp | Ghi cấu hình và lần tiếp từng quan hệ bằng gốc đã xác nhận |
| Nhầm referencer với dependency | Đọc vị trí node mà không đọc chiều | Đề xuất thay asset ở phía không liên quan | Viết lại mỗi cạnh bằng câu “A dùng B” rồi đối chiếu |
| Đếm node map thành số Actor | Trộn phạm vi package với World | Số lượng sử dụng bị thổi phồng | Tách bảng package khỏi bảng instance của Level đang xét |
| Snapshot không đổi sau thao tác | Chưa lấy mốc mới | So hai lần cùng dữ liệu cũ | Refresh, ghi mốc và chỉ so kết quả mới thực sự nhận được |
| Resource không có Owner mong muốn | Bộ lọc, loại resource hoặc khả năng theo dõi không phù hợp | Gán nhầm cấp phát cho một asset | Giữ kết quả là chưa xác định, ghi điều đã thử |
| Mở preview xong bộ nhớ tăng | Lượt quan sát tự làm đổi trạng thái phiên | Cho rằng gameplay mới gây tăng | Ghi thứ tự mở preview và tách phiên quan sát khỏi lượt đo |
| Graph không thấy đường nên định xóa | Coi thiếu bằng chứng là bằng chứng không tồn tại | Có thể phá nội dung chưa đi qua tuyến kiểm tra | Dừng xóa, kiểm tra phạm vi còn thiếu và quy trình thay đổi riêng |

Một mẹo chung: trước mỗi lượt, viết “tôi chỉ quan sát” hoặc “tôi đang chỉnh fixture”. Khi cần sửa một sai cấu hình, kết thúc lượt quan sát, ghi sai khác, sửa có chủ đích rồi lấy mốc mới. Không gộp dữ liệu trước và sau thành một ảnh kết luận.

## 10. Bài thực hành

Mỗi bài độc lập; dữ kiện trong đề đủ để giải mà không cần giữ nguyên dự án của phần thực hành.

### Bài 1. Đọc chiều và quan hệ gián tiếp

Cho các cạnh đã xác minh:

```text
Map_A --> BP_Display
BP_Display --> SM_Stand
BP_Display --> MI_Teal
MI_Teal --> M_Color
Map_B --> SM_Stand
```

Không có cạnh nào khác trong mô hình của đề.

1. Liệt kê dependency trực tiếp của `BP_Display`.
2. Liệt kê referencer trực tiếp của `SM_Stand`.
3. Viết một đường gián tiếp từ `Map_A` đến `M_Color`, nêu số cạnh.
4. Có thể kết luận `Map_B` dùng `MI_Teal` không? Giải thích bằng dữ kiện, không bằng vẻ ngoài giả định.

Đầu ra là bảng bốn câu trả lời kèm một câu giải thích cho mỗi câu.

### Bài 2. Tên trùng và trường đang đọc

Một Actor `Display_Orange` có:

```text
Static Mesh:
 /Game/Booth/Meshes/SM_Panel

Material slot 0 tren Component:
 /Game/Booth/SeasonB/MI_Panel

Default material slot 0 cua SM_Panel:
 /Game/Booth/Shared/M_Neutral
```

Trong dự án còn có `/Game/Booth/SeasonA/MI_Panel`. Người kiểm tra chỉ gửi ảnh thumbnail có chữ `MI_Panel`.

Hãy viết quy trình tối đa sáu bước để xác định material hiệu lực ở slot 0 của Actor và tạo bằng chứng người khác tìm lại được. Chỉ ra hai kết luận không được rút ra từ ảnh hiện tại.

### Bài 3. Không tìm thấy trong một phạm vi

Asset `/Game/Orchard/UI/MI_Indicator` tồn tại. Một Content Browser đang chọn folder `/Game/Orchard/Meshes`, bật filter Static Mesh và nhập `MI_Indicator`. Người làm báo “asset bị xóa”.

Đưa ra:

1. Nhận xét đúng về kết quả rỗng hiện tại.
2. Ba bước kiểm tra từng giới hạn.
3. Một kết quả đầu ra đủ để sửa nhận xét ban đầu.
4. Lý do không nên tạo material mới cùng tên ở Meshes để làm kết quả xuất hiện.

Không cần thêm asset hay thay đổi cấu trúc folder.

### Bài 4. Snapshot có tài nguyên, nhưng chưa có kết luận runtime

Một người mở preview của `SM_Statue`, đóng preview, mở map `L_Empty`, rồi chụp Render Resource Viewer. Trong snapshot có một dòng Owner gắn với `SM_Statue`. Họ kết luận “map rỗng vẫn đang vẽ tượng trong mỗi frame”.

Viết lại kết luận ở mức bằng chứng cho phép. Đề xuất một kế hoạch quan sát lại có mốc rõ và ít nhất hai giới hạn còn phải ghi, không yêu cầu xóa cache, ép giải phóng bộ nhớ hoặc sửa engine.

### Bài 5. Mặc định, override và yêu cầu dọn nội dung

Trong Level `L_Showcase`, hai Actor cùng dùng `SM_Box`. Default slot 0 của mesh là `M_Grey`; cả hai Component đều override slot 0 bằng `MI_Blue`. Một map khác chưa kiểm tra cũng tham chiếu `SM_Box`.

Có đề xuất:

> Không thấy màu xám trong L_Showcase nên xóa M_Grey, rồi báo asset cleanup hoàn tất.

Hãy đưa ra:

- Kết luận đúng riêng cho hai Component đã xét.
- Quan hệ vẫn tồn tại cần chú ý.
- Hai phần phạm vi chưa kiểm tra.
- Phản hồi ngắn để ngăn thay đổi quá sớm mà vẫn đề xuất được bước tiếp theo.

## 11. Đáp án gợi ý cho bài tập

<details>
<summary>Đối chiếu 5 bài sau khi tự trả lời</summary>

**Bài 1**

1. `SM_Stand` và `MI_Teal` là hai dependency trực tiếp của `BP_Display`, vì có cạnh đi từ Blueprint tới chúng.
2. `BP_Display` và `Map_B` là referencer trực tiếp của `SM_Stand`, vì chúng là đầu nguồn của các cạnh đi vào mesh.
3. `Map_A --> BP_Display --> MI_Teal --> M_Color` có ba cạnh. Đếm cạnh quan hệ, không đếm cấp folder.
4. Không. `Map_B --> SM_Stand` không kéo theo `Map_B --> MI_Teal` trong mô hình này. Hai nhánh cùng gắn với một Blueprint không tự trở thành dependency của nhau.

**Bài 2**

Một lời giải sáu bước:

1. Xác nhận World và chọn riêng `Display_Orange` trong Outliner.
2. Đọc đầu Details để chắc chắn vẫn là Actor đó.
3. Chọn đúng mesh Component, bỏ search Details nếu nó che trường.
4. Đọc slot 0 của Component, không thay bằng default slot của asset nguồn.
5. Browse từ ô đó, chép đường dẫn `/Game/Booth/SeasonB/MI_Panel` hoặc nguyên Copy Reference.
6. Lưu bằng chứng gồm nhãn Actor, Component, slot và đường dẫn, kèm ảnh nếu có.

Thumbnail chưa chứng minh đó là SeasonA hay SeasonB. Nó cũng chưa chứng minh `M_Neutral` là material hiệu lực trên Actor. Cả hai thiếu sót đều do danh tính hoặc phạm vi chưa được xác nhận, không phải do màu chưa đủ rõ.

**Bài 3**

Kết quả rỗng chỉ nói rằng không có mục phù hợp với phạm vi và điều kiện hiện tại. Kiểm tra lần lượt folder được chọn, filter loại, chuỗi tìm kiếm; ghi lại trước khi bỏ hoặc đổi từng giới hạn. Chuyển tới UI và tìm theo tên/đường dẫn, với loại Material Instance được phép hiện, sẽ kiểm tra đúng đối tượng.

Đầu ra cần chứa đúng package path `/Game/Orchard/UI/MI_Indicator` và ghi nguyên nhân khiến lượt trước không thấy. Tạo bản cùng tên ở Meshes chỉ che lỗi tìm kiếm, sinh hai nguồn và làm báo cáo không còn nói về asset ban đầu.

**Bài 4**

Kết luận đúng: snapshot của phiên Editor sau chuỗi thao tác đã ghi có một resource mang Owner liên quan tới `SM_Statue`. Chưa chứng minh tượng được vẽ trong `L_Empty`, càng chưa chứng minh xuất hiện trong mọi frame.

Có thể lưu công việc, xác định một mốc phiên quan sát rõ, mở đúng map, tránh mở preview không cần thiết, lấy snapshot và ghi cấu hình lọc. Nếu cần so với mốc có preview, thực hiện lượt mở preview riêng rồi lấy snapshot mới và ghi trình tự. Không giả định đóng preview phải làm mọi tài nguyên biến mất ngay.

Giới hạn cần ghi gồm phạm vi toàn phiên Editor so với World đang xem, thời điểm snapshot, tài nguyên còn được giữ trong phiên và khác biệt với bản game trên nền tảng đích. Kế hoạch này giảm yếu tố gây nhiễu nhưng tự nó không đo đóng góp của mesh vào khung hình.

**Bài 5**

Hai Component đã xét không dùng `M_Grey` làm material hiệu lực của slot 0. Nhưng mesh vẫn lưu material đó làm default, và map khác chưa được kiểm tra có thể sử dụng default thay vì override.

Phạm vi chưa biết ít nhất gồm các instance ở map khác và mọi tuyến nội dung khác chưa được xét trong dự án. Graph/thiết lập của `SM_Box` và các nơi dùng nó là những điểm điều tra tiếp, không phải lý do Force Delete.

Phản hồi có thể là: “Chỉ xác nhận hai slot trong L_Showcase dùng MI_Blue. M_Grey còn là default của SM_Box, nên chưa đủ căn cứ xóa. Trước tiên kiểm tra các nơi dùng mesh và yêu cầu thay default trong một thay đổi riêng có điểm phục hồi, rồi kiểm chứng lại.” Không gọi việc này là đã cleanup.

</details>

## 12. Câu hỏi tự kiểm tra

1. Vì sao nhãn Actor không đủ để định danh asset?
2. Khi cần material hiệu lực của một instance, phải bắt đầu từ slot của Component hay từ default của mesh?
3. Trong câu `A --> B`, ai là referencer của ai?
4. Vì sao tìm thấy asset trong Content Browser chưa chứng minh asset đã được render?
5. Nếu một kết quả tìm kiếm rỗng, thông tin phạm vi nào phải đi kèm?
6. Vì sao ba Actor dùng một mesh không cho phép suy ngay số draw call hoặc số bản cấp phát GPU?

<details>
<summary>Đáp án tự kiểm tra 1–6</summary>

1. Nhãn gọi một bản đặt trong World; asset nguồn có danh tính và đường dẫn riêng. Nhiều Actor có thể dùng một asset, còn asset khác folder có thể trùng tên ngắn.
2. Bắt đầu từ Component của instance đã xác nhận. Default của mesh là nguồn mặc định, có thể bị override ở bản đặt; so cả hai khi cần giải thích sự khác biệt.
3. A tham chiếu B: A là referencer của B, B là dependency của A. Đổi asset làm gốc không làm đảo chiều quan hệ gốc.
4. Content Browser có thể dùng metadata để liệt kê asset chưa tải. Ngoài ra, đã tải cũng chưa đồng nghĩa có đóng góp vào hình tại tình huống đang xét.
5. Ghi World hoặc root asset, folder/Collection, chuỗi search, filter loại và các giới hạn mở rộng khi dùng graph; còn phải chỉ rõ thời điểm và phần chưa kiểm tra.
6. Đó là ba loại đại lượng khác nhau. Chia sẻ nguồn hình học không mô tả đầy đủ material, cách gom render, dữ liệu instance hay trạng thái tài nguyên của phiên. Cần công cụ và phép đo đúng câu hỏi thay vì phép nhân từ số Actor.

</details>

## 13. Checklist nghiệm thu

- [ ] Viết rõ câu hỏi, World và chế độ trước khi chọn công cụ.
- [ ] Bảng instance có đúng ba Actor của `L_ExhibitAudit`, mỗi dòng xác nhận riêng ở Outliner và đầu Details.
- [ ] Mỗi dòng chứa Component, slot 0 và đường dẫn đầy đủ; hai `MI_Accent` khác folder không bị gộp.
- [ ] Tách material mặc định của mesh khỏi override trên Component.
- [ ] Đọc mỗi cạnh quan hệ bằng một câu có hướng.
- [ ] Ghi gốc và phạm vi của graph cùng kết quả.
- [ ] Ghi ba instance, một nguồn mesh và hai Material Instance theo bảng đã kiểm; `L_Backroom` được báo riêng, không cộng vào ba instance.
- [ ] Kiểm tra giới hạn tìm kiếm trước khi báo “không có”.
- [ ] Lấy snapshot mới khi cần so mốc, ghi filter và Owner thực tế.
- [ ] Không chuyển số instance thành số draw call hoặc số byte GPU.
- [ ] Mỗi kiểm tra trong báo cáo có trạng thái EXPECTED, OBSERVED, NOT RUN hoặc INCONCLUSIVE và bằng chứng tương ứng, không đổi nhãn chỉ để đủ PASS.
- [ ] Không xóa, thay tham chiếu hoặc sửa Engine content trong lượt thu bằng chứng.

## 14. Tổng kết

Một cuộc kiểm tra hữu ích kết thúc bằng một chuỗi có thể lần lại: **Actor → Component/trường → asset path → quan hệ có hướng → phạm vi runtime nếu đã kiểm tra**.

Outliner giúp tìm bản đặt, Details cho biết nó trỏ tới đâu, graph giúp điều tra nội dung liên quan và snapshot bổ sung bằng chứng của một phiên cụ thể. Không công cụ nào trong số đó tự thay thế được tất cả những công cụ còn lại.

## Tài liệu tham khảo

Tài liệu đã dùng để đối chiếu, chọn UE 5.6 khi có bộ chọn phiên bản:

- [Outliner](https://dev.epicgames.com/documentation/en-us/unreal-engine/outliner-in-unreal-engine?application_version=5.6): chọn, tìm và lọc Actor.
- [Level Editor Details Panel](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-editor-details-panel-in-unreal-engine?application_version=5.6): dữ liệu theo selection và bộ lọc thuộc tính.
- [Working with Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-assets-in-unreal-engine?application_version=5.6): đường dẫn, Copy Reference và thao tác asset trong Editor.
- [Reference Viewer](https://dev.epicgames.com/documentation/en-us/unreal-engine/reference-viewer-in-unreal-engine?application_version=5.6): chiều tham chiếu và các giới hạn hiển thị.
- [Referencing Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/referencing-assets-in-unreal-engine?application_version=5.6): hard reference, soft reference và tải nội dung.
- [Asset Registry](https://dev.epicgames.com/documentation/en-us/unreal-engine/asset-registry-in-unreal-engine?application_version=5.6): metadata trước khi asset được tải.
- [Filters and Collections](https://dev.epicgames.com/documentation/en-us/unreal-engine/filters-and-collections-in-unreal-engine?application_version=5.6): phạm vi danh sách tài nguyên.
- [Render Resource Viewer](https://dev.epicgames.com/documentation/en-us/unreal-engine/render-resource-viewer-in-unreal-engine?application_version=5.6): snapshot cấp phát, Owner và thao tác làm mới.
- [Creating and Using Material Instances](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-and-using-material-instances-in-unreal-engine?application_version=5.6): parent, parameter và override của fixture.
