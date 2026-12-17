# Tổ chức tác vụ con theo structured concurrency trong Kotlin Coroutines

## Mục tiêu học tập

Trong ứng dụng **Android bằng Kotlin và Jetpack Compose**, một thao tác tưởng như đơn giản có thể cần nhiều công việc bất đồng bộ: đọc danh sách từ **Room**, tải dữ liệu từ API, ghi cache, tính toán nội dung hiển thị và cập nhật trạng thái trong **ViewModel**. Nếu mỗi việc tự tạo coroutine độc lập, ứng dụng dễ gặp tình trạng màn hình đã đóng nhưng công việc vẫn chạy, lỗi bị bỏ sót, tác vụ con làm thất thoát tài nguyên hoặc dữ liệu cũ ghi đè dữ liệu mới.

**Structured concurrency** (đồng thời có cấu trúc) là nguyên tắc tổ chức coroutine thành **cây tác vụ cha–con** với vòng đời, cơ chế chờ hoàn thành, hủy và xử lý lỗi được xác định rõ. Mục tiêu không phải chạy càng nhiều coroutine càng tốt; mục tiêu là **biết ai sở hữu mỗi công việc, khi nào công việc kết thúc và chuyện gì xảy ra nếu một phần thất bại**.

Sau bài học, bạn có thể:

- Giải thích quan hệ giữa **CoroutineScope**, **coroutineContext**, **Job** và các coroutine con.
- Dùng **coroutineScope**, **launch**, **async/await** và **withContext** đúng mục đích.
- Phân biệt hành vi **fail-fast** của một nhóm công việc phụ thuộc nhau với **supervisorScope** cho các tác vụ có thể thất bại độc lập.
- Truyền việc hủy (cancellation) đúng qua nhiều tầng suspend function; không vô tình nuốt **CancellationException**.
- Chọn vòng đời thích hợp cho tác vụ từ **ViewModel**, **Compose**, các luồng **Flow** và **WorkManager**.
- Viết kiểm thử minh họa việc chờ, hủy và xử lý lỗi, đồng thời phát hiện các lỗi coroutine phổ biến.

> Trong bài này, các đoạn Kotlin là ví dụ minh họa mô hình thực thi. Các lớp **Repository**, **Dao**, **Api** và **UiState** được giới thiệu ở từng ví dụ; khi đưa vào dự án Android thực tế cần bổ sung package, import và dependency phù hợp. Không có dữ liệu tình huống riêng ngoài bối cảnh ứng dụng Android được nêu.

## 1. Structured concurrency giải quyết vấn đề nào?

Giả sử người dùng mở màn hình **Trang chủ** của một ứng dụng ghi chú. ViewModel cần đọc ghi chú đã lưu ngoại tuyến bằng Room và tải các gợi ý từ máy chủ. Một lối viết dễ gặp:

~~~kotlin
fun loadHomeBad() {
    GlobalScope.launch {
        val notes = notesDao.getRecentNotes()
        // Cập nhật UI hoặc lưu dữ liệu...
    }
    GlobalScope.launch {
        val suggestions = remoteApi.getSuggestions()
        // Cập nhật UI hoặc lưu dữ liệu...
    }
}
~~~

Đây là **mẫu cần tránh**:

- **GlobalScope** không gắn với vòng đời ViewModel hay tác vụ của màn hình.
- Khi người dùng rời màn hình, không có quan hệ sở hữu rõ ràng để tự động hủy hai việc.
- Hàm **loadHomeBad()** trả về ngay trong khi hai công việc vẫn chạy; người gọi không có điểm chờ hoàn thành chung.
- Nếu API lỗi, việc xử lý thất bại và cập nhật giao diện phụ thuộc vào từng coroutine, dễ không nhất quán.
- Nếu một coroutine tiếp tục chạy sau khi yêu cầu mới bắt đầu, kết quả cũ có thể xuất hiện sai thời điểm.

Một thiết kế có cấu trúc là: **ViewModel sở hữu yêu cầu tải màn hình; repository sở hữu các tác vụ con; kết quả được trả về khi các tác vụ cần thiết hoàn tất hoặc yêu cầu bị hủy**.

~~~mermaid
flowchart TD
    VM["viewModelScope<br/>vòng đời ViewModel"] --> REQ["launch: tải trang chủ"]
    REQ --> SCOPE["coroutineScope trong repository"]
    SCOPE --> LOCAL["async: đọc ghi chú từ Room"]
    SCOPE --> REMOTE["async: tải gợi ý qua API"]
    LOCAL --> JOIN["await: tổng hợp dữ liệu"]
    REMOTE --> JOIN
    REQ --> STATE["Cập nhật StateFlow<UiState>"]
~~~

Trong mô hình này, yêu cầu cha không hoàn tất khi các công việc con cần thiết còn chạy. Nếu cha bị hủy, các con cũng nhận tín hiệu hủy. Nếu một con thất bại ngoài dự kiến trong **coroutineScope** thông thường, nhóm công việc còn lại sẽ bị hủy và lỗi được đưa lên nơi sở hữu để xử lý.

## 2. Các thành phần của cây coroutine

### 2.1. CoroutineScope và coroutineContext

**CoroutineScope** là ngữ cảnh khởi chạy coroutine, thường bao gồm một **Job** và một **CoroutineDispatcher**. Scope giúp xác định nhóm tác vụ nào thuộc cùng một chủ sở hữu. Ví dụ:

- **viewModelScope**: do AndroidX cung cấp; bị hủy khi ViewModel được giải phóng.
- **lifecycleScope**: gắn với LifecycleOwner như Activity/Fragment.
- **rememberCoroutineScope()**: trả scope gắn với vị trí Composable đang có mặt trong composition.
- Scope của **CoroutineWorker** khi **doWork()** là một suspend function: công việc bên trong thuộc vòng đời thực thi của Worker.

Trong Kotlin coroutines, một coroutine mới tạo bởi **launch** hoặc **async** thông thường thừa hưởng context và Job cha của scope gọi nó. Sự kế thừa có thể bị thay đổi nếu cố ý truyền một **Job** độc lập; đây chính là lý do không nên tự gắn Job mới tùy tiện vào mỗi lời gọi.

### 2.2. Job đại diện cho vòng đời

Một **Job** có thể được xem như một nút trong cây. Nó có thể đang hoạt động, hoàn thành hoặc bị hủy. Job cha thường chỉ hoàn thành sau khi các Job con được tạo trong phạm vi của nó đã hoàn thành.

