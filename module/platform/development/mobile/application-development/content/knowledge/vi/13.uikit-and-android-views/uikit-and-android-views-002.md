# Quản lý danh sách tái sử dụng bằng RecyclerView

> **Chương:** UIKit và Android Views  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS; sử dụng SDK gốc, vòng đời, quyền truy cập, dữ liệu ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích cơ chế tái sử dụng View của **RecyclerView**, không tạo một cây View riêng cho mọi bản ghi của danh sách lớn.
2. Phân biệt **Adapter**, **ViewHolder**, **LayoutManager**, **RecycledViewPool**, **ItemDecoration**, **ItemAnimator** và **DiffUtil**.
3. Tạo danh sách Android Views bằng XML/Kotlin, **ListAdapter** và **DiffUtil.ItemCallback**.
4. Phát click, long press và lựa chọn item bằng **ID ổn định** thay vì vị trí đã lỗi thời.
5. Cập nhật list bất biến khi thêm, xóa, sửa hoặc sắp xếp; không làm dính badge/checkbox/ảnh của item cũ khi ViewHolder được tái sử dụng.
6. Nối **ViewModel + StateFlow** vào RecyclerView theo lifecycle và phân biệt UI state với dữ liệu lưu trong repository/Room.
7. Khôi phục vị trí cuộn, quản lý nhiều loại row, dữ liệu phân trang, khả năng truy cập và tối ưu hiệu năng.
8. So sánh nguyên lý recycling trong Android Views với cell reuse của **UITableView/UICollectionView** trên UIKit.

## 1. Bài toán: 10.000 phiếu bảo trì trên thiết bị

Một ứng dụng bảo trì có 10.000 phiếu. Mỗi dòng cần hiển thị:

- Mã thiết bị, ví dụ **EQ-042**.
- Ghi chú.
- Trạng thái **Chờ đồng bộ**, **Đang xử lý** hoặc **Đã đồng bộ**.
- Thao tác mở chi tiết hoặc chọn nhiều phiếu.

Người dùng cuộn nhanh, tìm kiếm, đổi bộ lọc, mở chi tiết rồi quay lại vị trí trước đó. Khi mất mạng, danh sách vẫn phải hiện dữ liệu đã cam kết lưu trên thiết bị.

Nếu tạo toàn bộ 10.000 LinearLayout/TextView trong một ScrollView, ứng dụng dễ tốn bộ nhớ, nhiều chi phí inflate/measure/layout và giật khi cuộn.

**RecyclerView** tối ưu bằng cách chỉ tạo những ViewHolder cần cho vùng đang/sắp hiển thị, rồi **tái sử dụng chúng** khi người dùng cuộn. Điều đó giảm chi phí cây View, nhưng **không tự phân trang**, không tự lưu dữ liệu, cũng không đồng bộ server.

| Trách nhiệm | Chủ sở hữu hợp lý |
|---|---|
| Phiếu đã lưu trên máy, trạng thái pending/synced | Repository + Room/SQLite |
| Bộ lọc, selection, loading/error, event | ViewModel hoặc state holder của màn hình |
| Hiển thị, cuộn, chọn row | RecyclerView/Adapter/ViewHolder |
| Công việc đồng bộ nền khi điều kiện cho phép | Worker/tầng đồng bộ phù hợp |

**Nguyên tắc:** ViewHolder có thể lần lượt hiển thị nhiều phiếu khác nhau. Vì vậy nó **không thể** là nơi giữ trạng thái nghiệp vụ lâu dài.

## 2. Kiến trúc RecyclerView

| Thành phần | Vai trò |
|---|---|
| **RecyclerView** | Vùng chứa scroll, phối hợp layout, recycling, animation và accessibility |
| **RecyclerView.Adapter** | Tạo ViewHolder khi cần, bind model và quản lý thông báo dữ liệu thay đổi |
| **RecyclerView.ViewHolder** | Giữ tham chiếu các View con của một row để dùng lại |
| **LayoutManager** | Bố trí dọc, ngang, grid hoặc kiểu phù hợp |
| **Recycler / RecycledViewPool** | Quản lý các holder có thể tái sử dụng |
| **ItemDecoration** | Khoảng cách, đường chia hoặc trang trí theo item |
| **ItemAnimator** | Hoạt ảnh thay đổi, thêm, xóa, di chuyển item |
| **DiffUtil** | So sánh hai snapshot danh sách để xác định cập nhật |
| **ListAdapter** | Adapter tích hợp AsyncListDiffer và DiffUtil |
| **PagingDataAdapter** | Adapter cho nguồn dữ liệu phân trang bằng Paging |

~~~mermaid
flowchart TD
    A["Repository/StateFlow"] --> B["ListAdapter"]
    B --> C["RecyclerView"]
    C --> D["LayoutManager cần những holder nào?"]
    D --> E{"Có holder tái sử dụng?"}
    E -->|"Có"| G["Bind model vào holder"]
    E -->|"Không"| F["onCreateViewHolder()"]
    F --> G
    G --> H["Row hiển thị"]
    H -->|"Cuộn"| D
    H -->|"Click"| I["Callback với item ID"]
    I --> J["ViewModel / navigation"]
~~~

Sơ đồ chỉ biểu diễn **nguyên lý**. Trong thực tế RecyclerView có cache, scrap, prefetch, animation và pooling; một holder rời viewport không phải lúc nào cũng được recycle ngay.

### 10.000 item có cần 10.000 ViewHolder?

**Không.** Số holder liên quan đến viewport, cache, prefetch, loại item và animation. Một danh sách rất lớn vẫn có thể chỉ cần một số lượng ViewHolder khá nhỏ so với tổng số bản ghi.

Tuy nhiên, nếu Adapter giữ toàn bộ 10.000 bitmap độ phân giải cao trong RAM thì app vẫn có thể thiếu bộ nhớ. Recycling chỉ giải quyết một phần vấn đề, không thay thiết kế data/image loading.

## 3. onCreateViewHolder, onBindViewHolder và onViewRecycled

Ba phương thức cần nhớ:

~~~kotlin
override fun onCreateViewHolder(
    parent: ViewGroup,
    viewType: Int
): TicketViewHolder

override fun onBindViewHolder(
    holder: TicketViewHolder,
    position: Int
)

override fun getItemCount(): Int
~~~

Với **ListAdapter**, số item và currentList đã được quản lý nội bộ; bạn thường không cần override getItemCount.

### onCreateViewHolder: tạo cấu trúc

Ở đây Adapter inflate XML item một lần cho holder mới, tạo holder và giữ tham chiếu đến TextView/ImageView/Button trong holder.

**Không inflate layout lại mỗi lần onBind**, vì bạn sẽ bỏ qua lợi ích tái sử dụng.

### onBindViewHolder: bind dữ liệu hiện tại

Một holder vừa hiển thị phiếu **Đã đồng bộ** có thể được giao cho phiếu **Chờ đồng bộ**. Vì vậy full bind phải **đặt lại toàn bộ trạng thái thị giác**:

- Mã, ghi chú, status.
- Màu, icon, badge, text accessibility.
- Visible/hidden, enabled/disabled.
- Image placeholder/request.
- Checkbox selected, expansion, trạng thái loading.
- Listener click và long click gắn với item mới.

