# Hiển thị danh sách bằng RecyclerView và adapter

Một ứng dụng học tập Android có hàng trăm ghi chú: mỗi ghi chú có tiêu đề, đoạn trích, trạng thái ghim và thông tin đồng bộ. Khi mở màn hình danh sách, người học phải cuộn mượt, chọn đúng ghi chú, ghim hoặc bỏ ghim một mục mà không làm thay đổi nhầm các mục khác. Việc tạo hàng trăm `TextView` trong một `LinearLayout` rồi cập nhật tất cả mỗi khi dữ liệu thay đổi là cách khó mở rộng.

Trong hệ giao diện **Android Views và XML**, **`RecyclerView`** giải quyết bài toán hiển thị danh sách dài bằng cách chỉ tạo, giữ và **tái sử dụng các View cần thiết** khi người dùng cuộn. **Adapter** cung cấp dữ liệu và cách gắn dữ liệu vào từng hàng; **ViewHolder** giữ tham chiếu tới các View trong hàng; **LayoutManager** sắp xếp các hàng. Với Kotlin, `ListAdapter` và `DiffUtil` còn giúp cập nhật những mục thực sự thay đổi thay vì báo vẽ lại toàn bộ danh sách.

Bài thuộc chương **Views và XML** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**. Dù toàn bộ ứng dụng có thể hướng tới **Kotlin và Jetpack Compose**, nhiều dự án vẫn có Fragment/Activity sử dụng XML, cần bảo trì RecyclerView hoặc di chuyển dần sang Compose. Ví dụ sẽ kết nối **RecyclerView → ViewModel/StateFlow → Repository/Room**, đồng thời giải thích vì sao trạng thái chờ đồng bộ bằng **WorkManager** không nên nằm trong Adapter.

## 1. Mục tiêu học tập

Hoàn thành bài này, người học có thể:

1. Giải thích vai trò khác nhau của `RecyclerView`, `Adapter`, `ViewHolder`, `LayoutManager` và `DiffUtil`.
2. Tạo layout XML cho màn danh sách và từng hàng ghi chú; dùng **ViewBinding** để tránh truy cập View bằng ID thủ công trong nhiều chỗ.
3. Viết `ListAdapter` dùng `DiffUtil.ItemCallback`, bind **đầy đủ** trạng thái hàng và gửi sự kiện chọn/ghim bằng **mã ghi chú**.
4. Thu thập `StateFlow` của ViewModel **theo vòng đời View của Fragment**, chuyển danh sách mới đến `submitList()`.
5. Kiểm thử thứ tự, tái sử dụng ViewHolder, cập nhật một hàng, thao tác khi danh sách thay đổi và khả năng tiếp cận.
6. Phân biệt dữ liệu được hiển thị với dữ liệu **đã commit trong Room**, cũng như công việc nền do **WorkManager** xử lý.

## 2. Vì sao RecyclerView khác ScrollView chứa nhiều View?

Một `ScrollView` với một `LinearLayout` gồm hàng trăm hàng có thể phải tạo quá nhiều View ngay từ đầu. `RecyclerView` chủ yếu tạo số ViewHolder cần cho vùng nhìn thấy và một lượng đệm; khi hàng cũ rời màn, holder có thể được dùng lại cho hàng mới.

~~~text
Danh sách dữ liệu:
[note-01] [note-02] [note-03] ... [note-500]
    |         |         |
    v         v         v
┌─────────────────────────────────┐
│ RecyclerView                    │
│  ViewHolder A  ← bind note-41   │
│  ViewHolder B  ← bind note-42   │
│  ViewHolder C  ← bind note-43   │
│  ViewHolder D  ← bind note-44   │
└─────────────────────────────────┘
          Cuộn xuống
              ↓
  ViewHolder A có thể được bind lại
          với note-45
~~~

Sơ đồ minh họa cơ chế chung; số lượng ViewHolder được tạo phụ thuộc viewport, layout, cache và RecyclerView, **không có con số cố định “chỉ bốn holder”**.

### Vai trò các thành phần

| Thành phần | Chức năng chính | Điều không nên làm |
| --- | --- | --- |
| `RecyclerView` | Giữ vùng cuộn, tái sử dụng holder và phối hợp hiển thị | Không quyết định quy tắc lưu ghi chú |
| `LayoutManager` | Bố trí hàng theo chiều dọc, ngang, dạng lưới | Không sở hữu dữ liệu nghiệp vụ |
| `Adapter` | Cung cấp số mục, tạo holder, bind dữ liệu vào hàng | Không mở Room hoặc tự điều phối WorkManager |
| `ViewHolder` | Giữ `itemView`/binding của một hàng để tái sử dụng | Không lưu “bản ghi đang chọn” toàn ứng dụng |
| `DiffUtil` | So sánh danh sách cũ/mới để tính thay đổi | Không thay thế nguồn dữ liệu bền vững |
| `ItemDecoration` | Thêm khoảng cách/đường phân cách khi cần | Không dùng thay cho semantics hay sự kiện |
| `ItemAnimator` | Thể hiện một số thay đổi hàng bằng animation | Không bảo đảm mọi animation luôn phù hợp UX |

**RecyclerView không phải nơi lưu dữ liệu.** Nó chỉ trình bày **snapshot danh sách** từ UI state. Khi Room phát một danh sách mới, ViewModel ánh xạ thành item UI, rồi Adapter nhận snapshot đó.

## 3. Khi nào dùng RecyclerView thay vì LazyColumn của Compose?

| Bối cảnh | Hướng triển khai |
| --- | --- |
| Ứng dụng/feature viết bằng **Views + XML**, cần cải tiến danh sách có sẵn | `RecyclerView` + Adapter là lựa chọn trực tiếp |
| Tạo màn mới hoàn toàn bằng Jetpack Compose | Thường dùng `LazyColumn`/`LazyVerticalGrid` |
| Dự án đang di chuyển từng màn từ XML sang Compose | Giữ RecyclerView ở phần cũ, dùng `ComposeView` hoặc Compose ở phần mới theo từng bước |
| Cần tích hợp view/widget cũ trong màn Compose | Có thể dùng `AndroidView` khi thích hợp, nhưng quản lý adapter và lifecycle rõ ràng |
| Muốn tận dụng DiffUtil, ItemDecoration hay Adapter thư viện đã có | Có thể tiếp tục RecyclerView trong giai đoạn chuyển đổi |

**Không đặt RecyclerView lồng trong Compose chỉ vì muốn dùng API quen thuộc** nếu màn mới thuần Compose và `LazyColumn` giải quyết đủ yêu cầu. Ngược lại, không cần viết lại một danh sách XML đang vận hành ổn định chỉ để đổi công nghệ mà chưa có mục tiêu UX, hiệu năng hoặc bảo trì rõ ràng.

Bài này dùng **Fragment + XML + RecyclerView**; tầng **ViewModel/Repository/Room** vẫn có thể tái sử dụng khi sau này chuyển UI sang Compose.

## 4. Khai báo phụ thuộc và bật ViewBinding

Trong `app/build.gradle.kts`, dự án có thể khai báo các thư viện bằng version catalog. Ví dụ dưới đây dùng vị trí phiên bản **giữ chỗ**:

~~~kotlin
android {
    buildFeatures {
        viewBinding = true
    }
}

