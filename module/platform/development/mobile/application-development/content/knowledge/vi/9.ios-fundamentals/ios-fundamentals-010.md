# Thiết kế theo quy ước điều hướng và tương tác của nền tảng

## 1. Điều hướng “đúng chất iOS” nghĩa là gì?

Một ứng dụng iOS không chỉ cần màn hình đẹp và các nút hoạt động. Người dùng đã có kinh nghiệm với những ứng dụng khác trên iPhone/iPad, nên họ mong đợi các cách **đi tới nội dung, quay lại, chuyển khu vực, hoàn thành và hủy tác vụ** có tính nhất quán. Nếu một nút chuyển tab lại xóa biểu mẫu, một thao tác vuốt trở lại làm mất dữ liệu hoặc màn hình chi tiết không có đường thoát rõ ràng, trải nghiệm sẽ khó đoán dù chức năng nghiệp vụ vẫn đúng.

Trong chương **Nền tảng iOS** của học phần phát triển ứng dụng di động, thiết kế theo quy ước nền tảng nghĩa là:

- Chọn **cấu trúc điều hướng** đúng với quan hệ giữa các màn hình.
- Sử dụng các **thành phần tương tác quen thuộc** của iOS/iPadOS khi chúng đáp ứng mục đích.
- Giữ **ngữ cảnh và dữ liệu** khi người dùng quay lại, đổi khu vực hoặc chuyển ứng dụng.
- Tôn trọng **cử chỉ hệ thống, quyền truy cập, khả năng tiếp cận và sự khác biệt thiết bị**.
- Chỉ tạo mẫu tương tác riêng khi có lý do về nghiệp vụ/UX và đã kiểm chứng người dùng hiểu được.

Ví dụ xuyên suốt: ứng dụng **FieldNotes** dành cho kỹ thuật viên hiện trường. Người dùng xem danh sách công việc, mở chi tiết, nhập biên bản có ảnh, lưu nháp ngoại tuyến và đồng bộ khi có mạng. Ứng dụng có ba khu vực cấp cao: **Công việc**, **Báo cáo**, **Cài đặt**. Một thiết kế dễ dự đoán phải trả lời được: “Chạm vào công việc thì đi đâu?”, “Vuốt quay lại có mất bản nháp không?”, “Mở form tạo biên bản là đi sâu vào nội dung hay mở tác vụ tạm?”, “Khi bấm thông báo, làm sao trở về nơi cũ?”.

**Kết quả học tập:** sau bài, người học có thể thiết kế sơ đồ điều hướng iPhone/iPad; chọn giữa tab, stack, sidebar, sheet, popover, menu và alert; áp dụng hành vi Back/Close/Cancel/Done; xử lý gesture và dữ liệu chưa lưu; minh họa bằng SwiftUI hoặc UIKit; lập tiêu chí nghiệm thu và ma trận kiểm thử.

**Phạm vi phiên bản:** hướng dẫn thiết kế và SDK iOS có thể thay đổi theo đời hệ điều hành, kích thước thiết bị và phiên bản Xcode. Bài ưu tiên nguyên tắc ổn định; API minh họa được ghi rõ điều kiện. Khi triển khai sản phẩm, đối chiếu tài liệu **Apple Human Interface Guidelines (HIG)** và SwiftUI/UIKit hiện hành đối với phiên bản iOS/iPadOS mà ứng dụng cam kết hỗ trợ.

## 2. Bắt đầu từ cấu trúc thông tin, không bắt đầu từ hiệu ứng chuyển trang

Trước khi chọn control, hãy lập bản đồ các khu vực và quan hệ nội dung. Với FieldNotes:

~~~text
FieldNotes
├── Công việc (khu vực cấp cao)
│   ├── Danh sách công việc
│   └── Chi tiết công việc
│       ├── Ảnh / tài liệu liên quan
│       └── Tạo biên bản (tác vụ có điểm bắt đầu và kết thúc)
├── Báo cáo (khu vực cấp cao)
│   ├── Danh sách / bản nháp
│   └── Chi tiết báo cáo
└── Cài đặt (khu vực cấp cao)
    ├── Tùy chọn hiển thị
    └── Quyền riêng tư / thông tin tài khoản
~~~

**Khu vực cấp cao** thường phù hợp với tab hoặc điều hướng thích ứng theo thiết bị. **Danh sách → chi tiết** là quan hệ phân cấp, thường phù hợp với navigation stack hoặc split view. **Tạo biên bản**, chọn ảnh và xác nhận bỏ thay đổi là các tác vụ tạm thời, có thể dùng sheet hoặc thành phần trình bày ngữ cảnh. Không nhất thiết mỗi node trong cây phải là một màn hình: đôi khi là vùng nội dung, một bảng lựa chọn hoặc trạng thái trong cùng màn hình.

### 2.1. Phân biệt điều hướng và hành động

| Ý định người dùng | Loại tương tác | Ví dụ đúng ngữ nghĩa |
|---|---|---|
| Chuyển giữa khu vực chính | **Điều hướng cấp cao** | Tab “Công việc” → tab “Báo cáo”. |
| Mở nội dung chi tiết của một mục | **Điều hướng phân cấp** | Danh sách công việc → chi tiết công việc A. |
| Làm tác vụ ngắn rồi trở về nơi bắt đầu | **Tác vụ modal** | Mở sheet tạo biên bản và lưu/đóng. |
| Chọn một hành động trong ngữ cảnh hiện tại | **Hành động** | Menu “Sắp xếp”, “Chia sẻ”, “Xóa”. |
| Nhập hoặc lọc nội dung ngay trong một khu vực | **Tương tác tại chỗ** | Search, filter, toggle, picker. |
| Xử lý vấn đề quan trọng cần phản hồi ngay | **Cảnh báo/xác nhận** | Xác nhận bỏ bản nháp chưa lưu. |

Một lỗi điển hình là dùng **tab bar để chứa nút “Tạo mới”**. Theo vai trò chuẩn của iOS, tab bar dùng chuyển giữa các khu vực; lệnh tạo mới thích hợp hơn với toolbar button, nút hành động rõ ngữ cảnh hoặc cách trình bày phù hợp sản phẩm. Một tab mới có thể được đặt tên “Tạo” trong vài thiết kế đặc thù nhưng phải đánh giá liệu nó thật sự là **khu vực điều hướng** hay chỉ là hành động được giả dạng.

### 2.2. Sơ đồ lựa chọn

~~~mermaid
flowchart TD
    A["Người dùng muốn làm gì?"] --> B{"Chuyển khu vực cấp cao?"}
    B -- "Có" --> C["Tab bar hoặc sidebar thích ứng"]
    B -- "Không" --> D{"Mở cấp chi tiết trong phân cấp?"}
    D -- "Có" --> E["NavigationStack hoặc NavigationSplitView"]
    D -- "Không" --> F{"Tác vụ tạm thời có hoàn thành/hủy?"}
    F -- "Có" --> G["Sheet / trình bày modal phù hợp"]
    F -- "Không" --> H{"Chọn hành động hay xác nhận?"}
    H -- "Chọn hành động" --> I["Toolbar / menu / confirmationDialog"]
    H -- "Xác nhận rủi ro quan trọng" --> J["Alert hoặc confirmationDialog theo ngữ cảnh"]
    H -- "Không" --> K["Control tại chỗ: search, filter, picker, toggle"]
    C --> L["Kiểm tra hành vi quay lại, khả năng tiếp cận và dữ liệu"]
    E --> L
    G --> L
    I --> L
    J --> L
    K --> L
~~~

Sơ đồ là công cụ phân tích, không phải luật cứng. Ví dụ tạo biên bản có nhiều bước có thể xuất hiện trong sheet chứa một navigation stack riêng; trong ứng dụng chuyên dụng dạng nhập liệu toàn màn hình, dùng full-screen presentation cũng có thể hợp lý. Điều quan trọng là người dùng hiểu **vì sao một màn hình xuất hiện và cách rời nó**.

## 3. Tab bar: chuyển giữa các khu vực cấp cao

