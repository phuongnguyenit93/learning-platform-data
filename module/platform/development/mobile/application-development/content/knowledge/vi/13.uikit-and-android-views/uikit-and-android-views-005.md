# Quản lý danh sách bằng table view hoặc collection view

## 1. Mục tiêu: một danh sách không chỉ là các hàng trên màn hình

Trong ứng dụng di động, danh sách xuất hiện ở gần như mọi luồng nghiệp vụ: hộp thư, đơn hàng, ghi chú ngoại tuyến, hình ảnh, kết quả tìm kiếm hoặc lịch sử giao dịch. Một danh sách tốt phải **hiển thị đúng dữ liệu, cuộn mượt, cập nhật không nhảy sai vị trí, tiết kiệm bộ nhớ và xử lý tương tác theo vòng đời màn hình**.

Trên **iOS**, UIKit cung cấp **`UITableView`** cho giao diện dạng hàng và **`UICollectionView`** cho các bố cục linh hoạt từ danh sách, lưới cho đến nhiều section khác nhau. Trên **Android dùng Views/XML**, thành phần tương ứng về trách nhiệm là **`RecyclerView`** cùng `Adapter`, `ViewHolder` và `LayoutManager`. Cả ba đều ưu tiên **tái sử dụng view/cell**, thay vì tạo một view cho toàn bộ dữ liệu.

Ví dụ xuyên suốt: ứng dụng **Sổ tay ngoại tuyến** hiển thị hàng nghìn ghi chú. Mỗi ghi chú có một ID ổn định, tiêu đề, thời gian sửa, trạng thái chờ đồng bộ và có thể có ảnh đính kèm. Người dùng có thể tìm kiếm, sắp xếp, xóa, mở chi tiết và cập nhật ghi chú trong khi mạng chậm. Bài học tập trung vào lựa chọn thành phần, mô hình dữ liệu và cách cập nhật UI đúng trên iOS/Android, không mặc định mọi danh sách đều cần một thư viện lớn.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Chọn `UITableView` hay `UICollectionView` dựa trên cấu trúc nội dung và hành vi, thay vì chỉ nhìn hình dạng ban đầu.
2. Phân biệt **data source, delegate, cell registration, reuse, layout, snapshot, item identity** và mô hình nghiệp vụ.
3. Triển khai ví dụ Swift với **diffable data source**, cell cấu hình theo ID và cập nhật nội dung hiện có.
4. Đối chiếu thiết kế UIKit với `RecyclerView`, `ListAdapter` và `DiffUtil` trên Android Views.
5. Thiết kế phân trang, tải ảnh bất đồng bộ, tìm kiếm, selection, xóa và khôi phục trạng thái không phụ thuộc vị trí hàng.
6. Kiểm thử danh sách khi dữ liệu thay đổi liên tục, màn hình được tái tạo, thiết bị offline hoặc nhiều cửa sổ cùng cập nhật.

## 2. Chọn table view, collection view hay RecyclerView

| Tiêu chí | `UITableView` (iOS) | `UICollectionView` (iOS) | `RecyclerView` (Android Views) |
|---|---|---|---|
| **Hình thức quen thuộc** | Danh sách một chiều theo hàng, nhóm cài đặt, form đơn giản. | Danh sách, lưới, nội dung hỗn hợp, bố cục theo section. | Danh sách/lưới và một số bố cục tùy `LayoutManager`. |
| **Tổ chức dữ liệu** | Section và row. | Section và item. | Adapter items; nhóm/loại item do adapter, `ConcatAdapter` hoặc thiết kế tương ứng tổ chức. |
| **Bố cục** | Phong cách và kích thước hàng do UITableView/Cell quyết định. | `UICollectionViewLayout`, flow/compositional layout. | `LinearLayoutManager`, `GridLayoutManager`, `StaggeredGridLayoutManager` hoặc custom manager. |
| **Tái sử dụng** | `UITableViewCell` và dequeue/reuse. | `UICollectionViewCell` và supplementary view/reuse. | `RecyclerView.ViewHolder`, pool và adapter binding. |
| **Cập nhật dữ liệu** | `UITableViewDiffableDataSource` hoặc data source truyền thống. | `UICollectionViewDiffableDataSource` hoặc data source truyền thống. | `ListAdapter`/`DiffUtil`, `AsyncListDiffer` hoặc adapter thủ công. |
| **Phù hợp nổi bật** | Danh sách nhiệm vụ, hộp thư, menu, danh sách có swipe action. | Thư viện ảnh, lưới thẻ, màn hình hỗn hợp nhiều section, list hiện đại. | Danh sách và lưới native Android theo View system. |
| **Giới hạn cần cân nhắc** | Kém linh hoạt hơn với bố cục lưới/phức tạp. | Cấu hình layout và supplementary views đòi thiết kế rõ. | Không tự giải quyết nguồn dữ liệu, lifecycle, phân trang hoặc đồng bộ. |

**Quy tắc thực hành:** trên iOS, nếu một màn hình chỉ có các hàng, header và tương tác điển hình, `UITableView` là lựa chọn hợp lý. Nếu cần **lưới ảnh, nhiều kiểu layout theo section, bố cục thích ứng khi iPad window thay đổi kích thước**, `UICollectionView` thường phù hợp hơn. Đặc biệt, `UICollectionView` hiện có **list layout**, nên không bắt buộc phải chọn table view chỉ vì UI trông như danh sách.

Trên Android, `RecyclerView` có thể thể hiện cả hai loại giao diện này thông qua layout manager. Không nên suy luận rằng một `RecyclerView` tương ứng hoàn toàn với từng API UIKit; chúng có những hợp đồng lifecycle, snapshot và layout riêng.

### 2.1. Cây quyết định đơn giản

~~~mermaid
flowchart TD
    A[Cần hiển thị tập nội dung cuộn] --> OS{Nền tảng?}
    OS -->|Android Views| RV[RecyclerView + LayoutManager]
    OS -->|UIKit iOS| B{Bố cục đơn giản theo hàng?}
    B -->|Có| T[UITableView hoặc UICollectionView list]
    B -->|Không| C[UICollectionView + layout thích hợp]
    T --> D[Stable ID + update policy]
    C --> D
    RV --> D
    D --> E[Lifecycle + test + offline / paging]
~~~

Lựa chọn cuối cùng còn phụ thuộc deployment target, các giao diện đã có trong ứng dụng, khả năng bảo trì và trải nghiệm người dùng. **Không cần chuyển toàn bộ màn hình UITableView đang ổn định sang UICollectionView** chỉ vì công cụ mới linh hoạt hơn.

## 3. Tách nguồn dữ liệu khỏi view danh sách

Danh sách là **biểu diễn dữ liệu**, không phải nơi lưu chân lý nghiệp vụ. Trong ứng dụng ghi chú ngoại tuyến, có thể tổ chức như sau:

~~~mermaid
flowchart LR
    U[Người dùng tìm / chọn / xóa] --> C[ViewController hoặc Fragment]
    C --> VM[State holder / ViewModel]
    VM --> UC[Use case]
    UC --> R[NotesRepository]
    R --> DB[Database local + pending sync]
    DB --> R
    R --> VM
    VM -->|ListSnapshot hoặc UI state| C
    C --> List[UITableView / UICollectionView / RecyclerView]
~~~

Mũi tên mô tả luồng trách nhiệm điển hình. Trên UIKit, state holder không nhất thiết phải tên là ViewModel; có thể dùng controller/coordinator và một đối tượng trình bày rõ hợp đồng. Trên Android Views, `ViewModel` + `StateFlow`/`LiveData` là một cách phổ biến. **Cả hai bên đều cần nguồn dữ liệu có thẩm quyền**, và không nên để một cell tự gọi database hoặc quyết định chính sách xóa trên server.

### 3.1. Domain model, row model, identifier

| Khái niệm | Ví dụ | Dùng để làm gì? |
|---|---|---|
| **Domain record** | `Note(id, title, body, revision, pendingSync)` | Quy tắc nghiệp vụ, persistence và đồng bộ. |
| **Row/UI model** | `NoteRow(id, title, subtitle, pendingSync)` | Dữ liệu tối thiểu để vẽ một hàng. |
| **Item identifier** | `UUID`, hoặc ID server/local ổn định theo hợp đồng. | Nhận biết **cùng một item** khi lọc, sắp xếp, cập nhật. |
| **IndexPath/adapter position** | Section 0, row 3; adapter position 3. | Vị trí *tại một thời điểm hiển thị*. |
| **Snapshot** | Danh sách ID theo section và thứ tự hiện tại. | Mô tả cấu trúc danh sách cho diffable/adapter. |

Điểm then chốt: **ID và vị trí không giống nhau**. Hàng ở vị trí 3 có thể trở thành hàng 0 sau khi đổi thứ tự hoặc bị loại khỏi bộ lọc. Nếu nút Xóa giữ `IndexPath(row:3, section:0)` từ một callback bất đồng bộ, nó có thể xóa **sai ghi chú** khi dữ liệu đã thay đổi.

### 3.2. Danh sách nên là một bản chụp nhất quán

Khi repository phát dữ liệu mới, state holder tạo một tập item có **ID ổn định và thứ tự rõ**. UI có thể áp dụng snapshot/diff để cập nhật các hàng. Tránh mô hình “API trả về item là tự chèn vào table, Room cũng phát item rồi chèn lần nữa” vì sẽ có hai đường cập nhật độc lập và dễ tạo bản ghi trùng.

Với offline-first, thường hiển thị từ **database local**; đồng bộ server cập nhật database, sau đó UI nhận state mới. Không cần đợi mạng thành công mới hiển thị ghi chú đã lưu trên máy, nhưng UI phải phân biệt **chờ đồng bộ** và **đã được server xác nhận**.

## 4. UITableView: thành phần và vòng đời giao diện

**`UITableView`** hiển thị các hàng theo section. Dữ liệu được cung cấp qua `UITableViewDataSource` hoặc `UITableViewDiffableDataSource`; tương tác như lựa chọn hàng thường dùng `UITableViewDelegate`. Cell được **dequeue** từ hàng đợi tái sử dụng rồi cấu hình theo item hiện tại.

### 4.1. Các vai trò cần phân biệt

- **Table view:** sở hữu scroll view, vùng hiển thị và cơ chế tái sử dụng cell.
- **Data source:** cho biết section/row và cung cấp cell phù hợp. Diffable data source nhận cấu trúc qua snapshot.
- **Delegate:** phản hồi tương tác như chọn hàng, swipe hoặc một số hành vi bố cục.
- **Cell registration/reuse identifier:** quy định cách tạo/cấu hình cell; không phải bản sao của một ghi chú.
- **View controller:** nối UI state, data source, delegate và các hành động người dùng; không biến thành một database.
- **Repository:** nơi lưu và truy vấn ghi chú, không nắm `UITableView`.

### 4.2. Một cell có thể phục vụ nhiều item trong đời nó

Giả sử cell từng hiển thị ghi chú A có ảnh, sau đó được reuse để hiển thị B không có ảnh. Nếu cấu hình cho B chỉ thay tiêu đề nhưng không xóa ảnh cũ, ảnh A có thể xuất hiện trên dòng B.