Nếu quên một thuộc tính, trạng thái từ item cũ sẽ **dính** sang item mới.

### onViewRecycled: dọn tài nguyên gắn với holder

Khi một holder được recycle, callback có thể giúp giải phóng request ảnh hoặc tài nguyên tạm theo hợp đồng API.

**Không dùng onViewRecycled làm nơi lưu dữ liệu duy nhất, gọi server, logout hoặc đánh dấu synced.** Hệ thống không bảo đảm mọi holder nhận callback này trước khi process kết thúc.

## 4. Dữ liệu bất biến và ID ổn định

Định nghĩa model:

~~~kotlin
data class MaintenanceTicket(
    val id: Long,
    val deviceCode: String,
    val note: String,
    val status: TicketStatus
)

enum class TicketStatus(val displayLabel: String) {
    PENDING("Chờ đồng bộ"),
    IN_PROGRESS("Đang xử lý"),
    SYNCED("Đã đồng bộ")
}
~~~

Nhãn Việt hóa đặt cứng chỉ để minh họa; app sản phẩm nên dùng string resources.

**id** nhận diện bản ghi. **position** chỉ là vị trí trong list tại một thời điểm:

~~~text
Trước insert:               Sau insert vào đầu:
0 → EQ-042                  0 → EQ-999
1 → EQ-043                  1 → EQ-042
2 → EQ-044                  2 → EQ-043
                            3 → EQ-044
~~~

Nếu click listener giữ position = 1 trước lúc thêm item, sau insert sẽ trỏ sang bản ghi khác. Cần dùng khóa ổn định, không dùng index làm định danh nghiệp vụ.

## 5. XML màn hình Android Views

Ví dụ cần AndroidX RecyclerView, Activity/Lifecycle, Kotlin coroutines/StateFlow tương thích với project.

Trong build.gradle.kts của module, các tọa độ có thể gồm:

~~~kotlin
// Chỉ minh họa tên dependency; dùng version tương thích thực tế.
// implementation("androidx.recyclerview:recyclerview:<version>")
// implementation("androidx.activity:activity-ktx:<version>")
// implementation("androidx.lifecycle:lifecycle-runtime-ktx:<version>")
// implementation("androidx.lifecycle:lifecycle-viewmodel-ktx:<version>")
~~~

Không chép placeholder version trực tiếp vào build. Đây không phải yêu cầu chạy Gradle ở bước viết bài.

### activity_ticket_list.xml

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical">

    <Button
        android:id="@+id/buttonAdd"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:layout_margin="12dp"
        android:text="Thêm phiếu mẫu" />

    <TextView
        android:id="@+id/emptyState"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:padding="24dp"
        android:gravity="center"
        android:text="Chưa có phiếu nào"
        android:visibility="gone" />

    <androidx.recyclerview.widget.RecyclerView
        android:id="@+id/recyclerTickets"
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_weight="1"
        android:padding="8dp"
        android:clipToPadding="false" />

</LinearLayout>
~~~

Trong LinearLayout dọc, height 0dp + weight 1 giúp RecyclerView chiếm không gian còn lại. Empty state cần hiện khi danh sách thực sự rỗng; nếu đang loading, nên có trạng thái loading riêng thay vì báo “Không có phiếu”.

### item_ticket.xml

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:minHeight="72dp"
    android:padding="16dp"
    android:orientation="vertical"
    android:background="?attr/selectableItemBackground"
    android:clickable="true"
    android:focusable="true">

    <TextView
        android:id="@+id/textDeviceCode"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:textStyle="bold"
        android:textSize="16sp" />

    <TextView
        android:id="@+id/textStatus"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:textSize="14sp" />

    <TextView
        android:id="@+id/textNote"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:textSize="14sp" />

</LinearLayout>
~~~

Các resource ID cần đúng tên. Theme phải tương thích với thuộc tính background dùng trong XML. Dùng **wrap_content** cho chiều cao item để hỗ trợ chữ dài và font scale; tránh cố định height quá nhỏ chỉ để trông đồng đều.

## 6. Viết TicketAdapter bằng ListAdapter và DiffUtil

### TicketAdapter.kt

~~~kotlin
package com.example.ticketlist

import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.widget.TextView
import androidx.recyclerview.widget.DiffUtil
import androidx.recyclerview.widget.ListAdapter
import androidx.recyclerview.widget.RecyclerView

class TicketAdapter(
    private val onTicketClick: (Long) -> Unit
) : ListAdapter<
    MaintenanceTicket,
    TicketAdapter.TicketViewHolder
>(TicketDiff) {

    override fun onCreateViewHolder(
        parent: ViewGroup,
        viewType: Int
    ): TicketViewHolder {
        val itemView = LayoutInflater
            .from(parent.context)
            .inflate(R.layout.item_ticket, parent, false)

        return TicketViewHolder(itemView)
    }

    override fun onBindViewHolder(
        holder: TicketViewHolder,
        position: Int
    ) {
        holder.bind(
            ticket = getItem(position),
            onTicketClick = onTicketClick
        )
    }

    class TicketViewHolder(
        itemView: View
    ) : RecyclerView.ViewHolder(itemView) {

        private val codeView: TextView =
            itemView.findViewById(R.id.textDeviceCode)

        private val statusView: TextView =
            itemView.findViewById(R.id.textStatus)

        private val noteView: TextView =
            itemView.findViewById(R.id.textNote)

        fun bind(
            ticket: MaintenanceTicket,
            onTicketClick: (Long) -> Unit
        ) {
            codeView.text = ticket.deviceCode
            statusView.text = ticket.status.displayLabel
            noteView.text = ticket.note.ifBlank {
                "Không có ghi chú"
            }

            itemView.setOnClickListener {
                onTicketClick(ticket.id)
            }
        }
    }

    private companion object TicketDiff :
        DiffUtil.ItemCallback<MaintenanceTicket>() {

        override fun areItemsTheSame(
            oldItem: MaintenanceTicket,
            newItem: MaintenanceTicket
        ): Boolean = oldItem.id == newItem.id

        override fun areContentsTheSame(
            oldItem: MaintenanceTicket,
            newItem: MaintenanceTicket
        ): Boolean = oldItem == newItem
    }
}
~~~

**Điều kiện để ghép vào project:** MaintenanceTicket/TicketStatus ở cùng module, các ID trong XML hợp lệ, AndroidX RecyclerView đã được cài. Ví dụ mới mô tả Adapter; Activity và ViewModel sẽ ở các phần tiếp theo.

### Tại sao ListAdapter?

ListAdapter có currentList và sử dụng DiffUtil để thông báo thay đổi giữa những phiên bản dữ liệu. Nó tránh việc Adapter phải tự giữ một mutableList riêng rồi gửi notify theo vị trí dễ sai.

### Tại sao callback dùng ticket.id?

ViewHolder nhận model hiện tại và listener của nó được đặt lại trong bind. Khi holder tái sử dụng cho phiếu mới, callback mới sẽ truyền **ID mới**. Adapter không tự gọi API hoặc navigation mà chỉ phát event cho màn hình.

## 7. DiffUtil: identity khác content

