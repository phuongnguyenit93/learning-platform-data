# Phản hồi, khả năng khám phá và tính nhất quán của thao tác

## 1. Vì sao một chương trình đúng vẫn có thể khó sử dụng?

Trong **tương tác người và máy (Human–Computer Interaction, HCI)**, người dùng không trực tiếp quan sát thuật toán, cấu trúc dữ liệu hay trạng thái trong bộ nhớ. Họ tương tác thông qua giao diện: nút bấm, ô nhập liệu, menu, thông báo, bàn phím, cảm ứng, âm thanh hoặc các phương tiện hỗ trợ. Vì vậy, một chức năng đã được lập trình đúng vẫn có thể bị đánh giá là “không hoạt động” nếu người dùng không biết **làm gì**, không biết **hệ thống đã nhận thao tác chưa**, hoặc không hiểu **kết quả vừa xảy ra**.

Hãy hình dung chức năng đặt hàng:

1. Người mua thấy nút `Đặt hàng` nhưng không biết cần điền địa chỉ trước hay sau khi nhấn.
2. Họ nhấn nút nhưng giao diện không đổi trong vài giây, nên nhấn thêm ba lần.
3. Màn hình bất ngờ chuyển sang trang khác, không nói đơn đã được tạo hay chưa.
4. Khi quay lại, nút tương tự ở trang khác mang nhãn `Xác nhận`, dù thực hiện cùng một hành động.

Hệ thống có thể đang xử lý đúng những request nhận được, nhưng trải nghiệm tạo ra **sự không chắc chắn**, **thao tác lặp** và **lỗi do hiểu sai**. Ba nguyên tắc nền tảng giúp giải quyết vấn đề là:

- **Phản hồi (feedback):** giao diện cho người dùng biết điều gì đã xảy ra hoặc đang diễn ra sau thao tác.
- **Khả năng khám phá (discoverability):** người dùng có thể nhận ra những thao tác khả dụng và cách thực hiện chúng.
- **Tính nhất quán (consistency):** những thao tác, quy ước và phản ứng tương tự hoạt động theo cách dễ dự đoán trên các phần của sản phẩm.

Ba nguyên tắc liên hệ với nhau. Nếu nút không dễ nhận ra, người dùng không bắt đầu được. Nếu nút nhận thao tác mà không phản hồi, người dùng không biết có nên chờ. Nếu cùng một hành động thay đổi vị trí, tên và quy tắc ở mỗi trang, người dùng phải học lại.

### 1.1. Từ mục tiêu đến hành động và đánh giá kết quả

Một mô hình hữu ích để phân tích tương tác là chu trình:

```mermaid
flowchart LR
    A["Mục tiêu của người dùng"] --> B["Nhận ra thao tác có thể làm"]
    B --> C["Chọn và thực hiện thao tác"]
    C --> D["Hệ thống xử lý và thay đổi trạng thái"]
    D --> E["Giao diện thông báo kết quả"]
    E --> F["Người dùng hiểu và đánh giá"]
    F -->|"Chưa đạt mục tiêu"| B
```

**Khả năng khám phá** hỗ trợ bước từ mục tiêu đến chọn hành động. **Phản hồi** hỗ trợ bước từ thay đổi trạng thái đến hiểu kết quả. **Tính nhất quán** giúp cả hai bước trở nên quen thuộc qua những lần sử dụng tiếp theo.

Có thể phân biệt hai khoảng cách trong thiết kế tương tác:

- **Khoảng cách thực hiện (gulf of execution):** người dùng biết mình muốn gì nhưng khó hiểu cần thao tác nào để đạt mục tiêu.
- **Khoảng cách đánh giá (gulf of evaluation):** người dùng đã thao tác nhưng khó hiểu trạng thái mới và việc đã đạt mục tiêu hay chưa.

Một giao diện tốt cố gắng thu hẹp cả hai khoảng cách bằng cách hiển thị thao tác rõ ràng và cung cấp phản hồi dễ diễn giải.

## 2. Phản hồi: hệ thống phải cho biết trạng thái

Phản hồi là thông tin giúp người dùng hiểu tác động của một hành động. Nó có thể là chữ, biểu tượng, thay đổi trạng thái nút, âm thanh, rung, thanh tiến trình hoặc thay đổi dữ liệu trên màn hình. Nhưng một hiệu ứng nhấp nháy đơn thuần chưa chắc là phản hồi đủ tốt: người dùng cần biết **hành động đã được nhận**, **đang xử lý**, **hoàn tất** hay **thất bại**.

### 2.1. Bốn giai đoạn cần thể hiện

| Trạng thái | Người dùng cần biết | Ví dụ trên màn hình đặt hàng |
| --- | --- | --- |
| **Sẵn sàng** | Có thể thực hiện thao tác nào? | Nút `Đặt hàng` rõ ràng khi thông tin bắt buộc hợp lệ. |
| **Đã nhận/đang xử lý** | Hệ thống có nhận yêu cầu chưa, có cần chờ không? | `Đang gửi đơn hàng…` kèm trạng thái tải. |
| **Thành công** | Kết quả cụ thể là gì, bước tiếp theo ở đâu? | `Đã tạo đơn DH-1042`, có đường dẫn xem đơn. |
| **Thất bại hoặc cần sửa** | Có vấn đề gì, dữ liệu nào cần sửa hoặc có thể thử lại không? | `Không thể lưu đơn vì số lượng vượt tồn kho`, chỉ ra sản phẩm liên quan. |

Sơ đồ trạng thái đơn giản:

```mermaid
stateDiagram-v2
    [*] --> SanSang
    SanSang --> DangXuLy: Người dùng nhấn Đặt hàng
    DangXuLy --> ThanhCong: Máy chủ xác nhận tạo đơn
    DangXuLy --> Loi: Yêu cầu thất bại
    Loi --> DangXuLy: Thử lại khi hợp lệ
    ThanhCong --> [*]
```

Mỗi trạng thái nên có thông tin mà người dùng có thể quan sát, đồng thời tương ứng với trạng thái ứng dụng thực tế. **Hiển thị “Đã đặt hàng” ngay sau khi gửi request không phải bằng chứng đơn đã được lưu thành công**. Nếu hệ thống còn xử lý bất đồng bộ, hãy thể hiện trạng thái phù hợp như `Đã tiếp nhận, đang xác minh thanh toán` rồi cập nhật kết quả khi có xác nhận.

### 2.2. Phản hồi cần kịp thời, nhưng không được gây nhiễu

Khi nhấn nút, người dùng thường mong thấy sự thay đổi ngay: hiệu ứng nhấn, trạng thái nút, nhãn đang xử lý hoặc thông báo. Với tác vụ lâu hơn, cần giúp họ hiểu rằng phần mềm vẫn đang làm việc.

