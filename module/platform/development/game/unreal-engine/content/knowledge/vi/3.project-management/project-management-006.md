# Đổi tên hoặc di chuyển asset và xử lý redirector

> **Trọng tâm bài học:** Đổi tên hoặc di chuyển một asset trong Editor mà vẫn bảo toàn danh tính của các bên sử dụng và dữ liệu sau lưu, mở lại. **Nguyên tắc cốt lõi:** Kiểm nguồn, đích và phạm vi package trước mỗi bước; chỉ chốt khi cả hai client đã được đối chiếu, không xóa redirector hay gán nguồn khác để che một lỗi chưa giải quyết.

## Mục tiêu học tập

Sau bài học, bạn cần làm được:

1. Ghi đúng đường dẫn package và đường dẫn object trước, sau một lần đổi tên hoặc di chuyển.
2. Dùng thao tác trong Content Browser, không xử lý từng file asset bằng trình quản lý tệp.
3. Nhận diện redirector và quyết định phạm vi Fixup dựa trên các package liên quan, khả năng lưu và bằng chứng.
4. Kiểm tra hai bên sử dụng cùng một asset mà không thay tham chiếu thủ công để che lỗi.
5. Dừng an toàn khi gặp xung đột tên hoặc không lưu được, rồi ghi phần chưa hoàn tất thay vì báo thành công.
6. Bàn giao bảng ánh xạ và kết quả mở lại, phân biệt rõ mong đợi với kết quả đã chạy.

## 1. Bối cảnh và điều kiện thực hành

Đổi tên asset không chỉ là sửa phần chữ dưới một thumbnail. Asset có danh tính theo đường dẫn và có thể đang được nhiều package sử dụng; một lượt sắp xếp nội dung cần giữ được các quan hệ đó sau khi lưu, đóng và mở lại dự án.

Bài này dùng một phòng thử nhỏ tên **MoveProbe**. Bạn đổi tên rồi di chuyển một Material do mình tạo, kiểm tra hai Material Instance đang phụ thuộc vào nó và phân biệt việc tìm thấy đích mới với việc đã xử lý xong các tham chiếu cũ. Mọi thao tác thử đều nằm trong dự án học tập hoặc bản sao riêng, không thực hiện trên tài nguyên đang được nhóm sản xuất sử dụng.

**Điều kiện đề xuất:** Unreal Engine 5.6, dự án Blueprint học tập không cần Starter Content, một Level đơn giản và quyền tạo/lưu asset trong vùng thử. Các tên lệnh trong bài đối chiếu tài liệu Epic của UE 5.6. Vị trí menu có thể khác giữa phiên bản hoặc cách tùy chỉnh giao diện; hãy xác nhận tên chức năng trên phiên bản thực tế trước khi bấm.

Bạn không cần C++, plugin riêng hay một trò chơi đã hoàn chỉnh. Bài không hướng dẫn đổi tên module, project, class C++ hoặc hàng loạt thư mục. Đây cũng không phải quy trình chuyển tài nguyên giữa hai dự án.

**Phân biệt bằng chứng:** các bảng đích, dãy đường dẫn và báo cáo mẫu dưới đây là thiết kế của bài thực hành, không phải kết quả tác giả đã chạy trong Unreal. Khi tự làm, điền kết quả thực tế; phần chưa thực hiện phải giữ `NOT RUN`.

## 2. Hiểu phần đang thay đổi

### 2.1. Tên hiển thị, package và object path

Theo [Working with Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-assets-in-unreal-engine?application_version=5.6), asset được nhận diện qua đường dẫn. Với Material trong bài:

```text
Package:
/Game/MoveProbe/Source/Materials/M_LightBase

Object:
/Game/MoveProbe/Source/Materials/M_LightBase.M_LightBase
```

Phần sau dấu chấm là tên object trong package; đừng ghép phần này tùy ý. Khi ghi biên bản, dùng **Copy Reference** hoặc đọc thông tin đường dẫn từ Editor, không đoán từ tên file. Chuỗi Copy Reference có thể kèm loại asset; giữ nguyên bản gốc làm bằng chứng rồi tách trường nếu cần.

Ba câu sau không có cùng ý nghĩa:

- “Actor bên trái đổi nhãn thành Stand_A”: đang nói về một instance trong Level.
- “Material được đổi tên thành M_DisplayBase”: đang nói về asset.
- “Material được đưa sang Shared/Materials”: đang nói về thay đổi vị trí asset trong cây nội dung.

Đổi nhãn Actor không giúp sửa đường dẫn của Material. Ngược lại, đổi tên Material không yêu cầu bạn đổi các nhãn Actor của phòng thử.

### 2.2. Redirector giải quyết vấn đề gì?

