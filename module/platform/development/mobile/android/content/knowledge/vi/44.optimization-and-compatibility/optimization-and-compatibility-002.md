# Giữ danh sách mượt bằng khóa, phân trang và dữ liệu phù hợp

Một ứng dụng **Notes Offline** dùng Kotlin và Jetpack Compose hiển thị 20.000 ghi chú từ Room. Khi người dùng kéo xuống, danh sách giật; khi một ghi chú được ghim, hộp kiểm của ghi chú khác bỗng được bật; khi đồng bộ bằng WorkManager, vị trí cuộn nhảy lên; và khi tài khoản **A** chuyển sang **B**, cả hai đều có ghi chú `N01` nên UI đôi lúc gắn nhầm trạng thái đang chọn.

Đây không phải một lỗi chỉ cần “thêm `LazyColumn`” là đủ. Tính mượt và tính đúng của danh sách phụ thuộc **ba quyết định phối hợp**:

1. **Khóa định danh ổn định (`key`)** để Compose gắn trạng thái/scroll với **đúng thực thể**, dù thứ tự danh sách thay đổi.
2. **Phân trang (`Paging 3`)** để Room/UI chỉ lấy phần dữ liệu cần thiết, có kiểm soát tải thêm, làm mới, cache và lỗi.
3. **Dữ liệu phù hợp cho từng hàng (`UI model`, projection, contentType, ảnh, state)** để một hàng không phải đọc cả nội dung ghi chú/đính kèm, decode ảnh, sort hoặc dựng UI phức tạp mỗi lần recomposition.

Bài **“Giữ danh sách mượt bằng khóa, phân trang và dữ liệu phù hợp”** thuộc chương **Tối ưu và tương thích** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Trong bối cảnh ứng dụng Kotlin/Jetpack Compose có ViewModel/Flow, Room, đồng bộ offline và WorkManager, chúng ta thiết kế một danh sách đáp ứng được ba tiêu chí cùng lúc: **mượt, không tải dư, không hiển thị sai dữ liệu**, sau đó kiểm tra bằng test và benchmark trên thiết bị trước khi phát hành qua Google Play.

> **Bất biến:** Khóa UI nhận diện ghi chú, không nhận diện vị trí. Paging quản lý **một tập dữ liệu theo account + bộ lọc + thứ tự xác định**. Room là nguồn sự thật dữ liệu; WorkManager/HTTP chỉ cập nhật nguồn đó. Không đánh đổi an toàn tài khoản, tính đúng của bản nháp/outbox hay khả năng truy cập bằng TalkBack chỉ để đạt FPS cao.

## 1. Kết quả học tập

Sau bài, bạn có thể:

1. Giải thích `LazyColumn/LazyRow/LazyVerticalGrid` chỉ compose những phần cần hiển thị, khác `Column.verticalScroll`.
2. Chọn khi nào **không cần** Paging với danh sách nhỏ và khi nào cần Paging với danh sách lớn/độ dài chưa biết.
3. Phân biệt **item key**, **contentType**, **index**, **database primary key**, **RemoteMediator remote key** và **WorkRequest ID**.
4. Viết khóa ổn định, duy nhất trong list và **Bundle-saveable**, bao gồm cả accountId khi noteId chỉ duy nhất trong một tài khoản.
5. Chứng minh key dựa index hoặc `Random/UUID.randomUUID()` tạo tại composition là sai khi chèn/xóa/đổi thứ tự.
6. Dùng `items(..., key=..., contentType=...)` cho dữ liệu đã tải đủ, và `LazyPagingItems.itemKey/itemContentType` cho Paging.
7. Phân biệt state cục bộ `remember/rememberSaveable` với dữ liệu nghiệp vụ trong Room.
8. Hiểu key giúp giữ item identity/scroll anchor nhưng **không** bảo đảm giữ nguyên tọa độ khi sort/filter thay đổi chủ đích.
9. Tạo Room entity có khóa ghép accountId/noteId, schema tối thiểu và query có thứ tự xác định.
10. Tránh `SELECT *` toàn bộ body/ảnh cho một hàng chỉ cần title, excerpt, timestamp và badge.
11. Dùng `PagingSource<Int, NoteListRow>` của Room trong `Pager(PagingConfig)`, trả `Flow<PagingData<...>>`.
12. Áp dụng `flatMapLatest` cho account/query/sort, và `cachedIn(viewModelScope)` đúng vị trí.
13. Hiểu `pageSize`, `initialLoadSize`, `prefetchDistance`, `enablePlaceholders`, `maxSize` và các trade-off.
14. Hiển thị `LoadState.refresh/append/prepend` và phân biệt `source` với `mediator` khi có RemoteMediator.
15. Phân biệt `lazyPagingItems.retry()` với `refresh()`; không xóa Room/outbox khi network lỗi.
16. Xây `NoteRow` nhỏ, nhận immutable model/ID callbacks, không query Room hoặc decode ảnh trên main.
17. Xử lý ảnh/thumbnail bất đồng bộ, kích cỡ ổn định, accessibility và height phù hợp để tránh jank.
18. Giải thích chi phí `O(N)`/`O(N log N)` khi dùng `filter/sorted/indexOf` trong composition.
19. Dùng SQL `ORDER BY` có tie-breaker, chỉ số DB thích hợp, tìm kiếm/FTS khi cần.
20. Hiểu invalidate của Room `PagingSource` và điều kiện thay đổi vị trí sau insert/update/delete.
21. Phân biệt paged Room cache với remote pagination qua `RemoteMediator`.
22. Giữ note/outbox local khi `RemoteMediator` REFRESH; tránh xóa sạch ghi chú đang chưa ACK.
23. Kiểm thử list key khi ghim, xóa, chèn, đổi tài khoản và quay lại sau Activity recreation.
24. Kiểm thử lỗi paging source/mediator, offline rồi online, load thêm và empty state.
25. Đo bằng Macrobenchmark/FrameTimingMetric, Android Studio/Perfetto và release-like build.
26. Tự giải một bộ bài tập độc lập về key, thứ tự, paging, ảnh, UI state và đồng bộ offline.

## 2. Tình huống xuyên suốt: sổ tay A/B với 20.000 ghi chú

Ứng dụng có:

| Account | Note | Tiêu đề | UpdatedAt | Pinned | Sync state |
| --- | --- | --- | ---: | --- | --- |
| A | N01 | Kotlin Compose | 1000 | Không | PENDING |
| A | N02 | Room & Paging | 950 | Có | ACKED |
| A | N03 | WorkManager | 900 | Không | UNCERTAIN |
| B | N01 | Bản riêng của B | 980 | Không | ACKED |

**Điều kiện ví dụ:** thời gian UpdatedAt là số `Long` so sánh để sắp xếp; mỗi bản ghi có khóa `(accountId,noteId)`. Ghi chú A:N01 và B:N01 **không phải cùng thực thể**, dù trùng `noteId`. Phần danh sách chỉ cần summary, trong khi màn editor cần body/draft và outbox cần payload bất biến.

Ta muốn màn hình cho phép:

- Mở 20.000 ghi chú mà không materialize toàn bộ trong UI.
- Cuộn nhanh qua note có/không thumbnail.
- Chèn N00 mới, pin N01, sửa N03 rồi đồng bộ.
- Mất mạng nhưng vẫn đọc danh sách Room.
- Chuyển tài khoản A→B mà không rò trạng thái check/selected/scroll của A.
- Tìm kiếm, thay thứ tự, back stack và font lớn.
- Nhận lỗi load thêm nhưng vẫn giữ các hàng đã tải và cho user retry.

### 2.1. Ba nhóm lỗi khác nhau

| Triệu chứng | Lỗi gốc thường gặp | Biện pháp chính |
| --- | --- | --- |
| State của item nhảy sang hàng khác | Key dựa vị trí hoặc không duy nhất | Stable identity key |
| Memory cao, startup chậm, lặp reload | Tải/transform toàn dataset trong UI | Room PagingSource, projection, cachedIn |
| Scroll vẫn giật dù đã Paging | CPU/image/measurement/slot reuse/SQL query | Data phù hợp, contentType, thumbnails, trace/benchmark |

Không sửa triệu chứng 3 bằng cách liên tục giảm `pageSize` nếu nguyên nhân là decode ảnh full-size trong Composable. Không sửa triệu chứng 1 bằng cách tăng Paging cache nếu khóa sai.

## 3. LazyColumn không tự động là Paging

```kotlin
// Cách hiển thị eager: toàn bộ row được compose.
Column(Modifier.verticalScroll(rememberScrollState())) {
    notes.forEach { note ->
        NoteRow(note, onOpen = {})
    }
}
```

Với hàng chục nghìn phần tử, `Column` có thể compose/measure quá nhiều nội dung. `LazyColumn` chỉ tạo item khi cần:

```kotlin
LazyColumn {
    items(notes) { note ->
        NoteRow(note, onOpen = {})
    }
}
```

Tuy nhiên, ở ví dụ này `notes: List<...>` có thể vẫn đã chứa **20.000 rows trong RAM**. `LazyColumn` tiết kiệm **phần composition/layout**, nhưng **không tự giảm kích thước List đã query**, không giải quyết sort/filter từng frame, cũng không làm SQL trả ít rows hơn.

### 3.1. Khi nào nên dùng gì?

| Dữ liệu | UI phù hợp | Nguồn |
| --- | --- | --- |
| 5 nút tùy chọn cố định | `Column/Row` | List nhỏ |
| 50 hàng tĩnh đã có trong RAM | `LazyColumn` + stable keys | List có sẵn |
| 20.000 ghi chú Room | `LazyColumn` + Paging 3 | Room `PagingSource` |
| Feed remote/offline cache | `LazyColumn` + Paging + `RemoteMediator` | Room source of truth |
| 10.000 ảnh dạng lưới | `LazyVerticalGrid` + Paging + thumbnail pipeline | Room projection/remote cache |

**Kích thước không có ngưỡng tuyệt đối.** Nếu item rất nặng hoặc backend phân trang sẵn, Paging có thể cần ở vài trăm rows. Nếu danh sách nhỏ, Paging có thể tăng complexity không cần thiết.

## 4. Khóa `key`: định danh thực thể, không phải vị trí

Theo Compose, khi không cung cấp khóa, lazy layout mặc định gắn trạng thái item theo **vị trí**. Khi insert/remove/reorder, item ở cùng index có thể đổi thành một record khác, làm state `remember` hoặc scroll phụ bị gắn nhầm. Khóa ổn định cho Compose biết một item đã **di chuyển** chứ không phải hoàn toàn mới.

### 4.1. Phản ví dụ: index làm key

```kotlin
LazyColumn {
    itemsIndexed(
        items = notes,
        key = { index, _ -> index }
    ) { _, note ->
        NoteRow(note, onOpen = {})
    }
}
```

Ban đầu:

```text
Index 0 -> A:N01  [expanded=false]
Index 1 -> A:N02  [expanded=true]
Index 2 -> A:N03  [expanded=false]
```

Sau khi ghim N03 lên đầu:

```text
Index 0 -> A:N03  [state cũ của index0?]
Index 1 -> A:N01  [state cũ của index1?]
Index 2 -> A:N02  [state cũ của index2?]
```

Những state cục bộ có thể bị áp vào **khác record**. Không dùng index làm identity khi dữ liệu có thể chèn/xóa/sort.

### 4.2. Phản ví dụ: key tạo ngẫu nhiên trong composition

```kotlin
// SAI: identity biến đổi qua recomposition.
items(
    notes,
    key = { java.util.UUID.randomUUID().toString() }
) { note -> NoteRow(note, onOpen = {}) }
```

Mỗi lần composition, key mới => Compose coi items như mới, mất khả năng di chuyển state/slot reuse và scroll ổn định. `hashCode()` của object mutable hoặc timestamp không phải ID bền.

### 4.3. Tạo key từ account và noteId

```kotlin
data class NoteListRow(
    val accountId: String,
    val noteId: String,
    val title: String,
    val preview: String,
    val updatedAtMillis: Long,
    val isPinned: Boolean,
    val hasThumbnail: Boolean,
    val thumbnailUri: String?,
    val syncState: String
) {
    val stableKey: String
        get() = noteItemKey(accountId, noteId)
}

fun noteItemKey(
    accountId: String,
    noteId: String
): String {
    require(accountId.isNotBlank())
    require(noteId.isNotBlank())

    // Length-prefixing tránh ambiguity nếu ID có dấu ':'.
    return "note:" + accountId.length + ":" + accountId +
        ":" + noteId.length + ":" + noteId
}
```

Ví dụ:

```text
noteItemKey("A", "N01") = "note:1:A:3:N01"
noteItemKey("B", "N01") = "note:1:B:3:N01"
```

Dùng `String` vì **Bundle-saveable** và dễ so sánh. **Không** lấy email, access token, nội dung note, số điện thoại làm key: danh tính kỹ thuật có thể dùng opaque ID. ID local ổn định qua đồng bộ; khi server cấp ID sau sync, nên có local primary key bất biến hoặc mapping identity rõ, không đổi key theo mỗi lần ACK.

## 5. Khóa cho list pha nhiều loại hàng

Một màn có header, note rows, trạng thái loading/error footer và gợi ý quảng bá nội bộ. Khóa của **các loại item khác nhau** cũng không được va nhau.

```kotlin
LazyColumn {
    item(
        key = "header:notes",
        contentType = "header"
    ) {
        Text("Ghi chú của tôi")
    }

    items(
        items = notes,
        key = { it.stableKey },
        contentType = { row ->
            if (row.hasThumbnail) {
                "note:with-thumbnail"
            } else {
                "note:text-only"
            }
        }
    ) { row ->
        NoteRow(row, onOpen = {})
    }

    item(
        key = "footer:load-state",
        contentType = "footer"
    ) {
        Text("Hết danh sách")
    }
}
```

`note:...`, `header:...` và `footer:...` là namespace khác nhau. Cần tránh key trùng **trong cùng LazyColumn**. Header không được sử dụng key "N01" nếu một note cũng có ID đó.

### 5.1. Stable key phải đáp ứng điều gì?

| Quy tắc | Cần | Ví dụ |
| --- | --- | --- |
| Unique trong list | Bắt buộc | A:N01 khác B:N01 |
| Stable cho cùng item qua reorder | Bắt buộc | Không dựa index/sort |
| Saveable vào Bundle trên Android | Cần khi item state restoration | `String/Int/Long` |
| Không đổi khi nội dung cập nhật | Nên | Title thay không đổi key |
| Không đổi khi server ACK | Nên | Local ID ổn định |
| Không chứa PII | Nên | Opaque account ID |
| Không dùng random tại composition | Bắt buộc | Không `UUID.randomUUID()` trong key lambda |

**Không gắn `updatedAtMillis` vào key:** chỉ cần edit lại note, key sẽ thay khiến row mất identity. UpdatedAt là **sort field**, không phải identity.

## 6. `contentType`: hình dạng của hàng khác định danh

Key trả lời: **“Đây là thực thể nào?”**. Content type trả lời: **“Hàng này dùng cấu trúc layout nào để tái sử dụng composition hiệu quả?”**

```kotlin
items(
    items = notes,
    key = { it.stableKey },
    contentType = {
        if (it.hasThumbnail) {
            "note:media"
        } else {
            "note:text"
        }
    }
) { note ->
    NoteRow(note, onOpen = {})
}
```

