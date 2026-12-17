# Hiển thị và xác thực dữ liệu Qt bằng model và view với cập nhật trạng thái có kiểm soát

> **Trọng tâm bài học:** Dùng model/view của Qt để hiển thị, lọc và chỉnh sửa bảng tồn kho mà mọi thay đổi đều được xác thực trước khi thay dữ liệu. **Nguyên tắc cốt lõi:** Model giữ dữ liệu hợp lệ và phát thông báo đúng phạm vi; một lần sửa được chấp nhận trong RAM không đồng nghĩa với việc đã lưu bền vững.

## Mục tiêu học tập

- Phân biệt trách nhiệm của dữ liệu nghiệp vụ, model, view, delegate và proxy trong một bảng Qt có thể chỉnh sửa.
- Cài đặt hợp đồng đọc/sửa của `QAbstractTableModel`, tách giá trị hiển thị khỏi giá trị thô dùng để sửa và sắp xếp.
- Xác thực toàn bộ bản ghi ứng viên và từ chối cập nhật sai mà không làm thay đổi dữ liệu cũ.
- Ánh xạ index qua proxy và kiểm chứng đúng ID bản ghi sau khi lọc hoặc sắp xếp.
- Thiết kế thông báo thay đổi, dấu dirty và bước lưu sao cho lỗi nhập, lỗi lưu và phản hồi cũ không làm mất dữ liệu hợp lệ.

## Bối cảnh và phạm vi

Một bảng tồn kho có thể trông đúng nhưng vẫn làm sai dữ liệu: sửa một ô rồi đọc lại chuỗi đã định dạng, chọn nhầm bản ghi sau khi sắp xếp, hoặc báo “Đã lưu” ngay khi người dùng nhấn Enter dù chưa ghi gì xuống cơ sở dữ liệu. Các lỗi này thường xuất hiện khi widget vừa giữ dữ liệu, vừa kiểm tra nghiệp vụ, vừa quyết định thời điểm lưu.

Trong ứng dụng Python desktop dùng Qt, model/view giúp tách những trách nhiệm đó. Bài này dùng **Qt Widgets với PySide6**, xây dựng bảng có thể sửa dữ liệu, lọc, sắp xếp và báo lỗi. Mục tiêu không chỉ là hiển thị bảng mà là bảo đảm mỗi thay đổi đi qua một đường cập nhật rõ ràng: nhận đề nghị sửa, xác thực, thay đổi dữ liệu hợp lệ, phát thông báo đúng phạm vi và phản ánh đúng trạng thái trên giao diện.

Ví dụ không kết nối cơ sở dữ liệu hay API. Dữ liệu và dấu “đã sửa” chỉ nằm trong RAM. Đây là ranh giới có chủ ý để phân biệt **chấp nhận một thay đổi trong model** với **lưu thay đổi bền vững** khi phát triển ứng dụng Python hoàn chỉnh.

## Từ dữ liệu nghiệp vụ đến bảng trên màn hình

Giả sử mỗi mặt hàng có:

- `item_id`: mã ổn định, không cho sửa trong bảng.
- `name`: tên sau khi loại bỏ khoảng trắng ở hai đầu, dài từ 1 đến 80 ký tự.
- `stock`: số lượng đang có, là số nguyên từ 0 đến 100.000, đơn vị sản phẩm.
- `reserved`: số lượng giữ chỗ, là số nguyên không âm và không vượt quá `stock`.
- `available`: số khả dụng, tính bằng `stock - reserved`, không nhập trực tiếp.

Một thao tác sửa chỉ hợp lệ khi **toàn bộ bản ghi sau sửa** vẫn thỏa các ràng buộc. Chẳng hạn, tồn kho hiện là 12 và giữ chỗ là 2:

| Đề nghị sửa | Kết quả cần có |
|---|---|
| Đổi tên thành `  Bàn phím  ` | Chấp nhận và lưu tên `Bàn phím` trong model |
| Đổi giữ chỗ thành 5 | Chấp nhận; khả dụng đổi từ 10 thành 7 |
| Đổi giữ chỗ thành 13 | Từ chối; giữ chỗ vẫn là 2 nếu chưa có lần sửa hợp lệ nào khác |
| Đổi tồn kho thành 1 khi giữ chỗ là 2 | Từ chối vì vi phạm ràng buộc giữa hai trường |
| Đổi mã hoặc sửa khả dụng | Không cho bắt đầu chỉnh sửa từ view |

Điểm cuối chưa đủ để bảo vệ dữ liệu. Mã chương trình khác vẫn có thể gọi trực tiếp `setData()`, nên model phải tự từ chối sửa những cột không được phép.

### Bốn thành phần cần phân biệt

| Thành phần | Trách nhiệm | Không nên làm |
|---|---|---|
| Dữ liệu nghiệp vụ | Biểu diễn mặt hàng, kiểm tra các bất biến | Phụ thuộc vào vị trí hàng đang hiện trên bảng |
| Model, ở đây là `QAbstractTableModel` | Cung cấp hàng/cột/role; nhận đề nghị sửa và thông báo thay đổi | Gọi mạng trong `data()` hoặc sửa widget |
| View, ở đây là `QTableView` | Hiển thị, chọn hàng, điều hướng và yêu cầu chỉnh sửa | Trở thành bản sao dữ liệu gốc thứ hai |
| Delegate | Vẽ ô và tạo editor phù hợp với kiểu dữ liệu | Trở thành nơi duy nhất kiểm tra nghiệp vụ |