Hai hàm cơ bản:

~~~kotlin
override fun areItemsTheSame(
    oldItem: MaintenanceTicket,
    newItem: MaintenanceTicket
): Boolean = oldItem.id == newItem.id

override fun areContentsTheSame(
    oldItem: MaintenanceTicket,
    newItem: MaintenanceTicket
): Boolean = oldItem == newItem
~~~

Ví dụ:

~~~text
Before: Ticket(id=42, status=PENDING)
After:  Ticket(id=42, status=SYNCED)
~~~

Đây là **cùng item** nên areItemsTheSame trả true, nhưng **content đã đổi** nên areContentsTheSame trả false.

Một item khác có cùng mã hiển thị:

~~~text
Before: Ticket(id=42, deviceCode=EQ-042)
After:  Ticket(id=78, deviceCode=EQ-042)
~~~

ID khác → hai bản ghi khác nhau, dù text giống nhau.

### So sánh content thế nào?

Với data class chỉ chứa các trường ảnh hưởng row, so sánh equals là cách đơn giản. Nếu model có metadata không hiển thị, có thể chỉ so sánh các trường quan trọng với UI; nhưng không được bỏ sót status/note/selection cần render.

### Không mutate snapshot

~~~kotlin
val updated = oldTickets.map { ticket ->
    if (ticket.id == targetId) {
        ticket.copy(note = "Đã kiểm tra")
    } else {
        ticket
    }
}

adapter.submitList(updated)
~~~

Cách này tạo list mới và item copy mới cho item bị đổi.

**Tránh:**

~~~kotlin
// Phản ví dụ: cùng mutable list instance.
val rows = mutableListOf(ticketA, ticketB)
adapter.submitList(rows)

rows[0] = rows[0].copy(note = "Đã kiểm tra")
adapter.submitList(rows)
~~~

ListAdapter có thể bỏ qua cùng list instance và DiffUtil có thể thấy dữ liệu bị mutate trong lúc so sánh.

### submitList có thể bất đồng bộ

Lệnh submitList không bảo đảm ViewHolder đã bind xong ngay khi hàm trả về. Nếu submit liên tiếp A rồi B, commit callback của A có thể không chạy do phiên bản mới thay thế. Không gắn giao dịch nghiệp vụ hay xác nhận server thành công với thời điểm Adapter commit.

## 8. ViewModel phát các snapshot dữ liệu

Demo sau chỉ có dữ liệu trong RAM:

~~~kotlin
package com.example.ticketlist

import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

class TicketListViewModel : ViewModel() {

    private val _tickets = MutableStateFlow(
        listOf(
            MaintenanceTicket(
                id = 42L,
                deviceCode = "EQ-042",
                note = "Kiểm tra nguồn",
                status = TicketStatus.PENDING
            ),
            MaintenanceTicket(
                id = 43L,
                deviceCode = "EQ-043",
                note = "Đã thay bộ lọc",
                status = TicketStatus.IN_PROGRESS
            ),
            MaintenanceTicket(
                id = 44L,
                deviceCode = "EQ-044",
                note = "Đã xác nhận ở server",
                status = TicketStatus.SYNCED
            )
        )
    )

    val tickets: StateFlow<List<MaintenanceTicket>> =
        _tickets.asStateFlow()

    private var nextId = 100L

    fun addSampleDraft() {
        val id = nextId++
        val draft = MaintenanceTicket(
            id = id,
            deviceCode = "EQ-" + id,
            note = "Phiếu mới",
            status = TicketStatus.PENDING
        )

        _tickets.update { old ->
            listOf(draft) + old
        }
    }
}
~~~

**Đây chỉ là mẫu thao tác ListAdapter**. ViewModel có thể tồn tại qua một số thay đổi cấu hình nhưng **không bền vững qua process death**. nextId không phải cơ chế tạo ID đáng tin cậy cho dữ liệu sản phẩm. Phiếu thật cần khóa từ database/repository và kiểm soát transaction.

Mẫu phiếu SYNCED giả định server đã xác nhận từ trước; thao tác thêm phiếu mới chỉ đặt PENDING.

## 9. Activity nối danh sách vào RecyclerView

~~~kotlin
package com.example.ticketlist

import android.os.Bundle
import android.view.View
import android.widget.Button
import android.widget.TextView
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.viewModels
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import androidx.recyclerview.widget.LinearLayoutManager
import androidx.recyclerview.widget.RecyclerView
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.launch

class TicketListActivity : ComponentActivity() {

    private val viewModel: TicketListViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_ticket_list)

        val recycler = findViewById<RecyclerView>(
            R.id.recyclerTickets
        )
        val emptyState = findViewById<TextView>(
            R.id.emptyState
        )

        val adapter = TicketAdapter { ticketId ->
            Toast.makeText(
                this,
                "Đã chọn phiếu #" + ticketId,
                Toast.LENGTH_SHORT
            ).show()
            // Trong app thật: điều hướng theo ticketId.
        }

        adapter.stateRestorationPolicy =
            RecyclerView.Adapter.StateRestorationPolicy
                .PREVENT_WHEN_EMPTY

        recycler.layoutManager = LinearLayoutManager(this)
        recycler.adapter = adapter

        findViewById<Button>(R.id.buttonAdd)
            .setOnClickListener {
                viewModel.addSampleDraft()
            }

        lifecycleScope.launch {
            repeatOnLifecycle(Lifecycle.State.STARTED) {
                viewModel.tickets.collectLatest { tickets ->
                    adapter.submitList(tickets)

                    emptyState.visibility =
                        if (tickets.isEmpty()) View.VISIBLE
                        else View.GONE
                }
            }
        }
    }
}
~~~

**Giải thích:**

- by viewModels dùng ViewModel của Activity, cần dependency activity-ktx.
- LinearLayoutManager bố trí list dọc.
- Adapter nhận event theo ID và chỉ Toast để chứng minh click; mã chưa điều hướng tới Activity chi tiết.
- repeatOnLifecycle(STARTED) thu thập khi Activity hiển thị ở lifecycle thích hợp, ngừng khi xuống dưới STARTED.
- submitList công bố snapshot list; RecyclerView thực hiện diff/bind phù hợp.
- PREVENT_WHEN_EMPTY giúp chờ dữ liệu trước khi restore scroll nhưng cần xử lý ngoại lệ list rỗng hợp lệ.

Khai báo Activity trong AndroidManifest.xml:

~~~xml
<!-- Đoạn bên trong thẻ application của manifest. -->
<activity
    android:name=".TicketListActivity"
    android:exported="true">
    <intent-filter>
        <action android:name="android.intent.action.MAIN" />
        <category android:name="android.intent.category.LAUNCHER" />
    </intent-filter>
</activity>
~~~

Đây không phải manifest hoàn chỉnh; nếu project có launcher Activity khác, phải chọn điểm vào đúng kiến trúc.

## 10. Click item: ID hay position?

**Không** giữ position cũ trong closure:

~~~kotlin
// Phản ví dụ: position có thể đã đổi sau insert/remove.
override fun onBindViewHolder(
    holder: TicketViewHolder,
    position: Int
) {
    holder.itemView.setOnClickListener {
        openItemAt(position)
    }
}
~~~