`contentType` **không** phải entity ID. Không dùng `noteId` làm contentType, vì như vậy mỗi row gần như có type riêng, mất cơ hội tái sử dụng composition giữa các item tương tự. Không gắn `syncState`, badge số lượng hay title vào contentType nếu chúng không làm thay đổi **cấu trúc** UI.

### 6.1. Bảng phân biệt

| Khía cạnh | `key` | `contentType` |
| --- | --- | --- |
| Ý nghĩa | Cùng một item qua update/reorder | Cùng loại bố cục/slot reuse |
| Duy nhất | Có, trong danh sách | Không; nhiều item chia sẻ |
| Thay khi title đổi | Không | Thường không |
| Thay khi có/không ảnh và bố cục khác | Không | Có thể |
| Dùng index | Không | Không |
| Dùng enum/string nhóm | Không đủ | Phù hợp |

Dù `contentType` giúp performance, không nên tạo quá nhiều nhóm nhỏ vô nghĩa. Chọn ít **nhóm cấu trúc thực sự khác nhau**: `header`, `note:text`, `note:media`, `placeholder`, `footer`.

## 7. State ở item: local UI khác business state

```kotlin
@Composable
fun NoteRow(
    note: NoteListRow,
    onOpen: (String) -> Unit
) {
    var expanded by rememberSaveable(
        note.stableKey
    ) {
        mutableStateOf(false)
    }

    Column {
        Text(
            text = note.title,
            modifier = Modifier.clickable {
                onOpen(note.noteId)
            }
        )
        if (expanded) {
            Text(note.preview)
        }
        TextButton(
            onClick = { expanded = !expanded }
        ) {
            Text(
                if (expanded) "Thu gọn" else "Mở rộng"
            )
        }
    }
}
```

Trong ví dụ trên, `expanded` là **UI state nhỏ**. Nhưng những trạng thái sau phải đến từ **repository/Room** chứ không giữ riêng trong từng row:

- Note đã ghim hay chưa.
- Draft nội dung người dùng đang sửa.
- Note đã xóa/tombstone.
- Status mutation đang PENDING/UNCERTAIN/ACKED.
- Account ownership/ACL.

Nếu user bấm “Ghim”, không chỉ sửa `remember { isPinned }`: phải ghi mutation/Room theo chính sách offline, rồi list Room phát lại. `rememberSaveable` cũng không thay thế nguồn dữ liệu bền qua mọi trường hợp process death.

### 7.1. Chú ý account khi điều hướng

Ví dụ `onOpen(note.noteId)` chỉ minh họa callback trong một màn đã scope theo account. Trong ứng dụng đa tài khoản, route/ViewModel phải biết **accountId** và kiểm tra quyền owner; nên truyền một `NoteIdentity(accountId, noteId)` hoặc lấy account scope đáng tin, không tự lấy `currentAccountId` muộn rồi mở nhầm B:N01 khi callback cũ thuộc A.

## 8. Lazy list và vị trí cuộn khi dữ liệu thay đổi

Stable key giúp Lazy layout giữ item đang nhìn theo **key** khi những item trước nó được thêm/xóa. Tuy nhiên, nó không bảo đảm giữ **cùng pixel offset** trong mọi hoàn cảnh:

- Nếu hàng cao/thấp thay đổi do font scale hoặc ảnh tải xong, các item có thể di chuyển tương đối.
- Nếu sort/filter thay đổi **chủ ý**, item đang nhìn có thể không còn trong tập kết quả.
- Nếu query switch A→B, không nên “giữ” vị trí note của A trên list B chỉ vì index giống nhau.
- Khi Paging placeholders thay đổi thành dữ liệu, keys/anchor/height của placeholders ảnh hưởng cảm nhận scroll.

### 8.1. Quy tắc reset vs giữ

| Sự kiện | Quy tắc UX gợi ý |
| --- | --- |
| Chèn note mới phía trên | Giữ anchor đang đọc nếu người dùng cuộn sâu |
| Mutation ACK chỉ đổi badge | Giữ vị trí, key không đổi |
| Pin note đang đọc làm reorder | Có thể giữ anchor theo key, hoặc scroll top theo thiết kế, cần test |
| Tìm kiếm từ “Room” sang “Kotlin” | Tạo query/list state mới, có thể reset đầu |
| Chuyển A sang B | Reset hoặc khôi phục scroll riêng cho B |
| Activity recreation cùng account/query | Cố gắng restore scroll từ saveable state/anchor |
| Xóa note đang hiển thị | Scroll tự điều chỉnh, không có anchor bị xóa; test UX |

### 8.2. Tách list state theo bộ khóa

```kotlin
@Composable
fun ScopedNoteList(
    accountId: String,
    search: String,
    sort: SortOrder,
    notes: List<NoteListRow>
) {
    key(accountId, search, sort) {
        val listState = rememberLazyListState()

        LazyColumn(state = listState) {
            items(
                items = notes,
                key = { it.stableKey }
            ) { row ->
                NoteRow(row, onOpen = {})
            }
        }
    }
}
```

`key(...)` ở composable scope làm state vòng đời list tách theo account/query/sort. Tùy navigation/back-stack policy, có thể muốn **lưu scroll riêng từng tab/account** thay vì reset, nhưng phải lưu theo đúng owner/query, không trộn. `rememberLazyListState` lưu được một số thông tin vị trí, không giữ cả dataset trong Bundle.

## 9. Phân trang: tránh đưa toàn bộ Room query vào ViewModel

Một cách thiếu hiệu quả:

```kotlin
// PHẢN VÍ DỤ khi bảng có 20.000 notes.
@Query(
    "SELECT * FROM notes " +
    "WHERE accountId=:accountId"
)
fun observeAll(
    accountId: String
): Flow<List<NoteEntity>>
```

Rồi mỗi lần Room phát thay đổi, ViewModel/Compose gọi `sortedBy` trên cả 20.000 row, sau đó `LazyColumn` chỉ vẽ một phần. Vấn đề:

1. Query materialize nhiều row và các field lớn.
2. RAM/GC tăng khi mỗi phiên bản list được phát.
3. Toàn bộ sort/filter có thể chạy lại khi worker ACK một row.
4. Một update badge có thể tạo lại list lớn nếu data layer không tối ưu.
5. UI có thể block nếu transform nằm trong composition/Main.

**Giải pháp cốt lõi:** DAO trả `PagingSource` với projection nhỏ, `Pager` tạo luồng `PagingData` theo query, UI chỉ request item gần viewport.

## 10. Entity Room đúng scope account

Mô hình tối giản cho danh sách ghi chú:

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [
        Index(
            value = [
                "accountId", "isDeleted",
                "isPinned", "updatedAtMillis", "noteId"
            ]
        )
    ]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val preview: String,
    val body: String,
    val updatedAtMillis: Long,
    val isPinned: Boolean,
    val isDeleted: Boolean,
    val hasThumbnail: Boolean,
    val thumbnailUri: String?,
    val syncState: String
)
```

**Điểm thiết kế:** `body` có thể dài, không cần cho list; `preview` có thể là một trường ngắn được cập nhật khi lưu nội dung. Trong production, cân nhắc full-text search, tách attachment metadata, profile query/index theo thiết bị. Đừng sao chép index mẫu mà không kiểm tra `EXPLAIN QUERY PLAN` và workload: index tăng chi phí ghi/DB size, đặc biệt khi Room/outbox cập nhật liên tục.

### 10.1. Khóa ghép cần có từ schema

A:N01 và B:N01 cùng tồn tại. Nếu chỉ dùng `noteId` làm Room primary key, record của B có thể ghi đè A; sai này **không thể sửa bằng LazyColumn key**. Từ database tới model và UI đều phải bảo toàn owner.

### 10.2. Tách dữ liệu lưu và dữ liệu hiển thị

```text
Room NoteEntity:
  accountId, noteId, title, preview,
  body, updatedAt, pinned, thumbnail URI,
  sync state, tombstone...

List NoteListRow:
  accountId, noteId, title, preview,
  updatedAt, pinned, thumbnail reference,
  sync state.

Editor:
  Account/note ID + full body/draft revision.

Outbox:
  mutationId, sequence, immutable payload,
  auth scope, retry/ACK state.
```

Không truyền `OutboxEntity` đầy đủ hoặc full note body tới từng list row chỉ để vẽ badge “Đang đồng bộ”.

## 11. Room DAO trả dữ liệu vừa đủ và có thứ tự xác định

```kotlin
import androidx.paging.PagingSource
import androidx.room.Dao
import androidx.room.Query

@Dao
interface NoteListDao {
    @Query(
        """
        SELECT
            accountId, noteId, title, preview,
            updatedAtMillis, isPinned, hasThumbnail,
            thumbnailUri, syncState
        FROM notes
        WHERE accountId = :accountId
          AND isDeleted = 0
          AND (:needle = '' OR
               title LIKE '%' || :needle || '%')
        ORDER BY
            isPinned DESC,
            updatedAtMillis DESC,
            noteId ASC
        """
    )
    fun pagingByAccount(
        accountId: String,
        needle: String
    ): PagingSource<Int, NoteListRow>
}
```

**Thứ tự có tie-breaker:** `updatedAtMillis` có thể bằng nhau trên hai notes. `noteId ASC` quyết định thứ tự cuối trong cùng account và pinned group, giúp pagination ổn định hơn và test lặp lại được. Nếu sort đổi, tạo DAO query tương ứng hoặc thiết kế sort policy an toàn, **không** ghép raw SQL user-input.

### 11.1. Lưu ý tìm kiếm với `LIKE`

- `:needle` được **bind parameter**, giúp tránh SQL injection kiểu nối raw query.
- `%`/`_` trong input vẫn là wildcard của SQL LIKE, không tự là literal search. Nếu user muốn tìm ký tự `%` thật, cần escape/cú pháp phù hợp.
- Biểu thức `LIKE '%' || :needle || '%'` và `OR :needle=''` có thể hạn chế index cho tìm kiếm quy mô lớn. Với 20.000 notes/keyword thường xuyên, cân nhắc **Room FTS**/search index và benchmark.
- Đừng gọi `pagingByAccount` ngay trong mỗi recomposition; `Pager` là trách nhiệm repository/ViewModel.

### 11.2. Projection phải khớp trường

`NoteListRow` khai báo đúng những column query trả về. Nếu thêm `hasThumbnail` hoặc đổi alias, cập nhật mapping/Room schema. Các UI-only derived properties như `stableKey` không yêu cầu cột riêng nếu được tính bằng Kotlin.

## 12. `PagingConfig` điều khiển tải và memory

Một cấu hình minh họa:

```kotlin
import androidx.paging.PagingConfig

val notesPagingConfig = PagingConfig(
    pageSize = 30,
    prefetchDistance = 10,
    initialLoadSize = 60,
    enablePlaceholders = true,
    maxSize = 180
)
```

Các tham số không phải “càng nhỏ càng mượt”:

| Field | Ý nghĩa | Trade-off |
| --- | --- | --- |
| `pageSize` | Kích thước tải yêu cầu một page | Nhỏ giảm RAM nhưng tăng số lần query; quá lớn làm chậm initial |
| `initialLoadSize` | Kích thước được yêu cầu lúc refresh đầu | Nên đủ hơn một viewport, thường vài page |
| `prefetchDistance` | Còn cách mép dữ liệu đã load bao nhiêu item thì prefetch | Quá 0 có thể hiện loading bất ngờ; quá lớn tải dư |
| `enablePlaceholders` | Cho phép `null` placeholders khi biết tổng số row | Giữ cảm nhận kích thước/scroll nhưng UI phải xử lý null |
| `maxSize` | Mức mục tiêu để loại bớt pages cũ | Best-effort; quá thấp có thể thrash khi cuộn ngược |
| `jumpThreshold` | Khi bỏ xa khoảng đã load, có thể invalidate để refresh | Cần `getRefreshKey` đúng của PagingSource |

Theo Paging docs, `maxSize` phải tối thiểu `pageSize + 2 * prefetchDistance`; ví dụ 180 >= 30 + 20. `maxSize` **không phải giới hạn cứng tuyệt đối**, do Paging còn giữ các pages trong prefetch window và có ngoại lệ.

### 12.1. Những giá trị trên chỉ là điểm bắt đầu

Với note row cao 80–140 dp, `pageSize=30` có thể đủ vài màn; với grid ảnh nhiều cột, cấu hình hợp lý có thể khác. Đo số row visible, độ trễ Room query, GC, scrolling speed và query plan rồi điều chỉnh. Không đưa một con số `30` thành chuẩn cho mọi thiết bị.

## 13. Repository + `Pager` tạo luồng theo query

```kotlin
import androidx.paging.Pager
import androidx.paging.PagingData
import kotlinx.coroutines.flow.Flow

class NoteListRepository(
    private val dao: NoteListDao
) {
    fun pages(
        accountId: String,
        needle: String
    ): Flow<PagingData<NoteListRow>> =
        Pager(
            config = notesPagingConfig,
            pagingSourceFactory = {
                dao.pagingByAccount(
                    accountId = accountId,
                    needle = needle
                )
            }
        ).flow
}
```

**Quan trọng:** factory phải tạo **PagingSource mới** khi Pager cần reload/invalidated. Không tạo một `PagingSource` rồi giữ singleton trong repository và trả lại instance cũ mỗi lần refresh.

### 13.1. Room là local source of truth

Nếu WorkManager cập nhật `syncState` của N03 từ `PENDING` sang `ACKED` trong Room, PagingSource có thể invalidated và một generation mới load lại dữ liệu. UI **không** cần gọi REST mỗi lần dựng row và không nên quản lý một mảng list song song tự merge response thủ công.

### 13.2. Repository không tự `toList()` PagingData

`PagingData` là **dòng generation/page events**, không phải `List<NoteListRow>` thường. Tránh chuyển nó thành list đầy đủ chỉ để sort/filter; như vậy phá mục tiêu pagination. Khi cần map nhỏ, dùng Paging `map`/`filter` có kiểm soát và đo chi phí; thường nên đẩy lọc/sort vào DAO.

## 14. ViewModel: account/query/sort xác định một pager generation

Một màn list có account, text search và sort order:

```kotlin
enum class SortOrder {
    PINNED_UPDATED_DESC,
    UPDATED_ASC
}