dependencies {
    implementation("androidx.recyclerview:recyclerview:<version>")
    implementation("androidx.fragment:fragment-ktx:<version>")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:<version>")
    implementation("androidx.lifecycle:lifecycle-viewmodel-ktx:<version>")
    implementation("androidx.room:room-runtime:<version>")
    implementation("androidx.room:room-ktx:<version>")

    // Trình xử lý Room compiler dùng KSP/KAPT theo cấu hình dự án.
}
~~~

Các chuỗi `<version>` là **placeholder của bài học**, không phải một phiên bản thực tế có thể copy nguyên rồi build. Chọn phiên bản tương thích với Kotlin/Android Gradle Plugin và công cụ xử lý annotation của dự án.

**ViewBinding** sinh lớp binding từ layout XML: `fragment_notes.xml` → `FragmentNotesBinding`, `item_note.xml` → `ItemNoteBinding`. Khác với **Data Binding**, ViewBinding không đánh giá biểu thức trong XML hay tự theo dõi `LiveData`. Ta vẫn phải chủ động gọi `bind(...)` khi có snapshot mới và thu thập `StateFlow` theo lifecycle.

## 5. Tạo layout màn hình: fragment_notes.xml

Màn có ba trạng thái: đang tải, danh sách/empty state, và thông báo lỗi. Layout cơ bản:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<FrameLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent">

    <androidx.recyclerview.widget.RecyclerView
        android:id="@+id/notesList"
        android:layout_width="match_parent"
        android:layout_height="match_parent"
        android:clipToPadding="false"
        android:padding="8dp" />

    <TextView
        android:id="@+id/emptyMessage"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:layout_gravity="center"
        android:text="@string/no_notes"
        android:visibility="gone" />

    <TextView
        android:id="@+id/errorMessage"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:layout_gravity="center"
        android:text="@string/cannot_load_notes"
        android:visibility="gone" />

    <ProgressBar
        android:id="@+id/loadingProgress"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:layout_gravity="center" />
</FrameLayout>
~~~

XML trên giả định đã tạo hai string resource `no_notes` và `cannot_load_notes`. Các thông báo nhìn thấy nên ở `res/values/strings.xml` để hỗ trợ bản địa hóa:

~~~xml
<resources>
    <string name="no_notes">Chưa có ghi chú</string>
    <string name="cannot_load_notes">Không thể tải danh sách ghi chú</string>
</resources>
~~~

`RecyclerView` không tự sắp xếp các item: phải có `LayoutManager`, chẳng hạn `LinearLayoutManager`, từ code hoặc attribute phù hợp. Ví dụ sẽ cấu hình **một lần trong `onViewCreated`**, không khởi tạo lại LayoutManager sau mỗi lần Room phát dữ liệu.

**Lưu ý quy mô:** Layout đơn giản này chỉ cho thấy trạng thái chính. Ứng dụng thực có thể cần nút thử lại khi lỗi, trạng thái tìm kiếm/lọc, thanh công cụ, vùng trống có nút “Tạo ghi chú” và bố cục tránh bàn phím/đường điều hướng hệ thống.

## 6. Tạo một hàng item_note.xml

Một hàng gồm ba phần: tiêu đề, trích đoạn nội dung và nút Ghim/Bỏ ghim. Để chú trọng cơ chế adapter, ta dùng `Button` có nhãn văn bản; sau này có thể thay bằng icon có `contentDescription` rõ ràng.

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:minHeight="64dp"
    android:orientation="horizontal"
    android:gravity="center_vertical"
    android:padding="12dp">

    <LinearLayout
        android:layout_width="0dp"
        android:layout_height="wrap_content"
        android:layout_weight="1"
        android:orientation="vertical"
        android:paddingEnd="8dp">

        <TextView
            android:id="@+id/noteTitle"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:maxLines="1"
            android:ellipsize="end"
            android:textAppearance="?android:attr/textAppearanceMedium" />

        <TextView
            android:id="@+id/notePreview"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:maxLines="2"
            android:ellipsize="end" />

        <TextView
            android:id="@+id/noteSyncStatus"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:maxLines="1" />
    </LinearLayout>

    <Button
        android:id="@+id/pinButton"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:minWidth="48dp"
        android:minHeight="48dp"
        android:text="@string/pin_note" />
</LinearLayout>
~~~

Bổ sung các chuỗi:

~~~xml
<resources>
    <string name="pin_note">Ghim</string>
    <string name="unpin_note">Bỏ ghim</string>
    <string name="saved_locally">Đã lưu trên thiết bị</string>
    <string name="sync_pending">Chờ đồng bộ</string>
</resources>
~~~

Khi đưa vào `strings.xml` thật, hãy **gộp** với phần tử `<resources>` đã có; các đoạn XML resource trong bài chỉ trình bày những phần cần thêm, **không có nghĩa tạo hai file strings.xml**.

**Về accessibility:** Hàng có một vùng chạm mở ghi chú và một nút ghim riêng. Thử TalkBack để người dùng nghe rõ tiêu đề, nội dung trích và thao tác ghim. Không chỉ dựa màu biểu tượng để thể hiện ghim. Kích thước chạm tối thiểu, tương phản, chữ phóng lớn và thứ tự focus phải được kiểm tra trên thiết bị.

## 7. Mô hình UI dành riêng cho từng hàng

Adapter nên nhận **dữ liệu đã chuẩn bị để hiển thị**, không nên nhận trực tiếp toàn bộ Room entity rồi định dạng/kiểm tra nghiệp vụ ngay trong `onBindViewHolder`.

~~~kotlin
data class NoteRowUi(
    val id: String,
    val title: String,
    val preview: String,
    val isPinned: Boolean,
    val syncLabel: String
)
~~~

Giải thích:

- `id`: khóa ổn định. Dùng để chọn, ghim hoặc điều hướng chi tiết.
- `title`: văn bản tiêu đề hiển thị.
- `preview`: đoạn trích ngắn đã chuẩn bị.
- `isPinned`: trạng thái bản đã lưu mà Repository/ViewModel cung cấp.
- `syncLabel`: văn bản từ trạng thái đồng bộ, ví dụ “Chờ đồng bộ”. Trạng thái “Đã lưu trên thiết bị” và “Đã đồng bộ lên server” không được coi là giống nhau.

`data class` có `val` giúp tạo snapshot mới bằng `copy()` khi state thay đổi và so sánh nội dung trong `DiffUtil`. Không sửa một `MutableList<NoteRowUi>` đang được Adapter sử dụng rồi gửi lại chính cùng instance qua `submitList()`: DiffUtil có thể không nhận biết được sự thay đổi.

## 8. DiffUtil: phân biệt cùng item với cùng nội dung

RecyclerView có thể dùng `RecyclerView.Adapter` truyền thống, nhưng với danh sách thay đổi theo Room Flow, `ListAdapter` thường giảm lượng mã cập nhật vì đã tích hợp `AsyncListDiffer` và `DiffUtil.ItemCallback`.

Hai câu hỏi của DiffUtil **không giống nhau**:

1. `areItemsTheSame(old, new)`: đây có phải **cùng một thực thể** không? Với ghi chú, so sánh `id`.
2. `areContentsTheSame(old, new)`: **nội dung hiển thị** của cùng mục có thay đổi không? Với `data class`, có thể so sánh `old == new` khi mọi trường liên quan đều có trong model.

