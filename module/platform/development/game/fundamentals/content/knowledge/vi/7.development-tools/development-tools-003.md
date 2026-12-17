# Tổ chức dự án, thư mục mã và tài nguyên

> Cấu trúc dự án có ích khi giúp người làm tìm đúng nơi sửa, biết dữ liệu nào là nguồn chuẩn và tạo lại cùng một bản chơi trên máy khác. Nguyên tắc cốt lõi là tách trách nhiệm và vòng đời của tệp, đồng thời giữ các phụ thuộc của một tính năng đủ gần để có thể thay đổi, kiểm tra và bàn giao cùng nhau.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân loại mã, dữ liệu chạy game, nguồn mỹ thuật, metadata nhập, cache và sản phẩm build theo vai trò của chúng.
- Chọn cách nhóm theo tính năng, theo loại hoặc kết hợp mà không biến thư mục dùng chung thành nơi chứa mọi thứ.
- Vẽ chiều phụ thuộc giữa luật chơi, tài nguyên, bộ điều hợp nền tảng và điểm khởi động.
- Thiết kế quy tắc tên, đường dẫn và định danh tài nguyên có thể kiểm tra khi đổi máy hoặc xuất bản dựng.
- Thực hiện một kế hoạch di chuyển tệp có bảo toàn tham chiếu và chứng minh được bản chơi vẫn hoạt động.

Bài thuộc nền tảng phát triển game, không yêu cầu một engine cụ thể. Ví dụ chính là nguyên mẫu Node.js nhỏ để nhìn rõ quan hệ giữa mã và tài nguyên, không phải cấu trúc bắt buộc cho mọi dự án. Phần đối chiếu Godot và Unity chỉ nêu các điểm cần chú ý khi áp dụng ý tưởng vào engine; phải tra đúng phiên bản dự án trước khi thay đổi cấu trúc thật.

## 1. Bắt đầu từ câu hỏi sử dụng, không từ một cây thư mục đẹp

Giả sử nhóm có một nhân vật, một khu giao hàng, hai hiệu ứng âm thanh và một menu tạm dừng. Một cây thư mục có nhiều tầng vẫn có thể gây khó nếu người sửa cơ chế giao hàng phải tìm trong `Scripts/`, `Textures/`, `Sounds/`, `Prefabs/` và ba nơi mang tên `Common`. Ngược lại, dồn mọi tệp cạnh nhau sẽ sớm tạo nhiều tên gần giống và không còn ai biết đâu là bản đang dùng.

Trước khi chọn tên thư mục, hãy trả lời năm câu hỏi:

| Câu hỏi | Bằng chứng cần có trong dự án |
| --- | --- |
| Người mới chạy nguyên mẫu từ đâu? | Điểm vào rõ ràng, phiên bản công cụ, lệnh hoặc scene khởi động |
| Muốn sửa một tính năng thì tìm ở đâu? | Một nơi sở hữu luật và các phụ thuộc đặc thù của tính năng |
| Tệp nào phải giữ để tái tạo bản dựng? | Nguồn, cấu hình, định nghĩa phụ thuộc và metadata cần thiết |
| Tệp nào được tạo lại, không phải chỗ sửa tay? | Cache, bản nhập trung gian và đầu ra build được phân loại |
| Khi một tệp đổi tên, ai có thể bị ảnh hưởng? | Danh sách tham chiếu hoặc định danh, phép thử và người sở hữu |

Một cấu trúc tốt không chỉ giảm thời gian tìm kiếm. Nó còn giảm việc hai người sửa những bản sao khác nhau của cùng một quy tắc, giảm phụ thuộc vô tình giữa công cụ biên tập và mã chạy, và làm rõ thứ gì phải đi cùng một thay đổi.

### 1.1. Ba bản đồ không nên bị gộp làm một

Trong phát triển game thường có ít nhất ba bản đồ:

1. **Cây tệp:** mã và tài nguyên nằm ở đường dẫn nào.
2. **Đồ thị phụ thuộc:** thành phần nào cần thành phần nào để chạy.
3. **Cây đối tượng hoặc scene:** các thực thể có quan hệ cha–con gì trong một màn.

Ba bản đồ có thể liên quan nhưng không đồng nhất. Một scene chứa nhiều đối tượng không bắt buộc mỗi đối tượng phải có thư mục ở cấp gốc. Hai tệp ở cùng thư mục cũng không tự có ranh giới API. Di chuyển một hàm sang `core/` nhưng để hàm ấy tiếp tục gọi trực tiếp menu và thiết bị âm thanh chưa làm nó độc lập với trình bày.

Đánh giá cấu trúc bằng một thay đổi thật: đổi chi phí giao hàng, thay sprite kiện hàng hoặc thêm một khu chơi. Nếu không chỉ được nơi sở hữu và đường kiểm tra sau sửa, cây tệp đang che vấn đề thay vì giải quyết nó.

## 2. Phân loại tệp theo nguồn chuẩn và vòng đời

Không nên dùng tiêu chí “do máy sinh ra” để quyết định bỏ tệp. Một số metadata được công cụ sinh nhưng chứa định danh hoặc lựa chọn nhập quan trọng. Câu hỏi đúng là: **nếu thiếu tệp này, ta có tái tạo được đúng kết quả từ các đầu vào còn giữ không?**

| Nhóm | Ví dụ | Chính sách điển hình |
| --- | --- | --- |
| Mã và mô tả hành vi | Script, module, scene hoặc prefab do nhóm soạn | Quản lý phiên bản, đọc diff khi phù hợp |
| Dữ liệu chạy game | Cấu hình luật, bảng màn, atlas, âm thanh đã chọn | Giữ nguồn chuẩn và cách tham chiếu rõ ràng |
| Nguồn tác giả | Tệp vẽ nhiều lớp, dự án âm thanh, mô hình trước xuất | Giữ ở kho thích hợp, ghi cách xuất và quyền sử dụng |
| Metadata cần thiết | Định danh asset, thiết lập nhập, liên kết của engine | Giữ theo quy tắc đúng phiên bản, không xóa hàng loạt theo đuôi |
| Cache có thể tái tạo | Dữ liệu tăng tốc nhập hoặc biên dịch cục bộ | Thường không là nguồn chuẩn để sửa hoặc bàn giao |
| Đầu ra build | Gói chạy cho một nền tảng, báo cáo build | Phân phối riêng; có thể cần lưu artifact nhưng không trộn vào nguồn |
| Dữ liệu phiên/người chơi | Save, log, cài đặt cá nhân | Đường ghi riêng, không giả định có quyền ghi trong thư mục cài game |
| Tài liệu và chứng cứ | Quy tắc cấu trúc, phiếu kiểm thử, giấy phép | Giữ gần quy trình sử dụng, tránh chứa bí mật hoặc dữ liệu người thử |

“Thường không đưa vào Git” không có nghĩa được phép xóa ngay. Tệp chưa được lưu ở nơi khác, nguồn tác giả chưa xuất hoặc bản cấu hình chưa ghi nhận có thể là dữ liệu duy nhất. Đọc và đối chiếu trước khi dọn; với thay đổi lớn, chuẩn bị điểm khôi phục đã kiểm chứng.

### 2.1. Chuỗi nguồn tác giả → tài nguyên chạy → dữ liệu nhập

Một biểu tượng có thể đi qua chuỗi sau:

```mermaid
flowchart LR
    A["Nguồn vẽ có lớp"] --> B["Xuất ảnh đúng kích thước"]
    B --> C["Tài nguyên nguồn trong dự án"]
    C --> D["Thiết lập nhập và định danh"]
    D --> E["Dữ liệu engine tạo để chạy"]
    E --> F["Bản dựng mục tiêu"]
    C --> G["Manifest hoặc tham chiếu scene"]
    G --> F
    A --> H["Nguồn gốc và giấy phép"]
    H --> F
```