Cách trong TicketAdapter phát **ticket.id** khi bind.

Nếu cần tính vị trí tại **thời điểm click**, dùng:

~~~kotlin
val position = holder.bindingAdapterPosition

if (position != RecyclerView.NO_POSITION) {
    val item = getItem(position)
    onTicketClick(item.id)
}
~~~

Mảnh mã này nằm **bên trong Adapter**, có sẵn holder, getItem và callback. NO_POSITION có thể xuất hiện khi holder tạm không có vị trí hợp lệ do thay đổi dữ liệu.

| Thuộc tính | Nghĩa |
|---|---|
| **bindingAdapterPosition** | Index trong Adapter đã bind holder |
| **absoluteAdapterPosition** | Index tuyệt đối của RecyclerView khi Adapter được ghép/lồng |
| **layoutPosition** | Index theo layout có thể đang ở trạng thái trước cập nhật |
| **NO_POSITION** | Không có index hợp lệ; không truy cập currentList bằng giá trị này |

Với **ConcatAdapter**, đừng lấy absoluteAdapterPosition làm index trong TicketAdapter con. Nếu event có ý nghĩa nghiệp vụ, ID là lựa chọn an toàn hơn.

### Long press và selection

Nếu người dùng nhấn giữ phiếu, phát event **onTicketLongPressed(ticket.id)**. ViewModel lưu Set<Long> của các phiếu được chọn, rồi Adapter render selected theo ID.

Không lưu lựa chọn như Set<Int> các vị trí Adapter. Khi sort/insert/filter, position thay đổi khiến app chọn nhầm bản ghi.

## 11. ViewHolder không được mang state của item cũ

### Ảnh tải bất đồng bộ

Holder từng hiển thị ảnh A được recycle cho phiếu B, nhưng request ảnh A có thể hoàn tất muộn. Nếu không ràng buộc request với target đúng, ảnh A sẽ xuất hiện trên row B.

Hãy dùng image loader phù hợp như Coil/Glide, đặt placeholder mỗi lần bind và cleanup/cancel theo API thư viện. Không tự tạo network call không quản lý trong onBind và không decode nguyên ảnh camera rất lớn vào bộ nhớ.

### Checkbox

~~~kotlin
checkBox.isChecked = selectedIds.contains(ticket.id)
~~~

Đây là đoạn nằm trong bind, với selectedIds được owner cấp. Khi sử dụng OnCheckedChangeListener, cần gỡ hoặc kiểm soát listener trước khi set isChecked programmatic để không phát event chọn sai.

### Expanded row

Nếu row có phần Xem thêm và người dùng muốn giữ trạng thái khi cuộn, lưu expanded IDs ở owner theo ID, không giữ một Boolean duy nhất trong ViewHolder. Full bind phải đặt lại visibility theo model và state hiện tại.

### onViewRecycled không phải transaction

Một ViewHolder có thể bị recycle nhiều lần mà phiếu không hề bị sửa hoặc xóa. Không viết logic lưu/sync vào đây. Kết quả lưu local chỉ được công bố sau repository/database commit; kết quả synced chỉ được công bố sau server acknowledgment hợp lệ.
## 12. Giữ vị trí cuộn khi xoay màn hình và tải dữ liệu

Người dùng đang ở phiếu thứ 200, mở chi tiết rồi quay lại. Màn hình nên giữ ngữ cảnh cuộn theo thiết kế, thay vì tự động quay về đầu danh sách.

RecyclerView và LayoutManager có cơ chế tham gia **lưu và khôi phục trạng thái UI** theo lifecycle Android. Nhưng khi dữ liệu đến bất đồng bộ, Adapter có thể đang rỗng lúc hệ thống muốn restore vị trí.

### StateRestorationPolicy

| Policy | Ý nghĩa | Tình huống phù hợp |
|---|---|---|
| **ALLOW** | Cho phép khôi phục theo cơ chế mặc định | Dữ liệu sẵn sàng ngay và không có điều kiện bổ sung |
| **PREVENT_WHEN_EMPTY** | Chỉ cho phép khôi phục khi Adapter có ít nhất một item | Danh sách ban đầu rỗng do đang tải |
| **PREVENT** | Chặn cho tới khi ứng dụng chủ động thay policy | Cần chờ load-complete hoặc xác minh dữ liệu |

Đoạn trong Activity:

~~~kotlin
adapter.stateRestorationPolicy =
    RecyclerView.Adapter.StateRestorationPolicy
        .PREVENT_WHEN_EMPTY
~~~

**Trường hợp đặc biệt:** nếu truy vấn hoàn tất nhưng list **thực sự rỗng**, PREVENT_WHEN_EMPTY vẫn chưa đạt điều kiện có item. Ứng dụng có thể cần chuyển policy sang ALLOW khi đã biết dữ liệu tải xong, hoặc chọn PREVENT rồi chủ động cho phép restore khi sẵn sàng.

### Position không phải anchor nghiệp vụ

Nếu sau khi quay lại list có bộ lọc hoặc thứ tự mới, index 200 có thể là phiếu khác. Khi UX yêu cầu trở lại **đúng phiếu vừa xem**, có thể lưu **ID phiếu làm anchor** cùng offset rồi tìm lại vị trí khi list hiện tại đã được tải.

Nếu bản ghi bị xóa hoặc không còn trong bộ lọc, cần có fallback rõ ràng: giữ offset gần đó hoặc về đầu theo chính sách sản phẩm.

### ViewModel, saved state và database

- ViewModel giữ state màn hình qua một số thay đổi cấu hình.
- SavedStateHandle/Bundle có thể giúp khôi phục filter, anchor ID hoặc trạng thái UI nhỏ trong điều kiện hệ thống hỗ trợ.
- RecyclerView/LayoutManager tham gia giữ vị trí scroll.
- Room/database giữ phiếu đã được cam kết lưu **độc lập với Activity**.

**Không đặt dữ liệu người dùng duy nhất trong ViewHolder hoặc chỉ lưu khi onDestroy.**

## 13. Vòng đời Fragment và recycler View

Trong Navigation dùng Fragment, **Fragment instance** có thể còn tồn tại trong khi View hierarchy đã bị hủy bằng onDestroyView. Nếu collector hoặc binding vẫn giữ RecyclerView cũ, ứng dụng có thể rò rỉ memory hoặc nhận callback cho View không còn trên màn hình.

Ví dụ trong onViewCreated của Fragment:

~~~kotlin
viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(
        Lifecycle.State.STARTED
    ) {
        viewModel.tickets.collectLatest { tickets ->
            adapter.submitList(tickets)
        }
    }
}
~~~

Các biến viewModel, adapter và import lifecycle/coroutines phải có trong project; đây là mảnh code minh họa.

**Vì sao viewLifecycleOwner?** Vì collector đang cập nhật **View**. Khi View của Fragment bị hủy, collector cần ngừng theo lifecycle của View thay vì giữ reference đến hierarchy cũ.

Khi onDestroyView:

