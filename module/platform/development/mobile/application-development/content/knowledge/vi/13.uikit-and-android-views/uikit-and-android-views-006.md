# Phân biệt khởi tạo, cấu hình và tái sử dụng ô hiển thị

Một ứng dụng có thể hiển thị hàng nghìn phiếu kiểm kê nhưng trên màn hình điện thoại chỉ nhìn thấy vài phiếu tại mỗi thời điểm. Nếu lập trình viên tạo toàn bộ đối tượng giao diện cùng lúc, chi phí cấp phát View, dựng bố cục, giữ ảnh và phản hồi khi cuộn có thể rất lớn. Vì vậy, **UITableView/UICollectionView** của UIKit trên iOS và **RecyclerView** trong Android Views đều cung cấp cơ chế **tái sử dụng ô hiển thị**.

Cơ chế này chỉ an toàn khi phân biệt rõ ba nhiệm vụ: **khởi tạo** cấu trúc của một ô, **cấu hình** nội dung theo mục dữ liệu hiện tại và **tái sử dụng** một đối tượng ô cho mục khác sau khi dọn tác vụ/trạng thái cũ. Nếu trộn chúng, người dùng có thể nhìn thấy ảnh của phiếu A trong phiếu B, checkbox sai trạng thái, nút nhấn tác động lên mục đã cuộn khỏi màn hình hoặc kết quả mạng tới muộn ghi đè dữ liệu mới.

Bài học thuộc chương **UIKit và Android Views** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, quản lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng. Nội dung tập trung vào các danh sách theo kiểu View truyền thống để hiểu cơ chế ở mức hệ điều hành. SwiftUI và Jetpack Compose có cách khai báo/diff giao diện khác, nhưng vẫn cần ID ổn định, state đúng chủ sở hữu và xử lý tác vụ bất đồng bộ.

> **Phạm vi phiên bản:** các API như UIKit cell registration, diffable data source và AndroidX ListAdapter có yêu cầu SDK/thư viện phù hợp. Các đoạn mã là ví dụ học tập và có chỗ chỉ mô tả phần cốt lõi; cần ghép với imports, resource, target, theme và kiểm thử của dự án thực trước khi phát hành.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích tại sao **một item dữ liệu không sở hữu cố định một cell hoặc ViewHolder**.
2. Phân biệt hoạt động **create**, **configure/bind**, **reuse/recycle**, **attach/detach** và **cập nhật tại chỗ**.
3. Sử dụng các callback UIKit **init**, **dequeueReusableCell**, **cellForRowAt**, **prepareForReuse** và cell registration đúng mục đích.
4. Sử dụng **onCreateViewHolder**, **onBindViewHolder**, **onViewRecycled**, **ListAdapter/DiffUtil** trên Android.
5. Thiết kế identity theo **ID nghiệp vụ**, không giữ indexPath hoặc adapter position như định danh lâu dài.
6. Hủy hoặc bỏ qua kết quả tải ảnh đến muộn để không hiển thị dữ liệu nhầm hàng.
7. Đặt selection, trạng thái đồng bộ, dữ liệu ngoại tuyến và quyền thao tác đúng tầng kiến trúc.
8. Lập ma trận test cho cuộn nhanh, cập nhật danh sách, thay đổi theme/locale, accessibility và tái tạo màn hình.

## 2. Ba hoạt động trong vòng đời ô hiển thị

Giả sử màn hình đang có các phiếu A, B, C và người dùng cuộn xuống D. Một cell từng hiển thị A có thể được dùng lại để hiển thị D. **Item A vẫn tồn tại trong dữ liệu**; chỉ đối tượng hiển thị được chuyển sang item khác.

| Hoạt động | Câu hỏi | Công việc phù hợp | Lỗi điển hình |
|---|---|---|---|
| **Khởi tạo** | Ô được cấu thành từ những View nào? | Inflate/tạo subview, constraints, thuộc tính tĩnh, cache reference | Gắn cố định dữ liệu phiếu A vào constructor |
| **Cấu hình (bind)** | Ô đang đại diện cho item nào, hiện ra sao? | Gán text, ảnh/placeholder, style, trạng thái, nhãn trợ năng, callback theo ID | Chỉ cập nhật vài thuộc tính, để lại màu/ảnh/checkbox của item cũ |
| **Tái sử dụng (recycle)** | Cần ngừng điều gì gắn với item cũ? | Cancel request hiển thị, reset token, bỏ state tạm không thuộc model | Xóa bản ghi nghiệp vụ vì cell vừa rời màn hình |

**Attach/detach** mô tả quan hệ của View với vùng hiển thị, còn **deallocation/destruction** là lúc đối tượng không còn sống. Không nên suy diễn rằng mỗi lần một cell khuất màn hình đều lập tức bị tái chế hoặc bị hủy. Một lần đổi dữ liệu cũng có thể cập nhật cell đang hiển thị **mà không gọi callback tái sử dụng**.

### 2.1. Dữ liệu và đối tượng View độc lập

~~~mermaid
flowchart TD
    A["Repository có các item ID A, B, C, D"] --> B["Data source / Adapter"]
    B --> C["Cell X đang hiển thị A"]
    C --> D["Cuộn: cell X được cấp lại cho D"]
    B --> D
    D --> E["Bind toàn bộ thông tin D"]
    E --> F["Text, icon, trạng thái, sự kiện đều thuộc D"]
    A --> G["A vẫn tồn tại trong repository"]
~~~

Điều kiện đúng đắn là **sau bind D, ô X không còn hiển thị bất kỳ trạng thái nào không thuộc D**, dù trước đó X từng phục vụ A hay B. Callback nhấn nút phải mang ID D, không mang ID A hoặc chỉ số hàng cũ.

### 2.2. Item model độc lập với Cell

~~~text
InspectionRowModel
  id: ID nghiệp vụ ổn định
  title: "Kiểm tra bơm nước"
  location: "Khu A"
  status: pending | uploading | synced | needsAttention
  thumbnailRef: tùy chọn
~~~

Trong mô hình này, **repository/state holder** biết trạng thái của phiếu, còn cell chỉ có View và tài nguyên cần thiết để render. Nếu người dùng lọc danh sách, item không đổi ID. Nếu phiếu đã lưu ngoại tuyến, cuộn khỏi màn hình không làm mất dữ liệu.

## 3. UIKit: UITableView và chu kỳ tạo/cấu hình/tái sử dụng

**UITableView** yêu cầu data source cung cấp cell cho các hàng cần hiển thị. Nó quản lý cell theo reuse identifier hoặc registration để giảm chi phí cấp phát.

~~~text
UITableView cần hiển thị hàng ở indexPath
  |
  v
Hỏi data source: cellForRowAt hoặc cell provider
  |
  v
Dequeue cell theo identifier / registration
  |
  +-- Cell sẵn có: có thể vừa được prepareForReuse
  |
  +-- Chưa có: tạo cell từ class/nib/registration
  |
  v
Configure bằng model của item hiện tại
  |
  v
Cell hiển thị và tiếp nhận tương tác
  |
  v
Rời màn hình: có thể được giữ/cache rồi tái sử dụng
~~~

**Số lần khởi tạo không bằng số lần cấu hình**. Một instance có thể được configure nhiều lần trong quá trình cuộn, reload, thay đổi model hoặc cập nhật snapshot.

### 3.1. Các điểm móc chính

| UIKit API/callback | Vai trò | Tránh nhầm với |
|---|---|---|
| **init(style:reuseIdentifier:)** / **init(coder:)** | Tạo cấu trúc lần đầu | Bind dữ liệu của một phiếu cụ thể |
| **register(_:forCellReuseIdentifier:)** | Đăng ký class/nib cho UITableView | Tự tạo mọi row |
| **dequeueReusableCell(withIdentifier:for:)** | Lấy cell có thể dùng cho hàng hiện tại | Tạo một cell cố định cho một ID |
| **tableView(_:cellForRowAt:)** | Cung cấp cell và cấu hình item | Bảo đảm cell là instance mới |
| **prepareForReuse()** | Dọn trạng thái cũ trước khi tái sử dụng theo cơ chế UIKit | Callback bảo đảm chạy cho mọi update |
| **tableView(_:didEndDisplaying:forRowAt:)** | Ô không còn được hiển thị | Cell chắc chắn đã deinit |
| **updateConfiguration(using:)** | Cập nhật khi dùng UIKit configuration-state | Bắt buộc phải đi qua prepareForReuse |

**IndexPath** cho biết section/row hiện tại, không phải ID của phiếu. Khi insert/delete/sort/filter, indexPath của A có thể thay đổi. Với navigation, tải ảnh và request nghiệp vụ, hãy dùng ID ổn định.