~~~mermaid
flowchart TD
    P["Job cha: yêu cầu tải dữ liệu"]
    P --> A["Job con A: đọc Room"]
    P --> B["Job con B: gọi API"]
    B --> C["Job cháu C: xử lý phản hồi"]
~~~

Khi **Job cha bị cancel**, việc hủy lan xuống các Job con; khi **Job con lỗi với exception không phải cancellation** trong cấu trúc thông thường, lỗi có thể làm cha thất bại và hủy các con còn lại. Quy tắc này **có ngoại lệ có chủ đích** ở cấu trúc supervisor sẽ được giải thích ở phần sau.

### 2.3. Các công cụ và điều kiện hoàn thành

| API | Vai trò | Kết quả / mối quan hệ |
|---|---|---|
| **launch { ... }** | Khởi chạy công việc không cần trả một giá trị trực tiếp | Trả về **Job**; có thể **join()** để chờ |
| **async { ... }** | Khởi chạy công việc sinh kết quả | Trả **Deferred<T>**; dùng **await()** để nhận kết quả hoặc lỗi |
| **coroutineScope { ... }** | Tạo phạm vi con có cấu trúc trong suspend function | Chờ tất cả coroutine con trước khi trả về; lỗi con thường làm hủy nhóm |
| **supervisorScope { ... }** | Tạo phạm vi con có giám sát | Lỗi của một con trực tiếp không tự hủy anh em; vẫn phải xử lý lỗi của từng con |
| **withContext(dispatcher) { ... }** | Chuyển context cho một khối có kết quả | Khối được chờ hoàn thành; thường dùng cho công việc blocking/CPU |
| **Job.cancel()** | Yêu cầu hủy Job và các con của nó | Hủy theo cơ chế hợp tác; không phải dừng tức thời mọi lời gọi blocking |
| **Job.join()** | Chờ Job kết thúc | Không trực tiếp trả giá trị tính toán |
| **Deferred.await()** | Chờ và nhận kết quả của async | Có thể ném exception mà async đã gặp |

**CoroutineScope** là đơn vị tổ chức quyền sở hữu; **CoroutineDispatcher** quyết định nơi coroutine được lên lịch chạy. Hai khái niệm này khác nhau. Chạy một việc trên **Dispatchers.IO** không tự cho việc đó vòng đời hợp lệ.

## 3. coroutineScope: tổ chức các tác vụ phụ thuộc nhau

Bài toán: trang chủ chỉ được coi là tải thành công khi có **cả ghi chú cục bộ và thông tin người dùng từ máy chủ**. Hai công việc độc lập về dữ liệu nên có thể chạy đồng thời, nhưng kết quả cuối cùng cần đầy đủ.

~~~kotlin
data class HomeData(
    val notes: List<Note>,
    val profile: UserProfile
)

class HomeRepository(
    private val notesDao: NotesDao,
    private val profileApi: ProfileApi
) {
    suspend fun loadHome(): HomeData = coroutineScope {
        val notesDeferred = async {
            notesDao.getRecentNotes()
        }
        val profileDeferred = async {
            profileApi.fetchProfile()
        }

        HomeData(
            notes = notesDeferred.await(),
            profile = profileDeferred.await()
        )
    }
}
~~~

Các giả định:

- **NotesDao.getRecentNotes()** là hàm **suspend** của Room hoặc hàm bao bọc tương đương.
- **ProfileApi.fetchProfile()** là hàm **suspend**, ví dụ API HTTP được gọi bằng client hỗ trợ coroutine.
- **Note** và **UserProfile** là các kiểu dữ liệu miền nghiệp vụ do dự án định nghĩa.
- Cần import các API tương ứng từ **kotlinx.coroutines**.

**Diễn biến:**

1. Người gọi **loadHome()** đang ở trong một coroutine cha.
2. **coroutineScope** tạo phạm vi con và **async** tạo hai công việc là con của phạm vi này.
3. Hai async có thể tiến hành đồng thời. **Đồng thời** không nhất thiết có nghĩa chạy song song trên hai luồng CPU.
4. **await()** tạm dừng coroutine đang chờ, không giữ cứng một thread như thao tác chờ blocking thông thường.
5. Khi cả hai có kết quả, **HomeData** được tạo và trả về.
6. Nếu một async thất bại bằng exception thông thường, **coroutineScope** hủy các công việc liên quan, đợi chúng kết thúc rồi truyền lỗi lên người gọi.

Dùng **async** phù hợp ở đây vì cần **cả hai giá trị**. Nếu thực hiện hoàn toàn tuần tự:

~~~kotlin
suspend fun loadHomeSequential(): HomeData {
    val notes = notesDao.getRecentNotes()
    val profile = profileApi.fetchProfile()
    return HomeData(notes, profile)
}
~~~

Tổng thời gian có xu hướng gần thời gian của hai bước cộng lại, nếu từng bước phải chờ I/O. Với cấu trúc đồng thời và điều kiện thích hợp, thời gian có thể gần bước chậm hơn; đây là khả năng, **không phải bảo đảm về hiệu năng**.

### coroutineScope khác gì với CoroutineScope mới?

Sai lầm phổ biến là dùng **CoroutineScope(Dispatchers.IO).launch** ngay trong suspend function, rồi trả về trước khi con hoàn thành:

~~~kotlin
suspend fun saveDraftBad(draft: Draft) {
    CoroutineScope(Dispatchers.IO).launch {
        draftsDao.insert(draft)
    }
    // Hàm trả về dù tác vụ insert có thể chưa hoàn tất.
}
~~~

Scope mới này không tự động trở thành con của công việc đã gọi **saveDraftBad()**. Nếu người gọi hủy, việc ghi có thể vẫn tiếp tục. Nếu lỗi xảy ra, người gọi cũng không nhận kết quả thất bại của **insert** theo đúng kỳ vọng.

Nếu DAO đã hỗ trợ suspend, hãy gọi trực tiếp:

~~~kotlin
suspend fun saveDraft(draft: Draft) {
    draftsDao.insert(draft)
}
~~~

Nếu có nhiều tác vụ con cần hoàn thành trong cùng một hàm suspend, dùng **coroutineScope**. Không cần tạo coroutine chỉ để biến một lời gọi suspend thành “bất đồng bộ” lần nữa.

## 4. launch, join, async và await: chọn đúng dạng tác vụ con

**launch** phù hợp với một hành động không cần lấy giá trị trả về, nhưng bạn vẫn có thể muốn đợi công việc hoàn thành.