- Dọn reference ViewBinding và View liên quan.
- Nếu Adapter hoặc các listener còn gắn với RecyclerView cũ, tách/hủy chúng theo kiến trúc.
- Không giữ Activity/Fragment Context trong singleton Adapter sống lâu hơn màn hình.
- Không đăng ký thêm một collector mỗi lần onResume mà thiếu cơ chế hủy.

## 14. Thêm, xóa và sửa dữ liệu không dùng notifyDataSetChanged vô cớ

Trong kiến trúc offline-first:

~~~mermaid
flowchart TD
    A["Người dùng chọn Xóa #42"] --> B["Event DeleteRequested(id=42)"]
    B --> C["ViewModel kiểm tra trạng thái"]
    C --> D["Repository cập nhật local database"]
    D --> E["Flow phát phiên bản list mới"]
    E --> F["ListAdapter.submitList"]
    F --> G["DiffUtil xác định remove/change/move"]
    G --> H["RecyclerView cập nhật item cần thiết"]
~~~

Adapter chỉ trình bày **snapshot đã được repository công bố**, không tự tạo bản ghi server.

### notifyDataSetChanged có gì hạn chế?

Nó báo rằng **toàn bộ Adapter có thể đã thay đổi**. RecyclerView không được cung cấp chính xác item nào thêm, xóa hay sửa, nên các tối ưu/animation có thể kém hiệu quả.

Nếu app dùng ListAdapter và DiffUtil đúng:

~~~kotlin
adapter.submitList(newTickets)
~~~

là cách thường dùng. Nếu tự triển khai RecyclerView.Adapter thường, bạn có thể sử dụng notifyItemInserted, notifyItemRemoved, notifyItemChanged và các API tương ứng, nhưng phải **cập nhật nguồn dữ liệu trước** và cung cấp index chính xác.

### Có thể gọi notifyDataSetChanged không?

Có, khi thật sự phải invalid toàn bộ Adapter và kiến trúc chấp nhận chi phí đó. Nhưng không nên là phản xạ cho mỗi lần user chọn checkbox hoặc một phiếu đổi status.

### Optimistic update cần rollback

Nếu người dùng xóa phiếu trong trạng thái offline, app phải xác định bản ghi được xóa local, đánh dấu pending deletion hay chỉ ẩn khỏi UI. Nếu server không chấp nhận, cơ chế hoàn tác/đối soát thuộc tầng nghiệp vụ, không thuộc DiffUtil.

## 15. LayoutManager: danh sách dọc, ngang, grid và so le

### LinearLayoutManager dọc

~~~kotlin
recycler.layoutManager = LinearLayoutManager(this)
~~~

Đây là lựa chọn quen thuộc cho danh sách phiếu.

### LinearLayoutManager ngang

~~~kotlin
recycler.layoutManager = LinearLayoutManager(
    this,
    LinearLayoutManager.HORIZONTAL,
    false
)
~~~

Phù hợp các hàng carousel khi UI yêu cầu.

### GridLayoutManager

~~~kotlin
recycler.layoutManager = GridLayoutManager(this, 2)
~~~

Ở đây 2 là số cột demo. Sản phẩm cần chọn span count dựa trên không gian thực tế, font scale, ngôn ngữ và khả năng đọc; không nên ép hai cột vào cửa sổ quá hẹp.

### StaggeredGridLayoutManager

~~~kotlin
recycler.layoutManager = StaggeredGridLayoutManager(
    2,
    StaggeredGridLayoutManager.VERTICAL
)
~~~

Bố cục này phù hợp ảnh/card có chiều cao khác nhau nhưng có trade-off về thứ tự đọc, focus và sự thay đổi vị trí. Với dữ liệu nghiệp vụ cần thứ tự rõ, Linear/Grid thường dễ dự đoán hơn.

### Nested RecyclerView

Một hàng ngang bên trong danh sách dọc có thể cần RecyclerView lồng nhau, nhưng thường đi kèm nhiều Adapter/LayoutManager, tranh chấp cuộn, memory và state scroll độc lập.

Nếu chỉ cần header hoặc footer trong một list dọc, nên cân nhắc **nhiều view type** hoặc **ConcatAdapter** trước khi lồng RecyclerView dọc.

## 16. Nhiều loại row: header, item, footer

Một danh sách thực tế có thể có:

~~~text
[Header] Chờ xử lý
[Ticket] EQ-042
[Ticket] EQ-043
[Header] Đã đồng bộ
[Ticket] EQ-044
[Footer] Tải thêm...
~~~

### Một Adapter với nhiều view type

Định nghĩa một row model biểu đạt kiểu:

~~~kotlin
sealed interface TicketRow {
    data class Section(
        val key: String,
        val title: String
    ) : TicketRow

    data class TicketItem(
        val ticket: MaintenanceTicket
    ) : TicketRow
}
~~~

Adapter override getItemViewType(position), tạo holder tương ứng và bind đúng loại. DiffUtil cần định danh section bằng key ổn định, ticket bằng ticket ID.

**Đừng dùng vị trí header làm ID** nếu section có thể thêm/xóa hoặc đổi thứ tự. Hai loại item có thể trùng số ID domain; hãy có hệ thống identity tổng thể rõ ràng khi cần stable IDs.

### ConcatAdapter

Có thể ghép các Adapter tương đối độc lập:

~~~kotlin
val combined = ConcatAdapter(
    headerAdapter,
    ticketAdapter,
    footerAdapter
)

recycler.adapter = combined
~~~

Các biến là Adapter đã tạo trong project. Click trong ticketAdapter phải đọc ID item của chính ticketAdapter, không lấy **absoluteAdapterPosition** rồi áp dụng lên currentList con mà không quy đổi.

### Nên chọn cách nào?

- Các loại row chung một nguồn dữ liệu và liên hệ chặt → một Adapter typed rows.
- Header, content, footer thực sự tương đối độc lập → ConcatAdapter.
- Danh sách tải dần → PagingDataAdapter với khả năng header/footer/load state thích hợp.

Không có một đáp án duy nhất cho mọi màn hình; cần ưu tiên quản lý identity và vòng đời rõ ràng.

## 17. Partial update bằng payload

Khi chỉ status thay đổi, bạn có thể muốn cập nhật đúng badge thay vì bind lại toàn bộ row. DiffUtil hỗ trợ **getChangePayload**.

Ví dụ:

~~~kotlin
data class StatusPayload(
    val status: TicketStatus
)

override fun getChangePayload(
    oldItem: MaintenanceTicket,
    newItem: MaintenanceTicket
): Any? {
    val onlyStatusChanged =
        oldItem.id == newItem.id &&
        oldItem.deviceCode == newItem.deviceCode &&
        oldItem.note == newItem.note &&
        oldItem.status != newItem.status

    return if (onlyStatusChanged) {
        StatusPayload(newItem.status)
    } else {
        null
    }
}
~~~

Đây chỉ là **mảnh mã bổ sung vào DiffUtil.ItemCallback**. Muốn dùng, Adapter còn phải override onBindViewHolder(holder, position, payloads) để áp dụng payload và fallback về full bind khi payload rỗng/không áp dụng.

**Không bảo đảm payload luôn được chuyển cho holder** nếu item đang detached hoặc holder được tạo mới. Full bind luôn phải có khả năng render toàn bộ row chính xác từ model.

