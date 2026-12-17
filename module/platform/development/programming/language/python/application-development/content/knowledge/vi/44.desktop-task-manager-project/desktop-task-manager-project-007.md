# Kiểm chứng khả năng tiếp cận qua bàn phím, thứ tự lấy nét, nhãn và tỷ lệ màn hình

> **Trọng tâm bài học:** Đặc tả một đường thao tác trọn vẹn bằng bàn phím, trong đó focus, lựa chọn công việc, nhãn và bố cục ở tỷ lệ lớn đều có kỳ vọng rõ ràng. **Nguyên tắc cốt lõi:** Phân biệt yêu cầu thiết kế với quan sát thực tế; mã nguyên mẫu và giao thức chưa thực hiện không chứng minh người dùng đã thao tác được hay ứng dụng đã tuân thủ tiêu chuẩn.

## Mục tiêu học tập

- Chuyển một luồng tạo, sửa, lọc công việc thành hợp đồng thao tác không phụ thuộc chuột.
- Tách lấy nét, lựa chọn và dấu hiệu trực quan để tránh đánh giá nhầm.
- Đặc tả tên, vai trò, giá trị và hướng dẫn của từng điều khiển.
- Giải thích vì sao tăng tỷ lệ màn hình khác với chỉ tăng cỡ chữ.
- Viết ca kiểm chứng có điểm bắt đầu, kỳ vọng và trạng thái chưa thực hiện trung thực.

## Mục đích và phạm vi

Một ứng dụng quản lý công việc có thể lưu dữ liệu chính xác nhưng vẫn khiến người dùng không thể sửa tiêu đề nếu họ không dùng chuột, không nhận ra nút đang được lấy nét, hoặc không đọc được nhãn ở tỷ lệ màn hình lớn. Chất lượng của ứng dụng Python vì vậy không dừng ở xử lý dữ liệu, API hay đóng gói: đường đi từ ý định của người dùng đến thao tác trên giao diện cũng cần được mô tả rõ ràng.

Bài học thuộc dự án quản lý công việc desktop trong module `PYTHON_APPLICATION_DEVELOPMENT`. Mục tiêu là thiết kế cách kiểm chứng bốn khía cạnh: thao tác bằng bàn phím, thứ tự lấy nét, ý nghĩa của nhãn và khả năng thích ứng với tỷ lệ hiển thị. Các nguyên tắc được diễn giải độc lập với bộ công cụ; phần mã minh họa chọn **PySide6/Qt Widgets**, đối chiếu tài liệu Qt for Python nhánh 6.8. Không mặc định dự án khác cũng dùng bộ công cụ này.

**Giới hạn quan trọng:** toàn bộ giao diện, dữ liệu và tình huống dưới đây là nguyên mẫu tĩnh của ứng dụng hư cấu do nhóm học tập sở hữu. Mã chỉ để đọc, không được thực thi trong bài. Các bảng thao tác là giao thức dự kiến, chưa được tiến hành. Không có điều khiển một ứng dụng thật, tự động hóa giao diện, chạy công cụ kiểm thử, đọc dữ liệu người dùng hay kết quả kiểm chứng thực tế. Nội dung này **không chứng nhận tuân thủ** một tiêu chuẩn khả năng tiếp cận và không khẳng định nguyên mẫu đã tiếp cận được.

## 1. Bốn góc nhìn không thay thế cho nhau

### 1.1. Bàn phím: làm được việc, không chỉ đến được nút

Một thiết kế có đủ điểm dừng Tab vẫn có thể thiếu đường hoàn tất công việc. Ví dụ, nút “Chỉnh sửa” nhận nét được nhưng bảng chỉnh sửa chỉ đóng bằng biểu tượng nhấp chuột. Cần mô tả trọn chuỗi: đến điều khiển, kích hoạt, nhập dữ liệu, xử lý lỗi và trở về nơi có ý nghĩa.

Với nguyên mẫu này, “sử dụng được bằng bàn phím” là mục tiêu thiết kế cho các tác vụ: tìm công việc, đổi bộ lọc, mở biểu mẫu, sửa nội dung, hủy, đánh dấu hoàn tất và yêu cầu xóa. Không đồng nhất mục tiêu này với “mọi phím đều phải làm gì đó”. Các phím nhập văn bản phải tiếp tục phục vụ trường đang nhập, không bị phím tắt toàn cục chiếm mất.

### 1.2. Focus, selection và con trỏ nhập liệu

| Khái niệm | Ý nghĩa trong nguyên mẫu | Điều không được suy ra |
|---|---|---|
| Lấy nét, hay focus | Điều khiển sẽ nhận thao tác bàn phím tiếp theo | Dòng tô màu trong danh sách chưa chắc là nơi đang nhận phím |
| Lựa chọn, hay selection | Công việc đang là đối tượng của lệnh sửa/hoàn tất/xóa | Có lựa chọn không có nghĩa nút Chỉnh sửa đang nhận nét |
| Con trỏ nhập liệu | Vị trí chèn ký tự trong trường văn bản | Con trỏ chuột nằm trên ô không chứng minh ô có focus |
| Dấu hiệu focus | Khung, gạch hoặc biểu hiện nhìn thấy của điều khiển đang nhận nét | Màu hover không thể thay cho dấu hiệu focus |

Trong bản thiết kế, T-01 có thể vẫn được chọn khi người dùng chuyển focus sang “Chỉnh sửa”. Cần thể hiện hai trạng thái này khác nhau. Không tự loại bỏ viền focus chỉ vì giao diện trông gọn hơn.