### 3.2. Khởi tạo cell tùy biến chỉ tạo cấu trúc

~~~swift
import UIKit

struct InspectionItem: Identifiable, Equatable {
    let id: UUID
    let title: String
    let location: String
    let isPending: Bool
}

final class InspectionTableCell: UITableViewCell {
    static let reuseID = "InspectionTableCell"

    private let titleLabel = UILabel()
    private let locationLabel = UILabel()
    private let statusLabel = UILabel()
    private(set) var representedID: UUID?

    override init(style: UITableViewCell.CellStyle, reuseIdentifier: String?) {
        super.init(style: style, reuseIdentifier: reuseIdentifier)
        buildHierarchy()
    }

    required init?(coder: NSCoder) {
        super.init(coder: coder)
        buildHierarchy()
    }

    private func buildHierarchy() {
        titleLabel.font = .preferredFont(forTextStyle: .headline)
        locationLabel.font = .preferredFont(forTextStyle: .subheadline)
        locationLabel.textColor = .secondaryLabel
        statusLabel.font = .preferredFont(forTextStyle: .caption1)

        [titleLabel, locationLabel, statusLabel].forEach {
            $0.numberOfLines = 0
        }

        let stack = UIStackView(
            arrangedSubviews: [titleLabel, locationLabel, statusLabel]
        )
        stack.axis = .vertical
        stack.spacing = 5
        stack.translatesAutoresizingMaskIntoConstraints = false
        contentView.addSubview(stack)

        NSLayoutConstraint.activate([
            stack.topAnchor.constraint(
                equalTo: contentView.topAnchor, constant: 12
            ),
            stack.leadingAnchor.constraint(
                equalTo: contentView.leadingAnchor, constant: 16
            ),
            stack.trailingAnchor.constraint(
                equalTo: contentView.trailingAnchor, constant: -16
            ),
            stack.bottomAnchor.constraint(
                equalTo: contentView.bottomAnchor, constant: -12
            )
        ])
    }

    func configure(with item: InspectionItem) {
        representedID = item.id
        titleLabel.text = item.title
        locationLabel.text = item.location

        statusLabel.text = item.isPending
            ? "Chờ đồng bộ"
            : "Đã đồng bộ"
        statusLabel.textColor = item.isPending
            ? .systemOrange
            : .systemGreen

        accessibilityLabel = [
            item.title,
            item.location,
            statusLabel.text ?? ""
        ].joined(separator: ", ")
    }

    override func prepareForReuse() {
        super.prepareForReuse()

        representedID = nil
        titleLabel.text = nil
        locationLabel.text = nil
        statusLabel.text = nil
        statusLabel.textColor = .label
        accessibilityLabel = nil
    }
}
~~~

**buildHierarchy** chỉ chạy khi tạo cell. **configure** phải gán lại nội dung của item hiện tại. **prepareForReuse** giúp dọn trạng thái cũ, nhưng configure vẫn phải đúng nếu UIKit cập nhật cùng một cell tại chỗ mà không đi qua cleanup.

Ví dụ này chưa bản địa hóa chuỗi, chưa có ảnh và chỉ dùng cờ pending/synced; ứng dụng thật cần model trạng thái phong phú hơn, Dynamic Type và quyền truy cập thích hợp.

### 3.3. Đưa cell vào UITableViewController

~~~swift
import UIKit

final class InspectionTableController: UITableViewController {
    private var items: [InspectionItem] = []

    override func viewDidLoad() {
        super.viewDidLoad()
        tableView.register(
            InspectionTableCell.self,
            forCellReuseIdentifier: InspectionTableCell.reuseID
        )
    }

    override func tableView(
        _ tableView: UITableView,
        numberOfRowsInSection section: Int
    ) -> Int {
        items.count
    }

    override func tableView(
        _ tableView: UITableView,
        cellForRowAt indexPath: IndexPath
    ) -> UITableViewCell {
        let cell = tableView.dequeueReusableCell(
            withIdentifier: InspectionTableCell.reuseID,
            for: indexPath
        ) as! InspectionTableCell

        cell.configure(with: items[indexPath.row])
        return cell
    }
}
~~~

Đây là khung một section, chưa có phần nạp dữ liệu. Ép kiểu trong ví dụ dựa trên invariant class đã được **register đúng identifier**; nếu dự án dùng nhiều cell types, nên thiết kế registration/type handling có kiểm tra thay vì ép kiểu tùy tiện. Dữ liệu **items** phải được cập nhật nhất quán với table view trước khi UI yêu cầu hàng theo indexPath.

**Không tạo cell mới bằng tay trong cellForRowAt ở mỗi lần gọi** nếu đã có dequeue/registration. Việc đó làm mất phần lớn lợi ích recycling và tăng cấp phát/thiết lập constraint khi cuộn.

## 4. UIKit: prepareForReuse khác với configure

**prepareForReuse** thường được gọi khi UITableViewCell hoặc UICollectionViewCell được lấy lại để hiển thị item mới theo cơ chế tái sử dụng. Đây là nơi thích hợp để hủy tác vụ gắn với lần hiển thị trước và reset state không còn phù hợp.

Những việc thường nên làm:

- Hủy một Task/request tải thumbnail của item cũ nếu cell là nơi sở hữu request.
- Đặt **representedID = nil** và vô hiệu token request cũ.
- Xóa ảnh hoặc trở về placeholder để không chớp nội dung của phiếu trước.
- Dọn gesture/observer tạm có thời hạn đúng bằng cell binding nếu được đăng ký.
- Xóa nhãn trợ năng, state animation hoặc lỗi tạm không thuộc model.

Những việc không nên làm:

- Xóa item khỏi database vì cell vừa rời màn hình.
- Hủy upload/outbox của phiếu vì UI không nhìn thấy.
- Giả định prepareForReuse được gọi ở mọi lần model đổi.
- Đưa logic cấu hình item mới vào prepareForReuse; tại đây thường chưa phải nơi có đầy đủ model mới.
- Dùng cleanup thay cho **bind đầy đủ các thuộc tính**.

Một ô có thể nhận bản cập nhật **trong khi vẫn hiển thị**. Khi đó configure/updateConfiguration phải tự cập nhật mọi thuộc tính liên quan, không thể chờ cleanup để xóa dấu tích cũ.

### 4.1. Trạng thái checkbox và selection

Nếu người dùng chọn item A, cell đang hiển thị A có thể biến thành cell hiển thị B sau khi cuộn. Không được lấy trạng thái selected từ cùng View instance rồi xem đó là trạng thái của B.

~~~text
selectedItemIDs = { A, C }

Khi bind item X:
    isChecked = selectedItemIDs.contains(X.id)

Khi user nhấn checkbox X:
    cập nhật selectedItemIDs theo X.id
    cập nhật UI theo state mới
~~~

Trạng thái lựa chọn thuộc **screen state** gắn với item ID. Một số trường hợp UITableView quản lý selection, nhưng nếu selection phải tồn tại qua filter, nhiều màn hình hoặc quá trình gửi phiếu, hãy xác định rõ state holder và quy tắc khôi phục.

## 5. UIKit CellRegistration và UIContentConfiguration

API hiện đại của UITableView có thể dùng **CellRegistration** để tập trung khởi tạo/cấu hình trong handler:

~~~swift
import UIKit

final class RegistrationController: UITableViewController {
    private var items: [InspectionItem] = []

    private lazy var registration =
        UITableView.CellRegistration<UITableViewCell, InspectionItem> {
            cell, indexPath, item in

            var content = cell.defaultContentConfiguration()
            content.text = item.title
            content.secondaryText = item.location
            cell.contentConfiguration = content
            cell.accessoryType = item.isPending ? .detailButton : .none
        }

    override func tableView(
        _ tableView: UITableView,
        numberOfRowsInSection section: Int
    ) -> Int {
        items.count
    }

    override func tableView(
        _ tableView: UITableView,
        cellForRowAt indexPath: IndexPath
    ) -> UITableViewCell {
        tableView.dequeueConfiguredReusableCell(
            using: registration,
            for: indexPath,
            item: items[indexPath.row]
        )
    }
}
~~~

**Cả hai nhánh của accessoryType đều được gán**. Nếu chỉ đặt dấu hiệu khi pending mà không xóa khi synced, ô mới có thể còn accessory từ mục cũ.