Các mũi tên là phụ thuộc để tái tạo hoặc bàn giao, không phải yêu cầu đặt mọi tệp vào một kho duy nhất. Ví dụ, tệp vẽ lớn ở kho mỹ thuật riêng vẫn hợp lý nếu dự án ghi được phiên bản nguồn, người sở hữu và đầu ra tương ứng. Chỉ ghi “ảnh đã xuất từ máy của An” là chưa đủ để người khác xuất lại.

Phân biệt hai loại thay đổi:

- **Đổi nội dung nguồn:** sửa hình vẽ, mesh hoặc âm thanh, sau đó xuất/nhập lại theo quy trình.
- **Đổi cách dùng trong game:** đổi vùng cắt, bộ lọc, cấu hình nén, vật liệu hoặc ánh xạ trong scene.

Một vấn đề mờ hình có thể đến từ cách nhập chứ không phải tệp vẽ. Nếu không biết nguồn của mỗi lớp, nhóm dễ chỉnh nhầm cache hoặc sửa một bản PNG không còn được game nạp.

### 2.2. Đối chiếu ngắn với engine

Trong Godot, tệp nguồn nhập và cấu hình `<asset>.import` không có cùng vai trò với cache trong `.godot/`. Tài liệu nhập hướng dẫn giữ cấu hình nhập để tái tạo nhất quán; cũng phân biệt cách nạp tài nguyên đã nhập với đọc tệp thô. Không viết logic game dựa trên tên tệp nội bộ của cache. [Godot: Import process](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/import_process.html).