data class NoteListQuery(
    val accountId: String,
    val needle: String,
    val sort: SortOrder
)
```

Với ví dụ DAO phần 11 chỉ hỗ trợ `PINNED_UPDATED_DESC`; cần DAO thứ hai cho sort tăng dần:

```kotlin
@Query(
    """
    SELECT
        accountId, noteId, title, preview,
        updatedAtMillis, isPinned, hasThumbnail,
        thumbnailUri, syncState
    FROM notes
    WHERE accountId=:accountId
      AND isDeleted=0
      AND (:needle='' OR title LIKE '%' || :needle || '%')
    ORDER BY updatedAtMillis ASC, noteId ASC
    """
)
fun pagingByOldestFirst(
    accountId: String,
    needle: String
): PagingSource<Int, NoteListRow>
```

**Phương thức này phải được thêm vào `NoteListDao`**, trong cùng DAO, không phải SQL tự chạy ngoài interface. Repository được mở rộng để chọn sort:

```kotlin
fun pages(query: NoteListQuery): Flow<PagingData<NoteListRow>> {
    val factory = {
        when (query.sort) {
            SortOrder.PINNED_UPDATED_DESC ->
                dao.pagingByAccount(
                    query.accountId, query.needle
                )
            SortOrder.UPDATED_ASC ->
                dao.pagingByOldestFirst(
                    query.accountId, query.needle
                )
        }
    }
    return Pager(
        config = notesPagingConfig,
        pagingSourceFactory = factory
    ).flow
}
```

Đoạn trên là **phương thức bổ sung vào `NoteListRepository`**; không cần thêm một Pager cho từng recomposition. Query sort phải bền, xác định và có tie-breaker.


## 15. ViewModel dùng `flatMapLatest` để không trộn query A và B

Search text thường đổi rất nhanh khi người dùng gõ. Nếu tạo `Pager` từ mỗi keypress mà không hủy collection cũ, response A/query cũ có thể đến sau response B/query mới.

### 15.1. Trạng thái điều khiển query

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.paging.PagingData
import androidx.paging.cachedIn
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map

interface ActiveAccountStore {
    val activeAccountId: Flow<String?>
}

@OptIn(
    ExperimentalCoroutinesApi::class,
    FlowPreview::class
)
class NotesListViewModel(
    accounts: ActiveAccountStore,
    private val repository: NoteListRepository
) : ViewModel() {
    private val search =
        MutableStateFlow("")

    private val sort =
        MutableStateFlow(
            SortOrder.PINNED_UPDATED_DESC
        )

    fun setSearch(value: String) {
        search.value = value
    }

    fun setSort(value: SortOrder) {
        sort.value = value
    }

    val pages: Flow<PagingData<NoteListRow>> =
        combine(
            accounts.activeAccountId,
            search
                .debounce(300L)
                .map { it.trim() },
            sort
        ) { accountId, needle, order ->
            if (accountId.isNullOrBlank()) {
                null
            } else {
                NoteListQuery(
                    accountId = accountId,
                    needle = needle,
                    sort = order
                )
            }
        }
            .distinctUntilChanged()
            .flatMapLatest { query ->
                if (query == null) {
                    flowOf(PagingData.empty<NoteListRow>())
                } else {
                    repository.pages(query)
                }
            }
            .cachedIn(viewModelScope)
}
```

**Điểm cần nhớ:**

- `debounce` giảm tần suất tạo generation khi gõ. Trên thiết bị yếu, phải đo UX; 300 ms chỉ là ví dụ.
- `distinctUntilChanged` tránh tạo lại khi điều kiện query không đổi.
- `flatMapLatest` ngừng collect luồng Paging cũ khi account/filter/sort thay đổi.
- `cachedIn(viewModelScope)` sau query switching cho phép UI re-collect theo lifecycle mà không phải tạo lại page events không cần thiết.
- `cachedIn` không đồng nghĩa tải toàn bộ 20.000 rows lên memory; cache liên quan PagingData generation.
- Khi logout, dòng mới phát `PagingData.empty()`; nhưng UI có thể tạm giữ snapshot từ emission trước trong một khoảng rất ngắn. **Chống lộ dữ liệu tài khoản** còn cần lifecycle/screen scope và gate trên owner khi render, không chỉ dựa `flatMapLatest`.

### 15.2. Đừng tạo `Pager` trong Composable

```kotlin
// PHẢN VÍ DỤ:
@Composable
fun BadScreen(dao: NoteListDao) {
    val pages = Pager(
        config = PagingConfig(20),
        pagingSourceFactory = {
            dao.pagingByAccount("A", "")
        }
    ).flow
    // Mỗi recomposition có thể tạo flow/Pager khác.
}
```

Mỗi Composable rerun không phải một lifecycle để khởi tạo data source. Để repository/ViewModel sở hữu dòng dữ liệu và UI chỉ collect.

## 16. Compose nhận `PagingData` qua `LazyPagingItems`

Dùng thư viện `androidx.paging:paging-compose` tương thích với project.

### 16.1. Một screen hoàn chỉnh ở mức list

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.key
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.paging.LoadState
import androidx.paging.compose.collectAsLazyPagingItems
import androidx.paging.compose.itemContentType
import androidx.paging.compose.itemKey

@Composable
fun NotesPagingScreen(
    viewModel: NotesListViewModel,
    displayedAccountId: String,
    search: String,
    sort: SortOrder,
    onOpen: (accountId: String, noteId: String) -> Unit
) {
    // Đổi owner/query/sort: có vòng đời list state
    // mới để không lẫn scroll và UI state của B/A.
    key(displayedAccountId, search, sort) {
        val paged =
            viewModel.pages.collectAsLazyPagingItems()

        val refresh = paged.loadState.refresh
        val append = paged.loadState.append
        val hasRows = paged.itemCount > 0

        if (!hasRows && refresh is LoadState.Loading) {
            CircularProgressIndicator()
            return@key
        }

        if (!hasRows && refresh is LoadState.Error) {
            Column {
                Text("Chưa tải được danh sách")
                Button(onClick = { paged.retry() }) {
                    Text("Thử lại")
                }
            }
            return@key
        }

        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            verticalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            if (refresh is LoadState.Error && hasRows) {
                item(
                    key = "banner:refresh-error",
                    contentType = "banner"
                ) {
                    TextButton(
                        onClick = { paged.retry() }
                    ) {
                        Text(
                            "Làm mới chưa hoàn tất; " +
                                "vẫn hiển thị dữ liệu đã lưu"
                        )
                    }
                }
            }

            items(
                count = paged.itemCount,
                key = paged.itemKey { it.stableKey },
                contentType = paged.itemContentType {
                    if (it.hasThumbnail) {
                        "note:media"
                    } else {
                        "note:text"
                    }
                }
            ) { index ->
                val row = paged[index]

                when {
                    row == null ->
                        NoteRowSkeleton()

                    row.accountId != displayedAccountId ->
                        // Không lộ hàng A trong màn B
                        // nếu một generation cũ còn hiện.
                        NoteRowSkeleton()

                    else ->
                        NoteRow(
                            note = row,
                            onOpen = { noteId ->
                                onOpen(row.accountId, noteId)
                            }
                        )
                }
            }

            when (append) {
                is LoadState.Loading -> {
                    item(
                        key = "footer:loading",
                        contentType = "footer"
                    ) {
                        CircularProgressIndicator()
                    }
                }

                is LoadState.Error -> {
                    item(
                        key = "footer:error",
                        contentType = "footer"
                    ) {
                        TextButton(
                            onClick = { paged.retry() }
                        ) {
                            Text("Không tải thêm được. Thử lại")
                        }
                    }
                }

                is LoadState.NotLoading -> Unit
            }
        }

        if (!hasRows && refresh is LoadState.NotLoading) {
            Text("Không có ghi chú phù hợp")
        }
    }
}
```

**Giới hạn quan trọng của mẫu trên:** `displayedAccountId` phải đến từ phiên/account scope đáng tin và phải **đồng bộ với query của ViewModel**. Nếu account đổi từ A sang B trong lúc pager A vẫn phát các items cũ, chỉ thay row bằng skeleton là một **lớp phòng vệ cuối**, không phải chiến lược chính. Production nên đưa account ID vào khóa khởi tạo ViewModel/screen hoặc phiên query, khi chuyển account đặt UI vào `Loading/Unknown` cho generation B và thu hồi tương tác với dữ liệu A.

### 16.2. Skeleton giữ kích thước gần hàng thật

```kotlin
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.material3.Text
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NoteRowSkeleton() {
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .height(88.dp)
    ) {
        Text(
            "Đang tải ghi chú",
            modifier = Modifier
                .align(Alignment.CenterStart)
        )
    }
}
```

Ví dụ cần import `androidx.compose.ui.Alignment`. Trong production có thể dùng skeleton shape không lặp thông báo accessibility 30 lần; phát một announcement trạng thái load ở cấp list, và **giữ chiều cao tương đối hợp lý** so với row thật để giảm nhảy scroll.

### 16.3. Một lưu ý về `itemKey` placeholders

`LazyPagingItems.itemKey { it.stableKey }` tự xử lý key dự phòng khi một item chưa được load và đang là `null` placeholder; tương tự `itemContentType` có loại mặc định cho placeholder. **Không** tự tạo `"note:" + index` cho placeholders rồi cố đổi sang note ID sau load; dùng helper của Paging Compose.

## 17. `get` khác `peek` khi đọc một item

Với Paging Compose:

- `paged[index]` (operator get) vừa lấy item đang có, vừa **thông báo access** để Paging quyết định có cần tải thêm.
- `paged.peek(index)` đọc snapshot **không báo access**, hữu ích cho diagnostics/inspection mà không muốn kích hoạt load.
- `paged.itemSnapshotList` chỉ có snapshot đang được trình bày, **không phải toàn bộ dataset**.

Trong row builder của `LazyColumn`, thông thường dùng `paged[index]` để Paging nhận viewport access. Không thay tất cả bằng `peek(index)`; có thể vô tình làm prefetch không xảy ra.

### 17.1. Không tự gọi load cho từng row từ mạng

```kotlin
// PHẢN VÍ DỤ:
items(
    count = paged.itemCount
) { index ->
    val row = paged[index]
    LaunchedEffect(index) {
        api.getDetailByPosition(index)
    }
}
```

Mỗi lần scroll/recomposition có thể tạo N+1 API requests, dữ liệu bị sai nếu items đổi vị trí. Hàng nên dùng model đã được repository/Room phân trang, và detail chỉ tải khi user mở note.

## 18. `LoadState`: refresh, append, prepend

Paging phân biệt:

| LoadState | Diễn giải | UX gợi ý |
| --- | --- | --- |
| `refresh = Loading`, chưa có hàng | Initial query/refresh đang chạy | Skeleton/progress có thời hạn |
| `refresh = Error`, không có dữ liệu | Không thể hiển thị list | Error + retry |
| `refresh = Error`, còn cache rows | Một nguồn refresh lỗi nhưng data sẵn còn | Banner nhỏ, giữ rows |
| `append = Loading` | Đang tải tiếp khi gần cuối | Footer spinner |
| `append = Error` | Tải thêm thất bại | Footer retry, giữ rows cũ |
| `prepend = Loading/Error` | Tải theo hướng trước nếu nguồn hỗ trợ | Header spinner/retry |
| `NotLoading(endOfPaginationReached=true)` | Không còn page ở hướng tương ứng | Không phát request vô hạn |

`LoadState` có hai phần cần biết khi có RemoteMediator: `source` (Room PagingSource) và `mediator` (network/cache sync). `CombinedLoadStates.refresh` giúp đưa ra trạng thái tổng hợp có chủ ý để UI; khi muốn biết lỗi có phải Room hay network, xem `loadState.source.refresh` và `loadState.mediator?.refresh` riêng.

### 18.1. Mạng lỗi nhưng Room cache còn

Nếu dùng RemoteMediator, `mediator.refresh = Error` nhưng `source.refresh = NotLoading` và list có rows, **không** được xóa list rồi thay cả màn bằng “Không có Internet”. Hiển thị dữ liệu Room có sẵn, thêm banner “Chưa cập nhật từ máy chủ” và nút retry khi phù hợp.

### 18.2. `retry()` khác `refresh()`

`retry()` thử lại các load đã thất bại **trong generation hiện tại**; dùng cho footer hoặc refresh lỗi. `refresh()` tạo **một generation mới**, kích hoạt quá trình làm mới theo policy/Paging/RemoteMediator. Không gọi `refresh()` trong body mỗi lần Compose recomposition:

```kotlin
// PHẢN VÍ DỤ: không được làm ở top-level Composable.
if (paged.itemCount == 0) {
    paged.refresh()
}
```

Như vậy có thể tạo vòng lặp refresh hoặc network storm. Chỉ refresh theo hành động user/pull-to-refresh hoặc tín hiệu dữ liệu rõ ràng.

## 19. Placeholders: đúng UX mới giúp scroll ổn định

`enablePlaceholders=true` chỉ có `null` placeholders nếu source có thể đếm số lượng items chưa load. Room thường có thể cung cấp số lượng qua query tương ứng; source mạng trực tiếp có thể không biết total count.

### 19.1. Lợi ích và giá phải trả

| Có placeholders | Không placeholders |
| --- | --- |
| Scrollbar/list height có thể dựa total count | Chỉ có loaded rows |
| Có thể jump gần cuối với source hỗ trợ | Cần tải dần để đi xa |
| Phải render `null` skeleton | Ít xử lý placeholder hơn |
| Cần kích thước skeleton gần row thật | Thường dễ giữ chiều cao per loaded row |
| Với ảnh/row khác chiều cao, vẫn có thể thay đổi layout | Có thể ít nhảy placeholder nhưng itemCount tăng dần |

Không tự để placeholder có height=0; LazyColumn có thể đo rất nhiều items “vừa” trong viewport và tạo load bất thường. Android list docs cũng cảnh báo item zero-size ảnh hưởng hiệu năng lazy layout.

### 19.2. Font lớn và TalkBack

Nếu font scale 2.0 khiến hàng thật cao 160 dp còn skeleton hardcode 60 dp, khi load item sẽ nhảy nhiều hơn. Có thể thiết kế placeholder dùng padding/min-height linh hoạt, thống nhất khoảng cách và tránh ảnh chưa kích thước làm đổi chiều cao quá mạnh. Khi TalkBack đọc một danh sách dài, không thông báo mỗi skeleton là một ghi chú hoàn chỉnh.

## 20. Xử lý empty state chính xác

`paged.itemCount==0` một mình **không** nghĩa “tài khoản không có ghi chú”. Nó có thể là:

- Refresh chưa xong.
- Không có row theo filter nhưng account còn notes khác.
- Chưa đăng nhập/account scope chưa xác nhận.
- RemoteMediator đang offline và Room chưa có cache.
- SQL query lỗi hoặc Room migration lỗi.

Gợi ý state cho màn list:

```text
Account required? -> SignIn/Loading
Initial refresh Loading & no rows -> Loading
Initial refresh Error & no rows -> Error with retry
NotLoading & no rows -> Empty query/account
Rows present & append Error -> Rows + footer retry
Rows present & mediator Error -> Rows + offline banner
Rows present & item syncState=UNCERTAIN -> Badge "Đang đối soát"
```

Đừng kết luận "Đã đồng bộ" chỉ vì Paging loads đã `NotLoading`: trạng thái đồng bộ mutation thuộc **Room outbox/server ACK**, khác việc page từ cache đã load xong.

## 21. Dữ liệu hàng đủ nhỏ, bất biến và có cấu trúc

`NoteListRow` trong bài chỉ chứa các trường hiển thị. Trong UI mỗi row:

- Chỉ hiển thị **title, excerpt ngắn, thời điểm, pinned badge, sync badge, thumbnail**.
- Không cần full `body` hoặc `OutboxEntity.payloadJson`.
- Callback chuyển `accountId/noteId` hoặc immutable identity, không gửi toàn bộ mutable entity để save.
- Không tạo object Bitmap cỡ 4K, không parse JSON 100 KB hay chạy regex nặng ở composition.
- Nếu cần trạng thái chọn/expanded tạm, state này được keyed theo row identity.

### 21.1. Không trộn mutable list vào state mà không có contract

```kotlin
// PHẢN VÍ DỤ với mutable list ngoài Compose state:
val notes = mutableListOf<NoteListRow>()
notes[0] = replacement
// Compose/Paging không tự phát event đúng chỉ vì list đổi.
```

Room Flow/Paging cung cấp snapshot/generation mới khi database thay đổi. Trong UI, ưu tiên immutable DTO và dữ liệu emit có thể quan sát; không tự giữ một danh sách mutable thứ hai rồi sync thủ công từ WorkManager callbacks.

### 21.2. Một trường syncState và invalidation

Nếu một worker ACK 100 mutations trong vài giây, Room có thể invalidate PagingSource nhiều lần và gây list update. Đo tần suất invalidation, projection, query, mô hình sync badge và cỡ transaction trước khi tối ưu; **không** tự bỏ trường syncState khỏi Room rồi giả “mọi note đã sync” để giảm recomposition.

## 22. Ảnh thumbnail: một lỗi thường lớn hơn Paging

Đưa full-size ảnh 4000×3000 vào mỗi note row sẽ làm decode/upload bitmap, RAM/GC và GPU cost cao dù Paging chỉ hiển thị 10 rows.

### 22.1. Dùng thumbnail request với kích thước ràng buộc

Ví dụ sử dụng **Coil 3** (cần dependency tương thích `io.coil-kt.coil3:coil-compose` và đúng source URI/file permission):

```kotlin
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.draw.clip
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import coil3.compose.AsyncImage