**CellRegistration** mô tả cách UIKit lấy/cấu hình cell; không tự cung cấp model, không giải quyết tải ảnh đến muộn và không phải giải pháp quản lý trạng thái nghiệp vụ. Có thể dùng **UIContentConfiguration** để mô tả nội dung, cùng các cơ chế configuration state cho selected/highlight/traits. Cần hiểu rằng **updateConfiguration(using:)** hoặc configurationUpdateHandler có thể cập nhật một cell tại chỗ mà không xảy ra reuse.

### 5.1. Cập nhật trạng thái hiển thị khác cập nhật identity

Nếu phiếu A chuyển từ pending sang synced, ID A vẫn là A. UI chỉ cần cập nhật content configuration cho A, không nên tạo một item mới chỉ vì badge đổi. Cách diffing và reconfigure ở phần sau sẽ xử lý sự khác biệt này.

## 6. UICollectionViewCell và bố cục nhiều loại ô

**UICollectionView** có thể hiển thị grid ảnh, card, carousel hoặc danh sách bằng các layout khác nhau, nhưng cơ chế reuse vẫn giữ nguyên:

- Data source cung cấp item theo indexPath/identifier.
- UICollectionView dequeue cell thích hợp theo registration/reuse identifier.
- Cell được cấu hình theo dữ liệu của item hiện tại.
- Cell rời màn hình có thể được tái dùng cho item khác.
- **prepareForReuse** dọn tác vụ/state hiển thị cũ.
- Header/footer là **supplementary views** có vòng đời tái sử dụng riêng.

Ví dụ đăng ký một loại cell dạng danh sách:

~~~swift
import UIKit

struct PhotoListItem: Hashable {
    let id: UUID
    let title: String
}

let registration =
    UICollectionView.CellRegistration<UICollectionViewListCell, PhotoListItem> {
        cell, indexPath, item in

        var content = cell.defaultContentConfiguration()
        content.text = item.title
        content.image = UIImage(systemName: "photo")
        cell.contentConfiguration = content
    }
~~~

Đoạn trên mô tả registration; một dự án hoàn chỉnh còn cần UICollectionView với layout và data source gọi **dequeueConfiguredReusableCell** theo item. **UICollectionViewListCell** phù hợp một số UI dạng list, không tự thay thế mọi kiểu custom grid/cell nhiều thao tác.

Không đưa một mảng **[UICollectionViewCell]** vào data source để xem đó là dữ liệu thật của danh sách. Dữ liệu nên là **[ItemID] hoặc [ItemModel]**, còn UICollectionView cung cấp View cho những phần cần hiển thị.

## 7. Android Views: RecyclerView và ViewHolder

Trong Android, **RecyclerView.Adapter** quản lý cách tạo/bind holder, còn RecyclerView cùng layout manager/recycled pool phối hợp giữ và tái dùng các view theo loại.

~~~mermaid
flowchart TD
    A["RecyclerView cần hiển thị item"] --> B{"Có ViewHolder phù hợp?"}
    B -- "Không" --> C["onCreateViewHolder: inflate và giữ refs"]
    B -- "Có" --> D["Lấy holder từ cache/pool"]
    C --> E["onBindViewHolder: gán dữ liệu item"]
    D --> E
    E --> F["Hiển thị và tương tác"]
    F --> G["Detach/cache/recycle khi phù hợp"]
    G --> D
~~~

**onCreateViewHolder không chạy cho mỗi item**, còn **onBindViewHolder có thể chạy nhiều lần cho cùng holder**. Đừng đặt giá trị phiếu cụ thể ở constructor của ViewHolder hoặc dùng instance ViewHolder làm identity nghiệp vụ.

### 7.1. Các callback và trách nhiệm

| Callback | Vai trò | Tránh nhầm |
|---|---|---|
| **onCreateViewHolder(parent, viewType)** | Tạo View/layout và ViewHolder | Bind phiếu ở vị trí cụ thể |
| **onBindViewHolder(holder, position)** | Gán nội dung của item hiện tại | Chỉ bind các ô mới, không rebind |
| **onBindViewHolder(holder, position, payloads)** | Có thể bind từng phần khi có payload | Luôn có payload, hoặc payload thay full bind |
| **onViewRecycled(holder)** | Holder được chuẩn bị đưa vào tái chế | Bảo đảm callback ngay khi item ra khỏi màn hình |
| **onViewAttachedToWindow(holder)** | Holder gắn vào window | Tạo ID nghiệp vụ mới |
| **onViewDetachedFromWindow(holder)** | Holder tách khỏi window | Holder chắc chắn đã bị hủy |
| **getItemViewType(position)** | Phân biệt cấu trúc các loại row | Định danh một item |
| **getItemId(position)** nếu bật stable IDs | Cung cấp long ID ổn định theo quy tắc Adapter | Tự động bật DiffUtil |

**Position là vị trí hiện tại**, có thể thay đổi trong lúc Adapter nhận dữ liệu mới. Với click/delete/navigation hoặc ảnh, nên lấy ID nghiệp vụ của item, không giữ position từ một lần bind cũ.

## 8. Android: ListAdapter với create và bind độc lập

Ví dụ XML cho một ô:

~~~xml
<!-- res/layout/row_inspection.xml -->
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:orientation="vertical"
    android:padding="16dp">

    <TextView
        android:id="@+id/titleText"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:textSize="18sp" />

    <TextView
        android:id="@+id/locationText"
        android:layout_width="match_parent"
        android:layout_height="wrap_content" />

    <TextView
        android:id="@+id/statusText"
        android:layout_width="match_parent"
        android:layout_height="wrap_content" />
</LinearLayout>
~~~

Ví dụ Kotlin với AndroidX RecyclerView:

~~~kotlin
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.widget.TextView
import androidx.recyclerview.widget.DiffUtil
import androidx.recyclerview.widget.ListAdapter
import androidx.recyclerview.widget.RecyclerView

data class InspectionRowModel(
    val id: String,
    val title: String,
    val location: String,
    val pendingSync: Boolean,
)

class InspectionAdapter(
    private val onItemClick: (String) -> Unit,
) : ListAdapter<InspectionRowModel, InspectionAdapter.Holder>(DIFF) {

    class Holder(view: View) : RecyclerView.ViewHolder(view) {
        val title: TextView = view.findViewById(R.id.titleText)
        val location: TextView = view.findViewById(R.id.locationText)
        val status: TextView = view.findViewById(R.id.statusText)
    }

    override fun onCreateViewHolder(
        parent: ViewGroup,
        viewType: Int,
    ): Holder {
        val view = LayoutInflater.from(parent.context)
            .inflate(R.layout.row_inspection, parent, false)
        return Holder(view)
    }

    override fun onBindViewHolder(holder: Holder, position: Int) {
        val item = getItem(position)
        val context = holder.itemView.context

        holder.title.text = item.title
        holder.location.text = item.location
        holder.status.text = if (item.pendingSync) {
            context.getString(R.string.pending_sync)
        } else {
            context.getString(R.string.synced)
        }

        holder.itemView.setOnClickListener {
            onItemClick(item.id)
        }
    }

    override fun onViewRecycled(holder: Holder) {
        holder.itemView.setOnClickListener(null)
        holder.title.text = null
        holder.location.text = null
        holder.status.text = null
        super.onViewRecycled(holder)
    }

    companion object {
        private val DIFF =
            object : DiffUtil.ItemCallback<InspectionRowModel>() {
                override fun areItemsTheSame(
                    oldItem: InspectionRowModel,
                    newItem: InspectionRowModel,
                ): Boolean = oldItem.id == newItem.id

                override fun areContentsTheSame(
                    oldItem: InspectionRowModel,
                    newItem: InspectionRowModel,
                ): Boolean = oldItem == newItem
            }
    }
}
~~~

Đoạn mã cần layout, hai string resource **pending_sync** và **synced**, RecyclerView dependencies và code gắn Adapter/LayoutManager vào màn hình thực. Chưa có ảnh, chọn nhiều item hay xử lý tất cả trạng thái đồng bộ.

Phân biệt:

1. **onCreateViewHolder** inflate một cây View và cache các TextView.
2. **onBindViewHolder** lấy item theo vị trí hiện tại, gán lại **mọi thuộc tính**, cập nhật listener theo ID.
3. **onViewRecycled** xóa phần hiển thị tạm, không xóa phiếu khỏi DB.
4. **DiffUtil.areItemsTheSame** dựa trên ID ổn định, còn **areContentsTheSame** đánh giá nội dung hiển thị.
5. Cơ chế ListAdapter cập nhật danh sách bằng snapshot, nhưng không tự xử lý lỗi request ảnh đến muộn.

### 8.1. Gắn Adapter và đưa list mới