Trong Unity, `.meta` chứa định danh và thông tin nhập của asset. Di chuyển trong Project window giúp engine xử lý tệp đi kèm; nếu thao tác ngoài editor phải bảo toàn cặp tương ứng. Xóa `.meta` rồi để sinh lại không phải thao tác dọn cache vô hại. [Unity 6.0: Asset metadata](https://docs.unity.com/en-us/engine/6000.0/manual/assets-and-media/import-assets/asset-metadata).

## 3. Chọn trục nhóm phù hợp với cách thay đổi

### 3.1. Nhóm theo loại tệp

Ví dụ:

```text
scripts/
scenes/
textures/
audio/
```

Cách này dễ hiểu khi dự án rất nhỏ hoặc một nhóm chuyên môn thường xử lý nhiều tệp cùng loại. Nhưng một thay đổi tính năng có thể chạy qua mọi nhánh. Khi có nhiều cơ chế, tên như `controller`, `manager`, `icon` bắt đầu lặp và người dùng phải đoán theo đường dẫn dài.

Không cần bỏ cách này chỉ vì nó “không hiện đại”. Nếu nó đáp ứng việc tìm kiếm và bàn giao của nhóm, giữ nó là lựa chọn hợp lý. Vấn đề xuất hiện khi nhánh theo loại trở thành hàng trăm tệp không còn chủ đề hoặc người sở hữu.

### 3.2. Nhóm theo tính năng

Ví dụ giả định:

```text
features/
  delivery/
    delivery_rules.mjs
    delivery_view.mjs
    delivery_icon.svg
  pause_menu/
    pause_menu.mjs
    pause_panel.svg
```

Các tệp thường thay đổi cùng nhau ở gần nhau. Một tính năng có thể có cả mã, scene, dữ liệu và tài nguyên đặc thù. Điều này không có nghĩa tính năng được quyền gọi mọi tính năng khác hoặc mang theo bản sao của từng thư viện.

Cần trả lời thêm:

- Điểm vào công khai của tính năng là gì?
- Luật và trình bày được tách bằng hợp đồng nào?
- Tài nguyên chỉ tính năng này dùng có cần công khai ra ngoài không?
- Nếu một hệ thống khác cần kết quả, nó nhận dữ liệu hay truy cập trực tiếp tệp nội bộ?

### 3.3. Cấu trúc kết hợp

Với nguyên mẫu có vài tính năng, thường có thể kết hợp:

```text
src/
  app/                   # ghép các phần và chọn điểm khởi động
  features/              # hành vi theo tính năng
  platform/              # I/O và API của môi trường chạy
  shared/                # hợp đồng nhỏ được nhiều nơi thật sự dùng
assets/
  runtime/               # dữ liệu/tài nguyên cần khi chạy
```

Đây là quy ước của ví dụ, không phải tên được mọi engine nhận biết. Trong một engine, các nhánh phải đặt dưới phần gốc engine quét và giữ các tên đặc biệt do engine quy định.

Godot gợi ý đặt tài nguyên gần scene liên quan và dùng tên nhất quán; đây là một điểm khởi đầu hữu ích, không phải lý do tạo một cây thư mục dùng chung bất chấp quy mô. [Godot: Project organization](https://docs.godotengine.org/en/stable/tutorials/best_practices/project_organization.html).

### 3.4. Khi nào một thứ thực sự thuộc `shared/`?

Đưa một thứ vào dùng chung khi có hợp đồng đủ ổn định và nhiều nơi có nhu cầu thật. Trước đó, để gần nơi sở hữu giúp dễ sửa hơn.

Ví dụ:

- Hai loại kiện dùng cùng phép tính trong một tính năng: vẫn có thể để trong `delivery/`.
- Nhiều tính năng dùng cùng giao thức định danh tài nguyên: có thể thành module nhỏ dùng chung.
- Một màn hình “có thể sẽ dùng lại”: chưa đủ bằng chứng để tạo hệ thống UI toàn cục.

Tên `utils`, `common` hoặc `core` không giải thích quyền phụ thuộc. Nếu một hàm trong `shared/` import ngược `features/delivery/`, nhóm phải kiểm tra xem đã vô tình chuyển chi tiết của một tính năng thành nền móng chung hay chưa.

## 4. Quy tắc tên, đường dẫn và danh tính tài nguyên

### 4.1. Đặt tên cho người đọc và máy chạy

Một bộ quy tắc nhỏ nên nêu:

- Cách viết tên tệp và thư mục; ngoại lệ do ngôn ngữ hoặc engine.
- Tên có thể dự đoán từ tính năng hoặc kiểu tài nguyên.
- Cách biểu diễn biến thể có ý nghĩa, như `delivery_icon_disabled`, thay vì `icon_new_final_2`.
- Phân biệt tên phục vụ người chơi với tên nội bộ.
- Cách xử lý đổi tên chỉ khác hoa/thường trên máy và hệ thống build mục tiêu.

Ví dụ của bài dùng tên ASCII chữ thường và dấu gạch dưới cho tệp mới, cùng đuôi `.mjs` cho module. Đây là quyết định để người học tập trung vào ranh giới, không phải yêu cầu người chơi phải thấy chữ không dấu.

Đường dẫn `assets/runtime/markers.json` và `Assets/Runtime/markers.json` có thể không tương đương trên môi trường khác. Đừng dùng việc “chạy được trên máy tôi” làm bằng chứng rằng tên khớp trong bản xuất. Cách chắc hơn là thử từ bản checkout hoặc thư mục bàn giao sạch trên mục tiêu cần hỗ trợ.

### 4.2. Tách ID nội dung khỏi đường dẫn vật lý khi có lý do

Mã có thể tham chiếu:

```text
delivery.presentation
```

Một catalog ánh xạ ID ấy sang:

```text
assets/runtime/delivery_markers.json
```

Khi đổi chỗ tệp, nếu hợp đồng ID giữ nguyên, nơi cần sửa có thể chỉ là catalog và tài liệu liên quan. Nhưng catalog cũng là dữ liệu phải kiểm tra: ID trùng, thiếu tệp hoặc ánh xạ tới loại dữ liệu sai vẫn làm hỏng bản chạy.

Không cần bọc mọi tệp bằng một hệ thống ID tự chế. Các engine đã có cơ chế định danh/tham chiếu riêng; trước khi thêm lớp mới hãy biết nó giải quyết nhu cầu gì. Bài dùng catalog nhỏ vì muốn minh họa sự khác nhau giữa **định danh phục vụ mã** và **vị trí phục vụ đóng gói**.

### 4.3. Đường dẫn tương đối phải có điểm gốc

“Dùng đường dẫn tương đối” chưa đủ. Tương đối từ:

- thư mục làm việc hiện tại của terminal;
- nơi đặt module;
- gốc dự án;
- gốc tài nguyên do engine cung cấp;
- hay gốc một gói đã build?

Mẫu dùng URL của `main.mjs` để xác định gốc dự án. Vì thế chạy tệp từ terminal đang ở thư mục khác không làm thay đổi nơi tìm catalog. Trong game thật, định nghĩa tương tự phải khớp cách đóng gói và API của nền tảng; không giả định thư mục làm việc sẽ luôn là thư mục chứa game.

## 5. Chiều phụ thuộc phải rõ hơn vị trí tệp

Với nguyên mẫu trong bài, đồ thị mong muốn là:

```mermaid
flowchart TD
    A["app/main: ghép chương trình"] --> B["delivery/rules: luật thuần"]
    A --> C["platform/terminal: đọc và trình bày"]
    C --> D["shared/resource_catalog: tra ID"]
    C --> E["assets/runtime: catalog và ký hiệu"]
    F["tests: kiểm chứng hợp đồng"] --> B
    F --> D
    G["Nguồn tác giả nếu bổ sung"] --> E
```

Điểm quan trọng:

- `rules` không đọc tệp, không ghi terminal và không biết glyph của nhân vật.
- `resource_catalog` không import luật giao hàng; nó chỉ kiểm tra/tra một ánh xạ nhỏ.
- `terminal` biết cách đọc JSON và biến dữ liệu thành dòng hiển thị.
- `main` là nơi các phần được ghép, không phải nơi chép lại toàn bộ luật.
- Kiểm thử có thể gọi luật mà không cần một cửa sổ game hoặc tài nguyên hình ảnh thật.

Một thư mục không tự ngăn import sai. Nhóm có thể bắt đầu bằng rà import và kiểm thử, sau đó thêm công cụ kiểm tra kiến trúc khi đã có nhu cầu. Không nên dựng nhiều tầng abstraction chỉ để cây thư mục trông chuyên nghiệp.

### 5.1. Mã editor và mã runtime

Công cụ tạo màn, đổi tên hàng loạt hoặc quét asset phục vụ lúc soạn nội dung có thể dùng API không tồn tại trong bản chạy. Chúng phải có ranh giới riêng; runtime chỉ nhận đầu ra đã chuẩn bị, không gọi editor để tạo nội dung trong phiên chơi.

Một số tên thư mục có ý nghĩa riêng. Ví dụ, Unity dùng tên `Editor` cho mã phục vụ editor; tên này không phải một nhãn tùy ý để chứa script điều khiển nhân vật. Tra bảng tên dành riêng trước khi chọn cấu trúc hoặc đổi tên các nhánh. [Unity 6.0: Reserved folder name reference](https://docs.unity.com/en-us/engine/6000.0/manual/get-started/project-configuration/special-folders).

### 5.2. Lưu game không thuộc tài nguyên chỉ đọc

Tệp cấu hình mặc định có thể đi cùng bản dựng, còn save của người chơi phải ghi vào nơi nền tảng cho phép. Không ghi kết quả chơi đè lên `assets/runtime/level.json`, rồi ngạc nhiên khi bản cài không có quyền ghi hoặc lần chơi sau mất dữ liệu gốc.

Tách trong thiết kế:

- **Default:** nội dung ban đầu do nhóm phát hành.
- **Session state:** trạng thái hiện tại trong bộ nhớ.
- **Persistent user data:** dữ liệu được lưu theo người dùng/thiết bị, với phiên bản schema và xử lý lỗi riêng.

Mẫu dưới đây chỉ có session state. Nó không tạo save hoặc ghi tệp, để bài học tập trung vào tổ chức nguồn và nạp tài nguyên.

## 6. Ví dụ hoàn chỉnh: dự án “Chuyến thư cuối đường”

### 6.1. Phạm vi và cây tệp có thể chạy

Người chơi đi trên năm ô, từ ô 0 đến ô 4. Kiện nằm ở ô 2, trạm ở ô 4. Các lệnh hợp lệ là `left`, `right`, `pick`, `deliver`; mỗi hành động được chấp nhận tốn một lượt. Có sáu lượt, giao thành công ở lượt cuối vẫn thắng. Lệnh sai hoặc không hợp lệ trong trạng thái hiện tại không làm mất lượt.

Đây là mô hình game dòng lệnh, không có đồ họa hay mạng. JSON chứa ký hiệu và thông báo để chứng minh luật không phụ thuộc vào đường dẫn tài nguyên. Người học cần Node.js hỗ trợ ES modules và module kiểm thử tích hợp; ví dụ không cài gói ngoài.

Tạo các tệp sau trong một thư mục thực hành mới của riêng bạn, không chép đè dự án đang làm:

```text
last_mail/
├── package.json
├── assets/
│   └── runtime/
│       ├── catalog.json
│       └── delivery_markers.json
├── src/
│   ├── app/
│   │   └── main.mjs
│   ├── features/
│   │   └── delivery/
│   │       └── rules.mjs
│   ├── platform/
│   │   └── terminal.mjs
│   └── shared/
│       └── resource_catalog.mjs
└── tests/
    └── delivery.test.mjs
```

Tám tệp có nội dung đầy đủ ở dưới. Không cần hình PNG, âm thanh, dữ liệu tải từ mạng hoặc tệp được tạo trước bằng một editor.

### 6.2. Khai báo lệnh chạy

`package.json`:

```json
{
  "name": "last-mail-layout-demo",
  "private": true,
  "version": "1.0.0",
  "scripts": {
    "start": "node src/app/main.mjs",
    "test": "node --test tests/delivery.test.mjs"
  }
}
```

`private` ở đây là khai báo của gói mẫu, không phải cơ chế bảo vệ tệp hay giấy phép. Không có dependency cần tải. Đuôi `.mjs` làm rõ loại module; các import tương đối trong mã ghi đủ phần mở rộng. [Node.js: ECMAScript modules](https://nodejs.org/api/esm.html).

### 6.3. Luật chơi chỉ sở hữu dữ liệu của phiên

`src/features/delivery/rules.mjs`:

```javascript
export function createGame(config) {
  const { length, parcelAt, depotAt, budget } = config;
  if (!Number.isInteger(length) || length < 3 ||
      !Number.isInteger(parcelAt) || parcelAt < 0 || parcelAt >= length ||
      !Number.isInteger(depotAt) || depotAt < 0 || depotAt >= length ||
      parcelAt === depotAt || !Number.isInteger(budget) || budget < 1) {
    throw new TypeError("Invalid delivery config");
  }
  return Object.freeze({
    config: Object.freeze({ length, parcelAt, depotAt, budget }),
    position: 0,
    carrying: false,
    delivered: false,
    remaining: budget,
    phase: "playing"
  });
}

function result(state, type) {
  return { state, events: [Object.freeze({ type })] };
}

export function dispatch(state, action) {
  if (state.phase !== "playing") return result(state, "closed");
  if (!["left", "right", "pick", "deliver"].includes(action)) {
    return result(state, "unknown_action");
  }

  let next = { ...state };
  let event;
  if (action === "left" || action === "right") {
    const position = state.position + (action === "right" ? 1 : -1);
    if (position < 0 || position >= state.config.length) {
      return result(state, "outside_lane");
    }
    next.position = position;
    event = "moved";
  } else if (action === "pick") {
    if (state.carrying || state.position !== state.config.parcelAt) {
      return result(state, "cannot_pick");
    }
    next.carrying = true;
    event = "picked";
  } else {
    if (!state.carrying || state.position !== state.config.depotAt) {
      return result(state, "cannot_deliver");
    }
    next.carrying = false;
    next.delivered = true;
    event = "delivered";
  }

  next.remaining -= 1;
  if (next.delivered) next.phase = "won";
  else if (next.remaining === 0) next.phase = "lost";
  next = Object.freeze(next);
  return result(next, event);
}
```

`config` là bản chốt của phiên, không phải tham chiếu để một editor tiếp tục đổi trong lúc chơi. Module chỉ nhận/đưa dữ liệu; muốn dùng cùng luật cho menu hoặc renderer khác thì không phải giả lập terminal.

Lệnh không được nhận trả lại đúng đối tượng `state` cũ. Đây là một hợp đồng tiện kiểm tra cho ví dụ, không phải yêu cầu mọi game phải dùng state bất biến. Mục tiêu ở đây là không có đường ẩn sửa dữ liệu khi một lệnh bị từ chối.

### 6.4. Catalog nối ID logic với đường dẫn

`assets/runtime/catalog.json`:

```json
{
  "version": 1,
  "resources": {
    "delivery.presentation": "assets/runtime/delivery_markers.json"
  }
}
```

`src/shared/resource_catalog.mjs`:

```javascript
export function resolveResource(catalog, id) {
  if (!catalog || catalog.version !== 1 ||
      !catalog.resources || typeof catalog.resources !== "object" ||
      Array.isArray(catalog.resources)) {
    throw new TypeError("Invalid resource catalog");
  }
  if (!Object.hasOwn(catalog.resources, id)) {
    throw new Error(`Missing resource ID: ${id}`);
  }
  const path = catalog.resources[id];
  if (typeof path !== "string" || !path.startsWith("assets/runtime/") ||
      path.includes("\\") || path.includes("?") || path.includes("#") ||
      path.split("/").some(part => part === "" || part === "." || part === "..") ||
      !/^[a-z0-9_./-]+$/.test(path) || !path.endsWith(".json")) {
    throw new TypeError(`Invalid resource path for: ${id}`);
  }
  return path;
}
```

Quy tắc đường dẫn là quy ước đóng gói hẹp của bài. Nó không phải bộ nạp cho URL tùy ý, không duyệt thư mục và không được xem là cơ chế bảo vệ trước mọi dữ liệu không tin cậy. Khi nội dung đến từ bên ngoài, cần một thiết kế kiểm tra đầu vào riêng theo mô hình đe dọa của sản phẩm.

`assets/runtime/delivery_markers.json`:

```json
{
  "title": "Chuyến thư cuối đường",
  "glyphs": {
    "empty": ".",
    "player": "P",
    "parcel": "*",
    "depot": "D"
  },
  "messages": {
    "moved": "Đã đi một ô.",
    "picked": "Đã nhận kiện.",
    "delivered": "Đã giao kiện.",
    "closed": "Phiên đã kết thúc, không nhận thêm lệnh.",
    "unknown_action": "Lệnh không được hỗ trợ.",
    "outside_lane": "Không thể đi ra ngoài đường.",
    "cannot_pick": "Không có kiện có thể nhận ở đây.",
    "cannot_deliver": "Cần mang kiện tới đúng trạm."
  }
}
```

Ký hiệu là tài nguyên trình bày. Đổi `P` thành `@` không được làm nhân vật di chuyển khác hoặc nhận thêm lượt. Tên ID `delivery.presentation` ổn định trong mã; đường dẫn chỉ có một bản ghi trong catalog.

### 6.5. Đọc tài nguyên và trình bày ở rìa chương trình

`src/platform/terminal.mjs`:

```javascript
import { readFile } from "node:fs/promises";
import { resolveResource } from "../shared/resource_catalog.mjs";

export async function readPresentation(projectRoot) {
  const catalogURL = new URL("assets/runtime/catalog.json", projectRoot);
  const catalog = JSON.parse(await readFile(catalogURL, "utf8"));
  const path = resolveResource(catalog, "delivery.presentation");
  const data = JSON.parse(await readFile(new URL(path, projectRoot), "utf8"));
  const keys = ["empty", "player", "parcel", "depot"];
  if (typeof data.title !== "string" || !data.glyphs || !data.messages ||
      keys.some(key => typeof data.glyphs[key] !== "string" ||
        data.glyphs[key].length !== 1) ||
      Object.values(data.messages).some(value => typeof value !== "string")) {
    throw new TypeError("Invalid delivery presentation");
  }
  return data;
}

export function formatState(state, presentation) {
  const cells = Array(state.config.length).fill(presentation.glyphs.empty);
  cells[state.config.depotAt] = presentation.glyphs.depot;
  if (!state.carrying && !state.delivered) {
    cells[state.config.parcelAt] = presentation.glyphs.parcel;
  }
  cells[state.position] = presentation.glyphs.player;
  return `${cells.join(" ")} | carrying=${state.carrying} ` +
    `remaining=${state.remaining} phase=${state.phase}`;
}

export function formatEvent(event, presentation) {
  return presentation.messages[event.type] ?? event.type;
}
```

Mẫu chỉ chấp nhận glyph một ký tự đơn giản để cột terminal dễ đọc; không tuyên bố mọi ký tự Unicode đều có cùng độ rộng. Thông báo thiếu một mã sự kiện sẽ hiện mã nội bộ thay vì làm hỏng trạng thái. Đây là fallback phục vụ kiểm tra mẫu, không phải tiêu chuẩn giao diện khi phát hành.

Khi JSON sai cú pháp hoặc thiếu tệp, việc khởi động thất bại rõ ràng. Không âm thầm thay bằng dữ liệu mặc định rồi để người thử tưởng đang xem bộ tài nguyên mới.

### 6.6. Điểm khởi động ghép các phần

`src/app/main.mjs`:

```javascript
import { createGame, dispatch } from "../features/delivery/rules.mjs";
import { readPresentation, formatState, formatEvent }
  from "../platform/terminal.mjs";

const projectRoot = new URL("../../", import.meta.url);
try {
  const presentation = await readPresentation(projectRoot);
  let state = createGame({ length: 5, parcelAt: 2, depotAt: 4, budget: 6 });
  const supplied = process.argv.slice(2);
  const actions = supplied.length > 0
    ? supplied
    : ["right", "right", "pick", "right", "right", "deliver"];
  console.log(presentation.title);
  console.log(formatState(state, presentation));
  for (const action of actions) {
    const report = dispatch(state, action);
    state = report.state;
    console.log(`${action}: ${report.events.map(event =>
      formatEvent(event, presentation)).join(" ")}`);
    console.log(formatState(state, presentation));
  }
} catch (error) {
  console.error(`Không khởi động được mẫu: ${error.message}`);
  process.exitCode = 1;
}
```

Gốc được suy từ vị trí của module, không từ `process.cwd()`. Không có đường dẫn tuyệt đối chứa tên ổ đĩa hoặc tên tài khoản của tác giả. `main` chọn cấu hình của ví dụ và quản lý việc in; không tự tính lại điều kiện giao thành công.

### 6.7. Kiểm thử đặt ngoài mã chạy nhưng gọi cùng hợp đồng

`tests/delivery.test.mjs`:

```javascript
import test from "node:test";
import assert from "node:assert/strict";
import { createGame, dispatch } from "../src/features/delivery/rules.mjs";
import { resolveResource } from "../src/shared/resource_catalog.mjs";

const config = { length: 5, parcelAt: 2, depotAt: 4, budget: 6 };

function play(actions) {
  return actions.reduce((state, action) => dispatch(state, action).state,
    createGame(config));
}

test("giao đúng ở lượt cuối vẫn thắng", () => {
  const state = play(["right", "right", "pick", "right", "right", "deliver"]);
  assert.equal(state.phase, "won");
  assert.equal(state.remaining, 0);
  assert.equal(state.delivered, true);
  assert.equal(state.carrying, false);
});

test("lệnh bị từ chối giữ nguyên dữ liệu", () => {
  const state = createGame(config);
  for (const action of ["left", "pick", "deliver", "jump"]) {
    assert.equal(dispatch(state, action).state, state);
    assert.equal(state.remaining, 6);
  }
});

test("hết lượt khi chưa giao thì thua; phiên đóng không đổi", () => {
  const lost = play(["right", "left", "right", "left", "right", "left"]);
  assert.equal(lost.phase, "lost");
  assert.equal(dispatch(lost, "right").state, lost);
  const won = play(["right", "right", "pick", "right", "right", "deliver"]);
  assert.equal(dispatch(won, "deliver").state, won);
});

test("cấu hình sai bị phát hiện trước khi chơi", () => {
  assert.throws(() => createGame({ ...config, parcelAt: 4 }), TypeError);
  assert.throws(() => createGame({ ...config, budget: 0 }), TypeError);
});

test("ID tài nguyên giữ nguyên khi đổi thư mục vật lý", () => {
  const id = "delivery.presentation";
  const before = { version: 1, resources: { [id]:
    "assets/runtime/delivery_markers.json" } };
  const after = { version: 1, resources: { [id]:
    "assets/runtime/ui/delivery_markers.json" } };
  assert.equal(resolveResource(before, id), before.resources[id]);
  assert.equal(resolveResource(after, id), after.resources[id]);
  assert.throws(() => resolveResource(after, "missing.id"), /Missing resource ID/);
  assert.throws(() => resolveResource({ version: 2, resources: {} }, id), TypeError);
  assert.throws(() => resolveResource({ version: 1, resources: {
    [id]: "assets/runtime/../private.json" } }, id), TypeError);
});
```

Từ gốc `last_mail/`, chạy:

```text
node --test tests/delivery.test.mjs
node src/app/main.mjs
node src/app/main.mjs left right right pick right right deliver
```

Lượt mẫu đi qua chuỗi:

| Mốc | Vị trí | Mang kiện | Lượt còn | Kết quả |
| --- | ---: | --- | ---: | --- |
| Khởi tạo | 0 | Không | 6 | Đang chơi |
| `right` | 1 | Không | 5 | Đang chơi |
| `right` | 2 | Không | 4 | Đang chơi |
| `pick` | 2 | Có | 3 | Đang chơi |
| `right` | 3 | Có | 2 | Đang chơi |
| `right` | 4 | Có | 1 | Đang chơi |
| `deliver` | 4 | Không | 0 | Thắng |

Dòng trạng thái cuối là:

```text
. . . . P | carrying=false remaining=0 phase=won
```

Trạm bị ký hiệu người chơi che trên dòng này là chính sách render của ví dụ; dữ liệu `depotAt` không biến mất. Nếu cần thể hiện cả hai, thêm glyph hoặc dòng chú giải trong bộ trình bày, không sửa luật giao.

Lệnh `left` ở đầu ví dụ thứ ba bị từ chối tại ô 0, vì vậy phần đường đi sau vẫn đủ sáu lượt để thắng. Sau khi kết thúc, thêm lệnh không làm mở lại phiên hay nhận kiện lần nữa.

### 6.8. Vì sao chia như vậy và kiểm tra được gì?

1. **Luật ở một nơi:** thay ngân sách hoặc thứ tự xét thắng/thua được kiểm tra qua cùng `dispatch` mà chương trình chạy dùng.
2. **Tài nguyên không chảy ngược vào luật:** glyph chỉ đổi dòng hiển thị, không quyết định `position` hay `phase`.
3. **Điểm gốc tài nguyên có chủ đích:** `import.meta.url` giúp tránh lỗi do thư mục terminal hiện tại khác gốc dự án.
4. **ID giảm phạm vi đổi đường dẫn:** di chuyển tệp dữ liệu có thể giữ nguyên nơi gọi `delivery.presentation`.
5. **Bộ điều hợp có thể thay:** renderer đồ họa có thể dùng `state` và `events`, còn đọc tệp/ghi terminal không đi vào module luật.

Bộ kiểm thử ID chưa chứng minh tệp vật lý tồn tại. Sau khi di chuyển thật, phải chạy điểm vào để buộc loader mở tài nguyên ở vị trí mới. Đây là khác biệt giữa kiểm thử hợp đồng tra ID và smoke test của một dự án đã đóng gói.

### 6.9. Thử một lần đổi tài nguyên có kiểm soát

Trên bản sao thực hành của mẫu:

1. Ghi lại kết quả lượt mẫu và danh sách tệp trước đổi.
2. Tạo nhánh con `assets/runtime/ui/`, chuyển **một** tệp `delivery_markers.json` vào đó.
3. Cập nhật duy nhất đường dẫn tương ứng trong catalog; giữ ID cũ.
4. Chạy kiểm thử và chạy `main.mjs` từ gốc dự án.
5. Chạy lại `main.mjs` bằng đường dẫn tới tệp khi terminal đang ở một thư mục khác.
6. Đối chiếu đầu ra và rà thay đổi: luật không nên bị sửa chỉ để phục vụ lần chuyển chỗ này.

Không giữ đồng thời bản cũ để “cho chắc” trong vùng runtime mà không biết bản nào đang được nạp. Có thể lưu bản khôi phục ngoài tập đầu vào chạy; bản sao runtime dễ khiến thử nghiệm đi qua tệp cũ mà tưởng chuyển chỗ đã thành công.

Nếu catalog đã trỏ mới nhưng tệp chưa chuyển, loader báo lỗi và chương trình không khởi động. Đó là một lỗi cấu trúc cần sửa đúng cặp, không phải lý do viết thêm một đường tìm kiếm tự động khắp dự án.

## 7. Đưa cấu trúc vào dự án có engine và nhiều người

### 7.1. Thư mục nguồn, thư mục build và cache

Đầu ra build có thể cần lưu để người thử chơi, nhưng nên nhận diện bằng mã bản dựng, nền tảng và nguồn tạo. Đặt một bản export cũ trong vùng quét tài nguyên có thể khiến engine nhập lại sản phẩm của chính nó, tăng kích thước hoặc gây nhầm khi tìm tệp.

Ví dụ cấu trúc cấp kho cho một dự án lớn hơn:

```text
repository/
  game/           # gốc dự án mà engine hoặc công cụ chạy nhận biết
  authoring/      # nguồn sản xuất nội dung, theo chính sách nhóm
  docs/           # cách dựng, quyết định cấu trúc, chứng cứ thử
  tools/          # công cụ của dự án, không tự là runtime
  artifacts/      # đầu ra do quy trình quản lý, không phải nguồn chuẩn
```

Đây không phải đề nghị di chuyển ngay một dự án đã tồn tại. Trước khi áp dụng, kiểm tra giới hạn engine, importer, plugin, package và quy trình build. Với Unity, các thư mục gốc mặc định có vai trò riêng; chẳng hạn `Library` là cache cục bộ, không phải nơi cất nguồn do nhóm soạn. [Unity 6.0: Default project directories](https://docs.unity.com/en-us/engine/6000.0/manual/get-started/project-configuration/default-directories).

### 7.2. Ignore không phải giấy phép xóa hoặc công cụ bảo mật

Một `.gitignore` chỉ là một phần chính sách. Quy tắc ignore không tự bỏ theo dõi tệp đã có trong Git và không thu hồi bí mật từng được đưa vào lịch sử. Cần kiểm tra trạng thái thực tế, chính sách lưu trữ và quy trình xử lý sự cố riêng. [Git: gitignore](https://git-scm.com/docs/gitignore).

Với Godot, danh sách cache cần loại khỏi quản lý phiên bản thay đổi theo thế hệ engine; không chép một mẫu ignore cũ sang mọi dự án. Tài liệu hiện hành phân biệt các bản trước và sau Godot 4.1. [Godot: Version control systems](https://docs.godotengine.org/en/stable/tutorials/best_practices/version_control_systems.html).

Một bảng chính sách của nhóm nên có cả “giữ ở đâu” và “tại sao”, không chỉ có cột “xóa”. Với tệp lớn, cân nhắc cơ chế lưu trữ nhị phân phù hợp và kiểm chứng người nhận lấy được nội dung thật, thay vì chỉ có một tệp con trỏ.

### 7.3. Tài nguyên bên thứ ba và giấy phép

Giữ dấu vết tối thiểu:

- Gói hoặc tác giả nguồn, phiên bản và nơi nhận.
- Giấy phép hoặc điều khoản áp dụng cho đúng tài nguyên.
- Tệp đã sửa so với gói ban đầu.
- Dòng ghi công hoặc hạn chế đóng gói cần thực hiện.

Thư mục `third_party/` giúp nhận diện nguồn gốc nhưng không tự cấp quyền sử dụng. Không tự chép tài nguyên từ một game khác để làm bài mẫu. Các ký hiệu và luật của “Chuyến thư cuối đường” trong bài là ví dụ tự xây dựng.

Không sửa trực tiếp một gói phụ thuộc rồi quên ghi nhận: lần cập nhật sau có thể ghi đè thay đổi hoặc không ai tái tạo được. Nếu cần vá, lưu bản vá và cách áp dụng, hoặc tạo một nhánh do nhóm sở hữu theo quy trình đã chọn.

### 7.4. Di chuyển tệp là một thay đổi có nghiệm thu

Một kế hoạch chuyển chỗ nên nêu rõ:

| Trước khi đổi | Trong khi đổi | Sau khi đổi |
| --- | --- | --- |
| Xác định đúng phạm vi, trạng thái công việc chưa lưu | Chuyển một nhóm có ý nghĩa, giữ metadata/định danh | Mở scene và chạy điểm vào thật |
| Ghi bản chạy nền và nguồn khôi phục | Sửa catalog, import hoặc tham chiếu cần thiết | Chạy kiểm thử và kiểm tra tài nguyên thiếu |
| Biết công cụ nào quản lý quan hệ asset | Không trộn đổi luật với chuyển thư mục | Kiểm tra diff và bản dựng mục tiêu |
| Thông báo người đang sửa cùng vùng | Không tạo hai chủ sở hữu nguồn chuẩn | Bàn giao bản đồ mới và phần chưa kiểm tra |

Đổi tên hàng trăm tệp trong lúc người khác đang sửa chúng tạo chi phí hợp nhất lớn dù không đổi gameplay. Khi chưa có lý do cụ thể, cải tiến một vùng đang gây lỗi thường hữu ích hơn tái tổ chức toàn bộ dự án theo một mẫu vừa đọc.

## Lỗi thường gặp và cách sửa

| Cách làm hoặc biểu hiện | Hệ quả | Hướng sửa cụ thể |
| --- | --- | --- |
| Dùng `final`, `final_new`, `backup2` làm danh tính bản đang chạy | Không biết tệp nào là nguồn chuẩn, sửa nhầm bản sao | Chọn một đường nguồn chuẩn; dùng quản lý phiên bản hoặc kho artifact cho lịch sử |
| Đưa mọi mã tiện dùng vào `shared/` | Phụ thuộc vòng, chi tiết tính năng rò thành API chung | Ghi người sở hữu, người gọi và hợp đồng; giữ thứ chỉ một nơi dùng cạnh tính năng |
| Viết đường dẫn tuyệt đối tới máy tác giả | Bản bàn giao thiếu tài nguyên hoặc chỉ chạy ở một tài khoản | Chọn gốc tài nguyên có định nghĩa, tra qua API/manifest phù hợp |
| Bỏ mọi tệp “tự sinh” mà không đọc vai trò | Mất metadata hoặc cấu hình nhập cần để khôi phục asset | Phân loại source/config/cache theo đúng engine và phiên bản |
| Đổi tên asset ngoài quy trình engine, bỏ tệp đi kèm | Tham chiếu scene/prefab có thể bị đứt hoặc ID sinh lại | Dùng quy trình move/rename của engine; kiểm tra định danh và tham chiếu sau đổi |
| Để save và log người thử trong vùng nguồn phát hành | Dữ liệu cá nhân lẫn vào kho, bản dựng không ghi được | Thiết kế đường dữ liệu người dùng riêng; làm sạch dữ liệu thử theo quy trình được phép |
| Cho runtime import công cụ editor | Chạy trong editor nhưng hỏng hoặc thiếu API khi build | Tách mã authoring và runtime; thử bản xuất có điều kiện đại diện |
| Giữ hai asset cùng nội dung ở hai đường rồi sửa luân phiên | Hai tính năng tưởng dùng chung nhưng dần khác nhau | Chọn bản sở hữu; nếu tách biến thể thì đặt tên và ghi lý do tách |

## Bài thực hành

### Bài 1. Phân loại để có thể bàn giao

Một nguyên mẫu có các mục sau: `player_rules.gd`, `player.tscn`, `player.png`, `player.png.import`, `.godot/`, `player_source.kra`, `test_run.log`, `web_export.zip` và `asset_license.txt`.

Đề bài không yêu cầu xóa hay di chuyển tệp thật. Lập bảng gồm vai trò, nơi giữ đề xuất và điều cần xác minh trước khi quyết định có đưa vào gói nguồn bàn giao hay không. Phân biệt rõ cấu hình nhập và cache; ghi chính sách riêng cho log có thể chứa dữ liệu người thử.

### Bài 2. Di chuyển tài nguyên mà không sửa luật

Dùng nguyên mẫu trong bài làm dữ kiện. Nhóm muốn chuyển `delivery_markers.json` vào `assets/runtime/ui/` và thay glyph người chơi từ `P` thành `@`.

Nộp:

1. Đường dẫn trước/sau và đúng mục catalog phải đổi.
2. Hai thành phần mã không cần sửa chỉ vì lần chuyển này.
3. Đầu ra trạng thái cuối kỳ vọng.
4. Một kiểm tra phát hiện catalog trỏ mới nhưng tệp còn nằm ở chỗ cũ.
5. Một kiểm tra tránh kết luận sai do terminal đang ở đúng gốc một cách tình cờ.

### Bài 3. Chọn ranh giới cho tính năng mới

Dự án mẫu cần thêm bảng tổng kết cuối phiên. Bảng nhận `phase`, số lượt đã dùng và việc đã giao kiện; nó không thêm luật hay lưu kết quả lên mạng. Người thiết kế muốn dùng một bộ thông báo riêng cho bảng tổng kết.

Đề xuất vị trí cho mã trình bày và tài nguyên, đường dữ liệu đi từ luật tới bảng tổng kết, và điều kiện nào mới đáng đưa một phần vào `shared/`. Chỉ ra một import sai chiều cần tránh. Đưa ra hai ca nghiệm thu: thắng đúng lượt cuối và thua khi chưa giao.

### Bài 4. Rà gói bàn giao trên môi trường phân biệt hoa/thường

Nguyên mẫu độc lập “Đảo Đèn” có các dữ kiện sau. Đây là bản đồ để phân tích, không phải yêu cầu sửa dự án thật:

| Dữ kiện | Giá trị hiện tại |
| --- | --- |
| Điểm vào | `src/app/main.mjs` |
| Mã luật | `src/features/beacon/rules.mjs` |
| Catalog | `assets/runtime/catalog.json`, ánh xạ `beacon.sign` tới `assets/runtime/sign.json` |
| Tệp ký hiệu thực trong nguồn | `assets/runtime/Sign.json`, chữ `S` viết hoa |
| Quy tắc đóng gói | Chép nguyên đường dẫn của `src/**/*.mjs` và chỉ tệp JSON catalog; không chép JSON khác |
| Import trong luật | `import { label } from "../../../tools/editor/preview.mjs"` |
| Module preview | Chỉ gọi được API editor, dùng để xem trước lời văn; không có trong bản chạy |
| Nguồn vẽ và log | `authoring/sign.kra` cần giữ để xuất lại; `logs/session.txt` chứa tên người thử |

Nhóm yêu cầu gói chạy không có công cụ editor hay log cá nhân, có đủ ký hiệu đúng bản, và chạy được khi terminal ở thư mục bất kỳ. Chưa có phép thử trên máy đích. Không được kết luận thành công từ việc nhìn thấy tệp trong kho nguồn.

Nộp bảng chỉ ra **ba lỗi độc lập** đang chặn gói chạy, bản sửa tối thiểu cho từng lỗi và ca kiểm tra bắt được lỗi đó. Đề xuất cách xử lý nguồn vẽ/log mà không xóa dữ liệu duy nhất, rồi lập một quy trình nghiệm thu bốn bước. Đầu ra cần phân biệt kiểm thử luật, kiểm tra gói tài nguyên và việc thật sự chạy bản bàn giao; không dùng giải pháp chép toàn bộ kho vào bản chạy.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Một bảng hợp lý như sau, nhưng vị trí cụ thể phải khớp dự án:

| Mục | Vai trò và đề xuất | Xác minh |
| --- | --- | --- |
| `player_rules.gd` | Mã nguồn của tính năng người chơi | Đúng bản đang được scene sử dụng, không chỉ là bản thử |
| `player.tscn` | Scene do nhóm soạn | Tham chiếu script, texture và tài nguyên còn nguyên |
| `player.png` | Tài nguyên nguồn dùng khi nhập | Đúng phiên bản đã xuất, biết nguồn và giấy phép |
| `player.png.import` | Cấu hình/metadata nhập | Giữ theo quy tắc Godot của dự án, không gộp với cache |
| `.godot/` | Cache cục bộ trong dòng Godot đang xét | Đối chiếu đúng phiên bản và khả năng tái tạo; không lấy cache làm nguồn sửa |
| `player_source.kra` | Nguồn mỹ thuật | Có nơi lưu, người sở hữu và cách xuất ra ảnh tương ứng |
| `test_run.log` | Chứng cứ phiên thử | Rà dữ liệu nhạy cảm, phạm vi chia sẻ và thời hạn giữ |
| `web_export.zip` | Artifact bản dựng | Gắn mã bản dựng/nền tảng, giữ riêng nguồn để tránh nhập lặp |
| `asset_license.txt` | Điều kiện sử dụng | Đúng tài nguyên, đáp ứng ghi công và quyền phân phối |

Chỉ từ tên tệp chưa thể kết luận log an toàn hoặc nguồn mỹ thuật đã được lưu nơi khác. Đó là những mục phải kiểm tra trước bàn giao, không được tự lấp bằng giả định.

**Bài 2.** Catalog giữ khóa `delivery.presentation`, đổi giá trị thành `assets/runtime/ui/delivery_markers.json`. Trong JSON chuyển đi, đổi `glyphs.player` thành `@`. `rules.mjs` và nơi gọi ID trong `terminal.mjs` không cần sửa. Dòng cuối phải là `. . . . @ | carrying=false remaining=0 phase=won`.

Chạy `main.mjs` để loader thực sự mở catalog và tệp đích, không chỉ chạy kiểm thử pure tra ID. Thử khởi động bằng đường dẫn tới `main.mjs` từ một thư mục khác; với cấu trúc đúng, gốc tài nguyên vẫn được tính từ vị trí module. Nếu thiếu tệp đích, chương trình phải báo không khởi động được, không âm thầm tìm bản cũ.

**Bài 3.** Vì là trình bày đặc thù kết quả giao hàng, có thể đặt module cạnh tính năng hoặc trong adapter trình bày hiện có; không đưa lời văn vào luật. Tài nguyên thông báo có thể ở một nhánh runtime của tính năng và có một ID trong catalog. Điểm ghép nhận state đã xác nhận, tính số lượt đã dùng bằng `config.budget - remaining`, rồi gọi bảng tổng kết.

Tránh `rules.mjs` import module bảng tổng kết, hoặc module catalog import ngược luật giao hàng. Chỉ tách một bộ định dạng dùng chung khi tính năng khác có cùng hợp đồng thật, không chỉ vì tương lai có thể cần. Với thắng lượt cuối, bảng phải ghi thắng và 6 lượt đã dùng; với chuỗi đi qua lại sáu bước chưa giao, bảng ghi thua và 6 lượt đã dùng. Cả hai không sửa `remaining` hay mở lại phiên.

**Bài 4.** Ba lỗi phải được sửa ở ba ranh giới, không giải quyết bằng một bản sao dự phòng:

| Lỗi | Bản sửa tối thiểu phù hợp dữ kiện | Ca kiểm tra cần có |
| --- | --- | --- |
| Catalog ghi `sign.json` nhưng nguồn là `Sign.json` | Chốt tên chữ thường `sign.json`, đổi tên có kiểm soát và giữ đúng catalog; rà diff để biết chỉ còn một nguồn ký hiệu | So khớp đường dẫn theo từng ký tự trên danh sách tệp của gói, rồi thử nạp trên môi trường phân biệt hoa/thường |
| Quy tắc gói chỉ lấy catalog, bỏ dữ liệu catalog tham chiếu | Thêm đúng `assets/runtime/sign.json` vào tập đầu vào của gói; hoặc định nghĩa một quy tắc kiểm tra được cho tập tài nguyên runtime đã chọn | Tạo gói sạch không dùng tệp bên ngoài; bắt lỗi nếu một ID cần dùng trỏ tới đường dẫn không nằm trong gói |
| Luật import module editor chỉ để lấy lời văn | Đưa lời văn vào tài nguyên trình bày/adapter; để luật trả mã kết quả. Xóa cạnh phụ thuộc luật → editor, không chép module editor theo vào runtime | Gọi kiểm thử luật trong môi trường không có API editor; rà đồ thị import của điểm vào và chạy gói không chứa `tools/editor/` |

Nguồn `authoring/sign.kra` phải có nơi lưu được quản lý, người sở hữu và cách xuất ký hiệu tương ứng; không cần đặt trong gói chạy. Log chứa tên người thử không thuộc gói phát hành. Chỉ đưa vào gói chứng cứ được phép chia sẻ sau khi xử lý thông tin cá nhân theo quy trình nhóm; giữ bản gốc ở nơi có phạm vi truy cập/thời hạn phù hợp, không tự xóa hoặc công khai nó. Tên thư mục không tự chứng minh dữ liệu đã an toàn.

Một trình tự nghiệm thu bốn bước:

1. **Chốt đường nguồn và hợp đồng:** ghi tên chuẩn của ký hiệu, ID giữ nguyên, bản công cụ, điểm vào và quy tắc tạo gói; xác nhận nơi giữ nguồn vẽ và log riêng. Đây là chuẩn để biết mình đang nghiệm thu cái gì.
2. **Bảo vệ luật và chiều phụ thuộc:** chạy kiểm thử luật không dùng editor, kiểm tra import không đi vào `tools/` và xác nhận sửa lời văn không thay kết quả chơi. Test luật đạt mới chứng minh ranh giới hành vi, chưa chứng minh có asset.
3. **Tạo và rà gói sạch:** dựng lại vào nơi không chứa đầu ra cũ; đối chiếu catalog với danh sách tệp, đúng hoa/thường, không thiếu ký hiệu và không có editor/log. Nếu còn lệch tên hoặc asset bị loại, dừng ở lỗi đóng gói, không thêm cơ chế tìm bản cũ.
4. **Chạy chính bản bàn giao:** khởi động bằng điểm vào của gói từ thư mục làm việc khác trên môi trường đích, quan sát ký hiệu và chơi một lượt kiểm tra. Lưu phiên bản gói, điều kiện thử và kết quả; nếu chưa có môi trường đích thì ghi rõ phần chưa thử, không ghi “đã chạy mọi máy”.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đồ thị phụ thuộc không thể được suy ra đầy đủ chỉ từ cây thư mục?
2. Tại sao một metadata do engine tự sinh có thể cần được giữ, trong khi một cache cũng do engine sinh lại thường không là nguồn chuẩn?
3. Khi nào một ID tài nguyên ổn định giúp giảm phạm vi thay đổi, và nó vẫn không chứng minh được điều gì?
4. Vì sao đưa hàm vào `shared/` chưa đủ làm hàm có thể dùng chung?
5. Nếu mọi unit test luật đạt nhưng bản xuất không mở được ký hiệu, kết luận “luật sai” có hợp lý ngay không? Cần kiểm tra lớp nào tiếp theo?
6. Một tài nguyên đã vào Git rồi được thêm tên vào `.gitignore` có tự bị ngừng theo dõi không? Điều đó khác gì với việc giữ bí mật khỏi lịch sử?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Cây thư mục cho biết vị trí; phụ thuộc do import, tham chiếu và hợp đồng dữ liệu tạo ra. Hai tệp ở cạnh nhau có thể độc lập, còn một module trong `shared/` vẫn có thể import ngược chi tiết của tính năng. Cần rà các cạnh thực tế, không chỉ đọc tên nhánh.
2. Metadata có thể giữ định danh hoặc lựa chọn nhập mà các tham chiếu khác dựa vào; tái tạo tùy tiện có thể đổi kết quả. Cache chỉ nên được coi là bỏ khỏi nguồn chuẩn khi đã biết có thể tái tạo đúng từ nguồn/cấu hình còn giữ của đúng phiên bản engine. “Tự sinh” không phải phép phân loại đủ an toàn.
3. ID giúp nơi gọi giữ cùng tên khi vị trí đóng gói thay đổi; có thể chỉ cần đổi catalog hoặc tham chiếu được quản lý. Nhưng ID vẫn có thể trỏ tới tệp thiếu, sai kiểu hay sai bản. Phải kiểm tra ánh xạ và việc nạp trong gói thật.
4. Tên thư mục không làm mất phụ thuộc. Hàm vẫn có thể cần state, API hoặc lời văn riêng của một tính năng. Chỉ tách khi có nhiều nơi dùng thật với hợp đồng phù hợp và chiều phụ thuộc không quay ngược về nơi gọi đặc thù.
5. Chưa đủ cơ sở. Test luật chủ yếu bảo vệ chuyển trạng thái và hợp đồng được gọi trong test. Tiếp theo rà tập asset của gói, catalog, tên hoa/thường, gốc đường dẫn và API loader; sau đó chạy điểm vào bản xuất. Không sửa luật để che lỗi nạp tệp.
6. Không. Ignore không tự làm một tệp đã được theo dõi biến mất khỏi tập Git quản lý. Nó cũng không thu hồi dữ liệu đã nằm trong lịch sử hoặc bản người khác đã nhận; đó là quy trình xử lý riêng. Trong bài chỉ rà vai trò/phạm vi, không tự thực hiện xóa lịch sử hay công bố tệp.

</details>

## Checklist nghiệm thu tổ chức dự án

- [ ] Chỉ ra được điểm vào, phiên bản công cụ và cách chạy nguyên mẫu từ bản bàn giao.
- [ ] Có đúng một nguồn chuẩn được nhận diện cho mỗi tài nguyên đang dùng; không sửa luân phiên các bản `final`.
- [ ] Đã phân biệt nguồn tác giả, tài nguyên runtime, metadata nhập, cache và artifact theo đúng công cụ.
- [ ] Mã luật không import editor, loader tệp hoặc bộ trình bày đặc thù chỉ để lấy quyết định gameplay.
- [ ] Mỗi phần dùng chung có người sở hữu, người dùng thật và hợp đồng; không phụ thuộc ngược vào chi tiết một tính năng.
- [ ] Gốc của từng đường dẫn tương đối được định nghĩa; thử điểm vào khi terminal ở thư mục khác.
- [ ] Catalog/tham chiếu khớp tên và hoa/thường, trỏ tới tệp có trong đúng tập đóng gói runtime.
- [ ] Di chuyển tài nguyên giữ đúng ID/metadata và được kiểm tra bằng cả unit test liên quan lẫn lần nạp thật.
- [ ] Save, log có thông tin cá nhân và dữ liệu dùng thử không bị trộn vào nguồn hoặc gói phát hành ngoài phạm vi cho phép.
- [ ] Giấy phép, nguồn vẽ và cách xuất lại được ghi nhận; không coi thư mục `third_party/` là quyền sử dụng.
- [ ] Bằng chứng chạy gói ghi rõ phiên bản, môi trường và phần chưa thử, không lấy một ảnh cây thư mục làm chứng nhận hoàn tất.

## Ghi nhớ trước khi mở rộng cây dự án

Cấu trúc thư mục là một phần của hợp đồng làm việc: nó cho biết nguồn chuẩn ở đâu, ai sở hữu một thay đổi và bằng chứng nào chứng minh bản chạy vẫn đúng. Chọn một quy tắc vừa đủ, thử bằng một thay đổi thật rồi mới mở rộng.

Khi cây bắt đầu khó dùng, hãy tìm nguồn chi phí cụ thể: tìm tệp lâu, nhiều bản sao, phụ thuộc vòng, asset thiếu trên máy khác hay build không tái tạo được. Sửa nguyên nhân đó có giá trị hơn tạo thêm tầng `core`, `common`, `base` mà không thay đổi quyền phụ thuộc.

Để bàn giao, người nhận cần hơn một ảnh chụp cây thư mục. Họ cần biết cách khởi động, nguồn tài nguyên, công cụ phù hợp, các bước tạo dữ liệu trung gian và phần nào chưa được kiểm chứng. Một dự án có tên tệp nhất quán nhưng không chạy lại được vẫn chưa đạt mục đích tổ chức.

## Tài liệu tham khảo

- [Godot Engine: Project organization](https://docs.godotengine.org/en/stable/tutorials/best_practices/project_organization.html): tham khảo cách đặt tài nguyên gần scene, quy tắc tên và các giới hạn khi bỏ qua thư mục; cấu trúc mẫu Node trong bài là thiết kế riêng.
- [Godot Engine: Import process](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/import_process.html): tra nguồn nhập, tệp cấu hình `.import`, cache và cách nạp tài nguyên đúng trong bản xuất.
- [Godot Engine: Version control systems](https://docs.godotengine.org/en/stable/tutorials/best_practices/version_control_systems.html): đối chiếu quy tắc tệp cần giữ hoặc loại theo phiên bản engine, không sao chép ignore như một quy tắc bất biến.
- [Unity 6.0: Asset metadata](https://docs.unity.com/en-us/engine/6000.0/manual/assets-and-media/import-assets/asset-metadata): tra vai trò định danh, thiết lập nhập và thao tác di chuyển asset cùng metadata.
- [Unity 6.0: Reserved folder name reference](https://docs.unity.com/en-us/engine/6000.0/manual/get-started/project-configuration/special-folders): tra tên có ngữ nghĩa riêng, đặc biệt ranh giới mã phục vụ editor.
- [Unity 6.0: Default project directories](https://docs.unity.com/en-us/engine/6000.0/manual/get-started/project-configuration/default-directories): đối chiếu thư mục nguồn và cache của Unity; không xem các tên của engine là tên có thể đổi tùy ý.
- [Node.js: ECMAScript modules](https://nodejs.org/api/esm.html): tra `.mjs`, import tương đối và `import.meta.url` dùng để chạy nguyên mẫu nhiều tệp.
- [Git: gitignore](https://git-scm.com/docs/gitignore): tra phạm vi tác dụng của ignore và phân biệt với tệp đã được theo dõi.