| Tình huống | Phản hồi phù hợp |
| --- | --- |
| Thao tác gần như tức thời, chẳng hạn bật một tùy chọn cục bộ | Trạng thái bật/tắt thay đổi trực tiếp, nhãn và ý nghĩa rõ ràng. |
| Lưu dữ liệu qua mạng mất một khoảng ngắn | Nhãn `Đang lưu…` hoặc chỉ báo chờ ở gần nút; sau đó báo kết quả. |
| Tải một file lớn có thể đo tiến độ | Hiển thị tiến độ thực tế nếu có, cùng tên file và trạng thái. |
| Tác vụ dài nhưng không thể ước lượng phần trăm đáng tin | Chỉ báo đang hoạt động không xác định và thông tin có thể tiếp tục chờ hoặc làm việc khác. |
| Tác vụ hoàn tất nền | Thông báo trạng thái có liên quan, không làm mất ngữ cảnh đang làm việc. |

Các mốc thời gian phản hồi thường gặp trong tài liệu HCI có thể dùng làm **gợi ý thiết kế**, nhưng không có một ngưỡng duy nhất phù hợp cho mọi người dùng, thiết bị và mạng. Hãy ưu tiên thông tin đúng, quan sát được và kiểm tra với điều kiện sử dụng thực.

### 2.3. Progress bar, spinner và phần trăm có thật

Nếu hệ thống thực sự biết đã truyền được 6 MB trong tổng 10 MB, thanh tiến trình có thể hiển thị khoảng 60% cho **quá trình truyền**. Nhưng 60% bytes đã tải lên **không đồng nghĩa** tác vụ xử lý phía server đã hoàn tất 60%. Cần ghi rõ tên giai đoạn, ví dụ `Đang tải lên: 60%` và `Đang kiểm tra file`.

Nếu không thể đo tiến độ, dùng chỉ báo không xác định thay vì tăng phần trăm giả tới 99% rồi đứng lâu. Phản hồi sai làm giảm lòng tin, ngay cả khi giao diện trông sinh động.

### 2.4. Phản hồi thành công phải đủ cụ thể

`Xong!` thường kém hữu ích hơn `Đã lưu địa chỉ giao hàng`. Câu sau trả lời **đã làm gì** và xác nhận đúng đối tượng. Với thao tác có hậu quả lớn, bổ sung thông tin kiểm tra như mã đơn, số tiền, thời điểm xử lý hoặc liên kết xem chi tiết, miễn là chúng thực sự được hệ thống xác nhận.

Không cần hiện một toast cho mọi tương tác nhỏ. Ví dụ, khi chọn một tab và nội dung tab đổi ngay, thay đổi nội dung và trạng thái tab thường đã là phản hồi. Quá nhiều thông báo có thể che nội dung và khiến người dùng bỏ qua cảnh báo quan trọng.

## 3. Xử lý lỗi và giúp người dùng phục hồi

Một thông báo lỗi hiệu quả không chỉ nói rằng “đã có lỗi”. Nó giúp người dùng biết **điều gì sai**, **ảnh hưởng tới công việc hiện tại ra sao** và **có thể làm gì tiếp theo**.

| Thông báo thiếu thông tin | Thông báo hữu ích hơn | Vì sao |
| --- | --- | --- |
| `Error 400` | `Số điện thoại cần có 10 chữ số.` | Chỉ ra trường dữ liệu và cách sửa. |
| `Thất bại` | `Không lưu được địa chỉ. Dữ liệu bạn nhập vẫn được giữ; hãy thử lại.` | Giải thích hậu quả và hướng khôi phục. |
| `Không hợp lệ` | `Ngày nhận hàng phải từ ngày mai trở đi.` | Nêu rõ ràng buộc nghiệp vụ. |
| `Thử lại` | `Không kết nối được máy chủ. Kiểm tra mạng rồi thử lại.` | Nêu nguyên nhân có thể hành động được khi hệ thống có bằng chứng phù hợp. |

Tránh tiết lộ chi tiết nội bộ như stack trace, truy vấn SQL, token hoặc đường dẫn máy chủ cho người dùng cuối. Những chi tiết kỹ thuật có thể được lưu theo kênh chẩn đoán an toàn dành cho người vận hành.

### 3.1. Phòng ngừa lỗi trước khi xử lý lỗi

Một thiết kế tốt thường kết hợp:

- **Ràng buộc hợp lý:** chẳng hạn chọn ngày trong khoảng được phép, nhưng không che hoàn toàn yêu cầu của hệ thống.
- **Kiểm tra nhập liệu tại thời điểm phù hợp:** giúp phát hiện vấn đề sớm mà không ngắt quãng khi người dùng chưa nhập xong.
- **Ví dụ định dạng:** hiển thị `VD: 0912345678` nếu định dạng cần thiết và đúng với đối tượng sử dụng.
- **Giữ lại dữ liệu hợp lệ:** khi một trường sai, tránh buộc người dùng nhập lại toàn bộ biểu mẫu.
- **Khôi phục được:** cung cấp `Hoàn tác` khi hợp lý, hoặc đường dẫn quay lại mà không mất dữ liệu.

Ví dụ, nếu người dùng nhập mã giảm giá hết hạn, hãy báo `Mã SALE10 đã hết hạn`; giữ nguyên giỏ hàng và cho phép thay mã. Xóa giỏ hàng rồi chỉ báo `Không hợp lệ` sẽ khiến lỗi trở thành gánh nặng lớn.

### 3.2. Phân biệt hủy, hoàn tác và thử lại

- **Hủy (Cancel):** dừng thao tác trước khi hoàn tất, nếu hệ thống thực sự hỗ trợ. Không hiển thị `Đã hủy` khi yêu cầu phía server vẫn tiếp tục.
- **Hoàn tác (Undo):** phục hồi trạng thái trước đó sau một thao tác đã hoàn tất, khi quy tắc nghiệp vụ cho phép.
- **Thử lại (Retry):** thực hiện lại khi thao tác thất bại; với thao tác có tác dụng phụ, ứng dụng cần tránh tạo bản ghi hoặc thanh toán trùng.

Các hành động như xóa dữ liệu lâu dài, chuyển tiền hoặc thanh toán thường cần **xác nhận rõ hậu quả** và một cơ chế chống xử lý trùng ở phía server. Việc vô hiệu hóa nút `Gửi` chỉ giải quyết một phần hành vi ở giao diện, không thay thế kiểm soát trạng thái giao dịch.

## 4. Khả năng khám phá: làm rõ người dùng có thể làm gì

**Discoverability** là mức độ người dùng có thể tìm ra các thao tác khả dụng, đặc biệt khi lần đầu tiếp xúc với màn hình. Trong thiết kế giao diện, điều này gắn với ba khái niệm gần nhau nhưng không đồng nhất:

- **Affordance (khả năng cho phép hành động):** khả năng hành động mà một đối tượng thực sự cung cấp trong mối quan hệ với người dùng, chẳng hạn một nút có thể được nhấn.
- **Signifier (dấu hiệu gợi thao tác):** dấu hiệu để người dùng *nhận ra* nơi và cách thao tác: nhãn `Tìm kiếm`, đường viền ô nhập, biểu tượng kèm chú thích, dấu mũi tên mở menu.
- **Mapping (ánh xạ giữa điều khiển và kết quả):** mối quan hệ dễ hiểu giữa nút điều khiển và thứ nó thay đổi, chẳng hạn nút âm lượng ở cạnh nội dung điều khiển âm thanh.

Trong phần mềm, một hình chữ nhật trông như nút nhưng không thể nhấn là **signifier gây hiểu nhầm**. Ngược lại, một đường liên kết chỉ xuất hiện khi rê chuột có thể là hành động thật nhưng khó khám phá với người dùng bàn phím hoặc màn hình cảm ứng.

### 4.1. Nhãn rõ ràng tốt hơn biểu tượng mơ hồ

Xét ba nút:

| Thiết kế | Người dùng có thể hiểu gì? | Điều cần cân nhắc |
| --- | --- | --- |
| Chỉ có biểu tượng ba chấm | Có thêm lựa chọn nhưng không rõ lựa chọn nào | Có thể phù hợp với menu bổ sung nếu dấu hiệu và vị trí quen thuộc. |
| Nút `Thêm` | Không rõ thêm sản phẩm, địa chỉ hay người dùng | Nên gắn tên đối tượng: `Thêm địa chỉ`. |
| Nút `Lưu thay đổi` | Biết tương đối rõ hành động và mục tiêu | Dùng cùng nhãn ở các màn hình thực hiện hành động tương đương. |

Không nên mặc định mọi người hiểu một biểu tượng theo cùng nghĩa. Thùng rác thường gợi xóa, nhưng không truyền đạt được xóa tạm thời hay xóa vĩnh viễn. Khi hậu quả quan trọng, hiển thị nhãn hoặc lời giải thích đủ cụ thể.

### 4.2. Các cách tăng khả năng khám phá

1. **Ưu tiên hành động chính:** đặt hành động quan trọng ở vị trí dễ tìm, phân biệt với hành động phụ nhưng vẫn giữ thao tác phụ cần thiết có thể truy cập.
2. **Dùng nhãn diễn đạt theo mục tiêu:** `Xem lịch sử đơn hàng` dễ đoán hơn `Chi tiết` khi đứng ngoài ngữ cảnh.
3. **Tạo phân cấp thông tin:** tiêu đề, nhóm trường và thứ tự phù hợp với quy trình người dùng nghĩ tới.
4. **Cho thấy lựa chọn hiện có:** menu, tab, link, bộ lọc và ô nhập có dấu hiệu tương tác rõ ràng.
5. **Phản ánh ràng buộc có thể hiểu:** nếu nút chưa dùng được, chỉ ra điều kiện còn thiếu ở gần vị trí thao tác.
6. **Cho phép học dần:** nội dung nâng cao có thể mở theo nhu cầu, nhưng tác vụ phổ biến không nên bị giấu sau quá nhiều lớp.

**Khám phá được không có nghĩa mọi hành động đều phải hiện đồng thời.** Một giao diện dày đặc có thể khiến người dùng không tìm được thứ cần thiết. Thiết kế cần cân bằng giữa tính dễ thấy, độ ưu tiên, độ phức tạp và tần suất sử dụng.

### 4.3. Đừng nhầm “disabled” với hướng dẫn sử dụng

Một nút `Tiếp tục` bị làm mờ nhưng không kèm giải thích có thể khiến người dùng không hiểu vì sao chưa thể đi tiếp. Một số hướng xử lý:

- Đặt yêu cầu bắt buộc ngay cạnh trường liên quan và thông báo còn thiếu khi phù hợp.
- Nếu dùng `disabled`, giữ thông tin nguyên nhân ở nơi có thể đọc được bằng cả bàn phím và công nghệ hỗ trợ.
- Nếu hành động là kiểm tra biểu mẫu, đôi khi để nút hoạt động rồi nêu lỗi cụ thể hữu ích hơn vô hiệu hóa từ đầu.

Không có một quy tắc luôn đúng: cần kiểm tra bằng nhiệm vụ và đối tượng người dùng thực tế. Nút disabled chuẩn của HTML thường không nhận focus bằng phím Tab, nên thông tin lý do không được chỉ gắn trong tooltip của chính nút đó.

## 5. Thiết kế điều hướng và bước tiếp theo có thể đoán

Trong một sản phẩm có nhiều màn hình, người dùng cần biết:

- **Tôi đang ở đâu?** Tiêu đề, vị trí trong quy trình, breadcrumb khi phù hợp.
- **Tôi có thể đi đâu?** Menu, tab, nút tiến/lùi, lựa chọn rõ ràng.
- **Tôi vừa làm gì?** Đánh dấu lựa chọn, thay đổi trạng thái, kết quả đã lưu.
- **Tôi làm gì tiếp?** Hành động chính, bước tiếp theo hoặc hướng xử lý khi có lỗi.

Ví dụ luồng đăng ký tài khoản có ba bước `Thông tin cá nhân → Xác minh → Hoàn tất`. Một thanh chỉ báo bước nên phản ánh **bước hiện tại** và cho thấy liệu người dùng có thể quay lại mà giữ dữ liệu hay không. Nếu một bước bị khóa, hãy giải thích điều kiện cần hoàn thành trước.

### 5.1. Phân biệt link và button

- **Link** thường dùng để **đi tới tài nguyên hoặc trang khác**, chẳng hạn `Xem chi tiết đơn hàng`.
- **Button** thường dùng để **thực hiện hành động**, chẳng hạn `Lưu thay đổi`, `Xóa bộ lọc`, `Mở hộp thoại`.

Trong HTML, dùng `<a href="...">` cho điều hướng và `<button>` cho hành động giúp người dùng bàn phím, công nghệ hỗ trợ và trình duyệt có hành vi dự đoán được. Dùng một `<div>` giả làm nút mà không xử lý focus, phím Enter/Space, tên truy cập và trạng thái khiến khả năng khám phá và tính nhất quán giảm.

### 5.2. Dấu hiệu trạng thái giúp tự định hướng

Tab đang chọn, bộ lọc đang áp dụng, số lượng mục trong giỏ và trạng thái đã đọc/chưa đọc là những ví dụ về **dấu hiệu trạng thái**. Chúng hữu ích vì người dùng không phải ghi nhớ những thao tác đã thực hiện trong các màn hình trước.

