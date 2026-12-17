# Sử dụng Outliner, Details và Content Browser để quản lý nội dung

> **Trọng tâm bài học:** tìm đúng đối tượng, hiểu mình đang sửa một bản đặt trong màn chơi hay một tài nguyên dùng chung, rồi kiểm tra thay đổi ở đúng nơi. **Nguyên tắc cốt lõi:** xác nhận danh tính, phạm vi ảnh hưởng và nơi lưu trước khi chỉnh; dùng một đối tượng đối chứng rồi mở lại nội dung để kiểm chứng. Một cảnh gọn gàng không chỉ dễ nhìn; nó giúp tránh sửa nhầm hàng chục đối tượng khi dự án lớn lên.

## Mục tiêu học tập

1. Phân biệt asset, Actor instance và Component khi đọc giao diện.
2. Tìm một Actor bằng nhãn, đưa nó vào thư mục Outliner và chọn đúng nó trước khi sửa.
3. Đọc Details theo ngữ cảnh, sửa có chủ đích và kiểm tra phạm vi ảnh hưởng.
4. Tìm asset bằng đường dẫn, loại và tên; phân biệt folder với Collection.
5. Thực hiện một lượt tổ chức nội dung có lưu, mở lại và đối chiếu kết quả.

## 1. Bối cảnh và phạm vi

Một phòng trưng bày trong game có hai khối mẫu giống nhau: bên trái màu xanh, bên phải màu cam. Người thiết kế muốn dời riêng khối bên phải, người làm mỹ thuật muốn tìm material của nó, còn người phụ trách nội dung muốn đổi chỗ lưu material mà không làm mất liên kết.

Ba yêu cầu tưởng gần nhau nhưng không bắt đầu ở cùng một bảng:

- **Outliner:** xác định khối nào đang nằm trong màn chơi.
- **Details:** đọc và sửa thuộc tính của đối tượng đang được chọn.
- **Content Browser:** tìm, tạo và tổ chức các asset của dự án.

Bài tập dùng thao tác giao diện Unreal Engine 5, không cần viết C++ hoặc Blueprint. Tên menu, vị trí nút và phím tắt có thể khác theo phiên bản, bố cục hoặc cấu hình cá nhân. Khi giao diện khác, tìm chức năng tương đương thay vì cố bấm theo tọa độ. Những kết quả bên dưới là tiêu chí để bạn kiểm tra trong Editor, không phải tuyên bố rằng dự án đã được chạy thử sẵn.

## 2. Mô hình tư duy: một nguồn tài nguyên, nhiều bản sử dụng

### 2.1. Asset không đồng nghĩa với vật đang thấy trong cảnh

**Asset** là nội dung có thể được dự án tham chiếu, chẳng hạn Static Mesh, Material, Texture, Blueprint hoặc Level. **Actor instance** là một đối tượng cụ thể được đặt hoặc sinh trong world. Hai Actor khác nhau có thể cùng sử dụng một Static Mesh.

Actor là đơn vị có thể đặt trong Level; trong cách dùng thông thường, các Component của nó đảm nhiệm hình ảnh, va chạm hoặc hành vi. Với Actor có Scene Component làm Root Component, Engine lấy Transform của Actor từ Component gốc này; không nên suy rằng mọi Actor đều tự chứa một Transform độc lập. Không phải mọi Component đều có vị trí riêng: Scene Component có Transform, còn Actor Component thuần chức năng thì không. Đây là lý do chọn Actor và chọn Component của nó có thể đưa bạn đến những thuộc tính khác nhau. [Tài liệu Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/actors-in-unreal-engine), [tài liệu Components](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine).

Hãy đọc ví dụ này như một sơ đồ khái niệm, không phải một danh sách file cần tạo:

```text
Một Static Mesh hình khối
    ├── được dùng bởi Actor Display_Block_Left
    │       ├── vị trí riêng
    │       └── material override màu xanh
    └── được dùng bởi Actor Display_Block_Right
            ├── vị trí riêng
            └── material override màu cam
```

Hai bản đặt không biến thành hai Static Mesh asset chỉ vì có hai dòng trong Outliner. Ngược lại, một mesh có trong Content Browser chưa chắc đã xuất hiện trong Level đang mở.

### 2.2. Ba bảng trả lời ba câu hỏi

| Bạn cần biết điều gì? | Bắt đầu ở đâu? | Dấu hiệu xác nhận |
|---|---|---|
| “Khối phía bên phải là dòng nào?” | Outliner hoặc Viewport | Nhãn Actor và vùng chọn khớp nhau |
| “Nó đang dùng material nào?” | Details của đúng Actor/mesh Component | Ô Materials chứa asset cần tìm |
| “Material đó nằm ở đâu?” | Content Browser | Đường dẫn và loại asset được nhìn thấy |
| “Đổi màu tất cả nơi dùng material này?” | Asset Editor của material | Bạn biết mình đang sửa tài nguyên dùng chung |
| “Chỉ đổi material của khối này?” | Details của một instance | Ô material override thay đổi trên đúng instance |
| “Tổ chức các Actor của phòng?” | Folder trong Outliner | Cây Actor được chia theo vai trò trong Level |
| “Tổ chức các material của tính năng?” | Folder trong Content Browser | Asset nằm trong không gian đường dẫn đã chọn |

Cách tự bảo vệ tốt nhất là nói thành câu trước khi sửa:

> “Tôi đang chọn Actor nào, sửa thuộc tính nào, và muốn những đối tượng nào thay đổi?”

Nếu không trả lời được đủ ba vế, hãy dừng thao tác thay vì thử một loạt checkbox.

### 2.3. Một vòng làm việc xuyên ba bảng

```mermaid
flowchart LR
    A["Xác định việc cần đổi"] --> B{"Đối tượng trong Level?"}
    B -->|Có| C["Tìm và chọn bằng Outliner"]
    C --> D["Xác nhận vùng chọn trong Viewport"]
    D --> E["Đọc Actor hoặc Component trong Details"]
    E --> F{"Cần kiểm tra asset nguồn?"}
    F -->|Có| G["Browse asset trong Content Browser"]
    B -->|Không| G
    G --> H["Đối chiếu tên, loại và đường dẫn"]
    H --> I["Sửa đúng phạm vi"]
    F -->|Không| I
    I --> J["Kiểm tra đối tượng cần đổi và đối chứng"]
    J --> K["Lưu đúng nội dung đã thay đổi"]
    K --> L["Mở lại và xác nhận"]
```

Nhánh đi qua Content Browser không có nghĩa là bắt buộc sửa asset. Có khi bạn chỉ cần đọc đường dẫn của nó để chắc rằng hai khối đang dùng chung mesh.

## 3. Outliner: quản lý những gì có trong màn chơi

### 3.1. Chọn bằng danh tính thay vì đoán bằng hình ảnh

