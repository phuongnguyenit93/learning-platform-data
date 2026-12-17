# Dùng Reference Viewer để đánh giá phụ thuộc trước khi xóa nội dung

> **Trọng tâm bài học:** Reference Viewer giúp tìm bằng chứng về quan hệ giữa các asset, không cấp một giấy phép xóa chỉ vì đồ thị trông trống. **Nguyên tắc cốt lõi:** xác định đúng asset, đọc quan hệ có hướng, kiểm tra phạm vi quan sát và ghi rõ những người dùng mà công cụ chưa chứng minh được.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc một quan hệ phụ thuộc theo đúng chiều và phân biệt bên sử dụng với bên được sử dụng.
2. Tách hard reference, soft reference và quan hệ quản lý để không bỏ qua một tuyến sử dụng quan trọng.
3. Đánh giá một kết quả âm tính dựa trên phạm vi tìm kiếm, dữ liệu đã lưu và các điểm mù ngoài đồ thị.
4. Dựng ca ClearShelf trên dự án thử, lập ma trận bằng chứng cho từng ứng viên và giải thích quyết định giữ, cách ly logic, thay thế hoặc dừng.
5. Kiểm tra lại sau một thay đổi có giới hạn mà không coi việc mở được một map là bằng chứng toàn dự án an toàn.
6. Bàn giao phiếu quyết định có package path, bằng chứng, câu hỏi còn thiếu và điều kiện xét lại; kiểm chứng rằng bản baseline vẫn giữ nguyên mọi ứng viên.

## 1. Đặt đúng câu hỏi trước khi chọn asset

Một thư mục có nhiều tên chứa `Old`, `Temp` hoặc `Copy` có thể gây khó chịu. Nhưng tên gọi không nói đầy đủ về hợp đồng đang tồn tại. Một material tên cũ vẫn có thể là phong cách của màn chơi lưu trữ; một biểu tượng chưa gắn vào màn hình hiện tại vẫn có thể được chọn từ danh mục nội dung ở một tuyến khác.

Câu hỏi hữu ích không phải:

> Asset này có còn đẹp và mới không?

Mà là:

> Nếu asset này không còn ở đúng đường dẫn và không còn cung cấp nội dung hiện tại, ai hoặc tuyến nào có thể thay đổi hành vi?

Đó là một câu hỏi về tác động. Đồ thị tham chiếu là một nguồn bằng chứng cho câu hỏi ấy. Một ảnh đồ thị, một lượt tìm kiếm trong source và một lần chạy build trả lời những phần khác nhau; không nguồn nào tự đại diện cho tất cả.

Bài này kết thúc bằng **quyết định trước khi xóa**, không bằng số asset đã xóa. Bạn sẽ giữ nguyên mọi ứng viên trong ca thực hành. Phần thay thế tham chiếu là nhánh tùy chọn trên bản thử riêng, vẫn không xóa asset nguồn.

### 1.1. Bốn kết quả làm việc

Các nhãn sau là quy ước cho phiếu đánh giá trong bài, không phải trạng thái có sẵn của Unreal Engine.

| Nhãn | Ý nghĩa | Việc được đề xuất tiếp theo |
|---|---|---|
| KEEP | Có người dùng đã xác nhận hoặc có nghĩa vụ phải giữ | Giữ nội dung và ghi rõ người sở hữu |
| QUARANTINE | Chưa thấy người dùng trong phạm vi đã kiểm tra, nhưng cần thời gian và kiểm chứng bổ sung | Đánh dấu logic trong danh sách hoặc Collection; giữ nguyên package path |
| REPLACE | Có phương án thay thế đã được xác định, nhưng phải chuyển và nghiệm thu người dùng trước | Lập danh sách thay đổi trên bản thử, chưa xóa nguồn |
| STOP | Dữ liệu, quyền sở hữu hoặc phạm vi kiểm tra chưa đủ để ra quyết định thay đổi | Giao một câu hỏi cụ thể cho người phụ trách, không vượt cảnh báo |

`QUARANTINE` trong bài **không có nghĩa kéo asset sang folder Quarantine**. Một lần Move sẽ tạo thêm biến số về đường dẫn và redirector. Cách ly logic là một dòng trong phiếu hoặc một Collection dùng để gom danh sách đánh giá. Asset vẫn tồn tại ở vị trí ban đầu.

Một nhóm có thể chọn tên nhãn khác. Điều quan trọng là phân biệt “chưa thấy sử dụng” với “đã được phép loại bỏ”.

### 1.2. Điều kiện an toàn

Thực hành bằng dự án Blueprint mới, không dùng checkout đang chứa công việc của người khác. Ghi phiên bản engine; các hướng dẫn giao diện được đối chiếu với tài liệu Epic UE 5.6. Nếu bản đang dùng có bố trí khác, tìm tính năng theo tên và ghi sự khác biệt thay vì đoán phím tắt.

Không thực hiện trong bài:

- Xóa package trong Content Browser hoặc trên filesystem.
- Dùng Force Delete để bỏ qua quan hệ chưa hiểu.
- Consolidate các asset để “thử xem có hỏng không”.
- Di chuyển folder hàng loạt, sửa plugin hoặc chỉnh nội dung Engine.
- Kết luận đã tiết kiệm dung lượng chỉ từ số node hay kích thước folder.

Trước bất kỳ nhánh thay đổi nào, phải có một mốc dự án đóng Editor, đã lưu và có thể mở lại. Dự án thử có thể bỏ đi, nhưng bằng chứng trước thay đổi vẫn cần được giữ để giải thích kết quả.

## 2. Đọc danh tính và chiều phụ thuộc

### 2.1. Tên ngắn không đủ để nhận diện

Hai asset có cùng tên ngắn ở hai folder khác nhau là hai ứng viên khác nhau. Khi lập phiếu, dùng package path; khi kiểm tra một ô tham chiếu cụ thể, chép cả object path nếu giao diện cung cấp.

Ví dụ của bài:

```text
Package path:
/Game/ClearShelf/Materials/MI_Legacy

Object path:
/Game/ClearShelf/Materials/MI_Legacy.MI_Legacy
```

Package là đơn vị đóng gói; object path đi đến đối tượng bên trong. Không tự thêm hậu tố `_C` cho mọi asset: hậu tố ấy liên quan generated class của Blueprint, không phải công thức chung cho Material Instance. Sự khác nhau này được Epic giải thích trong [Working with Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-assets-in-unreal-engine?application_version=5.6).

Trong phiếu của bài, đường dẫn bắt đầu bằng `/Game` là đường dẫn nội dung Unreal, không phải một đường dẫn ổ đĩa để bạn đem đi xóa bằng công cụ hệ điều hành.

### 2.2. Viết một câu trước khi nhìn mũi tên

Dùng ký hiệu:

```text
A → B: A tham chiếu B, vì A cần B theo một quan hệ đã xác định.
```

Nếu một Material Instance dùng material cha:

```text
MI_Legacy → M_PanelBase
```

Điều đó **không** có nghĩa `M_PanelBase` cần riêng `MI_Legacy`. Xóa một bên sử dụng và xóa một bên được nhiều nơi dùng là hai bài toán tác động khác nhau.