@Composable
fun NoteThumbnail(
    uri: String
) {
    AsyncImage(
        model = uri,
        contentDescription = null,
        modifier = Modifier
            .size(56.dp)
            .clip(RoundedCornerShape(6.dp))
    )
}
```

**Lưu ý:** `AsyncImage` là ví dụ từ thư viện Coil, không phải `AsyncImage` của hệ thống ChatGPT. App phải tự thêm dependency, giữ quyền đọc URI (Photo Picker/private file), lifecycle, cache và placeholder hợp lệ. `contentDescription=null` phù hợp khi thumbnail chỉ trang trí và row đã có tên note; nếu ảnh chứa nội dung quan trọng, cần mô tả accessible hoặc mở chi tiết có nhãn.

### 22.2. Không decode trong composable

```kotlin
// PHẢN VÍ DỤ:
@Composable
fun BadThumbnail(bytes: ByteArray) {
    val bitmap =
        BitmapFactory.decodeByteArray(
            bytes, 0, bytes.size
        )
    // decode là việc nặng và có thể lặp.
}
```

Để image loader tự thực hiện load/decode/cache/cancellation off-main và request kích thước đích. Tránh truyền `ByteArray` ảnh full size trong mỗi `NoteListRow`; giữ ID/URI.

### 22.3. Giữ chiều cao row ổn định

Nếu thumbnail tải sau, row không nên nở từ 0dp lên 300dp chỉ vì ảnh chưa có intrinsic size. Reserve kích cỡ cố định/thích ứng theo layout; nếu row media thật sự có chiều cao khác row text, phân loại `contentType` cho hai dạng.

## 23. Chi phí tính toán trong Composable và ViewModel

### 23.1. Phản ví dụ sort mọi lần compose

```kotlin
@Composable
fun BadSortedList(
    notes: List<NoteListRow>
) {
    val sorted =
        notes.sortedByDescending {
            it.updatedAtMillis
        }

    LazyColumn {
        items(sorted) { note ->
            NoteRow(note, onOpen = {})
        }
    }
}
```

Sort `O(N log N)` trên main nếu chạy trong composition. `remember(notes) { sort }` giảm tính lặp khi `notes` không đổi, **nhưng lần đầu vẫn có cost trên main**. Với Paging, nên đặt `ORDER BY` ổn định trong Room DAO/query; chỉ dùng client sort nếu thứ tự nguồn không hỗ trợ và tập dữ liệu đủ nhỏ/có lý do.

### 23.2. Phản ví dụ tìm index tuyến tính ở mỗi row

```kotlin
// PHẢN VÍ DỤ: mỗi row tìm lại vị trí.
items(notes) { note ->
    val index = notes.indexOf(note)
    Text("Hàng " + index)
}
```

Nếu cần index của list **đã materialize đủ**, dùng `itemsIndexed` thay vì `indexOf`. Với Paging, dùng index callback của `items(count=...)` cho vị trí hiện tại, nhưng **không lưu index làm identity hoặc server sequence**.

### 23.3. Hạn chế CPU transform lớn ở `map` trên Main

`Flow.map { entireList.sortedBy ... }` chạy trong coroutine context của collector nếu không có `flowOn`/dispatcher phù hợp. Với Room/Paging, tránh gom cả data trước; cần transform nhỏ per item thì dùng `PagingData.map` theo layer và hiểu dispatcher. Không biến `Pager` thành `List` đầy đủ rồi mới `sorted`.

## 24. Hoạt động nền và Room invalidation

Ứng dụng offline-first có:

```text
User sửa A:N01
   -> Room transaction: draft + outbox
   -> WorkManager khi mạng phù hợp
   -> Server ACK
   -> Room transaction: cursor/outbox + sync badge
   -> Room invalidates PagingSource / row updates
   -> LazyPagingItems nhận dữ liệu mới
```

Nếu `syncState` thay nhưng `accountId/noteId` không đổi:

- `key` phải **giữ nguyên**.
- `contentType` thường **giữ nguyên** nếu cấu trúc row không đổi.
- Các hàng ngoài vùng nhìn thấy không nên bị decode lại ảnh full-size.
- Row N01 hiển thị badge mới từ **Room source of truth**, không từ WorkInfo “SUCCEEDED”.

Không thêm `updatedAtMillis` vào key hay đặt timestamp sync ACK làm sort timestamp nếu nghiệp vụ muốn sort theo **last edited**. Một ACK về muộn không nên tự đẩy note lên đầu list nếu nội dung không thay đổi; nếu product muốn sort theo “last synced”, đó là quy tắc khác cần test riêng.

## 25. Paging 3 và Room `PagingSource` invalidation

Room theo dõi bảng có liên quan; khi dữ liệu thay đổi, `PagingSource` có thể bị invalidated và `Pager` tạo generation mới. Đây là cơ chế phù hợp khi:

- User thêm note đầu danh sách.
- User pin/unpin note.
- Worker cập nhật badge sync.
- User xóa/tombstone note.
- Bộ lọc/query thay đổi.

### 25.1. Vì sao thứ tự SQL phải total/deterministic?

```sql
-- Thiếu tie-breaker:
ORDER BY updatedAtMillis DESC

-- Tốt hơn trong cùng account:
ORDER BY updatedAtMillis DESC, noteId ASC
```

Hai notes cùng timestamp nếu không có tie-breaker có thể đổi thứ tự giữa các query/page generations, gây mất ổn định vị trí và khó test. Tie-breaker phải là cột duy nhất trong scope query; ở đây `noteId` duy nhất trong mỗi account.

### 25.2. Paging offset vs keyset và thay đổi tập dữ liệu

Room PagingSource thường thực hiện truy vấn có giới hạn/offset phù hợp; khi chèn nhiều hàng phía đầu, nguồn được invalidated và reload. Với feed rất lớn/cập nhật liên tục, offset paging từ server có thể **trùng/bỏ sót record** nếu các trang được tính trên dataset đang thay đổi. Server nên có cursor/keyset/snapshot contract khi phù hợp. Không tự sửa bằng key `index`.

### 25.3. Không gọi `pagingSource.invalidate()` trên mỗi frame

Room cung cấp cơ chế invalidation. Khi account/query thay, phát generation mới. Không trigger invalidate/refresh liên tục từ callback composition chỉ vì row count thay đổi.

## 26. Offline-first: phân biệt đọc cache và đồng bộ mutation

`RemoteMediator`, `PagingSource` và `WorkManager` có nhiệm vụ khác nhau:

| Thành phần | Nhiệm vụ | Không phải |
| --- | --- | --- |
| Room `PagingSource` | Đọc các hàng đã cache trong DB theo page | HTTP uploader |
| `RemoteMediator` | Theo nhu cầu Paging, tải remote pages và ghi vào Room | Outbox mutation processor |
| Room outbox | Lưu local changes chưa ACK | Danh sách đã sync |
| WorkManager sync | Upload/download mutation theo constraints/policy | Trực tiếp dựng UI |
| Compose LazyPagingItems | Present pages + load states | Source of truth bền |

### 26.1. Sơ đồ luồng

```mermaid
flowchart LR
    A[Compose LazyColumn] --> B[LazyPagingItems]
    B --> C[Pager]
    C --> D[Room PagingSource]
    D --> E[(Room notes cache)]
    C --> M[RemoteMediator]
    M --> N[HTTP page API]
    N --> M
    M --> E
    U[User edit note] --> R[Room transaction]
    R --> E
    R --> O[(Room outbox)]
    O --> W[WorkManager]
    W --> S[HTTPS mutation API]
    S --> W
    W --> E
    W --> O
```

**Quan trọng:** `RemoteMediator` quyết định network paging khi cần fetch, **không tự upload local draft/outbox**. WorkManager có thể đồng bộ mutation khi user không nhìn list; `RemoteMediator` có thể tải cache khi user cuộn, nhưng không được xóa local draft chưa ACK chỉ vì server refresh trả dữ liệu cũ.

## 27. Khi nào thêm `RemoteMediator`?

Nếu danh sách 20.000 notes hoàn toàn trong Room và WorkManager đồng bộ đủ, có thể dùng **Room-only Pager**. Nếu server cung cấp hàng triệu notes, local cache có giới hạn và muốn tải thêm theo viewport, cân nhắc `RemoteMediator`.

### 27.1. Các bước cơ bản

1. Room giữ entity cache và remote pagination keys **theo account/query/sort**.
2. `Pager` nhận `remoteMediator` và `pagingSourceFactory` từ Room.
3. `RemoteMediator.load(REFRESH/APPEND/PREPEND)` xác định cursor.
4. Fetch page qua network suspend API.
5. Ghi entities + remote key trong **Room transaction**.
6. Room invalidates source, UI đọc từ Room.
7. Khi offline, kết quả đã cache vẫn đọc được; load state của mediator báo lỗi/retry.
8. Không xóa hoặc ghi đè những rows có local outbox chưa ACK nếu không có conflict policy.

### 27.2. Remote key phải theo query

```text
RemoteKey identity:
  accountId + queryFingerprint + sort + boundary

Không đúng:
  globalKey = nextPage=5  (dùng chung A/B)

Đúng:
  A/query="kotlin"/sort=recent -> nextCursor="A-K-6"
  B/query="kotlin"/sort=recent -> nextCursor="B-K-3"
```

Nếu đổi filter rồi dùng cursor cũ, có thể thiếu/trùng pages hoặc trộn account. Server cursor có thể là opaque string, không nhất thiết Int page number.

### 27.3. `REFRESH` không phải `DELETE FROM notes` vô điều kiện

Trong app offline-first, user có thể đang sửa A:N01; server còn bản cũ. Nếu `RemoteMediator` REFRESH xóa toàn bộ bảng notes rồi insert lại từ server, nó có thể xóa **local unsynced draft** và làm outbox trỏ tới record không tồn tại.

Cần thiết kế cache remote và local overlay/merge policy, transaction bảo vệ dữ liệu chưa ACK, conflict resolution và tombstones. Có thể có hai bảng `remote_notes` / `local_notes` hoặc một bảng với dirty flag và revision, nhưng phải chứng minh invariant bằng tests, không chỉ nhìn danh sách “đã load”.

## 28. `RemoteMediator` skeleton có phạm vi rõ

Một skeleton để diễn đạt giao thức, **chưa phải implementation có thể copy chạy ngay** vì server API, remote keys DAO và merge policy chưa có:

```kotlin
@OptIn(ExperimentalPagingApi::class)
class NotesRemoteMediator(
    private val accountId: String,
    private val query: String,
    private val sort: SortOrder,
    private val db: NotesDatabase,
    private val api: NotesPageApi,
    private val keys: RemoteKeyDao
) : RemoteMediator<Int, NoteListRow>() {

    override suspend fun load(
        loadType: LoadType,
        state: PagingState<Int, NoteListRow>
    ): MediatorResult {
        val cursor = when (loadType) {
            LoadType.REFRESH -> null

            LoadType.APPEND ->
                keys.nextCursor(accountId, query, sort)
                    ?: return MediatorResult.Success(
                        endOfPaginationReached = true
                    )

            LoadType.PREPEND ->
                return MediatorResult.Success(
                    endOfPaginationReached = true
                )
        }

        return try {
            val page = api.loadNotes(
                accountId = accountId,
                query = query,
                cursor = cursor,
                limit = state.config.pageSize
            )

            db.withTransaction {
                // Apply merge policy:
                // - Không xóa local dirty notes.
                // - Upsert remote cache theo owner.
                // - Ghi nextCursor cùng transaction.
                // - Không ghi đè draft/outbox chưa ACK.
                keys.save(
                    accountId,
                    query,
                    sort,
                    page.nextCursor
                )
            }

            MediatorResult.Success(
                endOfPaginationReached =
                    page.nextCursor == null
            )
        } catch (
            cancelled: CancellationException
        ) {
            throw cancelled
        } catch (error: IOException) {
            MediatorResult.Error(error)
        } catch (error: HttpException) {
            MediatorResult.Error(error)
        }
    }
}
```

**Đây là mã thiết kế để thảo luận, không phải mẫu production hoàn chỉnh:** thiếu các repository/server/schema definitions và phần upsert notes thực tế. Generic `RemoteMediator<Int, NoteListRow>` đã khớp với `PagingSource<Int, NoteListRow>` của Room; cursor server kiểu `String` được lưu trong bảng RemoteKey, **không** dùng làm type key của Room PagingSource. Các lời gọi `keys.nextCursor/save` phải được triển khai với đủ bộ khóa account/query/sort; đồng thời còn phải bổ sung merge policy và phân biệt cache chưa khởi tạo với hết trang.

### 28.1. Khóa remote key khi kết thúc

Nếu `nextCursor=null` sau trang cuối, phải ghi rõ end-of-pagination state, phân biệt **chưa có remote key** với **đã tới cuối**. Một `null` cursor không rõ nghĩa có thể khiến `APPEND` luôn trả “đã xong” khi chưa tải trang nào. Production cần metadata có `initialized/endReached` và tests cho cache trống, query mới, offline, refresh. 


## 29. Một ví dụ về keyset pagination từ server

Giả sử backend trả:

```json
{
  "items": [
    {"accountId": "A", "noteId": "N01", "updatedAt": 1000},
    {"accountId": "A", "noteId": "N02", "updatedAt": 950}
  ],
  "nextCursor": "opaque-A-cursor-2"
}
```

`nextCursor` là token opaque do server cấp. Không tự lấy `index=2` hoặc `noteId="N02"` rồi ghép thành URL nếu server không có contract đó. Server phải bảo đảm:

- Cursor gắn với đúng **account + filter + sort**.
- Thứ tự có tie-breaker (ví dụ `updatedAt DESC, noteId ASC`).
- Tính nhất quán khi insert/delete/pin trong lúc user đang cuộn.
- Cơ chế invalidation/refresh khi cursor hết hạn.
- Phản hồi lỗi/401/429 không được coi là “đã hết trang”.
- Không dùng token đăng nhập B để fetch cursor của account A.

### 29.1. Cache key và remote key cùng transaction

```text
RemoteMediator APPEND:
  read key(account A, query q, sort recent)
    -> network fetch cursor C1
    -> Room.withTransaction {
         merge remote page rows (không xóa local dirty)
         save key for account/query/sort -> C2
       }
    -> MediatorResult.Success(endReached = false)
    -> Room invalidates PagingSource