~~~kotlin
suspend fun warmUpCaches(
    imageCache: ImageCache,
    textCache: TextCache
) = coroutineScope {
    val images = launch {
        imageCache.prepare()
    }
    val texts = launch {
        textCache.prepare()
    }

    images.join()
    texts.join()
}
~~~

Với **coroutineScope**, các Job con sẽ được chờ khi scope kết thúc ngay cả khi không viết hai dòng **join()**; viết join có thể hữu ích khi code cần chờ theo một thứ tự cụ thể hoặc cần làm công việc tiếp theo ngay trong scope.

Ngược lại, **async** mang một giá trị:

~~~kotlin
suspend fun calculateSummary(): Int = coroutineScope {
    val first = async { countLocalNotes() }
    val second = async { countArchivedNotes() }

    first.await() + second.await()
}
~~~

**Deferred.await()** vừa là điểm chờ vừa là điểm lấy kết quả. Nếu tính toán thất bại, exception có thể xuất hiện khi await, đồng thời trong **coroutineScope** thông thường lỗi của con cũng làm scope thất bại. Do đó không được xem việc “không gọi await” là cách bỏ qua lỗi an toàn.

Không nên viết **async { ... }.await()** ngay sau nhau cho hai việc độc lập, bởi làm vậy dễ biến luồng thành tuần tự:

~~~kotlin
suspend fun twoCallsSequentially(): Pair<A, B> = coroutineScope {
    val first = async { loadA() }.await()
    val second = async { loadB() }.await()
    first to second
}
~~~

Muốn có cơ hội thực thi đồng thời, tạo **cả hai Deferred trước**, sau đó mới await như ví dụ **loadHome()**.

## 5. Lan truyền lỗi: nhóm cần thành công cùng nhau

Trong **coroutineScope** thông thường, khi một coroutine con thất bại bằng exception không phải **CancellationException**, nó làm hỏng nhóm công việc. Các con đang chạy được yêu cầu hủy; khối đợi chúng hoàn tất bước hủy/dọn dẹp trước khi kết thúc bằng lỗi.

~~~kotlin
suspend fun loadRequiredParts(): CombinedData = coroutineScope {
    val local = async {
        readRequiredLocalData()
    }
    val remote = async {
        fetchRequiredRemoteData()
    }

    CombinedData(
        local = local.await(),
        remote = remote.await()
    )
}
~~~

Nếu **fetchRequiredRemoteData()** ném **IOException**, người gọi **loadRequiredParts()** phải xử lý trường hợp không thể tạo **CombinedData** đầy đủ. Các tác vụ khác vẫn đang chạy trong cùng scope sẽ được hủy, với điều kiện chúng hợp tác với cancellation.

Hành vi này hợp lý khi **các phần phụ thuộc nhau**. Ví dụ cần xác minh thông tin tài khoản và quyền truy cập trước khi lưu một giao dịch; không nên tiếp tục tạo kết quả thành công nếu bước thiết yếu thất bại.

### Một lỗi có thể tạo ra nhiều exception

Trong thực tế, các coroutine con khác có thể gặp lỗi trong lúc dọn dẹp; Kotlin Coroutines có cơ chế báo exception chính và các exception bổ sung. Đừng dựa vào giả định mọi lỗi đều luôn được tổng hợp theo thứ tự cố định. Cần đặt log và ngữ cảnh nghiệp vụ tại điểm xử lý phù hợp.

**CoroutineExceptionHandler** có thể hỗ trợ báo cáo exception chưa được xử lý ở những coroutine thích hợp, nhưng **không thay thế try/catch**, **không tự chữa lỗi** và **không ngăn lỗi con làm hủy cha** trong một Job thông thường.

## 6. supervisorScope: khi các tác vụ con được phép thất bại độc lập

Giả sử màn hình hiển thị hai thẻ: **Thời tiết** và **Tin tức**. Nếu tải tin tức thất bại, vẫn muốn hiển thị thời tiết. Đây là trường hợp muốn **cách ly lỗi của tác vụ con**, thay vì yêu cầu cả nhóm thành công cùng nhau.

~~~kotlin
suspend fun loadIndependentCards(
    onWeather: suspend (WeatherCard) -> Unit,
    onNews: suspend (NewsCard) -> Unit,
    onError: suspend (CardError) -> Unit,
    weatherApi: WeatherApi,
    newsApi: NewsApi
) = supervisorScope {
    launch {
        try {
            onWeather(weatherApi.fetchWeather())
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: Exception) {
            onError(CardError.Weather(error))
        }
    }

    launch {
        try {
            onNews(newsApi.fetchNews())
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: Exception) {
            onError(CardError.News(error))
        }
    }
}
~~~

Các kiểu **WeatherCard**, **NewsCard** và **CardError** do dự án định nghĩa; các callback và API ở đây là suspend để cho phép chạy bất đồng bộ.

**Điểm khác biệt:** trong **supervisorScope**, lỗi của một child **không tự động hủy child cùng cấp**. Scope vẫn đợi các con kết thúc. Vì **launch** không trả giá trị, mỗi nhánh tự **try/catch** lỗi của mình và phát thông báo; tránh để lỗi không được xử lý gây báo cáo exception ngoài ý muốn.

Dù có supervisor, nếu **cha bên ngoài bị hủy**, cả hai nhánh vẫn bị yêu cầu hủy. Supervisor **không** tách công việc khỏi vòng đời màn hình.

### Bảng quyết định

| Bối cảnh | Cấu trúc thường phù hợp | Khi một tác vụ con lỗi |
|---|---|---|
| Ghép dữ liệu bắt buộc từ hai nguồn | **coroutineScope** + **async/await** | Hủy nhóm và báo lỗi cho người gọi |
| Thực hiện nhiều bước cần cùng thành công | **coroutineScope**, có thể gọi tuần tự | Không trả kết quả thành công khi bước thiết yếu lỗi |
| Hai thẻ độc lập có thể hiện trạng thái riêng | **supervisorScope** + xử lý lỗi từng nhánh | Thẻ kia vẫn có thể hoàn tất |
| Một danh sách lớn, mỗi phần tử thất bại được phép bỏ qua | Cấu trúc supervisor và kết quả từng phần | Cần ghi rõ lỗi nào được bỏ qua và vì sao |
| Công việc nền cần tiếp tục sau khi UI biến mất | **WorkManager/CoroutineWorker** | Theo lifecycle và chính sách retry của WorkManager |

**Không nên thay mọi coroutineScope bằng supervisorScope.** Cấu trúc supervisor chỉ đúng nếu nghiệp vụ chấp nhận kết quả một phần và có cơ chế xử lý từng lỗi.