Trên iPhone, tab bar là mô hình quen thuộc để đi giữa các khu vực chính. Với ứng dụng FieldNotes, có thể đặt **Công việc**, **Báo cáo**, **Cài đặt**. Người dùng cần nhận biết đang ở khu vực nào và có thể chuyển sang khu vực khác mà không bị mất tiến độ ở khu vực trước.

### 3.1. Nguyên tắc

- Mỗi tab biểu diễn **một loại nội dung/chức năng cấp cao**, không phải một nút thực thi lệnh ngẫu nhiên.
- Dùng **nhãn ngắn, có nghĩa**; icon hỗ trợ nhận diện chứ không thay thế toàn bộ nhãn.
- Giữ tab bar ổn định trong quá trình khám phá các cấp nội dung, trừ trường hợp một trải nghiệm modal tạm thời che nó hoặc thiết kế nền tảng có cơ chế trình bày thích ứng.
- Tránh có quá nhiều tab khiến những khu vực quan trọng bị đẩy vào tab “More” hoặc khó tìm.
- Nếu một khu vực chưa có dữ liệu, vẫn giữ đường vào khu vực đó và hiển thị **empty state** hữu ích; không liên tục ẩn/hiện tab làm cấu trúc thay đổi.
- Badge chỉ dùng khi thực sự có thông tin đáng chú ý; không lạm dụng để thúc ép người dùng liên tục chuyển tab.

Trong iOS/iPadOS hiện đại, tab bar có thể thay đổi vị trí và hình thức tùy thiết bị, kích thước cửa sổ và style; trên iPadOS có thể có kiểu tab bar thích ứng thành sidebar. **Không tự cố định quan niệm mọi tab bar luôn nằm ở đáy trên mọi thiết bị**.

### 3.2. Giữ trạng thái riêng cho từng tab

Nếu kỹ thuật viên đang ở **Chi tiết công việc A**, chuyển sang xem báo cáo rồi quay lại tab Công việc, thông thường họ mong đợi trở về ngữ cảnh phù hợp, không bắt buộc phải tải lại toàn bộ từ danh sách gốc. Tuy vậy, chính sách khôi phục phải xét:

1. Trạng thái điều hướng nào cần giữ, ví dụ mục đang mở và bộ lọc.
2. Dữ liệu nào cần refresh khi quay về vì đã thay đổi trên máy chủ.
3. Phiên đăng nhập/quyền có còn hợp lệ hay không.
4. Bản nháp nào cần lưu bền vững để không mất khi hệ điều hành kết thúc tiến trình.

Đặt một **NavigationStack riêng trong từng khu vực** có thể giúp quản lý đường đi của từng tab trong SwiftUI. Nhưng chỉ giữ stack trong RAM không bảo đảm tồn tại sau khi tiến trình bị đóng; dữ liệu nghiệp vụ và đường dẫn sâu cần chiến lược phục hồi riêng.

## 4. Navigation stack: đi sâu và quay lại theo phân cấp

Với quan hệ **danh sách → chi tiết → nội dung liên quan**, navigation stack là lựa chọn tự nhiên trên iPhone. Trên SwiftUI hiện đại có **NavigationStack** và **NavigationLink**; trong UIKit, cơ chế tương ứng thường là **UINavigationController** quản lý các **UIViewController** trong một stack.

### 4.1. Quy tắc Back

- **Back** có nghĩa quay về cấp trước trong cùng hành trình, không phải tự động “về trang chủ”.
- Người dùng nên có nút Back theo quy ước hệ thống và cử chỉ quay lại khi hệ thống hỗ trợ; tránh thay nút mặc định bằng control riêng nếu không cần.
- Khi quay lại, giữ bộ lọc, thứ tự danh sách hoặc vị trí phù hợp để người dùng không phải tìm lại công việc.
- Không tự push cùng màn hình nhiều lần chỉ vì state được cập nhật hoặc callback mạng đến muộn.
- Khi chọn một mục trong danh sách, đích cần gắn với **định danh dữ liệu ổn định**, không phụ thuộc chỉ số vị trí có thể đổi khi danh sách được sắp xếp.

**Một đường đi đúng:** Công việc → Chi tiết công việc A → Ảnh hiện trường → Back về Chi tiết A → Back về Danh sách công việc. Cử chỉ Back trên các màn hình có thể hoạt động theo hệ thống; không nên lạm dụng custom gesture toàn màn hình khiến cử chỉ cuộn, kéo ảnh hoặc thao tác hệ thống xung đột.

### 4.2. Back khác Close, Cancel và Done

| Điều khiển | Ý nghĩa người dùng thường kỳ vọng | Ví dụ |
|---|---|---|
| **Back** | Rời cấp chi tiết và trở về cấp trước | Chi tiết A → Danh sách. |
| **Close / Đóng** | Đóng một vùng nội dung hay trình bày tạm | Đóng sheet xem hướng dẫn. |
| **Cancel / Hủy** | Không thực hiện hoặc hủy tác vụ đang nhập/chọn | Hủy chọn ảnh chưa xác nhận. |
| **Done / Xong** | Kết thúc một phần tác vụ đã được hoàn tất hoặc chấp nhận | Kết thúc chỉnh bộ lọc. |
| **Save / Lưu** | Yêu cầu lưu dữ liệu, cần phản hồi thành công/thất bại | Lưu bản nháp trên thiết bị. |

Không đổi nhãn “Back” thành “Lưu” rồi pop màn hình mà không xác nhận lưu thành công. Với thao tác có dữ liệu chưa lưu, cần quy tắc rõ: lưu tự động, cảnh báo khi thoát, hoặc lưu nháp rồi cho quay lại. Không để thông điệp “Đã lưu” xuất hiện khi chỉ mới gán dữ liệu vào trạng thái giao diện.

### 4.3. SwiftUI NavigationStack và phiên bản iOS

**NavigationStack** và **NavigationSplitView** là các mẫu điều hướng SwiftUI hiện đại, có từ iOS/iPadOS 16. Dự án hỗ trợ iOS cũ hơn cần quyết định sử dụng cơ chế có từ phiên bản đó hoặc nâng deployment target theo yêu cầu sản phẩm. Không sao chép đoạn mã NavigationStack vào project có deployment target thấp hơn rồi giả định compiler sẽ tự backport hành vi.

Khi cần điều hướng theo giá trị dữ liệu, có thể dùng **NavigationLink(value:)**, **navigationDestination(for:)** và trạng thái đường dẫn (**path**) để hỗ trợ test, deep link hoặc phục hồi ngữ cảnh. Không đưa đối tượng dữ liệu khổng lồ hoặc token bí mật vào đường dẫn chỉ để đổi màn hình; sử dụng định danh thích hợp và nạp dữ liệu từ nguồn có kiểm soát.

## 5. Modal sheet: một tác vụ tạm thời, không phải một khu vực chính

**Sheet** thích hợp với tác vụ ngắn hoặc một quy trình riêng tạm thời che nội dung: tạo biên bản, chọn cấu hình, sửa một trường, thêm ảnh hoặc xem thông tin cần hoàn tất rồi trở về. Sheet không nên trở thành cách duy nhất để đi sâu vào mọi nội dung của ứng dụng.

### 5.1. Khi nào sheet phù hợp?

- Người dùng **chủ động bắt đầu** một tác vụ độc lập trong ngữ cảnh hiện tại.
- Tác vụ có điểm **hoàn thành, hủy hoặc đóng** dễ hiểu.
- Sau khi đóng, người dùng thường **trở lại công việc đang làm trước đó**.
- Tác vụ không phải vùng điều hướng cấp cao cần lưu ý vị trí lâu dài.

Ví dụ: từ Chi tiết công việc A, người dùng chọn “Tạo biên bản”; sheet xuất hiện với biểu mẫu và nút Lưu/Hủy. Khi đã lưu cục bộ thành công, ứng dụng có thể đóng sheet và hiển thị “Đã lưu trên thiết bị”; khi chưa đồng bộ, không được tự ghi “Đã gửi lên máy chủ”.

### 5.2. Dismiss bằng cử chỉ và dữ liệu chưa lưu