Một lần đổi tên hoặc di chuyển có thể để lại redirector tại địa chỉ cũ. Nó dẫn việc tìm asset từ địa chỉ đó tới đích mới, đặc biệt hữu ích cho package chưa được nạp. Fixup yêu cầu các tham chiếu liên quan được lưu lại theo đích hiện tại; chỉ khi xử lý được chúng mới có cơ sở loại bỏ redirector. Đây là cơ chế Epic mô tả trong [Asset Redirectors](https://dev.epicgames.com/documentation/en-us/unreal-engine/asset-redirectors-in-unreal-engine?application_version=5.6).

Trong mô hình ghi chép của MoveProbe, ta ký hiệu:

```text
Địa chỉ cũ O0  --redirect-->  Địa chỉ hiện tại O2
Bên sử dụng U              cần cuối cùng lưu tham chiếu thích hợp tới O2
```

Đây là sơ đồ giải thích, không phải cam kết rằng mọi phiên Editor đều giữ đúng một redirector nhìn thấy được. Package đã nạp, các thao tác lưu và xử lý của phiên bản thực tế có thể làm trạng thái quan sát khác nhau. Hãy ghi thứ có thật, không tạo thêm lỗi chỉ để ép ảnh chụp giống bài.

### 2.3. Fixup không phải công cụ sửa mọi lỗi

Dùng bảng phân loại sau để quyết định việc cần làm:

| Hiện tượng | Câu hỏi đầu tiên | Điều không nên suy ra |
|---|---|---|
| Địa chỉ cũ chứa redirector, đích mới đúng | Những bên sử dụng đã được cập nhật và lưu chưa? | “Tệp nhỏ thì xóa tay được” |
| Đích mới có asset khác cùng tên | Có xung đột danh tính tại đích không? | “Fixup sẽ chọn hộ asset cần giữ” |
| Một Material Instance mất Parent | Đích và chuỗi tham chiếu nào đang được đọc? | “Gán đại một Material cùng màu là đã sửa” |
| Màu trong cảnh khác mong đợi | Override, material slot, ánh sáng và Parent có đúng không? | “Chắc chắn đường dẫn hỏng” |
| Một package không lưu được | Lỗi ghi, quyền sở hữu hoặc trạng thái source control là gì? | “Ảnh đẹp trong phiên hiện tại chứng minh đã lưu” |
| Đổi tên class hoặc property C++ | Có thay đổi tên phản chiếu và tương thích dữ liệu không? | “Redirector asset trong Content Browser bao phủ mọi loại đổi tên” |

Epic có cơ chế [Core Redirects](https://dev.epicgames.com/documentation/en-us/unreal-engine/core-redirects-in-unreal-engine?application_version=5.6) dành cho các dạng ánh xạ tên ở mức khác. Không thêm cấu hình Core Redirects để chữa thử một lỗi Move đơn giản của bài này.

## 3. Chọn thao tác đúng trong Editor

### 3.1. Rename, Move và Copy

Tài liệu [Working with Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-assets-in-unreal-engine?application_version=5.6) mô tả Rename trong menu asset, còn kéo asset tới folder sẽ cho lựa chọn như **Move Here** hoặc **Copy Here**.

Trong bài, yêu cầu là giữ một nguồn Material và đổi địa chỉ của nó. Vì vậy:

- Dùng Rename cho lượt đổi tên.
- Dùng Move Here cho lượt chuyển folder.
- Không dùng Copy Here rồi giữ cả nguồn lẫn bản sao để giả lập Move.
- Không dùng Replace References hoặc gán lại Parent như một bước mặc định của quy trình.
- Không thực hiện thao tác tương đương trên riêng file `.uasset` bằng Explorer/Finder.

Copy có thể phù hợp với một mục tiêu khác, nhưng nó làm thay đổi bài toán kiểm chứng: lúc đó bạn phải quản lý hai asset riêng. Chỉ có cùng tên hoặc cùng màu không chứng minh hai tài nguyên là một.

### 3.2. Giới hạn phạm vi trước khi bấm

Trước mỗi thao tác, ghi một câu như sau:

> Tôi chỉ chuyển Material ở package O1 sang folder đích đã kiểm tra, giữ nguyên hai Material Instance và các override của chúng.

Sau đó kiểm tra:

1. Selection chỉ có đúng Material cần chuyển, không phải cả folder.
2. Tên, loại và đường dẫn khớp bảng chuẩn.
3. Folder đích nằm trong vùng thử.
4. Không có asset khác chiếm danh tính đích.
5. Không có thay đổi ngoài bài đang chờ lưu mà bạn chưa hiểu.
6. Có một điểm quay lại đã kiểm chứng.

Một lượt thay đổi nhỏ dễ được đối chiếu hơn việc đổi tên cả cây rồi tìm xem chỗ nào mất liên kết.

### 3.3. Quyền ghi là một điều kiện, không phải chi tiết phụ

Khi source control được dùng, hãy đọc trạng thái và sử dụng cơ chế checkout được nhóm cho phép. Checkout, lưu vào ổ đĩa và submit là ba việc khác nhau; lưu thành công trên máy không có nghĩa là cả nhóm đã nhận thay đổi. [Source Control Inside Unreal Editor](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-source-control-in-the-unreal-editor?application_version=5.6) mô tả các thao tác này và các trạng thái như file đang do người khác checkout.

Trong bài học, nếu không có quyền ghi một bên sử dụng, hãy giữ lại thông báo và dừng ở điểm an toàn. Không bỏ khóa của người khác, không bật Make Writable để vượt qua một quyền sở hữu chưa được giải quyết và không báo đã hoàn tất vì Material mới mở được.

## 4. Sản phẩm mẫu: xây bộ dữ liệu thử MoveProbe

### 4.1. Cây nội dung

Tạo trong dự án học tập riêng:

```text
/Game/MoveProbe/
├── Source/
│   └── Materials/
│       └── M_LightBase
├── Consumers/
│   ├── MI_Stand_A
│   └── MI_Stand_B
├── Shared/
│   └── Materials/
└── Maps/
    ├── L_Review
    └── L_Neutral
```

Hai package tiêu thụ bắt buộc là `MI_Stand_A` và `MI_Stand_B`. Level giúp quan sát chúng, nhưng danh sách này không được dùng như bằng chứng rằng trong một dự án bất kỳ chỉ tồn tại đúng hai bên sử dụng.

Bảng tên chuẩn của ca:

| Vai trò | Package ở mốc ban đầu |
|---|---|
| Nguồn cần đổi tên và chuyển | `/Game/MoveProbe/Source/Materials/M_LightBase` |
| Bên dùng A | `/Game/MoveProbe/Consumers/MI_Stand_A` |
| Bên dùng B | `/Game/MoveProbe/Consumers/MI_Stand_B` |
| Cảnh đối chiếu | `/Game/MoveProbe/Maps/L_Review` |
| Cảnh trung tính | `/Game/MoveProbe/Maps/L_Neutral` |

### 4.2. Tạo Material và hai biến thể

Recipe này sử dụng cơ chế parameter và Material Instance được mô tả tại [Creating and Using Material Instances](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-and-using-material-instances-in-unreal-engine?application_version=5.6):

1. Trong `Source/Materials`, tạo Material `M_LightBase`.
2. Thêm Vector Parameter tên `Tint`, nối vào Base Color; giá trị mặc định RGBA là `(0.7, 0.7, 0.7, 1)`. Giữ vật liệu Surface/Opaque/Default Lit.
3. Apply và lưu. Không có texture hay material function riêng trong fixture tối thiểu.
4. Tạo hai Material Instance từ Material này; đặt ở `Consumers` với đúng tên bảng.
5. Bật override `Tint` của A thành `(1, 0.2, 0.02, 1)`; B thành `(0.02, 0.5, 1, 1)`. Ghi giá trị số khi đọc lại, không chỉ chụp bảng màu.
6. Lưu từng instance; đọc Parent để xác nhận cùng trỏ về nguồn ban đầu.

Hai màu là dữ liệu kiểm thử tự chọn. Không đặt ngưỡng pixel theo chúng: ánh sáng, phơi sáng, chế độ xem và color management có thể làm ảnh khác nhau. Chúng giúp nhận ra hai biến thể đã bị đánh tráo, còn Parent và các số override mới là phần cần đối chiếu trực tiếp.

### 4.3. Tạo cảnh kiểm tra

Tạo Level đơn giản trong dự án thử, có ánh sáng đủ quan sát và lưu thành `L_Review`. Đặt hai Cube từ công cụ của Editor, không chỉnh asset Cube nguồn.

| Actor label | Location X, Y, Z (cm) | Rotation | Scale | Material override |
|---|---|---|---|---|
| `Stand_A` | `(-150, 0, 50)` | `(0, 0, 0)` | `(1, 1, 1)` | `MI_Stand_A` |
| `Stand_B` | `(150, 0, 50)` | `(0, 0, 0)` | `(1, 1, 1)` | `MI_Stand_B` |

Các giá trị vị trí chỉ để khung ảnh dễ so sánh. Nếu nguồn Cube không có kích thước hoặc pivot như bạn nghĩ, điều chỉnh cảnh học tập rồi ghi lại mốc; đó không phải lý do đổi Material.

Tạo thêm một Level trống, lưu thành `L_Neutral`. Cảnh này không có hai Stand và không chủ động tham chiếu Material của bài. Nó phục vụ việc chuyển khỏi cảnh review và đóng các asset editor trước một lượt quan sát mới.

Đảm bảo các tên trong vùng thử chưa tồn tại. Nếu đã có bài cũ, chọn một dự án thử mới hoặc một bộ tên mới được ghi đồng bộ trong toàn bộ biên bản; không ghi đè bài cũ để “chuẩn bị” bài này.

### 4.4. Ghi mốc R0

Ở `L_Review`:

- Chọn Stand_A, đọc material slot và Browse tới đúng `MI_Stand_A`.
- Làm tương tự với Stand_B.
- Mở từng instance, chép Parent và `Tint` sau override.
- Lưu các thay đổi có chủ đích, xác nhận không còn lỗi ghi.
- Đóng các editor tài nguyên, mở `L_Neutral`, lưu nếu có thay đổi hợp lệ.
- Đóng dự án thử và tạo điểm phục hồi của **toàn bộ dự án**, hoặc dùng revision nguồn phù hợp nếu đã có quy trình version control.

Việc bảo toàn toàn dự án ở trạng thái đóng khác với việc kéo riêng một file asset đang sống sang folder khác. Ghi cách tạo, đường dẫn bản bảo toàn và cách bạn đã xác nhận mở lại được. Không chỉ đặt một thư mục tên “backup” rồi bỏ qua kiểm tra.

Bắt đầu lượt thử chính từ một bản riêng của R0. Giữ R0 nguyên trạng để còn so sánh.

## 5. Lập ánh xạ và bộ bằng chứng

### 5.1. Ba địa chỉ của cùng nguồn

Đặt ba mã để bớt nhầm khi đọc bảng:

```text
O0 = /Game/MoveProbe/Source/Materials/M_LightBase.M_LightBase

O1 = /Game/MoveProbe/Source/Materials/M_DisplayBase.M_DisplayBase

O2 = /Game/MoveProbe/Shared/Materials/M_DisplayBase.M_DisplayBase
```

Ràng buộc của ca:

- R0: hai instance có Parent là nguồn tại O0.
- R1: đổi tên nguồn; tên Material chính là `M_DisplayBase`, vẫn trong folder Source.
- R2: chuyển chính nguồn đó sang Shared/Materials.
- R3: xử lý redirector quan sát được, lưu và kiểm chứng qua phiên mở lại.
- Đường dẫn package của hai instance không đổi trong cả lượt chính.

Không thực hiện R1 và R2 cùng một thao tác hàng loạt. Ta muốn biết lỗi xuất hiện ở bước nào.

### 5.2. Phiếu thu bằng chứng

Chuẩn bị bảng bên ngoài nội dung asset, chẳng hạn ghi trong tài liệu cá nhân:

| Mốc | Nguồn hiện tại | Parent A đọc lại | Parent B đọc lại | Redirector quan sát | Kết quả lưu |
|---|---|---|---|---|---|
| R0 | O0 | O0 | O0 | Ghi thực tế | Chưa điền |
| R1 | O1 | Ghi thực tế | Ghi thực tế | Ghi thực tế | Chưa điền |
| R2 | O2 | Ghi thực tế | Ghi thực tế | Ghi thực tế | Chưa điền |
| R3 sau mở lại | O2 | O2 theo điều kiện đạt | O2 theo điều kiện đạt | Không còn mục chưa giải quyết trong phạm vi đã nhận | Chưa điền |

Một giá trị Parent đang được Editor giải quyết tới đích mới không đủ chứng minh package trên đĩa đã được lưu theo địa chỉ mới. Vì vậy bảng cần cả kết quả lưu và kiểm tra sau mở lại.

Nếu muốn ghi object path dưới dạng chuỗi có loại asset, giữ cùng một cách ghi giữa các mốc. Không so sánh hai chuỗi chỉ bằng đoạn tên cuối rồi bỏ qua folder.

### 5.3. Quan sát quan hệ có hướng

Mở Reference Viewer từ Material nguồn hoặc từng Material Instance. Quan hệ cần hiểu trong fixture là:

```text
MI_Stand_A  -->  Material nguồn
MI_Stand_B  -->  Material nguồn
L_Review   -->  các tài nguyên mà cảnh sử dụng
```

Mũi tên thể hiện bên sử dụng tới bên được tham chiếu. [Reference Viewer](https://dev.epicgames.com/documentation/en-us/unreal-engine/reference-viewer-in-unreal-engine?application_version=5.6) cho phép thay độ sâu, giới hạn bề rộng và lọc nội dung hiển thị. Ghi các giới hạn ấy cạnh ảnh; một hình đã lọc không phải kiểm kê toàn dự án.

Không dựa vào vị trí trái/phải của hai thumbnail để diễn đạt quan hệ trong báo cáo. Viết đường dẫn cụ thể, hướng và loại điều bạn thực sự xác minh.

## 6. Lượt R1: đổi tên, chưa di chuyển

Thực hiện trên bản thử từ R0, ngoài chế độ Play/Simulate.

1. Mở Content Browser và chọn package nguồn của R0.
2. Chép lại Reference, đọc loại asset. Dừng nếu selection không đúng Material.
3. Chọn Rename trong menu và nhập `M_DisplayBase`.
4. Đọc thông báo trước khi xác nhận; nếu có xung đột hoặc yêu cầu ngoài phạm vi, hủy thay vì chọn thay thế.
5. Xác nhận Material chính nằm tại O1. Chép Reference từ chính asset đó.
6. Mở hai Material Instance, ghi Parent thực tế và hai `Tint`.
7. Lưu các package đã thay đổi trong lượt, đọc kết quả; ghi lỗi nguyên văn nếu có.
8. Mở `L_Review`, xác nhận material slot vẫn dùng đúng A và B, không gán lại cho “giống màu cũ”.
9. Ghi ảnh và dòng R1 trong biên bản. Nếu muốn chạy nhánh xung đột F1, đóng dự án đúng cách rồi bảo toàn thêm một checkpoint toàn dự án ở R1; mở lại bản thử chính để tiếp tục R2, không trộn F1 vào đó.

Nếu chưa thể lưu đủ, dừng trước R2. Việc tiếp tục chuyển folder làm tăng số trạng thái cần giải thích, trong khi kết quả R1 chưa có mốc đáng tin.

**Không cần ép có redirector ở một thời điểm cố định.** Nếu đã không còn mục cũ sau thao tác hợp lệ, ghi quan sát đó, cách lọc và việc đã lưu. Không đổi qua đổi lại nhiều lần để tạo thêm dấu vết.

### Vì sao không dùng cùng lúc một sửa màu?

Nếu bạn đồng thời đổi đường dẫn và sửa `Tint`, một ảnh khác màu có hai nguyên nhân khả dĩ. Lượt này chỉ đổi danh tính đường dẫn; tham số, mesh, vị trí và vật liệu override của hai Stand phải giữ mốc. Điều đó làm dấu hiệu sai dễ đọc hơn.

## 7. Lượt R2: chuyển chính asset đã đổi tên

1. Xác nhận R1 đã lưu hợp lệ; chọn chính Material tại O1.
2. Mở folder đích `/Game/MoveProbe/Shared/Materials`, kiểm tra chưa có `M_DisplayBase` khác.
3. Quay lại selection nguồn, kéo Material tới folder đích trong Content Browser.
4. Đọc folder trong hộp lựa chọn, chọn **Move Here**.
5. Đọc Reference tại đích: phải là O2, không phải một bản cùng tên ở vùng khác.
6. Kiểm tra hai instance vẫn ở đường dẫn Consumers ban đầu.
7. Đọc Parent và `Tint`, đối chiếu hai material slot tại `L_Review`.
8. Lưu phần thay đổi và ghi kết quả R2.

Nếu chọn nhầm Copy Here và xuất hiện hai Material, **dừng**. Đừng âm thầm tiếp tục rồi chỉnh Parent của từng instance, vì lúc đó bạn đã chuyển sang một bài refactor nguồn khác. Ghi thao tác nhầm và trở lại một bản thử sạch của mốc trước bằng quy trình phục hồi đã chuẩn bị.

Tại R2, một thumbnail đúng tên không phải điều kiện đủ. Bộ câu hỏi vẫn là: đúng package chưa, đúng các bên dùng chưa, giữ giá trị chưa, ghi xuống đĩa được chưa?

### Một sơ đồ điều khiển lượt thay đổi

```mermaid
flowchart TD
    A["Chọn bản thử từ mốc đã kiểm"] --> B["Ghi nguồn và các bên dùng"]
    B --> C{"Đúng selection và đích trống?"}
    C -- "Không" --> D["Hủy thao tác và ghi điều kiện chặn"]
    C -- "Có" --> E["Rename một nguồn"]
    E --> F{"Lưu và đọc R1 hợp lệ?"}
    F -- "Không" --> D
    F -- "Có" --> G["Move nguồn tới đích đã ghi"]
    G --> H["Quan sát redirector và package liên quan"]
    H --> I{"Có thể lưu đủ phạm vi xử lý?"}
    I -- "Không" --> J["Giữ redirector và bảo toàn bằng chứng"]
    I -- "Có" --> K["Fixup trong phạm vi đã kiểm"]
    K --> L["Lưu, đóng và mở lại"]
    L --> M{"Parent, override và đường dẫn khớp?"}
    M -- "Không" --> N["Khoanh vùng và thử lại từ mốc"]
    M -- "Có" --> O["Chốt bảng kết quả thực tế"]
```

Sơ đồ là quy trình của ca học tập, không phải cấu trúc nội bộ của engine.

## 8. Lượt R3: tìm và xử lý redirector trong phạm vi rõ ràng

### 8.1. Tìm đúng loại, không chỉ tìm tên

Bật hiển thị Redirector trong Content Browser. Ở tài liệu UE 5.6, Show Redirectors cho phép thấy chúng cùng các loại khác, còn bộ lọc Redirectors dùng để xem riêng loại này. Tìm trong các folder nguồn đã tác động và ghi cả folder lẫn trạng thái search/filter. Nếu không thấy mục, xóa giới hạn tìm kiếm không liên quan trước khi kết luận.

Không mở Explorer rồi xóa file nhỏ tại vị trí cũ. Thước đo ở đây là loại object và quan hệ của nó, không phải dung lượng trên đĩa.

### 8.2. Đánh giá phạm vi của Fixup

Có thể xử lý redirector cụ thể hoặc dùng thao tác folder. [Sources Panel Reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/sources-panel-reference-in-unreal-engine?application_version=5.6) mô tả **Fix Up Redirectors in Folder**: tìm các bên tham chiếu, lưu lại khi có thể và loại bỏ redirector đã xử lý đủ.

Trong MoveProbe, điểm bắt đầu hợp lý là các folder cũ đã được ghi trong O0 và O1, không phải toàn bộ `/Game`. Tuy nhiên, **folder chứa redirector không giới hạn mọi package có thể bị sửa**: các Material Instance ở Consumers nằm ngoài folder nguồn nhưng vẫn thuộc phạm vi tham chiếu cần đánh giá.

Trước khi xác nhận:

- Danh sách dự kiến có A và B, nhưng bạn vẫn đọc mọi package công cụ yêu cầu xử lý.
- Nếu có package ngoài vùng học tập mà bạn không giải thích được, hủy và điều tra.
- Kiểm tra khả năng lưu, trạng thái quyền và thay đổi chưa được bảo toàn.
- Đóng bớt editor tài nguyên không liên quan để giảm nhầm selection; không xem việc đóng tab là bằng chứng mọi tham chiếu đã biến mất.
- Nếu đã không có redirector còn lại trong phạm vi và đã kiểm đúng bộ lọc, ghi bước này là không còn đối tượng cần xử lý, không chạy một công cụ hàng loạt chỉ để có dấu PASS.

### 8.3. Chạy và đọc kết quả

Chạy chức năng phù hợp trên phạm vi vừa chấp nhận. Ghi:

1. Các package được đề nghị lưu.
2. Package nào lưu thành công, package nào bị chặn.
3. Thông báo lỗi hoặc cảnh báo liên quan.
4. Danh sách redirector còn quan sát được sau khi làm mới.
5. Bất kỳ thay đổi nào ngoài danh sách dự tính và lý do.

Nếu công cụ kết thúc nhưng một package chưa lưu được, kết quả toàn lượt chưa đạt điều kiện chốt của ca. Giữ nguyên đầu vào và redirector cần thiết; đừng dùng Force Delete để làm sạch màn hình.

**Fixup không sửa string tùy ý ngoài hệ tham chiếu đã được quản lý.** Nếu dự án thật có đường dẫn được ghép trong code, bảng dữ liệu ngoài, script công cụ hoặc tài liệu triển khai, phải kiểm kê riêng. Phòng thử này cố tình không có các phụ thuộc ấy; việc nó đạt không chứng minh một dự án phức tạp cũng đã được chuyển đầy đủ.

### 8.4. Không biến một lệnh toàn dự án thành bước mặc định

Epic có tài liệu về xử lý bằng commandlet, nhưng bài này không đưa lệnh quét/ghi toàn dự án, tự checkout hoặc tự submit. Mục tiêu là hiểu một thay đổi nhỏ và đọc kết quả. Automation chỉ đáng thêm khi bạn đã định nghĩa được đầu vào, phạm vi, điểm khôi phục, quyền và tiêu chí chứng minh.

## 9. Lưu, đóng và mở lại để nghiệm thu

Tại bản thử sau R3:

1. Đọc hai Parent từ A và B; ghi đường dẫn thực tế sau khi mở chúng.
2. Đọc lại override: A vẫn `(1, 0.2, 0.02, 1)`, B vẫn `(0.02, 0.5, 1, 1)`.
3. Mở `L_Review`, kiểm tra mỗi Stand còn đúng Material Instance. Không gán lại trong bước kiểm.
4. Lưu mọi thay đổi thuộc ca sau khi kiểm tra danh sách, không lẫn thay đổi chưa rõ nguồn.
5. Chuyển sang `L_Neutral`, đóng các asset editor, rồi đóng dự án theo cách bình thường.
6. Mở lại **đúng bản thử**, xác nhận đường dẫn project trước khi chụp kết quả.
7. Tìm O2 bằng Content Browser, mở A, B và `L_Review`; lặp lại các kiểm tra số, Parent và slot.
8. Quan sát lại vùng nguồn với bộ lọc redirector đúng phạm vi, ghi kết quả cùng thông báo có liên quan.

Một lần mở lại là phép kiểm tốt hơn việc chỉ nhìn dữ liệu đang có trong bộ nhớ. Nó vẫn không thay cho kiểm thử cook, bản đóng gói, thiết bị đích hoặc mã tải động; các phạm vi ấy chưa được fixture này bao phủ.

### 9.1. Điều kiện chấp nhận của sản phẩm nhỏ

| Mã | Điều kiện cần chứng minh | Bằng chứng tối thiểu |
|---|---|---|
| AC01 | Material chính có Reference O2 | Reference chép từ asset tại đích sau mở lại |
| AC02 | Hai instance vẫn ở package Consumers cũ | Hai Reference thực tế, không chỉ tên |
| AC03 | Parent A và B khớp nguồn tại O2 | Ảnh/ghi chép từ hai instance sau mở lại |
| AC04 | Hai override giữ nguyên | Giá trị số `Tint`, trạng thái override và nhận diện A/B |
| AC05 | Hai Stand dùng đúng hai instance | Slot và nhãn Actor, không sửa trong lượt nghiệm thu |
| AC06 | Không còn lỗi lưu chưa giải quyết | Kết quả lưu và các thông báo liên quan được ghi rõ |
| AC07 | Redirector trong phạm vi đã được xử lý hoặc trạng thái còn lại được giải thích | Danh sách trước/sau và quyết định, không xóa tay |
| AC08 | Không có chuyển nguồn ngoài phạm vi | Danh sách package thay đổi đã được đối chiếu |
| AC09 | Có điểm quay lại và thử từ bản riêng | Nhận diện R0, bản thử và cách kiểm |
| AC10 | Báo cáo không biến dự kiến thành kết quả | Trạng thái từng AC và giới hạn phép thử |

Với mục tiêu **đóng hoàn toàn lượt MoveProbe**, AC07 yêu cầu không còn redirector chưa được giải quyết trong vùng thay đổi. Nếu phải giữ chúng vì một package bị chặn, báo lượt là `BLOCKED`, không đánh dấu hoàn tất rồi bỏ chú thích nhỏ.

### 9.2. Năm lựa chọn thiết kế của ca

- **Một nguồn và hai bên dùng:** tránh tình huống kiểm một client duy nhất rồi bỏ sót nơi thứ hai. Hai override khác màu giúp phát hiện gán nhầm biến thể.
- **Rename rồi Move thành hai mốc:** nếu R1 đúng mà R2 sai, phạm vi điều tra hẹp hơn một lần refactor lớn.
- **Giữ nguyên vị trí hai instance:** thay đổi đường dẫn nguồn không bị lẫn với thay đổi đường dẫn của client.
- **Cảnh chỉ hỗ trợ quan sát:** bảng Parent và số override ngăn kết luận chỉ dựa trên hai hình trông gần giống nhau.
- **Bản thử độc lập:** những nhánh thất bại dưới đây không gây biến đổi lẫn vào lượt đạt hoặc mốc bảo toàn.

Các lựa chọn này là thiết kế bài học, không phải một quy tắc bắt buộc cho mọi dự án Unreal.

## 10. Thử nhánh thất bại mà không phá lượt chính

### 10.1. Xung đột tại đích: bài thử trong một bản riêng

Nhánh F1 sử dụng một bản riêng từ R1 đã kiểm chứng. Đặt tên bản thử sao cho bạn không nhầm với nhánh chính.

1. Trong Content Browser của F1, tạo một Material kiểm thử khác tại đúng package `/Game/MoveProbe/Shared/Materials/M_DisplayBase`. Nó là **tài nguyên khác**, chưa được hai instance dùng.
2. Ghi Reference của nguồn O1, tài nguyên đang chiếm đích và hai Parent. Lưu mốc F1.
3. Thử kéo nguồn tới folder đích như lượt R2.
4. Nếu Editor hiển thị xung đột hoặc lựa chọn thay thế, **Cancel**. Không chọn overwrite, consolidate hoặc replace.
5. Đọc lại nguồn và asset chiếm đích; xác nhận không có thay đổi ngoài ý định do hộp thoại trước đó.
6. Ghi hình thông báo và quyết định dừng. Nếu giao diện chặn sớm không cho đi tiếp, ghi đúng thời điểm bị chặn; không cần vượt qua nó.
7. Kết thúc nhánh. Nếu muốn làm lại lượt đạt, dùng một bản riêng từ checkpoint sạch, không dọn bằng xóa tay tài nguyên đang chiếm đích.

**Kết luận mong đợi:** kế hoạch Move không thỏa điều kiện đích trống. Fixup không có nhiệm vụ quyết định thay bạn tài nguyên nào nên bị thay thế. Việc hủy an toàn và chứng minh trạng thái không bị đổi là đầu ra hợp lệ của nhánh thất bại này.

Đây là bài thử xung đột được thiết kế; chỉ ghi `REPRODUCED` sau khi bạn thực sự nhận được thông báo tương ứng. Nếu phiên bản thực tế có luồng khác, chép lại luồng đó và dừng trước một bước thay thế dữ liệu.

### 10.2. Package không lưu được: hồ sơ quyết định có điều kiện

Nhánh F2 là **hồ sơ giả lập**, không yêu cầu làm hỏng quyền của dự án thật:

```text
Nguồn chính đã tới O2.
A mở được và giữ override đúng.
B mở được trong phiên hiện tại nhưng package B chưa lưu thành công.
Thông báo của lượt xử lý ghi B không thể được ghi.
Một redirector ở vùng Source vẫn còn sau khi làm mới.
Chưa có kết quả mở lại dự án.
```

Hành động hợp lý:

- Dừng kết luận hoàn tất, ghi `BLOCKED` tại bước lưu B.
- Giữ redirector còn cần thiết và bản chứng cứ hiện tại.
- Kiểm tra nguyên nhân ghi bằng quy trình quyền/source control được cho phép; không giành khóa.
- Chỉ sau khi quyền hợp lệ được giải quyết mới thử xử lý lại phạm vi liên quan và kiểm qua phiên mới.
- Nếu không giải quyết được, bàn giao trạng thái trung gian cùng checkpoint, không xóa để làm ảnh “sạch”.

Nếu môi trường test đã có một cơ chế chặn ghi được quản trị cho phép, bạn có thể kiểm chứng hồ sơ này trên một bản test riêng. Không có môi trường ấy thì ghi `SIMULATED_DECISION_ONLY`, không báo đã tái hiện lỗi Fixup thật. Bài này không cung cấp lệnh sửa ACL, đổi quyền hay cưỡng ép ghi.

### 10.3. Đổi về tên cũ không tự có nghĩa là rollback

Sau chuỗi đổi tên rồi chuyển folder, gõ lại tên cũ tại một chỗ khác không khôi phục toàn bộ đồ thị và các package đã lưu. Một kế hoạch quay lại cần biết mốc nào là nguồn, package nào đã đổi và phải mở lại kiểm tra gì.

Đối với phòng thử, dùng checkpoint toàn bộ dự án đã đóng là lựa chọn dễ giải thích. Với source control của nhóm, quay lại phải theo quy trình đã thống nhất; không đồng bộ đè lên thay đổi chưa lưu của người khác.

Epic nêu các caveat khi tái dùng tên cũ và chuỗi đổi tên trong trang Redirectors. Bài không yêu cầu thực hiện những chuỗi xóa/đổi tên đó để “thử cho biết”.

## 11. Bộ bàn giao đã định dạng

Bộ bàn giao nhỏ nên gồm:

1. Phiên bản engine, tên bản thử và R0 được dùng.
2. Bảng O0 → O1 → O2.
3. Hai client bắt buộc cùng Parent/override trước, sau và sau mở lại.
4. Trạng thái xử lý redirector và lỗi ghi, nếu có.
5. Các ảnh theo mã AC, danh sách package thay đổi.
6. Kết luận riêng cho lượt chính, F1 và F2.

Một bản manifest **mẫu chưa chạy**:

```json
{
  "case": "MoveProbe",
  "engineTarget": "5.6",
  "executionStatus": "NOT RUN",
  "source": {
    "before": "/Game/MoveProbe/Source/Materials/M_LightBase.M_LightBase",
    "afterRename": "/Game/MoveProbe/Source/Materials/M_DisplayBase.M_DisplayBase",
    "afterMove": "/Game/MoveProbe/Shared/Materials/M_DisplayBase.M_DisplayBase"
  },
  "requiredConsumers": [
    {
      "package": "/Game/MoveProbe/Consumers/MI_Stand_A",
      "expectedParentAfterReopen": "/Game/MoveProbe/Shared/Materials/M_DisplayBase.M_DisplayBase",
      "expectedTint": [1, 0.2, 0.02, 1],
      "observedParentAfterReopen": null,
      "observedTint": null
    },
    {
      "package": "/Game/MoveProbe/Consumers/MI_Stand_B",
      "expectedParentAfterReopen": "/Game/MoveProbe/Shared/Materials/M_DisplayBase.M_DisplayBase",
      "expectedTint": [0.02, 0.5, 1, 1],
      "observedParentAfterReopen": null,
      "observedTint": null
    }
  ],
  "redirectorReview": {
    "scope": ["/Game/MoveProbe/Source/Materials"],
    "observedBefore": null,
    "observedAfter": null,
    "unresolvedSaveErrors": null
  },
  "reopenCheck": "NOT RUN",
  "collisionBranch": "NOT RUN",
  "writeFailureBranch": "SIMULATED_DECISION_ONLY",
  "packagedBuildCheck": "NOT RUN"
}
```

`null` ở đây nghĩa là chưa thu thập, không phải “không có lỗi”. Đổi thành kết quả quan sát sau khi làm; giữ dữ liệu đích riêng để báo cáo không mất điều kiện so sánh.

Không ghi một dòng “Fixup done” cho cả lượt. Ví dụ, nếu A đạt nhưng B chưa mở lại, kết luận phải nói B chưa được xác minh và chưa thể chốt cả ca.

### 11.1. Phiếu đầu-cuối đã điền điều kiện đích

Bảng MP-01–MP-07 là **đầu ra tham chiếu từ thiết kế**, không phải báo cáo chạy Unreal. Người làm giữ cột đích, điền quan sát vào một cột riêng và gắn mã ảnh hoặc thông báo thực tế. Mọi hàng hiện là `NOT RUN`; việc đọc bảng không tự biến chúng thành PASS.

| Mã | Mốc hoặc nhánh | Kết quả đích để đối chiếu | Bằng chứng phải thu khi làm thật | Hiện tại |
|---|---|---|---|---|
| MP-01 | R0 | Nguồn O0; A và B đều dùng O0; Tint A = (1, 0.2, 0.02, 1), B = (0.02, 0.5, 1, 1) | Reference nguồn, Parent/override của hai instance và nhận diện checkpoint mở được | NOT RUN |
| MP-02 | R1 | Chỉ nguồn đổi tên tới O1; hai package Consumers và Tint không đổi; lượt lưu hợp lệ trước R2 | Reference O1, hai hàng client, danh sách package và kết quả lưu | NOT RUN |
| MP-03 | R2 | Chính nguồn được Move tới O2, không phải Copy; hai client vẫn giữ package và tham số đã chốt | Reference O2 và Parent/override từng client, không gán lại trong lượt kiểm | NOT RUN |
| MP-04 | R3 qua phiên mới | A và B đều đọc Parent O2; Stand_A dùng MI_Stand_A, Stand_B dùng MI_Stand_B; không còn lỗi lưu hay redirector chưa giải quyết trong phạm vi | Bằng chứng mở lại đúng bản thử, hai slot, số Tint, kết quả lọc và lưu; đối chiếu AC01–AC10 | NOT RUN |
| MP-05 | F1 độc lập từ R1 | Đích bị chiếm dẫn tới hủy/điểm chặn; nguồn O1, asset chiếm đích và Parent của A/B không bị thay ngoài ý định | Thông báo thực tế, quyết định hủy và Reference đọc lại; không thay thế dữ liệu | NOT RUN |
| MP-06 | F2: giải hồ sơ | Quyết định BLOCKED tại bước lưu B; giữ bằng chứng và redirector, chưa chốt toàn lượt | Phiếu SIMULATED_DECISION_ONLY; chỉ ghi tái hiện nếu có môi trường chặn ghi được cho phép và đã thực sự kiểm | SIMULATED_DECISION_ONLY |
| MP-07 | Cook, bản đóng gói và tải động ngoài fixture | Chưa có kết luận; kết quả Editor không thay các phép kiểm này | Phải có phạm vi và lượt kiểm riêng trước mọi tuyên bố đạt | NOT RUN |

Nếu MP-04 thấy A đúng nhưng B còn Parent cũ hoặc chưa có kết quả mở lại, giữ nguyên quan sát và đánh dấu chưa đạt theo bằng chứng; không điền O2 vào cột thực tế chỉ để khớp thiết kế. Nếu bị chặn ghi, chọn nhánh F2 thay vì xóa dấu vết. Khi thử lại, nhận diện bản thử và checkpoint mới để không trộn MP-05 độc lập với lượt chính.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm | Câu hỏi cần kiểm tra | Hệ quả nếu bỏ qua | Cách sửa trong phạm vi an toàn |
|---|---|---|---|
| Kéo nhầm cả folder | Selection có đúng một Material không? | Nhiều đường dẫn đổi cùng lúc, không còn mốc nhỏ để so | Hủy khi chưa xác nhận; nếu đã đổi, ghi trạng thái và quay lại bản test sạch bằng checkpoint |
| Dùng Copy thay cho Move | Có hai nguồn riêng ở hai package không? | A và B có thể dùng hai nguồn khác nhau dù cùng màu | Dừng, kiểm kê hai Reference; không sửa Parent âm thầm để hợp thức hóa thao tác |
| Đọc tên mà bỏ folder | Material được mở thuộc O1 hay O2? | Kiểm nhầm một asset trùng tên | Browse từ trường Parent hoặc chép Reference, đối chiếu chuỗi đầy đủ |
| Cảnh đúng trong phiên hiện tại | Đã lưu và mở lại đúng project chưa? | Dữ liệu chỉ ở bộ nhớ bị nhầm với kết quả bền vững | Thu kết quả lưu và kiểm lại qua phiên mới |
| A đúng nên bỏ B | B có Parent và override gì sau mở lại? | Bên sử dụng thứ hai bị bỏ sót | Ghi hai hàng kiểm độc lập, không dùng một ảnh chung thay cả hai |
| Không thấy redirector | Đang tìm đúng folder, loại và phạm vi không? | Bỏ sót mục cũ hoặc tuyên bố dọn xong khi đang lọc sai | Ghi và điều chỉnh search/filter; nếu thật sự không có, báo đúng không có mục cần xử lý |
| Fixup folder nhỏ nên bỏ qua danh sách package khác | Referencer có nằm ngoài folder nguồn không? | Sửa dữ liệu ngoài vùng đã chấp nhận | Đọc danh sách, hủy nếu phạm vi chưa hiểu; xác định bên dùng trước khi tiếp tục |
| Package không lưu được nhưng vẫn tiếp tục Move | Bước trước đã có mốc hợp lệ chưa? | Nhiều trạng thái trung gian chồng lên lỗi ghi | Dừng bước mới, ghi lỗi, giải quyết quyền hoặc phục hồi bản thử |
| Tạo lại tên cũ để xóa dấu vết | Địa chỉ cũ có còn vai trò điều hướng không? | Xung đột tên, khó phân biệt nguồn với dấu vết cũ | Không tái dùng ngay; đánh giá trạng thái hiện tại hoặc trở lại checkpoint |
| Xóa redirector để hết cảnh báo | Những package đang cần địa chỉ đó đã được lưu chưa? | Cắt một đường tìm tới tài nguyên hiện tại | Không xóa tay, xử lý tham chiếu theo quy trình rồi kiểm lại |
| Gán Parent khác cùng màu | Hai nguồn có thật sự cùng danh tính và thông số không? | Lỗi được che bằng thay đổi thiết kế mới | Ghi lỗi trước, xác minh nguồn đích, không dùng thao tác gán lại trong lượt nghiệm thu |
| Submit chỉ một Material mới | Các package tham chiếu và dấu vết đường dẫn đã đi cùng chưa? | Máy khác nhận một phần thay đổi | Kiểm toàn bộ tập thay đổi theo quy trình source control trước khi chia sẻ |
| Sửa `ini` để thử hết lỗi asset Move | Có phải vấn đề tên class/code không? | Tạo ánh xạ rộng ngoài phạm vi, khó truy nguyên | Phân loại lại vấn đề; không thêm Core Redirects theo phỏng đoán |
| Chạy dọn toàn project từ đầu | Đã biết ảnh hưởng và điểm quay lại chưa? | Một bài chuyển nhỏ thành thay đổi lớn không kiểm soát | Thu hẹp fixture và kiểm một nguồn trước, không tự động submit |

Bảng này là công cụ hỏi và khoanh vùng, không phải khẳng định rằng một triệu chứng luôn có duy nhất một nguyên nhân.

## 13. Bài thực hành

Các bài dưới độc lập nhau. Không lấy trạng thái đã đổi của bài trước làm đầu vào bài sau.

### Bài 1. Viết ánh xạ mà không làm mất object name

Cho nguồn:

```text
/Game/MoveQuiz/Old/M_Panel.M_Panel
```

Yêu cầu đổi tên thành `M_Display`, vẫn ở Old, sau đó chuyển sang `/Game/MoveQuiz/Shared/Materials`. Hai client là:

```text
/Game/MoveQuiz/Consumers/MI_Left.MI_Left
/Game/MoveQuiz/Consumers/MI_Right.MI_Right
```

Viết ba object path O0, O1, O2; package nguồn ở từng mốc; chỉ rõ hai đường dẫn client nào phải giữ nguyên. Nêu một bằng chứng cần có ngoài việc tìm thấy thumbnail ở đích.

### Bài 2. Chọn quyết định từ hồ sơ ghi chưa đủ

Dữ kiện của một lượt thử:

| Kiểm tra | Kết quả |
|---|---|
| Material tại đích | Mở được |
| A | Parent mới, lưu thành công |
| B | Mở được trong phiên hiện tại, lần lưu báo bị chặn |
| Redirector nguồn | Còn |
| Mở lại | Chưa chạy |

Chọn trạng thái cho cả lượt: PASS, FAIL đã khoanh nguyên nhân hay BLOCKED chưa hoàn tất. Giải thích vì sao. Viết ba việc được làm tiếp và hai việc không được dùng để ép kết quả thành PASS.

### Bài 3. Phát hiện Copy giả dạng Move

Ban đầu A và B đều dùng Material `M_Base` ở Source. Sau thao tác, Source và Shared đều có một Material thật tên `M_Base`, không phải redirector. A trỏ tới Source, B đã được người làm gán sang Shared; hai màu hiển thị vẫn giống nhau.

Hãy viết kết luận về việc mục tiêu “một nguồn được di chuyển, giữ các client” có đạt không. Chỉ ra tối thiểu bốn bằng chứng cần bổ sung hoặc cần giữ trước khi sửa. Không tự chọn xóa một trong hai nguồn.

### Bài 4. Đọc kiểm tra đã lọc

Một ảnh Reference Viewer của nguồn chỉ cho thấy A. Người chụp ghi: “B chắc chắn không dùng nguồn nữa”. Dữ kiện còn lại:

- Search References Depth đặt 1.
- Search Breadth Limit đặt 1.
- Collection Filter chỉ chứa A.
- B chưa được mở kiểm tra.
- Không có bảng Parent sau mở lại.

Chỉ ra kết luận nào vượt bằng chứng. Lập thứ tự kiểm lại đủ để đánh giá B, đồng thời nêu giới hạn còn lại nếu dự án có đường dẫn được ghép động ngoài fixture.

### Bài 5. Xung đột tên là điều kiện dừng

Bạn có một bản thử riêng: nguồn O1 ở Source, còn Shared đã có một Material khác chiếm đúng tên đích. Hộp thoại đưa ra một luồng thay thế, người làm chưa xác nhận. A và B vẫn đang dùng nguồn ở Source.

Viết một ghi chú bàn giao 6–8 câu: hành động tại hộp thoại, hai điều cần đọc lại sau hủy, lý do không chạy Fixup như cách giải xung đột, cách bắt đầu lại mà không xóa tay và trạng thái của phép thử. Không viết “đã tái hiện” nếu bạn chỉ đang giải hồ sơ.

## 14. Đáp án gợi ý Bài thực hành

<details>
<summary>Đáp án gợi ý cho Bài 1–5</summary>

**Bài 1.** Ba object path là:

```text
O0 = /Game/MoveQuiz/Old/M_Panel.M_Panel
O1 = /Game/MoveQuiz/Old/M_Display.M_Display
O2 = /Game/MoveQuiz/Shared/Materials/M_Display.M_Display
```

Package tương ứng bỏ phần `.ObjectName`: `/Game/MoveQuiz/Old/M_Panel`, `/Game/MoveQuiz/Old/M_Display`, `/Game/MoveQuiz/Shared/Materials/M_Display`. Hai client giữ nguyên path đã cho. Cần đọc Parent của cả hai sau lưu và mở lại, cùng các giá trị riêng của chúng; thumbnail tại đích không nói các client đã tìm tới asset nào.

**Bài 2.** Trạng thái hợp lý là BLOCKED chưa hoàn tất. Chưa biết nguyên nhân đầy đủ của lỗi ghi và chưa có phép kiểm qua phiên mới. Được giữ thông báo, xác định package bị chặn và kiểm tra quy trình quyền hợp lệ; khi điều kiện được giải quyết mới thử lưu/xử lý lại rồi mở lại. Không giành khóa hoặc cưỡng ép ghi, không xóa redirector để biến ảnh thành sạch. A đạt không thay cho B.

**Bài 3.** Không đạt mục tiêu đã nêu. Dữ kiện cho thấy có hai nguồn riêng và đã thay đổi một client, nên màu giống nhau chỉ che sự phân tách. Giữ Reference của hai nguồn, Parent của A/B, thông số cần thiết, lịch sử thao tác và checkpoint trước đó. Có thể cần so khác biệt nội dung giữa hai nguồn và các referencer khác, nhưng chưa được kết luận nguồn nào thừa để xóa. Đối với bài Move đơn lẻ, trở lại bản thử sạch là cách dễ kiểm hơn sửa chắp vá.

**Bài 4.** Không thể kết luận B không dùng nguồn từ graph đang bị giới hạn. Ghi cấu hình ảnh hiện tại; bỏ hạn chế Collection và filter không phù hợp; tăng bề rộng/độ sâu đủ cho fixture; làm mới và kiểm B trực tiếp. Mở B, đọc Parent, lưu hợp lệ rồi kiểm lại qua phiên mới. Kết luận của fixture vẫn không bao phủ chuỗi đường dẫn ghép động hoặc tài liệu bên ngoài chưa được kiểm kê.

**Bài 5.** Một ghi chú phù hợp có thể viết:

“Đang giải hồ sơ xung đột, chưa chạy Editor. Tôi sẽ hủy tại hộp thoại, không đồng ý thay thế. Sau hủy cần đọc lại Reference của nguồn tại Source và tài nguyên đang chiếm đích, rồi kiểm Parent A/B chưa bị thay ngoài ý định. Mục tiêu Move chưa đạt vì đích không trống. Fixup xử lý dấu vết tham chiếu, không quyết định tài nguyên nào được phép bị thay thế. Lượt đạt phải bắt đầu từ một bản thử riêng của checkpoint có đích trống, không xóa file asset bằng tay. Trạng thái hiện tại là SIMULATED_DECISION_ONLY; khi chạy thật mới ghi thông báo, kết quả hủy và thời điểm bị chặn.”

</details>

## 15. Câu hỏi tự kiểm tra

1. Tại sao chép cả đường dẫn lại đáng tin hơn so hai tên cuối giống nhau?
2. Redirector còn hiện ở địa chỉ cũ có nhất thiết là một bản sao Material để tùy ý xóa không?
3. Fixup có thể cần lưu package ở ngoài folder chứa redirector không? Điều đó ảnh hưởng quyền chấp nhận thao tác thế nào?
4. Vì sao hai instance mở đúng trong phiên hiện tại chưa đủ để nghiệm thu?
5. Tại sao bài giữ nguyên `Tint` và vị trí các instance trong lượt chính?
6. Copy Here và Move Here khác nhau thế nào đối với mục tiêu một nguồn duy nhất?
7. Một lỗi ghi chưa được giải quyết nên được báo thế nào khi phía còn lại đã đạt?
8. Việc fixture mở lại đúng đã chứng minh bản đóng gói và mọi đường dẫn tải động của dự án thật chưa?

<details>
<summary>Gợi ý đối chiếu cho 8 câu tự kiểm tra</summary>

1. Đường dẫn phân biệt folder, package và object; tên cuối có thể trùng ở nhiều nơi. Ghi Reference giảm khả năng kiểm nhầm tài nguyên cùng tên.
2. Không. Nó là dấu vết điều hướng tham chiếu; cần đọc đúng loại và tình trạng liên quan trước khi quyết định xử lý.
3. Có. Phạm vi folder là điểm chọn công cụ, không phải cam kết mọi dữ liệu bị lưu đều nằm ở đó. Phải đọc danh sách và chấp nhận cả các package liên quan, hoặc dừng để làm rõ.
4. Bộ nhớ có thể đang giúp giải quyết tới nguồn mới trong khi kết quả trên đĩa chưa được kiểm chứng. Kết quả lưu và mở lại mới bổ sung lớp bằng chứng thiếu.
5. Chúng là biến đối chứng. Nếu vừa đổi đường dẫn vừa đổi dữ liệu hoặc client, khó phân biệt lỗi tham chiếu với thay đổi thiết kế có chủ ý.
6. Copy có thêm nguồn riêng và giữ bản cũ; Move đáp ứng ý định chuyển chính nguồn. Dùng Copy rồi gán lại client là một quy trình khác cần nghiệm thu khác.
7. Báo BLOCKED hoặc chưa hoàn tất cùng tên package và bước bị chặn; không dùng một phần đạt để suy ra cả lượt đạt.
8. Chưa. Bài kiểm tra các quan hệ đã nêu trong Editor qua phiên mới, không tự bao phủ cook, runtime, thiết bị đích hay nguồn đường dẫn ngoài bộ dữ liệu.

</details>

## 16. Checklist nghiệm thu lượt thay đổi

- [ ] Chỉ làm trên dự án học tập/bản thử riêng, có mốc bảo toàn đã kiểm.
- [ ] Ghi O0, O1, O2 đầy đủ, xác nhận đúng loại asset trước mỗi thay đổi.
- [ ] Giữ nguyên đường dẫn hai client và các tham số đối chứng.
- [ ] Chọn Rename/Move trong Editor, không thay thao tác bằng file system.
- [ ] Kiểm tra đích trống và hủy nếu có xung đột chưa được giải quyết.
- [ ] Ghi danh sách package cần lưu và mọi lỗi quyền/source control.
- [ ] Tìm redirector bằng đúng loại, folder và filter đã ghi.
- [ ] Không nhầm phạm vi folder chọn Fixup với toàn bộ các package có thể bị ảnh hưởng.
- [ ] Giữ nguyên dữ liệu khi bị chặn; không dùng Force Delete, ép ghi hoặc gán Parent khác để che lỗi.
- [ ] Đọc lại Parent và override của cả A lẫn B sau mở lại đúng bản thử.
- [ ] Đối chiếu hai material slot trong cảnh, không chỉ quan sát màu.
- [ ] Tách PASS/FAIL/BLOCKED/NOT RUN và phép giải hồ sơ khỏi kết quả chạy thật.
- [ ] Bàn giao bảng ánh xạ, giới hạn phép kiểm, lỗi chưa giải quyết và điểm quay lại.
- [ ] Không tuyên bố đã kiểm bản đóng gói hoặc mã tải động khi chưa có phép kiểm tương ứng.

Khi có thể trả lời “asset nào đã đổi địa chỉ, những ai sử dụng nó, đã lưu những gì và bằng chứng sau mở lại là gì”, bạn mới có một lượt sắp xếp nội dung có thể kiểm toán. Mục tiêu không phải chỉ làm cây folder gọn; mục tiêu là giữ hành vi và dữ liệu trong khi đổi cách tổ chức.

## Tài liệu tham khảo

- [Working with Assets — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-assets-in-unreal-engine?application_version=5.6): danh tính đường dẫn, thao tác asset và Move/Copy.
- [Asset Redirectors — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/asset-redirectors-in-unreal-engine?application_version=5.6): cơ chế điều hướng, lọc, cleanup và caveat tên.
- [Sources Panel Reference — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/sources-panel-reference-in-unreal-engine?application_version=5.6): thao tác folder và phạm vi chức năng.
- [Reference Viewer — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/reference-viewer-in-unreal-engine?application_version=5.6): quan hệ có hướng, giới hạn và bộ lọc graph.
- [Source Control Inside Unreal Editor — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-source-control-in-the-unreal-editor?application_version=5.6): quyền sở hữu, lưu thay đổi và chia sẻ qua source control.
- [Creating and Using Material Instances — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-and-using-material-instances-in-unreal-engine?application_version=5.6): tạo nguồn parameter và hai instance của fixture.
- [Core Redirects — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/core-redirects-in-unreal-engine?application_version=5.6): phân biệt ánh xạ tên phản chiếu với thao tác asset của bài.