### Lưu ý khi dùng async trong supervisorScope

**async** giữ exception trong **Deferred** để người gọi nhận khi **await()**. Nếu gọi **await()** mà không bắt lỗi trong phần thân **supervisorScope**, exception sẽ thoát khỏi phần thân scope, dẫn đến các con còn lại bị hủy như khi bản thân scope thất bại.

Có thể xử lý rõ ràng từng kết quả, ví dụ:

~~~kotlin
data class HomeWithOptionalFeed(
    val notes: List<Note>,
    val feed: List<FeedItem>
)

suspend fun loadOptionalFeed(
    notesDao: NotesDao,
    feedApi: FeedApi
): HomeWithOptionalFeed = supervisorScope {
    val local = async { notesDao.getRecentNotes() }
    val remote = async { feedApi.getOptionalFeed() }

    val notes = local.await() // Dữ liệu cục bộ là bắt buộc.
    val feed = try {
        remote.await()        // Dữ liệu từ mạng có thể thiếu.
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (error: Exception) {
        emptyList()
    }

    HomeWithOptionalFeed(notes = notes, feed = feed)
}
~~~

**HomeWithOptionalFeed** là kiểu kết quả riêng có **notes** và **feed**; **FeedItem** là kiểu dữ liệu từ API. Tên kiểu riêng giúp tránh nhầm với **HomeData** ở mục 3. Nếu **notesDao** lỗi, nhóm vẫn thất bại vì nội dung cục bộ là bắt buộc. Nếu API lỗi, **feed** rỗng theo chính sách sản phẩm. Trong ứng dụng thực, có thể trả về kiểu kết quả chứa lý do tải lỗi thay vì âm thầm dùng danh sách rỗng, để giao diện hiển thị trạng thái chính xác.

## 7. Cancellation là tín hiệu điều khiển, không phải lỗi nghiệp vụ

**Cancellation** thường xuất hiện khi:

- Người dùng rời màn hình và ViewModel bị giải phóng.
- Một yêu cầu tìm kiếm mới thay thế yêu cầu cũ.
- Coroutine cha bị cancel do lỗi không thể phục hồi.
- Một khối bị giới hạn thời gian vượt timeout.
- WorkManager dừng một lần thực thi work vì điều kiện hoặc hệ thống thay đổi.

Hủy trong Kotlin Coroutines là **hợp tác**. Các suspend function như **delay()**, **await()** và nhiều API bất đồng bộ hỗ trợ hủy; một vòng lặp tính toán thuần CPU cần chủ động kiểm tra trạng thái. Hủy không bảo đảm dừng tức thời một lời gọi thư viện blocking thiếu hỗ trợ cancellation.

### Luôn truyền CancellationException khi bắt Exception

Một lỗi nguy hiểm:

~~~kotlin
suspend fun fetchNotesBad(api: NotesApi): List<Note> =
    try {
        api.fetchNotes()
    } catch (error: Exception) {
        emptyList() // Có thể nuốt CancellationException.
    }
~~~

**CancellationException** kế thừa từ **Exception**. Nếu bắt mọi Exception và trả mặc định, một coroutine đã bị yêu cầu hủy có thể tiếp tục logic như thể vừa tải thất bại bình thường.

Sửa đúng:

~~~kotlin
suspend fun fetchNotes(api: NotesApi): List<Note> =
    try {
        api.fetchNotes()
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (error: IOException) {
        emptyList() // Chính sách fallback cho lỗi mạng.
    }
~~~

Bắt **IOException** là ví dụ cho loại lỗi sản phẩm chủ động coi là có thể phục hồi. Với lỗi xác thực, lỗi định dạng hoặc lỗi dữ liệu nghiêm trọng, cần chính sách riêng. Cũng phải cẩn thận với **runCatching { ... }** của Kotlin vì nó bắt **Throwable**, có thể giữ lại cả cancellation nếu không kiểm tra.

### Kiểm tra cancellation trong vòng lặp dài

~~~kotlin
suspend fun calculateChecksums(
    records: List<Record>
): List<String> = withContext(Dispatchers.Default) {
    records.map { record ->
        ensureActive()
        checksum(record.bytes)
    }
}
~~~

**ensureActive()** đọc Job trong context và ném CancellationException nếu công việc đã bị hủy. Đây là biện pháp hữu ích khi xử lý CPU lâu trong vòng lặp; không cần rải nó ở mọi dòng code. **Dispatchers.Default** phù hợp với công việc CPU, còn việc I/O blocking thường dùng **Dispatchers.IO**.

### Dọn dẹp bằng finally

~~~kotlin
suspend fun runImport(source: ImportSource) {
    val handle = source.open()
    try {
        importRecords(handle)
    } finally {
        handle.close()
    }
}
~~~

Khi coroutine bị hủy, **finally** vẫn chạy. Tuy nhiên, nếu phần dọn dẹp **cần gọi suspend function**, một coroutine đã bị hủy sẽ không thể chờ bình thường. Chỉ khi thật sự cần thiết, có thể giới hạn phạm vi dọn dẹp bằng **withContext(NonCancellable)**:

~~~kotlin
finally {
    withContext(NonCancellable) {
        repository.releaseRemoteLease()
    }
}
~~~

**NonCancellable** chỉ nên dùng cho bước giải phóng tài nguyên ngắn, được kiểm soát. Không bọc cả tác vụ tải/đồng bộ bằng NonCancellable vì như vậy việc hủy không còn hiệu quả đúng mục đích.

## 8. Giới hạn thời gian: withTimeout và withTimeoutOrNull

Một lời gọi mạng chậm không nên khiến màn hình luôn đợi. Kotlin cung cấp:

- **withTimeout(timeoutMillis) { ... }**: hủy khối khi hết hạn và ném **TimeoutCancellationException**.
- **withTimeoutOrNull(timeoutMillis) { ... }**: trả **null** khi hết thời gian giới hạn của khối; hủy từ cha vẫn phải được truyền lên.

~~~kotlin
suspend fun loadPreview(
    repository: PreviewRepository
): Preview? = withTimeoutOrNull(2_000L) {
    repository.fetchPreview()
}
~~~

Lời gọi này trả một **Preview** hoặc **null** nếu hết thời gian giới hạn. Nếu bản thân **fetchPreview()** cũng có thể trả null, cần một kiểu kết quả riêng để phân biệt **timeout** với **không có dữ liệu**. Nếu coroutine cha bị hủy, không coi đó là một lần timeout thành công.

Timeout là công cụ ở tầng **thực thi**, không thay thế chính sách retry mạng hoặc cấu hình thời hạn của HTTP client. Khi sử dụng WorkManager, cũng phải tuân thủ vòng đời của worker và giới hạn thực thi do hệ thống áp dụng.

## 9. Sở hữu công việc ở Android: ViewModel và UI

### viewModelScope cho công việc thuộc màn hình

Một ViewModel có thể quản lý một yêu cầu tải dữ liệu và cập nhật **StateFlow**:

~~~kotlin
sealed interface HomeUiState {
    data object Loading : HomeUiState
    data class Ready(val data: HomeData) : HomeUiState
    data class Error(val message: String) : HomeUiState
}

class HomeViewModel(
    private val repository: HomeRepository
) : ViewModel() {

    private val _uiState =
        MutableStateFlow<HomeUiState>(HomeUiState.Loading)
    val uiState: StateFlow<HomeUiState> = _uiState.asStateFlow()

    fun refresh() {
        viewModelScope.launch {
            _uiState.value = HomeUiState.Loading
            try {
                val data = repository.loadHome()
                _uiState.value = HomeUiState.Ready(data)
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: IOException) {
                _uiState.value =
                    HomeUiState.Error("Không thể tải dữ liệu")
            }
        }
    }
}
~~~

Cần import các lớp từ **androidx.lifecycle**, **kotlinx.coroutines**, **kotlinx.coroutines.flow** và các kiểu miền. Ví dụ chuỗi lỗi được viết trực tiếp để tập trung vào coroutine; trong ứng dụng Android có hỗ trợ đa ngôn ngữ, nên đưa văn bản hiển thị sang **string resources** hoặc biểu diễn lỗi bằng mã trạng thái để UI dịch.

Điểm quan trọng:

1. **refresh()** khởi chạy một coroutine thuộc **viewModelScope**.
2. **repository.loadHome()** dùng **coroutineScope** để sở hữu những coroutine con.
3. Khi ViewModel bị giải phóng, **viewModelScope** bị cancel; tín hiệu được truyền đến repository và các child.
4. Khi tải xong, **_uiState** được cập nhật và Compose có thể hiển thị lại.
5. Nếu người dùng gọi **refresh()** liên tục, ví dụ trên có thể có **nhiều yêu cầu cùng lúc**; structured concurrency không tự động quyết định rằng yêu cầu mới phải thay thế yêu cầu cũ.

### Ngăn yêu cầu cũ ghi đè yêu cầu mới

Nếu mỗi lần refresh phải thay thế lần trước, ViewModel cần giữ Job của yêu cầu hiện tại:

~~~kotlin
private var refreshJob: Job? = null

fun refreshLatest() {
    refreshJob?.cancel()
    refreshJob = viewModelScope.launch {
        _uiState.value = HomeUiState.Loading
        try {
            val result = repository.loadHome()
            _uiState.value = HomeUiState.Ready(result)
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: IOException) {
            _uiState.value = HomeUiState.Error(
                "Không thể tải dữ liệu"
            )
        }
    }
}
~~~

Đoạn này thuộc **bên trong HomeViewModel** ở ví dụ trên, không phải hàm độc lập ngoài class. Yêu cầu mới hủy Job cũ; các child thuộc repository cũng được yêu cầu hủy. Việc hủy vẫn cần **hợp tác**. Nếu nguồn dữ liệu không hỗ trợ hủy, có thể cần thêm cơ chế kiểm tra mã phiên yêu cầu trước khi xuất kết quả.

Với dữ liệu tìm kiếm thay đổi liên tục, giải pháp dựa trên **Flow**, như **mapLatest/flatMapLatest**, có thể biểu diễn ý định “chỉ giữ kết quả yêu cầu mới nhất” rõ ràng hơn so với quản lý Job thủ công.

### Thu thập Flow theo vòng đời

Room có thể trả về **Flow<List<Note>>**. Flow **không** tự động chạy bất kỳ collector nào khi màn hình không còn cần dữ liệu. Để thu thập theo Lifecycle:

~~~kotlin
lifecycleOwner.lifecycleScope.launch {
    lifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.notes.collect { notes ->
            renderNotes(notes)
        }
    }
}
~~~

Khi Lifecycle dưới **STARTED**, block **repeatOnLifecycle** bị hủy; khi trở lại STARTED, nó được khởi chạy lại. **renderNotes** là hàm minh họa cho UI truyền thống. Trong Jetpack Compose, thường ưu tiên **collectAsStateWithLifecycle()** từ thư viện lifecycle-runtime-compose:

~~~kotlin
@Composable
fun HomeScreen(viewModel: HomeViewModel) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()

    when (val state = uiState) {
        HomeUiState.Loading -> CircularProgressIndicator()
        is HomeUiState.Ready -> HomeContent(state.data)
        is HomeUiState.Error -> Text(state.message)
    }
}
~~~