Qt mô tả Tab/Shift+Tab là hai chiều đi trong vòng lấy nét của cửa sổ; `setTabOrder()` cho phép đặt lại thứ tự. Đây là cơ chế của toolkit, còn thứ tự hợp lý cho công việc vẫn là quyết định thiết kế của ứng dụng. [Qt: Keyboard Focus in Widgets](https://doc.qt.io/qtforpython-6.8/overviews/qtwidgets-focus.html).

### 1.3. Nhãn nhìn thấy và thông tin cho công nghệ hỗ trợ

Nhãn nhìn thấy trả lời “ô này để làm gì?” cho người đọc giao diện. Tên tiếp cận cung cấp danh tính ngắn gọn của điều khiển cho công nghệ hỗ trợ. Mô tả bổ sung giải thích giới hạn hoặc cách dùng; nó không nên trở thành một bản sao dài của tên. Giá trị và trạng thái phải phản ánh nội dung hiện tại, chẳng hạn mức ưu tiên “Cao”, không chỉ lặp lại chữ “Mức ưu tiên”.

Qt cung cấp `accessibleName` và `accessibleDescription`; nút có chữ thường đã có tên từ nội dung nút, còn nút chỉ có biểu tượng cần được đặt tên phù hợp. Không dùng `objectName` làm nhãn cho người dùng. [Qt for Python: QWidget, accessibleName và accessibleDescription](https://doc.qt.io/qtforpython-6.8/PySide6/QtWidgets/QWidget.html#PySide6.QtWidgets.QWidget.accessibleName).

### 1.4. Tỷ lệ màn hình và cỡ chữ là hai biến riêng

Tăng tỷ lệ hiển thị có thể làm vùng làm việc hữu dụng nhỏ đi trong hệ tọa độ giao diện. Tăng riêng cỡ chữ có thể làm dòng chữ cao hơn mà nút hoặc hàng không tăng tương ứng. Một thiết kế chỉ xem ở cửa sổ rộng, font mặc định sẽ bỏ qua cả hai dạng rủi ro.

Qt dùng tọa độ độc lập thiết bị cho hình học giao diện cấp cao, rồi ánh xạ sang pixel vật lý qua device pixel ratio. Vì vậy không tự nhân mọi chiều rộng widget thêm một lần với hệ số DPI. [Qt: High DPI, mô hình tọa độ](https://doc.qt.io/qtforpython-6.8/overviews/qtdoc-highdpi.html#conceptual-model).

## 2. Đặc tả nguyên mẫu hư cấu “Bàn việc Nhỏ”

### 2.1. Dữ liệu và trạng thái ban đầu

Các dữ liệu sau chỉ dùng để suy luận thiết kế, không đại diện cho công việc hay người dùng thật:

| ID ổn định | Tiêu đề | Trạng thái | Mức ưu tiên |
|---|---|---|---|
| T-01 | Soạn hướng dẫn sử dụng | Chưa xong | Bình thường |
| T-02 | Rà soát bản nháp kế hoạch giới thiệu sản phẩm học tập | Chưa xong | Cao |
| T-03 | Sắp xếp ghi chú | Hoàn tất | Bình thường |

Quy ước xuất phát: bộ lọc “Tất cả”, ô tìm kiếm rỗng, T-01 được chọn; focus dự kiến ở “Tìm kiếm”. Sắp xếp theo ID tăng dần để các tình huống có cùng điểm bắt đầu. ID chỉ dùng để giữ đúng đối tượng khi bộ lọc thay đổi, không thay cho tiêu đề dễ hiểu trên giao diện.

Phác thảo sau mô tả bố cục, **không phải ảnh chụp hay kết quả hiển thị đã quan sát**:

```text
Bàn việc Nhỏ
Tìm kiếm [________________]  Trạng thái [Tất cả v]  [Mới]
Danh sách công việc
> T-01  Soạn hướng dẫn sử dụng                Chưa xong
  T-02  Rà soát bản nháp kế hoạch...           Chưa xong
  T-03  Sắp xếp ghi chú                       Hoàn tất
[Chỉnh sửa]  [Hoàn tất]  [Xóa]
Thông tin: 3 công việc; đang chọn Soạn hướng dẫn sử dụng
```

Phần tiêu đề dài của T-02 có thể được rút gọn trong hàng tóm tắt, nhưng thiết kế phải có đường đọc đầy đủ bằng bàn phím, ví dụ vùng chi tiết của mục hiện tại. Tooltip chỉ xuất hiện khi rê chuột không giải quyết yêu cầu này. Nếu thêm vùng chi tiết hoặc lệnh mới, phải cập nhật lại đặc tả lấy nét và các ca dự kiến, không giữ nguyên danh sách điểm dừng cũ một cách máy móc.

### 2.2. Hợp đồng thao tác bàn phím

Các phím dưới đây là **đề xuất cho nguyên mẫu**. Đây không phải tuyên bố rằng mã minh họa đã triển khai mọi hành vi, cũng không phải cam kết một tổ hợp phím có cùng tác dụng trên mọi hệ điều hành.

| Vùng | Hành vi dự kiến | Ràng buộc thiết kế |
|---|---|---|
| Cửa sổ chính | Tab đi qua Tìm kiếm → Trạng thái → Mới → Danh sách → Chỉnh sửa → Hoàn tất → Xóa → Tìm kiếm | Thứ tự áp dụng cho trạng thái ban đầu có T-01 được chọn |
| Chiều ngược | Shift+Tab đi theo chuỗi đảo | Không bỏ sót điều khiển chỉ có thể đến bằng chiều thuận |
| Ô Tìm kiếm | Nhập chữ để lọc; phím sửa văn bản giữ nghĩa thông thường | Lọc không giật focus sang danh sách sau mỗi ký tự |
| Bộ lọc Trạng thái | Chọn bằng thao tác bàn phím của combobox nền tảng | Mô tả riêng thao tác mở/đóng theo hệ điều hành mục tiêu |
| Danh sách | Mũi tên lên/xuống đổi mục hiện tại; lệnh Chỉnh sửa mở mục đã chọn | Tab rời cả danh sách, không bắt đi qua từng dòng |
| Nút lệnh | Space kích hoạt nút đang nhận nét | Không yêu cầu nhấp đúp hoặc kéo thả để hoàn thành luồng |
| Biểu mẫu | Tab: Tiêu đề → Mức ưu tiên → Ghi chú → Lưu → Hủy → Tiêu đề | Enter trong Ghi chú tạo dòng mới, không lưu ngoài ý muốn |
| Hộp xác nhận xóa | Nút Hủy nhận nét đầu tiên; có đường xác nhận và đường hủy | Không thực hiện xóa chỉ vì người dùng mở hộp thoại |

Không đặt phím Delete ở mức toàn ứng dụng để xóa công việc: khi focus trong Tiêu đề, người dùng cần Delete để sửa chữ. Nếu sau này có lệnh xóa bằng phím, phải giới hạn ngữ cảnh, nêu rõ và có xác nhận phù hợp.

Phím gợi nhớ trên nhãn là đường đi nhanh, không thay cho Tab. Trong Qt, `&` trong nhãn kết hợp `setBuddy()` có thể chuyển focus đến trường tương ứng. Dấu `&` trong mã là ký hiệu gợi nhớ, không phải một phần tên người dùng cần nghe. [Qt for Python: QLabel, setBuddy](https://doc.qt.io/qtforpython-6.8/PySide6/QtWidgets/QLabel.html#PySide6.QtWidgets.QLabel.setBuddy).

Với bản Windows/Linux dự kiến, biểu mẫu dành Alt+T cho Tiêu đề, Alt+M cho Mức ưu tiên, Alt+G cho Ghi chú, Alt+L cho Lưu và Alt+H cho Hủy. Đây là phân bổ riêng của biểu mẫu, cần đối chiếu xung đột khi có menu và bản dịch. Không lấy tổ hợp Alt này làm điều kiện chung cho macOS; luôn giữ đường Tab độc lập.

### 2.3. Hợp đồng vòng đời focus

Thứ tự Tab là ảnh chụp của một trạng thái. Ứng dụng còn cần quyết định focus khi trạng thái thay đổi:

| Chuyển trạng thái | Đích focus dự kiến | Quy tắc giữ ngữ cảnh |
|---|---|---|
| Mở biểu mẫu Mới | Tiêu đề rỗng | Chưa thêm bản ghi trước khi lưu hợp lệ |
| Mở Chỉnh sửa T-01 | Tiêu đề của T-01 | Ghi nhớ ID T-01 và điều khiển đã mở biểu mẫu |
| Lưu khi tiêu đề chỉ có khoảng trắng | Tiêu đề; thông báo “Nhập tiêu đề công việc.” hiện gần trường | Giữ nguyên Mức ưu tiên và Ghi chú, không đóng biểu mẫu |
| Hủy biểu mẫu | Điều khiển đã mở biểu mẫu, nếu còn tồn tại và dùng được | Không lưu thay đổi, không tự chuyển sang công việc khác |
| Lưu hợp lệ | Danh sách, giữ công việc vừa sửa nếu vẫn còn trong bộ lọc | Nếu mục bị ẩn bởi bộ lọc, thông báo rõ thay vì giả vờ nó bị mất |
| Lọc không có kết quả | Giữ focus ở điều khiển lọc/tìm kiếm | Hiện “Không có công việc phù hợp”; các lệnh theo lựa chọn bị vô hiệu hóa |
| Xóa mục đang chọn sau xác nhận | Mục kế tiếp; nếu không có thì mục trước; nếu hết danh sách thì Mới | Không giữ tham chiếu focus đến widget/dòng đã bị bỏ |
| Hoàn tất T-01 khi lọc Chưa xong | Mục còn lại theo quy tắc thay thế trên | Thông báo T-01 đã hoàn tất và không còn thuộc bộ lọc |

Trong hộp thoại modal, vòng Tab nằm trong hộp thoại là có chủ đích nếu người dùng có đường đóng bằng bàn phím và trở lại cửa sổ cha. Đó khác với bẫy bàn phím: không tìm được đường rời vùng hoặc thoát quy trình. Đích sau đóng cần được đặc tả riêng; việc modal tự quản lý vòng Tab không chứng minh phục hồi focus đã đúng.

Qt quy định Esc gọi `reject()` của `QDialog`, còn Enter liên quan đến nút mặc định. Trong thiết kế này, việc thoát biểu mẫu phải đi qua cùng chính sách hủy; nếu sau này thêm cảnh báo bản nháp chưa lưu, phải bao quát cả Esc, nút Hủy và thao tác đóng cửa sổ. [Qt for Python: QDialog, default button và Escape](https://doc.qt.io/qtforpython-6.8/PySide6/QtWidgets/QDialog.html#detailed-description).

Sơ đồ sau tổng hợp **chuyển trạng thái dự kiến**, không phải dấu vết chạy mã. Nhánh kiểm tra dữ liệu nằm trong hợp đồng cần hoàn thiện, chưa được triển khai trong nguyên mẫu bên dưới.

```mermaid
flowchart TD
    A["Danh sách: chọn T-01"] --> B["Đến Chỉnh sửa bằng bàn phím"]
    B --> C["Mở biểu mẫu: focus ở Tiêu đề"]
    C --> D["Nhập bản nháp theo chuỗi Tab"]
    D --> E{"Chọn lệnh nào?"}
    E -->|Lưu| F{"Tiêu đề hợp lệ?"}
    F -->|Không| G["Giữ bản nháp; báo lỗi; focus về Tiêu đề"]
    G --> D
    F -->|Có| H["Lưu theo đặc tả; giữ ID công việc"]
    H --> I["Về danh sách; giữ lựa chọn nếu còn trong bộ lọc"]
    E -->|Hủy hoặc Esc| J["Bỏ bản nháp; không lưu"]
    J --> K["Về điều khiển mở biểu mẫu hoặc đích thay thế"]
```

## 3. Đặc tả nhãn theo nhiệm vụ

Không đánh giá nhãn chỉ bằng câu hỏi “có chữ hay không?”. Cần hỏi: người dùng có phân biệt được điều khiển, hiểu thông tin bắt buộc và biết kết quả của thao tác không?

| Điều khiển | Nhãn/tên dự kiến | Giá trị hoặc trạng thái cần phân biệt | Hướng dẫn bổ sung dự kiến |
|---|---|---|---|
| Ô tìm kiếm | Tìm kiếm công việc | Chuỗi hiện tại | “Lọc theo tiêu đề.” |
| Combobox lọc | Trạng thái | Tất cả / Chưa xong / Hoàn tất | Không cần đọc lại toàn bộ danh sách trong tên |
| Danh sách | Danh sách công việc | Mục hiện tại, lựa chọn, nội dung từng mục | Dòng có trạng thái bằng chữ, không chỉ màu |
| Trường tiêu đề | Tiêu đề | Văn bản hiện tại; bắt buộc | “Bắt buộc. Nhập tên ngắn gọn của công việc.” |
| Combobox ưu tiên | Mức ưu tiên | Bình thường / Cao | Không dùng “đỏ” làm giá trị thay cho “Cao” |
| Trường ghi chú | Ghi chú | Nội dung nhiều dòng; không bắt buộc | “Enter xuống dòng; Tab chuyển đến Lưu.” |
| Nút lưu | Lưu | Có thể thao tác hay đang bận | Không gắn tên với chi tiết kỹ thuật như save_btn |
| Nút hủy | Hủy | Có thể thao tác | Ngữ cảnh biểu mẫu cho biết đây là hủy thay đổi |
| Xác nhận xóa | Xóa công việc? | Tên công việc cần xóa | Nêu chính xác đối tượng; Hủy là lựa chọn ban đầu |

Placeholder có thể đưa ví dụ nhưng không thay nhãn cố định: sau khi nhập “Soạn hướng dẫn sử dụng”, mục đích của ô vẫn phải rõ. Thông báo lỗi phải có chữ, không chỉ đổi viền sang đỏ. Lỗi cũng cần liên hệ rõ với trường Tiêu đề; đặt một dòng “Có lỗi” ở cuối cửa sổ là quá mơ hồ.

Nội dung nhìn thấy và tên tiếp cận cần nhất quán. Nút hiển thị “Lưu” nhưng tên tiếp cận là “Thực thi” gây khó cho người vừa nghe vừa đối chiếu với người hỗ trợ. Ngược lại, nhét tên, vai trò, giá trị, toàn bộ hướng dẫn và lỗi vào một chuỗi tên dài cũng làm thông tin khó dùng. Bản thiết kế chia các phần này để có thể xác minh từng phần sau này.

Qt có hạ tầng chuyển thông tin về widget đến công nghệ hỗ trợ; widget tự vẽ có thể cần giao diện tiếp cận riêng. Vì vậy ưu tiên điều khiển chuẩn là điểm khởi đầu hợp lý, nhưng việc đặt tên trong mã không chứng minh thông tin được truyền đúng đến mọi tổ hợp hệ điều hành và trình đọc màn hình. [Qt: Accessibility for QWidget Applications](https://doc.qt.io/qt-6.8/accessible-qwidget.html).

## 4. Nguyên mẫu mã chỉ để đọc

Đoạn mã sau mô tả cấu trúc của **biểu mẫu**, không triển khai toàn bộ cửa sổ chính. Không có `QApplication`, vòng lặp sự kiện, lời gọi hiển thị, kết nối lưu/xóa hay truy cập tệp, cơ sở dữ liệu, API. Nó chưa được chạy; không suy ra kết quả tương tác từ việc nhìn thấy lời gọi API.

```python
# Nguyên mẫu tĩnh, chưa thực thi; API tham chiếu: PySide6 nhánh 6.8.
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QPlainTextEdit, QPushButton, QScrollArea,
    QVBoxLayout, QWidget,
)


class TaskFormPrototype(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Chỉnh sửa công việc")

        self.title = QLineEdit()
        self.priority = QComboBox()
        self.priority.addItems(["Bình thường", "Cao"])
        self.notes = QPlainTextEdit()
        self.notes.setTabChangesFocus(True)

        self.title.setAccessibleName("Tiêu đề")
        self.title.setAccessibleDescription("Bắt buộc. Nhập tên công việc.")
        self.priority.setAccessibleName("Mức ưu tiên")
        self.notes.setAccessibleName("Ghi chú")
        self.notes.setAccessibleDescription(
            "Không bắt buộc. Enter xuống dòng; Tab chuyển đến Lưu."
        )

        panel = QWidget()
        form = QFormLayout(panel)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        form.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow
        )
        for text, field in (
            ("&Tiêu đề (bắt buộc)", self.title),
            ("&Mức ưu tiên", self.priority),
            ("&Ghi chú", self.notes),
        ):
            label = QLabel(text)
            label.setBuddy(field)
            label.setWordWrap(True)
            label.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            form.addRow(label, field)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        scroll.setWidget(panel)

        self.save = QPushButton("&Lưu")
        self.cancel = QPushButton("&Hủy")
        for button in (self.save, self.cancel):
            button.setAutoDefault(False)
            button.setDefault(False)

        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(self.save)
        actions.addWidget(self.cancel)
        layout = QVBoxLayout(self)
        layout.addWidget(scroll)
        layout.addLayout(actions)

        chain = [
            self.title, self.priority, self.notes,
            self.save, self.cancel,
        ]
        for widget in chain:
            widget.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        for first, second in zip(chain, chain[1:]):
            QWidget.setTabOrder(first, second)
```

### Cách đọc các lựa chọn trong nguyên mẫu

- Nhãn và trường được tạo thành cặp rõ ràng. `setBuddy()` phục vụ liên kết gợi nhớ; thuộc tính tên được đặt trên trường cần được nhận diện.
- `setTabOrder()` được gọi theo thứ tự từ đầu đến cuối, không xây một loạt cặp ngẫu nhiên rồi hy vọng chuỗi tự sắp xếp hợp lý. Mã chưa thiết lập focus khi biểu mẫu thực sự mở; điều đó vẫn là yêu cầu trong hợp đồng vòng đời.
- `setTabChangesFocus(True)` thể hiện lựa chọn của sản phẩm: Ghi chú không phải trình soạn mã cần nhập ký tự Tab. Không áp dụng lựa chọn này cho mọi trình soạn thảo. Thuộc tính này của `QPlainTextEdit` điều khiển việc Tab đổi focus hay được nhận làm đầu vào. [Qt for Python: QPlainTextEdit, tabChangesFocus](https://doc.qt.io/qtforpython-6.8/PySide6/QtWidgets/QPlainTextEdit.html#PySide6.QtWidgets.QPlainTextEdit.tabChangesFocus).
- Hai nút không làm nút mặc định trong nguyên mẫu để tránh một thiết kế vô tình lưu khi nhấn Enter ở nơi không mong muốn. Điều này không có nghĩa vô hiệu hóa hành vi bàn phím thông thường của nút đang có focus; Space vẫn là đường kích hoạt được đặc tả.
- Không đặt kích thước cửa sổ hoặc chiều cao ô theo một ảnh mẫu. Vùng cuộn chỉ chứa phần biểu mẫu, còn nhóm lệnh nằm ngoài vùng cuộn.

`QFormLayout` hỗ trợ ngắt hàng dài và chính sách giãn trường; đây là cơ chế bố cục dùng trong nguyên mẫu, không phải bảo đảm không tràn ở mọi độ rộng. [Qt for Python: QFormLayout](https://doc.qt.io/qtforpython-6.8/PySide6/QtWidgets/QFormLayout.html). `QScrollArea` có thể điều chỉnh widget con khi bật `widgetResizable`; vị trí focus có thật sự ở trong vùng nhìn thấy vẫn phải có kỳ vọng riêng. [Qt for Python: QScrollArea](https://doc.qt.io/qtforpython-6.8/PySide6/QtWidgets/QScrollArea.html).

### Những phần cố ý chưa triển khai

Nguyên mẫu chưa xử lý dữ liệu T-01, chọn giá trị ban đầu, báo lỗi, gửi thông báo cho công nghệ hỗ trợ, phục hồi focus, lưu thay đổi hay xác nhận xóa. Chúng là các yêu cầu để thiết kế tiếp, không phải chức năng đã có. Đặc biệt, `setAccessibleDescription()` **không phải** cam kết rằng trình đọc màn hình sẽ tự thông báo một lỗi vừa xuất hiện. Cần thiết kế và quan sát kênh thông báo trên nền tảng mục tiêu trong một lượt đánh giá riêng được phép.

Phân tách trách nhiệm khi hoàn thiện ứng dụng:

```text
Sự kiện người dùng
  -> điều phối thao tác và focus của giao diện
  -> quy tắc nghiệp vụ kiểm tra dữ liệu
  -> lớp lưu trữ
  -> kết quả và lỗi có cấu trúc
  -> cập nhật nội dung, trạng thái và thông báo giao diện
```

Không đưa quyết định “focus về đâu sau khi lọc mất mục” vào lớp cơ sở dữ liệu. Cũng không giấu một thao tác lưu thật trong hàm chỉ đặt nhãn. Cách tách này giúp cùng quy tắc tiêu đề bắt buộc có thể được dùng cho giao diện desktop hoặc API mà không kéo theo hành vi widget.

## 5. Thiết kế cho tỷ lệ màn hình và cỡ chữ lớn

### 5.1. Suy luận hình học, không nhầm với kết quả đo

Giả sử một màn hình hư cấu có 1.920 × 1.080 pixel vật lý và ánh xạ đồng đều với hệ số 2. Trong mô hình đơn giản, kích thước tương ứng là:

```text
chiều rộng logic = 1920 / 2 = 960
chiều cao logic  = 1080 / 2 = 540
```

Đây là phép tính minh họa, **không phải vùng làm việc đã đo**. Thanh tác vụ, khung cửa sổ và cấu hình hệ điều hành còn chiếm diện tích. Một biểu mẫu bị khóa chiều cao 700 đơn vị logic sẽ có nguy cơ không vừa vùng nhìn thấy 540 đơn vị, dù màn hình được quảng cáo là Full HD. Không giải quyết bằng cách ép tỷ lệ hệ điều hành về 100%.

Không nhầm tỷ lệ DPI với zoom nội dung do ứng dụng tự tạo. Nếu sản phẩm có tùy chọn cỡ chữ, nó cần một hàng riêng trong ma trận. Việc tăng chữ trong Ghi chú mà không tăng nhãn, combobox và nút không phải là cách đánh giá cỡ chữ toàn giao diện.

### 5.2. Quyết định bố cục của dự án

1. Dùng bố cục co giãn; tránh tọa độ cố định cho vị trí nhãn và trường.
2. Cho phép nhãn nhiều dòng, đặc biệt chuỗi tiếng Việt có dấu và thông báo lỗi dài.
3. Cho phép biểu mẫu cuộn khi không đủ chiều cao, nhưng giữ đường đến Lưu/Hủy bằng bàn phím.
4. Không dùng chiều cao cứng quá thấp cho nút hoặc hàng văn bản. Không thu nhỏ chữ để che lỗi bố cục.
5. Giữ dấu hiệu focus nhìn thấy khi điều khiển được cuộn vào vùng hiển thị; không chỉ cuộn một phần đủ thấy nhãn nhưng che ô đang nhập.
6. Đưa trạng thái thành chữ đi cùng màu. “Cao” và “Hoàn tất” phải còn ý nghĩa khi màu hoặc chủ đề thay đổi.
7. Khi cửa sổ chuyển sang màn hình khác, giữ bản nháp và công việc đang chọn; không tái tạo biểu mẫu làm mất vị trí người dùng.

Qt Widgets đã có hỗ trợ high-DPI ở tầng giao diện cấp cao. Mặc dù vậy, tài nguyên ảnh có độ phân giải thấp và phần tự vẽ vẫn cần chú ý riêng. Không thêm một công thức nhân kích thước tùy tiện vào mọi widget để “sửa DPI”. [Qt: High DPI, hỗ trợ vẽ và tài nguyên](https://doc.qt.io/qtforpython-6.8/overviews/qtdoc-highdpi.html#drawing).

### 5.3. Ma trận dự kiến, chưa thực hiện

| Cấu hình hư cấu | Mục tiêu thiết kế cần đối chiếu | Trạng thái hiện tại |
|---|---|---|
| Một màn hình, tỷ lệ 100%, chữ mặc định | Mốc so sánh cho nhãn và chuỗi focus | Chưa thực hiện |
| Một màn hình, tỷ lệ 150%, chữ mặc định | Làm tròn tỷ lệ không gây che viền hay cắt chữ | Chưa thực hiện |
| Một màn hình, tỷ lệ 200%, vùng làm việc nhỏ | Đường đến lệnh lưu/hủy không mất khỏi quy trình | Chưa thực hiện |
| Tỷ lệ hệ điều hành giữ nguyên, chữ lớn hơn nếu nền tảng hỗ trợ | Chữ không đè lên điều khiển kế cận | Chưa thực hiện |
| Hai màn hình có tỷ lệ khác nhau, nếu thuộc phạm vi phát hành | Chuyển màn hình giữ ngữ cảnh và bố cục đọc được | Chưa thực hiện |
| Chủ đề sáng/tối hoặc tương phản cao nếu nền tảng cung cấp | Dấu hiệu focus không bị hòa vào nền | Chưa thực hiện |

Các mức tỷ lệ trên do bài học chọn để tạo tình huống; không phải ngưỡng đạt tiêu chuẩn. Không cần làm tích Descartes của mọi hệ điều hành, tỷ lệ, chủ đề và công nghệ hỗ trợ một cách mù quáng. Khi xây kế hoạch thật, chọn cấu hình cơ sở, các cấu hình rủi ro cao và phạm vi phát hành; ghi rõ phần chưa bao phủ.

## 6. Giao thức kiểm chứng dự kiến

Phần này chỉ mô tả cách một lượt đánh giá được phép trong tương lai có thể được tổ chức. **Không có bước nào đã được tiến hành trong bài học.** Không dùng tên ca hoặc nội dung kỳ vọng làm bằng chứng đã đạt.

### 6.1. Ghi điều kiện trước khi có quan sát

Một hồ sơ dự kiến cần chừa các trường: bản ứng dụng, Python/PySide6, hệ điều hành và bản dựng, kiểu bàn phím/bộ gõ, thiết lập điều hướng bàn phím của hệ điều hành, chủ đề, tỷ lệ hiển thị, cỡ chữ, vùng làm việc logic và công nghệ hỗ trợ nếu có. Ở đây các trường môi trường đều là **chưa ghi nhận**, không tự điền phiên bản tưởng tượng.

Dữ liệu khởi đầu là bảng T-01 đến T-03. Mỗi ca độc lập cần nêu có khôi phục về trạng thái đó hay không. Chẳng hạn ca xóa T-01 không được âm thầm trở thành tiền điều kiện của ca sửa T-01 kế tiếp.

Trong lượt quan sát bàn phím dự kiến, đường tương tác trong ứng dụng phải chỉ dùng bàn phím; thiết lập môi trường được ghi riêng. Nếu phải dùng chuột để thoát một vùng, ghi đó là trở ngại, không xóa chi tiết khỏi báo cáo để giữ kết luận đẹp.

### 6.2. Các ca chính

| Mã | Điểm bắt đầu và bước dự kiến | Kỳ vọng cần đối chiếu | Trạng thái |
|---|---|---|---|
| K-01 | Trạng thái ban đầu; từ Tìm kiếm đi một vòng Tab rồi một vòng Shift+Tab | Chuỗi thuận/ngược khớp hợp đồng; mỗi điểm có dấu hiệu focus; không thao tác dữ liệu ngoài ý muốn | Chưa thực hiện |
| K-02 | Trạng thái ban đầu; đến Danh sách, đổi T-01 sang T-02 bằng mũi tên, đến Chỉnh sửa và kích hoạt | Mở đúng T-02; focus dự kiến ở Tiêu đề; không nhầm mục tô màu với nút đang nhận nét | Chưa thực hiện |
| K-03 | Biểu mẫu T-01; đến Ghi chú, nhập hai dòng rồi Tab | Enter tạo dòng mới; Tab chuyển đến Lưu; nội dung đã nhập không mất | Chưa thực hiện |
| K-04 | Biểu mẫu T-01; thay Tiêu đề bằng khoảng trắng, kích hoạt Lưu | Không lưu/đóng; xuất hiện lỗi rõ ràng; focus về Tiêu đề; nội dung khác được giữ | Chưa thực hiện |
| K-05 | Mở biểu mẫu từ Chỉnh sửa; có bản nháp giả định; kích hoạt Hủy hoặc Esc trong hai nhánh độc lập | Cùng chính sách hủy; không lưu; trở lại điều khiển mở biểu mẫu nếu còn dùng được | Chưa thực hiện |
| K-06 | Trạng thái ban đầu; ở Tìm kiếm nhập chuỗi “không-có-mục” | Không có kết quả được giải thích bằng chữ; focus ở ô tìm; lệnh theo lựa chọn không kích hoạt được | Chưa thực hiện |
| K-07 | Khôi phục ban đầu; chọn T-01, mở xác nhận Xóa rồi chọn Hủy | Hộp thoại nêu đúng tiêu đề; Hủy nhận nét đầu; T-01 vẫn còn; focus trở về vị trí hợp lý | Chưa thực hiện |
| K-08 | Ca độc lập trên dữ liệu hư cấu; xác nhận xóa T-01 theo đặc tả | T-02 là mục thay thế; không có đích focus đã biến mất; khi hết mục có đường đến Mới | Chưa thực hiện |
| N-01 | Với công nghệ hỗ trợ trong một môi trường được ghi nhận sau này, duyệt từng trường biểu mẫu | Phân biệt được tên, vai trò, giá trị; nhãn tiếng Việt đúng nghĩa; lỗi và ngữ cảnh không chỉ nằm trong hình ảnh | Chưa thực hiện |
| S-01 | Theo từng hàng của ma trận tỷ lệ, xét cửa sổ chính và biểu mẫu có tiêu đề T-02 dài | Không mất nhãn quan trọng hoặc đường thao tác; điều khiển có focus nằm trong vùng nhìn thấy | Chưa thực hiện |

Tình huống không có kết quả có chuỗi Tab khác K-01 vì các lệnh bị vô hiệu hóa không còn là điểm dừng. Đây là biến thể cần ghi rõ, không phải lý do đánh giá mọi khác biệt so với chuỗi ban đầu là lỗi.

N-01 không đặt một câu đọc thành tiếng cố định làm chuẩn cho mọi trình đọc màn hình. Điều cần phân biệt là ý nghĩa: đang ở ô nào, loại điều khiển gì, giá trị nào và có lỗi gì. Ảnh chụp có thể giúp nhìn focus hoặc bố cục nhưng không chứng minh cây tiếp cận hay nội dung được đọc. Ngược lại, nghe tên trường không chứng minh viền focus đủ rõ cho người nhìn màn hình.

### 6.3. Mẫu hồ sơ trung thực

```text
Mã ca: K-04
Loại tài liệu: giao thức dự kiến, chưa tiến hành
Môi trường: chưa ghi nhận
Tiền điều kiện: biểu mẫu sửa T-01; Ghi chú có nội dung hư cấu
Bước dự kiến: nhập khoảng trắng vào Tiêu đề; kích hoạt Lưu bằng bàn phím
Kỳ vọng: giữ biểu mẫu; báo lỗi gần Tiêu đề; focus về Tiêu đề
Quan sát thực tế: chưa có
Bằng chứng thực tế: chưa có
Kết quả: NOT_RUN
```

Khi có đánh giá thật trong phạm vi được cho phép, kết quả phải phân biệt: `PASS` theo đúng kỳ vọng của ca, `FAIL` có sai khác quan sát được, `BLOCKED` do chưa thể tiến hành, `NOT_RUN` chưa tiến hành. Một ca `PASS` chỉ trả lời ca đó trong môi trường đó; không nâng lên kết luận “ứng dụng đạt mọi yêu cầu tiếp cận”. Bài học hiện tại chỉ có `NOT_RUN`.

## 7. Sản phẩm mẫu: hồ sơ sửa T-01 có lỗi đầu vào

Đây là **sản phẩm đặc tả đầu-cuối**, ghép hợp đồng giao diện, nguyên mẫu mã chỉ để đọc ở mục 4 và giao thức ở mục 6. Nó không bổ sung chức năng chạy được vào mã. Bối cảnh là nhóm học tập đang chốt thiết kế cho “Bàn việc Nhỏ”; người dùng hư cấu cần sửa T-01 bằng bàn phím nhưng nhập nhầm tiêu đề chỉ có khoảng trắng trước khi sửa lại.

**Đầu vào cụ thể:** khôi phục bảng T-01 đến T-03, bộ lọc Tất cả, tìm kiếm rỗng, chọn T-01 và focus ở Tìm kiếm. Bản nháp của ca này có Mức ưu tiên là Cao và Ghi chú gồm hai dòng “Soạn mục mở đầu” và “Rà soát ví dụ”. Tiêu đề nhập lần đầu là ba dấu cách; lần hai là “Soạn hướng dẫn sử dụng bản nháp”. Các giá trị này chỉ tồn tại trong kịch bản hư cấu.

**Đầu ra hoàn chỉnh để bàn giao thiết kế:** bộ tiêu chí dưới đây xác định cả đường chính và nhánh lỗi. Chúng dùng mẫu Given–When–Then: trạng thái cho trước, thao tác dự kiến và kết quả cần có. Tất cả đều ở trạng thái `NOT_RUN`, không có quan sát hay bằng chứng thực tế.

| Mã | Given: trạng thái cho trước | When: thao tác dự kiến | Then: kỳ vọng đầy đủ | Trạng thái |
|---|---|---|---|---|
| AC-01 | Trạng thái khởi đầu đã nêu | Tab qua Trạng thái, Mới, Danh sách đến Chỉnh sửa; Space | Lựa chọn vẫn là T-01; biểu mẫu đúng T-01 mở; Tiêu đề nhận focus và có nhãn bền vững | NOT_RUN |
| AC-02 | Biểu mẫu T-01 | Nhập ba dấu cách ở Tiêu đề; theo chuỗi Tab đặt ưu tiên Cao, nhập hai dòng Ghi chú; Tab đến Lưu và Space | Không lưu hoặc đóng; hiện “Nhập tiêu đề công việc.” gần Tiêu đề; focus về Tiêu đề; ưu tiên Cao và cả hai dòng ghi chú còn trong bản nháp | NOT_RUN |
| AC-03 | Biểu mẫu còn mở sau lỗi AC-02 | Thay tiêu đề bằng “Soạn hướng dẫn sử dụng bản nháp”; đến Lưu và Space | Theo đặc tả, cập nhật đúng T-01, bỏ lỗi cũ; trở về Danh sách với T-01 được chọn và focus ở Danh sách; T-02, T-03 không đổi | NOT_RUN |
| AC-04 | Ca độc lập: khôi phục khởi đầu, mở Chỉnh sửa T-01 và nhập cùng bản nháp | Đến Hủy và Space; xét Esc ở nhánh độc lập khác | Cả hai đường đều không lưu; T-01 giữ tiêu đề và ưu tiên ban đầu; focus trở về Chỉnh sửa khi nút còn dùng được | NOT_RUN |
| AC-05 | Cùng biểu mẫu và tiêu đề dài, xét cấu hình hư cấu tỷ lệ 200% | Đối chiếu bản thiết kế bố cục và chuỗi focus | Không khóa chiều cao 700; nội dung có vùng cuộn; Lưu/Hủy vẫn có đường bàn phím; yêu cầu điều khiển có focus nằm trong vùng nhìn thấy được ghi rõ, chưa coi là đã đạt | NOT_RUN |

Trạng thái dữ liệu **kỳ vọng trên giấy** sau nhánh AC-01 → AC-02 → AC-03 là T-01 có tiêu đề “Soạn hướng dẫn sử dụng bản nháp”, trạng thái Chưa xong, ưu tiên Cao và hai dòng Ghi chú nêu trên; hai công việc còn lại giữ nguyên. Không tạo bản ghi mới, không ghi tệp và không có thao tác lưu thật trong bài học. AC-04 và AC-05 không được dùng kết quả giả định của AC-03 làm tiền điều kiện.

**Ba quyết định thiết kế và lý do:**

1. Giữ ID T-01 xuyên suốt thay vì nhớ số thứ tự dòng, vì lọc hoặc sắp xếp lại không được làm lệnh sửa chuyển sang T-02. Tên dễ đọc vẫn dùng để giải thích đối tượng cho người dùng.
2. Nhánh lỗi giữ nguyên biểu mẫu và bản nháp, vì bắt nhập lại Ghi chú sau một lỗi ở Tiêu đề sẽ làm mất công việc. Đặc tả tên trường và nội dung lỗi là hai phần riêng; việc thông báo lỗi cho công nghệ hỗ trợ còn cần đánh giá được phép sau này.
3. Đích focus khác nhau theo kết quả: lưu hợp lệ về Danh sách, hủy về điều khiển đã mở biểu mẫu. Điều này giữ ngữ cảnh mà không đánh đồng focus với mục đang được chọn; đường bàn phím cũng không phụ thuộc vị trí nút trên màn hình.

**Nhánh biên bổ sung:** nếu một thay đổi trong phiên bản thiết kế sau khiến T-01 không còn thuộc bộ lọc khi lưu, không ép chọn một dòng cũ theo chỉ số. Cần cập nhật hồ sơ bằng quy tắc mục thay thế và thông báo đã lưu nhưng mục bị ẩn. Nếu không còn mục nào, dùng trạng thái không có kết quả với lệnh theo lựa chọn bị vô hiệu hóa; không diễn giải việc T-01 biến khỏi danh sách là mất dữ liệu. Đây vẫn là yêu cầu dự kiến, không phải hành vi mã đã có.

## Lỗi thường gặp và cách sửa

Bảng sau là các **giả thuyết lỗi**, không phải lỗi đã tìm thấy qua chạy ứng dụng:

| Dấu hiệu có thể xuất hiện | Nguyên nhân và hệ quả cần xem xét | Hướng sửa ở bản thiết kế |
|---|---|---|
| Tab không rời Ghi chú | Trường nhận Tab như ký tự nhập; người dùng không đến Lưu theo hợp đồng | Chọn rõ hành vi Tab; với biểu mẫu này dùng chuyển focus và mô tả cho người dùng |
| Tab từ Tiêu đề nhảy xuống Xóa | Chuỗi lấy nét không theo luồng hoặc dùng lại thứ tự cũ sau thêm trường; người dùng bỏ qua trường cần sửa | Đặt lại chuỗi cho từng cửa sổ, rồi bổ sung kỳ vọng thuận/ngược |
| Không nhận ra nút đang có focus | Kiểu trang trí bỏ dấu hiệu focus hoặc chỉ có hover; người dùng không biết lệnh nào sẽ nhận Space | Giữ dấu hiệu theo nền tảng; mô tả lại yêu cầu trên các chủ đề mục tiêu |
| Nghe “button” nhưng không biết tác dụng | Nút biểu tượng không có tên có nghĩa; có thể kích hoạt nhầm hành động | Ưu tiên chữ rõ ràng hoặc tên tiếp cận đồng nghĩa với nhãn nhìn thấy |
| Hủy biểu mẫu làm focus biến mất | Điều khiển mở biểu mẫu đã bị thay thế, ẩn hoặc vô hiệu hóa; người dùng mất điểm tiếp tục | Lưu ngữ cảnh theo ID và định nghĩa đích thay thế, không chỉ lưu vị trí dòng |
| Tỷ lệ lớn làm Lưu nằm ngoài vùng dùng được | Chiều cao cố định hoặc cửa sổ có kích thước tối thiểu quá lớn; không hoàn tất được việc sửa | Bố cục co giãn, phần nội dung cuộn, lệnh có đường bàn phím rõ |
| Nhãn đúng nhưng lỗi không được biết | Chỉ cập nhật hình ảnh hoặc gán mô tả rồi giả định sẽ tự đọc; người dùng không biết vì sao lưu bị từ chối | Thiết kế đường thông báo riêng và để lại yêu cầu đánh giá công nghệ hỗ trợ |
| Lọc lại làm chọn nhầm công việc | Dùng chỉ số hàng thay ID ổn định; thao tác có thể tác động sai đối tượng | Giữ đối tượng bằng ID; mô tả trường hợp mục không còn trong tập lọc |

Thứ tự ưu tiên sửa theo ảnh hưởng đến nhiệm vụ: bị kẹt trong biểu mẫu, không thể lưu/hủy hoặc xóa nhầm đối tượng cần được xử lý trước một khác biệt căn lề nhỏ. Tuy nhiên, không gộp một lỗi ở cấu hình tỷ lệ lớn vào nhóm “chỉ thẩm mỹ” nếu nó khiến người dùng không đến được nút.

Việc kiểm tra tĩnh có thể xác nhận rằng mã chứa một nhãn, một cặp buddy hay lời gọi đặt thứ tự. Nó **không** xác nhận widget sẽ hiển thị đủ, phím sẽ không bị hệ điều hành giữ lại, hoặc công nghệ hỗ trợ sẽ nhận đúng thông tin. Đây là ranh giới giữa bằng chứng về cấu trúc mã và bằng chứng về trải nghiệm tương tác.

## Bài thực hành

Chỉ làm trên đặc tả và nguyên mẫu văn bản; không chạy giao diện.

**Bài 1. Nhãn cơ bản.** Một bản phác thảo thay nút “Xóa” bằng biểu tượng thùng rác, dùng placeholder “Tên việc” thay nhãn Tiêu đề và biểu thị ưu tiên Cao chỉ bằng màu đỏ. Nêu ba thông tin bị thiếu và sửa đặc tả mà không giả định tooltip rê chuột đủ dùng. Đầu ra là ba cặp “thiếu thông tin → đặc tả thay thế”.

**Bài 2. Biên hình học.** Với giả định màn hình 1.920 × 1.080, hệ số 2 và bỏ qua khung hệ điều hành, so sánh chiều cao logic tối đa 540 với biểu mẫu cố định cao 700. Nêu phần vượt và đề xuất hai thay đổi thiết kế. Giải thích vì sao phép tính chưa chứng minh bố cục của một ứng dụng thật. Đầu ra gồm phép tính, hai quyết định bố cục và một câu về giới hạn bằng chứng.

**Bài 3. Luồng focus và hủy bản nháp.** Từ trạng thái ban đầu, thiết kế đường bàn phím để sửa Ghi chú của T-02 rồi hủy. Ghi lần lượt điều khiển có focus và công việc được chọn. Chỉ ra thời điểm hai thông tin này khác nhau. Đầu ra là chuỗi thao tác có điểm bắt đầu, đích focus sau hủy và kết luận về dữ liệu được giữ.

**Bài 4. Tổng hợp nhánh hết dữ liệu.** Xét ca độc lập chỉ còn T-03 trong dữ liệu hư cấu; bộ lọc Tất cả, tìm kiếm rỗng, chọn T-03 và focus ở Xóa. Giả định riêng cho bài này: nút Hoàn tất bị vô hiệu hóa khi mục đã hoàn tất. Thiết kế hai nhánh riêng từ cùng trạng thái: mở xác nhận rồi Hủy, hoặc mở xác nhận rồi đồng ý xóa mục cuối. Đầu ra là bảng hai hàng ghi tên đối tượng trong xác nhận, nút nhận focus đầu, tập công việc sau nhánh, đích focus sau đóng và trạng thái các lệnh theo lựa chọn. Thêm một dòng hồ sơ nêu kết quả và bằng chứng khi chỉ mới viết đặc tả, chưa có quan sát. Không thực hiện xóa hay chạy giao diện.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1:** cần tên hành động của nút biểu tượng, nhãn bền vững của Tiêu đề và giá trị bằng chữ của ưu tiên. Đặc tả sửa: nút có tên “Xóa”, trường có nhãn “Tiêu đề (bắt buộc)” tồn tại khi đã nhập, ưu tiên có chữ “Cao” bên cạnh dấu hiệu màu. Thêm liên kết gợi nhớ cho trường không thay thế yêu cầu tên có nghĩa cho công nghệ hỗ trợ. Ba thay đổi giữ thông tin khi không dùng chuột, khi placeholder biến mất và khi màu không phân biệt được.

**Bài 2:** phần vượt là `700 - 540 = 160` đơn vị logic ngay cả khi chưa trừ thanh hệ điều hành. Hai hướng là bỏ chiều cao cố định để bố cục thích ứng và cho phép vùng nội dung cuộn với đường đến Lưu/Hủy. Phép tính chỉ dựa trên mô hình giả định; chưa có số đo vùng làm việc, font, khung cửa sổ hay trạng thái tương tác của ứng dụng thật.

**Bài 3:** focus đi từ Tìm kiếm qua Trạng thái, Mới đến Danh sách; lựa chọn ban đầu T-01, sau mũi tên xuống là T-02. Tab đến Chỉnh sửa: focus ở nút nhưng lựa chọn vẫn là T-02. Kích hoạt mở biểu mẫu; chuỗi Tiêu đề → Mức ưu tiên → Ghi chú. Sau chỉnh bản nháp, Tab đến Lưu rồi Hủy; kích hoạt Hủy đưa về Chỉnh sửa, không lưu. T-02 và các công việc khác giữ dữ liệu ban đầu vì bản nháp bị bỏ. Đây là đường đi theo hợp đồng thiết kế, chưa phải quan sát thực tế.

**Bài 4:** bảng dưới là sản phẩm thiết kế, không phải nhật ký tương tác:

| Nhánh | Đối tượng nêu trong xác nhận | Focus đầu hộp thoại | Dữ liệu kỳ vọng sau đóng | Focus sau đóng | Lệnh theo lựa chọn |
|---|---|---|---|---|---|
| Hủy | “Sắp xếp ghi chú” của T-03 | Hủy | Vẫn chỉ có T-03, dữ liệu không đổi | Xóa | Chỉnh sửa và Xóa còn dùng được; Hoàn tất bị vô hiệu hóa theo giả định đề bài |
| Đồng ý xóa mục cuối | “Sắp xếp ghi chú” của T-03 | Hủy, sau đó có đường bàn phím đến xác nhận | Rỗng; hiện lời giải thích không có công việc | Mới | Chỉnh sửa, Hoàn tất, Xóa bị vô hiệu hóa vì không còn lựa chọn |

Trong nhánh Hủy, nút Xóa vẫn dùng được và là nơi mở xác nhận nên nhận lại focus. Trong nhánh xóa, không có mục kế tiếp hoặc trước nên Mới là đích thay thế đã định. Hồ sơ ở cả hai nhánh: `Kết quả: NOT_RUN; Quan sát thực tế: chưa có; Bằng chứng thực tế: chưa có`. Chưa có quan sát thì không ghi PASS chỉ vì bảng đã đầy đủ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đếm đủ điểm dừng Tab chưa chứng minh người dùng hoàn thành được một tác vụ?
2. Focus ở Chỉnh sửa trong khi T-01 vẫn được chọn có phải lỗi không? Cần biểu diễn hai trạng thái như thế nào?
3. Khi nào vòng Tab trong hộp thoại modal khác với một bẫy bàn phím?
4. Vì sao đặt `accessibleDescription` cho Tiêu đề chưa chứng minh lỗi vừa xuất hiện sẽ được thông báo?
5. Tại sao chuỗi Tab khi không có kết quả có thể khác chuỗi ở trạng thái ban đầu mà vẫn hợp lý?
6. Nếu sau này một ca có kết quả PASS trong một môi trường, có thể kết luận ứng dụng tuân thủ toàn bộ yêu cầu tiếp cận không?

<details>
<summary>Đáp án gợi ý cho Câu 1–6</summary>

1. Điểm dừng chỉ xác định đường đến điều khiển. Tác vụ còn cần kích hoạt, nhập liệu, sửa lỗi, lưu/hủy và trở về ngữ cảnh; thiếu một đường thoát vẫn có thể khiến người dùng không hoàn tất được việc.
2. Không nhất thiết là lỗi: focus xác định nơi nhận phím, còn lựa chọn xác định đối tượng của lệnh. Cần dấu hiệu riêng để người dùng biết Space sẽ kích hoạt Chỉnh sửa cho T-01, thay vì tưởng danh sách đang nhận mũi tên.
3. Modal chủ đích giới hạn Tab trong hộp thoại nhưng có đường đóng bằng bàn phím và đích trở về rõ ràng. Không có đường rời quy trình hoặc phải nhờ chuột để thoát mới là trở ngại cần ghi nhận; không được coi chữ “modal” là lời biện hộ cho mọi tình huống bị kẹt.
4. Mô tả là thông tin bổ sung của điều khiển, không phải bằng chứng về kênh thông báo thay đổi. Lỗi động cần nội dung, liên hệ trường và yêu cầu thông báo riêng; hành vi của công nghệ hỗ trợ chưa được quan sát trong bài này.
5. Khi không có lựa chọn, các lệnh theo lựa chọn bị vô hiệu hóa nên không còn là điểm dừng. Cần chuỗi kỳ vọng theo đúng trạng thái, đồng thời giữ focus ở tìm kiếm/lọc để người dùng có đường sửa điều kiện.
6. Không. PASS chỉ có ý nghĩa đối với kỳ vọng và môi trường của ca đã quan sát; các cấu hình, nhiệm vụ và công nghệ hỗ trợ chưa xét vẫn chưa có bằng chứng. Trong bài học hiện tại mọi ca vẫn là NOT_RUN.

</details>

## Checklist nghiệm thu / rà soát

Checklist này nghiệm thu **hồ sơ thiết kế tĩnh**. Đánh dấu hoàn thành tài liệu không chuyển các ca NOT_RUN thành PASS và không phải cho phép chạy mã hay giao diện.

- [ ] Phạm vi ghi rõ ứng dụng hư cấu do nhóm sở hữu, không đọc dữ liệu người dùng và không có thực thi mã hoặc giao thức.
- [ ] Mỗi luồng ghi được điểm bắt đầu, đối tượng theo ID, bước bàn phím, kết quả kỳ vọng và đích focus sau kết thúc.
- [ ] Chuỗi Tab và Shift+Tab được mô tả cho cửa sổ chính lẫn biểu mẫu; không dùng từng hàng danh sách làm điểm Tab riêng.
- [ ] Phân biệt focus, lựa chọn và con trỏ nhập liệu; yêu cầu dấu hiệu focus nhìn thấy có trong đặc tả chủ đề mục tiêu.
- [ ] Tiêu đề, Mức ưu tiên, Ghi chú và nút lệnh có nhãn/tên rõ; placeholder, màu và tooltip không là nguồn ý nghĩa duy nhất.
- [ ] Nhánh tiêu đề chỉ có khoảng trắng nêu thông báo cụ thể, giữ bản nháp và đưa focus về Tiêu đề; không giả định mô tả tự phát thông báo lỗi.
- [ ] Nhánh Hủy, Esc, lọc mất mục và xóa mục cuối có đích focus hoặc yêu cầu bổ sung rõ ràng; không trỏ đến dòng đã mất.
- [ ] Ma trận tách tỷ lệ màn hình khỏi cỡ chữ, có cấu hình vùng làm việc nhỏ và không dùng phép tính logic như số đo thực tế.
- [ ] Đặc tả bố cục không khóa chiều cao 700; có vùng cuộn và đường bàn phím đến Lưu/Hủy, kèm yêu cầu nhìn thấy điều khiển có focus.
- [ ] Phần mã chỉ để đọc giữ rõ danh sách chức năng chưa triển khai; không mô tả nhãn hoặc thứ tự trong mã như kết quả tương tác đã đạt.
- [ ] Các ca độc lập có tiền điều kiện khôi phục; hồ sơ để môi trường chưa ghi nhận, kết quả NOT_RUN và bằng chứng chưa có.
- [ ] Kết luận không chứng nhận tuân thủ; phần chưa bao phủ và câu hỏi thiết kế còn mở được giữ lại thay vì tự điền kết quả.

## 8. Kết luận

Một kế hoạch kiểm chứng tốt bắt đầu bằng câu trả lời cụ thể: ai đang nhận phím, đang chọn công việc nào, nhãn nào giải thích điều khiển, điều gì thay đổi sau thao tác và người dùng có còn nhìn thấy hoặc đến được nơi cần dùng khi tỷ lệ tăng không.

Đối với nguyên mẫu này, sản phẩm của bài học là hợp đồng bàn phím, bảng chuyển focus, đặc tả nhãn, mã cấu trúc chỉ để đọc và giao thức dự kiến. Chưa có kết quả thực nghiệm và chưa có tuyên bố tuân thủ. Trong một dự án Python hoàn chỉnh, các yêu cầu đó cần được giữ cùng phiên bản với giao diện, phụ thuộc và bản đóng gói để một lần thay widget hoặc thay bố cục không âm thầm làm mất đường thao tác đã thiết kế.

## Tài liệu tham khảo

Các liên kết Qt chính thức dưới đây làm căn cứ cho cơ chế toolkit; dữ liệu hư cấu, hợp đồng thao tác và các kỳ vọng của dự án là lựa chọn riêng của bài học:

- [Keyboard Focus in Widgets](https://doc.qt.io/qtforpython-6.8/overviews/qtwidgets-focus.html): vòng lấy nét và thứ tự Tab.
- [QWidget](https://doc.qt.io/qtforpython-6.8/PySide6/QtWidgets/QWidget.html): chính sách focus, tên và mô tả tiếp cận.
- [QLabel](https://doc.qt.io/qtforpython-6.8/PySide6/QtWidgets/QLabel.html): nhãn và buddy.
- [QPlainTextEdit](https://doc.qt.io/qtforpython-6.8/PySide6/QtWidgets/QPlainTextEdit.html): lựa chọn hành vi của Tab trong vùng nhiều dòng.
- [QDialog](https://doc.qt.io/qtforpython-6.8/PySide6/QtWidgets/QDialog.html): nút mặc định và đường Esc.
- [QFormLayout](https://doc.qt.io/qtforpython-6.8/PySide6/QtWidgets/QFormLayout.html), [QScrollArea](https://doc.qt.io/qtforpython-6.8/PySide6/QtWidgets/QScrollArea.html): bố cục và vùng cuộn.
- [High DPI](https://doc.qt.io/qtforpython-6.8/overviews/qtdoc-highdpi.html): tọa độ logic, tỷ lệ và ảnh.
- [Accessibility for QWidget Applications](https://doc.qt.io/qt-6.8/accessible-qwidget.html): hạ tầng tiếp cận của Qt Widgets và giới hạn khi dùng widget tự tạo.