Outliner biểu diễn cây Actor trong ngữ cảnh Level/world của Editor. Bạn có thể chọn, tìm theo tên hoặc loại và thay đổi cột hiển thị. Tìm kiếm làm hẹp danh sách; nó không tạo hoặc xóa Actor. Phím `F` có chức năng định vị vùng chọn tùy bảng đang nhận thao tác. Kéo một Actor lên một Actor khác trong Outliner có thể tạo quan hệ attachment, không chỉ đổi vị trí hiển thị. [Outliner của Unreal Engine](https://dev.epicgames.com/documentation/en-us/unreal-engine/outliner-in-unreal-engine).

Khi mới làm quen, dùng quy trình chậm nhưng rõ:

1. Bấm vào Outliner và xóa chuỗi tìm kiếm cũ.
2. Tìm một phần nhãn đủ đặc trưng, ví dụ `Display_Block_Right`.
3. Chọn đúng một dòng Actor.
4. Nhìn vùng chọn trong Viewport và tên ở đầu Details.
5. Chỉ sau đó mới sửa.

Nếu có nhiều kết quả gần giống nhau, đừng chọn theo “dòng đầu tiên”. Bổ sung thông tin bằng cột loại, vị trí trong folder và thuộc tính đang đọc. Một nhãn mô tả tốt có ích hơn tên tự sinh như `Cube17` khi phải bàn giao cảnh cho người khác.

**Nhãn Actor là cách gọi thuận tiện trong Editor, không nên coi là khóa định danh ổn định cho logic gameplay.** Bài này dùng nhãn để con người tìm đối tượng; không hướng dẫn tra cứu gameplay bằng tên hiển thị.

### 3.2. Folder là tổ chức; attachment là quan hệ không gian

Đây là khác biệt quan trọng nhất khi nhìn một cây Outliner:

| Hành động mong muốn | Cách tổ chức phù hợp | Điều cần tránh |
|---|---|---|
| Gom các đèn để dễ tìm | Folder `Lighting` | Attach mọi đèn vào một prop chỉ để cây ngắn hơn |
| Gom hai khối trưng bày | Folder `Exhibit` | Vô tình làm khối bên phải thành con của khối bên trái |
| Một vật phải đi theo một vật khác | Attachment có chủ đích | Nghĩ folder tự tạo hành vi di chuyển theo |
| Chỉ thu gọn danh sách | Thu gọn nhánh hoặc folder | Đổi cấu trúc gameplay để thay đổi cách nhìn danh sách |

Folder Outliner không phải folder của asset trên ổ đĩa. Đặt một Actor vào folder `Exhibit` không chuyển Static Mesh hoặc Material mà nó dùng sang một thư mục Content tương ứng.

Để kiểm tra mình vừa làm đúng:

- Sau khi gom folder, hai khối phải là hai mục độc lập trong folder đó.
- Không có thụt lề khiến một khối trở thành con của khối còn lại.
- Nếu vừa kéo nhầm, Undo ngay rồi thực hiện lại bằng lệnh chuyển folder của Editor.
- Đừng tiếp tục chỉnh Transform trước khi xác minh cấu trúc; nếu attachment đã đổi, cách hiểu tọa độ có thể khác.

Trong bài này, **không tạo attachment giữa hai khối trưng bày**. Chúng cần thay đổi vị trí độc lập.

### 3.3. Chọn nhiều phải đi cùng kiểm soát phạm vi

Chọn nhiều Actor phù hợp khi muốn gán cùng một thuộc tính cho một tập đã biết. Nó nguy hiểm khi bạn chỉ định sửa một bản đặt.

Trước mỗi thao tác hàng loạt:

1. Xem số lượng đối tượng đang được chọn.
2. Đọc các nhãn thay vì chỉ nhìn vùng outline màu.
3. Kiểm tra có chọn lẫn nền, đèn hoặc Player Start không.
4. Dự đoán chính xác thuộc tính nào sẽ bị ghi lên nhiều đối tượng.
5. Làm thử trên một nhóm nhỏ trong Level thử nghiệm.

Một trường thuộc tính thể hiện nhiều giá trị không có nghĩa dữ liệu bị lỗi. Nó có thể phản ánh rằng các đối tượng đang chọn vốn khác nhau. Nếu bạn gõ một giá trị mới, đó có thể là yêu cầu áp cùng giá trị cho toàn bộ tập chọn. Tài liệu Property Matrix cũng mô tả công cụ chuyên dụng để xem và chỉnh thuộc tính của nhiều đối tượng; ở bài này chưa cần dùng nó. [Property Matrix](https://dev.epicgames.com/documentation/en-us/unreal-engine/property-matrix-in-unreal-engine).

### 3.4. Mất một dòng không đồng nghĩa đã mất dữ liệu

Nếu tìm `Display` mà chỉ thấy một khối:

- Xóa tìm kiếm trước khi kết luận khối còn lại đã bị xóa.
- Mở các folder đang thu gọn.
- Kiểm tra world/Level đang làm việc có đúng không.
- Nếu dự án dùng World Partition hoặc cơ chế tải Level, phân biệt đối tượng chưa được tải với đối tượng không tồn tại.
- Không tạo bản thay thế ngay chỉ vì một bộ lọc đang che kết quả.

Tương tự, thao tác ẩn tạm trong Editor không phải bằng chứng rằng đối tượng đã bị loại khỏi game hoặc khỏi bản đóng gói. Luôn kiểm tra đúng thuộc tính và đúng chế độ khi mục tiêu liên quan đến runtime; bài này chỉ dùng ẩn hiện như hỗ trợ quan sát.

## 4. Details: đọc ngữ cảnh rồi mới đọc giá trị

### 4.1. Nhìn phần đầu bảng trước

Details trong Level Editor hiển thị các thuộc tính và công cụ phù hợp với vùng chọn, chẳng hạn Transform, mesh, material, rendering hoặc collision. Ô tìm kiếm chỉ lọc những thuộc tính đang hiển thị; thuộc tính có thể còn tồn tại nhưng bị bộ lọc che đi. Một số thuộc tính bị vô hiệu vì điều kiện chỉnh sửa chưa thỏa mãn. [Level Editor Details Panel](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-editor-details-panel-in-unreal-engine).

Thói quen cần luyện:

```text
Đúng Actor?
    → Đúng Actor hay đúng Component?
        → Đúng category?
            → Đúng tên thuộc tính?
                → Đúng giá trị và đơn vị?
```

Đừng suy rằng “Details đang hiện Transform” nên chắc chắn bạn đang sửa đúng đối tượng. Nhiều đối tượng đều có Transform. Danh tính vùng chọn phải được xác nhận riêng.

Nếu bản Editor có chức năng khóa Details, hãy kiểm tra trạng thái khóa khi bảng không theo vùng chọn mới. Khóa hữu ích khi đối chiếu, nhưng cũng dễ khiến bạn tưởng đang chỉnh Actor khác. Khi chưa có nhu cầu so sánh, để bảng theo vùng chọn bình thường.

### 4.2. Actor, Component và asset nguồn là ba phạm vi khác nhau

Xét Actor `Display_Block_Right` sử dụng một Static Mesh Component:

- Chọn Actor để xem thuộc tính của bản đặt và các Component liên quan.
- Chọn mesh Component nếu cần xác nhận ô Static Mesh, Materials hoặc thiết lập của Component đó.
- Mở Static Mesh asset bằng Asset Editor là chuyển sang sửa nguồn dùng chung, không còn chỉ đọc một bản đặt.
- Mở material asset cũng là chuyển sang tài nguyên có thể được nhiều nơi tham chiếu.

**Material override trên Component** là cách phù hợp để hai Actor dùng chung mesh nhưng có bề ngoài khác nhau. Nó không đồng nghĩa bạn đã thay material mặc định của mesh nguồn.

Một câu hỏi kiểm tra phạm vi rất hữu ích:

> “Nếu có thêm mười Actor dùng cùng asset này, tôi có muốn chúng đổi theo không?”

Nếu câu trả lời là “không”, tránh mở asset nguồn và sửa mặc định chỉ để giải quyết một trường hợp riêng trong Level.

### 4.3. Transform: một thay đổi nhỏ, kiểm tra cả trước và sau

Ví dụ, khối bên phải cần chuyển theo trục X từ `200` lên `300`. Hãy ghi:

| Thuộc tính | Trước | Sau mong muốn |
|---|---:|---:|
| Location X | 200 | 300 |
| Location Y | 0 | 0 |
| Location Z | 50 | 50 |

Đây là dữ kiện bài tập, không phải thông số tối ưu cho mọi cảnh. Các giá trị này được nhập trong ngữ cảnh hai Actor độc lập, không có parent do bài tạo.

Sau khi đổi:

1. Bấm sang một Actor khác rồi chọn lại khối bên phải.
2. Đọc lại đúng ba giá trị.
3. Chọn khối bên trái và xác nhận nó không bị dời.
4. Kiểm tra Viewport để phát hiện sai trục, sai tỷ lệ hoặc nhầm instance.
5. Lưu Level sau khi kết quả đúng.

Đừng dùng “nhìn có vẻ đúng” làm bằng chứng duy nhất. Một góc camera khác có thể che lỗi vị trí. Cũng đừng chỉ nhìn con số mà bỏ qua hình ảnh: bạn có thể đã nhập đúng con số cho sai đối tượng.

Khi có attachment, phải xác định đang đọc tọa độ tương đối hay tọa độ world. Với người mới, cách giảm nhầm trong bài này là giữ các Actor độc lập, không tự đưa thêm cấu trúc cha con.

### 4.4. Reset, Undo và lưu không thay thế nhau

Ba hành động giải quyết ba việc khác nhau:

| Hành động | Mục đích | Câu hỏi cần hỏi |
|---|---|---|
| Undo | Quay lại một thao tác gần đây trong phiên làm việc | “Thao tác vừa rồi có phải thứ tôi muốn hủy không?” |
| Reset về default | Đưa một thuộc tính về giá trị mặc định của nó | “Default hiện tại có phải giá trị trước khi tôi sửa không?” |
| Save | Ghi trạng thái hiện tại ra nội dung dự án | “Trạng thái hiện tại đã đúng chưa?” |

Default không nhất thiết là giá trị bạn đã có trước đó. Ví dụ, một Actor đã được đặt thủ công ở X = `200`; reset Transform không phải lời hứa đưa nó về đúng vị trí ấy.

Trong thử nghiệm, nên ghi giá trị gốc trước một thay đổi quan trọng. Trên dự án thật, dùng điểm phục hồi hoặc hệ quản lý phiên bản; đừng xem Undo là bản sao lưu lâu dài.

## 5. Content Browser: tổ chức tài nguyên có thể tái sử dụng

### 5.1. Đọc đường dẫn trước khi đọc thumbnail

Content Browser có khu vực nguồn thư mục, đường dẫn breadcrumb, ô tìm kiếm, bộ lọc và vùng asset. Chọn folder đặt phạm vi duyệt; loại và chuỗi tìm kiếm tiếp tục làm hẹp nội dung bạn nhìn thấy. Content Drawer là cách mở tạm để truy cập nội dung; có thể ghim/dock một Content Browser khi cần làm việc liên tục. [Content Browser Interface](https://dev.epicgames.com/documentation/en-us/unreal-engine/content-browser-interface-in-unreal-engine), [Unreal Editor Interface](https://dev.epicgames.com/documentation/unreal-engine/unreal-editor-interface).

Hai thumbnail giống nhau không có nghĩa hai asset giống hệt nhau. Trước khi dùng một asset, đọc:

- Tên asset.
- Loại asset.
- Folder hoặc đường dẫn.
- Mục đích trong bài hoặc tính năng.
- Tham chiếu liên quan nếu sắp di chuyển, thay thế hoặc xóa.

Ví dụ quy ước của bài:

```text
Content/
└── EditorLab/
    ├── Maps/
    │   └── L_ContentManagement
    └── Materials/
        ├── M_Display_Blue
        └── M_Display_Orange
```

`Content/EditorLab` ở giao diện dự án tương ứng không gian package `/Game/EditorLab` trong các đường dẫn Unreal dùng. Một object path có thể có thêm phần tên object sau dấu chấm, chẳng hạn `/Game/EditorLab/Materials/M_Display_Blue.M_Display_Blue`. Không nhầm đường dẫn này với đường dẫn tuyệt đối của hệ điều hành. [Asset paths và thao tác asset](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-assets-in-unreal-engine).

Trong bài, tiền tố `L_` và `M_` là quy ước giúp đọc nhanh loại nội dung, không phải điều kiện bắt buộc của Engine. Nhóm dự án có thể chọn quy ước khác nếu dùng nhất quán.

### 5.2. Tìm kiếm có trạng thái

Một asset không xuất hiện có thể do nhiều tầng giới hạn chồng lên nhau:

```text
Phạm vi folder hiện tại
    + Collection đang chọn, nếu có
    + loại asset đang lọc
    + chuỗi tìm kiếm
    + tùy chọn hiển thị nội dung
    = tập kết quả bạn đang nhìn
```

Ví dụ, bạn đang ở `EditorLab/Maps`, bật bộ lọc Material rồi tìm `Display`. Không có kết quả là điều dễ hiểu: bạn vừa yêu cầu tìm material ở nơi chỉ lưu map. Đây không phải dấu hiệu import thất bại.

Quy trình tìm lại nên cố định:

1. Xóa chuỗi tìm kiếm.
2. Tắt các filter không cần thiết.
3. Thoát Collection đang giới hạn nếu muốn tìm rộng hơn.
4. Chọn folder gốc đúng phạm vi.
5. Tìm tên ngắn, sau đó mới bổ sung lọc loại.
6. Khi đã thấy kết quả, đọc lại đường dẫn.

Đừng tạo một material mới trùng mục đích chỉ vì quên trạng thái filter. Bản sao vô tình khiến việc sửa chung và quản lý tham chiếu khó hơn về sau.

### 5.3. Folder và Collection giải quyết hai nhu cầu khác nhau

**Folder** trả lời “asset nằm ở đâu trong cấu trúc nội dung?”. **Collection** gom các tham chiếu tới asset để làm việc theo nhóm mà không cần di chuyển chúng vào chung một folder. Filter là điều kiện hiển thị, không phải một bản sao asset. Các filter theo loại trong Content Browser có thể được cộng thêm, nên bật cả Static Mesh và Material không đồng nghĩa yêu cầu một asset phải đồng thời thuộc hai loại. [Filters and Collections](https://dev.epicgames.com/documentation/en-us/unreal-engine/filters-and-collections-in-unreal-engine).

Trong phòng trưng bày, có thể có một Collection cá nhân tên `Review_Exhibit` chứa map và hai material. Lúc đó:

- Map vẫn nằm ở `Maps`.
- Material vẫn nằm ở `Materials`.
- Collection chỉ phục vụ việc tập hợp chúng để tìm nhanh.
- Trước khi chia sẻ cách tổ chức này với đồng đội, cần xác định Collection là local hay shared theo cấu hình dự án.

Không bắt buộc tạo Collection cho mọi nhóm nhỏ. Nếu một folder đã giải quyết tốt nhu cầu, thêm một lớp tổ chức có thể chỉ làm người mới khó nhớ mình đang ở đâu.

### 5.4. Từ Actor sang asset và quay lại câu hỏi ban đầu

Khi đang chọn khối bên phải:

1. Đọc ô Static Mesh trong Details để biết mesh nguồn.
2. Dùng chức năng Browse tới asset ở cạnh ô tham chiếu nếu có.
3. Xác nhận Content Browser đang chọn đúng asset, không phải chỉ mở một folder tương tự.
4. Quay về Details của khối bên phải.
5. Đọc ô Materials để biết material override của riêng Component.

Đường đi này giúp phân biệt hai vấn đề:

- “Hai khối có dùng cùng hình học không?”
- “Hai khối có dùng cùng material cuối cùng không?”

Dùng chung mesh không bắt buộc dùng chung màu. Ngược lại, hai mesh khác nhau vẫn có thể cùng dùng một material. Đừng suy ra phạm vi thay đổi chỉ từ hình dáng hoặc từ một ô tham chiếu duy nhất.

## 6. Đổi tên, chuyển folder và xóa: bảo toàn liên kết

### 6.1. Đổi nhãn Actor và đổi tên asset không phải cùng một việc

Đổi `Display_Block_Right` thành `Display_Block_Orange` là đổi cách gọi bản đặt trong Level. Đổi `M_Display_Orange` thành tên khác là đổi tên một tài nguyên có thể được nhiều nơi tham chiếu.

Khi giao việc cho người khác, hãy viết rõ:

- “Đổi nhãn Actor trong Level này”, hoặc
- “Đổi tên material asset ở đường dẫn này”.

Không dùng câu mơ hồ “đổi tên cái khối màu cam” nếu còn có thể hiểu thành đổi mesh, material hoặc Blueprint.

### 6.2. Thực hiện thao tác nội dung trong Editor

Đối với asset Unreal, thực hiện đổi tên, chuyển thư mục và xóa bằng công cụ quản lý nội dung trong Editor, không bằng cách kéo file `.uasset` trong File Explorer. Đọc cảnh báo tham chiếu trước khi đồng ý xóa; không dùng Force Delete chỉ để làm hộp thoại biến mất. [Working with Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-assets-in-unreal-engine).

Một lượt chuyển folder có kiểm soát gồm:

1. Xác định asset cần chuyển bằng tên, loại và đường dẫn cũ.
2. Ghi nhận nơi đang sử dụng quan trọng đối với tính năng.
3. Tạo/chọn folder đích rõ ràng.
4. Thực hiện Move trong Content Browser, không nhầm với Copy.
5. Lưu các nội dung được yêu cầu và xử lý lỗi nếu có.
6. Kiểm tra lại tham chiếu tại nơi sử dụng.
7. Mở lại Level hoặc asset liên quan để đối chiếu.

Copy có chủ đích là thao tác hợp lệ, nhưng nó không thay thế Move. Nếu mục tiêu là di chuyển một tài nguyên duy nhất mà bạn chọn Copy, bạn vừa tạo thêm một nguồn nội dung cần quản lý.

### 6.3. Redirector không phải một material dư thừa

Khi asset được đổi tên hoặc di chuyển, Unreal có thể để lại Redirector ở vị trí cũ để các package còn tham chiếu đường dẫn cũ tìm được đích mới. Công cụ Fixup cập nhật và lưu lại những package tham chiếu; chỉ khi xử lý được các tham chiếu, redirector mới được loại bỏ. Vì vậy, fixup có thể cần quyền ghi nhiều nội dung hơn asset đang chọn. [Asset Redirectors](https://dev.epicgames.com/documentation/en-us/unreal-engine/asset-redirectors-in-unreal-engine).

Nếu không thể lưu vì file bị khóa hoặc chưa có quyền ghi:

- Giữ nguyên thông tin lỗi.
- Không xóa redirector thủ công để ép cây folder trông sạch.
- Xác định package nào chưa ghi được.
- Hoàn tất điều kiện ghi hợp lệ rồi mới thực hiện lại.

Trong một nhóm dùng source control, việc đổi chỗ một material có thể kéo theo cập nhật các nội dung tham chiếu. Phạm vi thay đổi thực tế cần được xem xét trước khi gửi, không suy ra chỉ từ “tôi chỉ kéo một file”.

### 6.4. Reference Viewer là công cụ điều tra, không phải giấy phép xóa

Reference Viewer giúp xem asset nào tham chiếu asset đang xét và asset đang xét phụ thuộc vào những asset nào khác. Các mũi tên thể hiện hướng tham chiếu. Độ sâu và bộ lọc của đồ thị ảnh hưởng thông tin nhìn thấy. [Reference Viewer](https://dev.epicgames.com/documentation/en-us/unreal-engine/reference-viewer-in-unreal-engine).

Với material màu cam, các câu hỏi hữu ích là:

- Nó có được map đang làm sử dụng không?
- Có Blueprint hoặc mesh khác cùng tham chiếu không?
- Mình đang nhìn một tầng tham chiếu hay đã mở rộng đủ để hiểu thay đổi?
- Có cơ chế tải nội dung bằng tên/đường dẫn trong logic dự án cần kiểm tra riêng không?

Không kết luận “không ai dùng” chỉ vì một đồ thị đang bị giới hạn không hiện nút nào. Bài này không xây dựng quy trình xóa hàng loạt; nó luyện thói quen tìm hiểu tác động trước một thao tác khó phục hồi.

## 7. Sản phẩm mẫu: phòng trưng bày hai khối

Đây là tình huống học tập tự tạo cho bài. Nó không đòi hỏi asset thương mại hoặc plugin bổ sung.

### 7.1. Đầu vào và giới hạn

Chuẩn bị:

- Một project UE5 có thể ghi được.
- Một Level thử nghiệm riêng, không dùng bản duy nhất của Level đang sản xuất.
- Hai Cube từ nhóm Shapes của Place Actors.
- Hai Material đơn giản do bạn tạo trong project.
- Một nơi lưu ghi chép để đối chiếu trước và sau.

Không cần nhân vật, Niagara, hoạt ảnh hoặc hệ gameplay. Mục tiêu ở đây là đường đi giữa ba bảng, không phải chất lượng ánh sáng.

Trong bài, dùng hai Cube mặc định và để chúng cùng tham chiếu mesh hình khối sẵn có. Không sửa asset Engine gốc. Nếu dự án của bạn không có cùng hình khối hoặc cách hiển thị, dùng một Static Mesh đơn giản tương đương và ghi rõ nguồn thay thế. Không đánh đồng nguồn thay thế với đúng asset của ví dụ.

### 7.2. Tạo vùng nội dung riêng

Trong Content Browser, tạo:

```text
/Game/EditorLab/Maps
/Game/EditorLab/Materials
```

Tạo một Level thử nghiệm và lưu thành:

```text
/Game/EditorLab/Maps/L_ContentManagement
```

Nếu project template có sẵn nhiều Actor, hãy giữ chúng trong nhóm riêng hoặc chọn một Level thử nghiệm đơn giản hơn. Không xóa toàn bộ nội dung chưa hiểu chỉ để số lượng dòng Outliner giống ví dụ. Phần kiểm tra dưới đây chỉ đếm và đối chiếu **hai Actor mục tiêu**.

Việc đặt tên rõ từ đầu giúp bạn nhận ra đúng map khi mở lại. Tên `Untitled` hoặc một bản `NewMap2` chưa có đường dẫn ổn định làm bước kiểm tra sau lưu khó tin cậy hơn.

### 7.3. Tạo hai material kiểm thử tối giản

Tạo `M_Display_Blue` và `M_Display_Orange` trong folder Materials. Mỗi material chỉ cần một màu Base Color dễ phân biệt:

```text
M_Display_Blue:
    Constant3Vector màu xanh → Base Color

M_Display_Orange:
    Constant3Vector màu cam → Base Color
```

Mở Material Editor, thêm một Constant3Vector, đặt màu và nối đầu ra vào Base Color; Apply và Save. Đây là material tĩnh phục vụ nhận diện trong bài. Không cần tạo Material Instance hoặc xây dựng shader phức tạp.

Nếu bạn đã có một bộ material kiểm thử tương đương, có thể dùng nó nhưng phải ghi tên và đường dẫn thực tế. Đừng đặt tên “Blue” cho một material đang hiển thị màu cam, vì điều đó làm mất giá trị kiểm tra chéo.

Việc dùng hai material độc lập ở đây cố ý làm rõ phạm vi tham chiếu. Trong dự án thật, một material cha có tham số và các Material Instance có thể phù hợp hơn cho nhiều biến thể. [Creating and Using Material Instances](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-and-using-material-instances-in-unreal-engine).

### 7.4. Đặt và đặt nhãn hai Actor

Từ Place Actors, đặt hai Cube vào Level. Đổi nhãn chúng thành:

```text
Display_Block_Left
Display_Block_Right
```

Place Actors là một cách đưa Actor vào Level; kéo một Static Mesh từ Content Browser vào Viewport cũng có thể tạo một StaticMeshActor sử dụng mesh đó. Không phải mọi loại asset đều có cùng hành vi khi thả vào Viewport. [Placing Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/placing-actors-in-unreal-engine).

Nhập các giá trị sau trong Details khi mỗi Actor được chọn riêng:

| Actor | Location X | Location Y | Location Z | Rotation | Scale |
|---|---:|---:|---:|---|---|
| Display_Block_Left | -200 | 0 | 50 | 0, 0, 0 | 1, 1, 1 |
| Display_Block_Right | 200 | 0 | 50 | 0, 0, 0 | 1, 1, 1 |

Các tọa độ chỉ tạo khoảng cách dễ nhận biết; không phải yêu cầu vật lý của một game. Nếu Level có nền hoặc ánh sáng khác, điều chỉnh cách quan sát chứ chưa đổi dữ kiện hai Actor mục tiêu.

Lập bảng ghi nhận:

```text
Actor bên trái:
    Mesh reference: [chép đường dẫn đang thấy]
    Location: (-200, 0, 50)

Actor bên phải:
    Mesh reference: [chép đường dẫn đang thấy]
    Location: (200, 0, 50)

Kiểm tra: hai Mesh reference phải giống nhau.
```

Không điền bằng trí nhớ. Dùng thông tin thật trong Details và Content Browser.

### 7.5. Gom Outliner mà không tạo attachment

Tạo folder `Exhibit` trong Outliner, rồi đưa hai Actor mục tiêu vào đó bằng chức năng chuyển tới folder của Editor.

Kết quả mong muốn:

```text
Exhibit
├── Display_Block_Left
└── Display_Block_Right
```

Kết quả không mong muốn:

```text
Display_Block_Left
└── Display_Block_Right
```

Sau khi tổ chức, chọn lại từng Actor và xác nhận tọa độ vẫn như bảng. Đừng chỉ chụp cây đã thu gọn: ảnh đó không chứng minh Actor không bị attach nhầm.

### 7.6. Gán màu cho từng bản đặt

Chọn riêng `Display_Block_Left`. Trong Details của mesh Component, gán `M_Display_Blue` vào material slot phù hợp.

Chọn riêng `Display_Block_Right`. Gán `M_Display_Orange` vào cùng loại slot của nó.

Xác nhận ba điều:

1. Hai Actor vẫn có cùng mesh reference.
2. Material override của bên trái và bên phải khác nhau.
3. Bên trái giữ màu xanh khi bạn thay ô material của bên phải.

Dùng ô tham chiếu trong Details thay vì kéo material qua Viewport ở lần đầu. Mục tiêu là nhìn rõ bạn đang thay slot trên Component nào. Sau khi đã hiểu phạm vi, thao tác kéo thả có thể tiện hơn trong công việc hằng ngày.

Nếu cảnh quá tối để nhìn màu, dùng chế độ quan sát phù hợp hoặc bổ sung ánh sáng phục vụ kiểm tra. Không kết luận material reference sai chỉ dựa vào màu đang nhìn dưới một điều kiện chiếu sáng chưa rõ.

### 7.7. Sửa một đối tượng và giữ đối chứng

Tìm `Display_Block_Right` bằng Outliner. Chỉ chọn nó và đổi Location X từ `200` thành `300`.

Bảng đích:

| Đối tượng | Trước | Sau | Điều không được đổi |
|---|---|---|---|
| Khối bên phải | X = 200 | X = 300 | Y, Z, mesh reference và material cam |
| Khối bên trái | X = -200 | X = -200 | Mọi giá trị đã ghi nhận |

Khối bên trái là **đối chứng**: nó giúp bạn phát hiện chọn nhiều hoặc sửa asset chung ngoài ý muốn.

Nếu cả hai khối cùng bị dời, không vội sửa tay khối bên trái để che lỗi. Hãy Undo thao tác, xem lại số đối tượng chọn và cấu trúc attachment, rồi thực hiện lại. Cách sửa này tìm nguyên nhân thay vì chỉ chữa biểu hiện.

### 7.8. Tìm asset theo hai đường khác nhau

Lượt thứ nhất, xuất phát từ Actor:

1. Chọn khối bên phải trong Outliner.
2. Từ ô material trong Details, Browse đến asset màu cam.
3. Ghi đường dẫn tìm được.

Lượt thứ hai, xuất phát từ Content Browser:

1. Xóa search và filter cũ.
2. Chọn `EditorLab/Materials`.
3. Tìm `M_Display_Orange`.
4. So đường dẫn với lượt thứ nhất.

Hai lượt phải dẫn đến cùng asset. Nếu không, bạn đang nhìn một bản sao, nhầm slot hoặc đọc nhầm phạm vi.

Nếu dùng Collection `Review_Exhibit`, thêm map và hai material vào Collection này để luyện tập. Sau đó quay về Folder View để chứng minh đường dẫn gốc không đổi. Collection là phần mở rộng tùy chọn, không phải điều kiện phải có để hoàn thành cảnh.

### 7.9. Thử chuyển folder có kiểm soát

Tạo folder đích:

```text
/Game/EditorLab/Materials/Display
```

Chỉ chuyển `M_Display_Orange` vào folder này bằng Move trong Content Browser. Lưu các nội dung liên quan nếu Editor yêu cầu; đọc và xử lý lỗi ghi trước khi tiếp tục.

Đối chiếu:

| Mục | Trước | Sau mong muốn |
|---|---|---|
| Package path của material cam | /Game/EditorLab/Materials/M_Display_Orange | /Game/EditorLab/Materials/Display/M_Display_Orange |
| Nhãn Actor bên phải | Display_Block_Right | Không đổi |
| Material của khối bên phải | Material cam | Vẫn trỏ đúng asset sau chuyển |
| Mesh reference | Mesh khối đã ghi | Không đổi |
| Location X bên phải | 300 | 300 |

Nếu xuất hiện redirector tại vị trí cũ, dùng quy trình fixup của Editor khi các nội dung tham chiếu có thể được ghi. Không xóa file trên ổ đĩa và không tạo lại một material cùng tên ở vị trí cũ để “sửa nhanh”.

Thử nghiệm này không yêu cầu đổi tên cùng lúc. Mỗi lượt chỉ làm một loại thay đổi để khi kết quả sai, bạn biết cần kiểm tra bước nào.

### 7.10. Lưu, mở lại và bàn giao bằng chứng

Lưu Level và những asset đã thay đổi. Đảm bảo bạn có quyền ghi, không bỏ qua thông báo save thất bại.

Sau đó chuyển sang map khác rồi mở lại `L_ContentManagement` từ Content Browser. Nếu muốn kiểm tra một phiên mới, đóng/mở lại Editor sau khi mọi nội dung cần giữ đã được lưu.

Bộ bằng chứng tối thiểu:

- Ảnh Outliner mở folder Exhibit, thấy hai Actor ngang hàng.
- Ảnh Details của khối bên phải: X = 300 và material đúng.
- Ghi nhận khối bên trái vẫn X = -200, material xanh.
- Đường dẫn mesh dùng chung của hai Actor.
- Đường dẫn material cam sau khi chuyển.
- Ghi chú mọi lỗi save hoặc khác biệt giao diện chưa xử lý.

Đừng chụp hình rồi suy rằng save đã thành công. Bước mở lại mới giúp phát hiện trường hợp chỉ sửa trong bộ nhớ của phiên Editor.

### 7.11. Phiếu đầu ra tham chiếu

Sản phẩm bàn giao gồm map đã lưu, hai material, và phiếu đối chiếu. Phiếu dưới đây mô tả **trạng thái đích của ví dụ**, không phải nhật ký đã chạy trong Editor. Khi tự làm, đính kèm bằng chứng ở mục 7.10 và ghi riêng đường dẫn mesh thực đọc được; không biến một giá trị mong muốn thành kết quả đo.

```json
{
  "map": "/Game/EditorLab/Maps/L_ContentManagement",
  "outliner_folder": "Exhibit",
  "actors": [
    {
      "label": "Display_Block_Left",
      "location_cm": [-200, 0, 50],
      "rotation_deg": [0, 0, 0],
      "scale": [1, 1, 1],
      "material": "/Game/EditorLab/Materials/M_Display_Blue",
      "attached_to_other_actor": false
    },
    {
      "label": "Display_Block_Right",
      "location_cm": [300, 0, 50],
      "rotation_deg": [0, 0, 0],
      "scale": [1, 1, 1],
      "material": "/Game/EditorLab/Materials/Display/M_Display_Orange",
      "attached_to_other_actor": false
    }
  ],
  "required_checks": {
    "same_mesh_reference": true,
    "engine_source_asset_unchanged": true,
    "references_resolve_after_move": true,
    "state_persists_after_reopen": true
  }
}
```

Đây là phiếu dữ liệu phục vụ review, không phải định dạng import vào Unreal. Các đường dẫn map/material trong phiếu là package path của chính ví dụ. Chỉ nghiệm thu khi dữ liệu thực và bằng chứng đáp ứng đủ các điều kiện này; một cờ `true` trong phiếu mẫu tự nó không chứng minh thao tác đã thành công.

## 8. Tiêu chí hoàn thành và cách đánh giá

Bài thực hành đạt khi có đủ các kết quả sau:

| Tiêu chí | Đạt khi |
|---|---|
| Danh tính Actor | Tìm được chính xác hai nhãn và chọn đúng từng Actor |
| Cấu trúc Outliner | Hai Actor nằm trong Exhibit, không attach vào nhau |
| Nguồn hình học | Hai Actor cùng tham chiếu một mesh đã ghi rõ |
| Phạm vi material | Bên trái xanh, bên phải cam bằng tham chiếu đúng |
| Phạm vi Transform | Chỉ bên phải đổi X từ 200 lên 300 |
| Quản lý asset | Material cam nằm ở folder Display sau Move |
| Tính bền của dữ liệu | Mở lại map vẫn thấy trạng thái đúng |
| Tính minh bạch | Lỗi và phần chưa kiểm tra được ghi rõ, không giả là đã đạt |

Không chấm theo số folder tạo được hoặc số phím tắt nhớ thuộc. Một cấu trúc ít thư mục nhưng người khác tìm đúng nội dung vẫn tốt hơn cây nhiều tầng không có quy ước rõ.

Ba quyết định thiết kế trong sản phẩm mẫu có mục đích riêng:

1. **Một mesh, hai Actor độc lập:** giữ hình học chung nhưng biến đổi và material override riêng. Khối trái là đối chứng, nên khi sửa khối phải bạn có thể phát hiện chọn nhiều hoặc sửa nhầm nguồn chung; chỉ nhìn một khối sẽ không phân biệt được hai lỗi này.
2. **Folder Exhibit thay cho attachment, hai material riêng:** folder phục vụ tìm kiếm mà không tạo phụ thuộc chuyển động giữa hai khối. Material riêng giúp bài đầu tập trung vào phạm vi tham chiếu, chưa trộn thêm quan hệ kế thừa của Material Instance.
3. **Move một material rồi mở lại map:** chỉ di chuyển một nguồn giúp khoanh vùng lỗi đường dẫn. Kiểm tra tham chiếu ngay sau Move và mở lại sau Save là hai phép kiểm khác nhau: một phép kiểm liên kết, một phép kiểm dữ liệu đã ghi.

**Nhánh ngoại lệ: Move/fixup gặp package không ghi được.** Nếu thumbnail đã ở folder đích nhưng Editor báo không lưu được map hoặc package tham chiếu, kết quả chưa đạt. Ghi tên package và lỗi, giữ redirector còn cần thiết, dừng các lượt chuyển tiếp và không Force Delete. Khi đã có quyền ghi hợp lệ, hoàn tất lưu/fixup bằng Editor rồi mở lại map, đọc lại ô Materials và chạy lại toàn bộ tiêu chí liên quan; không chỉ đổi cờ nghiệm thu thành đạt. Nếu chưa khắc phục được, bàn giao phiếu ở trạng thái chưa nghiệm thu kèm lỗi cụ thể.

## 9. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân cần kiểm tra | Hệ quả nếu tiếp tục | Cách sửa cụ thể |
|---|---|---|---|
| Details không hiện gì | Chưa chọn đối tượng phù hợp | Không có ngữ cảnh để sửa; dễ bấm nhầm bảng khác | Chọn một Actor đã biết bằng Outliner, xác nhận tên ở đầu Details |
| Chọn Actor mới nhưng Details không đổi | Bảng bị khóa hoặc đang xem cửa sổ Details khác | Giá trị mới có thể được ghi lên Actor cũ | Đọc tiêu đề, bỏ khóa ở đúng bảng rồi chọn lại một Actor; xác nhận tên trước khi nhập |
| Không thấy Materials | Search Details còn chuỗi cũ, chọn sai Component hoặc sai loại đối tượng | Dễ sửa asset nguồn vì tưởng instance không có ô override | Xóa search; chọn đúng mesh Component và kiểm tra Materials trước khi mở asset |
| Sửa một khối nhưng cả hai đổi | Chọn nhiều hoặc sửa tài nguyên dùng chung | Mất trạng thái của đối tượng đối chứng | Undo thao tác vừa sai, chọn riêng một Actor và sửa ô override trên Component, không sửa mặc định của mesh |
| Khối con đi theo khối khác | Attachment không chủ đích do kéo vào Actor | Transform phụ thuộc cha, lệch bố cục khi cha di chuyển | Undo lần kéo nhầm; chuyển hai Actor vào folder Exhibit bằng lệnh folder rồi kiểm tra tọa độ và cây ngang hàng |
| Tìm không thấy material | Folder, Collection, filter hoặc search giới hạn | Tạo bản sao không cần thiết và chia tách nguồn sửa | Ghi phạm vi hiện tại, xóa search/filter, thoát Collection khi cần và tìm từ đúng folder gốc |
| Có hai material tên gần giống | Đã Copy hoặc tạo trùng | Chọn nhầm nguồn; sửa một bản không cập nhật nơi cần dùng | Đọc loại và package path; Browse từ ô Materials để xác nhận đúng asset trước khi sửa |
| Chuyển folder xong còn mục lạ ở nơi cũ | Có thể là redirector phục vụ package chưa cập nhật | Xóa tay có thể làm đứt tham chiếu cũ | Xác nhận loại; dùng Fixup trong Editor khi các package tham chiếu ghi được, không ép xóa |
| Save không giữ kết quả | Lưu sai nội dung, lỗi quyền ghi hoặc đang thao tác trong phiên Play | Mở lại map thấy trạng thái cũ và tưởng dữ liệu mất | Đọc lỗi Save, thoát Play, chọn đúng map/asset; lưu hợp lệ rồi mở lại để đối chiếu |
| Material đúng tên nhưng màu sai | Asset bên trong khác tên gọi, nhầm slot hoặc ánh sáng che màu | Kết luận sai tham chiếu và sửa nhầm nội dung | Browse từ đúng slot, mở asset kiểm tra màu thực, rồi kiểm tra bằng chế độ quan sát phù hợp |


Các dòng trong bảng là điểm bắt đầu điều tra, không phải chẩn đoán chắc chắn. Mỗi lần chỉ thay đổi một điều rồi kiểm tra lại để tránh làm mất dấu nguyên nhân.

### Những thói quen nên tránh

- Đặt tên `Final`, `Final2`, `ReallyFinal` mà không có quy ước mục đích.
- Di chuyển asset hàng loạt khi chưa biết nơi tham chiếu.
- Dùng Force Delete như thao tác dọn rác thông thường.
- Gộp folder Outliner với folder Content trong cách diễn đạt.
- Thử mọi checkbox khi một thuộc tính đang bị lọc khỏi Details.
- Dùng vẻ ngoài của một instance để suy ra cấu hình tất cả instance.
- Tiếp tục chỉnh khi chưa biết mình đang ở Editor world hay phiên Play.
- Xem một lần Save là đủ mà chưa nhìn thông báo lỗi và mở lại nội dung.

Trong dự án nhóm, hãy ưu tiên những thay đổi có thể giải thích: “di chuyển material cam sang nhóm Display, các nơi tham chiếu vẫn đúng” rõ ràng hơn “dọn lại asset cho gọn”.

## 10. Bài thực hành

### Bài 1: tìm đúng ba bảng

Một đồng đội báo: “Vật ở góc phòng sai màu, nhưng chưa biết tên”.

Hãy viết một quy trình tối đa tám bước để từ vật trong Viewport tìm ra:

- Nhãn Actor.
- Mesh reference.
- Material đang được dùng.
- Đường dẫn material trong Content Browser.

Không được đổi màu trước khi hoàn thành việc xác định này.

### Bài 2: sửa độc lập

Dùng một Level thử riêng có hai Actor độc lập `Display_Block_Left` ở (-200, 0, 50) và `Display_Block_Right` ở (200, 0, 50), Rotation bằng 0, Scale bằng 1. Chọn một mesh khối dùng chung và hai material xanh/cam của project; không cần hoàn thành sản phẩm mẫu trước. Tạo Actor thứ ba dùng cùng mesh, đặt nhãn `Display_Block_Center`, Location (0, 0, 50), Rotation bằng 0 và Scale bằng 1.

Yêu cầu:

- Chỉ Actor giữa dùng màu cam.
- Hai Actor còn lại dùng xanh.
- Cả ba vẫn dùng chung mesh.
- Đổi X của Actor giữa thành 100 không làm hai Actor còn lại di chuyển.

Hãy ghi một bảng trước/sau và nêu thao tác nào được làm ở Details, thao tác nào ở Content Browser.

### Bài 3: tự tạo và khôi phục lỗi tìm kiếm

Trong project thử, tạo hai folder `/Game/SearchLab/Materials` và `/Game/SearchLab/Maps`. Tạo một material tên `M_Search_Target` trong folder Materials. Sau đó chọn folder Maps, bật filter Material và tìm `Search_Target`; ghi lại cả tùy chọn tìm trong folder con của phiên Editor. Không xóa, di chuyển hay đổi tên asset để làm mất kết quả.

Ghi:

1. Trạng thái tìm kiếm ban đầu.
2. Vì sao không có kết quả.
3. Thứ tự xóa giới hạn.
4. Đường dẫn asset sau khi tìm lại.

Mục tiêu là giải thích được trạng thái giao diện, không phải thuộc một phím tắt.

### Bài 4: lựa chọn phạm vi tổ chức

Bạn cần:

- Gom các Actor đèn của map.
- Gom năm asset liên quan cho một lượt review.
- Đổi chỗ lưu material của tính năng.
- Làm một bộ phận đi theo Actor cha khi di chuyển.

Với từng yêu cầu, chọn folder Outliner, Collection, folder Content hoặc attachment. Giải thích vì sao các lựa chọn còn lại không thay thế được chức năng chính.

### Bài 5: đánh giá một kế hoạch dọn asset

Một kế hoạch đề xuất: đóng Editor, chuyển toàn bộ `.uasset` bằng File Explorer, mở lại rồi Force Delete mọi mục báo tham chiếu lỗi.

Hãy nêu ba rủi ro và viết lại thành kế hoạch tối đa tám bước, trong đó chỉ rõ điểm phục hồi trước khi đổi, cách xác định nơi tham chiếu và điều kiện dừng nếu lưu thất bại. Đầu ra là bản review bằng văn bản; không thực hiện kế hoạch sai trên dự án thật.

## 11. Câu hỏi tự kiểm tra

1. Có hai dòng Cube trong Outliner thì có chắc có hai Static Mesh asset không?
2. Đặt Actor vào folder Exhibit có đổi đường dẫn material của nó không?
3. Muốn đổi material chỉ cho một bản đặt, cần xác định phạm vi nào?
4. Tại sao một asset không xuất hiện trong Content Browser chưa đủ để kết luận nó bị mất?
5. Khác biệt giữa đổi nhãn Actor và đổi tên asset là gì?
6. Vì sao “Default” không nhất thiết là giá trị ngay trước lần sửa vừa rồi?
7. Khi Move một material, cần kiểm tra điều gì ngoài việc folder đích có thumbnail?
8. Bằng chứng nào cho thấy kết quả đã được lưu chứ không chỉ tồn tại trong phiên Editor?

<details>
<summary>Đáp án gợi ý: 8 câu tự kiểm tra</summary>

**Câu 1.** Không. Hai Actor có thể cùng tham chiếu một mesh; đọc ô Static Mesh của từng Actor để xác nhận.

**Câu 2.** Không. Folder Outliner tổ chức các Actor của cảnh. Đường dẫn asset thuộc cấu trúc nội dung quản lý trong Content Browser.

**Câu 3.** Xác định đúng Actor và mesh Component, rồi sửa material override phù hợp. Không vô tình mở mesh nguồn và thay mặc định dùng chung.

**Câu 4.** Folder, Collection, filter, chuỗi tìm kiếm hoặc tùy chọn hiển thị có thể đang giới hạn kết quả. Cần xóa các giới hạn và tìm lại ở đúng phạm vi.

**Câu 5.** Nhãn Actor phục vụ nhận diện một bản đặt trong Editor. Tên asset gắn với tài nguyên có đường dẫn và các tham chiếu; thay đổi nó có phạm vi quản lý nội dung khác.

**Câu 6.** Default là giá trị mặc định theo ngữ cảnh đối tượng/thuộc tính, không phải bản ghi lịch sử mọi lần chỉnh. Nếu cần quay về trạng thái trước, xem lại thao tác Undo hoặc giá trị gốc đã ghi.

**Câu 7.** Kiểm tra nơi sử dụng vẫn tham chiếu đúng, nội dung liên quan ghi được, redirector được xử lý đúng khi cần và kết quả vẫn đúng sau mở lại.

**Câu 8.** Lưu không có lỗi và mở lại đúng map/asset vẫn thấy dữ liệu mong muốn. Ảnh trước khi mở lại chỉ là bằng chứng trạng thái giao diện lúc đó.

</details>

<details>
<summary>Đáp án gợi ý: 5 bài thực hành</summary>

**Bài 1.** Chọn vật, xác nhận nhãn trong Outliner và đầu Details, đọc đúng Component, xem mesh và material slot, Browse tới material rồi chép đường dẫn. Chưa cần chỉnh bất cứ thuộc tính nào.

**Bài 2.** Bảng đích có Left X = -200/xanh, Center X = 100/cam, Right X = 200/xanh; Y = 0, Z = 50 cho cả ba. Mesh reference giống nhau, các Actor không attach vào nhau. Tìm hai material ở Content Browser rồi gán override và nhập Transform trên đúng instance trong Details. Nhìn từng hàng trước/sau và kiểm tra hai Actor đối chứng để phát hiện chọn nhiều; không sửa mesh nguồn để đạt ba màu theo instance.

**Bài 3.** Material không nằm trong Maps nên kết quả rỗng ở phạm vi đó là hợp lý. Bật Material không thể làm asset ở folder khác xuất hiện. Ghi search/filter/folder hiện tại, xóa search và filter để loại từng giới hạn, chọn `/Game/SearchLab/Materials` rồi tìm lại `M_Search_Target`; đường dẫn đích là `/Game/SearchLab/Materials/M_Search_Target`. Asset được tìm lại mà không cần tạo bản sao hay đổi dữ liệu.

**Bài 4.** Lần lượt: folder Outliner; Collection; folder Content với Move trong Editor; attachment có chủ đích. Một hình cây giống nhau không biến chúng thành cùng cơ chế.

**Bài 5.** Ba rủi ro là làm hỏng đường dẫn tham chiếu khi chuyển file ngoài Editor, đổi quá rộng khiến khó khoanh lỗi và mất nội dung do Force Delete. Một kế hoạch tám bước: (1) tạo điểm phục hồi; (2) ghi danh sách asset/đường dẫn; (3) xem nơi tham chiếu quan trọng; (4) chọn folder đích; (5) Move một nhóm nhỏ trong Editor; (6) lưu và dừng ngay nếu có lỗi ghi; (7) fixup khi mọi package liên quan ghi được; (8) mở lại map/asset, đối chiếu tham chiếu và xem phạm vi thay đổi trước khi chuyển nhóm sau. Không ép xóa để vượt qua một lỗi chưa giải thích được.

</details>

## 12. Checklist nghiệm thu

- [ ] Ghi được nhãn Actor, tên mesh Component và package path của asset nguồn thành ba thông tin phân biệt.
- [ ] Tìm từng Actor bằng Outliner và xác nhận cùng danh tính ở Viewport lẫn đầu Details trước khi sửa.
- [ ] Mở folder Exhibit và kiểm tra hai Actor ngang hàng, không attach vào nhau.
- [ ] Chọn riêng khối phải, đọc lại Location (300, 0, 50), Rotation bằng 0 và Scale bằng 1.
- [ ] Đối chiếu khối trái vẫn ở (-200, 0, 50), giữ material xanh và không bị sửa theo.
- [ ] Đọc ô Static Mesh của cả hai Actor và xác nhận cùng tham chiếu, không chỉnh asset Engine gốc.
- [ ] Xác nhận material override từng Component khác nhau, không nhầm với mặc định của mesh nguồn.
- [ ] Ghi folder, Collection, search và filter đã dùng khi tìm lại asset; đường dẫn thực khớp asset cần kiểm tra.
- [ ] Dùng Move trong Editor cho material cam, đối chiếu package path mới và ô Materials ở nơi sử dụng.
- [ ] Nếu có lỗi ghi hoặc fixup, giữ lỗi và redirector cần thiết, đánh dấu chưa đạt thay vì Force Delete.
- [ ] Lưu không báo lỗi, mở lại đúng map rồi xác nhận vị trí và tham chiếu vẫn khớp bảng đích.
- [ ] Bàn giao ảnh, đường dẫn và bảng trước/sau thực tế; tách rõ tiêu chí mong muốn khỏi phần chưa kiểm tra.

## 13. Tài liệu tham khảo

- [Outliner](https://dev.epicgames.com/documentation/en-us/unreal-engine/outliner-in-unreal-engine): tìm, chọn và đọc cây Actor.
- [Level Editor Details Panel](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-editor-details-panel-in-unreal-engine): thuộc tính, lọc và điều kiện chỉnh sửa.
- [Content Browser Interface](https://dev.epicgames.com/documentation/en-us/unreal-engine/content-browser-interface-in-unreal-engine): khu vực nguồn, đường dẫn và vùng asset.
- [Filters and Collections](https://dev.epicgames.com/documentation/en-us/unreal-engine/filters-and-collections-in-unreal-engine): phân biệt điều kiện hiển thị và tập hợp asset.
- [Working with Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-assets-in-unreal-engine): đường dẫn và các thao tác quản lý nội dung.
- [Asset Redirectors](https://dev.epicgames.com/documentation/en-us/unreal-engine/asset-redirectors-in-unreal-engine): hiểu và xử lý đường dẫn sau đổi tên/chuyển chỗ.
- [Reference Viewer](https://dev.epicgames.com/documentation/en-us/unreal-engine/reference-viewer-in-unreal-engine): điều tra quan hệ tham chiếu trước thay đổi.