~~~kotlin
import androidx.recyclerview.widget.DiffUtil

object NoteRowDiff : DiffUtil.ItemCallback<NoteRowUi>() {
    override fun areItemsTheSame(
        oldItem: NoteRowUi,
        newItem: NoteRowUi
    ): Boolean = oldItem.id == newItem.id

    override fun areContentsTheSame(
        oldItem: NoteRowUi,
        newItem: NoteRowUi
    ): Boolean = oldItem == newItem
}
~~~

Ví dụ:

| Danh sách cũ | Danh sách mới | Kết quả logic |
| --- | --- | --- |
| `note-17`, title “Room” | `note-17`, title “Room” | Cùng ID, cùng nội dung |
| `note-17`, ghim false | `note-17`, ghim true | Cùng ID, nội dung thay đổi |
| `note-17` | `note-18` | Hai item khác nhau |
| `note-17`, `note-18` | `note-18`, `note-17` | Cùng item nhưng thứ tự đổi |
| `note-17`, `note-18` | `note-18` | `note-17` bị loại khỏi list |

**Không dùng `oldItem.title == newItem.title` để xác định “cùng item”**: nhiều ghi chú có thể có tên “Chưa đặt tiêu đề”. Và không chỉ so `id` ở `areContentsTheSame`, vì như vậy việc ghim hoặc đổi tiêu đề sẽ không cập nhật hàng.

`DiffUtil` tính cách đưa danh sách từ snapshot cũ sang mới bằng các thao tác thay đổi phù hợp. Nó **không xác nhận đã commit Room** và không hứa item đang vẽ xong ngay khi `submitList()` trả về.

## 9. Viết ViewHolder và ListAdapter bằng ViewBinding

Ví dụ Adapter dùng `ItemNoteBinding` sinh từ `item_note.xml`. Đầu vào có hai callback: mở ghi chú và đổi trạng thái ghim. Callback chỉ mang `noteId`; Adapter **không tự gọi DAO**.

~~~kotlin
import android.view.LayoutInflater
import android.view.ViewGroup
import androidx.recyclerview.widget.ListAdapter
import androidx.recyclerview.widget.RecyclerView

class NotesAdapter(
    private val onOpenNote: (String) -> Unit,
    private val onTogglePin: (String) -> Unit
) : ListAdapter<NoteRowUi, NotesAdapter.NoteViewHolder>(
    NoteRowDiff
) {

    class NoteViewHolder(
        private val binding: ItemNoteBinding,
        private val onOpenNote: (String) -> Unit,
        private val onTogglePin: (String) -> Unit
    ) : RecyclerView.ViewHolder(binding.root) {

        fun bind(note: NoteRowUi) {
            // Bind TẤT CẢ các trường nhìn thấy và có thể tương tác.
            binding.noteTitle.text = note.title
            binding.notePreview.text = note.preview
            binding.noteSyncStatus.text = note.syncLabel

            binding.pinButton.text = binding.root.context.getString(
                if (note.isPinned) R.string.unpin_note
                else R.string.pin_note
            )

            // Các listener dùng ID của snapshot vừa bind.
            binding.root.setOnClickListener {
                onOpenNote(note.id)
            }

            binding.pinButton.setOnClickListener {
                onTogglePin(note.id)
            }
        }
    }

    override fun onCreateViewHolder(
        parent: ViewGroup,
        viewType: Int
    ): NoteViewHolder {
        val binding = ItemNoteBinding.inflate(
            LayoutInflater.from(parent.context),
            parent,
            false
        )
        return NoteViewHolder(
            binding = binding,
            onOpenNote = onOpenNote,
            onTogglePin = onTogglePin
        )
    }

    override fun onBindViewHolder(
        holder: NoteViewHolder,
        position: Int
    ) {
        holder.bind(getItem(position))
    }
}
~~~

Đọc luồng hoạt động:

1. `onCreateViewHolder` được gọi khi RecyclerView cần một ViewHolder mới. Layout được **inflate với `parent` và `attachToRoot = false`** để RecyclerView quản lý việc gắn vào danh sách.
2. `onBindViewHolder` lấy item hiện tại bằng `getItem(position)` và gọi `bind`.
3. `bind` gán lại **mọi thuộc tính có thể thay đổi**: tiêu đề, trích đoạn, thông báo đồng bộ, nhãn nút và listener.
4. Khi người dùng nhấn một hàng, Adapter chỉ gửi **ID ghi chú** ra ngoài qua `onOpenNote`.
5. Khi nhấn Ghim/Bỏ ghim, Adapter gọi `onTogglePin(note.id)`. ViewModel/Repository xử lý nghiệp vụ, rồi bản ghi mới từ Room làm list cập nhật.

### Tại sao không giữ position trong callback?

Một lỗi phổ biến:

~~~kotlin
// Sai trong nhiều tình huống:
// Lưu position của lần bind, rồi về sau dùng position đó.
binding.pinButton.setOnClickListener {
    onTogglePin(items[position].id)
}
~~~

Nếu danh sách vừa bị lọc, sắp xếp lại, chèn hoặc xóa hàng, vị trí cũ có thể không còn trỏ tới ghi chú ban đầu. Trong ví dụ đúng, listener giữ **`note.id` của item đang bind**, nên không phụ thuộc index sau khi thay đổi.

Trong một số trường hợp cần lấy item tại **vị trí hiện hành ngay thời điểm click** (ví dụ thao tác liên quan trực tiếp đến vị trí), dùng `bindingAdapterPosition` và kiểm tra `RecyclerView.NO_POSITION` trước khi truy cập Adapter. Nhưng khi hành động nghiệp vụ đã có ID ổn định, truyền ID như ví dụ thường đơn giản và an toàn hơn.

### Vì sao phải bind lại toàn bộ trạng thái?

RecyclerView có thể tái sử dụng holder từng biểu diễn “đã ghim” cho một ghi chú “chưa ghim”. Nếu chỉ cập nhật nhãn khi `isPinned = true` mà không gán giá trị cho trường hợp false, hàng mới có thể **hiện sai trạng thái của hàng cũ**.

Cùng nguyên tắc áp dụng cho:

- `isSelected`, `isActivated`;
- icon hiển thị/ẩn;
- `ProgressBar.visibility`;
- ảnh tải bất đồng bộ: cần hủy/thay yêu cầu ảnh cũ;
- trạng thái loading/error cục bộ;
- `contentDescription` và trạng thái hỗ trợ tiếp cận.

**ViewHolder không phải vùng cache nghiệp vụ.** Đối tượng ViewHolder giữ View; ID và state nguồn vẫn do snapshot từ ViewModel/Repository quyết định.

## 10. Nối danh sách với ViewModel và Room

Một tầng dữ liệu tối giản cho ứng dụng học:

~~~kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: String,
    val title: String,
    val content: String,
    val isPinned: Boolean,
    val updatedAtMillis: Long,
    val syncPending: Boolean
)

@Dao
interface NoteDao {
    @Query(
        "SELECT * FROM notes ORDER BY isPinned DESC, updatedAtMillis DESC"
    )
    fun observeAll(): Flow<List<NoteEntity>>