Trên iOS, người dùng có thể quen với việc vuốt để đóng một số sheet. Nếu sheet chứa dữ liệu chưa lưu, việc dismiss không kiểm soát sẽ làm mất nỗ lực người dùng. Thiết kế cần:

1. Lưu nháp theo chính sách phù hợp trước lúc rời, **hoặc**
2. Tạm chặn dismissal tương tác và cung cấp thao tác **Hủy / Lưu / Tiếp tục chỉnh sửa** có ý nghĩa rõ.

Với SwiftUI, **interactiveDismissDisabled** có thể hỗ trợ chặn dismissal tương tác của sheet theo điều kiện. Nhưng đây là **cơ chế giao diện**, không thay thế lưu dữ liệu bền vững. Các đường đóng khác như nút toolbar, điều hướng chương trình, chuyển tài khoản hoặc hết phiên vẫn phải xử lý đúng.

### 5.3. Sheet, full-screen cover và popover khác nhau thế nào?

| Hình thức | Mục đích điển hình | Lưu ý thiết kế |
|---|---|---|
| **Sheet** | Tác vụ tạm có nội dung riêng, có thể gồm form | Có lối đóng/hủy; bảo vệ dữ liệu nếu có thể dismiss. |
| **Full-screen cover** | Tác vụ cần tập trung toàn màn hình, ví dụ một trải nghiệm quét/chụp đặc thù | Không giấu đường rời và quy tắc lưu; tránh lạm dụng. |
| **Popover** | Thông tin/hành động gắn với nguồn kích hoạt, thường hữu ích trên iPad | Có thể thích ứng cách trình bày khi không gian hẹp; kiểm tra trên iPhone. |
| **Menu / context menu** | Danh sách hành động liên quan một đối tượng | Không biến menu thành nơi chứa toàn bộ điều hướng chính. |
| **Confirmation dialog / action sheet** | Cho chọn giữa các hành động khi người dùng chủ động khởi phát | Nêu rõ hành động và hậu quả, có lựa chọn hủy. |
| **Alert** | Vấn đề quan trọng cần người dùng chú ý và quyết định ngay | Dùng tiết chế, tránh alert cho lỗi thường ngày không cần phản hồi khẩn cấp. |

Không giả định popover hay sheet luôn hiển thị giống nhau trên mọi kiểu thiết bị/phiên bản iOS. Framework có thể thích ứng kích thước và cách trình bày; cần kiểm tra cả iPhone và iPad.

## 6. Alert, confirmation dialog và thao tác phá hủy

Nếu người dùng chọn “Xóa biên bản”, thông điệp cần phân biệt **xóa bản nháp chưa gửi**, **xóa trên thiết bị** hay **xóa dữ liệu đã đồng bộ trên máy chủ**. Một hộp thoại xác nhận chỉ có ích nếu nó làm rõ hậu quả và giúp tránh mất dữ liệu ngoài ý muốn.

### 6.1. Nguyên tắc

- Dùng **alert** cho vấn đề quan trọng cần xử lý ngay, không dùng nó để thông báo mọi sự kiện bình thường.
- Dùng **confirmation dialog** khi người dùng đã chọn một hành động và cần quyết định giữa các hướng tiếp theo, đặc biệt lựa chọn Lưu nháp, Bỏ thay đổi hoặc Tiếp tục.
- Mô tả hành động bằng **động từ cụ thể**: “Xóa biên bản”, “Bỏ thay đổi”, “Đăng nhập lại”; tránh nhãn mơ hồ như “Có” hoặc “OK” cho quyết định nguy hiểm.
- Đánh dấu hành động phá hủy phù hợp với ngữ nghĩa hệ thống; có đường hủy an toàn.
- Nếu thao tác thường xuyên và có thể **Undo** đơn giản, cân nhắc phản hồi ngay và khả năng hoàn tác thay vì ép người dùng xác nhận liên tục.

### 6.2. Ví dụ nội dung UX

| Tình huống | Thông điệp | Nút/hành động nên có |
|---|---|---|
| Đóng biên bản chưa lưu | “Bạn có thay đổi chưa lưu.” | “Tiếp tục chỉnh sửa”, “Bỏ thay đổi”; hoặc “Lưu bản nháp” nếu hỗ trợ. |
| Xóa báo cáo cục bộ không thể hoàn tác | “Bản nháp sẽ bị xóa khỏi thiết bị.” | “Hủy”, “Xóa bản nháp”. |
| Mất mạng khi lưu | Thông báo trong ngữ cảnh: “Chưa lưu được. Kiểm tra kết nối hoặc thử lại.” tùy cơ chế lưu | “Thử lại” hoặc đường tiếp tục phù hợp. |
| Phiên hết hạn | “Đăng nhập để tiếp tục công việc đã lưu.” | “Đăng nhập”; giữ dữ liệu an toàn nếu chính sách cho phép. |
| Đồng bộ hoàn tất | Trạng thái trong màn hình: “Đã đồng bộ” | Thường không cần alert cắt ngang. |

**Đúng dữ kiện là ưu tiên cao nhất:** câu “Công việc đã được lưu” chỉ xuất hiện sau khi đã xác minh thao tác lưu phù hợp. Nếu API timeout nhưng server có thể đã nhận yêu cầu, không nên buộc người dùng tạo lại biên bản; cần kiểm tra trạng thái gửi và retry an toàn.

## 7. Cử chỉ và tương tác chạm: dùng mẫu quen thuộc trước

iOS hỗ trợ các cử chỉ như chạm, vuốt, kéo, chạm giữ, pinch, cuộn và thao tác bàn phím/thiết bị nhập khác. Mẫu tương tác tùy context; không nên dùng một cử chỉ phổ biến cho ý nghĩa bất ngờ.

| Cử chỉ/tương tác | Kỳ vọng phổ biến | Áp dụng có cân nhắc |
|---|---|---|
| **Tap** | Kích hoạt/chọn mục | Chạm vào một công việc mở chi tiết, chạm nút Lưu yêu cầu lưu. |
| **Swipe trên nội dung** | Cuộn, khám phá hành động của hàng hoặc quay lại theo cơ chế hệ thống | Không gán vuốt toàn màn hình thành xóa dữ liệu. |
| **Touch and hold** | Mở hành động theo ngữ cảnh hoặc bắt đầu thao tác có chủ đích | Menu “Đánh dấu”, “Chia sẻ”, “Xóa” trên một báo cáo. |
| **Drag** | Di chuyển/sắp xếp đối tượng | Kéo sắp thứ tự ảnh nếu sản phẩm cần. |
| **Pinch** | Phóng to/thu nhỏ nội dung hỗ trợ zoom | Xem ảnh hiện trường lớn; có nút hoặc cách thay thế dễ tìm. |
| **System Back gesture** | Trở về cấp trước khi hệ thống và container điều hướng hỗ trợ | Tránh chặn/xung đột bằng gesture tự xây nếu không có lý do rõ. |
| **Keyboard/assistive input** | Thực hiện được chức năng mà không cần cử chỉ phức tạp | iPad dùng bàn phím/trackpad, VoiceOver hoặc Switch Control. |

**Không chỉ dùng gesture ẩn** cho chức năng quan trọng. Ví dụ, vuốt hàng danh sách để xóa có thể là lối tắt, nhưng nên có đường truy cập hành động tương đương qua menu hoặc nút khi phù hợp. Người sử dụng VoiceOver, Switch Control hoặc không biết gesture đó vẫn phải hoàn thành được tác vụ.

### 7.1. Vùng chạm và tư thế sử dụng

Đặt thao tác thường dùng ở vị trí dễ tiếp cận, nhất là trên iPhone lớn. HIG khuyến nghị touch target đủ rộng, thường dùng mốc khoảng **44 × 44 pt** cho mục tiêu chạm trên iOS như một tham chiếu thiết kế. Không phải icon hiển thị phải to đúng bằng vùng chạm: hình 20 pt có thể nằm trong nút lớn hơn. Đừng đặt hai nút phá hủy và lưu quá sát nhau khiến người dùng bấm nhầm.