Trong hàm cấu hình cell cần **thiết lập toàn bộ trạng thái hiển thị liên quan**:

1. Text và subtitle, kể cả trường hợp null/rỗng.
2. Ảnh mặc định hoặc placeholder trước khi tải ảnh mới.
3. Badge “chờ đồng bộ”, màu và accessibility label.
4. Trạng thái enabled, selection, accessory và tương tác.
5. Hủy hoặc làm vô hiệu callback tải ảnh gắn item cũ.

**Reuse là một tối ưu hóa vòng đời view**, không phải cơ chế cache domain data và không đảm bảo cùng một instance cell luôn biểu diễn cùng một ID.

### 4.3. Self-sizing và Dynamic Type

Khi văn bản nhiều dòng, nên dùng Auto Layout đúng constraints và dynamic text styles; với table view có thể thiết lập `rowHeight = UITableView.automaticDimension` và `estimatedRowHeight` phù hợp. **Không hardcode chiều cao theo kích thước iPhone** rồi suy ra UI trên iPad: iPad hỗ trợ nhiều cửa sổ và chiều rộng danh sách có thể thay đổi khi đang chạy.

Kiểm tra long title, ngôn ngữ dài, VoiceOver, chữ lớn, chế độ RTL và bàn phím. Không nên lấy việc cell có chiều cao đều bằng nhau làm điều kiện bắt buộc nếu sản phẩm cần nội dung truy cập được.

## 5. Swift: UITableView + diffable data source

**Diffable data source** cho phép mô tả những **section và item identifier** đang hiển thị, rồi áp dụng snapshot mới. Framework tính các thay đổi cấu trúc theo ID, giúp giảm công việc tự tính insert/delete/move và hạn chế lỗi mất đồng bộ giữa data source với các thao tác UI.

Ví dụ dưới đây dùng UIKit trên các bản iOS hỗ trợ `UITableView.CellRegistration` và diffable data source. Dữ liệu chỉ ở bộ nhớ để tập trung vào list UI; repository thật sẽ cung cấp row model theo ID.

### 5.1. Model và bộ điều khiển danh sách

~~~swift
import UIKit

struct NoteRow: Identifiable, Equatable {
    let id: UUID
    let title: String
    let subtitle: String
    let pendingSync: Bool
}

@MainActor
final class NotesTableViewController: UIViewController {
    private enum Section: Hashable {
        case notes
    }

    private let tableView = UITableView(
        frame: .zero,
        style: .plain
    )

    private var rowsByID: [UUID: NoteRow] = [:]
    private var dataSource:
        UITableViewDiffableDataSource<Section, UUID>!

    override func viewDidLoad() {
        super.viewDidLoad()
        title = "Ghi chú"
        installTable()
        configureDataSource()
    }

    private func installTable() {
        tableView.translatesAutoresizingMaskIntoConstraints = false
        tableView.delegate = self
        tableView.rowHeight = UITableView.automaticDimension
        tableView.estimatedRowHeight = 68
        view.addSubview(tableView)

        NSLayoutConstraint.activate([
            tableView.leadingAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.leadingAnchor
            ),
            tableView.trailingAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.trailingAnchor
            ),
            tableView.topAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.topAnchor
            ),
            tableView.bottomAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.bottomAnchor
            )
        ])
    }

    private func configureDataSource() {
        let registration =
            UITableView.CellRegistration<UITableViewCell, UUID> {
                [weak self] cell, _, id in
                guard let row = self?.rowsByID[id] else {
                    return
                }
                var content = cell.defaultContentConfiguration()
                content.text = row.title
                content.secondaryText = row.subtitle
                cell.contentConfiguration = content
                cell.accessoryType = .disclosureIndicator
                cell.accessibilityLabel = row.pendingSync
                    ? "\(row.title), chờ đồng bộ"
                    : row.title
            }

        dataSource = UITableViewDiffableDataSource<Section, UUID>(
            tableView: tableView
        ) { tableView, indexPath, id in
            tableView.dequeueConfiguredReusableCell(
                using: registration,
                for: indexPath,
                item: id
            )
        }
    }

    func show(_ rows: [NoteRow]) {
        // Nguồn trả về ID duy nhất theo một thứ tự đã định.
        rowsByID = Dictionary(
            uniqueKeysWithValues: rows.map { ($0.id, $0) }
        )
        var snapshot =
            NSDiffableDataSourceSnapshot<Section, UUID>()
        snapshot.appendSections([.notes])
        snapshot.appendItems(
            rows.map(\.id),
            toSection: .notes
        )
        dataSource.apply(snapshot, animatingDifferences: true)
    }
}

extension NotesTableViewController: UITableViewDelegate {
    func tableView(
        _ tableView: UITableView,
        didSelectRowAt indexPath: IndexPath
    ) {
        tableView.deselectRow(at: indexPath, animated: true)
        guard let id = dataSource.itemIdentifier(
            for: indexPath
        ) else { return }
        // Route tới màn hình chi tiết bằng id,
        // không giữ indexPath cho callback bất đồng bộ.
        print("Đã chọn ghi chú \(id)")
    }
}
~~~

**Điểm quan trọng:** cell chỉ nhận **UUID**, sau đó lấy row hiện hành từ `rowsByID`. `show(_:)` tạo snapshot theo đúng thứ tự và chỉ gồm các ID duy nhất. Nó phải được gọi **sau `viewDidLoad()`/`configureDataSource()`** và trên main actor; khi tích hợp repository, hãy điều phối dữ liệu đến đúng thời điểm màn hình sẵn sàng.

Mã minh họa không có cơ chế fetch, tải ảnh, thông báo loading/error, DI hoặc lưu trữ bền vững. Nếu hai item dùng chung một ID, `Dictionary(uniqueKeysWithValues:)` không thể biểu diễn hợp lệ danh sách mong muốn; hãy kiểm tra unique ID tại ranh giới dữ liệu thay vì cố bỏ lỗi ở UITableView.

### 5.2. Tại sao item dùng ID chứ không dùng toàn bộ struct?

Nếu dùng toàn bộ `NoteRow` làm item identity và các trường tiêu đề/trạng thái tham gia `Hashable`, một thay đổi nội dung có thể khiến cùng ghi chú được xem như **item mới**. Dùng `UUID` ổn định để định danh item, còn row model là phần **nội dung được render** sẽ giúp tách **identity** khỏi **content**.

Tuy nhiên, cách này có một hệ quả: khi `pendingSync` hoặc tiêu đề đổi **nhưng tập ID và thứ tự giữ nguyên**, một snapshot chỉ có ID có thể **không tự biết cell hiện hữu cần cấu hình lại**. Cần yêu cầu reconfigure/reload có chủ đích.

### 5.3. Cập nhật nội dung khi ID không đổi

~~~swift
@MainActor
func reconfigureVisibleNote<Section: Hashable>(
    id: UUID,
    dataSource: UITableViewDiffableDataSource<Section, UUID>
) {
    var snapshot = dataSource.snapshot()
    guard snapshot.indexOfItem(id) != nil else { return }

    if #available(iOS 15.0, *) {
        snapshot.reconfigureItems([id])
    } else {
        snapshot.reloadItems([id])
    }
    dataSource.apply(snapshot, animatingDifferences: true)
}
~~~

Hàm generic chấp nhận kiểu section `Hashable` thực tế của data source, không phụ thuộc vào tên enum cụ thể. `reconfigureItems(_:)` giúp cập nhật nội dung của item hiện có theo API hỗ trợ, còn `reloadItems(_:)` có thể tạo đường cập nhật rộng hơn. Chọn API theo deployment target và mục đích; khi thay đổi kiểu cell hoàn toàn, xem yêu cầu reload thích hợp.

Nếu nhiều item thay đổi đồng thời, hãy tính tập ID thực sự đổi, cập nhật map model trước rồi reconfigure những ID đó, thay vì reload toàn bộ list mỗi khi một badge đổi. Đừng gửi các snapshot chồng chéo không có thứ tự điều phối: callback dữ liệu đến muộn có thể áp dụng một trạng thái cũ lên trạng thái mới.

### 5.4. So sánh các cách cập nhật UITableView

| Cách cập nhật | Khi phù hợp | Điểm cần chú ý |
|---|---|---|
| `dataSource.apply(snapshot)` | Thay đổi thêm/xóa/sắp xếp item theo ID. | ID phải duy nhất và snapshot phản ánh nguồn dữ liệu mới. |
| `snapshot.reconfigureItems` | Nội dung cell đổi, identity giữ nguyên, API hỗ trợ. | Cấu hình cell phải dùng model hiện hành; không thay loại cell tùy tiện. |
| `snapshot.reloadItems` | Cần reload item hoặc hỗ trợ các bản iOS cũ hơn có diffable. | Có thể tốn công hơn reconfigure. |
| `tableView.reloadData()` | Data source truyền thống hoặc nhu cầu reload trọn danh sách có chủ đích. | Dễ gây nhảy trạng thái/animation, cần xem tác động scroll. |
| `insertRows/deleteRows/moveRow` | Legacy data source với cập nhật thủ công. | Bắt buộc đồng bộ chính xác với mảng nguồn và section/row count. |

Không phải mọi ứng dụng cần refactor ngay sang diffable. Khi đang duy trì data source truyền thống, có thể dùng cách đó nếu logic cập nhật đã được test; nhưng **không trộn thao tác index path thủ công với snapshot diffable tùy tiện** trên cùng một luồng điều khiển danh sách.

## 6. UICollectionView: một nguồn dữ liệu, nhiều cách bố trí

**`UICollectionView`** hiển thị một tập item theo section và giao bố cục cho `UICollectionViewLayout`. Nó có thể là **list giống bảng**, **grid ảnh**, hoặc một màn hình có section tiêu đề nổi bật, nhóm thẻ và lịch sử hoạt động.

| Vai trò | API tiêu biểu | Công dụng |
|---|---|---|
| Data source hiện đại | `UICollectionViewDiffableDataSource` | Quản lý item identifier/section qua snapshot. |
| Cell registration | `UICollectionView.CellRegistration` | Định nghĩa cách cấu hình cell và dequeue có kiểu. |
| List layout | `UICollectionViewCompositionalLayout.list(using:)` | Trình bày list/sidebar theo appearance. |
| Bố cục lưới/hỗn hợp | `UICollectionViewCompositionalLayout` | Item/group/section, thay đổi bố cục linh hoạt. |
| Reuse | `UICollectionViewCell`, supplementary views | Tái sử dụng cell và header/footer. |
| Prefetch dữ liệu | `UICollectionViewDataSourcePrefetching` | Tải trước dữ liệu được dự đoán sắp hiển thị. |
| Tương tác | `UICollectionViewDelegate` và các API hiện đại | Selection, highlight, context menu, drag/drop theo nhu cầu. |

Một list thuần có thể dùng `UICollectionViewListCell` với `UICollectionLayoutListConfiguration`; ví dụ:

~~~swift
let configuration = UICollectionLayoutListConfiguration(
    appearance: .insetGrouped
)
let layout = UICollectionViewCompositionalLayout.list(
    using: configuration
)
let collectionView = UICollectionView(
    frame: .zero,
    collectionViewLayout: layout
)
~~~