Ở một root được chọn, referencers là các bên đi vào root; dependencies là các bên root đi tới. Reference Viewer biểu diễn quan hệ theo mũi tên; hãy đọc đường dẫn và hướng, không suy từ khoảng cách trên màn hình hoặc chỉ từ màu thumbnail. [Reference Viewer](https://dev.epicgames.com/documentation/en-us/unreal-engine/reference-viewer-in-unreal-engine?application_version=5.6)

Một cách tự kiểm đơn giản:

- Đang đánh giá `MI_Legacy`: ưu tiên hỏi “ai cần nó?”.
- Thấy `M_PanelBase` ở phía phụ thuộc: ghi đây là thứ `MI_Legacy` cần.
- Không đưa `M_PanelBase` vào cùng đề xuất xóa chỉ vì nó xuất hiện bên cạnh.

### 2.3. Asset không đồng nghĩa Actor đang thấy

Một map có thể lưu material override trên Actor. Quan hệ được quan sát ở mức package có thể đi qua map hoặc package Actor bên ngoài, không nhất thiết tạo một node với đúng nhãn Actor trong Outliner.

Nếu dùng One File Per Actor, dữ liệu instance có thể nằm ở external Actor package. Không dùng việc “không thấy tên map mong muốn ở ngay một cột” để phủ nhận một quan hệ. Khi cần xác minh chủ thể, mở đúng map và kiểm tra đúng Actor/Component. [One File Per Actor](https://dev.epicgames.com/documentation/en-us/unreal-engine/one-file-per-actor-in-unreal-engine?application_version=5.6)

Ca mẫu ở dưới dùng hai level nhỏ không World Partition và không external Actors để giảm nhiễu. Nếu dự án thử của bạn khác giả định này, ghi khác biệt hoặc dựng lại một fixture riêng phù hợp; không chuyển đổi world đang làm việc chỉ để ép hình đồ thị giống bài.

## 3. Phân loại bằng chứng hard, soft và management

Ba nhóm sau không phải ba mức “quan trọng ít dần”.

| Nhóm | Câu hỏi thực tế trong một cuộc đánh giá | Cách tránh kết luận sai |
|---|---|---|
| Hard reference | Asset nào đã lưu một quan hệ trực tiếp cần nội dung ứng viên? | Có hard consumer thì phải giải thích cách bảo toàn hành vi trước khi đề xuất bỏ |
| Soft reference | Tuyến nào giữ đường dẫn có kiểu và có thể nạp asset khi cần? | Không đồng nhất “chưa nạp” với “không dùng” |
| Management reference | Asset Manager, Primary Asset hoặc quy tắc nội dung nào quản lý ứng viên? | Xem quy tắc quản lý và mục đích cook/chunk; không diễn giải như một lệnh render |

Hard reference thường kéo việc nạp asset được tham chiếu theo bên sử dụng. Soft reference giữ quan hệ gián tiếp và cho phép điều khiển việc nạp. Cả hai đều có thể có ý nghĩa với chức năng, dù chi phí nạp khác nhau. [Referencing Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/referencing-assets-in-unreal-engine?application_version=5.6)

Asset Manager có nhận diện Primary Asset và các cơ chế bundle, khám phá, nạp nội dung. Vì vậy, một tuyến nội dung có thể được chọn bởi một danh mục hay quy tắc quản lý thay vì nằm trực tiếp trong map đang mở. [Asset Management](https://dev.epicgames.com/documentation/en-us/unreal-engine/asset-management-in-unreal-engine?application_version=5.6)

### 3.1. Không chuyển soft thành hard để kiểm tra

Để xác nhận một soft consumer, trước hết đọc đúng property đã lưu và đường dẫn của nó. Đừng đổi kiểu biến sang Object Reference chỉ để tạo một đường nối “dễ nhìn”. Bạn vừa thay cách nạp và làm thay đổi chính điều muốn khảo sát.

Trong ca ClearShelf, Blueprint `BP_StyleCatalog` chỉ lưu một Soft Object Reference có kiểu. Nó không cần được đặt trong map hoặc chạy graph để property đã lưu có ý nghĩa đối với cuộc đánh giá. Tuy nhiên, **property tồn tại không chứng minh tuyến gameplay đã được thực thi**. Hai kết luận ấy phải ghi riêng.

### 3.2. Management cần người sở hữu quy tắc

Nếu bật hiển thị management và thấy một Primary Asset ID liên quan:

1. Ghi ID và asset/quy tắc quản lý đã xác định.
2. Xác nhận người sở hữu nội dung đang dùng nó cho mục đích gì.
3. Kiểm tra phạm vi nền tảng, chế độ hoặc nhóm phân phối liên quan.
4. Giữ nhãn STOP nếu chưa có lời giải thích và kiểm tra tương ứng.

Không đoán rằng “management chỉ phục vụ Editor nên bỏ cũng được”. Cũng không đoán tất cả nhãn quản lý đều buộc mọi asset vào mọi build. Quyết định cần cấu hình thực của dự án.

Fixture cơ bản của bài không tạo Primary Asset Label. Nếu xuất hiện quan hệ quản lý ngoài dự kiến, đó là một sai khác đầu vào cần ghi lại, không phải node thừa để ẩn trước khi chụp ảnh.

## 4. Hiểu ý nghĩa của một đồ thị trống

Một kết quả dương tính thường đưa ra một điểm cần điều tra: “có một bên đã được liệt kê là tham chiếu ứng viên”. Kết quả âm tính có điều kiện hẹp hơn: “với đầu vào và tùy chọn hiện tại, chưa thấy quan hệ tương ứng”.

### 4.1. Phạm vi quan sát là một phần của bằng chứng

Khi mở Reference Viewer từ Content Browser, chọn **một** ứng viên làm root. Ghi:

- Root package path.
- Search text, asset-type filter và Collection giới hạn, nếu có.
- Depth, breadth và các loại reference đang hiển thị.
- Dấu hiệu kết quả bị thu gọn hoặc còn phần chưa mở rộng.
- Mốc trước/sau thay đổi và nội dung đã lưu.

Depth giới hạn độ xa của chuỗi; breadth có thể giới hạn số nhánh. Bộ lọc có thể làm hẹp kết quả. Đừng lấy số node đang vẽ làm tổng số người dùng của dự án. Tài liệu [Reference Viewer](https://dev.epicgames.com/documentation/en-us/unreal-engine/reference-viewer-in-unreal-engine?application_version=5.6) mô tả các giới hạn này.

### 4.2. Level đang đóng vẫn có thể tham chiếu

Asset Registry giữ metadata của cả asset chưa được nạp; việc thu thập có tính bất đồng bộ. Vì vậy, không cần mở đồng thời mọi map để một quan hệ đã lưu có thể được khám phá, nhưng cũng không nên chụp kết quả quá sớm khi dự án vừa khởi động rồi gọi đó là kiểm kê đầy đủ. [Asset Registry](https://dev.epicgames.com/documentation/en-us/unreal-engine/asset-registry-in-unreal-engine?application_version=5.6)

Trong bài, hãy lưu fixture, để quá trình khám phá asset ban đầu hoàn tất và Refresh graph. Nếu kết quả vẫn không khớp với property đã lưu, giữ trạng thái chưa giải quyết. Mở asset tiêu thụ để đọc trực tiếp là một bước điều tra, không phải cách sửa bằng chứng cho đẹp.

### 4.3. Những điểm mù phải ghi ngoài đồ thị

| Nguồn sử dụng tiềm năng | Vì sao cần một kiểm tra riêng? | Bằng chứng cần xin hoặc tạo |
|---|---|---|
| Đường dẫn được ghép từ chuỗi khi chạy | Không tương đương một soft property có kiểu đã lưu | Nơi tạo đường dẫn, quy tắc ánh xạ và ca tải tương ứng |
| Cấu hình hoặc danh mục bên ngoài package đang khảo sát | Đồ thị asset không thay cho danh mục tích hợp | Đường dẫn/ID được yêu cầu và người sở hữu hợp đồng |
| Plugin hoặc content chưa mount trong phiên hiện tại | Phạm vi nội dung được khám phá có thể khác môi trường đích | Danh sách plugin/content thực sự cần cho tuyến bàn giao |
| Nhánh release hoặc dự án khác tiêu thụ nội dung | Checkout hiện tại không đại diện mọi người dùng | Mốc của consumer bên ngoài và thỏa thuận bỏ hỗ trợ |
| Asset đang sửa chưa lưu | Kết quả trên dữ liệu đã lưu và trạng thái bộ nhớ có thể chưa cùng mốc | Giá trị trước/sau, trạng thái dirty, lần lưu và đọc lại |
| Memory reference trong phiên Editor | Đang được giữ trong bộ nhớ không tự giải thích toàn bộ người dùng đã lưu | Phân biệt phiên làm việc với package consumer |

Các dòng trong bảng là **câu hỏi đánh giá rủi ro**, không khẳng định mọi dự án đều có các cơ chế ấy. Ghi “không áp dụng, vì fixture không dùng plugin nội dung” có ích hơn để trống ô.

Đặc biệt, một chuỗi nhìn giống object path trong email hay tài liệu không tự biến thành quan hệ asset của Unreal. Nhưng nó có thể là yêu cầu giữ tương thích mà nhóm phải xử lý trước khi loại bỏ nội dung. Đây là suy luận quản lý thay đổi, không phải một tính năng Reference Viewer.

## 5. Quy trình đánh giá có điểm dừng

Quy trình dưới đây bắt đầu bằng xác định và kết thúc bằng đề xuất. Nó không có bước “xóa cho đến khi không còn warning”.

```mermaid
flowchart TD
    A["Chọn một ứng viên và mốc dự án"] --> B["Xác nhận package path và quyền sở hữu"]
    B --> C["Ghi tùy chọn và phạm vi Reference Viewer"]
    C --> D["Đọc consumer hard, soft, management"]
    D --> E{"Có người dùng đã xác nhận?"}
    E -- "Có" --> F{"Cần giữ hay đã có phương án thay?"}
    F -- "Giữ" --> K["KEEP và ghi người sở hữu"]
    F -- "Thay" --> G["REPLACE trên bản thử riêng, giữ nguồn"]
    E -- "Chưa thấy" --> H["Kiểm tra điểm mù và hợp đồng ngoài graph"]
    H --> I{"Có câu hỏi chưa giải quyết?"}
    I -- "Có" --> J["STOP và giao câu hỏi cụ thể"]
    I -- "Không trong phạm vi đã chốt" --> L["QUARANTINE logic, không đổi đường dẫn"]
    G --> M["Đọc lại consumer, lưu, mở lại và kiểm thử đúng phạm vi"]
    M --> N{"Có bằng chứng đủ?"}
    N -- "Chưa" --> J
    N -- "Đủ cho đề xuất" --> O["Bàn giao kết quả có điều kiện, chưa xóa trong bài"]
    K --> O
    L --> O
```

Một tiêu chí dừng hữu ích phải nói được điều gì còn thiếu. “Cẩn thận” không giao được công việc; “chưa xác minh consumer của Primary Asset ID mùa hội” thì có.

### 5.1. Một câu kết luận tốt

```text
Không tìm thấy referencer hard/soft của MI_Orphan trong fixture đã lưu,
không giới hạn Collection và đã kiểm tra danh mục yêu cầu của bài.
Đề xuất QUARANTINE logic. Asset vẫn giữ nguyên package path.
Không kết luận an toàn để xóa trong dự án sản phẩm hoặc mọi nền tảng.
```

Câu này hẹp hơn “unused”, nhưng có thể kiểm tra lại và không che việc còn giữ asset.

## 6. Sản phẩm mẫu ClearShelf: bốn ứng viên, hai map

### 6.1. Đặc tả và giới hạn

ClearShelf là một dự án thử để học cách ra quyết định trước khi dọn bộ material của một phòng trưng bày.

Bối cảnh thiết kế:

- Màn hiện tại dùng phong cách sáng.
- Màn lưu trữ vẫn giữ phong cách tím.
- Một Blueprint danh mục giữ soft reference tới phong cách tím để xem trước trong một tính năng tương lai.
- Một phong cách đã được nhóm nội dung giữ chỗ bằng một hợp đồng văn bản, chưa triển khai tuyến nạp.
- Một phong cách thử chưa có người dùng trong fixture.

Chỉ dòng cuối mới gần với câu hỏi “có phải ứng viên cách ly không?”. Ngay cả nó cũng không được xóa trong bài.

Đây là **thiết kế bài thử tự chứa**, không phải kết quả chạy Unreal đã được tác giả quan sát. Mọi trạng thái mong đợi cần được thay bằng quan sát của người học; nếu chưa chạy, ghi NOT RUN.

### 6.2. Danh mục asset cần tạo

Dùng một dự án Blueprint thử riêng, không bật hệ thống streaming/world phức tạp cho ca này. Tạo nội dung bằng Editor trong vùng `/Game/ClearShelf`.

| Loại | Package path | Vai trò |
|---|---|---|
| Material | `/Game/ClearShelf/Materials/M_PanelBase` | Material cha chung |
| Material Instance | `/Game/ClearShelf/Materials/MI_Current` | Phong cách của map hiện tại |
| Material Instance | `/Game/ClearShelf/Materials/MI_Legacy` | Phong cách của map lưu trữ và danh mục soft |
| Material Instance | `/Game/ClearShelf/Materials/MI_Reserved` | Được giữ chỗ trong hợp đồng văn bản |
| Material Instance | `/Game/ClearShelf/Materials/MI_Orphan` | Chưa gán vào consumer nào trong fixture |
| Actor Blueprint | `/Game/ClearShelf/Blueprints/BP_StyleCatalog` | Chứa một soft property đã lưu |
| Level | `/Game/ClearShelf/Maps/L_Open` | Map đang mở khi đánh giá |
| Level | `/Game/ClearShelf/Maps/L_Archive` | Consumer đã lưu nhưng có thể đang đóng |

Các đường dẫn là đầu vào chính thức của ca. Không thay `MI_Reserved` bằng một asset cùng tên ở folder khác rồi áp kết luận của ca này cho nó.

### 6.3. Dựng material và bốn biến thể

1. Tạo `M_PanelBase`.
2. Trong Material Editor, đặt một Vector Parameter tên `Tint`, nối tới Base Color.
3. Dùng một giá trị Roughness cố định 0.6 để mẫu không cần texture hoặc tài nguyên tải thêm.
4. Apply và Save.
5. Từ material này, tạo bốn Material Instance theo bảng.
6. Mở từng instance, bật override `Tint` và đặt màu mục tiêu.
7. Lưu từng asset; kiểm tra Parent vẫn là `M_PanelBase`.

| Instance | Tint mục tiêu RGB | Ý nghĩa trong bài |
|---|---|---|
| MI_Current | (0.2, 0.7, 0.9) | Xanh sáng |
| MI_Legacy | (0.5, 0.2, 0.8) | Tím |
| MI_Reserved | (0.9, 0.6, 0.1) | Cam |
| MI_Orphan | (0.4, 0.4, 0.4) | Xám |

Màu hiển thị chịu ảnh hưởng ánh sáng và cách quan sát. Kết luận tham chiếu dựa vào ô Parent, material slot và đường dẫn, không dựa vào việc hai thumbnail trông giống nhau.

Việc tạo instance có parameter được Epic hướng dẫn tại [Creating and Using Material Instances](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-and-using-material-instances-in-unreal-engine?application_version=5.6). Bảng màu và ý nghĩa vai trò ở trên là dữ kiện riêng của ClearShelf.

### 6.4. Dựng hai map với hai consumer độc lập

Tạo level nhỏ dạng không World Partition. Đối chiếu World Settings để biết fixture có dùng external Actors hay không; bản chuẩn của bài không dùng.

Trong `L_Open`:

1. Đặt một Cube cơ bản, nhãn `Panel_Current`.
2. Đặt Location (0, 0, 50), Rotation (0, 0, 0), Scale (1, 1, 1).
3. Ở Static Mesh Component của instance, gán material override cho slot 0 là `MI_Current`.
4. Lưu level vào đúng package path.

Trong `L_Archive`:

1. Đặt một Cube cơ bản, nhãn `Panel_Legacy`.
2. Dùng cùng Transform để hai ca dễ đối chiếu.
3. Gán material override slot 0 của instance là `MI_Legacy`.
4. Lưu level vào đúng package path.

Không mở asset Cube Engine rồi thay material mặc định dùng chung. Cần hai lần gán trên hai Actor instance độc lập để tạo đúng consumer của fixture.

Sau đó mở lại `L_Open`. `L_Archive` vẫn được giữ trên đĩa, nhưng không phải map đang quan sát. Đây là chủ đích: học viên phải phát hiện consumer lưu trữ mà không suy “ngoài cảnh hiện tại tức là bỏ được”.

### 6.5. Tạo soft consumer có thể đọc lại

1. Tạo Actor Blueprint `BP_StyleCatalog`.
2. Tạo biến `LegacyPreview`.
3. Chọn kiểu Material Interface, dạng **Soft Object Reference**, không phải Object Reference.
4. Compile để có thể đặt default.
5. Trong Class Defaults, đặt `LegacyPreview` tới `MI_Legacy`.
6. Compile và Save; mở lại Blueprint để đọc đúng kiểu và giá trị.
7. Không đặt Blueprint này vào map; không thêm graph nạp asset.

Nếu phiên bản giao diện không cho bạn nhận diện đúng dạng soft reference, dừng dựng ca và tra kiểu tương ứng, không thay bằng String rồi gọi đó là cùng một thí nghiệm.

Blueprint Variables giải thích cách tạo và đọc giá trị mặc định trong [tài liệu Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6). Trong fixture, `LegacyPreview` là một dữ kiện đã lưu, chưa phải tính năng preview đã chạy.

### 6.6. Hợp đồng văn bản ngoài graph

Đọc bản ghi học tập sau. Nó là **tài liệu yêu cầu**, không phải file CSV bạn import vào Unreal, không phải Asset Manager rule và không tự tạo một consumer trong engine.

```csv
contract_id,consumer_owner,object_path,obligation,state
CS-RES-01,SeasonPreview,/Game/ClearShelf/Materials/MI_Reserved.MI_Reserved,keep_path_until_review,planned_not_implemented
```

Ý nghĩa: nhóm SeasonPreview đang yêu cầu giữ đường dẫn ấy đến khi có buổi xét lại. Bài không cài một loader và không tuyên bố `MI_Reserved` đang được render. Tuy vậy, người đánh giá không có quyền tự xóa nghĩa vụ chỉ vì không thấy một edge.

Với `MI_Orphan`, đề bài xác nhận không có dòng hợp đồng tương ứng. Phạm vi xác nhận chỉ là fixture ClearShelf, không phải mọi repository hoặc dịch vụ khác ngoài bài.

### 6.7. Quan hệ mục tiêu phải hiểu trước khi đo

Chỉ liệt kê những quan hệ do ca này chủ động tạo; graph thực tế có thể có thêm các phụ thuộc Engine hoặc thông tin quản lý.

```text
L_Open       --hard, instance material override--> MI_Current
L_Archive    --hard, instance material override--> MI_Legacy
BP_StyleCatalog --soft, LegacyPreview default----> MI_Legacy

MI_Current  --parent--> M_PanelBase
MI_Legacy   --parent--> M_PanelBase
MI_Reserved --parent--> M_PanelBase
MI_Orphan   --parent--> M_PanelBase

CS-RES-01: yêu cầu bên ngoài giữ MI_Reserved, không phải edge asset.
```

Có hai mệnh đề dễ nhầm:

- `MI_Orphan` vẫn **có dependency** là material cha.
- Trong fixture, chưa gán **consumer tham chiếu vào** `MI_Orphan`.

Nếu nhìn phía dependency rồi kết luận `MI_Orphan` đang được một map dùng, bạn đã đọc ngược chiều.

### 6.8. Vì sao chọn fixture này?

1. **Hai map, chỉ một map đang mở:** tách “đang thấy” khỏi “người dùng đã lưu”.
2. **Một soft property không chạy graph:** tách bằng chứng quan hệ khỏi bằng chứng đã thực thi hành vi.
3. **Bốn instance cùng cha:** tách quyết định về một biến thể khỏi quyết định về dependency dùng chung.
4. **Một hợp đồng văn bản:** buộc cuộc đánh giá thừa nhận điểm mù mà không bịa một consumer runtime.
5. **Giữ nguyên các ứng viên:** người học có thể lặp lại kết quả từ cùng đầu vào và không học bằng cách gây mất dữ liệu.

Đây không phải cách tổ chức material bắt buộc cho mọi game. Nó là cấu hình thí nghiệm để mỗi sai lầm suy luận có một đối chứng rõ ràng.

## 7. Thu bằng chứng và đi đến quyết định

### 7.1. Mốc CS-00: lưu và kiểm tra cấu hình

Trước lượt đo:

1. Lưu các material, Blueprint và hai level.
2. Mở lại từng consumer để xác nhận đúng giá trị đã gán, rồi trở lại `L_Open`.
3. Ghi phiên bản engine, tên dự án thử, hai map và giả định không external Actors.
4. Chờ khám phá asset ban đầu hoàn tất.
5. Mở Reference Viewer từ **một asset**; xóa search/Collection/type filter đã dùng cho việc khác.
6. Ghi các loại reference bật/tắt theo nhãn của giao diện.
7. Chọn độ sâu và số nhánh đủ cho fixture; ghi giá trị thực tế, không chép một ảnh mà quên tham số.

Bạn có thể bắt đầu depth 2 và breadth 50 cho ca nhỏ này. Đây là thông số thử nghiệm của bài, không phải khuyến nghị mặc định cho dự án lớn. Nếu có nhánh bị giới hạn hoặc graph quá nhiễu, mở rộng có mục tiêu và ghi phần chưa xem.

Nếu trường dữ liệu hoặc nút không tồn tại ở bản đang dùng, ghi tên tính năng tương ứng và cách bạn xác nhận. Không đoán giao diện đang bật/tắt một loại reference chỉ từ màu đường nối.

### 7.2. Mốc CS-01: khảo sát MI_Legacy

Chọn `/Game/ClearShelf/Materials/MI_Legacy` làm root. Trong phạm vi quan hệ do bài chủ động tạo, tìm:

- Hard consumer từ `L_Archive`, hoặc package đại diện phù hợp nếu đầu vào khác giả định.
- Soft consumer từ `BP_StyleCatalog`.
- Dependency về `M_PanelBase`.

Với mỗi quan hệ tìm được, mở đúng consumer để đọc chỗ gán:

| Quan hệ muốn chứng minh | Bằng chứng trực tiếp ngoài ảnh graph |
|---|---|
| L_Archive dùng MI_Legacy | `Panel_Legacy` → Static Mesh Component → material override slot 0 |
| BP_StyleCatalog giữ soft path | Class Defaults → `LegacyPreview` đúng kiểu Soft Object Reference và đúng target |
| MI_Legacy cần material cha | Parent của instance là `M_PanelBase` |

Một ảnh node không thay thế được cả ba kiểm tra này. Bạn cần biết edge có nguồn từ dữ kiện nào, để sau này biết phải đổi chỗ nào nếu thay thế.

**Kết luận mục tiêu:** KEEP. Map lưu trữ có người dùng đã lưu; soft danh mục cũng cần được tính đến. Việc `L_Open` không hiện màu tím không làm hai consumer ấy biến mất.

Nếu chưa thấy một quan hệ mong đợi, không ghi PASS cho câu “không có consumer”. Ghi BLOCKED và điều tra kiểu biến, đường dẫn, Save, scope và giả định external Actors.

### 7.3. Mốc CS-02: tạo một âm tính có kiểm soát bằng bộ lọc

Giữ nguyên mọi asset và root `MI_Legacy`.

1. Ghi hình/phiếu ở trạng thái quan sát đủ hard và soft.
2. Chỉ ẩn nhóm soft theo tùy chọn giao diện.
3. Ghi quan hệ `BP_StyleCatalog` có còn được vẽ trong nhóm đang xét không.
4. Khôi phục tùy chọn soft và Refresh.
5. Chỉ ẩn nhóm hard; đối chiếu quan hệ hard đã biết.
6. Khôi phục cả hai và đọc lại hai consumer trực tiếp.

Bài này kiểm tra tác động của cách quan sát, không kiểm tra việc engine “quên” một reference. Nếu graph biểu diễn thêm node trung gian hoặc không ẩn theo điều bạn dự đoán, mô tả đúng quan sát; không sửa property để ép thí nghiệm.

Bảng ghi tối thiểu:

| Lượt | Asset có thay đổi không? | Tham số quan sát thay đổi | Kết luận được phép |
|---|---|---|---|
| A | Không | Đủ hai nhóm theo baseline | Xác định các consumer trong phạm vi |
| B | Không | Ẩn soft | Ảnh này không đủ để phủ nhận soft consumer đã lưu |
| C | Không | Khôi phục soft, ẩn hard | Ảnh này không đủ để phủ nhận hard consumer đã lưu |
| D | Không | Khôi phục baseline | So lại quan hệ và bảo toàn mốc |

Điểm cần nhớ là **sự khác nhau của hai ảnh không nhất thiết là sự thay đổi của dự án**.

### 7.4. Mốc CS-03: khảo sát material cha ở hai độ sâu

Đổi root sang `M_PanelBase`.

Trong tập quan hệ do bài tạo:

- Các instance nằm ở lớp người dùng trực tiếp của material cha.
- Các map và Blueprint tiêu thụ instance là lớp xa hơn theo chuỗi.

Ghi một lượt độ sâu referencer 1 và một lượt 2, giữ các tùy chọn khác như nhau. Đọc từng chuỗi theo chiều thay vì so tổng node.

```text
L_Archive → MI_Legacy → M_PanelBase
```

Câu kết luận cần viết:

> M_PanelBase là dependency chung của các biến thể trong fixture. Nếu đánh giá bỏ material cha, phải xem cả chuỗi sử dụng qua instance, không chỉ tìm một Actor gán trực tiếp material cha.

Không cộng một material cha bốn lần chỉ vì nó xuất hiện trong bốn đường đi. Danh sách đối tượng bị tác động và số đường đi là hai chỉ số khác nhau.

**Kết luận mục tiêu:** KEEP. Tên một instance có vẻ cũ không cho phép mở rộng quyết định sang material cha của tất cả instance.

### 7.5. Mốc CS-04: khảo sát MI_Reserved và MI_Orphan

Thực hiện độc lập cho từng root, không chọn cả hai rồi đọc một graph như thể đó là hợp của mọi consumer.

Với `MI_Reserved`:

- Chưa có consumer engine được fixture chủ động tạo.
- Vẫn có dependency ra material cha.
- Hợp đồng CS-RES-01 yêu cầu giữ đường dẫn.
- Chưa có phê duyệt đổi yêu cầu.

**Kết luận mục tiêu:** STOP cho đề xuất loại bỏ; hành động hiện tại là giữ nguyên. Câu hỏi tiếp theo: người phụ trách SeasonPreview có bỏ yêu cầu giữ path hoặc chuyển sang một target khác không?

Với `MI_Orphan`:

- Chưa có consumer engine được fixture chủ động tạo.
- Vẫn có dependency ra material cha.
- Dữ kiện bài xác nhận không có hợp đồng giữ chỗ tương ứng.
- Phạm vi đánh giá chỉ là ClearShelf.

**Kết luận mục tiêu:** QUARANTINE logic. Ghi asset vào danh sách đánh giá, giữ đường dẫn và nội dung. Không gọi nó là “an toàn xóa mọi nơi”.

Hai graph có thể gần giống nhau, nhưng quyết định khác nhau vì đầu vào quản lý thay đổi khác nhau. Công cụ không có nhiệm vụ tự biết những gì chưa được biểu diễn vào asset.

### 7.6. Ma trận tham chiếu đã điền theo thiết kế

Bảng dưới là đáp án kỳ vọng từ dữ kiện fixture, không phải bản ghi chạy thực tế. Trong báo cáo của bạn, thêm cột “quan sát”, “bằng chứng” và trạng thái.

| Ứng viên | Consumer do fixture tạo | Dependency đáng chú ý | Bằng chứng ngoài graph | Quyết định mục tiêu |
|---|---|---|---|---|
| MI_Legacy | L_Archive hard; BP_StyleCatalog soft | M_PanelBase | Slot Actor và soft default đọc lại đúng | KEEP |
| M_PanelBase | Bốn instance trực tiếp; consumer gián tiếp qua instance | Các biểu thức nội tại của material | Parent của bốn instance | KEEP |
| MI_Reserved | Chưa tạo consumer engine | M_PanelBase | CS-RES-01 đang giữ path | STOP đề xuất loại bỏ |
| MI_Orphan | Chưa tạo consumer engine | M_PanelBase | Không có hợp đồng tương ứng trong đề | QUARANTINE logic |

`MI_Current` là đối chứng người dùng đang hoạt động, không phải một trong bốn ứng viên của ma trận. Nó phải tiếp tục trỏ từ `L_Open` và giữ parent đúng sau các lượt khảo sát.

Không có hàng nào dẫn đến thao tác xóa trong bài. Hoàn thành ma trận đúng vẫn là một sản phẩm có giá trị: nó ngăn hai đề xuất sai và làm rõ một câu hỏi mà graph không trả lời được.

## 8. Nhánh thay thế có giới hạn, vẫn giữ asset nguồn

Nhánh này là tùy chọn sau khi hoàn thành baseline. Thực hiện trên **một bản thử riêng được tạo từ mốc đã lưu**, không trên dự án sản phẩm, không trên bản đang làm CS-00 đến CS-04.

Giả sử chủ nội dung chấp nhận một phong cách thay thế cho map lưu trữ. Bạn cần chuyển cả người dùng hard lẫn soft, không chỉ làm cảnh đang mở nhìn đúng.

### 8.1. Chuẩn bị đầu vào

Trong bản thử:

1. Tạo Material Instance `/Game/ClearShelf/Materials/MI_Approved` với Parent `M_PanelBase`.
2. Đặt Tint mục tiêu (0.5, 0.2, 0.8), cùng thông số vật liệu liên quan với `MI_Legacy`.
3. Lưu và đọc lại Parent, parameter override.
4. Ghi đề xuất: thay đúng hai chỗ gán đã biết; giữ nguyên `MI_Legacy`.
5. Tách “giống dữ liệu material trong fixture” khỏi tuyên bố “tương đương trong mọi pipeline”. Ca này chưa đo ánh sáng, platform hay shader permutation khác.

Tên `Approved` là tên trong bài, không chứng minh ai ngoài đời đã phê duyệt asset. Trong dự án thật phải có người quyết định và tiêu chí cụ thể.

### 8.2. Chuyển hai consumer bằng thay đổi tường minh

- Mở `L_Archive`, đổi material override slot 0 của đúng `Panel_Legacy` sang `MI_Approved`; lưu.
- Mở `BP_StyleCatalog`, giữ nguyên kiểu Soft Object Reference, chỉ đổi default `LegacyPreview` sang `MI_Approved`; Compile và Save.
- Không sửa `L_Open`, `MI_Current`, `MI_Reserved` hoặc hợp đồng CS-RES-01.
- Không đổi Parent chung để thay màu tất cả instance.

Bài **không dùng công cụ Replace References/Consolidate**. Công cụ đó có thể thực hiện cả việc loại bỏ asset trong quy trình hợp nhất, nên không phù hợp mục tiêu “chuyển hai chỗ gán, giữ nguồn” của nhánh này. [Consolidating Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/consolidating-assets-in-unreal-engine?application_version=5.6)

### 8.3. Đọc lại cả trước và sau mở lại

Trước khi đóng:

1. Đọc hai property target bằng đường dẫn.
2. Refresh graph của `MI_Approved` và `MI_Legacy`.
3. Đối chiếu chỉ những quan hệ thuộc fixture, không đòi graph hoàn toàn trống.
4. Ghi trạng thái Save, lỗi phát sinh và file nào thay đổi.

Sau đó đóng Editor bình thường, mở lại bản thử và kiểm tra:

| Kiểm tra | Kết quả mục tiêu |
|---|---|
| L_Archive/Panel_Legacy slot 0 | MI_Approved |
| BP_StyleCatalog.LegacyPreview | Soft Object Reference tới MI_Approved |
| L_Open/Panel_Current slot 0 | Vẫn MI_Current |
| MI_Approved.Parent | M_PanelBase |
| MI_Legacy | Vẫn tồn tại, không bị xóa hoặc đổi path |
| MI_Reserved và hợp đồng | Không thay đổi |
| Quan hệ đã chuyển | Hai tuyến fixture đi tới MI_Approved thay vì target cũ |

Nếu chỉ thay slot của map mà quên soft default, kết quả là **partial replacement**, không đạt. Không che bằng cách tắt hiển thị soft.

Nếu không lưu được một consumer, dừng nhánh. Giữ nguyên bản baseline và báo chỗ chưa chuyển; không ép quyền ghi, không cố xóa nguồn để buộc các bên còn lại chọn target mới.

### 8.4. Vì sao chưa xóa MI_Legacy?

Ngay cả khi hai consumer của fixture đã chuyển, bài mới chứng minh một phạm vi nhỏ. Một quy trình dọn dự án thật còn cần phạm vi người dùng đã chốt, kiểm tra nội dung đích, kế hoạch tương thích, mốc khôi phục và quyền thực hiện.

Thành quả của nhánh này là một **bảng chuyển giao có bằng chứng**, không phải mẹo vượt cảnh báo xóa.

Nếu thấy redirector từ thao tác trước đó của chính bạn, phân biệt nó với asset nội dung. Redirector hỗ trợ đường dẫn cũ sau Move/Rename; việc xử lý cần các package tham chiếu được cập nhật và lưu hợp lệ. Đừng xóa một redirector chưa hiểu để làm graph sạch. [Redirectors](https://dev.epicgames.com/documentation/en-us/unreal-engine/asset-redirectors-in-unreal-engine?application_version=5.6)

## 9. Phiếu bàn giao và tiêu chí nghiệm thu

### 9.1. Một bản ghi quyết định có thể xét lại

Mẫu sau đã điền các dữ kiện thiết kế. Các quan sát thực vẫn để NOT RUN vì đây là tài liệu hướng dẫn, chưa phải log chạy:

```json
{
  "reviewId": "CS-REVIEW-01",
  "fixture": "ClearShelf",
  "engineTarget": "UE 5.6",
  "scope": "saved local fixture and supplied external contract",
  "candidate": "/Game/ClearShelf/Materials/MI_Reserved",
  "expectedEngineConsumersCreatedByFixture": [],
  "knownDependency": "/Game/ClearShelf/Materials/M_PanelBase",
  "externalContract": "CS-RES-01",
  "decision": "STOP",
  "nextQuestion": "SeasonPreview có bỏ yêu cầu giữ object path không?",
  "mutationPerformed": false,
  "observedGraph": "NOT RUN",
  "propertyReadback": "NOT RUN",
  "ownerReview": "NOT RUN",
  "deletionAuthorized": false
}
```

Không tự đổi `observedGraph` thành “0 references” chỉ vì mảng expected của đề rỗng. Đó là hai trường có mục đích khác nhau.

Với ứng viên khác, dùng một bản ghi riêng thay vì gộp bốn quyết định vào một dòng “dọn material”. Kết quả sẽ dễ xét lại khi xuất hiện thêm một consumer.

### 9.2. Gói bằng chứng tối thiểu

- Danh sách package path của bốn ứng viên và asset đối chứng.
- Phiếu scope phiên bản, trạng thái đã lưu và các tùy chọn graph.
- Ảnh hoặc danh sách referencer/dependency cho từng root.
- Bằng chứng đọc trực tiếp hard slot, soft default và material Parent.
- Ma trận KEEP/STOP/QUARANTINE cùng lý do riêng từng hàng.
- Hợp đồng CS-RES-01 và câu hỏi chưa giải quyết.
- Nếu làm nhánh thay thế: bảng trước/sau, file thay đổi và đọc lại sau mở Editor.
- Một dòng ghi rõ chưa xóa asset và phần kiểm tra chưa chạy.

Chỉ chụp ảnh cần thiết; không cần kèm token, đường dẫn cá nhân hay tài liệu không liên quan để chứng minh một edge. Đối với dự án thật, ghi người nhận và mức chi tiết cần chia sẻ trước khi gửi gói nội dung.

### 9.3. Điều kiện hoàn thành bài

| Mã | Điều kiện | Bằng chứng đạt |
|---|---|---|
| CS-A1 | Nhận diện đúng ứng viên | Root khớp package path, không chỉ tên ngắn |
| CS-A2 | Đọc đúng chiều | Giải thích được consumer đi vào và parent đi ra của MI_Legacy |
| CS-A3 | Không bỏ consumer đang đóng | Chỉ đúng L_Archive và chỗ gán material của nó |
| CS-A4 | Không bỏ soft consumer | Đọc đúng kiểu và default LegacyPreview |
| CS-A5 | Hiểu giới hạn hiển thị | Có một lượt so sánh lọc hoặc depth, giữ nguyên asset |
| CS-A6 | Tách đồ thị khỏi nghĩa vụ bên ngoài | MI_Reserved không bị gộp cùng kết luận với MI_Orphan |
| CS-A7 | Quyết định đủ điều kiện | Ma trận khớp dữ kiện, không suy rộng toàn sản phẩm |
| CS-A8 | Không làm mất đầu vào | Tất cả ứng viên còn tồn tại ở baseline |
| CS-A9 | Báo cáo trung thực | Expected tách khỏi Observed; NOT RUN không được gọi PASS |

Bảng là tiêu chí nghiệm thu của bài thực hành, không phải chứng nhận đã kiểm định toàn bộ nội dung Unreal Engine.

### 9.4. Mẫu đối chiếu đầu-cuối trước khi ký kết quả

Dùng bảng sau làm chỉ mục của bộ bàn giao, không thay cho ảnh hay giá trị đọc lại. Các kết quả trong cột giữa là **kỳ vọng từ thiết kế ClearShelf**; cột cuối được giữ NOT RUN cho đến khi có bằng chứng thực tế. Mỗi hàng cần liên kết đến phiếu của đúng root, đúng mốc và đúng tùy chọn quan sát.

| Mốc và đầu vào | Khi thực hiện trong phạm vi bài, kết quả cần đối chiếu | Quan sát thực của tài liệu |
|---|---|---|
| CS-00, tám asset theo danh mục và các consumer đã lưu | Đọc lại hai slot, Parent của bốn instance và soft default; ghi phiên bản, scope, cấu hình graph và mốc dự án dùng chung | NOT RUN |
| CS-01, MI_Legacy là root | Xác nhận L_Archive hard và BP_StyleCatalog soft bằng cả graph lẫn property; ghi KEEP, không nhầm Parent đi ra là consumer | NOT RUN |
| CS-02, cùng root và asset không đổi | So từng lượt A–D; khác biệt hiển thị do tùy chọn được ghi riêng, không báo reference đã bị loại khỏi package | NOT RUN |
| CS-03, root M_PanelBase ở hai độ sâu | Giải thích chuỗi qua instance tới map/Blueprint; giữ material cha và không cộng số đường đi thành số asset duy nhất | NOT RUN |
| CS-04, hai phiếu MI_Reserved và MI_Orphan | Reserved có STOP vì CS-RES-01; Orphan chỉ QUARANTINE logic trong fixture; cả hai giữ nguyên đường dẫn và nội dung | NOT RUN |
| Nhánh thay thế tùy chọn trên bản thử riêng | Sau mở lại, hai consumer đều tới MI_Approved, đối chứng còn đúng và MI_Legacy vẫn tồn tại; không làm nhánh thì ghi “không thực hiện” | NOT RUN |

**Cổng dừng của bộ bàn giao:** nếu thiếu consumer mong đợi, chưa khám phá đủ nội dung hoặc không lưu được một consumer, ghi BLOCKED cho phép kiểm tương ứng và STOP đề xuất thay đổi bị ảnh hưởng. Không dùng kết quả kỳ vọng trong bảng để điền bù một quan sát thiếu, không tiếp tục bằng Force Delete hay Consolidate. Trở lại kiểm tra kiểu property, path, trạng thái lưu và scope; chỉ xét lại khi có bằng chứng trực tiếp giải thích sai khác. Dù mọi hàng có bằng chứng đạt trong fixture, kết quả vẫn là hồ sơ đánh giá có điều kiện và **không cấp quyền xóa nội dung sản phẩm**.

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Hệ quả thực tế | Cách sửa và điểm kiểm chứng |
|---|---|---|
| Chọn hai asset cùng lúc rồi không thấy consumer của một asset | Nhầm một chế độ xem nhiều root với phép kiểm từng ứng viên | Quay về một root, ghi path và kiểm từng trường hợp độc lập |
| Nhìn dependencies để trả lời “ai dùng asset này?” | Đưa material cha vào nhóm xóa trong khi nó còn phục vụ nhiều instance | Viết câu A dùng B, đối chiếu chiều và consumer đi vào |
| Chỉ nhìn map đang mở | Bỏ qua nội dung lưu trữ hoặc một tuyến không chạy trong lượt hiện tại | Đọc L_Archive đã lưu và property cụ thể; ghi rõ map nào đã kiểm |
| Tắt soft rồi gọi kết quả là kiểm kê đầy đủ | Bỏ sót danh mục LegacyPreview | Khôi phục soft, đọc đúng kiểu/target ở Blueprint và bổ sung phiếu scope |
| Depth quá ngắn nhưng kết luận không có chuỗi gián tiếp | Bỏ consumer của instance khi đánh giá material cha | Đi theo từng chuỗi cần chứng minh, so hai depth và lưu dữ kiện |
| Có giới hạn nhánh hoặc filter nhưng chỉ chụp phần nhìn thấy | Ảnh chứng minh ít hơn câu kết luận | Ghi tùy chọn, mở rộng phần còn lại có mục tiêu hoặc đánh dấu chưa kiểm hết |
| Thấy một đường dẫn dạng text rồi gọi đó là soft reference | Đánh đồng hợp đồng ngoài engine với property có kiểu | Phân loại nguồn chứng cứ: asset property, config/source hay tài liệu yêu cầu |
| Không thấy management nên bỏ qua câu hỏi Asset Manager | Bỏ một phạm vi chưa được kiểm tra, nhất là nội dung theo danh mục | Kiểm tra quy tắc có thực sự áp dụng; nếu chưa biết, giao câu hỏi thay vì đoán |
| Gọi material “unused” vì Blueprint chưa đặt vào level | Lẫn giữa quan hệ đã lưu và tuyến thực thi | Đọc property rồi viết hai kết luận riêng: có quan hệ, chưa kiểm chạy |
| Sửa một property trong phiên rồi quên Save | Báo cáo trước/sau không tái hiện khi mở lại | Ghi trạng thái dirty, lưu hợp lệ và đọc lại consumer sau mở lại |
| Xóa file uasset ngoài Editor để khỏi warning | Làm đứt liên kết và mất khả năng giải thích thay đổi | Dừng; giữ baseline. Không dùng filesystem để quản lý asset nội dung |
| Dùng Consolidate để thử thay một slot | Phạm vi thao tác rộng hơn kế hoạch và có thể xóa nguồn | Trong fixture, chuyển tường minh hai property trên bản thử, giữ nguồn |
| Coi memory reference là lời giải đầy đủ cho warning | Không phân biệt trạng thái phiên và consumer bền vững | Ghi loại reference, lưu công việc và xác minh lại theo phạm vi phù hợp |
| Xóa parent cùng instance vì “đi theo nhau” | Tác động các phong cách không thuộc đề xuất ban đầu | Giữ mỗi ứng viên một phiếu; đọc consumer của parent như một đánh giá riêng |

Khi kết quả khác dự đoán, trước hết hỏi “đầu vào hoặc phạm vi nào khác?”. Đừng bắt đầu bằng xóa cache, resave cả dự án hoặc đổi hàng loạt setting. Một thay đổi lớn có thể làm bạn mất cơ hội biết điều gì đã gây khác biệt.

## 11. Bài thực hành

Thực hiện suy luận trước khi mở đáp án. Mỗi bài dưới đây có dữ kiện riêng; không cộng quan hệ của chúng vào ClearShelf.

### Bài 1: đọc chiều và phạm vi ảnh hưởng

Cho ba quan hệ đã xác nhận:

```text
L_Showcase → MI_OldBlue
MI_OldBlue → M_SharedColor
MI_NewGold → M_SharedColor
```

Nhóm đề xuất loại bỏ `MI_OldBlue` vì tên chứa Old. Một thành viên muốn đưa cả `M_SharedColor` vào cùng đề xuất.

Yêu cầu:

1. Nêu consumer trực tiếp đã biết của từng ứng viên.
2. Giải thích vì sao hai đề xuất có phạm vi khác nhau.
3. Viết một kết luận KEEP/STOP/REPLACE/QUARANTINE phù hợp cho mỗi ứng viên tại thời điểm chưa có phương án thay.
4. Nêu một bằng chứng trực tiếp cần đọc ngoài ảnh đồ thị.

### Bài 2: âm tính do tùy chọn quan sát

Một phiếu khảo sát `/Game/Widgets/Icons/T_Star` ghi:

```text
Soft references: hidden
Hard references: visible
Collection filter: UI_Current
Referencer depth: 1
Graph screenshot: không có consumer nhìn thấy
```

Dữ kiện bổ sung: `DA_RewardCatalog` ở ngoài Collection UI_Current có một Soft Object Reference đã lưu tới `T_Star`.

Yêu cầu:

1. Viết vì sao ảnh không hỗ trợ kết luận “không ai dùng”.
2. Lập một lượt kiểm tra lại chỉ thay phạm vi quan sát, chưa sửa asset.
3. Viết hai kết luận riêng về quan hệ đã lưu và về việc icon có xuất hiện trên màn hình trong một phiên chạy hay không.

### Bài 3: kiểm tra thay thế chưa đủ

Một bản thử có:

```text
L_Gallery.Actor_A.MaterialSlot0 = MI_Copper
BP_Preview.DefaultPreview = soft MI_Copper
```

Kế hoạch đổi sang `MI_Bronze` đã được chấp nhận trong phạm vi bản thử. Người thực hiện chỉ đổi slot trong `L_Gallery`, lưu và chụp ảnh cảnh đẹp. Graph vẫn có soft referencer từ `BP_Preview` tới `MI_Copper`.

Yêu cầu:

1. Chỉ ra tiêu chí chưa đạt.
2. Lập bảng hai dòng trước/sau mục tiêu cho các chỗ gán.
3. Nêu kiểm tra sau mở lại Editor.
4. Giải thích vì sao chưa được xóa `MI_Copper` chỉ từ ảnh map.

### Bài 4: hai graph giống nhau, quyết định khác nhau

Hai ứng viên `MI_Autumn` và `MI_SandboxGray` chưa thấy consumer trong một phạm vi đã khảo sát đủ cho dự án thử. Cả hai vẫn tham chiếu cùng material cha.

Có bản ghi yêu cầu giữ object path của `MI_Autumn` cho một trình biên tập nội dung bên ngoài đến lần xét lại tới. Không có hợp đồng tương ứng cho `MI_SandboxGray`. Bài chưa kiểm tra dự án sản phẩm.

Yêu cầu:

1. Chọn trạng thái và việc tiếp theo cho từng ứng viên.
2. Giải thích vì sao tài liệu yêu cầu không được ghi thành một edge hard/soft của engine.
3. Nêu một cách cách ly logic mà không thay package path.
4. Viết giới hạn của kết luận đối với dự án sản phẩm.

### Bài 5: khoảng trống dữ liệu phải dẫn đến câu hỏi

Một ứng viên `/Game/Season/DA_PreviewTheme` có quan hệ quản lý với Primary Asset ID `Season:PreviewTheme`. Người đánh giá chưa biết quy tắc cook/chunk; một plugin nội dung bắt buộc của đích thử chưa được mount. Người đó muốn tắt hiển thị management, thấy graph gọn hơn rồi ghi QUARANTINE.

Yêu cầu:

1. Chọn quyết định hiện tại và lý do.
2. Viết ba câu hỏi có thể giao cho người phụ trách.
3. Nêu bằng chứng cần có trước khi thay đổi quyết định.
4. Giải thích vì sao không cần xóa ứng viên để giải quyết tình huống.

## 12. Đáp án gợi ý cho bài thực hành

<details>
<summary>Đáp án Bài 1–5; chỉ mở sau khi đã lập phiếu riêng</summary>

**Bài 1**

`MI_OldBlue` có consumer trực tiếp `L_Showcase`; `M_SharedColor` có hai consumer trực tiếp là hai instance. Loại bỏ material cha sẽ ảnh hưởng cả phong cách NewGold, không chỉ phong cách tên cũ. Tên Old không phủ định consumer đã xác nhận.

Tại thời điểm chưa có phương án thay, KEEP cho cả hai ứng viên là kết luận hợp lý. Có thể ghi STOP đối với đề xuất xóa chưa được giải thích, nhưng không gọi hai asset là ứng viên cách ly không người dùng.

Cần đọc ô material thực trên Actor trong L_Showcase và Parent của từng instance. Các giá trị này giải thích dữ kiện đã tạo ra chuỗi, không chỉ lặp lại một hình graph.

**Bài 2**

Ảnh đã loại soft và hạn chế Collection. Vì consumer được cung cấp nằm ngoài phạm vi đó, âm tính này không kiểm tra được dữ kiện cần phủ nhận.

Lượt kiểm tra lại: giữ root T_Star, ghi lại baseline; bỏ giới hạn Collection, bật soft, giữ các tùy chọn còn lại có chủ đích, Refresh sau khi dữ liệu đã lưu và khám phá hoàn tất. Đọc soft property trong DA_RewardCatalog để xác nhận target bằng path.

Kết luận thứ nhất: có một quan hệ soft đã lưu từ danh mục tới icon. Kết luận thứ hai: chưa có dữ kiện chứng minh icon đã hiển thị trong phiên chạy. Cần ca chọn phần thưởng và quan sát UI nếu muốn trả lời phần thực thi.

**Bài 3**

Chưa chuyển consumer soft. Ảnh map chứng minh rất hẹp và không thay cho bảng chuyển giao.

| Chỗ gán | Trước | Sau mục tiêu |
|---|---|---|
| L_Gallery/Actor_A slot 0 | MI_Copper | MI_Bronze |
| BP_Preview.DefaultPreview | Soft MI_Copper | Soft MI_Bronze |

Giữ kiểu soft, chỉ đổi default đúng target; lưu từng consumer hợp lệ. Sau mở lại, đọc cả hai property, Refresh graph và kiểm tra hành vi cần nghiệm thu trong bản thử. MI_Copper vẫn được giữ; không dùng việc thay một slot làm bằng chứng đã xét mọi consumer hay quyền xóa.

**Bài 4**

MI_Autumn: STOP đề xuất loại bỏ, tiếp tục giữ nguyên; hỏi người sở hữu về việc bỏ nghĩa vụ hoặc chuyển path theo một kế hoạch đã chấp nhận. MI_SandboxGray: QUARANTINE logic trong phạm vi dự án thử, không xóa.

Hợp đồng bên ngoài là một bằng chứng yêu cầu giữ tương thích, không tự được Unreal lưu thành reference của package. Có thể ghi danh sách/Collection để cách ly logic, giữ nguyên package path. Kết luận không áp dụng tự động cho dự án sản phẩm vì chưa kiểm tra người dùng, cấu hình và các nhánh của sản phẩm ấy.

**Bài 5**

STOP. Có quan hệ quản lý chưa giải thích và còn thiếu một phần nội dung đích; làm graph gọn không làm đầu vào đầy đủ hơn.

Ba câu hỏi cụ thể:

1. Primary Asset ID này được ai quản lý, bằng rule/label nào và phục vụ tuyến nội dung nào?
2. Plugin còn thiếu có package, danh mục hoặc logic tiêu thụ ứng viên không; môi trường nào tái hiện được?
3. Quy tắc cook/chunk và các đích cần giữ tương thích cho đợt thay đổi là gì?

Cần môi trường đúng phạm vi, giải thích quy tắc quản lý, xác minh consumer và ca kiểm chứng nội dung phù hợp. Giữ asset giúp điều tra có đối chứng; xóa nó không cung cấp câu trả lời cho bất kỳ câu hỏi còn thiếu nào.

</details>

## 13. Câu hỏi tự kiểm tra

1. Một asset chỉ có dependency đi ra material cha có đồng nghĩa đang được map sử dụng không? Vì sao?
2. Tại sao map chưa mở không đồng nghĩa với map không thể xuất hiện trong bằng chứng tham chiếu?
3. Soft reference đã lưu chứng minh điều gì và chưa chứng minh điều gì về runtime?
4. Một quan hệ management có nên được bỏ qua khi chưa biết quy tắc Asset Manager không?
5. Vì sao QUARANTINE trong bài giữ nguyên package path thay vì kéo sang folder mới?
6. Sau thay thế, đâu là khác biệt giữa “đã lưu một map” và “đã nghiệm thu toàn bộ người dùng thuộc kế hoạch”?
7. Vì sao zero consumer nhìn thấy và zero memory reference không phải một lời bảo đảm cho mọi tích hợp bên ngoài?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–7</summary>

1. **Không.** Dependency đi ra cho biết asset cần gì. Cần bằng chứng đi vào hoặc đọc property consumer để nói map nào sử dụng nó; đổi chiều câu nói là một lỗi suy luận.
2. Asset Registry lưu thông tin về cả asset chưa nạp. Cần dữ liệu được khám phá, trạng thái lưu và phạm vi đúng; không lấy world đang mở làm toàn bộ kho nội dung.
3. Nó chứng minh một property/quan hệ gián tiếp đã lưu tới target trong phạm vi xác nhận. Chưa chứng minh code đã nạp asset, màn hình đã render nó hay tuyến ấy đã qua kiểm thử.
4. **Không.** Quy tắc chưa biết là một câu hỏi còn thiếu; giữ STOP cho thay đổi có nguy cơ ảnh hưởng nó và giao việc xác minh cụ thể.
5. Move tạo thêm thay đổi đường dẫn và khả năng xuất hiện redirector. Cách ly logic giữ baseline ổn định, nên một quan hệ mới được phát hiện vẫn có thể được đối chiếu với cùng đầu vào.
6. Một map là một consumer. Nghiệm thu kế hoạch cần tất cả consumer đã liệt kê, đúng kiểu/target sau mở lại và hành vi liên quan; consumer soft, map khác hoặc quy tắc quản lý không được bỏ qua.
7. Kết quả chỉ nói về những nguồn đã được xét trong phạm vi và phiên tương ứng. Một loader ghép đường dẫn, một dự án tiêu thụ khác hoặc một yêu cầu giữ tương thích cần bằng chứng riêng; công cụ không suy được một hợp đồng chưa đưa vào hệ thống.

</details>

## 14. Checklist nghiệm thu

- [ ] Ghi đúng package path của từng ứng viên và đối chiếu với object path khi cần.
- [ ] Xác nhận đang đánh giá từng root, không nhầm kết quả nhiều lựa chọn thành tổng mọi consumer.
- [ ] Viết được một câu đúng chiều cho consumer đi vào và dependency đi ra.
- [ ] Ghi mốc lưu, phiên bản và phạm vi nội dung thực sự có trong môi trường.
- [ ] Ghi filter, Collection, loại reference, depth/breadth và phần graph chưa khảo sát.
- [ ] Đọc trực tiếp hard slot, soft default và Parent thay vì chỉ dựa vào hình.
- [ ] Xem xét quan hệ quản lý hoặc ghi lý do cụ thể vì sao không áp dụng.
- [ ] Không coi map đang đóng, soft chưa nạp hoặc asset chưa render là bằng chứng không người dùng.
- [ ] Tách dữ kiện ngoài graph thành yêu cầu/câu hỏi riêng, không gắn nhãn sai loại reference.
- [ ] Lập ma trận quyết định từng ứng viên, với bước tiếp theo và điều kiện xét lại.
- [ ] Giữ QUARANTINE là cách ly logic, không di chuyển hoặc đổi tên để giả vờ chưa có tác động.
- [ ] Nếu thử thay thế, chỉ đổi các property trong kế hoạch trên bản thử riêng và giữ nguồn.
- [ ] Đọc lại sau Save và mở lại; phần chưa chạy ghi NOT RUN, không gọi PASS.
- [ ] Giữ toàn bộ ứng viên và baseline; không xóa asset, không dùng Force Delete hoặc Consolidate trong bài.
- [ ] Nêu rõ kết luận chỉ áp dụng phạm vi đã kiểm, chưa phải quyền loại bỏ nội dung sản phẩm.

Một cuộc đánh giá tốt có thể kết thúc bằng “giữ ba asset và chờ một câu trả lời”. Nếu lý do, phạm vi và bằng chứng rõ ràng, đó là kết quả kỹ thuật đúng, không phải dọn dẹp thất bại.

## Tài liệu tham khảo

Các liên kết dưới đây trỏ tới bản tài liệu Epic UE 5.6 được dùng để đối chiếu. Khi thực hành với bản khác, chọn đúng phiên bản và xác nhận tên điều khiển; không sao chép một phím tắt hoặc ảnh giao diện như lời bảo đảm vĩnh viễn.

1. [Reference Viewer](https://dev.epicgames.com/documentation/en-us/unreal-engine/reference-viewer-in-unreal-engine?application_version=5.6): quan hệ có hướng, phạm vi graph và các tùy chọn quan sát.
2. [Referencing Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/referencing-assets-in-unreal-engine?application_version=5.6): hard, soft và cơ chế tìm/nạp asset.
3. [Asset Registry](https://dev.epicgames.com/documentation/en-us/unreal-engine/asset-registry-in-unreal-engine?application_version=5.6): metadata của asset chưa nạp và tiến trình khám phá.
4. [Asset Management](https://dev.epicgames.com/documentation/en-us/unreal-engine/asset-management-in-unreal-engine?application_version=5.6): Primary Asset, bundle và quản lý nội dung.
5. [Working with Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-assets-in-unreal-engine?application_version=5.6): package/object path, quản lý trong Editor và rủi ro loại bỏ asset.
6. [Redirectors](https://dev.epicgames.com/documentation/en-us/unreal-engine/asset-redirectors-in-unreal-engine?application_version=5.6): quan hệ từ đường dẫn cũ và yêu cầu cập nhật package.
7. [One File Per Actor](https://dev.epicgames.com/documentation/en-us/unreal-engine/one-file-per-actor-in-unreal-engine?application_version=5.6): external Actor package và phạm vi dữ liệu level.
8. [Creating and Using Material Instances](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-and-using-material-instances-in-unreal-engine?application_version=5.6): material cha, parameter và instance trong fixture.
9. [Blueprint Variables](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6): kiểu biến và đọc lại giá trị mặc định.
10. [Consolidating Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/consolidating-assets-in-unreal-engine?application_version=5.6): vì sao quy trình hợp nhất có tác động khác với thay hai property và giữ nguồn.