Ở màn hình có camera, ảnh toàn màn hình hoặc bản đồ, hãy xử lý khu vực an toàn và cử chỉ hệ thống để không giành thao tác mà người dùng cần cho Home indicator, chuyển ứng dụng, cuộn hay zoom.

### 7.2. Feedback đúng mức

Tương tác cần phản hồi dễ nhận biết:

- Nhấn nút có trạng thái nhấn/bận và kết quả rõ.
- Tải dữ liệu có loading/placeholder và lỗi có đường thử lại.
- Thao tác thành công có trạng thái trong ngữ cảnh, không liên tục hiện alert.
- Haptic và animation chỉ bổ trợ ngữ nghĩa, không phải dấu hiệu duy nhất; tôn trọng thiết lập giảm chuyển động và khả năng thiết bị.

Không tạo spinner vô hạn nếu mạng không sẵn sàng; người dùng cần biết dữ liệu đã được lưu cục bộ, đang chờ hay thực sự thất bại.

## 8. Navigation bar, toolbar, list, search và form

### 8.1. Navigation bar và toolbar

Toolbar chứa tiêu đề, công cụ điều hướng và các hành động liên quan nội dung hiện tại. Trong một navigation stack:

- Dùng **tiêu đề đúng nội dung**, ví dụ “Chi tiết công việc”.
- Để hệ thống quản lý Back khi có thể; chỉ custom khi có lý do cụ thể.
- Đặt hành động quan trọng với nhãn/icon có nghĩa và tránh nhồi quá nhiều nút.
- Dùng menu để nhóm hành động phụ nếu hợp lý, không giấu mọi chức năng chính vào menu tràn.
- Không dùng một toolbar tùy biến để giả lập tab bar cấp cao hoặc ngược lại.

Trên SwiftUI, có thể dùng **navigationTitle**, **toolbar** và những thành phần điều hướng của framework; trên UIKit, dùng **UINavigationController**, **navigationItem**, **UIBarButtonItem** hoặc thành phần tương ứng.

### 8.2. Danh sách và chi tiết

Một danh sách chuẩn nên có cách chọn mục, phản hồi khi rỗng, trạng thái loading và khả năng thao tác với từng hàng. Với list công việc:

- Hàng có tiêu đề, trạng thái và thông tin ưu tiên rõ.
- Nút/hành động phụ không làm toàn bộ hàng khó chạm hoặc nhầm mục tiêu.
- Khi chọn A, mở **đúng A** bằng ID ổn định.
- Khi quay lại, giữ bộ lọc và vị trí hợp lý nhưng có thể làm mới dữ liệu cũ.
- Với danh sách dài, cân nhắc tìm kiếm, phân trang và hiệu năng.

### 8.3. Search

Tìm kiếm thường thuộc **ngữ cảnh đang xem**, ví dụ trong danh sách công việc hay báo cáo. Dùng search field chuẩn hoặc modifier **searchable** ở vị trí phù hợp thay vì bắt người dùng chuyển sang một trang trống chỉ để nhập từ khóa, trừ khi tìm kiếm toàn ứng dụng là khu vực nghiệp vụ riêng.

Giữ rõ trạng thái **chưa nhập, đang tìm, có kết quả, không có kết quả, lỗi mạng**. Người dùng đang offline có thể tìm dữ liệu cache; ứng dụng phải nói rõ phạm vi kết quả thay vì giả định tìm trên toàn bộ máy chủ.

### 8.4. Form

Với biểu mẫu iOS, ưu tiên control phù hợp dữ liệu: **TextField**, **Toggle**, **Picker**, **DatePicker**, bộ chọn ảnh hệ thống hoặc công cụ tương ứng của UIKit. Nhãn, giải thích và validation nên nằm gần trường liên quan.

Trong quá trình nhập:

- Giữ keyboard type, auto-capitalization và nội dung nhạy cảm phù hợp với trường.
- Đảm bảo bàn phím không che nút xác nhận và trường lỗi, xử lý safe area/layout.
- Cho phép di chuyển qua trường, cuộn đến lỗi và đọc lỗi bằng VoiceOver.
- Không gỡ dữ liệu đã nhập chỉ vì xuất hiện cuộc gọi, permission prompt hoặc đổi kích thước cửa sổ.

## 9. iPhone và iPad không luôn dùng cùng một bố cục

iPad có màn hình lớn hơn, có thể hỗ trợ nhiều cửa sổ/kích thước cửa sổ và đầu vào bằng bàn phím/trackpad. **Nhân đôi giao diện iPhone rồi kéo giãn** chưa chắc mang lại trải nghiệm tốt.

### 9.1. NavigationSplitView và sidebar

Nếu sản phẩm có danh sách nhiều mục và vùng chi tiết, iPad có thể phù hợp với **NavigationSplitView** (SwiftUI) hoặc **UISplitViewController** (UIKit). Trên một vùng rộng, người dùng chọn mục bên trái và xem chi tiết bên phải. Khi không gian hẹp, cơ chế thích ứng có thể trình bày gần với điều hướng một cột.

Ví dụ FieldNotes:

| Thiết bị/tình huống | Thiết kế có thể phù hợp | Điều cần kiểm thử |
|---|---|---|
| iPhone, một cột | Tab → danh sách → chi tiết qua NavigationStack | Back, gesture, bàn phím, nút tạo biên bản. |
| iPad, màn hình rộng | Sidebar/danh sách và chi tiết đặt cạnh nhau | Chọn mục, thay đổi kích thước, chi tiết khi không có selection. |
| iPad, cửa sổ hẹp | Giao diện thích ứng một cột hoặc tab/sidebar thu gọn | Không mất selection và không tạo đường cụt. |
| iPad dùng bàn phím/trackpad | Hỗ trợ focus, keyboard shortcut nếu có giá trị | Tất cả hành động chính vẫn dùng được. |
| iPad đa cửa sổ | Mỗi scene có điều hướng/ngữ cảnh riêng khi cần | Không ghi đè nháp giữa hai scene hoặc mở sai bản ghi. |

Trong các phiên bản iOS/iPadOS mới, **tab bar và sidebar có thể thích ứng lẫn nhau** theo style và điều kiện hiển thị. Khi xây sản phẩm, chọn theo mức độ phức tạp thông tin và kiểm tra hành vi trên phiên bản/thiết bị mục tiêu; không cố ép UI tự vẽ giống hệt trên mọi máy.

### 9.2. State theo scene

Nếu ứng dụng hỗ trợ nhiều scene/cửa sổ, hai cửa sổ có thể đang mở **hai công việc khác nhau**. Không đặt toàn bộ đường dẫn điều hướng vào một biến toàn cục rồi mặc định mọi cửa sổ phải dùng chung stack. Dữ liệu nghiệp vụ cục bộ có thể dùng chung repository nếu thiết kế phù hợp, nhưng **UI state và lựa chọn mục** thường cần tách theo scene.

## 10. Accessibility là một phần của quy ước tương tác

Không nên chỉ kiểm tra bằng ngón tay của lập trình viên. iOS có các cơ chế như **VoiceOver, Dynamic Type, Bold Text, Reduce Motion, Switch Control, Voice Control** và đầu vào bàn phím trên thiết bị phù hợp. Điều hướng phải có ý nghĩa và thao tác được trong các chế độ đó.

| Thành phần | Kiểm tra tối thiểu |
|---|---|
| Tab | Có nhãn nói rõ khu vực; trạng thái tab được chọn được phản ánh cho công cụ hỗ trợ. |
| Back/Close | Có tên, đúng hành động và ở vị trí dự đoán được. |
| Icon-only button | Có accessibility label, không phụ thuộc đoán hình. |
| List row | Có thứ tự đọc hợp lý, không đọc lặp cùng thông tin vô ích. |
| Sheet/dialog | Focus chuyển đến nội dung modal và trở về ngữ cảnh phù hợp khi đóng. |
| Form validation | Lỗi gắn với trường, đọc được bằng VoiceOver; không chỉ tô màu đỏ. |
| Dynamic Type | Tiêu đề, tab, nút và form không bị cắt thông tin quan trọng. |
| Reduce Motion | Chuyển cảnh không gây khó chịu; không bắt buộc dựa vào animation để hiểu. |
| RTL/localization | Nhãn dịch đúng, Back/điều hướng và hướng bố cục xử lý theo quy ước locale. |