    @Query(
        """
        UPDATE notes
        SET isPinned = CASE WHEN isPinned = 1 THEN 0 ELSE 1 END
        WHERE id = :noteId
        """
    )
    suspend fun togglePinned(noteId: String): Int
}
~~~

`Room DAO` phát dữ liệu theo truy vấn. `ListAdapter` không nhận `NoteEntity` trực tiếp; Repository ánh xạ sang model nghiệp vụ để UI không bị buộc biết cột database:

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

data class NoteRecord(
    val id: String,
    val title: String,
    val content: String,
    val pinned: Boolean,
    val syncPending: Boolean
)

interface NotesRepository {
    fun observeNotes(): Flow<List<NoteRecord>>
    suspend fun togglePinned(noteId: String): Boolean
}

class RoomNotesRepository(
    private val noteDao: NoteDao
) : NotesRepository {

    override fun observeNotes(): Flow<List<NoteRecord>> =
        noteDao.observeAll().map { entities ->
            entities.map { note ->
                NoteRecord(
                    id = note.id,
                    title = note.title,
                    content = note.content,
                    pinned = note.isPinned,
                    syncPending = note.syncPending
                )
            }
        }

    override suspend fun togglePinned(noteId: String): Boolean {
        require(noteId.isNotBlank())
        return noteDao.togglePinned(noteId) == 1
    }
}
~~~

**Ở ứng dụng có đồng bộ từ server**, cần thiết kế việc ghi trạng thái chờ đồng bộ cùng thay đổi `isPinned`: một `UPDATE` như trên **chưa đánh dấu outbox** và chưa đủ bảo đảm dữ liệu thay đổi sẽ được gửi lên server. Đây là ví dụ đọc/đổi ghim cục bộ; bài toán offline-first cần transaction/worker được giới thiệu ở phần sau.

### Single source of truth

Khi người học nhấn Ghim:

~~~mermaid
sequenceDiagram
    participant U as RecyclerView
    participant A as NotesAdapter
    participant V as NotesViewModel
    participant R as Repository
    participant D as Room DAO
    U->>A: Click nút Ghim
    A->>V: onPinClicked(noteId)
    V->>R: togglePinned(noteId)
    R->>D: UPDATE theo ID
    D-->>R: Số hàng cập nhật
    D-->>R: Flow phát snapshot dữ liệu mới
    R-->>V: Flow<List<NoteRecord>>
    V-->>U: StateFlow<NotesUiState>
    U->>A: submitList(items mới)
    Note over A,U: DiffUtil chỉ cập nhật mục thay đổi
~~~

Không nên làm kiểu **“Adapter tự đảo isPinned, báo notifyItemChanged rồi lát nữa mới ghi DB”** nếu chưa có chính sách optimistic update và rollback khi lỗi. Để bắt đầu học, nhận snapshot mới từ **Room** giúp giao diện nhất quán hơn.

## 11. ViewModel tạo một trạng thái màn có thể kiểm thử

Để Fragment không phải tự chuyển entity thành chuỗi, ViewModel chuẩn bị `NoteRowUi` và quản lý Loading/Ready/Failure:

~~~kotlin
sealed interface NotesUiState {
    data object Loading : NotesUiState

    data class Ready(
        val items: List<NoteRowUi>,
        val actionError: String? = null
    ) : NotesUiState

    data class Failure(
        val message: String
    ) : NotesUiState
}
~~~

ViewModel ví dụ dùng `combine` để ghép danh sách từ Repository với lỗi thao tác. Khi Room phát danh sách mới, toàn bộ hàng UI được tạo thành snapshot bất biến mới.

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class NotesViewModel(
    private val repository: NotesRepository
) : ViewModel() {

    private val actionError = MutableStateFlow<String?>(null)

    val uiState: StateFlow<NotesUiState> =
        combine(
            repository.observeNotes(),
            actionError
        ) { notes, error ->
            val rows = notes.map { note ->
                NoteRowUi(
                    id = note.id,
                    title = note.title,
                    preview = note.content.take(90),
                    isPinned = note.pinned,
                    syncLabel = if (note.syncPending) {
                        "Chờ đồng bộ"
                    } else {
                        "Đã lưu trên thiết bị"
                    }
                )
            }

            val ready: NotesUiState = NotesUiState.Ready(
                items = rows,
                actionError = error
            )
            ready
        }
            .catch {
                emit(
                    NotesUiState.Failure(
                        "Không thể đọc danh sách ghi chú"
                    )
                )
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = NotesUiState.Loading
            )

    fun onPinClicked(noteId: String) {
        viewModelScope.launch {
            actionError.value = null
            try {
                val changed = repository.togglePinned(noteId)
                if (!changed) {
                    actionError.value = "Ghi chú không còn tồn tại"
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                actionError.value = "Không thể đổi trạng thái ghim"
            }
        }
    }
}
~~~

**Chú ý về trạng thái đồng bộ:** Trong ví dụ, `syncPending = false` được trình bày là “Đã lưu trên thiết bị”, **không** có nghĩa “đã đồng bộ với server”. Một ứng dụng thật cần thêm trạng thái và xác nhận server để nói “Đã đồng bộ”. Tất cả nhãn hiển thị trong ví dụ nên chuyển sang `stringResource` ở UI hoặc thành mô hình trạng thái có mapper theo locale, thay vì dùng chuỗi cố định trong ViewModel nếu ứng dụng đa ngôn ngữ.

**Ranh giới trách nhiệm:**

- ViewModel nhận yêu cầu `onPinClicked`, tạo UI state và chuyển lỗi thành thông báo phù hợp.
- Repository/DAO làm việc với dữ liệu đã lưu.
- Fragment/Adapter không biết SQL, không kiểm tra số hàng cập nhật và không điều khiển WorkManager.
- Khi `Room Flow` phát snapshot mới, `ListAdapter` nhận một danh sách mới qua `submitList`.

Với dự án nhiều tính năng, trạng thái lỗi tác vụ có thể cần cấu trúc riêng và nút thử lại. Ví dụ dùng `actionError` để tập trung vào luồng dữ liệu cơ bản.

## 12. Thu thập StateFlow đúng vòng đời của Fragment

Một `Fragment` có **vòng đời của Fragment** và **vòng đời riêng của View**. View có thể bị hủy trong khi Fragment vẫn tồn tại trên back stack. Vì vậy, collector đang cập nhật `RecyclerView` phải gắn với **`viewLifecycleOwner`**, không phải một coroutine sống vô hạn theo Fragment.

Sơ đồ:

~~~text
Fragment được tạo
  └─ onCreateView → View và FragmentNotesBinding xuất hiện
      └─ onViewCreated
          ├─ Tạo Adapter, LayoutManager, gắn RecyclerView
          └─ viewLifecycleOwner.repeatOnLifecycle(STARTED)
              ├─ STARTED: collect uiState, render
              └─ STOPPED: tạm dừng/hủy collector
      └─ onDestroyView → gỡ Adapter, bỏ binding
  └─ Fragment có thể vẫn còn trên back stack
~~~

Ví dụ Kotlin ở Fragment:

~~~kotlin
import android.os.Bundle
import android.view.View
import androidx.core.os.bundleOf
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import androidx.navigation.fragment.findNavController
import androidx.recyclerview.widget.LinearLayoutManager
import kotlinx.coroutines.launch

class NotesFragment : Fragment(R.layout.fragment_notes) {

    // Ví dụ giả định đã cấu hình factory/DI để tạo
    // NotesViewModel với NotesRepository trong constructor.
    private val viewModel: NotesViewModel by viewModels()

    private var _binding: FragmentNotesBinding? = null
    private val binding: FragmentNotesBinding
        get() = requireNotNull(_binding)

    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?
    ) {
        super.onViewCreated(view, savedInstanceState)
        _binding = FragmentNotesBinding.bind(view)

        val notesAdapter = NotesAdapter(
            onOpenNote = { id ->
                findNavController().navigate(
                    R.id.action_notes_to_note_detail,
                    bundleOf("noteId" to id)
                )
            },
            onTogglePin = viewModel::onPinClicked
        )

        binding.notesList.apply {
            layoutManager = LinearLayoutManager(requireContext())
            adapter = notesAdapter
        }

        // Đợi list có dữ liệu trước khi khôi phục vị trí cuộn
        // từ saved state sau khi View được tạo lại.
        notesAdapter.stateRestorationPolicy =
            androidx.recyclerview.widget.RecyclerView.Adapter
                .StateRestorationPolicy.PREVENT_WHEN_EMPTY

        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(
                Lifecycle.State.STARTED
            ) {
                viewModel.uiState.collect { state ->
                    render(state, notesAdapter)
                }
            }
        }
    }

    private fun render(
        state: NotesUiState,
        adapter: NotesAdapter
    ) {
        binding.loadingProgress.visibility =
            if (state is NotesUiState.Loading) {
                View.VISIBLE
            } else {
                View.GONE
            }

        when (state) {
            NotesUiState.Loading -> {
                binding.notesList.visibility = View.GONE
                binding.emptyMessage.visibility = View.GONE
                binding.errorMessage.visibility = View.GONE
            }

            is NotesUiState.Failure -> {
                binding.notesList.visibility = View.GONE
                binding.emptyMessage.visibility = View.GONE
                binding.errorMessage.text = state.message
                binding.errorMessage.visibility = View.VISIBLE
            }

            is NotesUiState.Ready -> {
                adapter.submitList(state.items)

                binding.notesList.visibility =
                    if (state.items.isEmpty()) View.GONE
                    else View.VISIBLE

                binding.emptyMessage.visibility =
                    if (state.items.isEmpty()) View.VISIBLE
                    else View.GONE

                binding.errorMessage.text = state.actionError
                binding.errorMessage.visibility =
                    if (state.actionError != null) View.VISIBLE
                    else View.GONE
            }
        }
    }

    override fun onDestroyView() {
        binding.notesList.adapter = null
        _binding = null
        super.onDestroyView()
    }
}
~~~