~~~kotlin
val adapter = InspectionAdapter { inspectionId ->
    // Điều hướng hoặc gửi action theo ID.
}

recyclerView.layoutManager = LinearLayoutManager(requireContext())
recyclerView.adapter = adapter

// Sau khi repository phát snapshot danh sách:
adapter.submitList(newItems)
~~~

Đoạn này là khung dùng trong Fragment có recyclerView, newItems và các imports phù hợp. Đừng sửa trực tiếp các phần tử của danh sách cũ sau khi đã submit rồi mong DiffUtil tự nhận ra mọi thay đổi. Ưu tiên model bất biến và danh sách snapshot mới.

### 8.2. Listener được tạo khi nào?

Với một click đơn giản, việc thiết lập listener mới khi bind như trên là hợp lệ. Một hướng khác là gắn listener một lần vào ViewHolder và khi click đọc **bindingAdapterPosition**, kiểm tra **RecyclerView.NO_POSITION**, sau đó đọc item hiện tại từ Adapter. Đừng cache **position** từ onCreateViewHolder hoặc dùng capturedPosition ở một callback bất đồng bộ dài hạn; insert/filter có thể làm chỉ số cũ trỏ sang item khác.

## 9. So sánh UIKit và RecyclerView

| Câu hỏi | UIKit UITableView/UICollectionView | Android RecyclerView |
|---|---|---|
| Ai quản lý dữ liệu cho cell? | UITableView/UICollectionView data source hoặc diffable data source | RecyclerView.Adapter/ListAdapter |
| Khởi tạo View | initializer/nib/cell registration khi cần | onCreateViewHolder |
| Lấy View đã có | dequeueReusableCell hoặc dequeueConfiguredReusableCell | RecyclerView cache/recycled pool |
| Cấu hình item hiện tại | cellForRowAt/cell provider/registration handler/configuration update | onBindViewHolder |
| Dọn state cũ khi reuse | prepareForReuse | onViewRecycled và callback lifecycle phù hợp |
| Item identity | ID model, diffable item identifier | ID model và DiffUtil.areItemsTheSame |
| Vị trí hiện tại | IndexPath | Adapter position |
| Cập nhật list | reload/batch updates/diffable snapshots | notify methods/DiffUtil/ListAdapter |
| Trạng thái ngoài màn hình | Model/repository/screen state | Model/repository/ViewModel/screen state |
| Async image | Cancel/token/representedID/MainActor | Cancel job/token/representedID/main thread |

**Không có callback tương đương 1:1 ở mọi thời điểm.** Ví dụ UIKit prepareForReuse không đồng nghĩa Android onViewDetachedFromWindow; RecyclerView onViewRecycled cũng không được gọi ở mọi lần holder bị khuất. Hãy thiết kế từ yêu cầu đúng đắn của **bind** và vòng đời tác vụ, không cố ép một sơ đồ callback cứng cho cả hai nền tảng.

## 10. ID nghiệp vụ khác IndexPath và adapter position

Một trong những sai lầm dễ gây hậu quả nhất là dùng vị trí của item như định danh:

~~~text
T0: danh sách [A, B, C, D]
    A ở vị trí 0, C ở vị trí 2

T1: người dùng bật bộ lọc
    danh sách mới [C, A]
    C ở vị trí 0, A ở vị trí 1

T2: callback tải ảnh cũ nói "vị trí 2 đã có ảnh"
    nhưng vị trí 2 không còn tồn tại
~~~

Nếu callback truy cập item theo vị trí cũ có thể xảy ra sai hàng, lỗi index hoặc thao tác xóa nhầm. **ID phiếu** cần giữ ổn định qua sort, filter và paging.

| Định danh | Tính ổn định | Nên dùng cho |
|---|---|---|
| **ID của item trong repository** | Ổn định theo hợp đồng nghiệp vụ | Navigation, selection, image cache key, retry, delete |
| **UIKit IndexPath** | Có thể đổi sau list update | Xác định item tại thời điểm callback data source |
| **RecyclerView adapter position** | Có thể đổi hoặc trở thành NO_POSITION | Truy cập item hiện tại khi kiểm tra hợp lệ |
| **Cell/ViewHolder object** | Có thể được bind cho ID khác | Giữ View refs, không thay item identity |
| **Reuse identifier/viewType** | Ổn định theo kiểu cấu trúc UI | Chọn loại View tương thích, không chỉ ra bản ghi cụ thể |

### 10.1. Selection theo ID

Nếu người dùng chọn item A, rồi cuộn ra khỏi vùng hiển thị, selection phải được giữ bởi model hoặc state holder:

~~~text
Screen state:
  selectedIDs = { "A", "C" }

Mỗi lần bind item X:
  showSelected = selectedIDs.contains(X.id)

Khi user nhấn X:
  cập nhật selectedIDs cho X.id
  phát lại screen state
~~~

Không lưu checkbox đang tick chỉ trong holder. Nếu holder dùng cho B sau A, B không được tự tick. Nếu A trở lại màn hình, nó phải được tick lại từ state đúng.

### 10.2. ID của row và ID của lần request khác nhau

Đôi khi cùng một item A có thể tải thumbnail nhiều lần sau khi file ảnh được thay thế. **ID phiếu A** vẫn giữ nguyên, nhưng **thumbnail revision hoặc URL/cache key** có thể đổi. Một kết quả cũ của A cũng không được ghi đè ảnh mới của A, dù representedID vẫn là A. Với tình huống này cần kiểm thêm **request token/thumbnail version**, không chỉ ID item.

### 10.3. Listener click theo ID

Ví dụ UIKit với UITableView:

~~~swift
override func tableView(
    _ tableView: UITableView,
    didSelectRowAt indexPath: IndexPath
) {
    let selectedItem = items[indexPath.row]
    openInspection(id: selectedItem.id)
}
~~~

Đoạn này giả định controller có items đồng bộ với số row và phương thức openInspection(id:). Khi dùng diffable data source, có thể lấy item identifier từ data source theo indexPath. Không giữ IndexPath để tra lại sau vài giây trong một callback bất đồng bộ.

Ví dụ Android:

~~~kotlin
val item = getItem(position)
holder.itemView.setOnClickListener {
    onItemClick(item.id)
}
~~~

Closure sử dụng ID đã bind. Nếu thiết kế listener đọc position ngay khi click, phải kiểm **bindingAdapterPosition != RecyclerView.NO_POSITION** rồi truy vấn item hiện tại; không giữ capturedPosition từ quá khứ.

## 11. Diffing: cập nhật item mà không phá hủy identity

Khi có một bản cập nhật từ repository, danh sách có thể thay đổi thứ tự, nội dung, số mục hoặc trạng thái. **Diffing** giúp data source xác định những item nào đã thêm, xóa, di chuyển hoặc đổi nội dung, giảm nhu cầu reload mọi hàng.

### 11.1. Android DiffUtil và ListAdapter

Với hai model:

~~~text
Old: Inspection(id=A, title="Kiểm tra máy bơm", status=pending)
New: Inspection(id=A, title="Kiểm tra máy bơm", status=synced)
~~~

So sánh đúng:

~~~text
areItemsTheSame(old, new) == true
areContentsTheSame(old, new) == false
~~~

Vì vẫn là A, nhưng nội dung hiển thị đã đổi. Trong ví dụ Kotlin ở trên:

~~~kotlin
override fun areItemsTheSame(
    oldItem: InspectionRowModel,
    newItem: InspectionRowModel,
): Boolean = oldItem.id == newItem.id

override fun areContentsTheSame(
    oldItem: InspectionRowModel,
    newItem: InspectionRowModel,
): Boolean = oldItem == newItem
~~~

Hai phương thức phải tương ứng với **ngữ nghĩa nghiệp vụ và các thuộc tính ảnh hưởng UI**. Nếu areContentsTheSame trả về true khi badge đã đổi, RecyclerView có thể không cần bind lại item đó và người dùng thấy trạng thái cũ.

**ListAdapter.submitList** nhận snapshot danh sách mới; đừng thay đổi trực tiếp các object trong danh sách cũ rồi mong DiffUtil phát hiện đầy đủ khác biệt. Ưu tiên model không mutable và list được tạo mới khi state thay đổi.

### 11.2. Stable IDs của RecyclerView không phải DiffUtil

Adapter có thể bật cơ chế **setHasStableIds(true)** và định nghĩa **getItemId(position)** trả về một Long ID duy nhất, ổn định. Đó là một tính năng riêng của RecyclerView, không đồng nghĩa DiffUtil tự có hoặc có cùng cách nhận diện.

Không viết:

~~~kotlin
// Không đúng khi danh sách có thể sort, filter, insert hoặc delete:
override fun getItemId(position: Int): Long = position.toLong()
~~~

Số position không phải identity của phiếu. Nếu không có Long ID ổn định, nhiều màn hình vẫn vận hành tốt với ListAdapter + DiffUtil dựa trên string/UUID ID của model. Chỉ bật stable IDs khi thật sự có chiến lược ánh xạ ổn định, độc nhất và phù hợp.

### 11.3. UIKit diffable data source

UIKit có **UITableViewDiffableDataSource** và **UICollectionViewDiffableDataSource**. Một mô hình tốt là để snapshot chứa **ID ổn định**, còn model thực ở một store có thể tra theo ID.

~~~swift
import UIKit

enum InspectionSection: Hashable {
    case main
}

// Giả định dataSource đã tạo và cell provider có thể tra model theo UUID.
func displayIDs(
    _ ids: [UUID],
    on dataSource: UITableViewDiffableDataSource<InspectionSection, UUID>
) {
    var snapshot = NSDiffableDataSourceSnapshot<InspectionSection, UUID>()
    snapshot.appendSections([.main])
    snapshot.appendItems(ids, toSection: .main)
    dataSource.apply(snapshot, animatingDifferences: true)
}
~~~

Ví dụ chỉ cho thấy cấu trúc snapshot. Một controller hoàn chỉnh phải tạo UITableView, dataSource, cell provider, model store, state và xử lý sự kiện. **Không đưa cell objects vào snapshot**.

Nếu ID A giữ nguyên nhưng title/status đổi, snapshot ID có thể vẫn giống trước. Khi cần cell được cấu hình lại, dùng API **reconfigureItems** trên những bản iOS hỗ trợ, hoặc **reloadItems** theo khả năng tương ứng, thay vì giả định apply một snapshot cùng ID luôn làm content mới xuất hiện.

### 11.4. Không biến trường hay đổi thành identity

Nếu UIKit diffable item identifier là một struct Hashable có title/status tham gia hash, khi title đổi hệ thống có thể xem như item cũ biến mất, item mới xuất hiện. Thiết kế tốt thường tách:

~~~text
ItemIdentity: UUID cố định
ItemContent: title, location, status, thumbnail revision, flags
~~~

Nếu vẫn dùng toàn bộ model làm identifier, cần thiết kế Hashable/Equatable nhất quán với quy tắc data source, tránh coi mọi chỉnh sửa text là một ID mới.

### 11.5. Partial bind không thay full bind

RecyclerView có biến thể **onBindViewHolder(holder, position, payloads)** để chỉ cập nhật một vài thuộc tính khi nhận payload. UIKit có các đường configuration update/reconfigure tương ứng tùy API. Chỉ tối ưu khi biết rõ các thuộc tính đã đổi. Nếu holder/cell vừa được tạo, chưa có dữ liệu hoặc payload trống, cần **full bind** đầy đủ. Tối ưu sớm bằng partial updates dễ gây lỗi badge, image và accessibility vẫn chứa giá trị cũ.

## 12. Tải ảnh bất đồng bộ: trường hợp nguy hiểm nhất của reuse

Giả sử ảnh A mất 800 ms để tải. Người dùng cuộn trong 300 ms và cell X chuyển từ A sang B. Ở 800 ms, callback ảnh A tới và code ngây thơ gán vào imageView của X. Kết quả là **B hiển thị ảnh A**.

~~~mermaid
sequenceDiagram
    participant S as Data source
    participant C as Cell X
    participant L as Image loader
    S->>C: Bind item A
    C->>L: Load thumbnail A
    Note over C: Cuộn: cell X sẽ hiển thị B
    S->>C: Bind item B và đổi representedID
    C->>L: Load thumbnail B hoặc đặt placeholder
    L-->>C: Kết quả A tới muộn
    Note over C: Không khớp ID/token -> bỏ kết quả A
    L-->>C: Kết quả B
    Note over C: Chỉ gán nếu cell vẫn đang hiển thị B
~~~

### 12.1. Quy tắc an toàn trong bind

1. Cancel hoặc invalidate request cũ theo lifecycle phù hợp.
2. Ghi **representedID** của item mới.
3. **Luôn** reset image thành placeholder/nil trước khi bắt đầu tải.
4. Nếu item không có ảnh, dừng tại placeholder hợp lệ; không giữ ảnh cũ.
5. Bắt đầu request theo thumbnail ID và revision/cache key hiện tại.
6. Khi callback về, kiểm tra cancellation, representedID **và** token/revision khi cần.
7. Chỉ cập nhật UIImageView/ImageView trên main actor/UI thread.
8. Khi recycle/detach hoặc screen kết thúc, hủy công việc chỉ phục vụ render; dữ liệu nghiệp vụ vẫn tồn tại.

### 12.2. Ví dụ Swift quản lý Task theo cell

~~~swift
import UIKit

@MainActor
final class InspectionPhotoCell: UITableViewCell {
    private let thumbnail = UIImageView()
    private var representedID: UUID?
    private var thumbnailTask: Task<Void, Never>?
    private var thumbnailVersion: String?

    func configure(
        id: UUID,
        version: String?,
        url: URL?,
        loadImage: @escaping (URL) async throws -> UIImage
    ) {
        thumbnailTask?.cancel()
        thumbnailTask = nil

        representedID = id
        thumbnailVersion = version
        thumbnail.image = UIImage(systemName: "photo")

        guard let url else { return }

        thumbnailTask = Task { [weak self] in
            guard let image = try? await loadImage(url) else {
                return
            }
            guard !Task.isCancelled else { return }
            guard self?.representedID == id else { return }
            guard self?.thumbnailVersion == version else { return }

            self?.thumbnail.image = image
        }
    }

    override func prepareForReuse() {
        super.prepareForReuse()
        thumbnailTask?.cancel()
        thumbnailTask = nil
        representedID = nil
        thumbnailVersion = nil
        thumbnail.image = nil
    }
}
~~~

Ví dụ tập trung vào token, ID và cancellation. Để chạy độc lập phải **đưa thumbnail vào contentView, thiết lập constraints/contentMode**, tích hợp image loader/cache phù hợp, xử lý lỗi tải ảnh và đảm bảo phiên bản Swift/Swift Concurrency có đường actor isolation đúng. Callback loadImage phải tuân thủ cancellation khi có thể; kiểm tra ID vẫn cần vì cancellation không phải lúc nào cũng ngăn callback đã xếp hàng.

### 12.3. Ví dụ Android quản lý Job theo ViewHolder

Ý tưởng holder có công việc riêng chỉ cho thumbnail đang hiển thị:

~~~kotlin
class PhotoHolder(
    itemView: View,
    val imageView: ImageView,
) : RecyclerView.ViewHolder(itemView) {
    var representedId: String? = null
    var imageJob: Job? = null

    fun resetImage() {
        imageJob?.cancel()
        imageJob = null
        representedId = null
        imageView.setImageDrawable(null)
    }
}
~~~

Khi bind theo model:

~~~kotlin
holder.imageJob?.cancel()
holder.representedId = item.id
holder.imageView.setImageResource(R.drawable.ic_placeholder)