```

Nếu row insert thành công nhưng remote key không commit, một APPEND sau restart có thể fetch lại cùng page; nếu key commit nhưng items không insert, user có thể **bị bỏ qua một trang**. Cần transaction và tests.

### 29.2. Merge offline không phải REPLACE vô điều kiện

Đừng thực hiện:

```sql
-- PHẢN VÍ DỤ ý tưởng:
DELETE FROM notes WHERE accountId='A';
-- insert tất cả bản server mới
```

Nếu A:N01 còn draft/outbox chưa ACK, thao tác này có thể hủy nội dung sửa offline. Một giải pháp cần metadata serverVersion/localRevision/dirty/tombstone, đối soát xung đột theo ứng dụng. **Paging không định nghĩa chiến lược conflict** thay cho bạn.

## 30. Thêm hàng ngày tháng và `insertSeparators`

Đôi khi list có các nhóm “Hôm nay”, “Hôm qua” xen giữa notes. Với danh sách lớn, đừng materialize toàn bộ 20.000 note rồi `groupBy` trong Composable mỗi lần. Paging có biến đổi `insertSeparators` để sinh các separator items khi pages được tải.

### 30.1. Một mô hình UI phân biệt hình dạng

```kotlin
sealed interface NotesFeedItem {
    val stableKey: String
    val contentType: String

    data class Note(
        val value: NoteListRow
    ) : NotesFeedItem {
        override val stableKey: String =
            value.stableKey

        override val contentType: String =
            if (value.hasThumbnail) {
                "note:media"
            } else {
                "note:text"
            }
    }

    data class DayHeader(
        val dayId: String
    ) : NotesFeedItem {
        override val stableKey: String =
            "day:" + dayId

        override val contentType: String =
            "header:day"
    }
}
```

**Lưu ý về identity:** Nếu hai ngày trong hai account có thể xuất hiện trong **cùng list**, `DayHeader` nên có accountId trong key, hoặc thiết kế list chỉ chứa một account. Với mixed feed nhiều loại, đảm bảo namespace không va chạm; không dùng nội dung tiêu đề ngày dựa locale làm key nếu nó thay đổi do ngôn ngữ.

### 30.2. Ý tưởng biến đổi page

```kotlin
import androidx.paging.insertSeparators
import androidx.paging.map
import kotlinx.coroutines.flow.map

fun Flow<PagingData<NoteListRow>>.withDayHeaders():
    Flow<PagingData<NotesFeedItem>> =
    map { paging ->
        paging
            .map { note ->
                NotesFeedItem.Note(note)
                    as NotesFeedItem
            }
            .insertSeparators { before, after ->
                // Hợp đồng giả định groupDay() là hàm
                // chuyển timestamp thành day bucket
                // ổn định trong một timezone đã chọn.
                val next = after as? NotesFeedItem.Note
                    ?: return@insertSeparators null

                val previous =
                    before as? NotesFeedItem.Note

                val nextDay =
                    groupDay(next.value.updatedAtMillis)
                val previousDay =
                    previous?.let {
                        groupDay(it.value.updatedAtMillis)
                    }

                if (nextDay != previousDay) {
                    NotesFeedItem.DayHeader(nextDay)
                } else {
                    null
                }
            }
    }
```

`groupDay` trong ví dụ là **hàm chính sách ngày của sản phẩm cần triển khai**, không phải API Android. Nếu timezone người dùng thay đổi, group headings có thể đổi; phải test sorting/date boundary và stable keys. Nếu phiên bản Paging có API transform khác, điều chỉnh import/typing theo dependency thực.

### 30.3. Không chia “một item” thành cả trăm hàng

Nếu đặt toàn bộ một ngày gồm 1.000 notes trong **một `item`** của LazyColumn, Compose có thể phải compose/measure tất cả nội dung cùng một item, phá lazy behavior. Mỗi note vẫn nên là một item độc lập; header được thêm làm item riêng có key/contentType riêng.

## 31. Các trạng thái cần quan sát khi cuộn

Một list mượt chưa đủ nếu khi mất mạng hoặc logout nó hiển thị sai trạng thái:

| Trạng thái | Danh sách | Action đúng |
| --- | --- | --- |
| Local Room query đang load | Loading/skeleton có kích thước | Không nói "không có notes" |
| Room có cache, remote network offline | Vẫn render cached rows | Banner offline/retry |
| Local outbox còn PENDING | Rows vẫn hiển thị | Badge chờ sync |
| Outbox có UNCERTAIN | Dữ liệu vẫn local | Báo đang đối soát, không claim ACK |
| Append network failed | Các rows cũ vẫn hiện | Footer retry |
| User đổi account | Không show A khi scope đã thành B | Gate/generation và list state riêng |
| Server trả trang rỗng hợp lệ | End reached theo contract | Không request vô tận |
| Server 401 | Cần credential đúng account | Không fetch lại bằng token account khác |
| User xóa note | Tombstone/merge policy | Không cho row cũ tự xuất hiện sau refresh |
| Process death | Room rows bền | Pager tạo lại và đọc local |

Nếu việc render một badge từ WorkInfo làm row N01 liên tục bị invalidated, quan sát bằng System Trace/Room query; không dùng mutable UI-only boolean làm nguồn trạng thái business để né invalidation.

## 32. Danh sách thích ứng với thiết bị, font lớn và TalkBack

### 32.1. Hàng không được có chiều cao cố định quá nhỏ

```kotlin
@Composable
fun AccessibleNoteRow(
    note: NoteListRow,
    onOpen: (String, String) -> Unit
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .defaultMinSize(minHeight = 72.dp)
            .clickable {
                onOpen(note.accountId, note.noteId)
            }
            .padding(12.dp)
    ) {
        if (note.hasThumbnail &&
            note.thumbnailUri != null
        ) {
            NoteThumbnail(note.thumbnailUri)
        }

        Column(
            modifier = Modifier.weight(1f)
        ) {
            Text(note.title)
            Text(note.preview)
            if (note.syncState == "PENDING") {
                Text("Đang chờ đồng bộ")
            }
        }
    }
}
```

Để compile, ví dụ cần Compose layout/material imports tương ứng (xem các đoạn trước). `defaultMinSize` bảo đảm chiều cao tối thiểu nhưng **cho phép row tăng** nếu font scale lớn. Tránh hardcode `height(64.dp)` với title ba dòng khiến text bị cắt ở cỡ chữ lớn.

### 32.2. Stable key không thay thế semantics

TalkBack cần row/title/action có mô tả rõ và vùng chạm đủ rộng; stable keys không tự tạo accessibility semantics. Nếu row có một nút "Ghim" và nút "Mở", cung cấp semantics/actions không nhập nhằng; tránh lặp lại `Text("Đang tải ghi chú")` ở hàng trăm placeholders như nội dung thật.

### 32.3. Adaptive layout có thể đổi list/grid

Điện thoại dọc dùng `LazyColumn`; tablet có thể dùng `LazyVerticalGrid` với `GridCells.Adaptive`. Identity của note phải vẫn là `accountId/noteId`, không dùng index/column position. Vì bố cục khác, **scroll position restore có thể cần chính sách riêng**, không bảo đảm index của list và grid có cùng ý nghĩa.

## 33. Nhiệm vụ kiểm thử: đặt kỳ vọng về tính đúng trước hiệu năng

Một phép tối ưu tốt cần bảo vệ ít nhất:

1. **Không mất state:** checkbox expanded/selection/scroll không nhảy sang sai note khi chèn/xóa.
2. **Không sai account:** A:N01 và B:N01 không chia sẻ key/business data.
3. **Không mất local edit:** refresh từ server không ghi đè draft A chưa ACK.
4. **Không gửi trùng:** load thêm không kích hoạt upload outbox hoặc tạo mutation mới.
5. **Không báo synced giả:** Paging `NotLoading` không thay server ACK.
6. **Không lộ ảnh/tệp:** thumbnail URI thuộc đúng account và quyền truy cập vẫn hợp lệ.
7. **Không block Main:** không decode/sort/filter toàn list trong composition.
8. **Không load vô hạn:** placeholders/RemoteMediator có end-of-pagination và kích thước hợp lý.

### 33.1. Test pyramid phù hợp

| Cấp | Công cụ | Mục tiêu |
| --- | --- | --- |
| JVM unit | JUnit/Kotlin fake keys/filter | Key unique, query sort policy |
| Paging test | `paging-testing` + `asSnapshot` | Pages/refresh/scroll/content |
| Room integration | AndroidJUnit4 + Room in-memory/file-backed | DAO projection/order/account/transactions |
| Compose UI | Compose test rule | Reorder giữ state đúng row, placeholders/load states |
| Network+DB | MockWebServer + RemoteMediator + Room | Cursor, merge, retry/offline |
| Background | WorkManager test driver | Work finishes/outbox not lost |
| Performance | Macrobenchmark + System Trace | Frame timing/cold/warm/scroll |
| Device/compatibility | Emulator/máy thật nhiều API/font | UI, memory, jank, lifecycle |

Không bắt mọi test chạy Macrobenchmark vì chậm; cũng không cho rằng unit test key xanh đồng nghĩa danh sách đã mượt trên điện thoại cấu hình thấp.

## 34. Unit test cho key ổn định

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class NoteListKeyTest {

    @Test
    fun sameNoteKeepsKeyAcrossUpdatedTitleAndPin() {
        val before = noteItemKey("A", "N01")
        val after = noteItemKey("A", "N01")

        assertEquals(before, after)
        assertTrue(before.startsWith("note:"))
    }

    @Test
    fun sameNoteIdDifferentAccountsHaveDifferentKeys() {
        assertNotEquals(
            noteItemKey("A", "N01"),
            noteItemKey("B", "N01")
        )
    }

    @Test
    fun lengthPrefixAvoidsDelimiterAmbiguity() {
        assertNotEquals(
            noteItemKey("A:", "N01"),
            noteItemKey("A", ":N01")
        )
    }

    @Test
    fun insertionDoesNotChangeExistingKeys() {
        val original = listOf(
            "N01", "N02", "N03"
        ).map { noteItemKey("A", it) }

        val inserted = listOf(
            "N00", "N01", "N02", "N03"
        ).map { noteItemKey("A", it) }

        assertEquals(
            original,
            inserted.drop(1)
        )
    }
}
```

**Đây chỉ là test helper key**, không tự chứng minh Compose scroll state được giữ. Compose UI instrumentation test cần chèn item thực, cuộn, bật expanded ở N02 và kiểm tra expanded vẫn gắn N02 khi N00 được insert.

## 35. Room integration test với cùng noteId ở A và B

Trước hết bổ sung các thao tác fixture vào `NoteListDao`:

```kotlin
import androidx.room.Upsert

@Upsert
suspend fun upsert(row: NoteEntity)

@Query(
    "UPDATE notes SET isPinned=:pinned " +
    "WHERE accountId=:accountId AND noteId=:noteId"
)
suspend fun setPinned(
    accountId: String,
    noteId: String,
    pinned: Boolean
): Int
```

Các method trên phải được **đặt trong interface `NoteListDao`** đã định nghĩa, không là top-level functions. `NotesDatabase` của project cần chứa `NoteEntity` và `NoteListDao` phù hợp; ví dụ Room setup:

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteListDao(): NoteListDao
}
```

`version=1` là schema mẫu **mới** phục vụ bài học, không phải khuyến nghị thay database production đang có Room/outbox bằng một DB chỉ chứa notes.

### 35.1. Fixture builder

```kotlin
fun testNote(
    accountId: String,
    noteId: String,
    title: String,
    time: Long,
    pinned: Boolean = false
): NoteEntity = NoteEntity(
    accountId = accountId,
    noteId = noteId,
    title = title,
    preview = "Test excerpt",
    body = "Long body not needed in list",
    updatedAtMillis = time,
    isPinned = pinned,
    isDeleted = false,
    hasThumbnail = false,
    thumbnailUri = null,
    syncState = "PENDING"
)
```

### 35.2. Test Room paging query thật

```kotlin
import android.content.Context
import androidx.paging.PagingSource
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NoteListDaoPagingTest {

    @Test
    fun accountScopeAndSortAreCorrect() = runTest {
        val context =
            ApplicationProvider
                .getApplicationContext<Context>()
        val db = Room.inMemoryDatabaseBuilder(
            context,
            NotesDatabase::class.java
        ).build()

        try {
            val dao = db.noteListDao()
            dao.upsert(
                testNote("A", "N01", "A1", 1000)
            )
            dao.upsert(
                testNote("A", "N02", "A2", 950, true)
            )
            dao.upsert(
                testNote("A", "N03", "A3", 1000)
            )
            dao.upsert(
                testNote("B", "N01", "B1", 2000)
            )

            val source =
                dao.pagingByAccount("A", "")

            val result = source.load(
                PagingSource.LoadParams.Refresh(
                    key = null,
                    loadSize = 20,
                    placeholdersEnabled = false
                )
            )
            val page = result as
                PagingSource.LoadResult.Page<
                    Int, NoteListRow
                >

            assertEquals(
                listOf("N02", "N01", "N03"),
                page.data.map { it.noteId }
            )
            assertTrue(
                page.data.all {
                    it.accountId == "A"
                }
            )
            assertEquals(
                listOf("A2", "A1", "A3"),
                page.data.map { it.title }
            )
        } finally {
            db.close()
        }
    }
}
```

Test chứng minh **SQL thực**: N02 pinned trước, N01 và N03 có timestamp bằng nhau nên `noteId ASC` quyết định, và B:N01 không xuất hiện. Đây là Android instrumentation/in-memory Room test, **chưa** chứng minh persistence qua process death; test đó cần file-backed DB/harness riêng.

### 35.3. Sai lầm test phổ biến

`Mock<NoteListDao>` trả list đã sắp xếp đúng không chứng minh SQL có `WHERE accountId` hoặc `ORDER BY`. Nếu hành vi cần xác minh nằm trong Room, phải chạy Room thật. Một test fake repository có thể dùng để kiểm tra ViewModel query generation, nhưng không thay DB integration.

## 36. Paging test `asSnapshot` không cần Compose UI

Thư viện `androidx.paging:paging-testing` cung cấp `asSnapshot` để mô phỏng scroll và nhận snapshot đã tải. Khi dùng `PagingData.from(...)` trực tiếp, bạn có thể bỏ qua cơ chế tải từng page; để test Paging load, dùng một `PagingSourceFactory` từ `Flow<List<Value>>` hoặc một PagingSource fake có kiểm soát.

### 36.1. Test mô phỏng scroll

```kotlin
import androidx.paging.Pager
import androidx.paging.PagingConfig
import androidx.paging.testing.asPagingSourceFactory
import androidx.paging.testing.asSnapshot
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertTrue
import org.junit.Test

class NotePagingFlowTest {