**Các phần cần có trong dự án khi dùng ví dụ:**

- `R.layout.fragment_notes` và ID trong XML ở mục 5.
- `R.id.action_notes_to_note_detail` là **action được khai báo trong navigation graph của ứng dụng**, chuyển `noteId` sang màn detail. Nếu graph dùng Safe Args hoặc typed routes, thay bằng API điều hướng tương ứng. Không dùng một action chưa khai báo.
- `NotesViewModel` có constructor `NotesRepository`, nên **phải cấu hình ViewModelProvider.Factory hoặc dependency injection** trước khi dùng `by viewModels()` như ví dụ. Không dựa vào factory mặc định để tạo constructor có tham số tùy ý.
- Các class `FragmentNotesBinding`/`ItemNoteBinding` được sinh ra bởi ViewBinding, không viết tay.
- Các API `repeatOnLifecycle` và `viewLifecycleOwner.lifecycleScope` cần thư viện Lifecycle/Fragment KTX tương ứng.

### Vì sao dùng repeatOnLifecycle(STARTED)?

Khi Activity/Fragment không còn hiển thị, **vòng lặp cập nhật RecyclerView không cần tiếp tục**. `repeatOnLifecycle(STARTED)` sẽ ngừng block collect khi vòng đời của **View** xuống dưới mức STARTED và chạy lại khi được phép. Trong khi đó, Room vẫn lưu dữ liệu; khi màn trở lại, Repository phát snapshot hiện tại, ViewModel cung cấp state mới và Adapter nhận danh sách tương ứng.

**Không collect bằng `GlobalScope`**, không giữ binding trong ViewModel và không mở collector lâu dài gắn vào `fragment.lifecycleScope` khi nó đang truy cập View có thể bị hủy. Việc dùng `viewLifecycleOwner` hạn chế rò tham chiếu View và crash sau `onDestroyView`.

### Một vấn đề UX của ví dụ đơn giản

`errorMessage` ở trên hiển thị lỗi thao tác ngay cả khi danh sách vẫn hiển thị. Sản phẩm có thể dùng Snackbar, banner hoặc trạng thái lỗi riêng cho từng hàng. Nhưng nếu dùng sự kiện Snackbar một lần, cần xử lý trường hợp không có người thu thập; không biến thông báo tạm thành nguồn sự thật duy nhất của dữ liệu quan trọng.

## 13. Tránh sai lệch khi dữ liệu thay đổi trong lúc cuộn

Trong ứng dụng dùng Room, danh sách có thể được sắp xếp lại khi người học ghim hoặc cập nhật thời gian ghi chú. Ví dụ:

~~~text
Trước:
0  note-17  Room
1  note-18  Flow
2  note-19  WorkManager

Sau khi ghim note-19 (danh sách ưu tiên ghi chú đã ghim):
0  note-19  WorkManager  [Đã ghim]
1  note-17  Room
2  note-18  Flow
~~~

Nếu callback của hàng đang hiển thị giữ `position = 2` từ lần bind cũ, thao tác có thể nhắm nhầm item. Truyền **`note.id`** tránh lỗi đó.

### Stable IDs có bắt buộc không?

Không. `ListAdapter` cùng `DiffUtil.areItemsTheSame` đã dùng ID nghiệp vụ để nhận diện item khi so sánh. Chỉ bật `setHasStableIds(true)` nếu bạn thực sự cung cấp một ID kiểu `Long` **ổn định và duy nhất** qua `getItemId(position)`. Không dùng `position.toLong()` làm stable ID; vị trí đổi khi sort/filter. Không dùng hash chuỗi một cách tùy tiện nếu rủi ro trùng ID chưa được đánh giá.

### submitList không đồng nghĩa cập nhật đồng bộ tức thời

`ListAdapter.submitList(newItems)` có thể tính diff bất đồng bộ rồi áp dụng ở main thread. Nếu nhiều snapshot đến nhanh, một snapshot trung gian có thể bị bỏ để ưu tiên bản mới nhất. Đây thường là hành vi mong muốn cho **UI state**, không phải lịch sử mọi lần ghi dữ liệu.

Một callback truyền vào `submitList(list) { ... }` chỉ được gọi khi danh sách đó được commit; nếu snapshot bị snapshot mới hơn thay thế, callback của nó có thể **không chạy**. Đừng đặt logic nghiệp vụ quan trọng vào callback đó. Cũng đừng gọi `notifyDataSetChanged()` ngay sau mỗi `submitList()`: bạn sẽ bỏ qua lợi ích của DiffUtil và có thể gây giật/animation bất thường.