Điều này có nghĩa **không nên chọn công nghệ chỉ từ hình dáng “hàng” hoặc “thẻ”**. UICollectionView list còn thuận tiện khi cần nhiều kiểu section/supplementary views hoặc muốn chuyển một phần UI sang grid tùy kích thước cửa sổ. UITableView vẫn hoàn toàn hợp lý nếu chức năng không cần sự linh hoạt đó.

### 6.1. Cell registration và diffable data source

Ví dụ phần cấu hình data source cho `UICollectionView` kiểu list:

~~~swift
enum NoteSection: Hashable {
    case main
}

let registration =
    UICollectionView.CellRegistration<UICollectionViewListCell, UUID> {
        cell, _, id in
        var content = cell.defaultContentConfiguration()
        content.text = "Ghi chú \(id.uuidString.prefix(6))"
        cell.contentConfiguration = content
        cell.accessories = [.disclosureIndicator()]
    }

let dataSource = UICollectionViewDiffableDataSource<
    NoteSection, UUID
>(collectionView: collectionView) {
    collectionView, indexPath, id in
    collectionView.dequeueConfiguredReusableCell(
        using: registration,
        for: indexPath,
        item: id
    )
}

var snapshot = NSDiffableDataSourceSnapshot<NoteSection, UUID>()
snapshot.appendSections([.main])
snapshot.appendItems(noteIDs, toSection: .main)
dataSource.apply(snapshot, animatingDifferences: true)
~~~

Đoạn code là **mẫu nối sau khi đã tạo `collectionView` và có `noteIDs: [UUID]`**; trong dự án thật, cần giữ strong reference đến data source theo vòng đời controller và đặt toàn bộ cấu hình vào nơi phù hợp. Tên hiển thị từ UUID chỉ để minh họa; cell nên đọc row model theo ID từ state holder. `UICollectionView.CellRegistration` được tạo **một lần trong giai đoạn cấu hình**, không tạo mới trong mỗi lần cell provider được gọi: việc tạo registration trong provider có thể phá reuse và gây exception trên các phiên bản hệ điều hành.

Cell của collection view cũng cần cấu hình lại toàn bộ trạng thái sau reuse; `UICollectionViewListCell` cung cấp content configuration và accessories giúp biểu diễn một số UI list chuẩn mà không cần tự xây mọi label.

### 6.2. Bố cục list khác bố cục grid ở đâu?

Ở list, thứ tự đọc thường từ trên xuống dưới; ở grid, mỗi item cần chiều rộng theo container, có khoảng cách giữa cột và tự điều chỉnh khi cửa sổ thay đổi kích thước. Bố cục được tách khỏi dữ liệu: cùng `NoteRow` có thể hiển thị ở list trên iPhone và grid trên iPad rộng.

**Không tạo một bộ model nghiệp vụ dành riêng cho iPad grid rồi một bộ khác cho iPhone list** nếu chúng chỉ khác cách trình bày. Hãy dùng chung repository và các ID, còn controller/layout hoặc presentation layer xác định kích thước và cấu trúc UI theo không gian khả dụng.

## 7. Compositional layout cho grid thích ứng

**`UICollectionViewCompositionalLayout`** mô tả bố cục theo **item → group → section**. Có thể dùng kích thước fractional/absolute/estimated và thay đổi layout theo `NSCollectionLayoutEnvironment`, thay vì hardcode kiểu “iPad luôn ba cột”.

### 7.1. Grid hai cột cơ bản

~~~swift
func makeTwoColumnLayout()
    -> UICollectionViewCompositionalLayout {

    let itemSize = NSCollectionLayoutSize(
        widthDimension: .fractionalWidth(1),
        heightDimension: .estimated(180)
    )
    let item = NSCollectionLayoutItem(layoutSize: itemSize)

    let groupSize = NSCollectionLayoutSize(
        widthDimension: .fractionalWidth(1),
        heightDimension: .estimated(180)
    )
    let group = NSCollectionLayoutGroup.horizontal(
        layoutSize: groupSize,
        subitem: item,
        count: 2
    )
    group.interItemSpacing = .fixed(12)

    let section = NSCollectionLayoutSection(group: group)
    section.interGroupSpacing = 12
    section.contentInsets = NSDirectionalEdgeInsets(
        top: 12, leading: 12, bottom: 12, trailing: 12
    )
    return UICollectionViewCompositionalLayout(
        section: section
    )
}
~~~

`fractionalWidth(1)` ở item nói về tỷ lệ trong vị trí mà group cấp cho item; `count: 2` yêu cầu group tổ chức hai item. Đây là **mẫu bố cục**, không phải phép bảo đảm card có đúng chiều cao đẹp với mọi nội dung. Khi card có ảnh, tiêu đề nhiều dòng, Dynamic Type lớn hoặc aspect ratio khác, phải kiểm tra self-sizing và lựa chọn layout thích hợp.

### 7.2. Thay cột theo không gian cửa sổ

Trong thực tế, iPad có thể chạy dưới dạng **cửa sổ hẹp**, vì vậy chọn cột dựa trên container width hoặc layout environment thay vì chỉ kiểm tra model thiết bị:

~~~swift
let layout = UICollectionViewCompositionalLayout {
    sectionIndex, environment in
    let width = environment.container.effectiveContentSize.width
    let columns = width < 620 ? 1 : (width < 1000 ? 2 : 3)

    let item = NSCollectionLayoutItem(
        layoutSize: NSCollectionLayoutSize(
            widthDimension: .fractionalWidth(1),
            heightDimension: .estimated(176)
        )
    )
    let group = NSCollectionLayoutGroup.horizontal(
        layoutSize: NSCollectionLayoutSize(
            widthDimension: .fractionalWidth(1),
            heightDimension: .estimated(176)
        ),
        subitem: item,
        count: columns
    )
    group.interItemSpacing = .fixed(12)
    let section = NSCollectionLayoutSection(group: group)
    section.interGroupSpacing = 12
    section.contentInsets = NSDirectionalEdgeInsets(
        top: 12, leading: 12, bottom: 12, trailing: 12
    )
    return section
}
~~~

Các ngưỡng **620/1000 point chỉ là giả định minh họa**, không phải chuẩn Apple. Khi triển khai, đo nhu cầu thực tế của card ở cỡ chữ lớn và thử kéo resize cửa sổ; nếu định dạng cần thay đổi phong cách list/grid, có thể chọn hẳn layout khác theo container thay vì chỉ đổi số cột.

`sectionIndex` chưa được dùng vì ví dụ chỉ có một kiểu section. Với màn hình nhiều section, provider có thể cung cấp layout khác nhau theo section type, nhưng không nên gán logic nghiệp vụ vào số thứ tự section vốn có thể đổi khi UI thêm/bớt vùng.

## 8. Section, selection, swipe và thao tác thay đổi thứ tự

Một danh sách không chỉ hiển thị dữ liệu. Người dùng có thể **chọn, xóa, đánh dấu hoàn thành, kéo-thả, lọc** hoặc thực hiện action từ context menu. Các thao tác này cần đi qua **ID và nghiệp vụ**, không sửa mảng cell chỉ để màn hình trông đúng.

### 8.1. Chia section theo ý nghĩa sản phẩm

Ví dụ, danh sách ghi chú có hai nhóm **Đang chờ đồng bộ** và **Đã đồng bộ**. UI có thể tạo:

~~~swift
enum NoteListSection: Hashable {
    case pending
    case synced
}

func makeSnapshot(
    pending: [UUID],
    synced: [UUID]
) -> NSDiffableDataSourceSnapshot<NoteListSection, UUID> {
    var snapshot =
        NSDiffableDataSourceSnapshot<NoteListSection, UUID>()
    snapshot.appendSections([.pending, .synced])
    snapshot.appendItems(pending, toSection: .pending)
    snapshot.appendItems(synced, toSection: .synced)
    return snapshot
}
~~~

**Một item identifier chỉ nên xuất hiện đúng một lần** trong snapshot nếu đó là cùng item. Nếu một bản ghi đổi từ pending sang synced, nó được di chuyển sang section mới; không được giữ bản sao cùng ID ở hai section để “hiển thị trạng thái chuyển tiếp”.

Tính toán nhóm, bộ lọc và thứ tự nên dựa vào **bản chụp dữ liệu nhất quán** từ state holder. Data source chỉ áp dụng snapshot, không tự hỏi server từng hàng đã đồng bộ hay chưa.

### 8.2. Tương tác phải đọc ID tại thời điểm thực hiện

Ở UITableView, delegate có thể lấy ID từ `dataSource.itemIdentifier(for: indexPath)` khi user chạm hàng. Ở UICollectionView cũng có API tương ứng. Sau khi có ID, truyền nó cho coordinator/use case:

~~~text
didSelect(indexPath) → resolve current item ID
→ onOpenNote(id) → router

Swipe delete → resolve current item ID
→ repository.delete(id) → local data update
→ new snapshot from repository
~~~

**Đừng xóa trực tiếp cell rồi mới hy vọng database cập nhật sau.** Nếu thao tác xóa thất bại vì dữ liệu bị khóa hoặc người dùng không có quyền, UI và nguồn dữ liệu sẽ lệch nhau. Tùy trải nghiệm, có thể thực hiện optimistic update, nhưng phải giữ **rollback/compensation policy** rõ ràng và không làm mất bản ghi quan trọng.

### 8.3. Swipe action và context menu

Trên UIKit, `UITableViewDelegate` có các API cấu hình leading/trailing swipe actions, còn `UICollectionView` list có cơ chế action theo list cell/configuration. Chúng nên gọi một **đường nghiệp vụ thống nhất**, không tạo riêng logic xóa cho swipe, toolbar và context menu.

Ví dụ pseudocode:

~~~swift
func onDeleteRequested(noteID: UUID) {
    // Điều phối xác nhận nếu cần.
    // Gọi use case xóa/đánh dấu xóa cục bộ.
    // Repository phát state mới, data source áp snapshot mới.
}
~~~

Không dùng animation “row biến mất” như bằng chứng đã xóa dữ liệu trên server. Với sản phẩm offline-first, có thể lưu tombstone/pending delete và hiển thị “Chờ đồng bộ”; backend cần xử lý idempotency và quyền cho thao tác xóa.

### 8.4. Kéo-thả và sắp xếp thủ công

Nếu ứng dụng cho phép kéo một ghi chú lên đầu, thứ tự mới là **dữ liệu nghiệp vụ** chứ không chỉ là thay đổi vị trí cell. Tầng data có thể lưu `sortOrder` hoặc cấu trúc thứ tự khác; UI phát một lệnh `move(noteID, beforeID)`. Khi repository trả snapshot tiếp theo, thứ tự hiển thị vẫn giữ được sau khi app mở lại.

Đừng lưu `IndexPath` làm thứ tự vĩnh viễn. Index path chỉ có nghĩa ở thời điểm và section hiện tại. Khi người dùng lọc danh sách, kết quả khác có thể cùng index path nhưng đại diện cho một item khác.

## 9. Cell reuse, ảnh bất đồng bộ và prefetch