**collectAsStateWithLifecycle()** dùng cơ chế thu thập theo vòng đời phù hợp với Compose Android. Các phần **HomeContent** và dependency Compose Material là ví dụ minh họa cần được định nghĩa trong dự án.

## 10. Coroutine gắn với Composition: LaunchedEffect và rememberCoroutineScope

Không phải coroutine nào cũng nên do ViewModel khởi chạy. Một hiệu ứng **thuần UI**, chỉ có ý nghĩa khi một Composable còn trong composition, có thể dùng **LaunchedEffect**:

~~~kotlin
@Composable
fun TimedHint(message: String) {
    var visible by remember(message) { mutableStateOf(true) }

    LaunchedEffect(message) {
        visible = true
        delay(3_000L)
        visible = false
    }

    if (visible) Text(message)
}
~~~

**LaunchedEffect(message)** hủy coroutine cũ và chạy lại nếu **key message thay đổi**; coroutine cũng bị hủy khi Composable rời composition. Điều này rất phù hợp với hành vi **hiện gợi ý tạm thời**, **animation** hoặc hiệu ứng UI cần cleanup tự động.

Nếu cần tạo coroutine khi người dùng nhấn nút để chạy một hành động UI có suspend API:

~~~kotlin
@Composable
fun CopyButton(
    copyToClipboard: suspend () -> Unit
) {
    val scope = rememberCoroutineScope()

    Button(onClick = {
        scope.launch {
            copyToClipboard()
        }
    }) {
        Text("Sao chép")
    }
}
~~~

Trong trường hợp trên, coroutine thuộc scope của vị trí Composable. Nếu thao tác **phải tiếp tục sau khi rời màn hình**, hãy giao nó cho ViewModel hoặc một cơ chế nền có lifecycle phù hợp thay vì phụ thuộc vào **rememberCoroutineScope()**.