### Giữ vị trí cuộn khi dữ liệu đến muộn

Khi Fragment được tái tạo, RecyclerView có thể cố phục hồi scroll trong lúc Adapter chưa có dữ liệu. `StateRestorationPolicy.PREVENT_WHEN_EMPTY` có thể giúp hoãn phục hồi đến khi Adapter có phần tử. Điều này không phục hồi được mọi trạng thái nghiệp vụ, và trường hợp danh sách thật sự trống không có vị trí cuộn đáng giữ. Nếu list có lọc/sort, cân nhắc giữ **khóa item đang được chọn** hoặc vị trí hợp lý thay vì chỉ một chỉ số cũ.

## 14. Tối ưu hiệu năng của danh sách dài

Để danh sách vài trăm hoặc vài nghìn ghi chú cuộn mượt, không chỉ cần RecyclerView mà còn cần **bind nhẹ và snapshot hợp lý**.

| Vấn đề | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| Tạo ViewHolder quá thường xuyên | Scroll giật, tốn GC | Dùng layout hàng gọn, tránh nhiều tầng lồng nhau, kiểm tra cache/pool khi có số liệu |
| Làm việc nặng trong `onBindViewHolder` | Mỗi lần cuộn đều truy vấn/format nặng | Chuẩn bị `NoteRowUi` ở ViewModel; xử lý nền ở data layer khi cần |
| Gọi `notifyDataSetChanged()` cho mọi cập nhật | Cả list nhấp nháy/mất animation | Dùng `ListAdapter.submitList` và `DiffUtil` đúng |
| Nạp ảnh không kiểm soát trong holder | Ảnh của hàng cũ hiện ở hàng mới | Dùng thư viện ảnh hỗ trợ RecyclerView lifecycle/cancel và placeholder |
| List hàng nghìn phần tử đều trong RAM | Khởi tạo/so sánh tốn tài nguyên | Cân nhắc Paging 3 và `PagingDataAdapter` |
| Gắn observer mỗi lần bind | Tăng số collector/listener ngoài ý muốn | Quan sát ở màn/ViewModel; bind snapshot vào holder |
| Biến `isPinned` không được reset khi bind | Item tái chế hiện sai | Bind mọi trạng thái ở cả true/false |
| Định dạng ngày bằng `SimpleDateFormat` trong mỗi bind | Tốn CPU và dễ lỗi locale/thread-safety | Chuẩn bị chuỗi hiển thị hoặc formatter an toàn ở lớp phù hợp |
| Cố giữ nhiều instance RecyclerView trong các pane | Mất state, tăng bộ nhớ | Tách UI theo lifecycle đúng, dùng adapter/state phù hợp |

**Đừng tối ưu bằng cảm giác.** Dùng Android Studio Profiler, system trace, Macrobenchmark/Baseline Profiles khi phù hợp để đo frame time, allocation, startup và hành vi cuộn. Kiểm tra cả bản build tương tự phát hành, vì debug build và emulator có thể không phản ánh hiệu năng trên thiết bị thực.

### Khi nào dùng Paging 3?

Nếu người dùng có vài chục ghi chú, `ListAdapter` với `Flow<List<NoteRecord>>` thường đủ. Với danh sách rất lớn hoặc cần phân trang từ Room/mạng, `Paging 3` và `PagingDataAdapter` giúp xử lý dữ liệu theo trang và cùng nguyên tắc RecyclerView/DAO. Không tự lắp một bộ “load more” với số trang mutable ở Adapter nếu tầng Repository có thể cấp nguồn Paging đúng cách.

## 15. Khả năng tiếp cận của item và thao tác

**RecyclerView không tự bảo đảm mọi hàng có nhãn tốt chỉ vì đã dùng ViewHolder.** Với hàng có hai thao tác độc lập (mở ghi chú và ghim), cần thử:

1. TalkBack nhận biết được **tên ghi chú** và hành động mở.
2. Nút ghim đọc được **“Ghim” hoặc “Bỏ ghim”** theo trạng thái thật. Ví dụ dùng nhãn văn bản; nếu thay bằng `ImageButton` thì cần `contentDescription` phù hợp.
3. Trạng thái chờ đồng bộ được biểu diễn bằng văn bản/semantics, không chỉ bằng màu biểu tượng.
4. Kích thước chạm, khoảng cách và thứ tự focus cho phép sử dụng bằng TalkBack, Switch Access và bàn phím vật lý.
5. Khi list cập nhật hoặc di chuyển mục sau ghim, accessibility focus không bị chuyển bất ngờ đến một mục khác trong mọi trường hợp có thể kiểm soát.

Nếu toàn hàng vừa có `setOnClickListener` vừa chứa một `Button` con, **đừng gộp ngữ nghĩa của cả hai thành một hành động duy nhất**. Người dùng phải có cách độc lập để mở và ghim. Trên màn hẹp, cần thử font scale lớn và kiểm tra nút ghim không đẩy tiêu đề thành vùng trống không đọc được.

## 16. Kiểm thử RecyclerView và Adapter

Kiểm thử cần bao gồm cả **dữ liệu logic**, **bind lại holder** và **hành động người dùng**.

### Test DiffUtil bằng Kotlin/JUnit

~~~kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class NoteRowDiffTest {
    private val base = NoteRowUi(
        id = "note-17",
        title = "Room",
        preview = "Lưu trữ cục bộ",
        isPinned = false,
        syncLabel = "Đã lưu trên thiết bị"
    )

    @Test
    fun identityUsesNoteId() {
        val changed = base.copy(
            title = "Room và Flow"
        )
        assertTrue(
            NoteRowDiff.areItemsTheSame(base, changed)
        )
        assertFalse(
            NoteRowDiff.areContentsTheSame(base, changed)
        )
    }

    @Test
    fun sameTitleDoesNotMeanSameItem() {
        val other = base.copy(id = "note-18")
        assertFalse(
            NoteRowDiff.areItemsTheSame(base, other)
        )
    }

    @Test
    fun pinChangeInvalidatesContents() {
        val pinned = base.copy(isPinned = true)
        assertTrue(NoteRowDiff.areItemsTheSame(base, pinned))
        assertFalse(
            NoteRowDiff.areContentsTheSame(base, pinned)
        )
    }
}
~~~

Test này kiểm tra **hợp đồng so sánh**, không chứng minh RecyclerView thực sự render đúng trên thiết bị. Muốn xác nhận quá trình bind và click, thêm instrumented UI test.

### Instrumented UI test với RecyclerViewActions

Có thể dùng Espresso cùng `espresso-contrib` để thao tác lên hàng. Ví dụ khung test:

~~~kotlin
import androidx.recyclerview.widget.RecyclerView
import androidx.test.espresso.Espresso.onView
import androidx.test.espresso.action.ViewActions.click
import androidx.test.espresso.contrib.RecyclerViewActions
import androidx.test.espresso.matcher.ViewMatchers.withId
import org.junit.Test

class NotesListUiTest {