holder.imageJob = uiScope.launch {
    try {
        val bitmap = imageRepository.loadThumbnail(item.thumbnailId)
        if (isActive && holder.representedId == item.id) {
            holder.imageView.setImageBitmap(bitmap)
        }
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (error: Exception) {
        // Trạng thái lỗi riêng, chỉ bind nếu holder vẫn là item này.
    }
}

// Trong onViewRecycled: holder.resetImage()
~~~

Đây là **mã minh họa đặt vào Adapter/Holder**, không phải class biên dịch độc lập: dự án phải có **uiScope**, **imageRepository**, resource placeholder, imports và imageView thực. Với ảnh có revision, kiểm thêm version/token để chặn kết quả cũ của cùng item. Chọn scope được quản lý theo vòng đời và hủy đúng khi màn hình không còn; đừng tạo CoroutineScope tùy tiện ở mỗi lần bind rồi bỏ mặc.

### 12.4. Cache và resize không nên ở cell

Cell nên yêu cầu một thumbnail theo ID/cache key và nhận kết quả. Dịch vụ ảnh hoặc repository giải quyết resize, memory/disk cache, dedupe request và invalidation. Nếu decode toàn bộ ảnh camera vài megapixel cho từng row, dù recycler hoạt động đúng, cuộn vẫn có thể giật hoặc thiếu RAM.

**Identity ảnh** không nên là số hàng hoặc địa chỉ của cell instance. Khi ảnh phiếu A đổi, key cache cần tính tới version/etag/file revision để không hiển thị ảnh cũ.

## 13. Full bind phải độc lập với item cũ

Quy tắc kiểm tra:

> Nếu holder hoặc cell vừa hiển thị một item bất kỳ, sau một lần bind đầy đủ nó phải thể hiện **đúng và chỉ đúng** trạng thái của item mới.

| Thuộc tính | Lỗi khi reuse | Biện pháp |
|---|---|---|
| Ảnh | Item không có ảnh vẫn hiện ảnh cũ | Set placeholder hoặc nil mỗi lần bind |
| Text | Tên A vẫn còn ở B | Gán lại title/subtitle kể cả khi rỗng |
| Badge | B synced vẫn có badge lỗi đỏ | Gán màu, nhãn, icon theo status B |
| isHidden/visibility | Nút Retry của A còn ở B | Xác định visible/hidden ở mọi nhánh |
| Enabled | B bị disabled vì A thiếu quyền | Bind enabled theo B và người dùng hiện tại |
| Checkbox | B tự tick khi A được chọn | Bind checked từ selectedIDs của screen state |
| Progress | Spinner cũ không dừng | Dựa trên status thật và reset animation |
| Listener | Nút B gọi action cho A | Listener nhận ID của item mới |
| Accessibility | VoiceOver/TalkBack đọc tên cũ | Cập nhật label, value, traits, description |
| Animation | Hàng mới còn hiệu ứng của hàng cũ | Reset hoặc cấu hình animation theo item |

### 13.1. Tại sao cleanup không thay việc bind đủ?

Một cell đang hiển thị có thể được cấu hình lại tại chỗ khi model cập nhật, **không hề gọi prepareForReuse/onViewRecycled**. Nếu code chỉ xóa badge trong cleanup, một lần reconfigure từ pending sang synced có thể vẫn giữ badge pending. Do đó **full bind là invariant chính**, còn cleanup là lớp bảo vệ và quản lý tài nguyên.

### 13.2. State UI không phải trạng thái nghiệp vụ

Màu xanh của badge không chứng minh server đã xác nhận đồng bộ. Nguồn sự thật là repository và hợp đồng API. Khi user bấm Retry hoặc Delete, cell/holder chỉ phát **action(itemID)**; tầng nghiệp vụ kiểm tra quyền, kết quả bền vững và trạng thái lỗi.

## 14. Tương tác, listener và quyền truy cập

### 14.1. Cell click chuyển action theo ID

**UIKit**: lấy identifier cho indexPath hiện tại rồi mở màn hình bằng ID. Với diffable data source, lấy identifier từ data source, không dựa vào mảng đã lỗi thời. Với callback chạy sau thao tác bất đồng bộ, chụp ID **tại thời điểm người dùng tương tác**.

**Android**: click closure có thể lấy itemID được bind hiện tại hoặc tra bindingAdapterPosition hợp lệ tại thời điểm click. Tránh:

~~~kotlin
// Sai nếu list đã được insert/delete/filter trước lúc click:
val oldPosition = position
holder.itemView.setOnClickListener {
    deleteAt(oldPosition)
}
~~~

Đúng theo hợp đồng:

~~~kotlin
val item = getItem(position)
holder.itemView.setOnClickListener {
    onDeleteRequested(item.id)
}
~~~

Tầng dữ liệu cần xác minh quyền xóa và xử lý thất bại. Đừng xóa phiếu trong Adapter như một hệ quả ngầm của onViewRecycled.

### 14.2. Tránh listener/observer bị tích lũy

Nếu mỗi lần onBind thêm một observer toàn cục, animation listener hoặc callback vào một service dài hạn mà không dọn, một cell có thể xử lý cùng event nhiều lần sau vài lần cuộn. Nên:

- Gắn listener tĩnh ở khâu create khi không phụ thuộc item, rồi tra item hiện tại an toàn.
- Hoặc thay thế listener đúng một lần ở mỗi bind.
- Hủy subscription/task gắn với một lần bind khi item đổi.
- Dọn observer theo lifecycle của ViewController/Fragment/Adapter khi cần.

**Không coi cell ra khỏi màn hình là kết thúc dữ liệu nghiệp vụ**. Chỉ dừng tài nguyên phục vụ hiển thị, không tự hủy outbox upload đã được xếp lịch.

### 14.3. Swipe để xóa hoặc đổi trạng thái

Với swipe actions trên UIKit hoặc ItemTouchHelper trong Android, hành động cần dùng ID ổn định. Nếu UI xóa hàng tạm trước khi database xác nhận, thiết kế phải có rollback/reconciliation hoặc trạng thái lỗi rõ ràng. Việc chuyển vị trí hàng không cho phép thao tác xóa dựa trên một index đã được capture quá lâu.

## 15. Vòng đời màn hình và lưu trữ ngoại tuyến

**Tái sử dụng View** không phải **khôi phục phiên ứng dụng**.

Trên iOS, app có thể mất tiến trình và UI/cell trong RAM biến mất; route/ID và dữ liệu đã lưu cần được lấy lại từ persistence. Trên Android, Activity/Fragment có thể recreate do configuration change; ViewHolder không phải nơi giữ nháp quan trọng. Với cả hai nền tảng:

- **UI state** như scroll/selection có thể được lưu bằng cơ chế screen state phù hợp.
- **Dữ liệu phiếu đã commit** phải ở database/file bền vững.
- **Outbox** phải sống qua vòng đời View/Activity/scene.
- **Công việc nền** theo WorkManager hoặc cơ chế iOS phù hợp không phụ thuộc ô còn nhìn thấy.
- **Quyền/capability** được xác minh ở tầng thao tác, không suy từ màu nút được reuse.

Ví dụ:

~~~text
Repository:
  60 phiếu đã lưu cục bộ
  12 phiếu có outbox pending

UITableView/RecyclerView:
  Có thể chỉ có 8-15 cell/ViewHolder được dùng để hiện viewport

Khi người dùng cuộn:
  60 phiếu và 12 công việc pending vẫn còn nguyên
  Cell/ViewHolder chỉ được bind sang ID khác
~~~

Nếu một phiếu được đồng bộ khi ngoài màn hình, repository cập nhật state. Khi UI nhận model/snapshot mới hoặc hàng đó được hiển thị lại, trạng thái **synced** phải được bind chính xác; không cần giữ riêng một cell cho phiếu đó.

### 15.1. Android configuration change

Khi Activity/Fragment tái tạo, Adapter/View có thể được tạo lại. Nếu danh sách nạp bất đồng bộ, cần có chính sách khôi phục scroll phù hợp; **RecyclerView.Adapter.StateRestorationPolicy** có thể giúp trì hoãn restore khi dữ liệu chưa sẵn sàng. Tuy vậy, nó không thay thế ViewModel/repository và không làm dữ liệu nghiệp vụ sống qua process death.

### 15.2. iOS trait/size thay đổi

Khi iPhone/iPad đổi kích thước cửa sổ, cỡ chữ, dark mode hoặc locale, cell có thể được đo/cấu hình lại. UIKit content configuration và Auto Layout cần đáp ứng Dynamic Type, self-sizing, vùng chạm và độ tương phản. Không gắn chiều cao cell cứng chỉ dựa vào một title ngắn đầu tiên rồi giả định mọi item và mọi ngôn ngữ đều vừa.

## 16. Tối ưu hiệu năng mà không đánh đổi tính đúng

| Dấu hiệu | Khả năng nguyên nhân | Cách tiếp cận |
|---|---|---|
| Cuộn giật | Inflate lại trong bind, decode ảnh lớn, layout phức tạp | Tách create/bind, dùng thumbnail, đo frame time |
| RAM tăng sau nhiều lần cuộn | Task/observer giữ cell, cache không giới hạn | Kiểm tra memory graph/heap, cancel và đặt cache policy |
| Ảnh lẫn hàng | Callback ảnh không kiểm ID/token | Log request ID và representedID, test callback muộn |
| Hàng nhảy vị trí | Item ID không ổn định, diff sai | Đối chiếu diffable/DiffUtil, kiểm immutable list |
| Click nhầm sau filter | IndexPath/position cũ được capture | Chuyển action theo itemID |
| Badge màu sai | Full bind bỏ sót một nhánh | Bind rõ ràng mọi trạng thái |
| Text bị cắt | Chiều cao cố định, font scale/locale khác | Dynamic Type, Auto Layout, wrap và test |
| Nút không phản hồi sau reorder | Listener cũ hoặc NO_POSITION | Test với insert/delete và kiểm vị trí hợp lệ |

### 16.1. Không dựng lại cả view tree mỗi lần bind

Trong UIKit, nếu configure xóa mọi subview rồi add lại với constraints mới cho mỗi lần scroll, chương trình mất nhiều lợi ích của reusable cell. Trên Android, nếu onBindViewHolder inflate layout mới và thay cây View, recycling trở nên tốn kém.

Đường phù hợp:

~~~text
Create once:
  dựng subviews, Auto Layout/layout params, view references

Bind many times:
  gán text, placeholder, status, listener, accessibility

Recycle / invalidation:
  cancel request thuộc item cũ, reset token/tác vụ tạm
~~~

### 16.2. Nhiều loại cell/viewType khi cấu trúc khác thật

Danh sách có row phiếu, row thông báo offline, row nhóm và row lỗi có thể cần các loại cell riêng. Dùng reuse identifiers/cell registrations hoặc getItemViewType hợp lý để các cấu trúc tái sử dụng đúng nhóm. Không tạo viewType riêng cho mọi **ID phiếu**, vì như vậy giảm hiệu quả pooling và trộn khái niệm loại layout với item identity.

### 16.3. Recycling khác paging

RecyclerView/UITableView chỉ hạn chế số đối tượng **View** cần tạo, không tự phân trang toàn bộ dữ liệu từ server. Với hàng chục nghìn bản ghi và ảnh, còn cần paging, cache, query đúng index, tải thumbnail theo viewport và giới hạn tác vụ phù hợp.

## 17. Accessibility và bản địa hóa qua nhiều lần reuse

Vì một cell có thể chuyển từ A sang B, accessibility cũng phải cập nhật như text/ảnh.

**UIKit:**

- Xác minh accessibilityLabel, accessibilityValue, accessibilityHint, traits theo item.
- Khi dùng defaultContentConfiguration, kiểm tra hành vi VoiceOver trước khi tự ghi đè mọi nhãn.
- Dùng Dynamic Type, labels nhiều dòng và self-sizing khi cần.
- Trạng thái không dựa độc nhất vào màu; có text/icon tương ứng.

**Android:**

- Bind contentDescription, stateDescription, checked/selected theo model hiện tại.
- Kiểm tra TalkBack sau khi holder hiển thị item khác.
- Dùng string resources, font scale, layout direction và vùng chạm hợp lý.
- Với nhiều button trong một row, từng nút cần nhãn và ý nghĩa thao tác rõ.

### 17.1. Test sau khi đổi locale và dark mode

Thay tiếng Anh bằng tiếng Việt có thể làm nhãn dài hơn; dark mode có thể đổi màu và icon. Một hàng đã qua nhiều lượt recycle phải hiển thị đầy đủ chuỗi/màu **theo configuration hiện tại**, không chỉ theo cấu hình lúc create. Với dữ liệu nhạy cảm, màn hình cũng cần cập nhật quyền/trạng thái đăng nhập khi người dùng đổi tài khoản, không hiển thị row đã cache từ tài khoản cũ.

## 18. Ma trận kiểm thử bắt lỗi reuse

Một lần mở danh sách và nhìn các hàng đầu tiên không đủ để phát hiện phần lớn lỗi.

| Kịch bản | Thiết lập | Kỳ vọng |
|---|---|---|
| **Cuộn nhanh lên/xuống** | 200 item, text/ảnh/status khác nhau | Không lẫn dữ liệu item cũ |
| **Item không có ảnh** | A có ảnh, B không ảnh | B hiện placeholder, không hiện ảnh A |
| **Callback tải ảnh muộn** | A tải chậm, cell đã hiển thị B | Kết quả A không được gán cho B |
| **Ảnh đổi revision** | A có thumbnail mới nhưng cùng ID A | Kết quả ảnh A phiên bản cũ không ghi đè bản mới |
| **Update khi offscreen** | A pending → synced lúc không hiển thị | Quay lại thấy synced |
| **Filter và sort** | Danh sách reorder liên tục | Click mở đúng ID, không dùng vị trí cũ |
| **Insert/delete ở đầu list** | Đang cuộn giữa danh sách | Không index lỗi, không nhầm item |
| **Chọn nhiều mục** | Chọn A/C rồi cuộn tới B | B không tự tick, A/C vẫn được chọn |
| **Payload/reconfigure** | Chỉ badge đổi, cell không recycle | Badge đổi và nhãn trợ năng cập nhật |
| **Dark mode / Dynamic Type** | Đổi theme/cỡ chữ | Không cắt chữ, màu/icon phù hợp |
| **Đổi ngôn ngữ** | English ↔ Vietnamese | Nhãn status và accessibility mới chính xác |
| **Offline và đồng bộ** | Phiếu cục bộ đang pending | Recycle không mất phiếu/outbox |
| **Screen recreation** | Android xoay máy; iOS tạo lại scene/view | UI dựng từ state/model, không phụ thuộc holder cũ |
| **VoiceOver/TalkBack** | Cuộn tới các hàng reuse | Đọc đúng title, status, hành động |
| **Thiết bị cấu hình thấp** | Danh sách dài, ảnh lớn | Không tăng RAM vô hạn, không giật nghiêm trọng |

### 18.1. Mẫu ca kiểm thử cụ thể

~~~text
Test ID       : REUSE-IMAGE-01
Build         : Ứng dụng thử nghiệm, Android hoặc iOS
Data          : A có ảnh đỏ, B không ảnh, C có ảnh xanh
Action        : Bắt đầu tải ảnh A, cuộn khiến ô A được dùng cho B
                Sau đó cho callback ảnh A hoàn tất
Expected      : B vẫn không có ảnh; callback ảnh A bị bỏ qua
                Tap vào B mở đúng ID B
                Accessibility của B không đọc nội dung A
Observed      : [Điền sau khi chạy]
Evidence      : [Ảnh/trace dùng dữ liệu mẫu, không chứa thông tin nhạy cảm]
~~~

Một test đúng nên kiểm cả **view**, **ID trong callback** và **nguồn dữ liệu**, không chỉ so screenshot. Có thể dùng fake image loader cho phép điều khiển thứ tự hoàn thành của A/B để tái hiện lỗi có chủ đích.

### 18.2. Unit test về diffing

~~~text
Old = Item(id=A, title="Kiểm tra", status=pending)
New = Item(id=A, title="Kiểm tra", status=synced)

areItemsTheSame(Old, New)      -> true
areContentsTheSame(Old, New)   -> false
~~~

Các test tương tự cần xác nhận insert/delete/reorder không làm đổi identity. Với UIKit, có thể kiểm snapshot identifiers và cơ chế reconfigure/reload theo API được dùng.

### 18.3. Đo hiệu năng

- **iOS:** Instruments, Time Profiler, Allocations, Memory Graph và phép đo scroll phù hợp.
- **Android:** Android Studio Profiler, trace/frame timing, RecyclerView diagnostics, memory heap.
- Đo số lần create so với bind, tác vụ ảnh đang chạy, lượng bitmap/cache, frame drops và memory sau nhiều lần cuộn.
- Ghi rõ thiết bị/OS, bản build, cỡ danh sách, kiểu ảnh và thao tác. Không kết luận hiệu năng từ một lượt cuộn trên simulator.

## 19. Sai lầm phổ biến

**1. “Mỗi item được cấp một cell riêng.”** Không. Cùng cell/holder có thể hiển thị nhiều item qua các thời điểm.

**2. “Đã configure một lần thì không cần bind lại.”** Sai. Model và item được đại diện có thể thay đổi.

**3. “prepareForReuse luôn chạy trước mọi lần cập nhật.”** Sai. UIKit có thể reconfigure ngay trên cell đang hiển thị.

**4. “onViewRecycled luôn chạy ngay lúc View khuất màn hình.”** Không được bảo đảm; holder có cache/detach riêng.

**5. “IndexPath hoặc position là ID.”** Sai. Vị trí thay đổi khi dữ liệu đổi.

**6. “Bật stableIds rồi trả về position.toLong là đủ.”** Sai. Position không ổn định.

**7. “Hủy request cũ thì callback không thể tới.”** Chưa đủ. Phải kiểm ID/token trước khi gán kết quả.

**8. “Item không có ảnh thì không gán gì.”** Sai. Ảnh trước có thể còn hiển thị.

**9. “Selection nằm trong checkbox là đủ.”** Sai. Phải gắn selection với item ID ở state thích hợp.

**10. “DiffUtil tự sửa listener cũ.”** Sai. Callback vẫn phải dùng itemID hiện hành và xử lý vị trí không hợp lệ.

**11. “Cell recycle thì phải hủy upload phiếu.”** Sai. Đồng bộ nghiệp vụ thuộc repository/outbox, không thuộc vòng đời View.

**12. “Đã có RecyclerView thì không cần paging/cache ảnh.”** Sai. Recycling quản lý View, không thay quản lý dữ liệu hoặc tài nguyên.

**13. “Màu badge cho biết server đã xử lý.”** Sai. Nguồn sự thật là trạng thái repository và phản hồi server.

**14. “Chỉ kiểm thử hàng đầu tiên là đủ.”** Sai. Lỗi thường xuất hiện khi scroll, reorder và callback đến muộn.

## 20. Bài tập thực hành: danh sách phiếu dùng chung yêu cầu Android/iOS

### 20.1. Dữ kiện

Ứng dụng mẫu **FieldNotes** có bốn phiếu:

| ID | Tiêu đề | Thumbnail | Trạng thái ban đầu |
|---|---|---|---|
| **A** | Kiểm tra bơm nước | Có, tải chậm | pending |
| **B** | Thay bộ lọc | Không có | synced |
| **C** | Kiểm tra tủ điện | Có, tải nhanh | needsAttention |
| **D** | Ghi nhận áp suất | Có, tải chậm | uploading |

Người dùng có thể lọc danh sách, chọn nhiều phiếu, cuộn nhanh, nhấn một phiếu để mở chi tiết. Trong lúc cuộn, ảnh A tải xong muộn, sau đó repository cập nhật A từ pending thành synced. Ứng dụng hỗ trợ tiếng Việt/tiếng Anh, light/dark, có thể làm việc ngoại tuyến.

### 20.2. Yêu cầu

1. Vẽ sơ đồ luồng **model ID → data source/Adapter → Cell/ViewHolder → action(ID) → repository**.
2. Chỉ ra thao tác nào ở giai đoạn create, thao tác nào ở bind và thao tác nào khi reuse.
3. Viết một **UITableViewCell** hoặc **UICollectionViewCell** có configure gán title, trạng thái, placeholder ảnh và accessibility.
4. Viết một **RecyclerView ListAdapter** có DiffUtil.ItemCallback và onBind theo ID, không cache position.
5. Thiết kế loader ảnh có cancellation và kiểm representedID + thumbnail revision trước khi cập nhật.
6. Giải thích selection nên lưu ở đâu để A vẫn được chọn dù holder đã dùng cho B.
7. Cập nhật A pending → synced với cùng identity A trên iOS diffable hoặc Android ListAdapter.
8. Lập ít nhất tám test cases gồm cuộn nhanh, ảnh thiếu, ảnh về muộn, filter, reorder, selection, ngôn ngữ và offline.
9. Nêu vì sao cleanup của cell không được xóa dữ liệu đã lưu hoặc hủy đồng bộ nền.
10. Đề xuất cách đo số lần create/bind và frame drops trên thiết bị thật.

### 20.3. Gợi ý tự đối chiếu

**Phân quyền sở hữu:**

| Thành phần | Trách nhiệm |
|---|---|
| Repository | ID, nội dung, trạng thái sync đã xác nhận, outbox |
| Data source / Adapter | Duy trì danh sách ID/model và yêu cầu bind |
| Cell/ViewHolder create | Dựng cấu trúc, cache view references |
| Cell/ViewHolder bind | Gán toàn bộ text, ảnh placeholder, style, accessibility và listener |
| prepareForReuse/onViewRecycled | Hủy/đánh dấu không hợp lệ tác vụ hiển thị cũ |
| Screen state | Selection, filter, route/scroll theo ID |
| Image loader | Cache/resize và phân biệt thumbnail revision |
| Background layer | Xử lý outbox theo chính sách hệ điều hành |

**Luồng ảnh an toàn:**

~~~text
Bind A vào Cell X:
  X.representedID = A
  X.image = placeholder
  bắt đầu load imageA (tokenA)

Cuộn, bind B vào Cell X:
  cancel tokenA nếu có thể
  X.representedID = B
  X.image = placeholder vì B không có ảnh

Callback imageA về muộn:
  representedID != A -> bỏ qua kết quả

Repository đổi A từ pending sang synced:
  cập nhật model/snapshot có cùng ID A
  khi A hiển thị sẽ cấu hình badge synced
~~~

**Bất biến bắt buộc:**

- Một cell có thể được tái sử dụng nhưng không mang dữ liệu từ mục trước.
- ID không thay đổi theo filter/sort.
- Callback không thao tác bằng một vị trí đã cũ.
- B không hiện thumbnail A.
- Selection giữ đúng theo ID, không theo holder.
- Phiếu đã commit và outbox không bị mất khi cuộn, recreate hoặc process death.
- “Đã đồng bộ” chỉ dựa trên server confirmation được ghi nhận.

### 20.4. Thử thách mở rộng

- Thêm hàng cảnh báo offline với reuse identifier/viewType riêng.
- Cập nhật chỉ badge bằng RecyclerView payload và kiểm full bind vẫn đúng.
- Thêm UIKit cell configuration-state và thử selected/highlight không đi qua prepareForReuse.
- Tạo fake image loader sắp xếp callback theo thứ tự bất lợi.
- Đổi locale, cỡ chữ, dark mode ngay sau khi danh sách vừa cuộn nhanh.
- Thu thập thống kê memory/frame time cho danh sách 10.000 phần tử với thumbnail và paging hợp lý.

## 21. Checklist áp dụng trong sản phẩm

### 21.1. Create, configure, recycle

- [ ] Có ranh giới rõ giữa tạo cấu trúc và bind dữ liệu hiện tại.
- [ ] UITableView/UICollectionView dùng dequeue/registration phù hợp.
- [ ] RecyclerView không inflate lại layout trong onBindViewHolder.
- [ ] Mọi nhánh full bind đều cập nhật text, ảnh/placeholder, status, style và accessibility.
- [ ] Cell/holder không giữ dữ liệu nghiệp vụ làm nguồn sự thật.
- [ ] prepareForReuse/onViewRecycled hủy tác vụ hiển thị chứ không xóa nghiệp vụ.
- [ ] Các layout/cell type được phân biệt theo cấu trúc thực, không theo từng ID.

### 21.2. Identity và bất đồng bộ

- [ ] ID item ổn định qua sort, filter, paging, delete và update.
- [ ] Không dùng indexPath/position làm khóa nghiệp vụ dài hạn.
- [ ] Diffable/DiffUtil nhận diện cùng item nhưng nội dung đã thay đổi.
- [ ] Stable IDs chỉ được bật với Long ID thật sự ổn định khi cần.
- [ ] Ảnh được reset ngay khi bind, kể cả khi item không có ảnh.
- [ ] Callback ảnh kiểm ID/token/revision trước khi cập nhật.
- [ ] Tác vụ UI được hủy theo vòng đời và cập nhật trên UI thread phù hợp.
- [ ] Click, selection và swipe action đều được xử lý theo ID nghiệp vụ.

### 21.3. Trải nghiệm, an toàn dữ liệu và kiểm thử

- [ ] Cuộn nhanh không làm lẫn ảnh/text/badge của các phiếu.
- [ ] Insert/delete/filter/reorder không khiến click sai hàng.
- [ ] Test callback ảnh về muộn và trạng thái cập nhật khi item offscreen.
- [ ] Selection không bị mất hoặc truyền sang hàng khác khi reuse.
- [ ] TalkBack/VoiceOver đọc đúng sau mỗi lần bind.
- [ ] Locale, RTL, Dynamic Type/font scale và dark mode được thử.
- [ ] Dữ liệu offline và outbox không phụ thuộc cell/ViewHolder còn sống.
- [ ] Có số liệu hiệu năng thực đo về frame time, memory và thumbnail.
- [ ] Không ghi dữ liệu nhạy cảm vào log/test screenshot không cần thiết.

**Ghi nhớ:** **Khởi tạo** tạo cấu trúc ô, **cấu hình** gán đầy đủ dữ liệu của item hiện tại và **tái sử dụng** cho phép dùng lại đối tượng hiển thị sau khi dọn những tác vụ/state cũ. UIKit thể hiện các vai trò qua **dequeue, configure, prepareForReuse**, còn Android Views dùng **onCreateViewHolder, onBindViewHolder, onViewRecycled**. Dù API khác nhau, nguyên tắc chung là **identity thuộc model, dữ liệu nghiệp vụ thuộc repository và cell/ViewHolder phải có thể hiển thị bất kỳ item hợp lệ nào mà không mang di chứng của item trước**.