Tuy nhiên, tránh chỉ truyền thông tin qua màu sắc. Một dấu chấm đỏ không có tên hoặc mô tả có thể khó hiểu với người nhìn màu kém hoặc người dùng trình đọc màn hình. Thêm nhãn như `3 thông báo chưa đọc` và bảo đảm thông tin tồn tại dưới dạng có thể đọc bởi công nghệ hỗ trợ.

## 6. Tính nhất quán: giảm chi phí học lại

**Consistency** giúp người dùng tạo một **mô hình tinh thần (mental model)**: khi đã biết một điều khiển hoạt động ra sao, họ có thể dự đoán hành vi của điều khiển tương tự ở nơi khác.

### 6.1. Ba phạm vi nhất quán

| Phạm vi | Nội dung nên nhất quán | Ví dụ |
| --- | --- | --- |
| **Trong cùng màn hình** | Tên gọi, bố cục, cách báo lỗi, thứ tự các bước | Các trường bắt buộc có quy ước nhãn và lỗi tương tự nhau. |
| **Giữa các màn hình của sản phẩm** | Điều hướng, hành động chính, biểu tượng, trạng thái tải, thuật ngữ | `Lưu thay đổi` có cùng cách hoạt động trong hồ sơ và cài đặt. |
| **Với quy ước nền tảng và lĩnh vực** | Phím tắt quen thuộc, hành vi nút, cách đóng mở hộp thoại, cách chọn | Tab chuyển focus, Enter kích hoạt điều khiển phù hợp; link mở trang. |

Một nút màu đỏ ở trang A có nghĩa `Xóa`, nhưng ở trang B lại có nghĩa `Lưu` là một lựa chọn dễ gây lỗi. Tương tự, nếu ở một màn hình `Hủy` nghĩa là đóng hộp thoại mà không thay đổi dữ liệu, thì ở màn hình khác từ đó không nên âm thầm xóa bản nháp.

### 6.2. Tính nhất quán về ngôn ngữ

Hãy chọn một thuật ngữ cho cùng một khái niệm và dùng xuyên suốt. Ví dụ:

| Không nhất quán | Cách thống nhất | Lý do |
| --- | --- | --- |
| `Giỏ hàng` / `Rổ hàng` / `Danh sách mua` | `Giỏ hàng` nếu đây là thuật ngữ sản phẩm đã chọn | Giảm việc suy đoán liệu chúng có cùng đối tượng không. |
| `Lưu` / `Cập nhật` / `Xác nhận` dùng luân phiên cho một hành động | `Lưu thay đổi` cho cùng thao tác ghi dữ liệu | Người dùng biết tác động cụ thể. |
| `Thành công!` nơi này, im lặng nơi khác | Quy tắc phản hồi theo mức độ quan trọng | Trải nghiệm dễ dự đoán và kiểm chứng. |

Tính nhất quán không có nghĩa cứng nhắc **dùng một từ cho mọi hành động**. `Thanh toán` cần khác `Lưu giỏ hàng` vì hậu quả khác nhau. Mục tiêu là **những hành động giống nhau phản ứng giống nhau; hành động có ý nghĩa khác phải được phân biệt rõ**.

### 6.3. Nhất quán về bố cục và thao tác

Các khu vực tương tự nên có cấu trúc tương tự: tiêu đề, nội dung, thao tác chính, thao tác phụ, thông báo trạng thái. Nếu sử dụng một hệ thống thiết kế (design system), nhóm có thể cung cấp các thành phần chung:

- `PrimaryButton` với kích thước, trạng thái focus, loading và disabled thống nhất.
- `FormField` có nhãn, gợi ý định dạng, vùng báo lỗi và mối liên hệ đến công nghệ hỗ trợ.
- `StatusMessage` có cách hiển thị success, warning, error phù hợp.
- `Dialog` có tiêu đề, focus, nút đóng, hành vi Escape và quy tắc xác nhận rõ ràng.

Những component chung giúp giảm sai lệch giao diện, nhưng **không tự bảo đảm trải nghiệm tốt**. Ví dụ, mọi nút xóa cùng màu đỏ vẫn chưa đủ nếu nút trên một màn hình xóa tạm thời còn trên màn hình khác xóa vĩnh viễn mà không có giải thích.

### 6.4. Khi nào nên khác biệt?

Có trường hợp cần phá vỡ một mẫu quen thuộc vì **hậu quả hoặc ngữ cảnh thật sự khác**: xóa tài khoản vĩnh viễn nên có tín hiệu mạnh hơn đóng một menu; thay đổi quyền quản trị có thể cần bước xác minh. Sự khác biệt phải có lý do rõ và được thể hiện nhất quán giữa các hành động cùng mức rủi ro.

## 7. Kết hợp ba nguyên tắc trong một luồng đặt hàng

Xét màn hình xác nhận đơn với các thông tin: hai sản phẩm, tổng tiền 216.000 đồng, địa chỉ giao hàng và lựa chọn thanh toán thử nghiệm.

| Thời điểm | Khả năng khám phá | Phản hồi | Tính nhất quán |
| --- | --- | --- | --- |
| Trước khi nhấn | Nút `Đặt hàng` nổi bật; điều kiện và tổng tiền rõ | Hiển thị dữ liệu đang chọn, sản phẩm còn/không còn hàng | Nhãn, vị trí nút, cách hiển thị tiền giống các bước trước |
| Khi nhấn | Người dùng biết thao tác chính vừa được kích hoạt | `Đang tạo đơn…`, ngăn gửi lặp ở giao diện | Mẫu trạng thái chờ giống các thao tác gửi khác |
| Khi thành công | Nút `Xem đơn hàng` dễ tìm | Mã đơn, trạng thái đã xác nhận, chi tiết đã lưu | Cùng định nghĩa trạng thái đơn như trong lịch sử mua |
| Khi lỗi tồn kho | Chỉ rõ mặt hàng và cách sửa số lượng | `Sản phẩm A chỉ còn 1 sản phẩm` | Lỗi hiển thị theo quy tắc chung của form |
| Khi mất kết nối | Có lựa chọn kiểm tra trạng thái hoặc thử lại an toàn | `Chưa xác nhận được kết quả. Kiểm tra đơn hàng trước khi gửi lại.` | Quy tắc lỗi mạng thống nhất với các giao dịch có tác dụng phụ |

### 7.1. Lỗi khó: người dùng không biết server đã xử lý chưa

Giả sử client gửi yêu cầu tạo đơn, server đã ghi đơn nhưng kết nối bị ngắt trước khi client nhận phản hồi. Nếu giao diện nói `Tạo đơn thất bại` rồi tự động gửi lại, người dùng có thể bị tạo hai đơn.

Đây là ví dụ HCI **gắn chặt với kiến trúc hệ thống**:

1. Giao diện thể hiện sự không chắc chắn: `Chưa xác nhận được kết quả đặt hàng`.
2. Ứng dụng có thể kiểm tra trạng thái qua mã yêu cầu hoặc tra cứu đơn nếu giao thức hỗ trợ.
3. API nên có cơ chế chống tạo lặp phù hợp, chẳng hạn **idempotency key** cho thao tác tạo đơn.
4. Chỉ thông báo `Đã tạo đơn` khi có bằng chứng đáng tin cậy; hiển thị hướng tiếp theo rõ ràng.

**Phản hồi đúng phải dựa trên trạng thái thật**, không chỉ trên một animation của nút bấm. Cơ chế kiểm soát ở backend và thiết kế thông báo ở frontend cần thống nhất.

### 7.2. Ngăn nhấn lặp mà vẫn giữ khả năng khôi phục

Khi gửi một yêu cầu, có thể tạm vô hiệu hóa nút gửi hoặc chuyển nó sang trạng thái `Đang xử lý…` để hạn chế nhấn lặp. Khi thất bại có thể thử lại, nút cần hoạt động trở lại. Nếu dữ liệu nhập vẫn còn, người dùng không phải nhập lại.

Đối với thao tác phức tạp, cần cân nhắc việc người dùng được phép hủy, điều hướng sang trang khác hay để tác vụ chạy nền. Giao diện không nên hứa `Hủy thành công` nếu việc dừng xử lý bên server chưa được xác nhận.

## 8. Tính dễ tiếp cận là một phần của phản hồi và khả năng khám phá

Một giao diện có thể dễ hiểu với người dùng chuột và màn hình lớn nhưng khó dùng với người chỉ dùng bàn phím, người có thị lực kém hoặc người dùng công nghệ hỗ trợ. Vì vậy, ba nguyên tắc cần được kiểm tra trên **nhiều phương thức tương tác**, không chỉ trên ảnh chụp màn hình.

### 8.1. Dấu hiệu thao tác dùng được với bàn phím

Các phần tử HTML phù hợp có sẵn ngữ nghĩa:

```html
<label for="email">Địa chỉ email</label>
<input id="email" name="email" type="email" autocomplete="email">

<button type="submit">Lưu thay đổi</button>
<a href="/orders">Xem đơn hàng</a>
```

Ở đây label gắn với input, button biểu thị hành động, link biểu thị điều hướng. Trình duyệt thường cung cấp khả năng dùng bàn phím và ngữ nghĩa cho trình đọc màn hình từ các phần tử này. Cần giữ **dấu focus nhìn thấy được** và thứ tự focus hợp lý; không xóa outline mà không thay thế bằng chỉ báo tương đương hoặc tốt hơn.

### 8.2. Phản hồi mà không chỉ phụ thuộc vào màu sắc

Một trường có viền đỏ khi sai cần thêm thông báo như `Email phải có ký tự @`, và thông báo đó nên được liên kết với trường. Tương tự, trạng thái thành công cần có chữ hoặc tên truy cập phù hợp bên cạnh màu sắc/biểu tượng.

Ví dụ minh họa ngữ nghĩa:

```html
<label for="phone">Số điện thoại</label>
<input id="phone" aria-invalid="true" aria-describedby="phone-error">
<p id="phone-error">Số điện thoại cần có 10 chữ số.</p>
```

Đây là **một trạng thái có lỗi minh họa**. Trong ứng dụng thật, `aria-invalid` và thông báo lỗi phải được cập nhật theo kết quả kiểm tra, thay vì luôn để `true`. Không nên phụ thuộc vào ARIA để thay thế validation và nhãn HTML cơ bản.

### 8.3. Thông báo cập nhật động

Nếu nội dung `Đang lưu` và `Đã lưu` được thay đổi bằng JavaScript mà không chuyển trang, người dùng trình đọc màn hình cần có cơ hội biết thông báo mới. Một vùng trạng thái phù hợp có thể là:

```html
<p id="save-status" role="status" aria-live="polite"></p>
```

Sau đó ứng dụng thay đổi `textContent` của vùng này khi trạng thái thay đổi. `role="status"` phù hợp với thông tin cập nhật không khẩn cấp; với lỗi nghiêm trọng đòi hỏi chú ý ngay, có thể cân nhắc cơ chế thông báo và quản lý focus khác. Không dùng `role="alert"` cho mọi thay đổi nhỏ vì quá nhiều thông báo gây gián đoạn. Hành vi thông báo cụ thể cần kiểm tra với trình đọc màn hình và trình duyệt mục tiêu.

### 8.4. Khám phá thao tác trên màn hình cảm ứng

Hover chỉ tồn tại với một số thiết bị đầu vào. Nếu nút `Xóa` hoặc `Sửa` chỉ xuất hiện khi rê chuột, người dùng cảm ứng hoặc bàn phím có thể không phát hiện được. Hãy bảo đảm điều khiển vẫn có thể được tìm thấy và kích hoạt; nếu dùng thao tác vuốt, cần cung cấp cách thay thế rõ ràng khi phù hợp.

## 9. Ví dụ triển khai: nút lưu có phản hồi và khả năng phục hồi

Ví dụ HTML/JavaScript dưới đây mô phỏng thao tác lưu cài đặt. Nó thể hiện:

- Nhãn hành động có thể hiểu được và nhóm lựa chọn được gắn nhãn.
- Phản hồi khi bắt đầu, thành công và lỗi.
- Ngăn gửi nhiều lần khi thao tác đang xử lý.
- Vùng trạng thái `role="status"` để thông báo thay đổi.
- Giữ nguyên lựa chọn của người dùng nếu lỗi để họ thử lại.

**Lưu ý:** Đây là mô phỏng cục bộ; hàm `luuGiaLap` không ghi database hoặc gửi HTTP. Giao diện chỉ thông báo kết quả mô phỏng. Trong sản phẩm thực, phải thay bằng lời gọi API và thông báo thành công dựa trên xác nhận thật của server.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Ví dụ phản hồi khi lưu</title>
</head>
<body>
  <h1>Cài đặt thông báo</h1>

  <form id="settings-form">
    <fieldset id="settings-fields">
      <legend>Tùy chọn</legend>

      <label>
        <input type="checkbox" id="notifications" checked>
        Nhận thông báo về đơn hàng
      </label>

      <p>
        <label>
          <input type="checkbox" id="simulate-error">
          Mô phỏng lỗi mạng để kiểm tra giao diện
        </label>
      </p>

      <button type="submit" id="save-button">Lưu cài đặt</button>
    </fieldset>
  </form>

  <p id="save-status" role="status" aria-live="polite"></p>

  <script>
    const form = document.getElementById("settings-form");
    const fields = document.getElementById("settings-fields");
    const status = document.getElementById("save-status");
    let saving = false;

    async function luuGiaLap(coLoi) {
      await new Promise(resolve => setTimeout(resolve, 700));
      if (coLoi) throw new Error("Mô phỏng mất kết nối");
    }

    form.addEventListener("submit", async function (event) {
      event.preventDefault();
      if (saving) return;

      // Chụp dữ liệu tại thời điểm nhấn Lưu.
      const nhanThongBao =
        document.getElementById("notifications").checked;
      const coLoi = document.getElementById("simulate-error").checked;
      saving = true;
      fields.disabled = true;
      status.textContent = "Đang mô phỏng lưu cài đặt…";

      try {
        await luuGiaLap(coLoi);
        status.textContent = nhanThongBao
          ? "Mô phỏng lưu thành công: bật thông báo."
          : "Mô phỏng lưu thành công: tắt thông báo.";
      } catch (error) {
        status.textContent =
          "Mô phỏng lưu thất bại. Các lựa chọn vẫn được giữ; hãy thử lại.";
      } finally {
        fields.disabled = false;
        saving = false;
      }
    });
  </script>