Với row chỉ có vài TextView, full bind thường đơn giản và đủ nhanh. Chỉ triển khai payload khi có lý do rõ và đo thấy lợi ích thực tế.

## 18. Stable IDs và DiffUtil không phải cùng một thứ

RecyclerView.Adapter có API setHasStableIds(true) cùng getItemId(position) trả ID kiểu Long.

**Stable IDs** là hợp đồng Adapter cung cấp ID duy nhất và ổn định; **DiffUtil.areItemsTheSame** là phép so sánh identity giữa hai snapshot.

Nếu bật stable IDs, cần bảo đảm:

- Không tái sử dụng cùng ID cho hai bản ghi khác nhau.
- ID không thay đổi khi filter/sort.
- getItemId luôn trả đúng item ở position hiện tại.
- Các Adapter ghép xử lý stable IDs theo hợp đồng tương ứng.
- Không chuyển UUID/String sang Long bằng phép hash không đánh giá va chạm.

**ListAdapter + DiffUtil thường đủ cho danh sách thông thường**, không bắt buộc bật stable IDs. Bật sai có thể tạo các hành vi animation/selection khó chẩn đoán.

## 19. ItemDecoration, animation và kích thước row

**ItemDecoration** dùng để thêm spacing/đường chia ngoài layout item. Có thể override getItemOffsets để tạo khoảng cách giữa hai row; tránh đặt margin lớn ở XML rồi lại thêm decoration tương tự khiến padding gấp đôi.

**ItemAnimator** giúp hiển thị chèn/xóa/move/change, nhưng đôi khi status badge nhấp nháy hoặc animation làm người dùng khó theo dõi. Đầu tiên hãy kiểm tra DiffUtil và full bind đúng; sau đó mới cân nhắc payload hoặc chỉnh animator theo yêu cầu UX.

**setHasFixedSize(true)** là gợi ý rằng **kích thước RecyclerView không phụ thuộc thay đổi của Adapter**. Nó **không** có nghĩa mọi item phải cùng chiều cao. Đừng bật nếu vùng chứa có kích thước thực sự phụ thuộc số lượng/nội dung item theo cách giả định sai.

Với cỡ chữ lớn, row có thể cần wrap_content và bố cục linh hoạt để không cắt nội dung.

## 20. Danh sách rất lớn: Paging 3

RecyclerView chỉ tái sử dụng View; nếu API/database có hàng trăm nghìn phiếu, tải một List chứa mọi item vào RAM vẫn có thể gây áp lực bộ nhớ.

### Khi ListAdapter phù hợp

- Số lượng item mà màn hình cần hiển thị tương đối vừa phải.
- Dữ liệu có thể duy trì thành list snapshot trong bộ nhớ.
- Không cần load từng trang hoặc có cấu trúc đã được lọc đủ nhỏ.

### Khi dùng PagingDataAdapter

- Danh sách rất lớn hoặc remote data cần tải theo trang.
- Cần loading/append/retry states.
- Dùng PagingSource với Room hoặc nguồn khác.
- Có thể dùng RemoteMediator khi thiết kế đồng bộ local/remote phù hợp.

~~~text
Room PagingSource
       ↓
Pager / Flow<PagingData<MaintenanceTicket>>
       ↓
ViewModel
       ↓
PagingDataAdapter.submitData(pagingData)
       ↓
RecyclerView
~~~

**Phân biệt lời gọi:**

- ListAdapter: submitList(List<T>).
- PagingDataAdapter: submitData(PagingData<T>).

PagingData không phải toàn bộ list có sẵn trong RAM. Khi bật placeholders, một item chưa tải có thể chưa có nội dung và cần bind theo quy tắc Paging.

### Offline-first

Nếu app cần hoạt động khi không có mạng, có thể dùng **Room local làm nguồn đọc UI**, worker/network cập nhật vào database, từ đó Paging/Flow phát dữ liệu mới.

Paging không tự giải quyết conflict resolution, idempotency, queue pending, retry hay quyền truy cập. Những việc đó vẫn thuộc repository/domain.

## 21. Hiệu năng: đo và sửa đúng nguyên nhân

| Vấn đề | Nguyên nhân thường gặp | Hướng giải quyết |
|---|---|---|
| Cuộn giật | I/O hoặc xử lý nặng trong onBind | Tính dữ liệu trước, image loader/async phù hợp |
| Memory tăng mạnh | Giữ bitmap/ViewHolder/Activity vượt vòng đời | Kiểm tra allocations và leak |
| Row nhấp nháy khi status đổi | Diff sai hoặc notifyDataSetChanged | DiffUtil, payload khi có lợi |
| Click sai phiếu | Lưu position cũ | Truyền ID và guard NO_POSITION |
| Checkbox dính | Không full bind state | Bind selection theo ID |
| Scroll về đầu sau rotation | Dữ liệu chưa sẵn sàng khi restore | StateRestorationPolicy/anchor ID |
| Text bị cắt | Height cố định, không hỗ trợ font scale | Wrap content và layout thích nghi |
| Thêm/xóa item gây lag | Tạo list quá lớn hoặc sort trên main thread | Dùng database query/index, paging |
| List nested chậm | Quá nhiều child recycler/pool | Đánh giá cấu trúc header/footer khác |
| Ảnh hiện sai row | Request cũ hoàn tất sau rebind | Placeholder/target lifecycle đúng |

### Những “tối ưu” có thể phản tác dụng

- Tăng setItemViewCacheSize quá cao có thể tăng RAM.
- Dùng quá nhiều view type có thể làm pooling kém hiệu quả.
- Gọi notifyDataSetChanged sau mỗi ký tự tìm kiếm có thể gây jank.
- Gọi database/network trong onBind làm bind phụ thuộc I/O.
- Cố gắng giữ một Adapter singleton qua nhiều Activity dễ leak context hoặc listener.
- Bật stable IDs khi ID không ổn định có thể gây lỗi nghiêm trọng hơn.

### Công cụ quan sát

Dùng Android Studio Profiler, Layout Inspector, System Trace/Perfetto, benchmark hoặc các công cụ kiểm tra memory leak phù hợp. Đo bằng các kịch bản: mở 10.000 item, scroll nhanh, filter, thêm/xóa trong lúc đang cuộn và quay lại sau rotation.

Không kết luận “mượt” chỉ từ một máy thử hoặc việc demo ba item chạy được.

## 22. Accessibility của danh sách tái sử dụng

RecyclerView phải dùng được với TalkBack, cỡ chữ lớn và điều hướng bàn phím:

1. **Vùng chạm:** row/nút có kích thước dễ thao tác.
2. **Nhãn:** trình đọc màn hình biết mã thiết bị, trạng thái và hành động.
3. **Không chỉ dùng màu:** badge Pending/Synced cần có chữ/biểu tượng phù hợp.
4. **Focus:** sau insert/remove, focus không nhảy đến item vô nghĩa.
5. **Font scaling:** TextView/row mở rộng thay vì cắt chữ.
6. **RTL:** bố cục phù hợp nếu sản phẩm hỗ trợ ngôn ngữ phải-sang-trái.
7. **Selection:** trạng thái chọn được công bố phù hợp cho trợ năng.
8. **Nút con:** Retry/More không gây click đồng thời cả row.
9. **Loading/empty/error:** trạng thái được diễn đạt để người dùng hiểu.
10. **Animation:** không khiến người dùng mất ngữ cảnh khi status cập nhật.