### 9.1. Lỗi ảnh “nhảy sang hàng khác”

Hãy xem một cell hiển thị ghi chú A với ảnh `a.jpg`. Khi người dùng cuộn nhanh, cell đó được reuse cho ghi chú B, nhưng request ảnh A hoàn thành muộn và ghi vào `imageView` của cell B. UI sẽ hiển thị sai ảnh dù dữ liệu backend không sai.

Một cách tiếp cận an toàn:

1. Khi cấu hình cell cho ID mới, đặt placeholder và clear trạng thái của item cũ.
2. Lưu **ID hiện đang đại diện** tại cell hoặc sử dụng token request có định danh.
3. Khi kết quả ảnh về, so ID/request token trước khi cập nhật view.
4. Hủy request nếu SDK hỗ trợ khi cell chuẩn bị reuse hoặc không còn cần kết quả.
5. Cache ảnh theo **content key/URL đã được kiểm soát**, không cache theo index path.

Ví dụ cấu trúc cell rút gọn:

~~~swift
final class PhotoNoteCell: UICollectionViewCell {
    private let preview = UIImageView()
    private var representedID: UUID?
    private var imageTask: Task<Void, Never>?

    func configure(
        id: UUID,
        loadImage: @escaping (UUID) async throws -> UIImage?
    ) {
        imageTask?.cancel()
        representedID = id
        preview.image = nil

        imageTask = Task { [weak self] in
            do {
                let image = try await loadImage(id)
                guard !Task.isCancelled else { return }
                guard self?.representedID == id else { return }
                self?.preview.image = image
            } catch {
                // Cấu hình trạng thái lỗi/placeholder theo UX.
            }
        }
    }

    override func prepareForReuse() {
        super.prepareForReuse()
        imageTask?.cancel()
        imageTask = nil
        representedID = nil
        preview.image = nil
    }
}
~~~

Ví dụ giả định cell đã cài đặt `preview` vào `contentView` với constraints phù hợp và đang làm việc trong ngữ cảnh UIKit/main actor được kiểm soát; phần đó được lược bỏ để tập trung vào **hủy và kiểm tra ID**. Trong dự án Swift concurrency có strict concurrency, cần đánh dấu và tổ chức main-actor isolation cho UI, bảo đảm adapter tải ảnh tuân thủ `Sendable`/cancellation khi phù hợp. Không dùng trực tiếp mẫu này như một cell production hoàn chỉnh.

**Chỉ gọi `cancel()` không bảo đảm mọi API mạng/callback thực sự dừng ngay**. Phải dùng cả việc xác minh ID/token trước khi cập nhật. Ngược lại, khi một request được cache chia sẻ bởi hai cell, hủy một consumer không nên hủy toàn bộ request nếu consumer khác còn cần.

### 9.2. Prefetch dữ liệu không phải hiển thị cell sớm vô hạn

`UITableViewDataSourcePrefetching` và `UICollectionViewDataSourcePrefetching` cho phép ứng dụng biết những index path có thể sắp cần dữ liệu. Việc prefetch có thể dùng để tải trước ảnh hoặc trang dữ liệu, giúp giảm thời gian chờ khi item trở nên visible.

Quy trình:

~~~text
prefetch(indexPaths) -> resolve current item IDs
-> image/data loader request(ID) -> cache

cancelPrefetch(indexPaths) -> cancel consumer nếu không còn cần
-> cache vẫn giữ kết quả có ích theo budget
~~~

Ở các bản UIKit hiện đại, UICollectionView còn có **cell prefetching** để rải chi phí tạo cell qua nhiều layout pass. Không đồng nhất nó với **data prefetching**: một cái liên quan chuẩn bị cell, cái kia là yêu cầu dữ liệu/app tải trước.

Vì index path có thể đổi khi snapshot thay đổi, một hàng prefetch rồi bị filter xóa phải được xử lý qua **ID và request token**. Prefetch là **gợi ý**, không đảm bảo user sẽ cuộn đến item đó; không nên download toàn bộ hàng nghìn ảnh ngay khi nhìn thấy một index path.

### 9.3. Chính sách cache, pin và mạng

- Dùng kích thước ảnh thumbnail phù hợp cell; không decode ảnh nguyên bản 20 MB để hiển thị hình 80×80.
- Cache bộ nhớ có giới hạn theo dung lượng và giải phóng khi memory pressure.
- Cache trên đĩa theo chính sách bảo mật, quyền riêng tư và vòng đời file; dữ liệu nhạy cảm không thể mặc định cache vĩnh viễn.
- Không dùng prefetch để khởi động các request đắt tiền khi thiết bị ở mạng giới hạn dữ liệu hoặc user đã không cần nội dung.
- Đo tỉ lệ cache hit, thời gian tải ảnh, scroll frame time và bộ nhớ trên thiết bị yếu.

Nếu ảnh bị cập nhật nhưng URL/key giữ nguyên, phải có cơ chế **cache invalidation** (revision/ETag hoặc content key) thay vì tin ảnh cũ vẫn hợp lệ.

## 10. Phân trang, tìm kiếm và nguồn dữ liệu ngoại tuyến

### 10.1. Danh sách lớn không có nghĩa tải tất cả một lần

Với 30 ghi chú, một lần query Room/Core Data/SQLite có thể đủ. Với 50.000 ghi chú hoặc API phân trang, cần cân nhắc:

- **Phân trang ở data layer**: query có `limit`, cursor/keyset hoặc cơ chế paging được công cụ hỗ trợ.
- **Loading state**: đang tải lần đầu, tải trang tiếp, lỗi có thể thử lại, đã hết dữ liệu.
- **Placeholder/empty/error state**: không hiển thị “không có kết quả” khi trang đầu chưa hoàn tất.
- **Prefetch có kiểm soát**: nạp trước một lượng hợp lý khi user gần đáy danh sách.
- **Đồng bộ với filter/sort**: thay bộ lọc cần reset page key và bỏ kết quả đến muộn của truy vấn cũ.

Không chỉ “tải trang tiếp khi đang hiển thị hàng cuối” bằng index path rồi append vô điều kiện: nếu hai callback cùng nhìn thấy hàng cuối, ứng dụng có thể request cùng trang hai lần.

### 10.2. Hợp đồng tải trang theo query identity

Một trạng thái hợp lý có thể gồm:

~~~text
query = (searchText, filter, sortOrder)
pageKey = token/cursor do nguồn dữ liệu cấp
generation = phiên truy vấn tăng khi query đổi
isLoadingNextPage = true/false
hasMore = true/false
items = snapshot ID đã được xác nhận
error = lỗi thuộc lần tải nào
~~~

Khi người dùng đổi `searchText`, tăng generation và **không nhận response của generation cũ** vào dữ liệu mới. Đối với server cursor, dùng token theo hợp đồng backend; không giả định chỉ tăng `pageNumber` là đủ khi dữ liệu bị thêm/xóa liên tục.

Để tránh trùng item ở ranh giới trang, dùng ID ổn định để merge và có chính sách cập nhật/loại bỏ bản trùng. **Snapshot UI chỉ là phép biểu diễn**, nó không thay thế quy tắc dữ liệu ở repository.

### 10.3. Offline-first với danh sách đã cache

Một chiến lược đáng cân nhắc:

~~~mermaid
sequenceDiagram
    participant UI as UITableView / RecyclerView
    participant VM as Screen state
    participant DB as Local DB
    participant API as Server
    UI->>VM: Mở danh sách
    VM->>DB: Observe cache / query
    DB-->>VM: Danh sách local
    VM-->>UI: Snapshot A
    VM->>API: Refresh khi điều kiện cho phép
    API-->>VM: Kết quả / lỗi
    VM->>DB: Ghi transaction / metadata
    DB-->>VM: Dữ liệu đã cập nhật
    VM-->>UI: Snapshot B theo stable ID
~~~

Nếu không có mạng, UI vẫn có thể hiển thị ghi chú đã lưu và cho biết dữ liệu **chưa được làm mới từ server**. Một việc lưu mới có thể hiển thị ngay sau local commit cùng trạng thái pending; khi được server chấp nhận, cập nhật badge thông qua row reconfigure hoặc DiffUtil, không tạo một hàng thứ hai.

**Không hứa danh sách đang hiện tự động đồng bộ khi app đã bị đình chỉ** chỉ vì table/collection view đã bật prefetch. Công việc nền phải được tổ chức bằng cơ chế iOS/Android phù hợp với loại tác vụ và giới hạn OS.

### 10.4. Core Data/SwiftData và lựa chọn Android Room

Ở iOS, `NSFetchedResultsController` có thể quan sát thay đổi của Core Data fetch và giúp kết nối dữ liệu với UIKit, nhưng vẫn cần bảo đảm **cập nhật nguồn một cách nhất quán** với UITableView/UICollectionView, đặc biệt khi dùng diffable snapshots. Ứng dụng dùng SwiftData hoặc repository khác có thể tự dựng row model/snapshot theo hợp đồng data layer.

Ở Android, Room thường trả `Flow` dữ liệu; ViewModel có thể phát `StateFlow<List<NoteRow>>` và `ListAdapter.submitList`. Khi dữ liệu đủ lớn, Paging 3 hỗ trợ phân trang phối hợp Room và/hoặc API, nhưng chỉ nên thêm khi số lượng dữ liệu hoặc nhu cầu tải thực tế biện minh chi phí.

## 11. Android Views: RecyclerView, Adapter và ViewHolder

`RecyclerView` là thành phần hiển thị danh sách/lưới trong Android Views. Nó tách:

- **`RecyclerView`:** vùng cuộn và cơ chế tái sử dụng item view.
- **`LayoutManager`:** cách bố trí một cột, nhiều cột hoặc bố cục khác.
- **`Adapter`:** ánh xạ dữ liệu thành các ViewHolder.
- **`ViewHolder`:** giữ tham chiếu view của một item để tái sử dụng, không phải nơi giữ nguồn dữ liệu nghiệp vụ.
- **`ItemDecoration`/`ItemAnimator`:** thêm khoảng cách, vạch phân cách hoặc animation khi cần.

| UIKit | Android Views | Cách nghĩ tương đương |
|---|---|---|
| `UITableViewCell` / `UICollectionViewCell` | `RecyclerView.ViewHolder` với item view. | Cấu hình view theo model mỗi lần reuse/bind. |
| `UITableViewDataSource` / `UICollectionViewDataSource` | `RecyclerView.Adapter`. | Cấp và bind item. |
| Diffable data source snapshot | `ListAdapter` + `DiffUtil` hoặc `AsyncListDiffer`. | Tính và áp dụng thay đổi theo identity/content. |
| `UICollectionViewLayout` | `LayoutManager`. | Xác định list/grid và cách bố trí. |
| `UITableViewDelegate`/`UICollectionViewDelegate` | Callback trong ViewHolder/Adapter/controller và listener tương ứng. | Trả event cho màn hình/use case. |
| `NSIndexPath` | Adapter position / bindingAdapterPosition. | Vị trí tạm thời, không phải ID nghiệp vụ. |

RecyclerView có những đặc trưng riêng về **binding position**, recycling, adapter nesting, submitList và Fragment view lifecycle. Không nên dịch nguyên API UIKit sang Android theo tên mà bỏ qua hợp đồng của AndroidX.