</body>
</html>
```

### 9.1. Phân tích ví dụ theo ba nguyên tắc

| Nguyên tắc | Chi tiết trong ví dụ | Ý nghĩa |
| --- | --- | --- |
| Phản hồi | `Đang mô phỏng lưu…`, thông báo thành công/lỗi | Người dùng biết hệ thống đang ở giai đoạn nào. |
| Khả năng khám phá | `Lưu cài đặt`, label checkbox, nhóm `Tùy chọn` | Mục đích của mỗi điều khiển được thể hiện rõ. |
| Tính nhất quán | Cùng một nút gửi, cùng một vùng trạng thái cho mỗi lần lưu | Các lần thao tác hoạt động theo quy ước dễ đoán. |
| Phục hồi lỗi | `finally` mở lại điều khiển; lựa chọn được giữ | Người dùng có thể sửa hoặc thử lại mà không nhập lại. |
| Hỗ trợ tiếp cận | `button`, `label`, `fieldset`, `role="status"` | Có ngữ nghĩa cho bàn phím và công nghệ hỗ trợ. |

### 9.2. Giới hạn cần xử lý trong hệ thống thật

Trong ứng dụng sản xuất, còn nhiều tình huống cần thiết kế:

1. **Xác nhận lưu từ API:** chỉ báo thành công khi server trả trạng thái đáng tin cậy và dữ liệu được xử lý theo giao thức.
2. **Dữ liệu bị sửa trong khi gửi:** ví dụ khóa nhóm input lúc gửi; với form phức tạp có thể cần chiến lược theo dõi dữ liệu đã lưu so với dữ liệu vừa sửa.
3. **Thông báo không tự biến mất quá nhanh:** người dùng cần đủ thời gian đọc, đặc biệt khi dùng thiết bị hỗ trợ.
4. **Focus sau khi gửi:** vô hiệu hóa cả `fieldset` khiến các điều khiển tạm không nhận tương tác; cần kiểm tra vị trí focus, đặc biệt với người chỉ dùng bàn phím. Một thiết kế khác có thể giữ input hoạt động và theo dõi phiên bản dữ liệu.
5. **Xử lý timeout và trạng thái không chắc chắn:** nếu API xử lý có tác dụng phụ, không tự động khẳng định thao tác thất bại chỉ vì client không nhận được response.
6. **Kiểm thử trình duyệt, thiết bị và ngôn ngữ:** xem điều khiển có vừa màn hình nhỏ, có thể đọc, điều khiển được và phản hồi đúng hay không.

## 10. Tính nhất quán của trạng thái khi ứng dụng bất đồng bộ

Trong chương trình chạy trên mạng, một hành động không phải lúc nào cũng hoàn tất ngay. Phản hồi giao diện cần được thiết kế cùng với logic trạng thái, dữ liệu và khả năng phục hồi.

### 10.1. Một bảng chuyển trạng thái tối thiểu

| Trạng thái ứng dụng | Nút gửi | Thông báo | Chuyển tiếp được phép |
| --- | --- | --- | --- |
| `idle` | Có thể nhấn | Hướng dẫn nhập dữ liệu | `loading` |
| `loading` | Tạm ngăn gửi trùng | `Đang xử lý…` | `success`, `error` hoặc trạng thái chưa xác định |
| `success` | Điều hướng/xem kết quả theo nhu cầu | `Đã hoàn tất…` kèm kết quả xác nhận | Có thể tiếp tục tác vụ mới |
| `error` | Có thể thử lại khi an toàn | Thông báo lỗi và cách phục hồi | `loading` khi thử lại |

Thiết kế này giúp tránh những tình huống bất nhất như **nút vẫn báo `Đang lưu…` trong khi thông báo dưới nút nói `Đã lưu`**. Khi giao diện có nhiều vùng dùng chung trạng thái, nên quản lý chúng từ cùng nguồn dữ liệu thay vì mỗi thành phần tự suy đoán.

### 10.2. Phản hồi lạc quan (optimistic UI)

Đôi khi giao diện cập nhật ngay trước khi server xác nhận, ví dụ đánh dấu một bài viết là “đã thích” để thao tác thấy nhanh. Đây là **optimistic UI**, hữu ích khi xác suất thành công cao, hành động có thể đảo ngược và hậu quả thấp.

Nhưng nếu server từ chối, giao diện phải **khôi phục trạng thái và giải thích**, hoặc chuyển sang trạng thái chờ phù hợp. Với chuyển tiền, xác nhận thanh toán hay xóa dữ liệu quan trọng, giả định thành công quá sớm có thể gây hiểu nhầm nghiêm trọng.

### 10.3. Nhiều yêu cầu trả về không đúng thứ tự

Ví dụ người dùng nhập từ khóa `ca`, rồi rất nhanh nhập `cam`. Request tìm kiếm cho `ca` có thể hoàn tất *sau* request cho `cam`. Nếu giao diện luôn hiển thị response đến cuối cùng, kết quả cũ sẽ ghi đè kết quả mới.

Một thiết kế đúng cần xác định kết quả nào **còn phù hợp với trạng thái hiện tại**. Có thể dùng định danh request, số phiên bản hoặc hủy request không còn cần thiết nếu API hỗ trợ. Về mặt HCI, người dùng cần thấy kết quả khớp với truy vấn đang hiển thị, nếu không phản hồi trở nên thiếu nhất quán dù mỗi API đều trả dữ liệu hợp lệ.

## 11. Đánh giá ba nguyên tắc bằng nghiên cứu người dùng

Không thể xác nhận một nút “dễ nhận ra” chỉ bằng cảm giác của người thiết kế. Nên dùng **nhiệm vụ cụ thể** với người tham gia phù hợp, quan sát hành động thực tế và ghi số liệu có thể kiểm tra.

### 11.1. Ví dụ kế hoạch kiểm thử khả dụng

Cho người tham gia thực hiện ba nhiệm vụ trên bản mẫu hoặc môi trường thử:

1. Tìm cách thay đổi địa chỉ giao hàng của một đơn chưa xử lý.
2. Lưu cài đặt thông báo và xác định liệu thao tác đã thành công.
3. Sửa một trường thiếu dữ liệu khi đặt hàng và tiếp tục mà không nhập lại toàn bộ.

Đừng chỉ hỏi `Bạn có thích giao diện không?`. Hãy quan sát **người dùng tìm hành động đầu tiên ở đâu**, **có nhấn lặp không**, **có hiểu thông báo kết quả không**, **có dự đoán đúng tác động khi chuyển trang không**.

### 11.2. Chỉ số quan sát

| Chỉ số | Cách thu thập | Liên quan |
| --- | --- | --- |
| **Tỷ lệ hoàn thành nhiệm vụ** | Số người hoàn tất mục tiêu theo tiêu chí đã chốt / số người thử | Hiệu quả tổng thể của tương tác |
| **Thời gian tìm thao tác chính** | Từ khi thấy màn hình đến khi phát hiện đúng thao tác | Khả năng khám phá |
| **Số thao tác sai/nhấn lặp** | Ghi lại nhấn sai, quay lại, gửi request trùng | Dấu hiệu phản hồi và gợi thao tác |
| **Khả năng xác định trạng thái** | Hỏi sau thao tác: `Đã lưu hay chưa? Vì sao bạn nghĩ vậy?` | Phản hồi và khoảng cách đánh giá |
| **Tính dự đoán qua màn hình** | Sau khi học trang A, người dùng có tìm đúng cách làm ở trang B không? | Tính nhất quán |
| **Mức cần trợ giúp** | Ghi các lần phải có người hướng dẫn | Tính tự khám phá của quy trình |
| **Mức độ tự tin và dễ dùng tự báo cáo** | Câu hỏi sau nhiệm vụ, gắn với quan sát thực | Bổ sung góc nhìn chủ quan |

Các chỉ số cần có **định nghĩa nhất quán**. Ví dụ, `hoàn thành nhiệm vụ` không đồng nghĩa nhấn được nút; cần xác nhận trạng thái cuối đúng. Với nhiệm vụ lưu cài đặt, một lần gửi thất bại nhưng người dùng phát hiện lỗi và khôi phục thành công có thể được ghi theo chính sách đánh giá đã định.

### 11.3. Ví dụ so sánh trước và sau thiết kế

Giả sử có hai nguyên mẫu giao diện, mỗi nguyên mẫu được thử với nhóm người dùng phù hợp theo cùng nhiệm vụ. Dữ liệu **giả định**:

| Tiêu chí | Giao diện A | Giao diện B |
| --- | ---: | ---: |
| Số người thực hiện thử | 10 | 10 |
| Tìm được nút lưu mà không cần hướng dẫn | 6 | 9 |
| Biết chính xác trạng thái sau khi nhấn | 5 | 9 |
| Nhấn gửi nhiều lần vì không thấy phản hồi | 4 | 1 |

Những con số này gợi ý B có thể dễ dùng hơn trong thử nghiệm, nhưng **mẫu nhỏ không tự chứng minh** cải thiện trên mọi người dùng. Cần xem cách tuyển người, độ khó của nhiệm vụ, thứ tự thử, bối cảnh sử dụng và các vấn đề định tính họ gặp phải. Khi kết quả còn nghi ngờ, thử thêm trên nhóm đại diện hoặc đối chiếu số liệu sử dụng thực.

### 11.4. Kiểm thử khả năng tiếp cận

Bên cạnh quan sát bằng chuột, cần thử:

- Chỉ sử dụng bàn phím: Tab, Shift+Tab, Enter, Space và cách quay lại.
- Độ tương phản, phóng to và bố cục màn hình nhỏ.
- Tên có thể truy cập của nút/ô nhập và mối liên hệ lỗi–trường.
- Trình đọc màn hình có nhận đúng thông báo trạng thái không.
- Lựa chọn khác với thao tác phụ thuộc hover, màu sắc, vuốt hoặc kéo thả.

Kiểm tra tự động giúp phát hiện một số vi phạm kỹ thuật, nhưng vẫn cần đánh giá hành vi thực tế và sự hiểu của người dùng.

## 12. Những lỗi thiết kế thường gặp

| Vấn đề | Hậu quả | Hướng cải thiện |
| --- | --- | --- |
| Nút gửi không phản hồi trong khi request chậm | Người dùng bấm lặp, không biết hệ thống đã nhận | Hiển thị trạng thái chờ và giới hạn gửi lặp phù hợp. |
| Toast `Thành công!` nhưng dữ liệu chưa được xác nhận | Gây hiểu nhầm, mất niềm tin | Gắn phản hồi với trạng thái thực và kết quả cụ thể. |
| Biểu tượng không nhãn cho tác vụ ít gặp | Không biết tác dụng của nút | Dùng nhãn hoặc giải thích ngữ cảnh phù hợp. |
| Các trang dùng nhiều từ cho cùng thao tác | Người dùng phải học lại | Thống nhất thuật ngữ qua design system và nội dung. |
| Chỉ báo lỗi bằng viền đỏ | Người dùng có thể không nhận ra hoặc không hiểu | Kèm thông báo cụ thể và liên kết với trường. |
| Chỉ có spinner vô thời hạn | Không biết có nên chờ hoặc thử lại | Thêm tình trạng, timeout/phương án phục hồi và thông tin tiến độ khi có. |
| Hành động nguy hiểm đặt sát hành động chính mà không phân biệt | Tăng nguy cơ bấm nhầm | Tách rõ hậu quả, nhãn, vị trí và xác nhận khi cần. |
| Nút bị disabled mà không giải thích | Người dùng không biết điều kiện tiếp theo | Nêu yêu cầu rõ và cung cấp cách sửa. |
| Cùng một trạng thái nhưng nhiều thành phần hiển thị khác nhau | Người dùng nhìn thấy tín hiệu mâu thuẫn | Dùng trạng thái nguồn thống nhất và quy tắc chuyển trạng thái rõ. |
| Chỉ thiết kế cho chuột và desktop | Người dùng cảm ứng/bàn phím khó tìm thao tác | Kiểm tra nhiều phương thức nhập và kích thước màn hình. |

Một giao diện **đẹp mắt** không đồng nghĩa dễ dùng; việc cần đánh giá là người dùng có hoàn thành công việc với mức công sức, hiểu nhầm và lỗi chấp nhận được hay không.

## 13. Quy trình thiết kế và cải thiện theo vòng lặp

Một quy trình thực hành để cải thiện một màn hình hiện có:

1. **Xác định nhiệm vụ và người dùng:** ai đang làm gì, trong điều kiện nào, mục tiêu thành công là gì?
2. **Liệt kê hành động và trạng thái:** người dùng có thể bắt đầu thao tác nào, mỗi thao tác dẫn tới kết quả thành công, lỗi hoặc chờ nào?
3. **Phác thảo dấu hiệu thao tác:** tên nút, vị trí, nhãn, chỉ dẫn và dữ liệu cần có trước khi thực hiện.
4. **Định nghĩa phản hồi:** điều gì hiển thị ngay khi nhận thao tác, trong khi chờ và sau khi có kết quả?
5. **Kiểm tra nhất quán:** so sánh thuật ngữ, điều hướng, phím tắt, cấu trúc form và cách hiển thị trạng thái với phần còn lại của sản phẩm.
6. **Xem xét lỗi và khả năng phục hồi:** nhập sai, mất mạng, request trùng, trạng thái chưa xác định, dữ liệu có thể bị mất.
7. **Kiểm thử với người dùng:** quan sát nhiệm vụ, hiểu thông báo, lỗi thao tác và sự khác biệt theo thiết bị/khả năng tiếp cận.
8. **Sửa và đo lại:** điều chỉnh dựa trên bằng chứng, kiểm tra rằng các thay đổi không làm tác vụ khác khó hơn.

Đối với nhóm phát triển, việc này cần phối hợp giữa thiết kế, lập trình frontend, backend, kiểm thử và người phụ trách nội dung. Giao diện cần biết **sự thật về trạng thái** từ các thành phần phía sau, còn API nên mô tả đủ rõ các kết quả để giao diện phản hồi chính xác.

## 14. Bài tập vận dụng

### Bài 1 — Chọn phản hồi đúng

Ứng dụng tải tệp có hai giai đoạn: tải lên 100 MB qua mạng và xử lý tệp ở server. Sau khi đã tải lên hết 100 MB, server cần thêm một khoảng thời gian chưa xác định để kiểm tra dữ liệu. Có nên tiếp tục hiển thị thanh tiến trình `99%` cho đến khi hoàn tất không? Hãy đề xuất phản hồi đúng hơn.

**Gợi ý:** Tách `Tải lên: 100%` và `Đang kiểm tra tệp…`; chỉ dùng tiến độ phần trăm khi có dữ liệu đáng tin và gắn với giai đoạn cụ thể.

### Bài 2 — Tìm dấu hiệu khám phá kém

Màn hình cài đặt chỉ hiển thị biểu tượng bánh răng ở một góc. Người dùng phải rê chuột mới thấy nút `Xuất dữ liệu`. Hãy chỉ ra ít nhất hai rủi ro và đề xuất cải thiện.

**Gợi ý:** Hành động khó tìm, không phù hợp với cảm ứng và bàn phím. Có thể thêm mục `Xuất dữ liệu` trong menu có tên rõ, hiển thị khi focus, và cung cấp khả năng kích hoạt bằng bàn phím.

### Bài 3 — Kiểm tra tính nhất quán

Ở trang hồ sơ, `Lưu` ghi dữ liệu và hiển thị `Đã lưu`. Ở trang địa chỉ, `Xác nhận` cũng ghi dữ liệu nhưng đóng trang ngay mà không báo kết quả. Nếu hai thao tác có cùng mục tiêu, bạn sẽ thống nhất những điểm nào?

**Gợi ý:** Tên gọi phản ánh chức năng, trạng thái chờ, cách thông báo thành công/lỗi, cách giữ dữ liệu và hành vi sau khi lưu.

### Bài 4 — Xử lý lỗi gửi lặp

Người dùng nhấn `Đặt hàng`, client bị mất kết nối, nhưng server có thể đã tạo đơn. Nếu người dùng nhấn lại thì rủi ro gì? Đề xuất cả giải pháp giao diện lẫn giải pháp phía server.

**Gợi ý:** Có thể tạo hai đơn. Giao diện thông báo trạng thái chưa xác nhận và cho kiểm tra kết quả; backend cần cơ chế ngăn tác dụng phụ trùng, chẳng hạn idempotency key nếu phù hợp.

### Bài 5 — Phát hiện thông báo không hữu ích

Viết lại hai thông báo dưới đây để người dùng biết cách sửa:

```text
Error 422
Operation failed
```

**Gợi ý:** Cần thêm bối cảnh. Ví dụ nếu số điện thoại sai, dùng `Số điện thoại cần có 10 chữ số`. Nếu request lưu thất bại do mạng, dùng `Không thể lưu lúc này. Nội dung bạn nhập vẫn còn; hãy thử lại` khi ứng dụng thật sự giữ dữ liệu.

### Bài 6 — Thiết kế kiểm thử người dùng

Bạn muốn biết sau khi đổi tên nút từ `Tiếp theo` thành `Xác nhận đơn hàng`, người dùng có hiểu rõ hậu quả hơn không. Hãy đề xuất một nhiệm vụ thử, hai chỉ số và một câu hỏi đánh giá sau thao tác.

**Gợi ý:** Cho người dùng xem màn hình trước khi xác nhận và yêu cầu mô tả điều gì sẽ xảy ra nếu nhấn; đo số người dự đoán đúng và số người hoàn tất mà không cần trợ giúp; hỏi `Sau khi nhấn nút, bạn dự đoán đơn đã được tạo hay chỉ chuyển sang bước khác?`.

### Bài 7 — Đánh giá khả năng tiếp cận

Một ô nhập thiếu nhãn, viền đổi đỏ khi sai, nút gửi không hiện trạng thái focus và thông báo `Đã lưu` xuất hiện bằng JavaScript nhưng không được đọc ra. Hãy đề xuất cách sửa từng lỗi.

**Gợi ý:** Gắn `label` với input, cung cấp thông báo lỗi có văn bản, giữ chỉ báo focus rõ và dùng một vùng trạng thái thích hợp cho cập nhật động; kiểm tra lại bằng bàn phím và trình đọc màn hình.

## 15. Tổng kết

**Khả năng khám phá** cho người dùng biết *có thể làm gì*; **phản hồi** cho biết *điều gì đang và đã xảy ra*; **tính nhất quán** giúp họ *dự đoán cách hệ thống sẽ hoạt động* dựa trên kinh nghiệm trước đó. Ba nguyên tắc này bổ sung cho nhau trong cùng một chuỗi tương tác: tìm đúng thao tác, thực hiện, nhận tín hiệu, hiểu kết quả và tiếp tục hoặc phục hồi.

Khi xây dựng phần mềm, hãy coi thông tin trên giao diện là một phần của tính đúng: nhãn phải diễn đạt đúng hành động, phản hồi phải phản ánh trạng thái thật, các màn hình cần dùng quy ước có thể học được và người dùng phải có đường xử lý khi lỗi xảy ra. Kết hợp mô hình trạng thái rõ ràng, thành phần HTML có ngữ nghĩa, thử nghiệm với người dùng và quan sát lỗi thực tế sẽ giúp biến một chức năng kỹ thuật thành trải nghiệm có thể hiểu, có thể kiểm soát và đáng tin cậy.