Một cử chỉ vuốt để xóa có thể nhanh với người dùng quen thao tác, nhưng nếu không có hành động tương đương qua accessibility hoặc menu phù hợp thì tính năng chưa hoàn chỉnh.

### 10.1. Nhãn và nội dung trạng thái

Nút chỉ chứa SF Symbol camera cần nhãn như “Thêm ảnh”. Trạng thái đồng bộ nên có chữ cụ thể, ví dụ **“Đã lưu trên thiết bị”**, **“Chờ đồng bộ”**, **“Đã đồng bộ”**. Không dùng chỉ một vòng tròn màu xanh/đỏ vì người dùng có thể không nhìn màu rõ hoặc dùng VoiceOver.

### 10.2. Cỡ chữ và bố cục

Ưu tiên **text styles** và cơ chế Dynamic Type của nền tảng; tránh đặt chiều cao cố định cho vùng văn bản quan trọng. Trên iPhone nhỏ với chữ phóng to, sheet/form cần cuộn hợp lý và nút đóng/lưu vẫn có thể chạm. Kiểm tra cả nội dung tiếng Việt có dấu và các bản dịch dài.

## 11. Gián đoạn, vòng đời và khôi phục đường điều hướng

Người dùng có thể nhận cuộc gọi, khóa máy, chuyển sang bản đồ, trả lời thông báo hoặc bị hệ điều hành kết thúc tiến trình khi ứng dụng ở nền. Quy ước điều hướng chỉ có giá trị nếu khi quay lại, ứng dụng **khôi phục đúng tác vụ** thay vì xóa dữ liệu và trở về trang đầu bất ngờ.

### 11.1. Phân biệt ba lớp trạng thái

| Loại | Ví dụ | Cần xử lý ở đâu? |
|---|---|---|
| **UI/navigation state** | Tab được chọn, màn hình chi tiết, vị trí cuộn | SwiftUI state/scene hoặc UIKit restoration phù hợp. |
| **Dữ liệu nghiệp vụ bền vững** | Biên bản, ghi chú, ảnh và định danh gửi | Repository/lưu trữ bền vững có chính sách bảo vệ dữ liệu. |
| **Trạng thái máy chủ** | Báo cáo đã nhận, quyền công việc, phiên đã hết hạn | Đối chiếu với backend và cơ chế xác thực phù hợp. |

**Quan trọng:** **@State** hoặc một đường dẫn **NavigationPath** trong RAM không phải nơi bảo đảm lưu bản nháp. iOS có thể chấm dứt tiến trình mà không cho ứng dụng đủ thời gian hoàn tất lưu. Phải lưu dữ liệu quan trọng theo sự kiện nghiệp vụ trong lúc người dùng thao tác; lifecycle callback chỉ là cơ hội bổ sung, không bảo đảm cuối cùng.

### 11.2. Back khi có thay đổi chưa lưu

Một hành trình đáng tin cậy:

1. Người dùng mở chi tiết A, chọn tạo biên bản và nhập ghi chú.
2. Ứng dụng ghi bản nháp theo chính sách đã định, hoặc đánh dấu **có thay đổi chưa lưu**.
3. Khi người dùng bấm Hủy/đóng sheet hoặc một đường thoát có thể làm mất dữ liệu, ứng dụng quyết định lưu tự động hoặc đề xuất lựa chọn phù hợp.
4. Nếu người dùng đã chọn lưu, chỉ hiển thị trạng thái **đã lưu** khi ghi bền vững thực sự thành công.
5. Trở về chi tiết A, giữ khả năng tìm lại nháp nếu chưa gửi.

Không nên tạo thêm một báo cáo mới chỉ vì một sheet được mở lại sau khi app vào nền rồi quay lại.

### 11.3. Deep link và thông báo

Giả sử người dùng nhấn thông báo **“Công việc B có cập nhật”** khi đang sửa biên bản A:

- Bảo toàn tiến độ A theo chính sách lưu.
- Xác minh phiên đăng nhập, quyền truy cập và công việc B còn tồn tại trước khi mở.
- Điều hướng đến B bằng **định danh ổn định**, không dựa vào chỉ số hàng trong danh sách.
- Nếu ứng dụng chưa chạy, dựng lại shell/tab và đường điều hướng cần thiết; không push nhiều bản sao màn hình.
- Nếu người dùng bấm Back, quay về nơi hợp lý theo ngữ cảnh đã mở; nếu đi vào từ một nguồn ngoài, có đường về khu vực chính dễ hiểu.
- Nếu link hết hạn hoặc không có quyền, hiển thị thông tin có ích mà không lộ dữ liệu riêng tư.

**Deep link không phải bằng chứng ủy quyền.** Không mở màn hình thông tin nhạy cảm chỉ vì URL hay payload thông báo có một mã công việc.

### 11.4. Mạng và đồng bộ

Điều hướng không được che giấu sự thật về trạng thái dữ liệu:

- **Đã lưu trên thiết bị**: dữ liệu đã được ghi bền vững ở phía client.
- **Chờ đồng bộ**: chưa có xác nhận máy chủ.
- **Đang gửi/đang xác minh**: yêu cầu có thể đang thực hiện hoặc kết quả chưa rõ.
- **Đã đồng bộ**: backend đã xác nhận thành công.

Nếu timeout sau khi máy chủ đã nhận yêu cầu, thử gửi lại cần cơ chế chống trùng/idempotency ở backend. Đừng chuyển người dùng về tab Công việc và thông báo “Hoàn tất” chỉ vì request đã được khởi tạo.

## 12. Quyền truy cập và hệ thống: không tự vẽ lại mẫu hệ điều hành

Ứng dụng FieldNotes có thể cần camera, ảnh, vị trí, thông báo hoặc sinh trắc học. iOS cung cấp các API/luồng tương tác có quyền và giới hạn cụ thể.

- Hỏi quyền **khi người dùng thực sự chuẩn bị dùng tính năng**, kèm giải thích ngắn về giá trị nếu cần; tránh xin dồn mọi quyền ngay màn hình đầu.
- Ưu tiên **system picker** khi chỉ cần chọn một ảnh, thay vì xin quyền truy cập thư viện ảnh rộng hơn mức cần thiết.
- Khi người dùng từ chối quyền, đưa lựa chọn tiếp tục an toàn hoặc hướng dẫn vào Settings nếu thực sự cần; không lặp hộp thoại vô hạn.
- Không tự vẽ hộp thoại giống hệt permission prompt để gây nhầm lẫn nguồn cấp quyền.
- Nếu có thay đổi quyền trong Settings khi ứng dụng ở nền, khi quay lại cần đọc lại trạng thái theo API và cập nhật giao diện.
- Tác vụ nền iOS có giới hạn về điều kiện và thời điểm chạy; không thiết kế UX dựa vào giả định mọi BackgroundTasks luôn chạy ngay.

Ví dụ UX: khi thêm ảnh mà người dùng không cho phép camera, ứng dụng có thể đưa lựa chọn chọn ảnh từ bộ chọn hệ thống hoặc lưu bản nháp không có ảnh nếu quy tắc nghiệp vụ cho phép. Nếu ảnh là bắt buộc, phải giải thích rõ điều kiện hoàn tất thay vì coi sự từ chối là lỗi không có đường ra.

## 13. SwiftUI: một mẫu tab + navigation stack

Đoạn mã dưới đây minh họa ba khu vực cấp cao, dùng **TabView** cùng một **NavigationStack** cho danh sách Công việc. Nó là ví dụ học tập, không có API/network hoặc lưu nháp. Chọn project SwiftUI có **deployment target iOS 16 trở lên** nếu sử dụng NavigationStack.

~~~swift
import SwiftUI

struct WorkOrder: Identifiable, Hashable {
    let id: UUID
    let title: String
}

struct FieldNotesHome: View {
    private let workOrders = [
        WorkOrder(id: UUID(), title: "Kiểm tra máy bơm A"),
        WorkOrder(id: UUID(), title: "Kiểm tra tủ điện B")
    ]