### 11.1. ListAdapter với DiffUtil

`ListAdapter` sử dụng `DiffUtil` để so sánh danh sách và điều phối cập nhật. Với list immutable và item ổn định, đây thường là lựa chọn ít lỗi hơn tự gọi `notifyDataSetChanged()` sau mọi thay đổi.

Ví dụ Kotlin giản lược:

~~~kotlin
data class NoteRow(
    val id: String,
    val title: String,
    val pendingSync: Boolean
)

class NotesAdapter(
    private val onNoteClicked: (String) -> Unit
) : ListAdapter<NoteRow, NotesAdapter.NoteViewHolder>(DIFF) {

    class NoteViewHolder(
        val binding: ItemNoteBinding
    ) : RecyclerView.ViewHolder(binding.root)

    override fun onCreateViewHolder(
        parent: ViewGroup,
        viewType: Int
    ): NoteViewHolder {
        val binding = ItemNoteBinding.inflate(
            LayoutInflater.from(parent.context),
            parent,
            false
        )
        return NoteViewHolder(binding)
    }

    override fun onBindViewHolder(
        holder: NoteViewHolder,
        position: Int
    ) {
        val row = getItem(position)
        holder.binding.title.text = row.title
        holder.binding.syncState.text =
            if (row.pendingSync) "Chờ đồng bộ"
            else "Đã đồng bộ"

        holder.binding.root.setOnClickListener {
            // Không giữ position từ lúc bind:
            val currentPosition = holder.bindingAdapterPosition
            if (currentPosition == RecyclerView.NO_POSITION) {
                return@setOnClickListener
            }
            onNoteClicked(getItem(currentPosition).id)
        }
    }

    companion object {
        private val DIFF = object : DiffUtil.ItemCallback<NoteRow>() {
            override fun areItemsTheSame(
                oldItem: NoteRow,
                newItem: NoteRow
            ): Boolean = oldItem.id == newItem.id

            override fun areContentsTheSame(
                oldItem: NoteRow,
                newItem: NoteRow
            ): Boolean = oldItem == newItem
        }
    }
}
~~~

Ví dụ giả định `item_note.xml` tạo ra `ItemNoteBinding` có TextView `title` và `syncState`, ViewBinding được bật trong Gradle và các import AndroidX cần thiết đã có. Đây không phải một module có thể build độc lập. Nếu có nested adapter/`ConcatAdapter`, phân biệt đúng vị trí binding adapter và absolute adapter position theo API; không dùng position cũ làm ID.

**Hai phép so sánh có ý nghĩa khác nhau:** `areItemsTheSame` quyết định **cùng một bản ghi** dựa vào ID, còn `areContentsTheSame` quyết định **nội dung nhìn thấy hoặc cần bind** có đổi không. Với model có field không ảnh hưởng UI, có thể so sánh chỉ những field cần thiết; đừng dùng mutable list/object bị chỉnh tại chỗ vì DiffUtil yêu cầu dữ liệu được giữ nhất quán trong khi so sánh.

### 11.2. Đưa list mới vào adapter

~~~kotlin
viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.noteRows.collect { rows ->
            notesAdapter.submitList(rows)
        }
    }
}
~~~

`submitList(rows)` nhận **snapshot list mới** từ state holder; không mutate list cũ sau khi submit. `DiffUtil` có thể tính thay đổi bất đồng bộ, rồi cập nhật RecyclerView theo các thao tác cần thiết.

**Không có nghĩa ListAdapter tự đồng bộ database.** Nó chỉ biểu diễn List mà ViewModel cung cấp. Khi người dùng xóa item, click event gửi ID cho use case; repository phát list mới; adapter sẽ được cập nhật. Nếu cần optimistic UI, policy rollback phải nằm ở state holder/repository rõ ràng.

### 11.3. Chọn LayoutManager và khoảng cách

~~~kotlin
recyclerView.layoutManager = LinearLayoutManager(requireContext())
recyclerView.adapter = notesAdapter

// Với màn hình grid khi không gian thực sự đủ:
recyclerView.layoutManager =
    GridLayoutManager(requireContext(), 2)
~~~

Đây là **hai lựa chọn thay thế** cho cùng RecyclerView chứ không phải yêu cầu lần lượt chạy cả hai. Khi thay đổi số cột, cần xem kích thước container và model thiết bị, không cố định “tablet = 3 cột”. `ItemDecoration` giúp khoảng cách; `SpanSizeLookup` cho phép header hoặc item đặc biệt chiếm nhiều cột nếu có nhu cầu.

Không kéo thẳng `UITableView` vào dự án Android để tái sử dụng giao diện: hai nền tảng có hệ view và lifecycle khác nhau. Phần cần chia sẻ là **quy tắc ID, paging, trạng thái UI và hợp đồng dữ liệu**, còn implementation native tuân theo SDK tương ứng.

## 12. Fragment view lifecycle và việc giữ Adapter trên Android

Khi dùng giao diện Android Views, một `Fragment` có thể vẫn còn trong back stack dù **view của Fragment đã bị hủy**. Vì vậy, RecyclerView, ViewBinding, listener và observer phải tuân theo **view lifecycle**.

Ví dụ khung Fragment:

~~~kotlin
class NotesFragment : Fragment(R.layout.fragment_notes) {
    private var _binding: FragmentNotesBinding? = null
    private val binding get() = checkNotNull(_binding)
    private val viewModel: NotesViewModel by viewModels()
    private val notesAdapter = NotesAdapter(
        onNoteClicked = { id -> viewModel.openNote(id) }
    )

    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?
    ) {
        super.onViewCreated(view, savedInstanceState)
        _binding = FragmentNotesBinding.bind(view)
        binding.notesRecyclerView.apply {
            layoutManager = LinearLayoutManager(requireContext())
            adapter = notesAdapter
        }

        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(
                Lifecycle.State.STARTED
            ) {
                viewModel.noteRows.collect { rows ->
                    notesAdapter.submitList(rows)
                }
            }
        }
    }

    override fun onDestroyView() {
        binding.notesRecyclerView.adapter = null
        _binding = null
        super.onDestroyView()
    }
}
~~~

`NotesViewModel` và `openNote(id)` là các lớp/phương thức giả định do app định nghĩa; code lược bỏ import, DI và xử lý lỗi. Ở production, việc đặt adapter là field của Fragment hay tạo mới mỗi lần view được tạo cần được cân nhắc theo cách adapter giữ callback, ViewHolder và trạng thái. Điều quan trọng là **không giữ view/Context cũ ngoài vòng đời**, và listener phải không tiếp tục cập nhật view đã bị hủy.

Quan sát `StateFlow` trong `viewLifecycleOwner.lifecycleScope` với `repeatOnLifecycle(STARTED)` giúp collection dừng khi view không còn ở trạng thái phù hợp; khi view mới xuất hiện, UI có thể nhận list hiện hành mà không cần giữ RecyclerView cũ.

### 12.1. Tương tác sau khi item bị xóa

Một click listener có thể được kích hoạt khi adapter đang thay danh sách. Không dùng `position` lưu từ `onBindViewHolder` để xử lý nhiều giây sau; phải resolve **ID hiện tại** hoặc truyền ID tại thời điểm event với kiểm tra hợp lệ, rồi yêu cầu repository thực hiện action.

`bindingAdapterPosition` có thể trả `RecyclerView.NO_POSITION` khi item không còn vị trí hợp lệ. Đây không phải một lỗi cần bỏ qua bằng cách dùng position cũ; nếu item không còn, không thực hiện action trên item khác.

### 12.2. Dọn ảnh, listener và animation

RecyclerView tái sử dụng ViewHolder khi người dùng cuộn. Nếu row có ảnh tải qua SDK, có thể dùng thư viện image loading có hỗ trợ lifecycle/recycling hoặc tự quản lý request token. Hãy clear ảnh cũ, hủy request phù hợp và kiểm tra ID trước khi bind kết quả đến muộn, tương tự UIKit.

Nếu một adapter giữ tham chiếu Activity, Fragment view hoặc callback chứa ViewBinding, việc đặt RecyclerView adapter thành null chưa chắc giải phóng toàn bộ tham chiếu; cần xác định owner thật của callback/listener. Cũng không nên hủy repository chỉ vì Fragment view bị hủy.

## 13. Chọn item, cuộn và khôi phục trạng thái đúng phạm vi

### 13.1. Selection khác dữ liệu của danh sách

Trong ứng dụng ghi chú, `selectedNoteID` thường là **UI state** của màn hình/cửa sổ, còn `Note` được lưu trong repository. Nếu người dùng lọc khiến ghi chú đang chọn không còn trong tập đang hiển thị, app cần quyết định có giữ lựa chọn, chuyển về danh sách hay hiển thị “không thuộc bộ lọc hiện tại”.

Ví dụ một iPad có hai cửa sổ Sổ tay: cửa sổ A đang chọn ghi chú A, cửa sổ B chọn ghi chú B. Không nên giữ một biến `globalSelectedIndexPath` để dùng chung: hai cửa sổ có thể có bộ lọc, cách sắp xếp và số hàng khác nhau. **Chung dữ liệu nghiệp vụ, tách lựa chọn và trạng thái cuộn theo cửa sổ.**

| State | Nơi nên sở hữu | Gợi ý khôi phục |
|---|---|---|
| Ghi chú đang chọn. | UI state của màn hình/scene, key bằng note ID. | Saved state nhỏ hoặc state restoration theo nền tảng. |
| Vị trí cuộn hiện tại. | Table/collection/RecyclerView + screen state. | Offset/ID anchor hoặc layout manager state theo cơ chế phù hợp. |
| Bộ lọc, từ khóa tìm. | Screen state/ViewModel nếu điều khiển data query. | ID/filter nhỏ có thể lưu khi cần. |
| Ghi chú đã lưu. | Database/repository. | Tải lại từ nguồn bền vững theo ID. |
| Nội dung draft chưa lưu quan trọng. | Editor state và cơ chế autosave/draft bền vững khi cần. | Không chỉ dựa vào offset hoặc trạng thái cell. |
| Token phiên. | Auth service/lưu trữ bảo mật phù hợp. | Không đặt trong list restoration state. |

Không nên lưu **cả danh sách 10.000 hàng vào saved state** chỉ để quay lại cùng vị trí. Lưu định danh/anchor cần thiết, khôi phục dữ liệu từ repository và scroll khi snapshot đầu tiên phù hợp đã xuất hiện.

### 13.2. iOS: state restoration và nhiều cửa sổ

`UITableView` có khả năng tham gia phục hồi một số UI state nếu được cấu hình `restorationIdentifier` và những cơ chế liên quan. Để phục hồi theo item bền vững khi thứ tự thay đổi, có thể cần cung cấp **model association** hoặc tự lưu ID anchor trong state holder. Với `UICollectionView`, cũng phải chọn cách lưu/khôi phục phù hợp với bố cục và collection layout đang dùng.

Một chiến lược thủ công dễ giải thích:

1. Khi màn hình sắp mất trạng thái, ghi `selectedNoteID` và một `visibleAnchorNoteID` nhỏ.
2. Khi màn hình được tạo lại, nhận data snapshot từ repository.
3. Xác nhận ID còn tồn tại sau lọc/sắp xếp; nếu có, resolve **index path mới** rồi restore selection/scroll.
4. Nếu ID không còn, chọn fallback an toàn như đầu danh sách hoặc item gần nhất theo quy tắc sản phẩm.
5. Không khôi phục offset cũ một cách mù quáng khi kích thước cửa sổ iPad đã thay đổi đáng kể.

Với nhiều `UIWindowScene` trên iPadOS, **mỗi scene nên có state điều hướng/scroll riêng**. Đóng cửa sổ A không có nghĩa xóa cache nghiệp vụ hoặc reset cửa sổ B; điều phối repository chung phải kiểm soát concurrency khi hai cửa sổ sửa cùng ghi chú.

### 13.3. Android: saved state và LayoutManager

Trên Android Views, có thể lưu ID chọn/filter bằng `SavedStateHandle`, còn `RecyclerView.LayoutManager` có cơ chế lưu/khôi phục một số trạng thái cuộn khi điều kiện phù hợp. Với adapter cập nhật bất đồng bộ, cần đảm bảo danh sách đã sẵn sàng trước khi state được áp dụng hoặc dùng chính sách khôi phục state của adapter như `StateRestorationPolicy.PREVENT_WHEN_EMPTY` nếu phù hợp.

**Không coi vị trí adapter đã lưu là một ID nghiệp vụ**. Khi dữ liệu đổi do sync hoặc filter, vị trí 18 có thể tương ứng ghi chú khác. Nếu trải nghiệm cần phục hồi chính xác một bản ghi, lưu stable ID và resolve lại vị trí sau khi nhận list mới.

### 13.4. Vòng đời danh sách không phải vòng đời đồng bộ

Một controller/Fragment có thể bị hủy khi user rời màn hình, nhưng một ghi chú đã được xác nhận **lưu trên thiết bị** phải tiếp tục tồn tại; đồng bộ nền có thể được OS thực hiện theo chính sách. Không giữ `UITableView`, `UICollectionView` hoặc `RecyclerView` làm callback target của tác vụ dài hạn.

Nên để worker/sync service cập nhật repository và những màn hình đang hoạt động quan sát state mới; khi một màn hình quay lại, nó nhận bản chụp dữ liệu hiện tại. Đây là nguyên tắc dùng được cho iOS UIKit, Android Views và cả framework giao diện khai báo.

## 14. Kiểm thử UI danh sách và lớp dữ liệu

### 14.1. Ma trận tình huống quan trọng

| Tình huống | Kết quả mong muốn | Lỗi thường được phát hiện |
|---|---|---|
| Tạo một list từ 0 → 1 → 100 item. | Empty/loading/content rõ ràng, không crash. | Mất đồng bộ số hàng hoặc snapshot sai. |
| Xóa item thứ 3 khi đang cuộn. | Xóa đúng **ID**, item còn lại không nhảy state sai. | Lưu index path cũ, cell bị reuse. |
| Sắp xếp danh sách đang có item được chọn. | Selection đi theo ID hoặc fallback theo policy. | Chọn nhầm item vì vị trí đổi. |
| Đổi `pendingSync` mà ID giữ nguyên. | Badge và subtitle cập nhật ngay. | Diffable snapshot không reconfigure cell nội dung cũ. |
| Tìm kiếm rất nhanh rồi xóa query. | Chỉ hiển thị kết quả query hiện hành. | Response đến muộn ghi đè state mới. |
| Cuộn ảnh rất nhanh qua 100 item. | Ảnh đúng ID, placeholder rõ, không quá bộ nhớ. | Kết quả ảnh A gán vào cell B. |
| Đóng màn hình khi đang tải. | Không callback vào view/controller cũ. | Leak, crash, request không được hủy/điều phối. |
| Xoay máy hoặc đổi iPad window width. | Layout tự điều chỉnh, giữ dữ liệu và selection. | Số cột fixed, constraints không hợp lệ. |
| Android Fragment vào back stack rồi quay lại. | View được tạo mới, adapter và collector hợp lệ. | Giữ binding/observer của view đã hủy. |
| Offline thêm ghi chú và mở lại app. | Ghi chú vẫn có, trạng thái chờ sync đúng. | Chỉ thêm row vào UI mà không lưu database. |
| Server trả ACK của revision cũ. | Revision mới vẫn pending. | Báo đã sync sai, mất thao tác mới. |
| Hai cửa sổ iPad cùng đổi một ghi chú. | Cập nhật/shared data nhất quán, xử lý conflict. | Lưu đè last-write-wins ngoài ý muốn. |
| Dữ liệu 20.000 item và ảnh có kích thước lớn. | Cuộn ổn định, RAM/CPU trong budget. | Decode ảnh full-size, reloadData quá thường xuyên. |
| Dynamic Type/VoiceOver/TalkBack. | Hàng dễ đọc, label đúng, thao tác không chỉ dựa màu. | Text bị cắt, button/accessory không thể truy cập. |

### 14.2. Unit test cho snapshot từ ID ổn định

Trước khi chạy UI test, có thể kiểm thử hàm **biến dữ liệu nghiệp vụ thành snapshot order**, độc lập UIKit:

~~~swift
import Foundation
import XCTest

struct NoteSummary {
    let id: UUID
    let title: String
    let pending: Bool
}

func sortedIDs(_ notes: [NoteSummary]) -> [UUID] {
    notes.sorted {
        if $0.pending != $1.pending {
            return $0.pending && !$1.pending
        }
        return $0.title.localizedStandardCompare(
            $1.title
        ) == .orderedAscending
    }.map(\.id)
}

final class NoteOrderTests: XCTestCase {
    func testPendingNotesAppearFirst() {
        let a = UUID()
        let b = UUID()
        let ids = sortedIDs([
            NoteSummary(id: a, title: "B", pending: false),
            NoteSummary(id: b, title: "A", pending: true)
        ])
        XCTAssertEqual(ids, [b, a])
    }
}
~~~

Ví dụ kiểm tra một quy tắc sort. Đối với dữ liệu có cùng title, nên có **secondary sort key** (như ID hoặc timestamp ổn định) để thứ tự không dao động giữa các snapshot. Unit test không chứng minh UIKit đã áp dụng snapshot đúng; cần thêm UI/integration test ở tầng tương ứng.

### 14.3. iOS: XCTest/XCUITest và test nhiều dạng layout

Các phép thử nên bao phủ:

1. **UITableView diffable:** thêm/xóa/di chuyển/reconfigure item, nhận đúng ID khi chạm/swipe.
2. **UICollectionView:** list/grid, self-sizing, header và accessory; cùng data snapshot thể hiện đúng khi đổi layout.
3. **Ảnh bất đồng bộ:** giả lập request A trả về sau request B và kiểm tra cell không hiển thị ảnh A khi đang đại diện B.
4. **Navigation/state restoration:** trở lại danh sách sau khi detail được pop, chọn ID đã đổi vị trí.
5. **iPad multiwindow:** hai scene có filter/selection khác nhau và nhận data update chung đúng.
6. **Accessibility:** VoiceOver label, kích thước chữ lớn, Dynamic Type, thao tác không chỉ dùng hover.

Trong XCUITest, dùng identifier và semantic UI ổn định để tìm nút/hàng; **đừng ràng buộc test với tọa độ pixel cứng**, vì chiều rộng iPad window, insets và bản OS thay đổi. Một số thao tác quản lý cửa sổ hệ thống có thể cần kiểm thử thủ công có bằng chứng bổ sung.

### 14.4. Android: Espresso và kiểm thử Adapter

Với RecyclerView, có thể sử dụng Espresso `RecyclerViewActions` để cuộn đến item tương ứng, kiểm tra text/click; kết hợp unit test `DiffUtil.ItemCallback` và integration test Flow từ Room. Cần bao phủ:

- `areItemsTheSame` đúng theo ID và `areContentsTheSame` phản ánh thay đổi subtitle/badge.
- Fragment vào back stack rồi quay lại không có observer trùng hoặc ViewBinding cũ.
- Dataset thay đổi khi user đang click không gây `IndexOutOfBoundsException` hoặc thao tác nhầm item.
- Phân trang báo loading/error/retry đúng; dữ liệu cũ không ghi đè query mới.

Không chỉ test **ListAdapter** bằng việc gọi `submitList` một lần trên một list không đổi; những lỗi quan trọng xuất hiện khi **thứ tự, nội dung và vòng đời cùng thay đổi**.

## 15. Hiệu năng, accessibility và tối ưu có đo đạc

### 15.1. Các chi phí chính của một danh sách

| Chi phí | Biểu hiện | Hướng xử lý |
|---|---|---|
| Tạo cell/ViewHolder quá nhiều. | Cuộn giật, allocation tăng. | Đăng ký reuse đúng, tránh tạo view nặng trong bind. |
| Tính toán/sắp xếp dữ liệu trên main thread. | Đơ khi refresh list. | Chuyển việc nặng sang data layer; UI cập nhật trên main thread/actor. |
| Decode ảnh kích thước gốc. | RAM tăng mạnh, frame drop. | Thumbnail, downsample, cache có giới hạn. |
| Snapshot hoặc reload quá thường xuyên. | Animation trùng, scroll nhảy, tốn CPU. | Gom emission theo state phù hợp, diff theo ID, reconfigure content nhỏ. |
| Bố cục cell tự tính phức tạp. | Auto Layout liên tục, height không ổn định. | Constraints nhất quán, estimated size hợp lý và profile. |
| Mạng request trùng trong prefetch/paging. | Pin/dữ liệu di động tăng, trễ cao. | Deduplication, cancel consumer, cache, page generation. |
| Rò tài nguyên sau màn hình đóng. | RAM không giảm, callback nhiều lần. | Dọn observer/listener, kiểm tra retain cycles và view lifecycle. |
| Hiển thị quá nhiều item không cần thiết. | List khổng lồ tải lâu, tìm khó. | Search/filter/paging và cache theo nhu cầu. |

Các công cụ hữu ích gồm Xcode Instruments (Time Profiler, Allocations, Leaks), Android Studio Profiler, System Trace/Perfetto và các test đo scroll. **Không lấy số lượng cell tạo ra làm chỉ số duy nhất**: các khung hình chậm còn có thể do ảnh, layout, mạng hoặc mã nghiệp vụ trên main thread.

### 15.2. Kiểm soát số lần cập nhật UI

Nếu trạng thái sync phát hàng trăm thay đổi nhỏ trong một giây, việc áp snapshot đầy đủ mỗi lần có thể khiến UI khó theo dõi hoặc giật. Có thể:

- Chỉ phát những field mà UI thực sự quan tâm.
- Gom cập nhật nhỏ khi nghiệp vụ cho phép, **không làm mất thông tin quan trọng**.
- Reconfigure các ID nội dung đổi thay vì rebuild cả list khi cấu trúc không đổi.
- Với Android, dùng ListAdapter/diff trên snapshot immutable thay vì gọi `notifyDataSetChanged()` cho mọi thay đổi.
- Với ảnh, cập nhật đúng cell/token hiện đang đại diện ID, không chạy `reloadData()` cho cả màn hình mỗi khi một ảnh tải xong.