    @Test
    fun loadedPagesRemainWithinAccountScope() =
        runTest {
            val items = (1..100).map { number ->
                NoteListRow(
                    accountId = "A",
                    noteId = "N" + number,
                    title = "Ghi chú " + number,
                    preview = "",
                    updatedAtMillis =
                        (1000 - number).toLong(),
                    isPinned = false,
                    hasThumbnail = false,
                    thumbnailUri = null,
                    syncState = "PENDING"
                )
            }

            val factory =
                flowOf(items).asPagingSourceFactory()

            val flow = Pager(
                config = PagingConfig(
                    pageSize = 10,
                    initialLoadSize = 20,
                    enablePlaceholders = false
                ),
                pagingSourceFactory = factory
            ).flow

            val snapshot = flow.asSnapshot {
                scrollTo(index = 65)
            }

            assertTrue(snapshot.isNotEmpty())
            assertTrue(
                snapshot.all {
                    it.accountId == "A"
                }
            )
            assertTrue(
                snapshot.any {
                    it.noteId == "N66"
                }
            )
        }
}
```

`asSnapshot` được thiết kế cho `runTest`. Nó trả các items **đã được trình bày/tải theo kịch bản**, không chứng minh 100 items luôn được materialize; kết quả phụ thuộc `PagingConfig`/prefetch. Test nên assert những item cần thiết và owner/order, không hardcode “snapshot phải có đúng pageSize 10 items” khi `initialLoadSize/prefetchDistance` có thể tải hơn.

### 36.2. Cần test khác cho query đổi nhanh

Với ViewModel, tạo `FakeActiveAccountStore` và repository fake theo query, phát A rồi B; assert flow mới chỉ chứa B. Nhưng để bảo vệ UI ở khoảng chuyển generation, còn cần Compose test với screen scope/gate, vì một lần `asSnapshot` không mô phỏng tất cả tác động lên màn đang vẽ.

## 37. Compose UI test khi row reorder

Kịch bản chính:

```text
Before:
  Index0 A:N01 [expanded=false]
  Index1 A:N02 [expanded=true]
  Index2 A:N03 [expanded=false]

Action:
  Insert A:N00 at index0
  Reorder pinned N03 before N01

Expected:
  A:N02 still [expanded=true]
  Other rows not accidentally expanded
  UI scroll anchor behaves per policy
```

### 37.1. Cần một test harness quan sát được

Ví dụ test có thể dùng một `mutableStateListOf<NoteListRow>` làm **fixture list** (không phải source of truth production), truyền vào `LazyColumn(items(...,key=...))`, thao tác thêm note và assert semantics của nút “Mở rộng N02”/nội dung preview.

Không assert chỉ bằng vị trí index 2 sau khi insert, vì đó chính là điều dễ đổi khi correct implementation làm reorder. Chọn node theo **identity/text/semantics** của note.

### 37.2. Test Activity recreation khác process death

Key saveable và `rememberSaveable` có thể hỗ trợ khôi phục item-local UI state khi Activity recreation trong những điều kiện lifecycle phù hợp. Nhưng nếu process bị kill, Room vẫn là nguồn ghi chú bền; không yêu cầu mọi accordion expanded/selection nhất thiết sống qua force-stop. Đặt expected result theo chính sách UX đã định.

## 38. Test offline và RemoteMediator

Một test tích hợp cần mô phỏng:

1. Seed Room với A:N01 và A:N02, trong đó N01 đang có local draft/outbox chưa ACK.
2. Mở `Pager` với Room PagingSource + RemoteMediator gắn fake HTTP/MockWebServer.
3. Cho network offline, trigger mediator REFRESH.
4. Assert Room rows cũ vẫn hiển thị; `loadState.mediator?.refresh` báo lỗi phù hợp và UI có retry/banner.
5. Cho network online, backend trả page A:N03/N04 với cursor.
6. Assert remote key đúng account/filter/sort, cache chỉ nhận những row hợp lệ.
7. Assert N01 local pending payload và outbox **không** bị xóa/ghi đè.
8. Gọi APPEND tới cuối; assert end reached, không lặp network vô hạn.
9. Chuyển account B; assert không dùng cursor/token A và không xuất hiện A:N01 trong B.
10. Sau process recreation, remote keys và local cache còn theo chính sách, không lấy cursor từ singleton RAM cũ.

**Điểm quan trọng:** Một fake backend trả status 200 không chứng minh UI không gửi HTTP dư. Test nên kiểm tra **request count, cursor, accountId, filter, idempotency, Room transaction**.

## 39. Macrobenchmark để đánh giá cuộn danh sách

Ở bước chẩn đoán, dùng Debug, Layout Inspector, composition tracing, StrictMode/Perfetto. Khi đánh giá kết quả, đo trên **release-like APK** bằng Macrobenchmark.

### 39.1. Metric nên quan sát

| Metric | Ý nghĩa | Khi quan trọng |
| --- | --- | --- |
| `frameDurationCpuMs` | CPU duration của frame theo công cụ | CPU-heavy row, recomposition |
| `frameOverrunMs` | Deadline overrun (có từ API phù hợp, thường >=31) | Jank/frame latency |
| P50/P90/P95/P99 | Phân bố và tail latency | Cuộn nhanh, tải ảnh bất chợt |
| App heap/GC | Áp lực RAM | Bitmap/page quá lớn |
| SQL query timing | Latency truy vấn | Index, LIKE, repeated invalidation |
| Network request count | Over-fetch/load storm | RemoteMediator/placeholders |
| Scroll anchor drift | Item đang đọc có bị mất | Key/height/filter |

Không so sánh FPS hay P95 của debug build với release-like rồi kết luận thay đổi code hiệu quả, vì debug Compose/lazy layout có overhead đáng kể.

### 39.2. Khung benchmark (cần app test thật)

```kotlin
import androidx.benchmark.macro.FrameTimingMetric
import androidx.benchmark.macro.StartupMode
import androidx.benchmark.macro.junit4.MacrobenchmarkRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.uiautomator.By
import androidx.test.uiautomator.Direction
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotesScrollBenchmark {

    @get:Rule
    val rule = MacrobenchmarkRule()

    @Test
    fun scrollNotes() = rule.measureRepeated(
        packageName = "com.example.notes",
        metrics = listOf(FrameTimingMetric()),
        startupMode = StartupMode.WARM,
        iterations = 8,
        setupBlock = {
            pressHome()
            startActivityAndWait()
            // Dùng fixture/account A cố định;
            // chuẩn bị màn danh sách trước đo.
        },
        measureBlock = {
            val list = checkNotNull(
                device.findObject(
                    By.res("com.example.notes:id/notes_list")
                )
            )

            list.fling(Direction.DOWN)
            device.waitForIdle()
            list.fling(Direction.UP)
            device.waitForIdle()
        }
    )
}
```

**Khung, không phải benchmark đã thực thi:** App Compose phải gắn test-visible semantics/resource ID tương ứng hoặc chọn UIAutomator selector khác. `fling` cần view scrollable thực. Setup cần cache/dữ liệu/thời điểm rõ; đừng đưa thao tác tạo 20.000 note vào `measureBlock` nếu chỉ muốn đo scrolling.

### 39.3. Baseline Profile không thay key hoặc Paging

Baseline Profiles có thể giảm JIT/interpreter overhead của những code paths thường gặp, nhất là startup/scroll. Nhưng profile không sửa **định danh state sai, query thiếu WHERE account, decode full bitmap hoặc RemoteMediator xóa local dirty**. Chạy correctness tests trước, sau đó đánh giá Baseline Profile và benchmark trên thiết bị đại diện.

## 40. Ví dụ số liệu trước/sau và cách đọc

**Số liệu minh họa**, không phải kết quả từ repository hiện tại:

| Quan sát | Trước | Sau |
| --- | ---: | ---: |
| Rows đưa vào UI lúc mở lần đầu | 20.000 | khoảng vài chục |
| Heap tăng khi mở list | +62 MB | +9 MB |
| P95 frame overrun trên một máy API 35 | +26 ms | −2 ms |
| P99 frame duration | 120 ms | 28 ms |
| Số SQL queries trong 1 lần cuộn ngắn | 300 | 6 |
| Tình huống row expanded bị gắn nhầm | Có | Không |
| Số request remote khi list full offline | 40 lần lặp | 1 lỗi/đường retry có kiểm soát |

Khi diễn giải:

- **Rows đưa vào UI** khác số row đang lưu trong Room; Paging không phải xóa DB để giảm memory.
- P95 âm ở `frameOverrunMs` là frame trước deadline, không có nghĩa mỗi frame âm đúng 2 ms.
- SQL query count giảm không chứng minh mọi query nhanh hơn; xem execution time/query plan.
- Không mặc định paging luôn giảm heap đúng tỷ lệ 20.000/30; caches và ảnh còn ảnh hưởng.
- Một lần đo tốt không đại diện mọi thiết bị. Cần lặp lại với cùng data, refresh rate, warm/cold state và build.
- Tính đúng A/B/state qua reorder là một **điều kiện riêng**, không thể chỉ đo bằng frame metric.


## 41. Ma trận nghiệm thu: khóa, phân trang và dữ liệu hàng

| Mã | Tình huống | Kiểm tra bắt buộc |
| --- | --- | --- |
| LS01 | Chèn N00 trước N01 | Key N01 không đổi; state N01 không chuyển sang N00 |
| LS02 | Pin N03 lên đầu | Trạng thái expanded/selected gắn ID, không gắn index |
| LS03 | Xóa item giữa list | Không dùng key index, scroll phản ứng hợp lệ |
| LS04 | A:N01 và B:N01 | Key khác và Room query scoped theo account |
| LS05 | Đổi title N01 | Key không đổi |
| LS06 | Server ACK N01 | Key/scroll không thay chỉ do ACK |
| LS07 | Local UUID chuyển server ID | Có chiến lược identity stable, không đổi ngẫu nhiên |
| LS08 | Header/row/footer | Keys không va chạm |
| LS09 | Hai row media/text | `contentType` theo cấu trúc, không theo ID |
| LS10 | 10.000 rows trong `Column` | Nhận diện eager composition không phù hợp |
| LS11 | 10.000 rows trong `LazyColumn` nhưng data list eager | CPU/RAM vẫn lớn; phân trang data layer |
| LS12 | `SELECT *` body lớn | Projection nhỏ và query cost cải thiện |
| LS13 | Room sắp xếp timestamp trùng | Có tie-breaker `noteId ASC` |
| LS14 | SQL thiếu accountId | Room integration test fail |
| LS15 | `LIKE` input có % hoặc _ | Contract escape/search semantics rõ |
| LS16 | Index theo workload | Query plan và write overhead được đo |
| LS17 | Page size quá nhỏ | Query count/append churn được đo |
| LS18 | Page size quá lớn | RAM/initial load latency được đo |
| LS19 | `maxSize` dưới minimum | Config/test phát hiện; không áp bất hợp lệ |
| LS20 | Placeholder `null` | Skeleton hợp lệ, không crash |
| LS21 | Placeholder 0dp | Không gây RemoteMediator load storm |
| LS22 | `paged[index]` | Paging nhận access/prefetch như thiết kế |
| LS23 | `peek(index)` trong row | Không dùng sai khiến prefetch mất |
| LS24 | List refresh Loading | UI không hiển thị Empty sớm |
| LS25 | List refresh Error, không có cache | Error + retry |
| LS26 | Append Error có cache | Giữ rows cũ, footer retry |
| LS27 | Network offline, Room có cache | Rows vẫn đọc được, không trắng màn |
| LS28 | WorkManager ACK một note | Badge update từ Room, không gắn sai state |
| LS29 | Outbox UNCERTAIN | Không báo “Đã đồng bộ” chỉ do Paging NotLoading |
| LS30 | Search text đổi nhanh | Debounce/generation đúng query cuối |
| LS31 | Account switch A→B | Không render snapshot A trên màn B |
| LS32 | Sort đổi | Pager/query state mới, anchor theo UX |
| LS33 | Remote key A/query 1 | Không dùng cho B/query 2 |
| LS34 | RemoteMediator REFRESH | Không xóa local dirty/outbox |
| LS35 | Remote page đến cuối | EndReached đúng, không load lặp vô tận |
| LS36 | URI ảnh không truy cập được | Placeholder/failure, không crash/list blocked |
| LS37 | Thumbnail full-size | Image loader resize/cache off-main |
| LS38 | Font scale 2.0/TalkBack | Row không cắt chữ, semantics rõ |
| LS39 | Tablet grid thay phone list | Identity giữ, scroll restore có policy |
| LS40 | Macrobenchmark scrolling | Same build/device/data, frame metrics + trace |
| LS41 | Room PagingSource invalidated | New generation, owner/order đúng |
| LS42 | Process death lúc đang tải page | Room bền, ViewModel/Pager tạo lại |
| LS43 | Worker stop giữa sync | Queue không mất, UI list vẫn dùng Room |
| LS44 | Header phân nhóm ngày | Stable header keys, không materialize toàn dataset |
| LS45 | `items.indexOf` trong row | Tránh O(N²), dùng index callback khi cần |
| LS46 | Recomposition nhiều nhưng frame ổn | Không tối ưu chỉ vì count; đo duration |
| LS47 | Key trùng | Test/helper phát hiện và Compose không render sai |
| LS48 | `contentType` đổi theo sync badge | Tránh churn cấu trúc không cần thiết |
| LS49 | Scroll lên/xuống qua maxSize | Pages drop/reload hợp lý, không crash |
| LS50 | Multi-process/foreground service cập nhật Room | Invalidation/reload đúng phạm vi app, không giả mọi cập nhật tức thì |

**PASS không đồng nghĩa chỉ nhìn thấy danh sách.** Chỉ đánh dấu hoàn tất khi ít nhất có: item identity đúng, account scope đúng, Room/outbox không mất, Paging không tải vô hạn, và performance được đo trên cấu hình phù hợp.

## 42. Bài thực hành: sửa một danh sách Notes Offline bị giật

### 42.1. Dữ kiện chung cho mỗi ca

Trong bài tập, ứng dụng Kotlin + Jetpack Compose có Room/Paging 3 và WorkManager. Dữ liệu:

| Row | Account | Note | UpdatedAt | Pinned | Loại |
| --- | --- | --- | ---: | --- | --- |
| A:N01 | A | N01 | 1.000 | Không | text |
| A:N02 | A | N02 | 1.000 | Không | media |
| A:N03 | A | N03 | 980 | Có | text |
| B:N01 | B | N01 | 2.000 | Không | text |

Giả định:

- `noteId` duy nhất **trong mỗi account**, không duy nhất trên toàn app.
- Sort mặc định: `isPinned DESC, updatedAtMillis DESC, noteId ASC`.
- `noteItemKey` là hàm length-prefix của phần 4.
- `PagingConfig(pageSize=30, initialLoadSize=60, prefetchDistance=10, maxSize=180, enablePlaceholders=true)`.
- `Room` là local source of truth; WorkManager chỉ thay đổi dữ liệu nghiệp vụ qua transactions, không trực tiếp cập nhật một mảng danh sách trong Compose.
- Những thời lượng/performance metrics trong đề là **số liệu giả lập**, không phải đo thật.
- Các ca **A–N độc lập**. Mỗi ca bắt đầu từ dữ kiện gốc, trừ thay đổi **được nêu riêng trong ca**. Không cộng dồn pin/edit/account switch hoặc cache giữa các ca.
- Khi ca nói “đã ACK”, giả định server ACK đúng mutation và Room transaction ghi nhận thành công. Khi ca nói “chưa rõ” không được tự coi là ACK.
- Không được suy phần tử đã vào RAM/đã render/đã ACK chỉ từ một chỉ số `itemCount` khi còn placeholders.

### 42.2. Ca A — chèn và đổi thứ tự trong một màn

```text
Màn account A (không bao gồm B):
  index0 A:N03 [expanded=false] pinned=true
  index1 A:N01 [expanded=false]
  index2 A:N02 [expanded=true]