    var body: some View {
        TabView {
            NavigationStack {
                List(workOrders) { order in
                    NavigationLink(value: order) {
                        Text(order.title)
                    }
                }
                .navigationTitle("Công việc")
                .navigationDestination(for: WorkOrder.self) { order in
                    WorkOrderDetail(order: order)
                }
            }
            .tabItem {
                Label("Công việc", systemImage: "list.bullet")
            }

            NavigationStack {
                Text("Báo cáo và bản nháp")
                    .navigationTitle("Báo cáo")
            }
            .tabItem {
                Label("Báo cáo", systemImage: "doc.text")
            }

            NavigationStack {
                Text("Tùy chọn ứng dụng")
                    .navigationTitle("Cài đặt")
            }
            .tabItem {
                Label("Cài đặt", systemImage: "gearshape")
            }
        }
    }
}

struct WorkOrderDetail: View {
    let order: WorkOrder

    var body: some View {
        VStack(spacing: 16) {
            Text(order.title)
                .font(.headline)
            Text("Thông tin công việc minh họa.")
        }
        .navigationTitle("Chi tiết công việc")
    }
}
~~~

**Cách đọc mã:** tab điều hướng giữa ba khu vực; mỗi tab có không gian điều hướng riêng; chạm một công việc dùng NavigationLink để mở chi tiết và tạo hành vi Back theo hệ thống. **WorkOrder.id ở ví dụ được tạo trong bộ nhớ khi khởi tạo view**, nên chỉ đủ để minh họa; trong ứng dụng thật cần dùng ID ổn định từ dữ liệu để phục hồi đường dẫn và deep link chính xác.

Với iOS/iPadOS mới hơn, SwiftUI có thêm cách khai báo **Tab** và style tab bar/sidebar thích ứng. Không bắt buộc đổi sang API mới trong mọi dự án; lựa chọn cần phù hợp deployment target, thiết kế iPhone/iPad và phiên bản toolchain đang dùng.

### 13.1. Điều hướng theo route và kiểm soát deep link

Trong dự án thật, nên biểu diễn đích điều hướng bằng một kiểu dữ liệu đơn giản, ví dụ:

~~~swift
import SwiftUI

enum WorkRoute: Hashable {
    case detail(id: String)
    case report(id: String)
}

struct WorkNavigation: View {
    @State private var path: [WorkRoute] = []

    var body: some View {
        NavigationStack(path: $path) {
            VStack {
                Button("Mở công việc A") {
                    path.append(.detail(id: "WO-A"))
                }
            }
            .navigationTitle("Công việc")
            .navigationDestination(for: WorkRoute.self) { route in
                switch route {
                case .detail(let id):
                    Text("Chi tiết công việc: \(id)")
                case .report(let id):
                    Text("Báo cáo: \(id)")
                }
            }
        }
    }
}
~~~

Đây chỉ là **khung điều hướng**. Đường dẫn thật phải kiểm tra **quyền và sự tồn tại của dữ liệu**, rồi tải qua repository; mã route đơn thuần không cấp quyền xem nội dung. Nếu có nút chuyển sang report, ứng dụng phải có điều hướng hợp lệ thay vì đặt path tùy tiện từ callback mạng. Nếu hỗ trợ lưu/restoration route, phải thống nhất quy tắc khi ID cũ không còn tồn tại.

## 14. SwiftUI: sheet có thao tác hủy an toàn

Ví dụ sau tập trung vào **ngữ nghĩa đóng sheet** khi có dữ liệu chưa lưu. Nó **không lưu xuống database**, nên không được dùng thay chức năng tạo biên bản sản xuất.

~~~swift
import SwiftUI

struct ReportEditorSheet: View {
    @Environment(\.dismiss) private var dismiss
    @State private var note = ""
    @State private var showDiscardChoice = false

    var body: some View {
        NavigationStack {
            Form {
                TextField("Ghi chú", text: $note, axis: .vertical)
                    .lineLimit(3...6)
            }
            .navigationTitle("Tạo biên bản")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Hủy") {
                        if note.isEmpty {
                            dismiss()
                        } else {
                            showDiscardChoice = true
                        }
                    }
                }
            }
            .confirmationDialog(
                "Bỏ thay đổi chưa lưu?",
                isPresented: $showDiscardChoice
            ) {
                Button("Bỏ thay đổi", role: .destructive) {
                    dismiss()
                }
                Button("Tiếp tục chỉnh sửa", role: .cancel) {}
            } message: {
                Text("Ghi chú chưa được lưu trên thiết bị.")
            }
        }
        .interactiveDismissDisabled(!note.isEmpty)
    }
}

struct NewReportButton: View {
    @State private var showingEditor = false

    var body: some View {
        Button("Tạo biên bản") {
            showingEditor = true
        }
        .sheet(isPresented: $showingEditor) {
            ReportEditorSheet()
        }
    }
}
~~~

Nhìn từ UX, ví dụ thể hiện **Hủy** không giống **Back**; khi ghi chú không rỗng, một thao tác vuốt đóng sheet không làm rơi dữ liệu mà không có lựa chọn. Nhưng để hoàn thiện:

1. Cần thêm nút **Lưu** gọi repository và chỉ dismiss sau khi lưu thành công (hoặc quy định lưu nháp tự động).
2. Đánh giá các đường thoát khác khi đăng xuất, thay đổi quyền và hệ điều hành kết thúc tiến trình.
3. Cân nhắc chọn **confirmation dialog có thêm “Lưu bản nháp”** nếu nghiệp vụ hỗ trợ.
4. Viết test xác nhận dữ liệu được khôi phục từ lưu trữ bền vững, không chỉ từ biến note trong RAM.
5. Dịch các nhãn qua hệ bản địa hóa; thử với VoiceOver và Dynamic Type.

Trong dự án UIKit, có thể dùng **UINavigationController**, **UITabBarController**, **UISplitViewController** và cơ chế trình bày **UIViewController** dạng sheet; với dữ liệu chưa lưu, triển khai quản lý dismissal/presentation theo API UIKit tương ứng. Tránh tự dựng một navigation controller trong khi đã có hệ điều hướng khác quản lý cùng một màn hình mà không thống nhất ownership.

## 15. Ma trận kiểm thử điều hướng và tương tác

Kiểm thử cần phân biệt **đúng cấu trúc**, **đúng dữ liệu** và **đúng điều kiện thiết bị**. Một app trông đúng trên iPhone cỡ trung bình nhưng gây mất bản nháp khi vào nền hoặc ẩn toàn bộ hành động trên iPad chưa đạt tiêu chí.

| Tình huống | Thao tác kiểm thử | Kết quả đạt yêu cầu |
|---|---|---|
| Chuyển tab | Từ chi tiết A → tab Báo cáo → tab Công việc | Quay về ngữ cảnh hợp lệ của A hoặc vị trí được quy định rõ; không tạo màn hình lặp. |
| Quay lại bằng nút hệ thống | Danh sách → chi tiết → Back | Trở về danh sách và giữ bộ lọc/vị trí phù hợp. |
| Cử chỉ quay lại | Mở chi tiết rồi dùng gesture được OS hỗ trợ | Không bị gesture tùy biến chặn bất thường; không mất dữ liệu. |
| Mở/đóng sheet không sửa | Mở sheet rồi chọn Hủy/đóng | Trở lại màn hình trước, không tạo bản nháp rỗng ngoài ý muốn. |
| Đóng sheet có dữ liệu | Nhập ghi chú → kéo sheet hoặc bấm Hủy | Không mất dữ liệu âm thầm; có quy tắc lưu hoặc xác nhận rõ. |
| Xác nhận phá hủy | Chọn xóa một bản nháp | Hậu quả rõ, có lựa chọn hủy hoặc undo theo quy tắc đã chọn. |
| Dynamic Type | Tăng cỡ chữ trên iPhone nhỏ | Tiêu đề/tab/form và nút còn truy cập được, không cắt nội dung thiết yếu. |
| VoiceOver | Duyệt tab, danh sách, sheet, xác nhận | Nhãn, thứ tự focus và thông báo trạng thái hợp lý. |
| iPad đổi kích thước | Mở dạng hai cột, thu cửa sổ | Selection đúng, không mất đích chi tiết, không tạo đường điều hướng cụt. |
| Deep link khi app chưa chạy | Mở link đến công việc A | Xác thực, kiểm tra quyền, dựng đúng tab/đường dẫn hoặc thông báo không khả dụng. |
| Deep link khi đang nhập B | Tạo biên bản B → nhấn thông báo A | B được bảo toàn; mở A hợp lệ; có lối tìm lại B. |
| Hết phiên | App ở nền, phiên hết hạn, mở lại | Yêu cầu đăng nhập khi cần; không lộ dữ liệu và không xóa nháp hợp lệ trái ý. |
| Mất mạng trong khi gửi | Gửi báo cáo rồi ngắt mạng/chuyển app | Không thông báo thành công sai hoặc tạo báo cáo trùng khi retry. |
| Process death | Lưu nháp → app vào nền → tiến trình bị OS kết thúc → mở lại | Khôi phục dữ liệu đã xác nhận lưu; route được phục hồi theo chính sách. |
| Quyền bị từ chối | Từ chối camera hoặc ảnh rồi quay lại | Có lựa chọn thay thế hoặc giải thích hợp lệ, không bị kẹt tại modal. |