ViewHolder mới bind cũng phải cập nhật accessibility description của item mới; không giữ nhãn hoặc selected state từ item cũ. Tránh lặp lại contentDescription cho từng TextView nếu văn bản vốn đã được TalkBack đọc.

## 23. Ma trận kiểm thử RecyclerView

Nên tách **unit test** cho model/filter/diff, **UI test** cho recycling/click/scroll và **integration test** cho Room/Flow/offline.

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| RV-01 | List 0 item | Empty state đúng, không crash |
| RV-02 | Danh sách ba phiếu | Bind đúng code/note/status |
| RV-03 | Cuộn nhanh xuống và lên | Không dính badge/ảnh/checkbox |
| RV-04 | Click #42 | Callback trả đúng ID 42 |
| RV-05 | Chèn phiếu vào đầu | Không click nhầm item cũ |
| RV-06 | Xóa item giữa list | Diff hiển thị đúng, không lỗi consistency |
| RV-07 | Chỉ đổi status của #42 | Badge được cập nhật, item identity giữ nguyên |
| RV-08 | submitList A rồi B liên tiếp | UI cuối phản ánh bản mới đã commit |
| RV-09 | Sort/filter khi đang multi-select | Selection vẫn theo ticket ID |
| RV-10 | Xoay màn hình lúc cuộn sâu | Scroll/anchor restore theo chính sách |
| RV-11 | Fragment View bị hủy rồi tạo lại | Không leak binding/collector |
| RV-12 | Tăng font scale | Row không cắt text quan trọng |
| RV-13 | TalkBack | Mã/trạng thái/hành động đọc được |
| RV-14 | Ảnh load muộn sau recycle | Không hiện ảnh phiếu cũ |
| RV-15 | Mất mạng | Dữ liệu đã lưu local vẫn đọc được |
| RV-16 | Worker đồng bộ xong | UI đổi status theo database đã xác nhận |
| RV-17 | Server lỗi | Không tự đánh dấu synced; có retry phù hợp |
| RV-18 | Paging append lỗi | LoadState/error/retry rõ |
| RV-19 | Cuộn 10.000 item trên máy thật | Đạt tiêu chí jank/memory đã đặt |
| RV-20 | List load-complete nhưng trống | Không bị mắc policy restore vô hạn |

**Không đánh dấu PASS cho ca chưa chạy.** Mỗi ca phải ghi thiết bị, API level, build, dataset và kết quả quan sát.

### Ví dụ UI test cuộn sâu

~~~kotlin
@Test
fun canScrollToItem50() {
    onView(withId(R.id.recyclerTickets)).perform(
        RecyclerViewActions.scrollToPosition<
            RecyclerView.ViewHolder
        >(50)
    )
}
~~~

Đây chỉ là mảnh code của Espresso instrumentation test, cần import/thư viện/test rule tương ứng. Fixture phải chứa **ít nhất 51 item**; ViewModel demo ba phiếu không đáp ứng điều kiện. Sau cuộn cần assert nội dung item, không chỉ kiểm tra thao tác scroll không lỗi.

## 24. Chẩn đoán khi giao diện hiển thị hoặc mở sai phiếu

Trường hợp người dùng nói “Tôi bấm #42 nhưng ứng dụng mở #43”, hãy kiểm tra theo thứ tự:

1. Repository đã công bố list thứ tự nào?
2. Adapter đã commit snapshot nào?
3. Holder đang bind model ID nào?
4. Listener có capture ID hay position cũ?
5. Khi dùng position, có guard NO_POSITION?
6. Có ConcatAdapter khiến lẫn absolute với binding adapter position?
7. Điều hướng nhận ID hay index?
8. Repository màn hình chi tiết truy vấn theo ID ổn định không?

Nếu badge hiển thị SYNCED nhưng server chưa nhận:

1. Status có thực sự được repository xác nhận không?
2. Có code onBind/onClick gán status trực tiếp mà bỏ qua nghiệp vụ?
3. Holder có reset badge khi recycle?
4. DiffUtil có so sánh status và item model đúng?
5. Có mutate list khiến DiffUtil bỏ qua thay đổi?

Log debug có thể dùng ID giả danh, event type, revision và mã lỗi. Không log token, ảnh, ghi chú thật hoặc dữ liệu nhạy cảm chỉ để tìm lỗi ViewHolder.

## 25. Bài tập thực hành: danh sách phiếu offline có cập nhật đồng bộ

**Bối cảnh:** Ứng dụng bảo trì trên Android Views có **2.500 phiếu** trong Room. RecyclerView dùng ListAdapter, ViewModel/Flow và WorkManager để đồng bộ khi điều kiện hệ thống cho phép. Màn hình có bộ lọc Pending, lựa chọn nhiều phiếu và thao tác mở chi tiết.

Dữ kiện:

~~~text
T0:
  #42  EQ-042  PENDING
  #43  EQ-043  IN_PROGRESS
  #44  EQ-044  SYNCED

T1:
  Server xác nhận thành công phiếu #42.
  Repository chuyển #42 thành SYNCED.

T2:
  Người dùng tạo #99 (PENDING) và chèn lên đầu.
  Người dùng xóa #43.
~~~

Đây là **một chuỗi thao tác theo thời gian**, không cộng dồn các ca độc lập ngoài những gì đã cho.

### Nhiệm vụ

1. Vẽ luồng Room/Flow → ViewModel → ListAdapter → RecyclerView và đường event ngược.
2. Viết MaintenanceTicket và DiffUtil.ItemCallback có ID ổn định.
3. Tạo item XML với ba TextView; nêu thuộc tính cần reset nếu thêm ảnh, selected badge và Retry.
4. Vì sao 2.500 phiếu không yêu cầu 2.500 ViewHolder?
5. Nếu người dùng đã chọn #42 rồi danh sách sort, vì sao selectedPosition có thể sai? Thiết kế Set<ID>.
6. Tại T1, areItemsTheSame và areContentsTheSame cho #42 trả gì?
7. Tại T2, mô tả cách repository phát snapshot mới mà không sửa currentList trực tiếp.
8. Viết event click theo ID; giải thích khi nào đọc bindingAdapterPosition và phải kiểm tra NO_POSITION.
9. Làm sao restore scroll nếu list chưa được load ở onCreate? Ngoại lệ list rỗng hợp lệ cần xử lý thế nào?
10. Khi nào repository được đổi trạng thái một phiếu thành SYNCED? Vì sao không gửi mạng trong onViewRecycled?
11. Thiết kế ít nhất tám ca test với fast scroll, click, async diff, rotation, offline và accessibility.
12. Nếu dữ liệu tăng lên **500.000 phiếu**, cân nhắc PagingDataAdapter nhưng vẫn giữ local database làm nguồn hiển thị khi offline.

### Tự đối chiếu

<details>
<summary>Chỉ mở sau khi tự thực hiện bài tập</summary>