Action:
  User thêm A:N00, pinned=true, updatedAt=1100.
  Sort lại theo rule mặc định.

Expected order:
  A:N00, A:N03, A:N01, A:N02
```

**Hỏi:** (1) Với key=index, `expanded` có thể chuyển nhầm sang item nào? (2) Với key stable, expanded phải ở note nào? (3) `N02` bị chuyển từ index nào sang index nào? (4) Vì sao không dùng `updatedAtMillis` làm key?

### 42.3. Ca B — hai tài khoản cùng noteId

```text
A:N01 và B:N01 có noteId = "N01".
User chuyển từ account A sang B.
Trong lúc Paging generation B chưa Ready,
một snapshot cũ của A có thể vẫn còn ở presenter.
```

**Hỏi:** (5) Key `noteId` đơn lẻ có đủ nếu hai account được ghép cùng list không? (6) Key gợi ý của A:N01 và B:N01 là gì? (7) Cần thêm bảo vệ gì khi rendering account B chưa có generation mới?

### 42.4. Ca C — hai note trùng timestamp

```text
A:N01 time=1000 pinned=false
A:N02 time=1000 pinned=false
A:N03 time=980 pinned=true
SQL chỉ ORDER BY updatedAtMillis DESC.
```

**Hỏi:** (8) Vì sao thứ tự có thể không ổn định ở ranh giới pages? (9) Thứ tự chính xác nếu áp rule mặc định đầy đủ? (10) Câu ORDER BY cần có những trường/tie-breaker nào?

### 42.5. Ca D — page size và prefetch

```text
Room account A có 20.000 notes.
pageSize=30, initialLoadSize=60,
prefetchDistance=10, maxSize=180.
Màn nhìn thấy 9 rows.
User cuộn tới vùng item 45.
```

**Hỏi:** (11) Có phải Compose đã dựng đủ 20.000 item không? (12) Có thể khẳng định chỉ có đúng 30 rows đang RAM không? (13) Khi item access gần cuối loaded region, tham số nào tác động đến prefetch? (14) `maxSize=180` có bảo đảm cứng không bao giờ quá 180 không?

### 42.6. Ca E — placeholders quá nhỏ

```text
Paging placeholders=true.
Room/RemoteMediator có 10.000 rows remote.
Skeleton có height=0.dp.
Một page trả 30 items.
Màn hình 780dp cao.
RemoteMediator liên tục bị gọi tải tiếp
để lấp vùng visible.
```

**Hỏi:** (15) Vấn đề chính là network chậm hay viewport calculation? (16) Thay placeholder thế nào? (17) Nếu ảnh chưa tải, làm sao hạn chế row height jump?

### 42.7. Ca F — refresh/append lỗi

```text
Room đã có 120 notes.
User cuộn được 70 rows.
RemoteMediator APPEND gặp IOException.
Source vẫn đọc Room bình thường.
```

**Hỏi:** (18) Có được thay toàn bộ list bằng full-screen Error không? (19) Nên dùng load-state nào để hiển thị footer retry? (20) Vì sao `retry()` hợp lý hơn gọi `refresh()` liên tục trong composition?

### 42.8. Ca G — offline nhưng có bản sửa chưa ACK

```text
Account A offline.
Room đã có N01/N02/N03.
A:N01 có local draft và outbox mutation a-101 PENDING.
User mở list; mediator refresh network thất bại.
```

**Hỏi:** (21) UI còn hiện notes được không? (22) Có được xóa a-101 khi refresh không? (23) Paging NotLoading của source có chứng minh server ACK a-101 không?

### 42.9. Ca H — remote cursor bị dùng sai tài khoản

```text
A/search="kotlin"/recent nextCursor="A-K-6"
B/search="kotlin"/recent nextCursor="B-K-3"
User chuyển sang B rồi cuộn đến cuối.
Implementation lại dùng global nextCursor="A-K-6".
```

**Hỏi:** (24) Lỗi nào có thể xảy ra? (25) Remote key nên scope theo những field nào? (26) Vì sao RemoteMediator cần Room transaction khi ghi page và cursor?

### 42.10. Ca I — WorkManager ACK badge

```text
A:N01 syncState=PENDING.
WorkManager gửi a-101, server ACK.
Room update syncState=ACKED.
title/updatedAt/isPinned không đổi.
```

**Hỏi:** (27) Key N01 có cần đổi không? (28) `contentType` có nên đổi không nếu badge vẫn nằm trong cùng cấu trúc? (29) N01 có nên nhảy lên đầu list chỉ vì ACK?

### 42.11. Ca J — decode ảnh trong Composable

```text
A:N02 có thumbnail URI.
Mã cũ decode ảnh 4000x3000 ngay trong NoteRow.
Mỗi row không dự trữ kích thước ảnh:
  trước ảnh height=0
  sau ảnh height=240dp
Trace Main cho thấy decode CPU 95ms.
```

**Hỏi:** (30) Paging 3 đã đủ sửa bug chưa? (31) Phương án image loader/kích thước nên dùng? (32) `contentType` nên phân biệt hai cấu trúc row nào?

### 42.12. Ca K — sort dữ liệu trong Compose

```text
DAO trả PagingSource sorted by updatedAt DESC.
Composable lại collect/mở rộng toàn bộ data
rồi sortedWith comparator mới trên Main
mỗi khi WorkManager update badge.
```

**Hỏi:** (33) Vì sao mất lợi ích Paging? (34) Cần đưa sort/filter vào đâu? (35) Dùng `remember(list) { sorted }` có giải quyết toàn bộ không?

### 42.13. Ca L — user đổi query khi còn request cũ

```text
t0 A/search="Room" đang load.
t1 User đổi search="Compose".
t2 Data "Compose" về trước.
t3 Data "Room" về muộn.
```

**Hỏi:** (36) ViewModel nên sử dụng operator nào? (37) Vì sao cũng cần `cachedIn(viewModelScope)` và dùng đúng vị trí? (38) Nếu account đổi A→B thì phòng vệ thêm gì?

### 42.14. Ca M — selection state và process recreation

```text
User expand N02, chọn N01.
`rememberSaveable` lưu UI state ở row.
System hủy Activity và tạo lại theo task state.
Room vẫn chứa danh sách/selection nghiệp vụ độc lập.
```

**Hỏi:** (39) Stable key giúp điều gì khi restore? (40) Có thể dùng `rememberSaveable` làm source of truth cho trạng thái ghim đã lưu Room không? (41) Nếu force-stop khiến accordion state không khôi phục, có mặc định là mất ghi chú không?

### 42.15. Ca N — so sánh performance có điều kiện

```text
Cùng một thiết bị Android 14, 60 Hz,
release-like APK, 20.000 notes,
8 iterations cho cùng kịch bản cuộn.

Trước:
  P95 frameOverrunMs = +24 ms
  heap delta = +55 MB

Sau:
  P95 frameOverrunMs = -3 ms
  heap delta = +11 MB
  A/B content đúng trong integration test.