**Cảnh báo:** đừng khởi chạy coroutine trực tiếp trong thân một Composable mà không qua một API side effect phù hợp. Compose có thể gọi lại composable nhiều lần khi recomposition, dẫn tới tạo tác vụ trùng lặp.

## 11. WorkManager: structured concurrency ở tác vụ nền bền vững

**viewModelScope** chỉ phù hợp cho công việc thuộc vòng đời ViewModel. Một yêu cầu **đồng bộ dữ liệu Room lên máy chủ** có thể cần chạy lại khi thiết bị có mạng, kể cả người dùng không còn mở màn hình. Trường hợp này phù hợp với **WorkManager**, nơi hệ thống quản lý việc lên lịch, điều kiện mạng, retry và trạng thái work.

Với WorkManager hỗ trợ coroutines, dùng **CoroutineWorker**:

~~~kotlin
class SyncWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val repository =
            (applicationContext as GalleryApplication).syncRepository

        return try {
            repository.syncPendingNotes()
            Result.success()
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (network: IOException) {
            Result.retry()
        } catch (error: Exception) {
            Result.failure()
        }
    }
}
~~~

Đây là ví dụ khung: **GalleryApplication** và **syncRepository** phải được tạo trong dự án, hoặc dùng **WorkerFactory/Hilt** để inject dependency theo cấu hình ứng dụng. Các kiểu **Context**, **WorkerParameters**, **CoroutineWorker**, **Result** thuộc API Android/WorkManager tương ứng. Không tạo một **GlobalScope.launch** từ **doWork()** rồi trả **Result.success()** ngay, vì như vậy WorkManager tưởng công việc đã xong trong khi đồng bộ vẫn chạy ngoài phạm vi Worker.

Nếu **syncPendingNotes()** tự tạo các tác vụ con bằng **coroutineScope**, coroutine của **doWork()** sẽ đợi chúng. Khi Worker bị dừng, coroutine của **doWork()** bị hủy; các child có cấu trúc cũng nhận cancellation. Chính sách của WorkManager có thể chạy lại work ở lần khác; đồng bộ cần an toàn với retry và yêu cầu trùng lặp (ví dụ dùng ID bản ghi ổn định, trạng thái đồng bộ và idempotency key nếu API cần).

**Phân biệt ba loại vòng đời:**

| Nhu cầu | Công cụ thường chọn | Công việc dừng khi nào? |
|---|---|---|
| Tải dữ liệu cho màn hình, cập nhật UiState | **viewModelScope** | Khi ViewModel bị clear hoặc Job được cancel |
| Animation hoặc hiệu ứng chỉ tồn tại cùng Composable | **LaunchedEffect**, **rememberCoroutineScope** | Khi rời composition hoặc key thay đổi (với LaunchedEffect) |
| Đồng bộ/sao lưu cần hệ thống lên lịch và thử lại | **WorkManager + CoroutineWorker** | Theo kết quả và điều kiện quản lý của WorkManager; mỗi lần chạy có coroutine scope riêng |

Không sử dụng **WorkManager** cho mọi lời gọi ngắn cần kết quả tức thời trên UI; cũng không dùng **viewModelScope** thay cho một tác vụ cần bảo đảm được hệ thống lên lịch sau khi ứng dụng rời foreground.

## 12. Dispatcher và tránh block main thread

Structured concurrency quản lý **vòng đời và quan hệ cha–con**; Dispatcher quản lý **nơi thực thi**. Chọn dispatcher theo tính chất công việc:

- **Dispatchers.Main**: cập nhật trạng thái UI, thực thi nhiều đoạn logic ViewModel/Compose; phải tránh thao tác blocking kéo dài.
- **Dispatchers.IO**: các thao tác I/O **blocking** như đọc file kiểu Java đồng bộ hoặc gọi SDK không có suspend API.
- **Dispatchers.Default**: tính toán tốn CPU như xử lý tập ảnh nhỏ, phân tích tập dữ liệu hoặc mã hóa tính toán.
- **Dispatcher được API tự xử lý**: nhiều hàm suspend của Room, Retrofit/coroutine adapter đã lo phần blocking hoặc đổi dispatcher bên trong; không bắt buộc bọc **withContext(IO)** quanh mọi lời gọi suspend.

Ví dụ đọc file blocking nhưng vẫn giữ quyền sở hữu từ coroutine cha:

~~~kotlin
suspend fun readTextFile(file: File): String =
    withContext(Dispatchers.IO) {
        file.readText()
    }
~~~

Ví dụ tính toán nặng:

~~~kotlin
suspend fun calculateThumbnailHashes(
    photos: List<Photo>
): List<String> = withContext(Dispatchers.Default) {
    photos.map { photo ->
        ensureActive()
        computeHash(photo)
    }
}
~~~

**withContext** là suspend function: người gọi chờ khối hoàn thành, và cancellation của cha thường được truyền xuống. Không cần tạo một **CoroutineScope(Dispatchers.IO)** mới để chuyển việc sang luồng I/O.

Để phát hiện lỗi UI bị đơ, hãy chú ý các thao tác như **Thread.sleep()**, truy cập file blocking, xử lý ảnh lớn hoặc truy vấn đồng bộ thực hiện trực tiếp trên Main. Dùng **delay()** thay cho **Thread.sleep()** khi muốn tạm dừng coroutine.

## 13. Kiểm thử hành vi chờ, lỗi và hủy

Không chỉ nhìn thấy ứng dụng chạy đúng một lần; nên kiểm thử các tính chất quan trọng của cây coroutine. Với **kotlinx-coroutines-test**, có thể dùng **runTest** và lịch thời gian ảo cho code dựa trên delay. Các test dưới đây là ví dụ Kotlin/JUnit 4 tự chứa về mặt logic, cần dependency **kotlinx-coroutines-test** và import tương ứng.

### Kiểm tra coroutineScope chờ các con

~~~kotlin
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class StructuredConcurrencyTest {

    @Test
    fun waitsForBothChildrenBeforeReturning() = runTest {
        val value = coroutineScope {
            val first = async {
                delay(100L)
                "Room"
            }
            val second = async {
                delay(200L)
                "API"
            }
            first.await() + " + " + second.await()
        }

        assertEquals("Room + API", value)
    }
}
~~~

Bài test không giả định hai công việc đã chạy song song trên hai thread; nó kiểm tra **cả hai kết quả đều có mặt trước khi hàm trả về**. Trong **runTest**, delay hỗ trợ thời gian ảo tùy theo dispatcher được cấu hình trong test.