Một `QSortFilterProxyModel` có thể nằm giữa model nguồn và view để lọc, sắp xếp mà không cần sắp xếp lại danh sách nguồn. Đây là vai trò của proxy trong kiến trúc model/view của Qt. [Tài liệu Model/View của Qt](https://doc.qt.io/qtforpython-6/overviews/qtwidgets-model-view-programming.html).

Luồng đọc và sửa có thể hình dung như sau:

```mermaid
flowchart TD
    V["QTableView yêu cầu đọc ô"] --> P["Proxy ánh xạ index và role"]
    P --> M["Model đọc dữ liệu nghiệp vụ"]
    M --> D["Trả giá trị theo role cho view"]
    U["Người dùng sửa ô"] --> E["Delegate nhận giá trị editor"]
    E --> S["Proxy chuyển setData xuống model nguồn"]
    S --> C["Tạo và xác thực bản ghi ứng viên"]
    C --> K{"Ứng viên hợp lệ?"}
    K -->|Không| R["Trả False, giữ dữ liệu cũ và báo lỗi"]
    K -->|Có| N{"Khác dữ liệu hiện tại?"}
    N -->|Không| T["Trả True, không phát dataChanged"]
    N -->|Có| A["Thay bản ghi và tính lại dirty"]
    A --> B["Phát dataChanged cho ô và role phụ thuộc"]
    B --> V
```

Model của Qt không bắt buộc phải là bảng trong cơ sở dữ liệu, cũng không đồng nghĩa với model của ORM. Nó là giao diện mà các thành phần Qt dùng để trao đổi dữ liệu. Khi cần lưu xuống SQLite hoặc gọi API, một lớp dịch vụ hoặc repository có thể thực hiện việc đó ngoài luồng đọc hiển thị.

## Hợp đồng của một table model có thể chỉnh sửa

Với bảng phẳng, `QAbstractTableModel` đã cung cấp phần nền về cấu trúc. Các phương thức quan trọng trong bài gồm:

| Phương thức | Câu hỏi mà nó trả lời |
|---|---|
| `rowCount(parent)` | Có bao nhiêu hàng? Với một `parent` hợp lệ, bảng phẳng không có hàng con nên trả 0. |
| `columnCount(parent)` | Có bao nhiêu cột? |
| `data(index, role)` | Giá trị của ô cho mục đích đọc cụ thể là gì? |
| `headerData(section, orientation, role)` | Tiêu đề cột hoặc hàng là gì? |
| `flags(index)` | Ô có được chọn, bật, sửa hay không? |
| `setData(index, value, role)` | Có chấp nhận đề nghị thay đổi này không? |

### Role là một giao diện dữ liệu, không chỉ là màu sắc

Cùng một ô có thể trả các giá trị khác nhau tùy role:

- `DisplayRole`: nội dung cho người đọc, ví dụ `1.250`.
- `EditRole`: giá trị để chỉnh sửa, ví dụ số nguyên `1250`.
- `BackgroundRole`: nền nhạt cho hàng đã thay đổi.
- `ToolTipRole`: giải thích trạng thái khi trỏ chuột.
- Role tùy chỉnh dựa trên `UserRole`: có thể dùng cho ID, lỗi từng trường hoặc giá trị sắp xếp chuyên biệt.

Không đọc ngược `DisplayRole` rồi xóa dấu chấm để suy ra dữ liệu. Dấu chấm có thể là dấu phân nhóm hoặc dấu thập phân tùy quy ước; nội dung hiển thị cũng có thể chứa đơn vị. Hãy đưa giá trị thô qua `EditRole` hoặc một role có hợp đồng rõ ràng.

Trong ví dụ, các cột số được hiển thị với dấu chấm phân nhóm cho dễ đọc, còn `EditRole` của những cột này luôn trả `int`; cột tên và trạng thái vẫn trả chuỗi. Proxy được yêu cầu sắp xếp bằng `EditRole`, tránh tình trạng so sánh chuỗi khiến `100` đứng trước `20`. Với ứng dụng đa ngôn ngữ, nên tách định dạng theo locale thành một chính sách riêng thay vì rải quy tắc định dạng khắp model.

### Một `QModelIndex` không phải khóa nghiệp vụ

`QModelIndex` mô tả vị trí của một ô trong một model cụ thể. `row() == 0` chỉ có nghĩa là hàng đầu của model đó tại thời điểm đang xét.

- Sau khi lọc, hàng đầu của proxy có thể là hàng thứ ba của nguồn.
- Sau khi sắp xếp, số hàng ở view không còn là số hàng trong danh sách nguồn.
- Sau một lần reset, không được tiếp tục coi index cũ là địa chỉ của cùng bản ghi.

Vì vậy, thao tác nghiệp vụ cần gắn với `item_id`, còn index dùng để trao đổi với Qt trong ngữ cảnh hiện tại.

## Xác thực theo cách không để lọt trạng thái nửa chừng

Một setter đáng tin cậy nên thực hiện theo thứ tự:

1. Kiểm tra index, role và quyền sửa cột.
2. Chuẩn hóa dữ liệu đầu vào có quy tắc rõ ràng.
3. Tạo **bản ghi ứng viên**, chưa thay bản ghi đang dùng.
4. Kiểm tra kiểu, miền giá trị và ràng buộc giữa các trường trên ứng viên.
5. Nếu sai, trả `False` và báo lý do; không đổi dữ liệu hay dấu đã sửa.
6. Nếu hợp lệ và thực sự khác trước, thay bản ghi một lần rồi phát thông báo.
7. Nếu hợp lệ nhưng bằng giá trị cũ, trả `True` mà không phát thông báo thay đổi giả.

Không nên viết theo kiểu “gán trước, kiểm tra sau, sai thì sửa lại”. Trong thời gian đó, một slot đồng bộ có thể đã đọc dữ liệu không hợp lệ, hoặc một ngoại lệ khiến bước hoàn tác không chạy.

### Ba tầng kiểm tra bổ trợ cho nhau

**Editor hỗ trợ nhập.** `QSpinBox` hữu ích cho số nguyên vì cung cấp nút tăng giảm và giới hạn nhập. Một validator ở `QLineEdit` cũng có thể hỗ trợ định dạng. Nhưng các trạng thái nhập dở, như chuỗi rỗng trong lúc xóa để gõ số mới, không nên bị nhầm với một bản ghi đã được chấp nhận.

**Model bảo vệ dữ liệu trong phiên làm việc.** Model kiểm tra mọi đường cập nhật đi qua nó, kể cả cập nhật bằng chương trình. Quy tắc `reserved <= stock` thuộc tầng này hoặc một hàm nghiệp vụ được model gọi, không chỉ thuộc editor.

**Nơi lưu trữ kiểm tra lại.** API hoặc cơ sở dữ liệu vẫn cần bảo vệ ràng buộc và xử lý xung đột. Một số lượng hợp lệ ở máy người dùng có thể đã lỗi thời khi có người khác cập nhật cùng bản ghi.

Hai chính sách giao diện phổ biến là:

- **Từ chối ngay khi kết thúc sửa:** model chỉ chứa dữ liệu hợp lệ; lỗi được trình bày ở vùng thông báo. Ví dụ dưới đây chọn cách này. Editor có thể đóng sau lần thử sửa không hợp lệ, nhưng ô trở lại giá trị hợp lệ trước đó.
- **Giữ bản nháp không hợp lệ để sửa tiếp:** cần lưu riêng giá trị thô và lỗi theo trường, rồi chỉ chuyển thành dữ liệu nghiệp vụ khi hợp lệ. Trong cách này, không được xem mọi giá trị đang nhìn thấy là dữ liệu sẵn sàng lưu.

Đừng tô đỏ giá trị hợp lệ cũ như thể đó là giá trị sai mà người dùng vừa nhập. Nếu cần giữ lỗi ngay tại ô, thiết kế rõ lỗi đang thuộc “lần thử nhập gần nhất” hay thuộc “bản nháp hiện tại”.

## Ví dụ hoàn chỉnh: bảng tồn kho có lọc, sắp xếp và kiểm tra dữ liệu

Cần có kiến thức cơ bản về class, dataclass, signal/slot và event loop. Tạo môi trường ảo và cài PySide6 trong môi trường đó, chẳng hạn:

```bash
python -m venv .venv
# Kích hoạt môi trường ảo theo hệ điều hành đang dùng.
python -m pip install PySide6
```

Lưu chương trình sau thành `inventory_view.py` trong dự án của bạn và chạy bằng Python của môi trường đã cài PySide6. Mã dùng Qt 6; không trộn import PySide6 với PyQt trong cùng chương trình.

```python
from dataclasses import dataclass, replace
import re
import sys

from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QSortFilterProxyModel,
    Qt,
    Signal,
)
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QApplication,
    QAbstractItemView,
    QLabel,
    QLineEdit,
    QSpinBox,
    QStyledItemDelegate,
    QTableView,
    QVBoxLayout,
    QWidget,
)

DISPLAY = Qt.ItemDataRole.DisplayRole
EDIT = Qt.ItemDataRole.EditRole
BACKGROUND = Qt.ItemDataRole.BackgroundRole
TOOLTIP = Qt.ItemDataRole.ToolTipRole
MAX_STOCK = 100_000


@dataclass(frozen=True)
class Item:
    item_id: int
    name: str
    stock: int
    reserved: int


def integer_input(value):
    # bool là lớp con của int trong Python nhưng không phải số lượng hợp lệ.
    if isinstance(value, bool):
        raise ValueError("Số lượng không được là giá trị đúng/sai.")
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        text = value.strip()
        if re.fullmatch(r"[0-9]+", text):
            return int(text)
    raise ValueError("Hãy nhập số nguyên không âm, không kèm dấu phân nhóm.")


def validate_item(item):
    if type(item.item_id) is not int or item.item_id <= 0:
        raise ValueError("Mã mặt hàng phải là số nguyên dương.")
    if not isinstance(item.name, str):
        raise ValueError("Tên phải là văn bản.")
    if item.name != item.name.strip() or not 1 <= len(item.name) <= 80:
        raise ValueError("Tên sau khi bỏ khoảng trắng hai đầu phải dài 1–80 ký tự.")
    if type(item.stock) is not int or type(item.reserved) is not int:
        raise ValueError("Tồn kho và giữ chỗ phải là số nguyên.")
    if not 0 <= item.stock <= MAX_STOCK:
        raise ValueError("Tồn kho phải nằm trong khoảng 0–100000 sản phẩm.")
    if not 0 <= item.reserved <= item.stock:
        raise ValueError("Giữ chỗ phải từ 0 đến số lượng tồn kho.")


class StockModel(QAbstractTableModel):
    dirtyChanged = Signal(bool)
    editRejected = Signal(int, str)  # ID ổn định, lý do
    editAccepted = Signal(int)

    HEADERS = ("Mã", "Tên mặt hàng", "Tồn", "Giữ chỗ", "Khả dụng", "Trạng thái")
    EDITABLE_COLUMNS = (1, 2, 3)

    def __init__(self, rows, parent=None):
        super().__init__(parent)
        self._rows = list(rows)
        for item in self._rows:
            validate_item(item)
        ids = [item.item_id for item in self._rows]
        if len(ids) != len(set(ids)):
            raise ValueError("Mã mặt hàng bị trùng.")
        # Chỉ là mốc ban đầu trong RAM, không phải bằng chứng đã lưu xuống đĩa.
        self._baseline = {item.item_id: item for item in self._rows}

    @property
    def is_dirty(self):
        return any(
            item != self._baseline[item.item_id]
            for item in self._rows
        )

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.HEADERS)

    def _has_index(self, index):
        return (
            index.isValid()
            and index.model() is self
            and 0 <= index.row() < len(self._rows)
            and 0 <= index.column() < len(self.HEADERS)
        )

    def headerData(self, section, orientation, role=DISPLAY):
        if role != DISPLAY:
            return None
        if orientation == Qt.Orientation.Horizontal:
            if 0 <= section < len(self.HEADERS):
                return self.HEADERS[section]
        elif 0 <= section < len(self._rows):
            return section + 1
        return None

    def data(self, index, role=DISPLAY):
        if not self._has_index(index):
            return None
        item = self._rows[index.row()]
        changed = item != self._baseline[item.item_id]
        values = (
            item.item_id,
            item.name,
            item.stock,
            item.reserved,
            item.stock - item.reserved,
            "Đã sửa" if changed else "Ban đầu",
        )
        if role == EDIT:
            return values[index.column()]
        if role == DISPLAY:
            if index.column() in (2, 3, 4):
                return f"{values[index.column()]:,}".replace(",", ".")
            return str(values[index.column()])
        if role == BACKGROUND and changed:
            return QBrush(QColor("#fff4cc"))
        if role == TOOLTIP:
            return (
                "Đã thay đổi trong RAM; chưa ghi ra tệp hay cơ sở dữ liệu."
                if changed else "Khớp với dữ liệu ban đầu của phiên này."
            )
        return None

    def flags(self, index):
        if not self._has_index(index):
            return Qt.ItemFlag.NoItemFlags
        result = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        if index.column() in self.EDITABLE_COLUMNS:
            result |= Qt.ItemFlag.ItemIsEditable
        return result

    def setData(self, index, value, role=EDIT):
        if (
            not self._has_index(index)
            or role != EDIT
            or index.column() not in self.EDITABLE_COLUMNS
        ):
            return False

        row = index.row()
        old = self._rows[row]
        try:
            if index.column() == 1:
                if not isinstance(value, str):
                    raise ValueError("Tên phải là văn bản.")
                candidate = replace(old, name=value.strip())
            elif index.column() == 2:
                candidate = replace(old, stock=integer_input(value))
            else:
                candidate = replace(old, reserved=integer_input(value))
            validate_item(candidate)
        except ValueError as exc:
            self.editRejected.emit(old.item_id, str(exc))
            return False

        if candidate == old:
            self.editAccepted.emit(old.item_id)
            return True

        was_dirty = self.is_dirty
        self._rows[row] = candidate
        # Một trường có thể làm thay đổi cả khả dụng, nền và trạng thái hàng.
        self.dataChanged.emit(
            self.index(row, 0),
            self.index(row, len(self.HEADERS) - 1),
            [DISPLAY, EDIT, BACKGROUND, TOOLTIP],
        )
        if self.is_dirty != was_dirty:
            self.dirtyChanged.emit(self.is_dirty)
        self.editAccepted.emit(candidate.item_id)
        return True


class QuantityDelegate(QStyledItemDelegate):
    def createEditor(self, parent, option, index):
        editor = QSpinBox(parent)
        editor.setRange(0, MAX_STOCK)
        editor.setKeyboardTracking(False)
        return editor

    def setEditorData(self, editor, index):
        editor.setValue(index.data(EDIT))

    def setModelData(self, editor, model, index):
        editor.interpretText()
        # model ở đây có thể là proxy. Không tự sửa danh sách nguồn.
        model.setData(index, editor.value(), EDIT)

    def updateEditorGeometry(self, editor, option, index):
        editor.setGeometry(option.rect)


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Tồn kho: model/view và xác thực")
        self.model = StockModel(
            [
                Item(1001, "Bàn phím", 12, 2),
                Item(1002, "Cáp USB-C", 40, 5),
                Item(1003, "Sạc 30 W", 20, 0),
            ],
            self,
        )
        self.proxy = QSortFilterProxyModel(self)
        self.proxy.setSourceModel(self.model)
        self.proxy.setSortRole(EDIT)
        self.proxy.setFilterKeyColumn(1)
        self.proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.proxy.setDynamicSortFilter(True)

        search = QLineEdit()
        search.setPlaceholderText("Lọc theo tên mặt hàng...")
        search.textChanged.connect(self.proxy.setFilterFixedString)

        self.table = QTableView()
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.sortByColumn(0, Qt.SortOrder.AscendingOrder)
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked
            | QAbstractItemView.EditTrigger.EditKeyPressed
        )
        self.quantity_delegate = QuantityDelegate(self.table)
        self.table.setItemDelegateForColumn(2, self.quantity_delegate)
        self.table.setItemDelegateForColumn(3, self.quantity_delegate)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.resizeColumnsToContents()

        self.state_label = QLabel()
        self.selection_label = QLabel("Chưa chọn mặt hàng.")
        self.feedback = QLabel("Nhấp đúp một ô tên hoặc số lượng để sửa.")
        self.feedback.setTextFormat(Qt.TextFormat.PlainText)
        self.feedback.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.addWidget(search)
        layout.addWidget(self.table)
        layout.addWidget(self.selection_label)
        layout.addWidget(self.state_label)
        layout.addWidget(self.feedback)

        self.table.selectionModel().currentRowChanged.connect(self.show_current)
        self.model.dirtyChanged.connect(self.show_dirty)
        self.model.editRejected.connect(self.show_error)
        self.model.editAccepted.connect(self.show_accepted)
        self.show_dirty(self.model.is_dirty)

    def show_current(self, current, previous):
        if not current.isValid():
            self.selection_label.setText("Chưa chọn mặt hàng.")
            return
        source_index = self.proxy.mapToSource(current)
        id_index = self.model.index(source_index.row(), 0)
        item_id = self.model.data(id_index, EDIT)
        self.selection_label.setText(f"Đang chọn mã {item_id}.")

    def show_dirty(self, dirty):
        self.state_label.setText(
            "Có thay đổi trong RAM; chưa lưu."
            if dirty else "Chưa có thay đổi so với dữ liệu ban đầu."
        )

    def show_error(self, item_id, message):
        self.feedback.setStyleSheet("color: #9b1c1c;")
        self.feedback.setText(f"Mã {item_id}: {message} Dữ liệu cũ được giữ lại.")

    def show_accepted(self, item_id):
        self.feedback.setStyleSheet("")
        self.feedback.setText(f"Mã {item_id}: giá trị hợp lệ. Chưa ghi ra đĩa.")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = Window()
    window.resize(940, 390)
    window.show()
    sys.exit(app.exec())
```

### Những quyết định đáng chú ý trong mã

**Bản ghi bất biến giúp cập nhật rõ ràng.** `Item` dùng `frozen=True`. Thay vì sửa thuộc tính đang được nhiều nơi đọc, `setData()` tạo ứng viên bằng `replace()`, kiểm tra rồi thay đúng một phần tử. Mốc `_baseline` không bị sửa theo một cách vô tình vì các đối tượng cũ không bị biến đổi tại chỗ.

**Không xuất danh sách mutable ra ngoài.** View hỏi dữ liệu qua model; nó không nhận `_rows` để tự sửa. Quy ước thuộc tính riêng trong Python không phải cơ chế bảo mật, nhưng giúp giữ một điểm kiểm soát cập nhật. Lớp dịch vụ cũng nên dùng phương thức công khai thay vì sửa `_rows` trực tiếp.

**Dấu đã sửa là so sánh với mốc, không chỉ là một cờ bật một chiều.** Nếu đổi tồn của mã 1001 từ 12 thành 15 rồi đổi lại 12, trong khi các trường khác không đổi, hàng đó khớp mốc ban đầu và không còn nền vàng. Nếu hàng khác vẫn đã sửa, trạng thái chung vẫn báo có thay đổi.

**`dirtyChanged` chỉ phát khi trạng thái chung chuyển giá trị.** Sửa tiếp một hàng khi toàn bộ model đã dirty không làm signal này phát lại. Nếu cần cập nhật tổng khả dụng hoặc số hàng đã sửa sau mọi thay đổi, kết nối với một signal phù hợp như `dataChanged`, không coi `dirtyChanged` là thông báo cho từng lần sửa.

**Không lưu trữ trong `data()`.** View và proxy có thể gọi `data()` nhiều lần cho cùng một ô và nhiều role. Phương thức chỉ đọc dữ liệu hiện có, không đánh dấu đã đọc, không gọi API, không ghi log nghiệp vụ và không thay đổi trạng thái.

**Delegate hỗ trợ kiểu dữ liệu, model giữ quyền quyết định.** `QSpinBox` giới hạn số lượng theo miền chung. Quan hệ giữa tồn và giữ chỗ vẫn được kiểm tra trong `validate_item()`. Delegate đưa dữ liệu trở lại model qua `setModelData()`; cơ chế editor là phần mở rộng tiêu chuẩn của `QStyledItemDelegate`. [Tài liệu QStyledItemDelegate](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QStyledItemDelegate.html).

**Lỗi không đồng nghĩa với thay đổi dữ liệu.** Nhánh từ chối phát `editRejected` để giao diện giải thích vấn đề, nhưng không phát `dataChanged` vì dữ liệu trong model không đổi. Lần nhập hợp lệ tiếp theo thay thế thông báo lỗi; kết quả không chỉ được thể hiện bằng màu.

Mô hình này chỉ hỗ trợ tập hàng cố định và sửa ba cột. Khi thêm tính năng thêm/xóa, phải mở rộng cả cách tính baseline và hợp đồng thông báo cấu trúc, không chỉ thao tác với danh sách.

## Quan sát kết quả qua một chuỗi thao tác

Mở chương trình mới để mọi thao tác bên dưới bắt đầu từ cùng mốc:

1. **Sửa giữ chỗ của mã 1001 từ 2 thành 5, rồi nhấn Enter.** Khả dụng chuyển từ 10 thành 7, trạng thái thành “Đã sửa”, nền hàng đổi nhạt và nhãn chung báo chưa lưu. Tồn kho vẫn là 12.
2. **Thử đổi giữ chỗ của cùng mã thành 13.** Model từ chối vì 13 vượt tồn 12. Giữ chỗ vẫn là 5, khả dụng vẫn là 7. Thông báo nêu mã 1001 và lý do; không xuất hiện trạng thái trung gian khả dụng âm.
3. **Đổi giữ chỗ về 2.** Nếu chưa sửa gì khác, nền hàng và trạng thái chung trở về ban đầu. Đây không phải một thao tác lưu, chỉ là dữ liệu hiện tại đã bằng mốc trong RAM.
4. **Xóa hết tên rồi kết thúc sửa.** Model từ chối tên rỗng và giữ tên trước đó.
5. **Đổi tên thành `  Bàn phím cơ  `.** Model chấp nhận tên `Bàn phím cơ`, không giữ khoảng trắng thừa ở hai đầu.
6. **Nhấp tiêu đề Tồn để sắp xếp, sau đó sửa một hàng.** Nhãn chọn phải chỉ đúng mã. Nếu giá trị sắp xếp thay đổi, hàng có thể chuyển vị trí ngay; đó không có nghĩa là dữ liệu bị sửa nhầm.
7. **Lọc theo `Cáp`, chọn hàng còn lại.** Mã được chọn phải là 1002 mặc dù hàng đang thấy có số thứ tự đầu tiên trong proxy.
8. **Thoát và mở lại.** Dữ liệu trở về các giá trị khởi tạo vì ví dụ chưa có lưu bền vững. Không gọi kết quả của lần sửa trước là “đã lưu”.

Nếu chỉnh tên khiến hàng không còn khớp bộ lọc hiện tại, hàng có thể biến mất ngay sau khi sửa thành công. Cần giải thích hành vi này trong giao diện thực tế, ví dụ giữ một thông báo có ID thay vì chỉ báo “đã sửa hàng 1”.

## Phát thông báo vừa đủ, đúng thời điểm

Thay đổi dữ liệu Python chưa tự làm các thành phần Qt biết điều gì đã đổi. Với model tự cài đặt, sau khi chấp nhận sửa, cần phát `dataChanged` cho phạm vi và các role bị ảnh hưởng. Qt cũng có các cặp thông báo riêng cho thay đổi cấu trúc. [Tài liệu QAbstractItemModel](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QAbstractItemModel.html?highlight=headerdata).

| Loại thay đổi | Cách thông báo | Lưu ý |
|---|---|---|
| Đổi giá trị ở các ô đã tồn tại | Thay dữ liệu, rồi phát `dataChanged(topLeft, bottomRight, roles)` | Hai đầu phạm vi phải thuộc cùng một parent; role cần phản ánh đầy đủ tác động. |
| Thêm các hàng liên tiếp | `beginInsertRows(...)`, sửa kho dữ liệu, `endInsertRows()` | Gọi `begin...` trước khi thay đổi cấu trúc. |
| Xóa các hàng liên tiếp | `beginRemoveRows(...)`, sửa kho dữ liệu, `endRemoveRows()` | Không phát `dataChanged` để thay cho thông báo xóa hàng. |
| Đổi tiêu đề | Phát `headerDataChanged(...)` sau khi đổi dữ liệu tiêu đề | Không reset cả model chỉ để sửa tên một cột. |
| Thay toàn bộ tập dữ liệu | `beginResetModel()`, thay dữ liệu, `endResetModel()` | Đây là thay đổi mạnh, ảnh hưởng index và trạng thái chọn. |

Trong ví dụ, sửa `reserved` ảnh hưởng ít nhất cột Giữ chỗ, Khả dụng và Trạng thái. Nền và tooltip của cả hàng cũng có thể đổi. Vì bảng chỉ có sáu cột, phát `dataChanged` cho cả hàng cùng bốn role là một lựa chọn dễ theo dõi. Không cần phát cho toàn bộ bảng.

Ở bảng lớn hơn, có thể chia thành các vùng và role cụ thể để giảm công việc vẽ lại hoặc tính lại của proxy. Tuy nhiên, tối ưu không được bỏ sót ô dẫn xuất. Nếu chỉ thông báo ô vừa nhập mà bỏ cột Khả dụng, giao diện có thể hiển thị hai con số mâu thuẫn.

### Khi cần sửa nhiều trường cùng lúc

Giả sử tồn là 12, giữ chỗ là 10; một nghiệp vụ muốn đổi đồng thời thành tồn 8, giữ chỗ 6. Nếu gọi setter tồn 8 trước, model phải từ chối vì giữ chỗ hiện vẫn là 10. Điều đó không có nghĩa nghiệp vụ tổng thể không hợp lệ.

Hãy tạo một phương thức cập nhật bản ghi nhận cả hai giá trị, tạo ứng viên rồi kiểm tra một lần:

```python
# Phác thảo bên trong một phương thức cập nhật nguyên tử của model.
# old, new_stock, new_reserved đã được lấy từ yêu cầu cập nhật.
candidate = replace(
    old,
    stock=integer_input(new_stock),
    reserved=integer_input(new_reserved),
)
validate_item(candidate)
# Chỉ sau khi kiểm tra thành công mới thay bản ghi và phát thông báo.
```

“Nguyên tử” ở đây là không để phần còn lại của ứng dụng quan sát một bản ghi nửa cập nhật trong luồng xử lý này. Nó không thay thế transaction của cơ sở dữ liệu. Không dùng tắt signal để che hai lần gán tạm thời không hợp lệ rồi coi đó là giao dịch.

### Không reset để chữa mọi vấn đề vẽ lại

Reset sau từng lần gõ có thể làm mất vị trí chọn, đóng editor và khiến các thành phần khác phải dựng lại trạng thái. Với thay đổi một hàng, dùng thông báo một hàng. Khi thật sự tải một tập dữ liệu mới:

1. Hoàn thành bước tải và kiểm tra dữ liệu mới trước khi thay model.
2. Lưu ID đang chọn nếu muốn khôi phục lựa chọn.
3. Reset trong luồng sở hữu model với thao tác thay dữ liệu ngắn gọn.
4. Tìm lại ID trong nguồn và ánh xạ sang proxy để khôi phục lựa chọn nếu bản ghi còn hiện.

Không giữ một `QModelIndex` thông thường qua reset rồi tiếp tục dùng. `QPersistentModelIndex` có thể hỗ trợ một số thay đổi cấu trúc được model thông báo đúng, nhưng cũng không phải khóa nghiệp vụ bất biến và không sống qua một lần reset theo nghĩa giữ được định danh cũ.

## Lọc và sắp xếp mà không nhầm địa chỉ dữ liệu

Trong ứng dụng có proxy, cần luôn hỏi index đang thuộc model nào:

```text
index từ table.currentIndex()
        ↓ thuộc proxy
proxy.mapToSource(index)
        ↓ thuộc model nguồn
đọc ID / thực hiện thao tác nguồn theo hợp đồng của ứng dụng
```

Đối với hướng ngược lại, dùng `mapFromSource()`. Qt cung cấp các phép ánh xạ này cho index và cả vùng chọn. [Tài liệu QSortFilterProxyModel](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QSortFilterProxyModel.html).

Có hai đường cập nhật hợp lệ, đừng trộn chúng:

- **Đi qua proxy:** `proxy.setData(proxy_index, value, EDIT)`. Proxy chuyển đề nghị sửa xuống nguồn. Delegate trong ví dụ dùng cách này.
- **Đi vào API model nguồn:** ánh xạ index rồi gọi API nguồn, hoặc tìm bản ghi bằng ID. Thích hợp cho thao tác nghiệp vụ như mở chi tiết, xóa hoặc tạo yêu cầu lưu.

Không lấy `proxy_index.row()` để truy cập `source._rows[...]`. Sai sót này thường bị che khi bảng chưa lọc và chưa sắp xếp, rồi mới lộ ra khi sử dụng thực tế.

Khi xóa nhiều hàng được chọn, cần tránh việc xóa một hàng làm đổi số thứ tự của những hàng còn lại. Một cách thiết kế chắc chắn là chụp tập ID cần xóa, giải quyết vị trí ở model nguồn và thực hiện thông báo cấu trúc phù hợp. Không gửi số thứ tự hàng ở view sang API như thể đó là mã bản ghi.

Trong trường hợp xếp chồng nhiều proxy, mỗi lần ánh xạ chỉ đi qua một tầng tương ứng. API nhận ID ổn định thường giảm được việc truyền nhầm index giữa các tầng.

## Tách trạng thái dữ liệu, trạng thái nhập và trạng thái lưu

Không nên nén mọi thứ vào một biến `changed` duy nhất:

| Nhóm trạng thái | Ví dụ | Ai nên sở hữu? |
|---|---|---|
| Trạng thái dữ liệu | Giá trị hiện tại, bản ghi nào khác mốc đã lưu | Model hoặc lớp phiên chỉnh sửa |
| Trạng thái editor | Đang nhập dở, nội dung chưa commit, vị trí con trỏ | Editor/delegate hoặc form bản nháp |
| Trạng thái view | Lọc theo tên nào, sắp cột nào, đang chọn ID nào | View, proxy và lớp điều phối |
| Trạng thái lưu | Chưa lưu, đang lưu, lưu lỗi, xung đột phiên bản | Lớp điều phối cùng dịch vụ lưu trữ |

Trong ví dụ, màu nền và chữ “Đã sửa” nói về dữ liệu đã được model chấp nhận nhưng khác mốc ban đầu. Chúng không nói rằng người dùng đang gõ dở, cũng không nói rằng một yêu cầu lưu đang chạy.

### Một quy trình lưu dễ kiểm soát

Khi mở rộng chương trình để lưu SQLite hoặc gọi API, có thể bắt đầu bằng chính sách đơn giản: **không cho sửa trong lúc một lần lưu đang chạy**.

1. Kết thúc hoặc hủy editor đang mở theo một quy tắc rõ ràng. Không chụp dữ liệu trước khi editor commit rồi âm thầm bỏ qua ô người dùng vẫn đang nhập.
2. Lấy snapshot bất biến của các bản ghi đã được model chấp nhận.
3. Chuyển trạng thái sang đang lưu, khóa các thao tác sửa và phát sinh lưu trùng lặp. Không chỉ đổi nhãn nút; cả đường cập nhật bằng chương trình cũng cần tuân thủ chính sách này.
4. Thực hiện I/O qua dịch vụ. Việc đã gọi hàm lưu hoặc đã gửi yêu cầu chưa phải bằng chứng thành công.
5. Khi nơi lưu trữ xác nhận thành công, cập nhật mốc từ snapshot đã lưu, cập nhật role hiển thị trạng thái và mở lại chỉnh sửa.
6. Nếu thất bại, giữ dữ liệu đã sửa cùng mốc cũ, hiển thị lỗi có thể xử lý và mở lại chỉnh sửa. Không xóa dirty để làm giao diện trông sạch.

Nếu máy chủ trả dữ liệu chuẩn hóa hoặc phiên bản mới, phải có bước đối chiếu kết quả đó trước khi thiết lập mốc tiếp theo. Nếu một thao tác lưu nhiều bản ghi yêu cầu thành công toàn bộ, nơi lưu trữ cần cơ chế giao dịch tương ứng; một loạt `setData()` không cung cấp tính bền vững hay rollback của cơ sở dữ liệu.

### Nếu vẫn cho phép sửa trong lúc lưu

Cần thêm version hoặc revision cho phiên chỉnh sửa. Ví dụ gửi snapshot A ở revision 7, sau đó người dùng tạo dữ liệu B ở revision 8. Khi phản hồi cho A về, không được lấy B làm mốc “đã lưu”. Chỉ A đã được xác nhận; B vẫn khác dữ liệu đã lưu và phải còn dirty.

Lớp điều phối nên gắn phản hồi với mã yêu cầu, ID bản ghi và revision phù hợp. Phản hồi cũ của một lần tải hoặc lưu không được ghi đè phiên mới chỉ vì nó đến sau. Xung đột với phiên bản trên máy chủ cũng cần trạng thái riêng, không gộp thành lỗi nhập số.

## Tránh vòng lặp signal khi có form chi tiết

Một ứng dụng thường có bảng ở trên và form chi tiết ở dưới. Khi chọn hàng, chương trình nạp tồn kho vào một `QSpinBox`; signal `valueChanged` của spin box lại gọi setter của model. Nếu không phân biệt việc **hiển thị dữ liệu** với **người dùng đề nghị thay đổi**, chỉ chọn một hàng cũng có thể tạo cập nhật giả hoặc vòng lặp.

Có thể chặn signal của widget trong khoảng nạp giá trị bằng chương trình:

```python
from PySide6.QtCore import QSignalBlocker


def show_stock_in_form(spin_box, stock):
    with QSignalBlocker(spin_box):
        spin_box.setValue(stock)
```

Đoạn này là mẫu mở rộng cho form riêng, không cần thêm vào chương trình bảng phía trên. Khi dùng nó:

- Chỉ chặn đúng widget và đúng khoảng nạp dữ liệu.
- Đừng chặn signal của cả model để che một cập nhật thiếu thông báo.
- Đừng mong signal đã bị chặn sẽ tự phát bù sau đó. Nếu có phần giao diện khác cần cập nhật, hãy cập nhật theo luồng điều phối rõ ràng.
- Việc nạp form không được tự phát sinh thao tác lưu.

Một phương án khác là dùng form bản nháp với nút Áp dụng. Nút Áp dụng xác thực toàn bộ bản ghi ứng viên rồi cập nhật nguyên tử vào model. Cách này thuận tiện khi nhiều trường phụ thuộc nhau, thay vì cố sửa lần lượt từng ô.

## Cập nhật từ tác vụ nền mà không phá hợp đồng model

Với model gắn vào các widget GUI, thao tác thay model và phát các thông báo model phải diễn ra trong luồng GUI sở hữu nó. Worker nền có thể đọc tệp, truy vấn cơ sở dữ liệu hoặc gọi API, nhưng không trực tiếp thay `_rows`, gọi `setData()` hay thao tác `QTableView` từ luồng nền.

Một luồng dữ liệu phù hợp là:

```text
Tác vụ nền: tải dữ liệu → tạo kết quả thuần dữ liệu
                       ↓ signal/queued delivery
Luồng GUI: kiểm tra mã yêu cầu và chính sách xung đột
          → xác thực kết quả
          → cập nhật model bằng API có kiểm soát
          → Qt cập nhật view
```

Kết quả gửi qua các luồng nên được coi là bất biến; không để worker tiếp tục sửa cùng một danh sách mà GUI vừa nhận. Với Python, gửi một đối tượng qua signal không có nghĩa bạn đã có bản sao độc lập của toàn bộ đồ thị đối tượng.

Nếu đang có thay đổi chưa lưu, một lần tải lại không được tự thay toàn bộ dữ liệu cục bộ mà không có chính sách. Có thể yêu cầu lưu hoặc bỏ thay đổi trước, hợp nhất theo ID và phiên bản, hoặc giữ kết quả tải để người dùng quyết định. Tải thành công không tự tạo quyền ghi đè bản nháp của họ.

Với dữ liệu lớn, tránh truy vấn I/O trong `rowCount()` hoặc `data()`. Dùng bộ nhớ đệm, tải theo lô hoặc cơ chế nạp thêm phù hợp, rồi phát thông báo cấu trúc tại đúng thời điểm. Chỉ định dạng các giá trị đã có, vì view có thể hỏi lại cùng ô trong nhiều chu kỳ vẽ.

## Kiểm tra hành vi thay vì chỉ nhìn bảng có hiện hay không

Phần kiểm thử model có thể tách khỏi thao tác chuột. Trong bộ kiểm thử đã khởi tạo ứng dụng Qt phù hợp, các kiểm tra sau minh họa hợp đồng cần giữ. Đoạn này dùng các lớp và hằng số từ ví dụ, không phải một chương trình độc lập thứ hai:

```python
model = StockModel([Item(1001, "Bàn phím", 12, 2)])
changes = []
model.dataChanged.connect(lambda *args: changes.append(args))
reserved_index = model.index(0, 3)
available_index = model.index(0, 4)

# Sai nghiệp vụ: không đổi dữ liệu và không báo thay đổi dữ liệu giả.
assert model.setData(reserved_index, 13, EDIT) is False
assert model.data(reserved_index, EDIT) == 2
assert model.data(available_index, EDIT) == 10
assert model.is_dirty is False
assert len(changes) == 0

# Hợp lệ: cập nhật cả giá trị trực tiếp lẫn giá trị dẫn xuất.
assert model.setData(reserved_index, 5, EDIT) is True
assert model.data(available_index, EDIT) == 7
assert model.is_dirty is True
assert len(changes) == 1

# Gán lại cùng giá trị: không tạo một thay đổi mới.
assert model.setData(reserved_index, 5, EDIT) is True
assert len(changes) == 1

# Trở lại mốc ban đầu: dữ liệu không còn dirty.
assert model.setData(reserved_index, 2, EDIT) is True
assert model.is_dirty is False

# Không chỉ dựa vào giới hạn của QSpinBox.
assert model.setData(reserved_index, True, EDIT) is False
assert model.setData(reserved_index, "1.5", EDIT) is False
assert model.setData(model.index(0, 0), 9999, EDIT) is False
assert model.setData(QModelIndex(), 0, EDIT) is False
```

Cần bổ sung các ca sau khi phát triển tiếp:

- Ranh giới 0, 100.000; giữ chỗ bằng đúng tồn; tồn nhỏ hơn giữ chỗ.
- Tên chỉ có khoảng trắng, tên dài 80 và 81 ký tự; chuẩn hóa tên không tạo dirty nếu kết quả bằng tên cũ.
- Sửa sau khi lọc và sắp xếp để xác nhận đúng ID, không chỉ đúng số hàng trên màn hình.
- `dataChanged` bao phủ cột dẫn xuất cùng các role đã thay đổi; lỗi vẫn có thông báo cụ thể.
- Nhiều hàng dirty: khôi phục một hàng không làm trạng thái chung sạch khi hàng khác còn thay đổi.
- Lưu lỗi: dữ liệu cục bộ vẫn còn; phản hồi cũ không ghi đè lần sửa mới.
- Reset hoặc xóa hàng đang chọn: không truy cập index cũ, không thao tác nhầm ID.

Để kiểm tra tín hiệu có hệ thống hơn, có thể dùng các công cụ kiểm thử Qt như signal spy. Với model tự phát triển có thao tác cấu trúc phức tạp, kiểm tra cả hợp đồng index và thông báo cấu trúc, không chỉ kết quả cuối cùng trong danh sách Python.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân thường gặp | Hướng sửa |
|---|---|---|
| Dữ liệu Python đổi nhưng ô chưa đổi | Sửa trực tiếp kho dữ liệu mà không có signal phù hợp; view tiếp tục hiển thị giá trị cũ | Đưa thay đổi qua API model; với ô đã tồn tại, thay dữ liệu rồi phát `dataChanged` cho phạm vi và role bị ảnh hưởng |
| Sửa một số nhưng cột khả dụng vẫn cũ | Chỉ báo ô nhập, bỏ quên dữ liệu dẫn xuất nên bảng tự mâu thuẫn | Khi sửa tồn/giữ chỗ, đưa cả cột Khả dụng và Trạng thái vào phạm vi thông báo; ví dụ này thông báo cả hàng với bốn role |
| Bảng sắp xếp số theo thứ tự lạ | So sánh chuỗi định dạng khiến `100` có thể đứng trước `20` | Cho `EditRole` của cột số trả `int`, rồi gọi `proxy.setSortRole(EDIT)` thay vì sắp theo chuỗi `DisplayRole` |
| Chỉ sửa nhầm sau khi lọc | Dùng số hàng proxy để truy cập nguồn, tác động sai mặt hàng | Thay `source._rows[proxy_index.row()]` bằng ánh xạ `mapToSource()` khi gọi API nguồn, hoặc gửi `item_id` ổn định |
| Chọn hàng đã làm xuất hiện dấu đã sửa | Signal nạp form bị coi là thao tác người dùng, có thể gây vòng lặp | Dùng `QSignalBlocker` trên spin box đúng lúc nạp; chỉ nút Áp dụng hoặc hành động sửa thực mới gọi API cập nhật |
| Dữ liệu nhập sai vẫn lọt khi gọi bằng code | Chỉ kiểm tra trong delegate nên đường gọi trực tiếp bỏ qua ràng buộc | Trong `setData()`, chuẩn hóa và gọi `validate_item(candidate)` trước khi gán; thử cả `True`, tên rỗng và giữ chỗ vượt tồn |
| Nhấn lưu thất bại nhưng dấu đã sửa biến mất | Đánh dấu sạch lúc bắt đầu gửi yêu cầu, khiến giao diện báo sai và mất dấu việc còn phải lưu | Chỉ thay baseline bằng snapshot được nơi lưu trữ xác nhận; nhánh lỗi giữ baseline cũ và các thay đổi hiện tại |
| Dữ liệu không sai nhưng editor/selection hay nhảy mất | Reset quá rộng sau mỗi lần sửa làm mất ngữ cảnh index | Sửa một hàng thì phát `dataChanged` của hàng đó; chỉ reset khi thay tập dữ liệu và khôi phục lựa chọn theo ID nếu còn |
| Giao diện đơ khi cuộn | I/O hoặc xử lý nặng trong `data()` bị lặp ở các lần vẽ | Tải dữ liệu ở worker, nhận kết quả tại luồng GUI rồi cập nhật model; `data()` chỉ đọc và định dạng bộ nhớ hiện có |

## Bài thực hành

Mỗi bài độc lập: bắt đầu từ ví dụ gốc hoặc dữ liệu khởi tạo được ghi trong đề, không mang kết quả bài trước sang. Các dịch vụ lưu ở bài 4 là mô phỏng, không ghi vào cơ sở dữ liệu thật.

### 1. Kiểm chứng setter không làm rò dữ liệu sai

Khởi tạo `StockModel([Item(1001, "Bàn phím", 12, 2)])`. Lần lượt gửi ba giá trị tên `"  Bàn phím  "`, `"   "`, `"Bàn phím cơ"` qua `setData()` tại cột tên. Sau đó gửi `True` vào cột giữ chỗ và `9999` vào cột mã.

Đầu ra cần nộp: bảng năm dòng ghi giá trị trả về, tên còn trong model, trạng thái dirty và số lần `dataChanged` tích lũy sau từng lệnh. Nối signal để đếm; không suy kết quả chỉ từ màu nền. Mọi lần bị từ chối phải giữ nguyên dữ liệu đã được chấp nhận trước đó.

### 2. Thêm cảnh báo mức khả dụng thấp

Khởi tạo một hàng `Item(1001, "Bàn phím", 12, 2)`. Thêm cột thứ bảy chỉ đọc hiển thị “Cần chú ý” khi khả dụng nhỏ hơn 5 sản phẩm, ngược lại là “Bình thường”. Không thay đổi quy tắc `reserved <= stock` và không coi cảnh báo này là lỗi nhập. Quy định `EditRole` của cột mới trả `0` cho “Cần chú ý”, `1` cho “Bình thường”, để sắp tăng dần ưu tiên hàng cần chú ý.

Đầu ra cần nộp: phần mở rộng model và bảng kết quả khi lần lượt đặt giữ chỗ thành 7, 8, 13. Ghi rõ khả dụng, chữ cảnh báo và mã sắp xếp sau mỗi lần; lần nhập 13 phải bị từ chối. Sửa tồn hoặc giữ chỗ phải cập nhật cột cảnh báo; cảnh báo có chữ để đọc, không chỉ có màu.

### 3. Áp dụng bản nháp nhiều trường

Khởi tạo riêng `Item(1001, "Bàn phím", 12, 10)`. Thêm form chi tiết cho tên, tồn và giữ chỗ, cùng nút Áp dụng; dùng một API model nhận ID và cả ba giá trị. Cho phép áp dụng một lần thành tên `"  Bàn phím cơ  "`, tồn 8, giữ chỗ 6. Tiếp đó thử bản nháp tên `"Tên chưa hợp lệ với số lượng"`, tồn 8, giữ chỗ 9.

Đầu ra cần nộp: phương thức cập nhật nguyên tử và bảng trạng thái sau hai lần Áp dụng. Lần đầu phải lưu tên đã chuẩn hóa và khả dụng bằng 2; lần sau không được đổi bất kỳ trường nào của bản ghi thật. Model chỉ phát `dataChanged` sau khi toàn bộ ứng viên hợp lệ; form lỗi vẫn giữ bản nháp để sửa tiếp; việc chỉ chọn hàng để nạp form không tạo dirty.

### 4. Thiết kế bước lưu có thất bại

Trong một phiên mới, baseline của mã 1001 là tồn 12, giữ chỗ 2; sửa giữ chỗ thành 5 rồi lưu snapshot A. Dịch vụ mô phỏng trả lỗi sau 300 ms. Cho thử lại bằng yêu cầu B và trả thành công sau 300 ms. Cuối cùng bắt đầu yêu cầu C, hủy phiên và mở lại dữ liệu khởi tạo trước khi phản hồi C đến.

Chọn chính sách khóa chỉnh sửa trong lúc lưu hoặc cho phép sửa với revision, ghi rõ lựa chọn. Đầu ra cần nộp: bảng chuyển trạng thái chứa ID yêu cầu/phiên, dữ liệu hiện tại, baseline, dirty và trạng thái lưu tại các mốc trên. Nêu chính xác lúc nào đổi baseline và cách bỏ qua phản hồi không còn thuộc phiên hiện tại. Nếu cho phép sửa khi đang lưu, thêm lần sửa giữ chỗ thành 6 trước khi B trả về: chỉ snapshot giữ chỗ 5 được xác nhận, giá trị 6 phải còn dirty.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Khi bắt đầu, bộ đếm là 0 và model chưa dirty. Kết quả theo thứ tự:

| Giá trị gửi và cột | Trả về | Tên còn trong model | Dirty | Số `dataChanged` tích lũy |
|---|---|---|---|---|
| `"  Bàn phím  "`, tên | `True` | `Bàn phím` | `False` | 0 |
| `"   "`, tên | `False` | `Bàn phím` | `False` | 0 |
| `"Bàn phím cơ"`, tên | `True` | `Bàn phím cơ` | `True` | 1 |
| `True`, giữ chỗ | `False` | `Bàn phím cơ` | `True` | 1 |
| `9999`, mã | `False` | `Bàn phím cơ` | `True` | 1 |

Chuẩn hóa tên về giá trị cũ là lần sửa hợp lệ nhưng không tạo thay đổi. Tên rỗng, số lượng kiểu `bool` và cột chỉ đọc đều bị từ chối trước khi gán. Dirty vẫn đúng sau lỗi vì lần đổi tên trước đó còn khác baseline; lỗi không phải lệnh hoàn tác.

**Bài 2.** Giữ cột Trạng thái ở vị trí 5 và thêm Cảnh báo ở vị trí 6 của `HEADERS`. Trong `data()`, tính `available = item.stock - item.reserved`, trả chữ tương ứng cho `DisplayRole`, còn `EditRole` trả `0 if available < 5 else 1`. Với các role khác, cột mới vẫn hưởng nền/tooltip của hàng. Không thêm cột 6 vào `EDITABLE_COLUMNS`, nên cả view lẫn lời gọi `setData()` đều không sửa được nó.

| Đề nghị giữ chỗ | Kết quả | Khả dụng hiện tại | Cảnh báo | `EditRole` cảnh báo |
|---|---|---|---|---|
| 7 | Chấp nhận | 5 | Bình thường | 1 |
| 8 | Chấp nhận | 4 | Cần chú ý | 0 |
| 13 | Từ chối | 4 | Cần chú ý | 0 |

Ngưỡng là **nhỏ hơn** 5 nên đúng 5 không cảnh báo. Phạm vi `dataChanged` của ví dụ lấy cột cuối bằng `len(HEADERS) - 1`, vì vậy tự bao phủ cột mới khi sửa hợp lệ. Không đưa cảnh báo vào `Item` hay baseline vì nó được suy ra từ hai trường nguồn, tránh tạo bản sao dễ lệch nhau.

**Bài 3.** Có thể thêm phương thức sau vào `StockModel`; form chỉ truyền bản nháp khi nhấn Áp dụng:

```python
def apply_draft(self, item_id, name, stock, reserved):
    row = next(
        (i for i, item in enumerate(self._rows) if item.item_id == item_id),
        None,
    )
    if row is None:
        return False
    old = self._rows[row]
    try:
        if not isinstance(name, str):
            raise ValueError("Tên phải là văn bản.")
        candidate = replace(
            old,
            name=name.strip(),
            stock=integer_input(stock),
            reserved=integer_input(reserved),
        )
        validate_item(candidate)
    except ValueError as exc:
        self.editRejected.emit(item_id, str(exc))
        return False
    if candidate != old:
        was_dirty = self.is_dirty
        self._rows[row] = candidate
        self.dataChanged.emit(
            self.index(row, 0),
            self.index(row, len(self.HEADERS) - 1),
            [DISPLAY, EDIT, BACKGROUND, TOOLTIP],
        )
        if self.is_dirty != was_dirty:
            self.dirtyChanged.emit(self.is_dirty)
    self.editAccepted.emit(item_id)
    return True
```

Sau lần đầu, bản ghi là `(1001, "Bàn phím cơ", 8, 6)`, khả dụng 2, dirty đúng và có một `dataChanged`. Sau lần thứ hai, toàn bộ bản ghi vẫn như vậy, tổng số `dataChanged` vẫn là một, form hiển thị lỗi giữ chỗ vượt tồn và giữ bản nháp `(tên mới, 8, 9)` để sửa. Ứng viên được kiểm tra một lần nên không có trạng thái tạm `(8, 10)`; nạp form dùng `QSignalBlocker` để không gọi nhầm đường Áp dụng.

**Bài 4.** Một đáp án chọn **khóa chỉnh sửa trong lúc lưu**, kết hợp khóa phiên tăng mỗi lần mở lại dữ liệu. Tất cả dòng dưới có tồn 12; bảng chỉ ghi giữ chỗ cho ngắn:

| Mốc | Yêu cầu và phiên | Giữ chỗ hiện tại | Baseline giữ chỗ | Dirty | Trạng thái |
|---|---|---|---|---|---|
| Vừa sửa thành 5 | Chưa gửi, phiên 1 | 5 | 2 | Có | Chưa lưu |
| Gửi A | A, phiên 1 | 5 | 2 | Có | Đang lưu, khóa sửa |
| A trả lỗi | A, phiên 1 | 5 | 2 | Có | Lỗi, mở sửa/thử lại |
| Gửi B | B, phiên 1 | 5 | 2 | Có | Đang lưu, khóa sửa |
| B thành công | B, phiên 1 | 5 | 5 | Không | Đã lưu, mở sửa |
| Gửi C để kiểm tra phản hồi cũ | C, phiên 1 | 5 | 5 | Không | Đang lưu |
| Hủy phiên, mở dữ liệu khởi tạo | Không có yêu cầu hiện hành, phiên 2 | 2 | 2 | Không | Ban đầu |
| C thành công muộn | C thuộc phiên 1, bị bỏ qua | 2 | 2 | Không | Ban đầu, không đổi |

Yêu cầu C có thể dùng thao tác gửi lại snapshot để kiểm thử dịch vụ, dù ứng dụng thật thường vô hiệu hóa nút Lưu khi sạch. Lưu bộ `(session_id, request_id, snapshot)` khi gửi; chỉ xử lý phản hồi còn khớp phiên và yêu cầu hiện hành. A lỗi nên không đổi baseline; B thành công mới lấy snapshot B làm baseline và phát các role trạng thái cần thiết. Hủy phiên không có nghĩa worker chắc chắn đã dừng, vì thế vẫn cần kiểm tra khóa phiên khi C về.

Nếu chọn **cho sửa với revision**, tại thời điểm B đang lưu giữ chỗ 5, sửa tiếp thành 6 tạo revision mới. Khi B thành công, baseline giữ chỗ là 5, dữ liệu hiện tại vẫn là 6 và dirty vẫn đúng. Không gán baseline bằng dữ liệu hiện tại trong callback, vì nơi lưu trữ chưa xác nhận giá trị 6.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không nên lấy chuỗi `DisplayRole` như `"1.250"` làm giá trị đầu vào nghiệp vụ? `EditRole` giải quyết điểm nào?
2. `setData()` trả `True` nhưng không phát `dataChanged` có thể đúng trong trường hợp nào? Có được suy ra dữ liệu đã ghi xuống đĩa không?
3. Khi người dùng sửa tên khiến hàng không còn khớp bộ lọc, hàng biến mất có luôn là mất dữ liệu không? Thông báo nên gắn với gì?
4. Vì sao worker đã tải xong dữ liệu vẫn không được trực tiếp thay `_rows` của model gắn với `QTableView`? Signal giữa các luồng có tự sao chép sâu dữ liệu không?
5. Một hàng quay về baseline có đủ để phát `dirtyChanged(False)` cho toàn model không? Vì sao?
6. Thêm một hàng có thể thông báo chỉ bằng `dataChanged` không? Khi nào reset là lựa chọn phù hợp và index cũ có còn dùng được không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `DisplayRole` phục vụ người đọc, có thể chứa dấu phân nhóm, dấu thập phân theo locale hoặc đơn vị. `EditRole` trả giá trị thô theo hợp đồng, chẳng hạn số nguyên 1250 cho cột số; dùng role này tránh phải đoán và phân tích ngược định dạng hiển thị.
2. Đúng khi giá trị hợp lệ sau chuẩn hóa bằng giá trị hiện tại, như bỏ khoảng trắng quanh tên cũ. `True` chỉ xác nhận model chấp nhận đề nghị sửa; ví dụ chỉ làm việc trong RAM, nên không chứng minh lưu bền vững.
3. Không. Proxy động đánh giá lại điều kiện lọc sau thay đổi hợp lệ và có thể ẩn hàng khỏi view, trong khi model nguồn vẫn giữ bản ghi. Thông báo nên nêu ID ổn định và kết quả sửa, không dùng số hàng ở view vốn có thể đổi hoặc biến mất.
4. Model gắn GUI phải được cập nhật trong luồng GUI sở hữu nó để không đua với thao tác đọc/vẽ và hợp đồng thông báo Qt. Worker gửi kết quả thuần dữ liệu qua signal/queued delivery; gửi đối tượng Python không bảo đảm sao chép sâu, nên không tiếp tục sửa chung đối tượng đó sau khi gửi.
5. Không nếu hàng khác còn khác baseline. `is_dirty` là phép kiểm tra trên toàn bộ tập hàng, còn `dirtyChanged` chỉ phát khi kết quả chung chuyển giá trị; số lần sửa không đồng nhất với số lần chuyển trạng thái dirty.
6. Không, vì số hàng và quan hệ index đã thay đổi: phải bao việc thêm bằng `beginInsertRows()` và `endInsertRows()`. Reset phù hợp khi thật sự thay toàn bộ tập dữ liệu; index cũ bị vô hiệu hóa, kể cả persistent index, nên khôi phục lựa chọn bằng ID và tạo index mới.

</details>

## Checklist trước khi xuất bản

- [ ] Model phẳng trả 0 hàng con khi `parent` hợp lệ; index không hợp lệ được từ chối mà không truy cập danh sách sai vị trí.
- [ ] Cột mã và khả dụng không có `ItemIsEditable`; gọi trực tiếp `setData()` vào hai cột cũng trả `False`.
- [ ] Cột số trả giá trị thô kiểu `int` qua `EditRole`; thử sắp xếp 20 và 100 để loại lỗi sắp chuỗi.
- [ ] Thử tên rỗng, tên dài 80/81 ký tự, `True`, tồn 0/100.000 và giữ chỗ vượt tồn; ca sai giữ nguyên bản ghi và baseline.
- [ ] `dataChanged` bao phủ ô dẫn xuất, trạng thái, nền và tooltip bị ảnh hưởng; gán cùng giá trị không phát thay đổi giả.
- [ ] Sau lọc/sắp xếp, hành động sửa và nhãn chọn đều chỉ đúng `item_id`; đổi tên làm ẩn hàng có thông báo theo ID.
- [ ] Khôi phục một hàng về baseline không làm mất dấu dirty của hàng khác; nạp form không tạo thay đổi do signal hồi tiếp.
- [ ] Model/view chỉ được cập nhật trong luồng GUI; `data()` không thực hiện I/O và dữ liệu giao giữa các luồng không bị sửa chung.
- [ ] Quy trình lưu phân biệt đang lưu, thành công và lỗi; baseline chỉ đổi theo snapshot được xác nhận và phản hồi sai phiên bị bỏ qua.
- [ ] Thêm/xóa/reset dùng đúng cặp thông báo cấu trúc; không tái sử dụng index cũ sau reset và không báo “Đã lưu” cho ví dụ chỉ có RAM.

## Kết luận

Một bảng Qt đáng tin cậy cần có một nguồn dữ liệu có thẩm quyền, đường chỉnh sửa được kiểm soát và thông báo thay đổi đúng hợp đồng. View quyết định cách nhìn, delegate hỗ trợ nhập, model bảo vệ các bản ghi hợp lệ, còn dịch vụ lưu trữ quyết định kết quả có bền vững hay không.

Khi giữ riêng các ranh giới đó, ứng dụng Python có thể mở rộng từ bảng dữ liệu trong RAM sang cơ sở dữ liệu, API và tác vụ nền mà không phải viết lại toàn bộ quy tắc xác thực hay đánh đổi tính nhất quán của giao diện.

## Tài liệu tham khảo

- [Qt for Python: Model/View Programming](https://doc.qt.io/qtforpython-6/overviews/qtwidgets-model-view-programming.html): Tra cứu vai trò model, view, delegate, role dữ liệu và luồng chỉnh sửa trong kiến trúc model/view.
- [Qt for Python: QAbstractItemModel](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QAbstractItemModel.html): Tra cứu hợp đồng index, `dataChanged`, các cặp thông báo thay đổi cấu trúc và yêu cầu về luồng sở hữu model.
- [Qt for Python: QSortFilterProxyModel](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QSortFilterProxyModel.html): Tra cứu ánh xạ index nguồn/proxy, role sắp xếp và bộ lọc động.
- [Qt for Python: QStyledItemDelegate](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QStyledItemDelegate.html): Tra cứu cách tạo editor, nạp dữ liệu và chuyển giá trị editor trở lại model.