Không nên debounce mọi dữ liệu một cách mù quáng: **lệnh xóa, trạng thái lỗi hoặc xác nhận thanh toán** có thể cần phản hồi ngay. Quyết định tối ưu phải dựa trên semantics và kết quả đo.

### 15.3. Accessibility

Trong bảng/lưới, người dùng VoiceOver/TalkBack cần biết:

- Tên và nội dung quan trọng của item, ví dụ “Ghi chú cuộc họp, chờ đồng bộ”.
- Phần tử có thể mở chi tiết, chọn hoặc thực hiện action gì.
- Trạng thái chỉ thị bằng màu có **nhãn bằng chữ hoặc accessibility value**, không dựa vào màu duy nhất.
- Nội dung dài có thể mở rộng theo Dynamic Type/font scaling thay vì bị cắt.
- Mục tiêu chạm có kích thước và khoảng cách phù hợp; swipe action có phương thức thay thế nếu cần.

Với iPad và bàn phím ngoài, đảm bảo focus/selection và lệnh keyboard có ý nghĩa. Trên Android, chú ý TalkBack và semantic ordering của các view con trong ViewHolder. Với grid, thứ tự đọc cần dễ hiểu dù vị trí hiển thị thay đổi theo số cột.

### 15.4. Đừng để UI giả định đặc trưng thiết bị

Trên iPhone, màn hình danh sách thường hẹp; trên iPad rộng, collection grid có thể có nhiều cột. Nhưng iPad có thể chạy trong một cửa sổ rất hẹp và Android tablet có thể thay đổi kích thước cửa sổ theo chế độ đa nhiệm.

Thiết kế theo **không gian container**, test với chữ lớn, bàn phím và màn hình được resize. Không tạo dữ liệu nghiệp vụ riêng chỉ vì layout chuyển từ list sang grid; ID, selection và repository phải tiếp tục nhất quán.

## 16. Các lỗi triển khai thường gặp

| Sai lầm | Tại sao sai? | Cách điều chỉnh |
|---|---|---|
| Dùng index path/adapter position làm ID. | Vị trí đổi khi lọc/sort/xóa. | Resolve ID hiện hành, giữ ID ổn định từ domain. |
| Diffable snapshot chỉ chứa ID, nhưng model đổi mà không reconfigure. | Cell hiện có vẫn hiển thị nội dung cũ. | Cập nhật row model rồi `reconfigureItems`/`reloadItems` đúng phiên bản. |
| Tạo `CellRegistration` bên trong cell provider. | Phá cơ chế reuse, có thể gây exception. | Tạo registration một lần khi cấu hình data source. |
| Dùng ID mới ngẫu nhiên mỗi lần reload list. | UI xem mọi hàng như item mới, mất selection/state. | Giữ ID ổn định qua các bản ghi. |
| Có item ID trùng trong snapshot. | Diffable không biểu diễn một item duy nhất rõ ràng. | Kiểm tra uniqueness và quy tắc merge từ repository. |
| Cấu hình cell chỉ sửa vài field, không clear state cũ. | Ảnh/badge/selection từ item trước xuất hiện sai. | Bind toàn bộ trạng thái; placeholder + cleanup reuse. |
| Ảnh tải về cập nhật cell theo index path cũ. | Cell có thể đang đại diện item khác. | Kiểm tra ID/request token trước khi set image. |
| Gọi `reloadData` sau mỗi ký tự tìm kiếm. | UI nhảy, tốn render, khó giải thích state. | Query state, debounce phù hợp và diff/snapshot theo ID. |
| Prefetch tải cả album và không hủy gì. | Tốn mạng, pin, RAM và cache. | Giới hạn budget, cancellation/deduplication. |
| Chỉ cập nhật mảng của controller khi người dùng xóa. | Lệch database, mất dữ liệu khi mở lại. | Use case/repository phát state mới; UI phản ánh. |
| `RecyclerView` giữ adapter/binding cũ sau `onDestroyView`. | Memory leak và callback cập nhật view đã hủy. | Dọn view-specific references, collect theo view lifecycle. |
| Mutable list bị sửa tại chỗ sau `submitList`. | DiffUtil có thể so sai, thiếu notification. | Snapshot immutable và cấp list mới. |
| Đặt thao tác mạng trong `onBindViewHolder` mà không cache/cancel. | Request lặp khi cuộn, kết quả sai row. | Image loader có kiểm soát và tầng data rõ. |
| Chạy sort/parse ảnh lớn trên UI thread. | Freeze và frame drop. | Tính ở data/background thread; main actor chỉ cập nhật UI. |
| Không test iPad window hẹp / font lớn. | Layout vỡ, cắt nội dung hoặc nút không truy cập được. | Bố cục thích ứng, accessibility test. |
| Dùng list view để giữ hàng đợi sync. | Đóng màn hình làm mất trạng thái nghiệp vụ. | Queue trong repository/database, worker độc lập UI. |

## 17. Bài thực hành: một nguồn dữ liệu, hai cách hiển thị

**Đề bài:** xây tính năng xem ghi chú offline trên iOS UIKit với hai chế độ:

- **Chế độ danh sách:** tiêu đề + trạng thái đồng bộ dưới dạng hàng.
- **Chế độ lưới:** ảnh thumbnail + tiêu đề khi đủ không gian.

Đồng thời phác thảo implementation Android dùng RecyclerView để hai nền tảng giữ cùng hợp đồng dữ liệu.

### 17.1. Dữ kiện giả định

Có sáu ghi chú, ID cố định như sau:

| ID | Tiêu đề | `pendingSync` | Có ảnh |
|---|---|---|---|
| `N-101` | Họp nhóm | true | Không |
| `N-102` | Đơn hàng | false | Có |
| `N-103` | Ý tưởng giao diện | true | Có |
| `N-104` | Lịch kiểm tra | false | Không |
| `N-105` | Ghi chú khách hàng | false | Có |
| `N-106` | Việc cần làm | true | Không |

Trong ví dụ, ID dạng chuỗi có thể dùng trực tiếp nếu hệ thống bảo đảm duy nhất; không nhất thiết chuyển thành `UUID`. Dữ liệu ảnh là URI/key được giải quyết qua adapter; đừng nhúng bitmap nguyên bản vào snapshot.

### 17.2. Các bước cần triển khai

1. Định nghĩa `NoteRow` với `id`, `title`, `pendingSync` và `thumbnailKey` tùy chọn.
2. Tạo repository giả phát danh sách ban đầu và các phiên bản thay đổi; chọn **ID là identity**.
3. Với iOS, hiển thị list bằng UITableView diffable hoặc UICollectionView list; hiển thị grid bằng UICollectionView compositional layout.
4. Tạo cell registration bên ngoài cell provider và cấu hình lại toàn bộ trạng thái sau reuse.
5. Phát event chọn/xóa dưới dạng `noteId`, không lưu index path cho callback đến muộn.
6. Giả lập `N-101` từ pending chuyển thành synced **không đổi ID**, xác minh badge đổi.
7. Giả lập sắp xếp lại danh sách và chèn `N-107` vào đầu; xác minh selection/thumbnail không chuyển nhầm item.
8. Giả lập ảnh `N-103` trả về chậm sau khi cell đã reuse thành `N-105`; xác minh UI không hiển thị sai ảnh.
9. Cho UI mở ở iPhone hẹp và iPad window rộng/hẹp; grid chọn số cột theo container, không theo tên thiết bị.
10. Phác thảo Android `ListAdapter + DiffUtil`, test `areItemsTheSame`/`areContentsTheSame` và dọn RecyclerView khi Fragment view bị hủy.

### 17.3. Tiêu chí nghiệm thu

- Cùng sáu ghi chú, chế độ list và grid phản ánh đúng ID cùng trạng thái.
- Thay `pendingSync` không tạo bản ghi mới và không cần reload toàn bộ danh sách.
- Event chọn/xóa tác động đúng ID ngay cả khi list đã sắp xếp lại.
- Ảnh bất đồng bộ không xuất hiện trên cell của một ID khác.
- Sau khi chuyển màn hình, quay lại hoặc resize, UI có dữ liệu mới từ repository, không dựa vào cell cũ.
- Với giả lập mạng offline, UI vẫn hiển thị ghi chú đã lưu và phân biệt pending/synced.
- XCUITest/Espresso có thể chọn item theo accessibility/semantic identifier ổn định và xác nhận hành vi.

### 17.4. Hướng giải quyết để tự đối chiếu

Một phương án đúng có thể chọn **UITableView cho list** và **UICollectionView cho grid**, cả hai quan sát cùng `NotesRepository`. Controller/state holder biến dữ liệu thành snapshot với ID ổn định; khi đồng bộ thay trạng thái, cập nhật row model rồi reconfigure nội dung. Đối với ảnh, mỗi request gắn với note ID, có placeholder và cancellation/token. Android dùng RecyclerView + ListAdapter với DiffUtil, và Fragment quan sát Flow theo viewLifecycleOwner.

Một phương án khác dùng **chỉ UICollectionView** cho cả list/grid bằng hai bố cục hoặc các section thích ứng cũng hợp lệ nếu được kiểm chứng trên iPhone/iPad. Mục tiêu không phải chứng minh một API luôn “tốt nhất”, mà là thể hiện **đúng source of truth, item identity, cập nhật và vòng đời view**.

## 18. Checklist thiết kế danh sách trước khi phát hành

### A. Kiến trúc và mô hình dữ liệu

- [ ] Đã xác định **nguồn dữ liệu có thẩm quyền**; cell/ViewHolder không lưu bản sao nghiệp vụ duy nhất.
- [ ] Mỗi item có **ID duy nhất, ổn định** qua refresh, lọc, sắp xếp và đồng bộ.
- [ ] Dữ liệu phục vụ hiển thị được tách khỏi object database/HTTP response khi cần.
- [ ] Tập item và thứ tự snapshot được tính từ trạng thái nhất quán; không append trực tiếp từ nhiều nguồn không điều phối.
- [ ] Các action mở/xóa/sửa dùng ID, không dựa trên index path/adapter position đã cũ.
- [ ] Có trạng thái loading, empty, error, refreshing, offline và pending sync rõ ràng theo yêu cầu sản phẩm.
- [ ] Khi dữ liệu nghiệp vụ thay đổi, screen state phát bản chụp mới đúng; UI không dựa vào reference cell cũ.

### B. iOS UIKit

- [ ] Chọn UITableView hoặc UICollectionView dựa trên bố cục và ràng buộc dự án, không chỉ theo thói quen.
- [ ] Data source, delegate, cell registration và layout có owner/lifetime rõ.
- [ ] Diffable snapshot có section/item identifiers hợp lệ, không trùng lặp.
- [ ] Thay đổi nội dung item giữ nguyên ID được reconfigure/reload khi cần; cập nhật cấu trúc dùng snapshot.
- [ ] Không tạo CellRegistration mới trong mỗi lần cell provider chạy.
- [ ] Tải ảnh bất đồng bộ không set ảnh vào cell đã reuse cho ID khác.
- [ ] Khi iPad window thay đổi kích thước, list/grid vẫn hoạt động với Dynamic Type và accessibility.
- [ ] Navigation/selection/scroll per scene được giữ ở phạm vi đúng; deep link dùng document ID.
- [ ] Có test snapshot, list state, lựa chọn hàng, swipe/context menu và nhiều cửa sổ khi app hỗ trợ.