### Kiểm tra lỗi con làm hủy anh em

~~~kotlin
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test

class ChildCancellationTest {
    @Test
    fun childFailureCancelsItsSibling() = runTest {
    val started = CompletableDeferred<Unit>()
    var siblingFinishedCleanup = false

    try {
        coroutineScope {
            launch {
                try {
                    started.complete(Unit)
                    awaitCancellation()
                } finally {
                    siblingFinishedCleanup = true
                }
            }

            started.await()

            launch {
                throw IllegalStateException("Mô phỏng lỗi")
            }
        }
        fail("Đã mong đợi IllegalStateException")
    } catch (expected: IllegalStateException) {
        // Lỗi từ child được chuyển tới phạm vi cha.
    }

        assertTrue(siblingFinishedCleanup)
    }
}
~~~

Test này đặt một child chờ vô thời hạn bằng **awaitCancellation()**, sau đó làm child khác thất bại. Nếu cấu trúc được duy trì, child đang chờ sẽ nhận cancellation và thực thi **finally**. **started.await()** bảo đảm child chờ đã bắt đầu trước khi mô phỏng lỗi.

### Kiểm tra supervisor giữ nhánh độc lập

~~~kotlin
import kotlinx.coroutines.async
import kotlinx.coroutines.delay
import kotlinx.coroutines.supervisorScope
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test

class SupervisorIsolationTest {
    @Test
    fun failingAsyncDoesNotCancelSibling() = runTest {
        var siblingCompleted = false

        supervisorScope {
            val failing = async<String> {
                throw IllegalArgumentException("Nguồn thứ nhất lỗi")
            }
            val sibling = async {
                delay(100L)
                siblingCompleted = true
                "Nguồn thứ hai thành công"
            }

            try {
                failing.await()
                fail("Đã mong đợi IllegalArgumentException")
            } catch (expected: IllegalArgumentException) {
                // Ghi nhận lỗi của Deferred, không để lỗi thoát khỏi scope.
            }
            assertEquals("Nguồn thứ hai thành công", sibling.await())
        }

        assertTrue(siblingCompleted)
    }
}
~~~

Ở đây **async** thứ nhất thất bại mà không tự hủy **async** thứ hai vì hai child trực tiếp cùng thuộc **supervisorScope**. Lỗi của Deferred được xử lý tại **await()**; nhánh thứ hai vẫn hoàn tất. Nếu thay **supervisorScope** bằng **coroutineScope**, lỗi của child thứ nhất sẽ làm hỏng cả nhóm. Không để exception không được xử lý trong test chỉ nhằm quan sát log rồi tuyên bố PASS.

**Các tình huống test quan trọng khác:**

- Hủy Job cha khi hai child đang delay; cả hai phải dừng hoặc thực hiện cleanup.
- Một yêu cầu refresh mới hủy Job cũ; dữ liệu của yêu cầu cũ không được ghi đè dữ liệu mới.
- Một lời gọi API ném IOException; UI chuyển sang trạng thái lỗi hoặc fallback đã quy định.
- Một lời gọi bị cancel; **CancellationException** phải được truyền lên thay vì bị đổi thành danh sách rỗng.
- Timeout chấm dứt khối đúng hạn; không để lại coroutine chạy ngoài scope.
- Worker bị yêu cầu dừng; công việc không tiếp tục trong GlobalScope sau khi doWork() đã kết thúc.

## 14. Những hiểu lầm và lỗi phổ biến

| Nhận định hoặc cách viết | Vấn đề | Hướng xử lý |
|---|---|---|
| “Thêm **Dispatchers.IO** là đã có structured concurrency.” | Dispatcher chỉ chọn môi trường chạy, không xác định chủ sở hữu Job. | Giữ cây scope hợp lệ, dùng withContext khi cần. |
| “**GlobalScope.launch** tiện nên dùng cho đồng bộ.” | Công việc sống ngoài vòng đời ViewModel/Worker, khó hủy và xử lý lỗi. | Dùng viewModelScope hoặc WorkManager tùy nhu cầu. |
| “**launch** xong là hoàn thành việc.” | launch trả Job ngay; tác vụ có thể đang chạy. | Trong suspend function dùng coroutineScope; với kết quả dùng async/await. |
| “Gọi **async().await()** tuần tự vẫn chạy đồng thời.” | Chờ ngay kết quả đầu tiên trước khi khởi tạo thứ hai. | Khởi tạo các Deferred trước, sau đó mới await. |
| “**supervisorScope** tự xử lý mọi exception.” | Supervisor chỉ thay đổi lan truyền lỗi giữa siblings; lỗi vẫn phải được xử lý. | try/catch riêng từng nhánh hoặc lấy kết quả từ Deferred. |
| “Bắt mọi **Exception** rồi trả mặc định luôn an toàn.” | Có thể nuốt **CancellationException** và khiến logic sau đó tiếp tục sai. | Rethrow CancellationException trước khi xử lý lỗi thông thường. |
| “Cancel Job sẽ dừng ngay mọi code blocking.” | Hủy hợp tác; API blocking có thể không đáp ứng tức thời. | Dùng API cancellable, chọn dispatcher và timeout phù hợp. |
| “**runBlocking** giúp UI chờ an toàn.” | runBlocking chặn thread hiện tại, có thể làm đứng Main. | Dùng suspend, launch từ scope có vòng đời. |
| “ViewModel bị clear nhưng **GlobalScope** tự dừng.” | GlobalScope không thuộc viewModelScope. | Tạo tác vụ dưới viewModelScope và giữ quan hệ cha–con. |
| “WorkManager bảo đảm request mạng chỉ thực thi đúng một lần.” | Worker có thể retry, bị stop và chạy lại. | Thiết kế đồng bộ có khả năng retry và tránh tạo dữ liệu trùng. |

## 15. Bài thực hành: tải dữ liệu trang chủ có fallback mạng

**Bối cảnh:** Ứng dụng ghi chú ngoại tuyến có **Room**, **ViewModel** và màn hình Compose. Khi mở trang chủ, ứng dụng cần:

- Đọc **danh sách ghi chú gần đây** từ Room: dữ liệu **bắt buộc**.
- Gọi API lấy **gợi ý bài viết**: dữ liệu **tùy chọn**, có thể vắng mặt khi mất mạng.
- Hiển thị ghi chú dù API gợi ý gặp lỗi mạng.
- Nếu người dùng rời màn hình và ViewModel bị clear, mọi tác vụ đang tải phải nhận cancellation.
- Nếu Room thất bại, không được trả về kết quả “trang chủ đã tải đầy đủ” như thể mọi thứ bình thường.