    @Test
    fun tappingFirstRowOpensItsDetail() {
        // Tiền điều kiện do test fixture chuẩn bị:
        // NotesFragment đang STARTED và có ít nhất một item.

        onView(withId(R.id.notesList)).perform(
            RecyclerViewActions.actionOnItemAtPosition<
                RecyclerView.ViewHolder
            >(0, click())
        )

        // Assert màn detail nhận đúng noteId từ route.
        // Cần test matcher/Navigation fixture của ứng dụng.
    }
}
~~~

Đoạn này là **khung kiểm thử minh họa**, cần runner, rule khởi tạo Fragment/Activity, dữ liệu test và assertion màn detail tương ứng; chưa đủ để được coi là một test độc lập hoàn chỉnh. UI test thực tế nên kiểm thử thao tác ghim ở từng item bằng matcher view con, không chọn toàn bộ hàng khi mục tiêu là nút riêng.

### Kiểm thử tái chế ViewHolder

Tạo ít nhất 30 ghi chú với các giá trị ghim xen kẽ. Cuộn xuống rồi cuộn lên; xác nhận:

- Mỗi hàng hiển thị đúng tiêu đề và preview của ID hiện tại.
- Nút của item chưa ghim không giữ nhãn **“Bỏ ghim”** từ item cũ.
- Nhấn Ghim trên một hàng sau cuộn gọi callback đúng **ID**, không phải index cũ.
- Sau Room cập nhật và sort lại, chỉ item đúng được ghim; không có hàng ảo.
- Trong lúc list cập nhật nhanh, Adapter không gây `IndexOutOfBoundsException` do truy cập position đã cũ.

### Ma trận kiểm thử theo vòng đời và dữ liệu

| Tình huống | Cách thử | Kỳ vọng |
| --- | --- | --- |
| Màn vừa mở, Room chưa phát dữ liệu | Tạo Fragment với state Loading | Hiển thị tiến độ; không thông báo “không có ghi chú” sớm |
| Room trả danh sách rỗng | Phát Ready(emptyList()) | Hiển thị empty state |
| Room trả 100 ghi chú | Phát Ready với 100 item | Danh sách cuộn, không tạo 100 cây View đồng thời nếu không cần |
| Ghim một item | Nhấn nút của `note-17` | Repository nhận đúng ID; Room phát snapshot mới |
| Sort sau ghim | Thay thứ tự list từ Room | ID không lẫn với vị trí; DiffUtil di chuyển đúng item |
| Hủy View của Fragment | Điều hướng sang màn khác | Collector View dừng/hủy, binding được giải phóng |
| Quay lại từ back stack | Tạo lại View mới | Adapter/collector được tạo và đăng ký đúng, không giữ View cũ |
| Xoay thiết bị | Đang cuộn ở giữa list | Dữ liệu vẫn đúng, vị trí cuộn phục hồi trong khả năng saved state |
| Mất mạng khi mở list | Tắt kết nối, Room có dữ liệu | Danh sách vẫn hiển thị dữ liệu cục bộ |
| WorkManager đồng bộ | Giả lập pending rồi hoàn thành | Nhãn đồng bộ cập nhật từ Room, không từ một timer ở Adapter |
| Ghi chú bị xóa khi đang xem | Xóa record trong Room | Item biến mất; callback cũ không thao tác nhầm ID khác |
| Font lớn/TalkBack | Tăng text scale, bật dịch vụ hỗ trợ | Nội dung đọc được, nút ghim có tên và vùng chạm đủ lớn |
| Dataset rất lớn | Dùng dữ liệu và profiler phù hợp | Đo cuộn/frame/GC, cân nhắc Paging khi có bằng chứng |

**Không dùng fake Repository test như bằng chứng SQL đã đúng.** Test Repository với fake chứng minh logic ViewModel; test Room DAO (có thể dùng database test trong môi trường phù hợp) chứng minh câu `SELECT/UPDATE` và query Flow; instrumented UI test chứng minh click/bind/accessibility; kiểm thử end-to-end chứng minh các lớp phối hợp.

## 17. WorkManager và trạng thái ngoại tuyến không thuộc Adapter

Một nút ghim có thể được nhấn khi thiết bị không có mạng. Trong kiến trúc offline-first:

~~~mermaid
flowchart TD
    A["Click Ghim trong RecyclerView"] --> B["Adapter truyền noteId"]
    B --> C["ViewModel gọi Repository"]
    C --> D["Room transaction: cập nhật và ghi outbox"]
    D --> E["Room Flow phát danh sách mới"]
    E --> F["ListAdapter.submitList"]
    D --> G["Công việc chờ đồng bộ"]
    G --> H["WorkManager đọc outbox"]
    H --> I{"Có mạng và server xác nhận?"}
    I -->|Có| J["Repository cập nhật trạng thái"]
    I -->|Chưa| K["Retry/backoff theo chính sách"]
    J --> E
~~~

Adapter **không nên**:

- gọi `WorkManager.enqueue` trong `onBindViewHolder` (bind có thể xảy ra nhiều lần khi cuộn);
- giữ thông tin `pendingSync` chỉ trong một ViewHolder;
- giả định việc enqueue WorkManager nghĩa là đã đồng bộ thành công;
- giữ token, dữ liệu bí mật hoặc nội dung ghi chú dài trong Adapter làm bộ nhớ trung gian.

Repository nên ghi **thay đổi và outbox/pending state** bền vững, lý tưởng trong cùng Room transaction. Worker dùng Repository để gửi các mục chờ khi có mạng, thực hiện retry và bảo đảm idempotency. Khi backend xác nhận, Repository cập nhật Room; màn đang mở có thể đọc state mới, còn màn đóng không ảnh hưởng khả năng đồng bộ.

## 18. Lỗi thường gặp và hướng sửa

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Quên gắn `LayoutManager` | RecyclerView không bố trí các item đúng | Gắn `LinearLayoutManager` hoặc manager khác một lần |
| Inflate layout hàng không truyền parent | Layout params không phù hợp | Dùng `ItemNoteBinding.inflate(inflater, parent, false)` |
| Gọi `findViewById` lặp trong mỗi bind | Mã dài, chi phí không cần thiết | Dùng ViewHolder với ViewBinding |
| Adapter giữ `position` cũ cho callback | Sort/insert làm thao tác nhầm item | Truyền `note.id` hoặc kiểm tra `bindingAdapterPosition` hiện tại |
| `areItemsTheSame` so title | Hai ghi chú cùng tên bị coi là một | So khóa `id` |
| `areContentsTheSame` chỉ so id | Ghim/đổi trạng thái không refresh hàng | So các trường UI liên quan |
| Chỉnh sửa danh sách mutable tại chỗ | `ListAdapter` không nhận ra diff đúng | Cung cấp snapshot list/item bất biến mới |
| Chỉ bind trường khi true | ViewHolder tái sử dụng giữ trạng thái của hàng khác | Bind mọi thuộc tính ở mỗi lần bind |
| Gọi `notifyDataSetChanged()` sau mọi cập nhật | Mất lợi ích DiffUtil, có thể giật | Dùng `submitList` |
| Collect Flow theo Fragment khi View đã hủy | Có thể crash/rò View | Dùng `viewLifecycleOwner.repeatOnLifecycle` |
| Giữ binding trong ViewModel | Ràng buộc UI với dữ liệu/vòng đời sai | Giữ binding trong Fragment, giải phóng ở `onDestroyView` |
| Tạo Repository trong `onBindViewHolder` | Truy cập dữ liệu lặp khi cuộn | Inject Repository vào ViewModel; Adapter chỉ phát callback |
| Dùng vị trí danh sách làm ID nghiệp vụ | Sort/filter dẫn đến sai bản ghi | Dùng ID ổn định |
| Lên lịch Worker trong adapter bind | Enqueue trùng do tái chế/cuộn | Data layer xử lý yêu cầu theo action nghiệp vụ |
| Chỉ thử trên màn nhỏ và 5 item | Không thấy lỗi hiệu năng/hàng bị tái chế | Test danh sách dài, màn lớn, TalkBack và offline |