**1.** Room là nguồn dữ liệu local; repository xuất Flow; ViewModel tạo UI state; Activity collect theo lifecycle; Adapter submitList; click phát ticket ID tới navigation/ViewModel.

**2.** areItemsTheSame so sánh ID, areContentsTheSame so sánh nội dung ảnh hưởng UI. ID không đổi khi sort/filter.

**3.** Holder giữ View references, full bind phải đặt code/note/status, image placeholder/request, selection, visibility, enabled và listener mới.

**4.** RecyclerView chỉ cần holder cho viewport cùng cache/prefetch/animation/pool, không phải một View cho mỗi bản ghi.

**5.** Position thay đổi theo insert/sort/filter; dùng Set<Long> chứa ticket IDs và bind selected theo ID.

**6.** #42 có cùng identity nên areItemsTheSame=true, status đổi nên areContentsTheSame=false.

**7.** Repository cập nhật database theo transaction; Flow phát snapshot mới; ListAdapter nhận danh sách bất biến mới.

**8.** Ưu tiên onTicketClick(ticket.id). Nếu cần position hiện hành, dùng bindingAdapterPosition và guard NO_POSITION trước getItem.

**9.** StateRestorationPolicy phù hợp khi dữ liệu load async. Nếu list thực sự rỗng, chuyển policy theo trạng thái load-complete; cân nhắc anchor ID nếu sort đổi.

**10.** Chỉ khi server xác nhận hợp lệ mới set SYNCED. onViewRecycled là lifecycle UI holder, không phải sự kiện nghiệp vụ.

**11.** Các test có thể lấy RV-03/04/05/07/08/10/13/15/16/17. Phải chạy và quan sát trước khi đánh dấu PASS.

**12.** Sử dụng Paging 3, PagingDataAdapter, Room PagingSource hoặc RemoteMediator phù hợp để tải dần. Vẫn cần database local, operation queue và chính sách đồng bộ/offline.

</details>

## 26. Đối chiếu với UIKit, Compose và SwiftUI

**RecyclerView là API của Android Views, không phải UIKit.** Nhưng nguyên tắc tái sử dụng cell và quản lý identity xuất hiện trên nhiều nền tảng:

| Nền tảng | Công cụ | Nguyên tắc liên quan |
|---|---|---|
| Android Views | RecyclerView, Adapter, ViewHolder | Tạo/bind/recycle theo item, DiffUtil, ID |
| Jetpack Compose | LazyColumn/LazyRow/lazy grids | Item identity và state, không có cùng ViewHolder API |
| UIKit (iOS) | UITableView, UICollectionView, reusable cells | Dequeue/reconfigure cell, tránh dính state, diffable data sources |
| SwiftUI (iOS) | List, LazyVStack/lazy grids | State owner rõ ràng, danh tính item ổn định |

Khi xây cùng tính năng trên iPhone bằng UIKit, bạn có thể dùng UITableView/UICollectionView và diffable data source theo các API của Apple; **không copy trực tiếp RecyclerView.Adapter sang iOS**. Chuyển **nguyên lý** về ID, tái sử dụng, lifecycle và event.

Không cần chuyển toàn bộ project Android Views sang Compose chỉ vì RecyclerView gặp lỗi bind. Lỗi state/identity có thể được sửa ngay trong kiến trúc đang có.

## 27. Checklist triển khai và nghiệm thu

- [ ] RecyclerView có LayoutManager và Adapter phù hợp.
- [ ] Inflate row ở onCreateViewHolder, không inflate lại trong onBind.
- [ ] ViewHolder giữ các tham chiếu View, không giữ dữ liệu nghiệp vụ bền vững.
- [ ] Full bind đặt lại text, badge, màu, ảnh, checkbox, selected, visibility và listener.
- [ ] Click/long click dùng ID ổn định, không capture position cũ.
- [ ] Khi dùng position tại thời điểm click, kiểm tra NO_POSITION.
- [ ] DiffUtil phân biệt item identity/content chính xác.
- [ ] Không mutate list/item đã submit, luôn có snapshot mới.
- [ ] Không gọi notifyDataSetChanged vô điều kiện khi một item đổi.
- [ ] Selection/expanded state được giữ theo ID ở owner nếu cần tồn tại qua scroll.
- [ ] Có loading, empty, error và retry; list rỗng không đồng nghĩa luôn đang loading.
- [ ] Scroll restore được kiểm tra khi dữ liệu load async và khi filter đổi.
- [ ] Fragment observer theo viewLifecycleOwner, dọn binding khi view bị hủy.
- [ ] Data layer và worker lưu/dùng dữ liệu bền vững, holder không gọi backend.
- [ ] Chỉ báo SYNCED khi server đã xác nhận.
- [ ] Hình ảnh được tải qua cơ chế có quản lý lifecycle/cancel/placeholder.
- [ ] Khi dataset quá lớn, đánh giá Paging theo số lượng và loại nguồn dữ liệu.
- [ ] Test TalkBack, cỡ chữ lớn, focus, nút con và multi-select.
- [ ] Đo fast scroll, memory/jank trên emulator và thiết bị Android thật.
- [ ] Không báo PASS khi chưa chạy kiểm thử; lưu dataset và phiên bản Android để tái hiện.

## 28. Tài liệu nền tảng

Các API phụ thuộc phiên bản AndroidX của dự án. Khi triển khai thật, cần đối chiếu tài liệu chính thức:

- [Android Developers — Create dynamic lists with RecyclerView](https://developer.android.com/develop/ui/views/layout/recyclerview): RecyclerView, Adapter, ViewHolder và LayoutManager.
- [AndroidX — RecyclerView.Adapter](https://developer.android.com/reference/androidx/recyclerview/widget/RecyclerView.Adapter): callback, positions và state restoration.
- [AndroidX — RecyclerView.ViewHolder](https://developer.android.com/reference/androidx/recyclerview/widget/RecyclerView.ViewHolder): vị trí và vòng đời holder.
- [AndroidX — ListAdapter](https://developer.android.com/reference/androidx/recyclerview/widget/ListAdapter): quản lý list với diff.
- [AndroidX — DiffUtil](https://developer.android.com/reference/androidx/recyclerview/widget/DiffUtil): so sánh identity/content, payload.
- [Android Developers — Paging 3 overview](https://developer.android.com/topic/libraries/architecture/paging/v3-overview): tải dần dữ liệu lớn.
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): ViewModel, UI state, event.
- [Android Developers — Lazy lists in Compose](https://developer.android.com/develop/ui/compose/lists): đối chiếu với giao diện khai báo.
- [Apple Developer — UICollectionView](https://developer.apple.com/documentation/uikit/uicollectionview): đối chiếu reusable cells trên UIKit.

**Kết luận:** RecyclerView tái sử dụng **ViewHolder**, không tái sử dụng **danh tính bản ghi**. Mỗi lần bind phải xây đúng UI từ model hiện tại; event truyền ID ổn định; ListAdapter/DiffUtil nhận các snapshot bất biến; repository quản lý dữ liệu offline và đồng bộ độc lập với vòng đời View. Những ranh giới này giúp danh sách cuộn mượt, tránh trạng thái “dính” khi recycle và cập nhật chính xác khi dữ liệu thay đổi bất đồng bộ.