**Đề bài:**

1. Viết hàm suspend **loadHomeOfflineFirst()** sử dụng **supervisorScope** và hai **async** được tạo trước khi await.
2. Với kết quả từ Room, dùng **await()** và coi lỗi là lỗi của toàn bộ thao tác.
3. Với API, bắt **IOException** và trả danh sách gợi ý rỗng theo chính sách fallback; **CancellationException** phải được ném lại.
4. Gọi hàm từ **viewModelScope.launch**, cập nhật **UiState** Loading/Ready/Error.
5. Kiểm thử ba trường hợp: cả hai nguồn thành công, API lỗi nhưng Room thành công, và người dùng hủy Job cha khi đang tải.

### Gợi ý tự đối chiếu

~~~kotlin
data class HomeOfflineFirst(
    val notes: List<Note>,
    val suggestions: List<Suggestion>
)

suspend fun loadHomeOfflineFirst(
    dao: NotesDao,
    api: SuggestionApi
): HomeOfflineFirst = supervisorScope {
    val notesDeferred = async {
        dao.getRecentNotes()
    }
    val suggestionsDeferred = async {
        api.getSuggestions()
    }

    val notes = notesDeferred.await()

    val suggestions = try {
        suggestionsDeferred.await()
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (error: IOException) {
        emptyList()
    }

    HomeOfflineFirst(
        notes = notes,
        suggestions = suggestions
    )
}
~~~

Đoạn code giả định các API DAO/HTTP là suspend và có các import cần thiết. Trong một dự án thực tế, hãy phân biệt danh sách gợi ý **thật sự rỗng** với **lỗi mạng** bằng một kiểu kết quả rõ ràng nếu giao diện cần thông báo mất kết nối. Với dữ liệu ngoại tuyến, Room có thể lưu dữ liệu cache; **supervisorScope** quyết định hành vi giữa các tác vụ con, không thay thế chính sách cache.

**Kết quả mong đợi khi kiểm thử:**

| Tình huống | Kết quả |
|---|---|
| Room trả 3 ghi chú; API trả 2 gợi ý | Ready gồm 3 ghi chú và 2 gợi ý |
| Room trả 3 ghi chú; API ném IOException | Ready gồm 3 ghi chú và 0 gợi ý (fallback đã định nghĩa) |
| Room ném exception | Không trả Ready; lỗi được chuyển đến tầng ViewModel |
| ViewModel bị clear trước khi hoàn tất | Job cha và các child nhận cancellation; không phát Ready mới từ công việc đã hủy |

Không cộng dồn các ca thử độc lập; mỗi hàng là **một lần thực thi với dữ liệu đầu vào riêng**.

## 16. Checklist áp dụng vào ứng dụng thật

- [ ] Mỗi yêu cầu có **scope sở hữu rõ ràng**: ViewModel, Composition, Lifecycle hoặc WorkManager.
- [ ] Mọi tác vụ con cần thiết được tạo trong **coroutineScope/supervisorScope** hoặc cùng một Job tree đúng thiết kế.
- [ ] Có tiêu chí phân biệt **thành công toàn phần** với **cho phép kết quả một phần**.
- [ ] **launch** dùng cho hành động, **async** dùng cho kết quả, **await/join** dùng khi cần đợi ở điểm xác định.
- [ ] Không tạo **CoroutineScope(Dispatchers.IO)** tùy tiện trong từng suspend function.
- [ ] Không dùng **GlobalScope** cho nghiệp vụ thuộc màn hình hoặc tác vụ nền cần quản lý.
- [ ] **CancellationException** được truyền lên, kể cả trong các nhánh fallback.
- [ ] Các vòng lặp tính toán dài có điểm kiểm tra cancellation hợp lý.
- [ ] Các thao tác blocking không chạy trên Main; không dùng **runBlocking** để đợi trong callback UI.
- [ ] ViewModel xử lý refresh liên tiếp hoặc tìm kiếm liên tục bằng Job/Flow phù hợp.
- [ ] Worker hoàn thành tác vụ con trước khi trả Result, có chính sách retry và tránh dữ liệu trùng.
- [ ] Có test cho lỗi child, cancellation của cha, timeout và supervisor nếu hành vi đó là cốt lõi của sản phẩm.

## 17. Tóm tắt

**Structured concurrency** thiết lập ranh giới sống còn của tác vụ bất đồng bộ: **ai tạo, ai chờ, ai hủy và ai xử lý lỗi**. Với nhóm công việc cùng phải thành công, dùng **coroutineScope** và các child **async/launch** phù hợp. Khi các công việc độc lập được phép thất bại riêng, cân nhắc **supervisorScope**, nhưng phải chủ động nhận và xử lý lỗi của từng child.

Trong Android, **viewModelScope** phù hợp với dữ liệu của màn hình, **LaunchedEffect/rememberCoroutineScope** cho hiệu ứng thuộc Composition, **repeatOnLifecycle/collectAsStateWithLifecycle** cho việc thu thập theo vòng đời, còn **CoroutineWorker** trong WorkManager dành cho công việc nền được lên lịch và có thể retry. Các quy tắc này giúp ứng dụng Kotlin/Compose kết hợp Room, Flow và đồng bộ ngoại tuyến mà vẫn giữ việc hủy, lỗi và kết quả trong một cấu trúc có thể hiểu và kiểm thử.

### Tài liệu tham khảo

- [Kotlin Coroutines — Coroutine context and dispatchers](https://kotlinlang.org/docs/coroutine-context-and-dispatchers.html)
- [Kotlin Coroutines — Composing suspending functions](https://kotlinlang.org/docs/composing-suspending-functions.html)
- [Kotlin Coroutines — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html)
- [Kotlin Coroutines — Exception handling and supervision](https://kotlinlang.org/docs/exception-handling.html)
- [Android Developers — Best practices for coroutines in Android](https://developer.android.com/kotlin/coroutines/coroutines-best-practices)
- [Android Developers — Kotlin coroutines with lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/coroutines)
- [Android Developers — Side-effects in Compose](https://developer.android.com/develop/ui/compose/side-effects)
- [Android Developers — Threading in CoroutineWorker](https://developer.android.com/develop/background-work/background-tasks/persistent/threading/coroutineworker)
- [Android Developers — Test Kotlin coroutines](https://developer.android.com/kotlin/coroutines/test)