### 15.1. Gherkin: hành trình có thể nghiệm thu

~~~gherkin
Feature: Điều hướng và tương tác đúng quy ước iOS

  Scenario: Mở công việc rồi quay lại
    Given kỹ thuật viên đang ở tab "Công việc"
    And danh sách được lọc theo "Chưa hoàn tất"
    When kỹ thuật viên chọn công việc A
    Then màn hình chi tiết của A xuất hiện
    When kỹ thuật viên dùng Back theo cơ chế hệ thống
    Then danh sách trước đó được hiển thị
    And bộ lọc "Chưa hoàn tất" vẫn phù hợp

  Scenario: Đóng sheet khi có thay đổi chưa lưu
    Given kỹ thuật viên mở sheet tạo biên bản A
    And đã nhập ghi chú chưa được lưu bền vững
    When kỹ thuật viên yêu cầu hủy hoặc dismiss sheet
    Then ứng dụng không âm thầm xóa ghi chú
    And cung cấp lựa chọn an toàn theo chính sách lưu của sản phẩm

  Scenario: Nhấn thông báo trong khi đang sửa bản nháp
    Given kỹ thuật viên có bản nháp B đang chỉnh sửa
    When mở thông báo dẫn đến công việc A
    Then ứng dụng bảo toàn tiến độ B theo chính sách đã định
    And kiểm tra quyền trước khi mở A
    And kỹ thuật viên có thể tìm lại bản nháp B

  Scenario: Đồng bộ qua gián đoạn
    Given biên bản A đã được lưu cục bộ
    When ứng dụng gửi A rồi mạng mất trước khi nhận phản hồi
    And kỹ thuật viên quay lại ứng dụng
    Then ứng dụng không báo "Đã đồng bộ" khi chưa xác nhận kết quả
    And mọi lần thử lại đều không tạo biên bản trùng ngoài ý muốn
~~~

### 15.2. Bài kiểm thử định lượng và quan sát UX

Để đánh giá khả năng người dùng hiểu điều hướng, nhóm có thể đo:

- **Tỷ lệ hoàn thành tác vụ:** số người thực hiện đúng hành trình / tổng số người tham gia hợp lệ, với cùng điều kiện và đề bài.
- **Số lần đi nhầm khu vực:** người dùng mất bao nhiêu bước để tìm tab Báo cáo và quay về nháp.
- **Thời gian tìm lối quay lại:** từ lúc mở chi tiết hoặc sheet đến khi xác định được đường trở về.
- **Tỷ lệ mất nội dung đã xác nhận lưu:** dữ liệu được ứng dụng báo lưu thành công nhưng không phục hồi sau gián đoạn.
- **Lỗi điều hướng/khôi phục:** deep link sai mục, stack lặp, tab mất selection, sheet không thể đóng.

Không có một ngưỡng chung áp dụng mọi sản phẩm. Chọn mục tiêu dựa trên rủi ro, nhóm người dùng và mức độ quan trọng của tác vụ; phân tích thêm kết quả theo phiên bản iOS, thiết bị, VoiceOver và kích thước chữ.

## 16. Những lưu ý khi chuyển từ Android hoặc dùng đa nền tảng

### 16.1. Đừng sao chép nguyên giao diện Android sang iOS

Android thường có cơ chế điều hướng Back và các quy ước hệ thống riêng; iOS phân biệt **Back trong navigation stack** với **dismiss modal** theo cách người dùng quen thuộc. Một ứng dụng dùng chung nghiệp vụ không bắt buộc có cách bố trí, cử chỉ hoặc vị trí tất cả nút giống hệt nhau trên hai hệ điều hành.

| Khía cạnh | Cân nhắc trên iOS/iPadOS |
|---|---|
| Back | Ưu tiên điều hướng stack theo mẫu hệ thống, không giả lập một nút Back Android ở mọi màn hình. |
| Điều hướng cấp cao | Tab bar hoặc sidebar thích ứng; giữ cấu trúc ổn định. |
| Tác vụ tạm | Sheet/confirmation dialog với hành động hủy/hoàn tất rõ ràng. |
| Menu và hành động | Dùng toolbar, menu, context menu phù hợp hành trình. |
| Gesture | Giữ cử chỉ hệ thống và cung cấp phương án thay thế có thể tiếp cận. |
| Tablet | Tận dụng split view/sidebar, kích thước cửa sổ và bàn phím/trackpad. |
| Quyền | Dùng luồng quyền và picker của iOS, không tự giả giao diện hệ thống. |
| Vòng đời | Scene và process termination có giới hạn riêng; dữ liệu quan trọng cần lưu bền vững. |

### 16.2. Flutter, React Native hoặc công nghệ chia sẻ UI

Nếu dùng framework đa nền tảng, thiết kế vẫn phải đáp ứng kỳ vọng người dùng iOS:

- Chọn widget/component cho tab, navigation stack và modal theo hành vi nền tảng khi thích hợp.
- Kiểm tra **cử chỉ quay lại và dismiss**, kể cả khi luồng được xây bằng navigator của framework.
- Đảm bảo **VoiceOver, Dynamic Type, safe area, bàn phím** và điều hướng trên iPad thực sự hoạt động.
- Mỗi plugin camera, thông báo, file picker hoặc background task vẫn phải tuân theo SDK gốc và quyền iOS.
- Điều hướng theo deep link phải kiểm tra quyền và khôi phục đúng dữ liệu; chia sẻ route model không đồng nghĩa chia sẻ toàn bộ giao diện giữa hai OS.

Đánh giá quyết định **native hay đa nền tảng** bằng hành vi sản phẩm thật: nếu cần nhiều thành phần iOS rất đặc thù hoặc tích hợp SDK sâu, phải tính chi phí bridge/kiểm thử; nếu phần lớn quy trình tương tự hai nền tảng, chia sẻ UI/logic có thể có lợi. **Sự đúng đắn của UX vẫn phải được thử trên iOS thật**.

## 17. Các sai lầm thường gặp