```

**Hỏi:** (42) Có cơ sở nói cải thiện trên thiết bị này không? (43) Độ chênh P95 về giá trị số là bao nhiêu ms? (44) Có thể tuyên bố mọi điện thoại đều cải thiện đúng mức đó không? (45) Nếu source vẫn gửi duplicate remote requests, có được đóng nhiệm vụ không?

### 42.16. Tổng hợp

46. Tạo một playbook **sáu bước** từ bug report “danh sách giật” đến bằng chứng bản sửa.
47. Liệt kê **12 test độc lập** quan trọng nhất cho list key/Paging/offline/UX.
48. Vì sao `LazyColumn` và `Room PagingSource` là **hai lớp tối ưu khác nhau**?
49. Khi nào `itemCount==0` hợp lệ nhưng chưa phải empty state?
50. Một `contentType` nên bám theo **ID, title, syncState hay cấu trúc UI**? Giải thích.
51. Nếu app hiển thị sticky day header, điểm nào cần chú ý khi user đổi timezone/locale?
52. Nếu bạn muốn list mượt nhưng network tiếp tục tải pages vô hạn, hãy kiểm tra ba nguyên nhân trước tiên là gì?


## 43. Đáp án bài thực hành và lập luận

<details>
<summary>Xem lời giải cho 14 tình huống độc lập</summary>

**1.** Với key=index, `expanded` từng ở index2 (N02) có thể bị gắn vào **N01** sau khi chèn N00 lên đầu và đẩy N02 xuống index3. State đi theo **vị trí** thay vì thực thể.

**2.** Với `key=noteItemKey(accountId,noteId)`, `expanded=true` vẫn thuộc **A:N02** bất kể thứ tự thay đổi.

**3.** N02 từ **index2 → index3**, vì N00 pinned mới đứng đầu, sau đó N03 pinned, N01 rồi N02.

**4.** `updatedAtMillis` thay khi user sửa và có thể **trùng** giữa các notes. Nó là sort field, không phải identity.

**5.** Không đủ nếu hai account có cùng noteId và các UI/list scopes có thể bị reuse. Key phải gồm owner.

**6.** `noteItemKey("A","N01") = "note:1:A:3:N01"`; `noteItemKey("B","N01") = "note:1:B:3:N01"`. Hai String saveable, ổn định, khác nhau.

**7.** Hiển thị Loading/Unknown của B, tạo scope/generation list mới, `flatMapLatest` collector và guard owner trước render/callback. Key khác nhau **không tự ngăn lộ A** nếu snapshot cũ được vẽ khi foreground là B.

**8.** Hai hàng N01/N02 trùng updatedAt, `ORDER BY updatedAt DESC` thiếu tie-breaker nên thứ tự có thể khác giữa các trang/lần query.

**9.** Thứ tự chính xác của A: **N03 (pinned) → N01 → N02**.

**10.** `WHERE accountId=:accountId ORDER BY isPinned DESC, updatedAtMillis DESC, noteId ASC`. NoteId là unique tie-breaker trong một account.

**11.** Không. LazyColumn compose hàng gần viewport, Paging tải subset; 20.000 notes vẫn tồn tại trong Room.

**12.** Không. `initialLoadSize=60`, prefetch và cached pages có thể giữ hơn 30 rows; exact count phụ thuộc PagingSource.

**13.** `prefetchDistance=10` quyết định bắt đầu tải trước mép; `pageSize` là lượng được yêu cầu của page, không là hard cap mọi lần load.

**14.** Không. `maxSize=180` là giới hạn **best effort** với các ngoại lệ giữ pages/prefetch window, không là RAM limit tuyệt đối.

**15.** Placeholder cao 0 làm viewport được tính như còn nhiều chỗ, thúc đẩy load pages liên tiếp; mạng chậm có thể làm nặng thêm nhưng không phải nguyên nhân chính của đề.

**16.** Reserve kích thước hợp lý, ví dụ khoảng **88 dp** cho hàng text thường, và thích ứng với font/layout; không để 0dp.

**17.** Reserve thumbnail box (ví dụ 56dp), image loader decode/resize/cache bất đồng bộ và placeholder đúng tỷ lệ để tránh 0→240dp.

**18.** Không. Với 120 Room rows còn, giữ chúng; hiển thị footer Error/retry khi APPEND thất bại.

**19.** Dùng `paged.loadState.append`; để phân biệt lỗi Room/network, xem `source.append` và `mediator?.append`.

**20.** `retry()` thử load đã thất bại; `refresh()` trong composition có thể lặp vô hạn, mất scroll context và network storm. Refresh chỉ theo user event/policy.

**21.** Có. Room là nguồn hiển thị; mediator offline error không xóa dữ liệu đã cache. UI có thể thêm banner “Chưa cập nhật”.

**22.** Không. Outbox `a-101` chưa ACK phải còn và RemoteMediator REFRESH không được ghi đè bản draft chưa sync.

**23.** Không. `Paging.source.NotLoading` chỉ nói đọc local cache đã xong; ACK server là trạng thái nghiệp vụ riêng.

**24.** Dùng cursor A trên B gây trộn/thiếu/trùng pages hoặc vi phạm account scope.

**25.** Remote key theo **accountId + query/filter + sort + boundary**, và có metadata initialized/endReached.

**26.** Page rows và remote cursor phải cùng Room transaction; key lưu trước rows có thể bỏ trang, rows lưu trước key có thể tải lặp. Dirty rows cần merge policy.

**27.** Không. `noteItemKey(A,N01)` không đổi khi `syncState PENDING→ACKED`.

**28.** Không nếu badge vẫn nằm trong cùng row structure. `contentType` nên đổi khi UI chuyển cấu trúc (ví dụ từ text-only sang media).

**29.** Không: `updatedAt/isPinned` không đổi. Sync ACK không tự là last edited time.

**30.** Chưa. Paging giảm row count, nhưng row visible vẫn decode ảnh 4K trên Main gây jank.

**31.** Dùng image loader như Coil, request thumbnail nhỏ và reserve box size hợp lý; xử lý URI permission/cancellation.

**32.** `note:text` và `note:media` (header/footer có nhóm riêng), không dùng noteId.

**33.** Materialize rồi sort toàn list `O(N log N)` trên Main phá mục tiêu Paging, dễ lặp khi WorkManager cập nhật badge.

**34.** Đưa sort/filter vào Room `WHERE/ORDER BY`/FTS hoặc transform nhỏ ở data layer, có tie-breaker.

**35.** Không. `remember` vẫn tính sort lần đầu ở Main và không sửa việc Paging bị biến thành list đầy đủ.

**36.** `flatMapLatest` sau `debounce/distinctUntilChanged` hủy collection “Room” khi query chuyển sang “Compose”.

**37.** `cachedIn(viewModelScope)` sau query switching giúp re-collect/reuse generations mà không tạo pager thừa; không thay owner guard.

**38.** Scope DAO/query/token theo account, đặt UI B vào Loading, reset list state theo owner và guard callback/render A muộn.

**39.** Stable Bundle-saveable key giúp `rememberSaveable` gắn state item với đúng note qua reorder và Activity restoration trong điều kiện lifecycle phù hợp.

**40.** Không. Pinned status, nội dung note và outbox thuộc Room; `rememberSaveable` chỉ cho UI state nhỏ.

**41.** Không. Force-stop có thể làm mất accordion UI restoration nhưng không đồng nghĩa Room notes bị xóa.

**42.** Có. Cùng build/device/journey, P95 overrun **+24→−3 ms**, heap delta **+55→+11 MB**, integration test A/B đúng: có bằng chứng cải thiện trên setup đó.

**43.** Chênh lệch P95 là **27 ms giảm**; heap delta **44 MB giảm**. Đây là số liệu minh họa, không phải đo thật.

**44.** Không. CPU/GPU, refresh rate, OS, RAM, caching và nhiệt độ khác nhau; muốn khái quát cần đo nhiều máy.

**45.** Không. Duplicate remote requests gây tốn data/pin, rate limit và lỗi cursor; phải điều tra remote keys, placeholders, request count và refresh/retry.

**46.** Playbook sáu bước: (a) tái hiện với fixture cố định; (b) kiểm tra key, query, data shape; (c) capture trace/frame/SQL/network; (d) refactor theo nguyên nhân; (e) chạy unit/Room/Paging/Compose/offline tests; (f) Macrobenchmark release-like cùng scenario và ghi bằng chứng.

**47.** Mười hai test ví dụ: chèn item giữ expanded; pin reorder; A:N01/B:N01 key; SQL tie-breaker; projection không load body; source invalidation; append load; refresh lỗi có cache; placeholder không 0dp; RemoteMediator cursor A/B; local outbox không bị REFRESH xóa; account switch generation race.

**48.** `LazyColumn` tối ưu **composition/layout** cho các hàng chưa cần vẽ; `Room PagingSource` tối ưu **data load/materialization**, tức là hai tầng khác nhau.

**49.** Khi refresh Loading/Error, account chưa xác nhận, query mới chờ generation, offline cache chưa có nhưng remote chưa kết luận. Chỉ hiện Empty khi query hiện tại đã hoàn tất hợp lệ và không có items.

**50.** `contentType` theo **cấu trúc UI** (text/media/header/footer), chia sẻ được giữa nhiều rows; không theo ID/title hoặc badge trừ khi cấu trúc thật sự thay đổi.

**51.** Day buckets phụ thuộc timezone và quy tắc nhóm. Locale có thể thay label nhưng không nên làm key đổi nếu day identity giữ nguyên; khi timezone đổi cần tái tạo header/query/keys đúng policy, không duplicate ở ranh giới page.

**52.** Kiểm tra **(1)** placeholders/row height có bằng 0 hay quá thấp; **(2)** remote keys/end-of-pagination không phân biệt chưa tải với hết trang hoặc cursor bị loop; **(3)** Pager/flow có bị tái tạo/refresh liên tục trong composition hoặc bởi query state không ổn định. Sau đó so request logs/server contract.

</details>


## 44. Lỗi triển khai thường gặp và cách sửa

| Sai lầm | Hậu quả | Hướng sửa |
| --- | --- | --- |
| Key là index | State nhảy khi chèn/reorder | Key stable theo account/note |
| Key là random UUID trong Composable | Items luôn bị coi như mới | ID bền từ data layer |
| Key chỉ noteId trong list đa account | Trùng identity A/B | Include account owner |
| Key là updatedAt/title | Đổi key khi edit | Chỉ dùng identity |
| Key không Bundle-saveable | State restoration lỗi | Dùng String/primitive/Parcelable hợp lệ |
| Header trùng key note | Collision/wrong state | Namespace header/note/footer |
| contentType = noteId | Slot reuse kém | Group theo layout |
| contentType đổi theo badge | Churn không cần | Stable structural type |
| `Column` với 20.000 items | Compose toàn bộ hàng | LazyColumn/grid |
| `LazyColumn` với `Flow<List<Entity>>` full | DB/RAM/GC vẫn nặng | Room PagingSource |
| `SELECT *` full body | Tải bytes không dùng | UI projection |
| Sort all items trong Composable | CPU main jank | SQL ORDER BY/repository |
| `remember` coi như background thread | First compute vẫn block Main | Dời transform |
| `indexOf` trong mỗi row | O(N²) | itemsIndexed/index callback |
| Không có tie-breaker | Paging reorder không xác định | ID ASC ở cuối ORDER BY |
| LIKE query không có escaping policy | Search %/_ hành xử khác kỳ vọng | Escape/FTS phù hợp |
| Index SQL theo cảm tính | Writes chậm/DB to | EXPLAIN + benchmark |
| pageSize quá nhỏ | Load churn | Tune theo viewport |
| pageSize rất lớn | Initial stall/memory | Tune theo data shape |
| prefetchDistance = 0 vô cớ | Append load sát mép | Đo, dùng hợp lý |
| maxSize nhỏ hơn minimum | Config invalid | ≥ pageSize + 2×prefetch |
| Placeholders height 0 | Load storm / scroll jump | Skeleton realistic |
| `paged.peek(index)` thay access | Prefetch có thể không chạy | `paged[index]` ở row builder |
| Empty state chỉ dựa itemCount=0 | Báo không có data lúc Loading | Kiểm tra LoadState |
| Append error thay toàn list | Mất context/cache UX | Footer retry |
| `refresh()` trong recomposition | Vòng refresh vô hạn | Trigger theo user event |
| `cachedIn` trước query switch không chủ ý | Giữ generation cũ/race | `flatMapLatest` rồi cachedIn |
| Pager tạo trong Composable | Rerender/reload dư | Repository/ViewModel |
| Remote cursor global | Trộn account/filter | Key theo query scope |
| RemoteMediator REFRESH xóa local dirty | Mất bản sửa offline | Merge policy + Room tx |
| WorkInfo SUCCESS = list fully synced | Badge sai | Room outbox/server ACK |
| Ảnh decode full-size trên Main | Jank/GC | Image loader resized |
| Row 0→240dp sau ảnh load | Scroll jump | Reserve size |
| Nested vertical scroll vô giới hạn | Layout exception/khó cuộn | Một parent LazyColumn phù hợp |
| `@Test` với mock DAO kết luận SQL | Bỏ sót WHERE/account | Room instrumentation |
| Benchmark chỉ trên debug | Kết quả không phản ánh release | Release-like/R8 |
| Chỉ đo FPS, không test A/B | Có thể nhanh nhưng rò dữ liệu | Correctness + perf tests |
| Mọi tài khoản dùng cùng scroll state | B quay lại vị trí A | Scope account/query/sort |
| Force-stop rồi đòi UI state như Room | Hiểu sai lifecycle | Test dữ liệu bền riêng |
| Sticky headers groupBy toàn dataset | Paging bị phá | insertSeparators, stable keys |

## 45. Checklist trước khi phát hành

### 45.1. Identity và hành vi danh sách

- [ ] Mọi note có ID ổn định qua edit/sync/ACK.
- [ ] A:N01 và B:N01 có keys khác.
- [ ] `key` không dựa index, title, timestamp hay random.
- [ ] `key` là kiểu saveable cho Android Bundle.
- [ ] Header/footer/separator không va key note.
- [ ] `contentType` theo nhóm cấu trúc UI.
- [ ] Expanded/selection nhỏ gắn đúng note qua reorder.
- [ ] Business state (pinned/draft/sync) đọc từ Room.
- [ ] OnClick truyền đúng owner/account/note, không lấy current B muộn để mở A.
- [ ] Scroll anchor và quy tắc reset/restore theo account/query/sort đã xác định.
- [ ] Chèn/xóa/pin không làm item state của note khác đổi.
- [ ] Header ngày có timezone/key policy rõ.

### 45.2. Room/Paging và cache

- [ ] Room note entity primary key gồm accountId,noteId.
- [ ] DAO WHERE scope account, tombstone/filter phù hợp.
- [ ] Projection chỉ gồm field phục vụ hàng.
- [ ] SQL có ORDER BY deterministic + unique tie-breaker.
- [ ] Search `LIKE` wildcard handling hoặc FTS được kiểm thử.
- [ ] Index/query plan phù hợp workload.
- [ ] `pagingSourceFactory` tạo source mới khi cần.
- [ ] `Pager` sống ở repository/ViewModel, không trong composition.
- [ ] Search/filter/sort đổi bằng generation mới theo `flatMapLatest`.
- [ ] `cachedIn(viewModelScope)` đúng vị trí.
- [ ] `PagingConfig` được benchmark, không dùng một cỡ cho mọi list.
- [ ] `maxSize` không vi phạm minimum và hiểu best-effort.
- [ ] Placeholders chỉ bật khi source hỗ trợ counting phù hợp.
- [ ] Skeleton không 0dp/không quá khác kích thước row.
- [ ] UI xử lý `null` item và Paging helper `itemKey/itemContentType`.
- [ ] Đã phân biệt `get(index)` với `peek(index)`.
- [ ] Refresh/append/prepend load states có UI rõ và retry có kiểm soát.
- [ ] Empty state chờ khi refresh còn loading hoặc error.
- [ ] Room cached rows vẫn hiển thị khi RemoteMediator offline.
- [ ] Remote keys theo account/filter/sort, có initialized/endReached.
- [ ] RemoteMediator merge notes/keys cùng transaction.
- [ ] REFRESH không xóa unsynced drafts/outbox.
- [ ] HTTP/WorkManager state không bị đánh đồng Paging load state.
- [ ] Không có duplicate/unbounded remote paging requests.

### 45.3. Data shape, Compose và accessibility

- [ ] Không SELECT * body lớn cho list summary.
- [ ] Không parse JSON/full image decode trong Composable item.
- [ ] Thumbnail request kích cỡ phù hợp và có cache/cancel.
- [ ] URI quyền truy cập sau process recreation được xử lý.
- [ ] Row height ổn định, không bật nở ảnh khi load.
- [ ] Font scale lớn không làm mất title/action.
- [ ] TalkBack có nhãn/nút hợp lệ, skeleton không spam thông báo.
- [ ] Không tạo list mutable thứ hai làm source of truth.
- [ ] Không dùng `remember` thay cho tối ưu thuật toán thật.
- [ ] Không dùng `indexOf` O(N) cho từng hàng.
- [ ] Không phát state A muộn lên UI B.
- [ ] UI Compose Row không giữ network/database objects trong state.
- [ ] Nếu dùng tablet grid, identity giữ ổn và UX restore được test.

### 45.4. Kiểm thử và số liệu

- [ ] Unit tests cho key/helper/collision.
- [ ] Room integration tests account/filter/order/tie-breaker.
- [ ] Paging `asSnapshot` load/scroll/refresh tests.
- [ ] Compose UI test chèn/xóa/pin giữ expanded đúng note.
- [ ] UI tests cho Loading/Empty/Error/AppendRetry.
- [ ] RemoteMediator offline/network/RemoteKey transaction tests.
- [ ] Room outbox local unsynced không mất sau REFRESH.
- [ ] Account switch A→B khi Paging generation cũ đang tới.
- [ ] File-backed Room/process recreation test khi dữ liệu bền quan trọng.
- [ ] Macrobenchmark release-like với cùng fixture/device/startup mode.
- [ ] Đo P95/P99 frame overrun và trace khi có spike.
- [ ] Theo dõi heap/GC/thumbnail request size.
- [ ] Đã thử font lớn, TalkBack, dark mode, màn rộng.
- [ ] Android API/minSdk/targetSdk trong phạm vi sản phẩm được test.
- [ ] Kết luận cải thiện không vượt quá dữ liệu thử nghiệm.
- [ ] Không log nội dung note/token/URI nhạy cảm trong performance traces.

## 46. Tài liệu tham khảo chính thức

- [Android Developers — Lazy lists and lazy grids](https://developer.android.com/develop/ui/compose/lists): stable keys, Bundle-saveable, contentType, Paging, placeholder sizing, scroll state.
- [Android Developers — Compose performance](https://developer.android.com/develop/ui/compose/performance): stable identity, composition, tracing và baseline profiles.
- [Android Developers — Compose performance best practices](https://developer.android.com/develop/ui/compose/performance/bestpractices): key, contentType, tránh indexOf/O(N²), derived state và tối ưu state reads.
- [Android Developers — Compose phases](https://developer.android.com/develop/ui/compose/performance/phases): composition/layout/draw, defer reads, điều phối hiệu năng.
- [Android Developers — Paging 3 overview](https://developer.android.com/topic/libraries/architecture/paging/v3-overview): PagingSource, Pager, PagingData, UI adapter.
- [Android Developers — Load and display paged data](https://developer.android.com/topic/libraries/architecture/paging/v3-paged-data): PagingConfig, load states, cachedIn và API cơ bản.
- [Android Developers — PagingConfig API](https://developer.android.com/reference/kotlin/androidx/paging/PagingConfig): pageSize, initialLoadSize, prefetchDistance, maxSize best effort, placeholders.
- [Android Developers — LazyPagingItems API](https://developer.android.com/reference/kotlin/androidx/paging/compose/LazyPagingItems): itemKey, itemContentType, itemCount, get/peek/retry/refresh.
- [Android Developers — Paging load states](https://developer.android.com/topic/libraries/architecture/paging/load-state): refresh/append/prepend và source vs mediator.
- [Android Developers — Page from network and database](https://developer.android.com/topic/libraries/architecture/paging/v3-network-db): RemoteMediator, Room source of truth, remote keys.
- [Android Developers — Paging release notes](https://developer.android.com/jetpack/androidx/releases/paging): các API hiện hành và `paging-testing`.
- [Android Developers — SnapshotLoader](https://developer.android.com/reference/kotlin/androidx/paging/testing/SnapshotLoader): `asSnapshot`, `scrollTo`, test page events.
- [Android Developers — Room database](https://developer.android.com/training/data-storage/room): entity, DAO, constraints, SQL query.
- [Android Developers — Optimize SQLite](https://developer.android.com/topic/performance/sqlite-performance-best-practices): query/index/SQLite performance.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): local source of truth, mutation queues, sync.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): background mutation sync/constraints.
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state): remember/rememberSaveable và state hoisting.
- [Android Developers — Compose UI testing](https://developer.android.com/develop/ui/compose/testing): semantics, interaction, asynchronous UI tests.
- [Android Developers — Macrobenchmark overview](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): release-like benchmark.
- [Android Developers — Macrobenchmark metrics](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-metrics): FrameTimingMetric, frameDurationCpuMs, frameOverrunMs.
- [Android Developers — System tracing](https://developer.android.com/topic/performance/tracing): Perfetto/Android Studio trace.
- [Android Developers — Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/overview): cải thiện startup/scroll execution mà không thay correctness.
- [Coil 3 — AsyncImage documentation](https://coil-kt.github.io/coil/compose/): image loading, sizing và Compose integration.
- [Android Developers — Large screens](https://developer.android.com/develop/ui/compose/layouts/adaptive): responsive/adaptive list/grid patterns.

## 47. Tổng kết

Giữ một danh sách Android lớn **mượt và đúng dữ liệu** không phải chỉ giảm số rows đang hiển thị. Hãy kiểm soát ba tầng liên tiếp:

1. **Identity:** `key` định danh cùng note qua chèn/xóa/sort và phân biệt A:N01 với B:N01; `contentType` mô tả kiểu hàng để Compose tái sử dụng slot.
2. **Data:** Room query có owner, projection nhỏ, thứ tự xác định và chỉ số phù hợp; `Pager + PagingSource` tải phần cần thiết; RemoteMediator fetch cache chứ không xóa local draft/outbox; WorkManager đồng bộ mutation theo ACK riêng.
3. **Presentation:** `LazyPagingItems` xử lý placeholders/load states, thumbnail đúng kích thước, row height/semantics hợp lệ; ViewModel `flatMapLatest/cachedIn` không trộn account/query.

**Một danh sách chỉ thật sự tối ưu khi vừa cuộn mượt, vừa giữ đúng trạng thái mỗi ghi chú, không mất dữ liệu offline, không tải trang vô tận và có bằng chứng benchmark trên cấu hình thử nghiệm rõ ràng.** Key đúng mà data vẫn `SELECT *` toàn bộ sẽ tốn bộ nhớ; Paging đúng mà Composable vẫn decode ảnh 4K sẽ giật; FPS tốt mà A:N01 xuất hiện trên màn B là không chấp nhận được.