### C. Android Views

- [ ] RecyclerView dùng LayoutManager phù hợp với list/grid và kích thước container.
- [ ] Adapter/ViewHolder chỉ bind UI; click chuyển ID cho state holder/use case.
- [ ] `DiffUtil.areItemsTheSame` dựa ID; `areContentsTheSame` phản ánh field ảnh hưởng UI.
- [ ] `submitList` nhận list snapshot nhất quán, không mutate dữ liệu trong lúc DiffUtil chạy.
- [ ] Fragment dùng `viewLifecycleOwner` để quan sát Flow/LiveData; dọn binding và adapter ở `onDestroyView()`.
- [ ] Đã thử item bị xóa/sắp xếp khi user click; không dùng vị trí lỗi thời hoặc bỏ qua `NO_POSITION`.
- [ ] Có test emulator/thiết bị cho rotation, memory leak, mạng chậm và ảnh trả về muộn.

### D. Vận hành và chất lượng

- [ ] Có chính sách phân trang/cache/prefetch/cancellation theo chi phí mạng, pin và RAM.
- [ ] Không chạy I/O nặng hoặc decode ảnh lớn trên main/UI thread.
- [ ] Accessibility label mô tả nội dung/trạng thái và hành động, không chỉ dựa màu.
- [ ] Dữ liệu offline và hàng đợi sync tồn tại sau khi danh sách/controller bị hủy.
- [ ] Các phép thử dữ liệu lớn, nâng phiên bản database, đồng bộ response cũ và khôi phục app đã được thực hiện khi cần.
- [ ] Hiệu năng cuộn, kích thước ảnh và bộ nhớ được đo trên thiết bị mục tiêu, không chỉ simulator.
- [ ] Không đưa token backend/credential đặc quyền vào cell, log hoặc bundle mobile; auth/authorization được kiểm soát tại các tầng thích hợp.

## 19. Câu hỏi tự kiểm tra

**Câu 1.** Một màn hình iOS hiển thị 20 dòng nhiệm vụ đơn giản. Khi nào nên chọn `UITableView`, và khi nào `UICollectionView` list layout vẫn có lợi?

**Câu 2.** Trong diffable data source, việc đổi tiêu đề ghi chú `N-101` nhưng giữ nguyên ID có chắc chắn làm cell cũ hiển thị tiêu đề mới khi chỉ apply snapshot ID không? Cần làm gì?

**Câu 3.** Tại sao dùng `IndexPath(row: 4, section: 0)` để lưu “ghi chú đang chọn” trong database là sai?

**Câu 4.** Một cell tải ảnh A, sau đó được reuse cho B. Request ảnh A trả về muộn. Cần có ít nhất hai biện pháp nào để tránh ảnh A xuất hiện trên B?

**Câu 5.** `UICollectionView` khác `UITableView` ở điểm nào quan trọng cho gallery ảnh? Có thể dùng UICollectionView để tạo list thuần không?

**Câu 6.** Một developer tạo `UICollectionView.CellRegistration` bên trong cell provider mỗi khi được yêu cầu cell. Vì sao đây không phải cách triển khai reuse đúng?

**Câu 7.** Với Android `ListAdapter`, hai hàm `areItemsTheSame` và `areContentsTheSame` nên trả lời hai câu hỏi khác nhau nào?

**Câu 8.** `NotesFragment` vào back stack, view bị hủy, nhưng Adapter và Flow collector vẫn giữ tham chiếu binding cũ. Cần thay đổi owner và cleanup ra sao?

**Câu 9.** Khi người dùng gõ rất nhanh ba truy vấn A, B, C và response A trả về sau C, vì sao chỉ dùng diffable snapshot/ListAdapter không bảo đảm kết quả đúng?

**Câu 10.** Một ứng dụng cập nhật cell trực tiếp để ghi “Đã đồng bộ” sau khi ghi Room thành công nhưng chưa có xác nhận server. Vấn đề thuộc UI hay logic nghiệp vụ? Cần thiết kế trạng thái nào?

**Câu 11.** Một iPad mở cùng danh sách ghi chú trong hai cửa sổ với hai bộ lọc khác nhau. Nên dùng chung gì và không nên dùng chung gì?

**Câu 12.** Vì sao tải toàn bộ ảnh gốc và gọi `reloadData()` cho mỗi thumbnail hoàn tất là cách tốn tài nguyên? Những chỉ số nào giúp xác nhận cần tối ưu?

### Gợi ý tự đối chiếu

1. UITableView phù hợp list hàng/section đơn giản với tương tác tiêu chuẩn. UICollectionView list layout phù hợp nếu muốn cùng framework quản lý nhiều dạng layout, section tùy biến hoặc chuyển list/grid sau này, nhưng có chi phí cấu hình riêng.
2. Không chắc; diffable chủ yếu dựa trên identifier. Cập nhật row model hiện hành rồi reconfigure/reload đúng ID khi nội dung thay đổi, theo phiên bản iOS hỗ trợ.
3. Index path là **vị trí hiển thị tạm thời**, thay đổi sau lọc/sort/xóa. Lưu stable note ID và resolve lại index path khi cần.
4. Hủy request/consumer khi reuse nếu SDK cho phép, đồng thời dùng represented ID hoặc request token để bỏ kết quả của A trước khi cập nhật view B; clear ảnh/placeholder khi bind lại.
5. UICollectionView có layout linh hoạt cho grid và section hỗn hợp; có thể tạo list thông qua compositional list layout và list cell. UITableView thiên về danh sách dạng hàng.
6. Registration nên được tạo khi cấu hình data source; tạo trong provider phá lợi ích reuse và có thể gây exception trên các bản iOS liên quan.
7. `areItemsTheSame` kiểm tra **cùng identity** (thường ID); `areContentsTheSame` kiểm tra những nội dung UI cần cập nhật. Không mutate list sau khi submit.
8. Collect/observe theo **`viewLifecycleOwner`**, dọn view-specific adapter/listener/binding trong **`onDestroyView()`** và không để callback giữ view cũ.
9. Diff/snapshot chỉ phản ánh **trạng thái mà controller đưa vào**, không quyết định response nào còn đúng. State holder/repository cần query generation, cancellation hoặc loại response lỗi thời.
10. Lỗi **ngữ nghĩa dữ liệu và UI state**: local commit không phải server ACK. Cần phân biệt `PENDING_SYNC`, `SYNCING`, `SYNCED`, lỗi và revision được xác nhận; UI render từ repository.
11. Chia sẻ repository/database và auth/session service có concurrency rõ; tách per-scene selection, filter, scroll và điều hướng. Tránh singleton vị trí/selection.
12. Full-size image decode tốn RAM/CPU, reload cả list gây render/animation không cần thiết. Dùng thumbnail/downsample/cache, reconfigure cell hiện hành; đo frame time, RAM, allocation, cache hit và thời gian tải.

## 20. Tài liệu tham khảo và kết luận

Các nguồn chính thức để tra cứu theo phiên bản iOS/Android và deployment target đang dùng:

### Apple — UIKit

- [UITableView — Apple Developer Documentation](https://developer.apple.com/documentation/uikit/uitableview)
- [UICollectionView — Apple Developer Documentation](https://developer.apple.com/documentation/uikit/uicollectionview)
- [UICollectionViewCompositionalLayout — Apple Developer Documentation](https://developer.apple.com/documentation/uikit/uicollectionviewcompositionallayout)
- [UICollectionLayoutListConfiguration — Apple Developer Documentation](https://developer.apple.com/documentation/uikit/uicollectionlayoutlistconfiguration-swift.struct)
- [Updating collection views using diffable data sources](https://developer.apple.com/documentation/UIKit/updating-collection-views-using-diffable-data-sources)
- [Implementing modern collection views](https://developer.apple.com/documentation/UIKit/implementing-modern-collection-views)
- [UICollectionView CellRegistration](https://developer.apple.com/documentation/uikit/uicollectionview/cellregistration)
- [Prefetching collection view data](https://developer.apple.com/documentation/uikit/prefetching-collection-view-data)
- [UITableView reconfigureRows(at:)](https://developer.apple.com/documentation/uikit/uitableview/reconfigurerows%28at%3A%29)
- [UITableViewDiffableDataSource](https://developer.apple.com/documentation/uikit/uitableviewdiffabledatasource)
- [UICollectionViewDiffableDataSource](https://developer.apple.com/documentation/uikit/uicollectionviewdiffabledatasource)

### Android — Views và dữ liệu

- [Create dynamic lists with RecyclerView — Android Developers](https://developer.android.com/develop/ui/views/layout/recyclerview)
- [DiffUtil — Android API reference](https://developer.android.com/reference/androidx/recyclerview/widget/DiffUtil)
- [ListAdapter — Android API reference](https://developer.android.com/reference/androidx/recyclerview/widget/ListAdapter)
- [Fragment view lifecycle — Android Developers](https://developer.android.com/guide/fragments/lifecycle)
- [Lifecycle-aware coroutines — Android Developers](https://developer.android.com/topic/libraries/architecture/coroutines)
- [Room — Android Developers](https://developer.android.com/training/data-storage/room)
- [Paging 3 — Android Developers](https://developer.android.com/topic/libraries/architecture/paging/v3-overview)

**Lưu ý thực thi:** mã Swift/Kotlin trong bài dùng để dạy về identity, view reuse và cấu trúc cập nhật. Các đoạn được lược bỏ import, tệp layout, DI, xử lý lỗi hoặc một số khai báo liên quan để giữ trọng tâm; khi đưa vào dự án thật phải kiểm tra API availability, mục tiêu iOS/Android, vòng đời, concurrency và hỗ trợ test. Đừng coi phiên bản API trong ví dụ là lời khẳng định về bộ SDK mới nhất; điều kiện sử dụng phụ thuộc phiên bản công cụ và nền tảng dự án.

**Kết luận:** `UITableView`, `UICollectionView` và `RecyclerView` đều giúp hiển thị nhiều item hiệu quả bằng cách tái sử dụng cell/view, nhưng **chúng không thay thế nguồn dữ liệu có thẩm quyền hoặc quy tắc nghiệp vụ**. Chọn UIKit table view cho danh sách đơn giản, collection view cho list/grid linh hoạt, và RecyclerView khi dùng Android Views. Hãy duy trì **ID ổn định**, cập nhật cấu trúc bằng diff/snapshot, cấu hình lại nội dung cell sau reuse, hủy hoặc bỏ callback ảnh đến muộn, và quản lý sự kiện bằng ID thay vì index path. Khi kết hợp với repository, lưu trữ ngoại tuyến, vòng đời màn hình, kiểm thử và khả năng tiếp cận, danh sách sẽ ổn định cả khi dữ liệu tăng, mạng thay đổi, thiết bị xoay hoặc cửa sổ được thu nhỏ.