## 19. Bài thực hành: danh sách ghi chú có ghim và đồng bộ

**Dữ liệu cục bộ ban đầu** trong Room:

| ID | Tiêu đề | Nội dung | Đã ghim | Chờ đồng bộ |
| --- | --- | --- | --- | --- |
| `note-17` | Kotlin và Flow | Quan sát Room bằng Flow | Không | Không |
| `note-18` | Room cơ bản | Truy vấn và lưu ghi chú | Có | Không |
| `note-19` | WorkManager | Gửi thay đổi khi có mạng | Không | Có |

Tầng data sắp xếp bằng **`isPinned DESC, updatedAtMillis DESC`**. Trong bài thực hành, giả định thời gian cập nhật của `note-17` mới hơn `note-19`. Vì vậy thứ tự ban đầu là: **note-18 → note-17 → note-19**. Khi ghim `note-19`, nó có thể chuyển lên nhóm ghim; trong nhóm ghim, thứ tự còn phụ thuộc mốc `updatedAtMillis`. Đừng giả định nó bắt buộc đứng đầu nếu chưa xác định cả thời gian cập nhật.

### Nhiệm vụ

1. Tạo `fragment_notes.xml` có RecyclerView, trạng thái Loading và vùng empty.
2. Tạo `item_note.xml` gồm tiêu đề, preview và nút ghim. Bật ViewBinding.
3. Viết `NoteRowUi` có `id, title, preview, isPinned, syncLabel`.
4. Viết `NoteRowDiff`: nhận diện item bằng ID, so nội dung bằng snapshot.
5. Viết `NotesAdapter` nhận hai callback: `onOpenNote(noteId)` và `onTogglePin(noteId)`. Trong `bind` phải gán lại nhãn nút ở cả hai trạng thái.
6. Ở Fragment, gắn `LinearLayoutManager` và adapter một lần trong `onViewCreated`; collect `StateFlow` bằng `viewLifecycleOwner.repeatOnLifecycle(STARTED)`.
7. Khi người học ghim `note-19` lúc offline, xác nhận UI cập nhật từ **Room Flow**, và outbox vẫn giữ công việc chờ server.
8. Kiểm tra thao tác ghim đúng ID sau khi dữ liệu bị sắp xếp lại, không dùng position cũ.
9. Viết ít nhất một unit test DiffUtil, một test callback click và một kiểm thử vòng đời/Room hoặc UI trên emulator.
10. Thử TalkBack và chữ lớn để chắc chắn nút ghim có nhãn, thao tác trên hàng không bị che.

### Gợi ý tự đối chiếu

- `RecyclerView` là vùng hiển thị; `LinearLayoutManager` quyết định vị trí; `ListAdapter` nhận snapshot.
- `ViewHolder` bind đầy đủ tất cả trường, không giữ nguồn dữ liệu riêng; listener chuyển **noteId** về ViewModel.
- `DiffUtil.areItemsTheSame` dùng `id` và `areContentsTheSame` so nội dung hiển thị.
- Khi ghim `note-19`, Adapter không tự đoán thứ tự mới: Repository/Room phát danh sách sau cập nhật, ListAdapter tính diff.
- `viewLifecycleOwner` chặn việc Fragment giữ collector vào View đã bị hủy; `ViewBinding` được giải phóng ở `onDestroyView`.
- Nút ghim phải cập nhật từ “Ghim” sang “Bỏ ghim” và ngược lại; holder tái sử dụng không được giữ nhãn cũ.
- `WorkManager` đọc outbox bền vững do data layer ghi; không lấy danh sách đang hiển thị trên RecyclerView làm nguồn dữ liệu cho Worker.
- Unit test DiffUtil kiểm tra dữ liệu; UI test kiểm tra click/bind; Room test kiểm tra query/giao dịch. Không có một test đơn lẻ thay thế được cả ba.

### Bài mở rộng

Khi ứng dụng tăng từ 100 lên **100.000 ghi chú**, cần cân nhắc **Paging 3 + PagingDataAdapter**, thay vì đưa toàn bộ dữ liệu vào một `ListAdapter` mỗi lần Room phát cập nhật. Thiết kế một test tải/cuộn dài có đo frame time và memory allocation, sau đó giải thích vì sao mục tiêu tối ưu phải dựa trên **số liệu** chứ không chỉ nhìn kết quả chạy được trên emulator.

## 20. Tài liệu tham khảo chính thức

- [Android Developers — Create dynamic lists with RecyclerView](https://developer.android.com/develop/ui/views/layout/recyclerview): cấu trúc RecyclerView, adapter, view holder và layout manager.
- [Android Developers — RecyclerView overview](https://developer.android.com/reference/androidx/recyclerview/widget/RecyclerView): lifecycle, recycling và API.
- [Android Developers — ListAdapter](https://developer.android.com/reference/androidx/recyclerview/widget/ListAdapter): danh sách snapshot và diff bất đồng bộ.
- [Android Developers — DiffUtil.ItemCallback](https://developer.android.com/reference/androidx/recyclerview/widget/DiffUtil.ItemCallback): cách so item identity và content.
- [Android Developers — View Binding](https://developer.android.com/topic/libraries/view-binding): tạo và dùng binding cho XML layout.
- [Android Developers — Lifecycle-aware coroutines](https://developer.android.com/topic/libraries/architecture/coroutines): `repeatOnLifecycle` và View lifecycle.
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): giữ dữ liệu và trạng thái UI không phụ thuộc View.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): DAO, Entity và Flow.
- [Android Developers — Paging 3](https://developer.android.com/topic/libraries/architecture/paging/v3-overview): phân trang cho tập dữ liệu lớn.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): đọc/ghi cục bộ và đồng bộ.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền có thể trì hoãn và cơ chế retry.
- [Android Developers — Testing Android apps](https://developer.android.com/training/testing): kiểm thử giao diện và hành vi.

**Điểm cần nhớ:** Với **Views và XML**, màn danh sách nên dùng **RecyclerView + LayoutManager + ViewHolder + Adapter**. Với dữ liệu thay đổi, **ListAdapter và DiffUtil** nhận snapshot mới, so sánh bằng **ID ổn định và nội dung hiển thị**, còn ViewHolder luôn bind đủ trạng thái để tránh lỗi tái sử dụng. Fragment thu thập **ViewModel/StateFlow theo `viewLifecycleOwner`**, Adapter chỉ gửi callback theo `noteId`, **Room** là nguồn dữ liệu đã lưu và **WorkManager** xử lý đồng bộ ngoại tuyến độc lập với việc người dùng còn mở màn danh sách hay không.