| Sai lầm | Vì sao có vấn đề? | Cách cải thiện |
|---|---|---|
| Tab “Tạo mới” chỉ đóng vai trò nút hành động | Làm mờ ranh giới khu vực và hành động | Đưa lệnh tạo vào toolbar/nút theo ngữ cảnh hoặc tác vụ phù hợp. |
| Mở mọi màn hình bằng sheet | Người dùng không hiểu phân cấp, khó đi lại giữa nội dung | Dùng stack/split view cho danh sách → chi tiết, sheet cho tác vụ tạm. |
| Back luôn về Home | Mất ngữ cảnh, buộc người dùng tìm lại mục | Tôn trọng stack và nguồn khởi phát. |
| Thay Back hệ thống bằng nút riêng mà quên gesture | Hành vi thiếu nhất quán và khó tiếp cận | Ưu tiên container điều hướng chuẩn. |
| Vuốt sheet làm mất dữ liệu nhập | Người dùng mất nỗ lực và niềm tin | Lưu nháp hoặc kiểm soát dismissal và hỏi xác nhận. |
| Dùng alert cho mọi thành công/lỗi mạng | Cắt ngang công việc và gây mỏi tương tác | Thông báo trạng thái trong ngữ cảnh, alert khi thật sự cần quyết định. |
| Chỉ dùng màu/icon để báo trạng thái | VoiceOver và người có hạn chế thị giác khó hiểu | Có chữ, nhãn và trạng thái truy cập được. |
| Giữ toàn bộ bản nháp trong @State | Mất dữ liệu sau process death | Lưu bền vững, khôi phục từ repository. |
| Nhấn thông báo là push thêm màn hình không kiểm soát | Stack lặp và lạc ngữ cảnh | Điều hướng bằng ID/route, kiểm tra quyền và tránh bản sao. |
| iPad chỉ kéo giãn màn iPhone | Không tận dụng không gian hoặc làm UI rối | Xem split view/sidebar và kích thước cửa sổ. |
| Gesture bí mật là lối duy nhất để xóa/sửa | Không khám phá được, không tương thích một số công cụ hỗ trợ | Có lệnh tương đương dễ tìm và được gắn nhãn. |
| Giả định công việc nền luôn chạy đúng lúc | Trạng thái UI sai khi OS trì hoãn | Phân biệt lưu cục bộ, chờ và xác nhận máy chủ. |
| Dùng chung UI đa nền tảng rồi bỏ qua thử iOS | Lỗi tab/Back/sheet/quyền trên thiết bị | Thử SwiftUI/UIKit-native behavior hoặc framework bridge trên iOS. |

## 18. Bài thực hành: thiết kế hành trình FieldNotes đúng quy ước iOS

### Đề bài

Một nhóm phát triển ứng dụng kiểm tra hiện trường trên **iPhone và iPad**. Ba khu vực cấp cao là **Công việc**, **Báo cáo**, **Cài đặt**. Từ công việc A, kỹ thuật viên có thể xem chi tiết, chụp ảnh và tạo biên bản gồm ghi chú, đánh giá, ảnh. Họ có thể mất mạng, nhận cuộc gọi hoặc nhấn thông báo công việc B giữa chừng. Ứng dụng phải hỗ trợ VoiceOver và Dynamic Type. Bản nháp đã thông báo lưu thành công không được mất sau khi tiến trình bị hệ điều hành kết thúc; đồng bộ máy chủ có thể bị trì hoãn.

Đây là tình huống **giả định để luyện tập**, không phải yêu cầu phát hành của một sản phẩm có thật.

Yêu cầu thực hiện:

1. Vẽ **sơ đồ thông tin** có ít nhất ba khu vực cấp cao, đường danh sách → chi tiết → báo cáo và lối quay lại.
2. Chọn thành phần iOS cho từng tương tác: **TabView, NavigationStack hoặc NavigationSplitView, sheet, confirmationDialog, alert, menu/toolbar**. Nêu lý do cho từng lựa chọn.
3. Vẽ riêng luồng **Back** từ chi tiết và **Hủy** từ sheet có dữ liệu chưa lưu. Liệt kê những kết quả người dùng có thể chọn.
4. Thiết kế hành vi trên **iPhone màn hình nhỏ**, **iPad màn hình rộng** và **iPad cửa sổ thu hẹp**; chỉ ra state cần giữ khi chuyển bố cục.
5. Viết ít nhất **năm trường hợp kiểm thử** gồm gesture Back, dismiss sheet, deep link, process death và VoiceOver hoặc Dynamic Type.
6. Đặt thông điệp cụ thể cho trạng thái **đã lưu trên thiết bị, chờ đồng bộ, đang xác minh và đã đồng bộ**; tránh mâu thuẫn với kết quả thật.
7. Chọn một tác vụ cần quyền camera hoặc photo picker, mô tả đường đi khi được cấp quyền và khi từ chối.
8. Giải thích những thành phần nào có thể chia sẻ khi dùng framework đa nền tảng và những hành vi nào vẫn phải kiểm tra riêng trên iOS.

### Gợi ý tự đối chiếu

- Tab bar biểu diễn **các khu vực cấp cao**, không thay cho nút lưu, xóa hoặc tạo biên bản.
- Màn hình chi tiết nằm trong **phân cấp**; sheet phục vụ **tác vụ tạm** và có đường hủy/hoàn thành.
- **Back** và **Cancel/Close** có ý nghĩa khác nhau; rời sheet có dữ liệu nhập phải bảo vệ nỗ lực đã bỏ ra.
- iPad có thể dùng **split view/sidebar** khi phù hợp; bố cục và selection không được mất chỉ vì thay đổi kích thước.
- Các đường điều hướng từ **thông báo/deep link** kiểm tra quyền và tránh stack lặp.
- Dữ liệu có giá trị nghiệp vụ phải lưu bền vững; trạng thái UI được phục hồi theo chính sách, không thay thế backend.
- VoiceOver, font lớn và phương thức nhập khác vẫn hoàn thành được hành trình; không phụ thuộc gesture bí mật.
- Quy trình kiểm thử bao gồm **thiết bị thật**, trạng thái offline và tình huống tiến trình bị hệ điều hành kết thúc.

## 19. Tài liệu tham khảo chính thức

Các tài liệu Apple dưới đây giúp đối chiếu quy ước và API theo phiên bản iOS/Xcode đang hỗ trợ:

- [Apple Human Interface Guidelines — Designing for iOS](https://developer.apple.com/design/human-interface-guidelines/designing-for-ios): nguyên tắc thiết kế phù hợp iPhone.
- [Apple HIG — Tab bars](https://developer.apple.com/design/human-interface-guidelines/tab-bars): điều hướng giữa các khu vực cấp cao.
- [Apple HIG — Toolbars](https://developer.apple.com/design/human-interface-guidelines/toolbars): nút Back/Close, tiêu đề và hành động.
- [Apple HIG — Sheets](https://developer.apple.com/design/human-interface-guidelines/sheets): tác vụ modal tạm thời.
- [Apple HIG — Alerts](https://developer.apple.com/design/human-interface-guidelines/alerts): cảnh báo và quyết định quan trọng.
- [Apple HIG — Gestures](https://developer.apple.com/design/human-interface-guidelines/gestures): cử chỉ chuẩn, hành vi dễ đoán và lối tương tác thay thế.
- [Apple HIG — Sidebars](https://developer.apple.com/design/human-interface-guidelines/sidebars): điều hướng thích ứng trên màn hình rộng.
- [SwiftUI — NavigationStack](https://developer.apple.com/documentation/swiftui/navigationstack): điều hướng phân cấp.
- [SwiftUI — NavigationSplitView](https://developer.apple.com/documentation/swiftui/navigationsplitview): cấu trúc nhiều cột.

Tài liệu có thể thay đổi theo thời gian; khi triển khai chức năng cụ thể, đọc phần **availability**, yêu cầu deployment target và ví dụ cho phiên bản SDK đang dùng.

## 20. Tổng kết

Thiết kế theo quy ước iOS là **thiết kế hành trình có thể dự đoán và hoàn thành an toàn**, không chỉ là sao chép màu sắc, icon hoặc hiệu ứng của hệ điều hành. Dùng **tab** cho khu vực cấp cao, **stack/split view** cho phân cấp, **sheet** cho tác vụ tạm, **toolbar/menu/dialog** cho hành động theo ngữ cảnh và **alert** cho vấn đề quan trọng. Tôn trọng Back, gesture, Dynamic Type, VoiceOver, quyền hệ thống và bố cục iPad. Đồng thời, phân biệt **điều hướng trong UI** với **lưu dữ liệu bền vững và xác nhận nghiệp vụ**, để các gián đoạn, deep link, mất mạng hoặc tiến trình bị kết thúc không làm mất công việc người dùng đã hoàn thành. Những nguyên tắc này áp dụng dù đội ngũ dùng SwiftUI, UIKit hay một giải pháp đa nền tảng có tích hợp iOS gốc.
