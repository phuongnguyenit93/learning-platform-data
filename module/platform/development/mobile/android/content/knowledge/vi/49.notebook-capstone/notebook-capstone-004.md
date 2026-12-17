# Đảo thứ tự phản hồi khi tìm “kế” rồi “họp” và xác nhận chỉ còn N02 và N03

## 1. Bối cảnh capstone: một kết quả cũ đến trễ làm sai màn tìm kiếm

Bạn đang hoàn thiện ứng dụng **Sổ tay học tập** trên Android bằng **Kotlin và Jetpack Compose**. Người học lưu ghi chú trong **Room**, theo dõi giao diện qua **ViewModel/StateFlow**, có thể tiếp tục thao tác khi offline và đồng bộ thông qua **WorkManager** khi có mạng. Màn danh sách ghi chú có ô tìm kiếm theo tiêu đề/nội dung. Ứng dụng có thể tìm từ bộ nhớ cục bộ hoặc gọi một dịch vụ tìm kiếm bất đồng bộ; dù ở đường nào, kết quả nhìn thấy phải tương ứng với **truy vấn mới nhất của người học**.

Kịch bản kiểm thử hôm nay rất cụ thể:

1. Người học nhập **“kế”**. Ứng dụng phát một yêu cầu tìm kiếm `R1`, kết quả đúng của nó là `[N01, N04]`.
2. Ngay sau khi `R1` đã được gửi nhưng chưa trả lời, người học thay truy vấn bằng **“họp”**. Ứng dụng phát `R2`, kết quả đúng là **`[N02, N03]`**.
3. Mô phỏng dịch vụ trả **`R2` trước**, sau đó mới trả `R1`, dù `R1` được gửi trước.
4. **Kết quả cuối cùng phải chỉ còn N02 và N03**, ô tìm kiếm vẫn ghi “họp”. Không được hiển thị lại N01/N04 hoặc trộn cả hai tập kết quả.

Đây là **lỗi đua bất đồng bộ (race condition)**: *thứ tự hoàn thành khác thứ tự yêu cầu*. Một API hoặc coroutine hoàn thành đúng về mặt riêng lẻ vẫn có thể tạo ra **UI sai** nếu mọi callback đều được phép ghi đè state dùng chung.

Bài thuộc chương **Hoàn thiện sổ tay**, trong mô-đun **ANDROID_APPLICATION_DEVELOPMENT**. Nó liên kết các thành phần đã học: Compose nhận sự kiện nhập, ViewModel giữ state, Repository/Room cung cấp dữ liệu, WorkManager quản lý đồng bộ dữ liệu nền, còn kiểm thử xác nhận toàn bộ chuỗi phản hồi không làm UI quay về trạng thái cũ. Phần trọng tâm của bài này là **quyền cập nhật kết quả tìm kiếm theo truy vấn mới nhất**, không phải tối ưu đồng bộ server hay làm lại kiến trúc toàn ứng dụng.

### 1.1. Kết quả học tập

Hoàn thành bài, người học có thể:

1. Dựng một fixture ghi chú đủ để truy vấn “kế” trả N01/N04, truy vấn “họp” trả **N02/N03**.
2. Mô tả chính xác timeline `R1 → R2 → response(R2) → response(R1)`.
3. Phân biệt **debounce**, **hủy công việc cũ**, **latest-query-wins guard** và **lọc kết quả theo từ khóa**.
4. Giải thích vì sao chỉ gọi `cancel()` không phải bằng chứng callback cũ chắc chắn không tới.
5. Viết ViewModel chỉ commit kết quả nếu callback còn thuộc **request generation hiện hành** và query thực sự phù hợp.
6. Giữ Compose UI có state mạch lạc: input hiện tại, loading, error, kết quả và truy vấn sở hữu kết quả.
7. Kiểm thử đảo phản hồi bằng fake callback **vẫn gọi sau khi nhận yêu cầu cancel**.
8. Test các biến thể gõ nhanh trong thời gian debounce, xóa query, lỗi cũ đến muộn, trùng ID, đổi account hoặc thay nguồn dữ liệu.
9. Phân biệt phép thử này với Room Flow search, nơi `flatMapLatest` thường giúp hủy collection trước đó khi được dùng đúng.
10. Trình bày các bằng chứng **trước, ngay sau phản hồi mới, sau phản hồi cũ** cùng một bộ assertions rõ ràng.
11. Giữ nguyên tắc source of truth và bảo vệ dữ liệu offline: kết quả tìm kiếm đến trễ **không được ghi đè note Room**.
12. Xây dựng regression test không dựa vào `Thread.sleep` hoặc độ trễ mạng thật.
13. Nhận diện lỗi “test xanh giả” nếu chưa thực sự phát cả hai request.
14. Hoàn thành bài thực hành có đáp án và đề xuất checklist nghiệm thu trước phát hành.

### 1.2. Tiêu chí hoàn tất bài

Không phải “tìm được từ họp một lần” hay “UI trông ổn trong demo”, mà phải quan sát **ba thời điểm**:

~~~text
T0: Sau khi "kế" đã được gửi và "họp" trở thành query hiện tại:
    query="họp"
    loading=true
    results=[]
    latestGeneration=R2

T1: Response của "họp" (R2) đến trước:
    query="họp"
    loading=false
    results=[N02,N03]
    resultsForQuery="họp"

T2: Response của "kế" (R1) đến muộn:
    query="họp"
    loading=false
    results=[N02,N03]       <-- KHÔNG ĐỔI
    resultsForQuery="họp"    <-- KHÔNG ĐỔI
~~~

Có thể chọn UI policy khác cho trạng thái chờ (ví dụ vẫn cho thấy kết quả cũ nhưng **gắn nhãn rõ truy vấn cũ**); trong bài này áp dụng policy nghiêm ngặt: **khi query đổi, xóa kết quả cũ ngay**, chỉ hiển thị kết quả đã được xác nhận thuộc query mới.

## 2. Bộ dữ liệu cố định: vì sao đáp án là N02 và N03?

### 2.1. Năm ghi chú giả, không dùng dữ liệu người học thật

| ID | Tiêu đề | Nội dung tóm tắt | Khớp “kế”? | Khớp “họp”? |
| --- | --- | --- | --- | --- |
| **N01** | Kế hoạch ôn Kotlin | Viết bài tập Compose | Có | Không |
| **N02** | Biên bản họp nhóm | Quyết định giao diện sổ tay | Không | **Có** |
| **N03** | Lịch họp sprint | Thứ sáu, phòng B2 | Không | **Có** |
| **N04** | Kế hoạch phát hành | Kiểm tra AAB và Play | Có | Không |
| **N05** | Nhật ký đọc sách | Ghi chú StateFlow | Không | Không |

Tất cả note thuộc cùng tài khoản giả `account-A`, không bị xóa hoặc đổi nội dung trong thí nghiệm. Không có hai note cùng ID. Dữ liệu được chuẩn bị **trước** khi bắt đầu race.

### 2.2. Tập kết quả có thể tiên đoán

Với phép tìm **chuỗi con** trong tiêu đề/nội dung sau khi trim và chuẩn hóa chữ hoa/thường:

~~~text
search("kế")  -> [N01,N04]
search("họp") -> [N02,N03]
search("xyz") -> []
search("")    -> []        (quy ước của bài này)
~~~

**Quy ước cần công bố:** ứng dụng trong bài **không** bỏ dấu tiếng Việt. “hop” không tự khớp “họp”; “ke” không tự khớp “kế”. Khi product muốn tìm không dấu, phải thêm quy tắc accent folding/index phù hợp và kiểm thử riêng. Tránh giả định `LIKE COLLATE NOCASE` của SQLite xử lý đầy đủ Unicode tiếng Việt.

### 2.3. Tại sao N02 và N03 là oracle, không phải ví dụ ngẫu nhiên?

Một test cần biết **đúng ID** chứ không chỉ biết “trả về hai kết quả”. Ví dụ hai kết quả `[N01,N04]` cũng có độ dài 2, nhưng **hoàn toàn sai** cho query “họp”.

Vì thế assertion chính là:

~~~text
Current input == "họp"
Result IDs (in order) == ["N02", "N03"]
No "N01", no "N04", no "N05"
Results belong to canonical query "họp"
No late callback changes any of these facts
~~~

Nếu ứng dụng không bảo đảm thứ tự kết quả, có thể so **set** IDs và kiểm tra **không trùng**; tuy nhiên trong bài này định nghĩa thứ tự N02 rồi N03 để có một oracle dễ đọc và ổn định.

### 2.4. Kotlin fixture dùng chung cho ví dụ và test

~~~kotlin
data class NoteSummary(
    val id: String,
    val title: String,
    val snippet: String
)

object NotebookFixture {
    val notes = listOf(
        NoteSummary("N01", "Kế hoạch ôn Kotlin", "Viết bài tập Compose"),
        NoteSummary("N02", "Biên bản họp nhóm", "Quyết định giao diện sổ tay"),
        NoteSummary("N03", "Lịch họp sprint", "Thứ sáu, phòng B2"),
        NoteSummary("N04", "Kế hoạch phát hành", "Kiểm tra AAB và Play"),
        NoteSummary("N05", "Nhật ký đọc sách", "Ghi chú StateFlow")
    )

    val byKe = notes.filter { it.id in setOf("N01", "N04") }
    val byHop = notes.filter { it.id in setOf("N02", "N03") }
}
~~~

Fixture định nghĩa **đầy đủ data**; giá trị `byKe` và `byHop` là hai response được fake trả về. Trong test tính năng tìm chuỗi thật, nên dùng hàm search/index được kiểm thử độc lập thay vì hard-code mapping query→ID trong code production.

## 3. Timeline đảo kết quả: điều gì thực sự bị đảo?

### 3.1. Request order và response order

~~~mermaid
sequenceDiagram
    actor U as Người học
    participant UI as Compose
    participant VM as ViewModel
    participant R as Search service (fake)
    U->>UI: Nhập "kế"
    UI->>VM: onQueryChanged("kế")
    Note over VM: Debounce hết, gửi R1(g1)
    VM->>R: search("kế", callback R1)
    U->>UI: Thay bằng "họp"
    UI->>VM: onQueryChanged("họp")
    Note over VM: g2 > g1, hủy R1 best-effort
    Note over VM: Debounce hết, gửi R2(g2)
    VM->>R: search("họp", callback R2)
    R-->>VM: R2 -> [N02, N03] (đến TRƯỚC)
    VM-->>UI: Commit R2, render N02/N03
    R-->>VM: R1 -> [N01, N04] (đến SAU)
    Note over VM: g1 != g2; bỏ R1
    VM-->>UI: Giữ N02/N03, query "họp"
~~~

**Đảo là thứ tự trả lời, không đảo thứ tự người dùng nhập.** Người dùng vẫn tìm “kế” trước rồi “họp” sau. Nếu fake chưa nhận `R1` do người dùng gõ “họp” ngay trong khoảng debounce 250 ms, **chỉ một request được gửi**, và đó không phải bài test đảo hai phản hồi. Cần đợi `R1` thực sự được đăng ký trước khi nhập query thứ hai.

### 3.2. Các thời điểm quan sát phải tách rõ

| Thời điểm | Input | Request đã gửi | Response đã đến | Kết quả được phép hiển thị |
| --- | --- | --- | --- | --- |
| **T0** | “kế” | R1 | Chưa | Chờ; kết quả rỗng |
| **T1** | “họp” | R1 | Chưa | **Xóa kết quả cũ ngay** |
| **T2** | “họp” | R1,R2 | Chưa | Chờ R2 |
| **T3** | “họp” | R1,R2 | **R2** | **N02,N03** |
| **T4** | “họp” | R1,R2 | R2 rồi **R1** | **N02,N03, không đổi** |

Thứ tự phản hồi T3/T4 có thể được mô phỏng hoàn toàn bằng fake callback, không cần gây packet loss hoặc sleep trên thread thật.

### 3.3. Bốn invariant quan trọng

**I1 — input phản ánh thao tác cuối:**

\[
Q_{\mathrm{UI}} = \text{“họp”}
\]

**I2 — mỗi kết quả hiển thị thuộc query cuối:**

\[
\text{resultsForQuery} = \operatorname{canonical}(Q_{\mathrm{UI}})
\]

**I3 — latest generation có quyền ghi kết quả:**

\[
\text{accept}(r) \iff
r.\text{generation}=\text{currentGeneration}
\land r.\text{query}=\operatorname{canonical}(Q_{\mathrm{UI}})
\]

**I4 — tập IDs cuối đúng và không bị trộn:**

\[
\text{ResultIDs}=[\mathrm{N02},\mathrm{N03}]
\]

Một thứ tự hoàn thành bất kỳ của hai request vẫn phải thỏa invariant của **query mới nhất**, miễn là R2 hoàn tất thành công.

### 3.4. Lỗi điển hình: callback nào đến cũng ghi đè

~~~kotlin
// CỐ Ý SAI: không dùng trong app thật.
fun searchWithoutGuard(query: String) {
    searchService.search(query) { result ->
        result.onSuccess { rows ->
            _uiState.value = _uiState.value.copy(
                results = rows,
                isLoading = false
            )
        }
    }
}
~~~

Dưới lịch phản hồi `R2→R1`, callback R2 ghi `[N02,N03]`, sau đó R1 ghi `[N01,N04]` lên cùng `_uiState`. Nếu chỉ test với phản hồi theo đúng thứ tự `R1→R2`, bug này **có thể không bị phát hiện**.

### 3.5. Cùng lỗi có thể xuất hiện khi đang offline hoặc đồng bộ

- UI tìm từ Room Flow cục bộ nhưng tạo collectors không hủy, cả hai ghi chung `MutableStateFlow`.
- HTTP search callback trả sau khi người dùng đổi query.
- Lượt search cũ bị lỗi 500 **sau** lượt mới thành công, rồi ghi thông báo lỗi sai cho query hiện tại.
- Một ảnh preview/nội dung chi tiết cũ về trễ và ghi đè item đang chọn.
- WorkManager đồng bộ làm Room emit update; UI cần tái tính lọc theo **query hiện tại**, không hồi sinh kết quả không còn khớp.

**Ranh giới:** Worker dùng để đồng bộ note; không sử dụng Worker để phát từng request tìm kiếm mỗi lần người dùng gõ. Tìm kiếm tương tác thuộc UI/Repository scope và cần khả năng hủy/lọc phản hồi theo phiên.

## 4. Vì sao debounce và cancel chưa phải toàn bộ lời giải?

### 4.1. Ba cơ chế khác nhau

| Cơ chế | Giải quyết vấn đề nào? | Không tự bảo đảm điều gì? |
| --- | --- | --- |
| **Debounce** | Giảm số lần query khi người dùng gõ liên tục | Không ngăn callback từ request **đã gửi** |
| **Cancel previous** | Tiết kiệm tài nguyên, yêu cầu ngừng tác vụ trước | Callback/network layer có thể đã hoàn tất hoặc **không hợp tác** |
| **Generation/query guard** | Chỉ cho response thuộc latest request ghi UI state | Không tiết kiệm network nếu gateway bỏ qua cancel |
| **Distinct query** | Tránh gửi lặp cùng canonical query | Không xử lý đảo response của hai query khác nhau |
| **Stable UI ownership** | Không hiển thị kết quả gắn nhãn query khác | Không thay cơ chế lấy dữ liệu đúng từ Repository |

**Nguyên tắc quan trọng nhất trong bài:** `cancel()` là **tối ưu tài nguyên tốt nhất có thể**; **latest-generation guard** là **bất biến tính đúng khi một callback cũ vẫn xuất hiện**.

### 4.2. Kotlin coroutine cancellation là cooperative

Trong một `suspend fun` thuần dùng Retrofit/Ktor/Flow đúng cancellation, hủy `Job` cũ thường làm kết quả cũ không còn được phát xuống collector. Tuy nhiên:

- Một API dựa trên listener/callback có thể vẫn invoke callback sau `cancel()`.
- Bridge coroutine viết sai có thể push vào shared state ngoài lifecycle.
- Một listener được đăng ký nhưng không remove có thể tiếp tục emit.
- Một tầng service không hợp tác cancellation hoặc cache callback đã xếp hàng có thể đưa dữ liệu cũ về.
- Một callback tự `launch` ở scope rộng hơn công việc cũ có thể vẫn chạy sau khi request gốc bị cancel.

Không tuyên bố mọi thư viện HTTP thực tế đều luôn trả callback sau cancel; bài test **cố ý giả lập trường hợp xấu** để kiểm tra tính đúng khi hủy không kịp.

### 4.3. Latest request không nhất thiết là request có thời gian gửi mới nhất

Với debounce, người dùng có thể đổi query **ngay lúc đang chờ** nhưng R2 chưa được gửi. Vẫn phải coi query vừa nhập là mới nhất: **tăng generation và xóa UI cũ ngay trong `onQueryChanged`**, không đợi hết debounce rồi mới đổi state.

~~~text
R1 đã trả [N01,N04].
Người dùng gõ "họp", R2 đang debounce 250ms.
Sai: input="họp" nhưng vẫn hiển thị [N01,N04] không nhãn.
Đúng theo policy bài: input="họp"; loading=true; results=[].
~~~

### 4.4. Guard nên so cả generation và query

Nếu người dùng nhập lần lượt `"kế" → "họp" → "kế"`, chỉ so chuỗi query có thể cho callback của **lần “kế” đầu tiên** cập nhật lần “kế” cuối dù dữ liệu đã thay đổi trong lúc đó. Mỗi lần thay truy vấn tạo **generation tăng đơn điệu**:

~~~text
g1: "kế"
g2: "họp"
g3: "kế"

R1(g1) response arrives after g3:
  r.query == currentQuery == "kế"   (đúng chuỗi!)
  r.generation != g3                (cũ, phải bỏ)
~~~

Guard theo generation bảo vệ **ý định tìm kiếm mới nhất**, còn check canonical query giúp ngăn lỗi gắn nhầm metadata/state.


## 5. Thiết kế UI state: từ khóa, kết quả và quyền sở hữu

### 5.1. State nhất quán là một đối tượng duy nhất

Đừng giữ `query` ở Compose `remember` còn kết quả ở một biến global của Repository mà không biết chúng có khớp nhau. Thay vào đó, đưa **cùng một snapshot UI state** từ ViewModel:

~~~kotlin
data class SearchUiState(
    val query: String = "",
    val results: List<NoteSummary> = emptyList(),
    val resultsForQuery: String? = null,
    val isLoading: Boolean = false,
    val errorMessage: String? = null
)
~~~

Ý nghĩa:

- `query`: **chuỗi người dùng thực sự đang thấy** trong ô nhập, có thể chứa chữ hoa và khoảng trắng chưa trim.
- `results`: các note được phép render.
- `resultsForQuery`: **canonical query** mà request trả về; `null` khi chưa có kết quả xác nhận.
- `isLoading`: đang chờ debounce hoặc response cho ý định hiện hành.
- `errorMessage`: lỗi của **request hiện hành**. Lỗi request cũ phải được bỏ cùng kết quả cũ.

Nếu `query="họp"` nhưng `resultsForQuery="kế"`, đây là **state không nhất quán**; UI không được hiển thị tập kết quả đó như kết quả của “họp”.

### 5.2. Chuẩn hóa input nhưng không vô ý thay ý người dùng

~~~kotlin
import java.text.Normalizer
import java.util.Locale

fun canonicalQuery(raw: String): String {
    val trimmed = raw.trim()
    val nfc = Normalizer.normalize(
        trimmed,
        Normalizer.Form.NFC
    )
    return Normalizer.normalize(
        nfc.lowercase(Locale.ROOT),
        Normalizer.Form.NFC
    )
}
~~~

Hàm này:

- Bỏ khoảng trắng đầu/cuối **khi tìm**, không xóa khoảng trắng trong ô nhập.
- Chuẩn hóa Unicode `NFC`, giảm khác biệt giữa ký tự tiếng Việt dạng ghép sẵn và tổ hợp.
- Dùng `Locale.ROOT` cho chữ hoa/thường.
- **Không bỏ dấu**: “hop” khác “họp”, “ke” khác “kế”.
- Yêu cầu tầng **search index/stored text** có cùng quy ước; không suy rằng SQLite `LIKE COLLATE NOCASE` xử lý đủ mọi Unicode tiếng Việt.

Tính đúng của **đảo response** và chất lượng **Unicode search** là hai vấn đề riêng, cần test độc lập.

### 5.3. Bảng state transition

| Event | Query | Kết quả | Loading | Error | Generation |
| --- | --- | --- | --- | --- | --- |
| App mở | "" | [] | false | null | 0 |
| Gõ “kế” | "kế" | [] | true | null | 1 |
| Đã gửi R1 | "kế" | [] | true | null | 1 |
| Gõ “họp” | "họp" | [] | true | null | 2 |
| Đã gửi R2 | "họp" | [] | true | null | 2 |
| R2 success | "họp" | **N02,N03** | false | null | 2 |
| R1 success muộn | "họp" | **N02,N03** | false | null | 2 |

`Generation` thuộc quản lý vòng đời trong ViewModel; không cần hiển thị lên UI. Test nên xác nhận hành vi public mà không đọc biến private.

### 5.4. Không append vô điều kiện

~~~kotlin
// CỐ Ý SAI: gộp các response của các query khác nhau.
_uiState.value = _uiState.value.copy(
    results = _uiState.value.results + responseRows
)
~~~

Với R2 trước R1, UI có thể thành `[N02,N03,N01,N04]`, sai tập kết quả cho “họp”. Search theo truy vấn mới cần **thay thế snapshot**; pagination là hợp đồng khác, mỗi page phải gắn vào query/generation/page key cụ thể.

### 5.5. Xóa lỗi cũ và kết quả cũ ngay khi đổi input

~~~text
Trước:
  query="kế", error="Không có mạng".
Người dùng đổi sang "họp".
Sai:
  UI tiếp tục hiển thị lỗi "kế" khi chờ "họp".
Đúng:
  query="họp", loading=true, results=[], error=null.
~~~

Nếu R1 trả lỗi muộn trong khi R2 đã thành công, **không** gắn lỗi R1 lên giao diện R2.

## 6. Giao diện search: cancellation chỉ là best-effort

### 6.1. Service contract dựa trên callback

Để kiểm chứng response cũ **vẫn có thể đến sau cancel**, ví dụ sử dụng callback API. Trong sản phẩm thật, service có thể là wrapper HTTP/cache index.

~~~kotlin
fun interface CancelToken {
    fun cancel()
}

interface NoteSearchService {
    fun search(
        query: String,
        onComplete: (Result<List<NoteSummary>>) -> Unit
    ): CancelToken
}
~~~

Hợp đồng:

- `search("kế",...)` trả về `CancelToken`.
- `cancel()` yêu cầu dừng hoặc bỏ response, nên được triển khai để tiết kiệm tài nguyên.
- Nhưng callback đã queued, hoặc tầng service không hợp tác, **có thể vẫn được gọi**.
- Callback có thể chạy ở background thread; cập nhật state và generation guard trên **Main** để giữ một trật tự nhất quán.
- Một one-shot request thường hoàn tất đúng một lần; nếu service streaming/multi-callback, cần contract và guards bổ sung.

### 6.2. Fake cố ý cho phép response sau cancel

~~~kotlin
class ManualNoteSearchService : NoteSearchService {

    data class Request(
        val query: String,
        val callback: (Result<List<NoteSummary>>) -> Unit,
        var cancelRequested: Boolean = false
    )

    val requests = mutableListOf<Request>()
        private set

    override fun search(
        query: String,
        onComplete: (Result<List<NoteSummary>>) -> Unit
    ): CancelToken {
        val request = Request(query, onComplete)
        requests += request
        return CancelToken {
            request.cancelRequested = true
            // CỐ Ý không xóa request:
            // test mô phỏng callback đã queued.
        }
    }

    fun success(index: Int, rows: List<NoteSummary>) {
        requests[index].callback(Result.success(rows))
    }

    fun failure(index: Int, cause: Throwable) {
        requests[index].callback(Result.failure(cause))
    }
}
~~~

**Fake không dùng sleep hoặc network thật.** Test chủ động gọi `success(1,...)` trước `success(0,...)` và kiểm tra callback R1 vẫn tới sau khi `cancelRequested=true`. Đây không phải implementation network production; adapter thật vẫn phải giải phóng tài nguyên/hủy khi có thể.

### 6.3. Dùng index thay vì chỉ tìm request theo chữ

Nếu user gõ `"kế" → "họp" → "kế"`, fake sẽ giữ hai request cùng query “kế” nhưng khác generation. Dùng **request index** để có thể cố tình hoàn tất request đầu sau request thứ ba; chỉ so query string sẽ bỏ sót lỗi stale-response khi cùng một query được yêu cầu lại.


## 7. ViewModel có debounce, cancellation và latest-generation guard

### 7.1. Triển khai tham chiếu

Ví dụ dưới cần AndroidX lifecycle ViewModel, Kotlin coroutines và một implementation của `NoteSearchService`. Nó tập trung quyền quyết định callback nào được **commit** vào UI state.

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class NotebookSearchViewModel(
    private val service: NoteSearchService,
    private val debounceMs: Long = 250L
) : ViewModel() {

    private val mutableUiState =
        MutableStateFlow(SearchUiState())

    val uiState: StateFlow<SearchUiState> =
        mutableUiState.asStateFlow()

    // Chỉ đọc/ghi các field này trên Main.
    private var generation = 0L
    private var debounceJob: Job? = null
    private var inFlight: CancelToken? = null

    fun onQueryChanged(raw: String) {
        // Compose gọi hàm này trên Main thread.
        val query = canonicalQuery(raw)
        val requestGeneration = ++generation

        debounceJob?.cancel()
        inFlight?.cancel()
        inFlight = null

        // Clear NGAY; không đợi debounce kết thúc.
        mutableUiState.value = SearchUiState(
            query = raw,
            isLoading = query.isNotEmpty()
        )

        if (query.isEmpty()) return

        debounceJob = viewModelScope.launch {
            delay(debounceMs)

            if (requestGeneration != generation) {
                return@launch
            }

            inFlight = service.search(query) { response ->
                // Callback có thể đến từ background thread.
                viewModelScope.launch {
                    val current = mutableUiState.value

                    if (requestGeneration != generation) {
                        return@launch
                    }
                    if (canonicalQuery(current.query) != query) {
                        return@launch
                    }

                    response.fold(
                        onSuccess = { rows ->
                            mutableUiState.value = current.copy(
                                results = rows,
                                resultsForQuery = query,
                                isLoading = false,
                                errorMessage = null
                            )
                        },
                        onFailure = {
                            mutableUiState.value = current.copy(
                                results = emptyList(),
                                resultsForQuery = null,
                                isLoading = false,
                                errorMessage =
                                    "Không thể tìm ghi chú. Thử lại."
                            )
                        }
                    )
                }
            }
        }
    }

    fun retry() {
        onQueryChanged(mutableUiState.value.query)
    }

    override fun onCleared() {
        debounceJob?.cancel()
        inFlight?.cancel()
        super.onCleared()
    }
}
~~~

**Ý nghĩa từng bước:**

1. `generation` tăng ngay khi query đổi, trước khi request mới được gửi.
2. `debounceJob?.cancel()` ngăn các truy vấn trung gian chưa gửi.
3. `inFlight?.cancel()` tiết kiệm công việc của request cũ khi service hỗ trợ.
4. State cũ được thay **ngay tại input event** bằng trạng thái loading/empty của query mới.
5. Callback service được post qua `viewModelScope.launch`, nên guard/state được thao tác trên Main.
6. Chỉ khi **generation và canonical query đều khớp**, response mới được phép commit.
7. Lỗi cũ và thành công cũ bị loại như nhau.
8. `retry()` tạo generation mới ngay cả khi text giống hệt; đây là một ý định tìm kiếm mới.

**Giới hạn:** `onQueryChanged` được gọi trên **Main** theo contract UI. Nếu một caller nền cũng muốn thay input, cần đưa thao tác đó về Main hoặc bổ sung đồng bộ; không tùy tiện đọc `generation` từ nhiều thread. Production có thể tối ưu thêm khi raw text đổi nhưng canonical query không đổi, song **không làm yếu kiểm tra generation**.

### 7.2. Chặn stale success lẫn stale error

~~~text
R1("kế") đã gửi; R2("họp") đã gửi.
R2 -> success [N02,N03], state.error=null.
R1 -> HTTP 500 muộn, dù R1 đã cancel.

Nếu onFailure R1 ghi UI:
  màn "họp" hiện "Không thể tìm".
Đúng:
  generation R1 < generation R2
  -> không ghi error, không xóa N02/N03.
~~~

Nếu chỉ guard `onSuccess` nhưng `onFailure` luôn ghi lỗi, UI cuối vẫn sai.

### 7.3. Callback xảy ra ngay trong `service.search`

Một service cache có thể gọi callback **đồng bộ** trong `search` trước khi trả `CancelToken`. Mã tham chiếu chỉ enqueue update bằng `viewModelScope.launch`, sau đó `inFlight` nhận handle khi `search` hoàn tất. Giữ contract callback và Main-thread rõ; không đặt reentrant UI updates trực tiếp trong một listener khó kiểm soát.

Nếu service có thể callback **hai lần cùng request**, cần định nghĩa xem đó là streaming partials hay one-shot. Trường hợp one-shot nên loại callback trùng tại adapter hoặc theo request completion flag; đó là vấn đề khác với hai requests đảo thứ tự.

### 7.4. Guard thuộc ViewModel/Repository boundary, không giao cho các Composable tự làm

Nếu đẩy cả R1 và R2 vào shared list rồi để từng row tự lọc, bạn có thể sinh:

- Empty-state của R1 che R2;
- error cũ xuất hiện dưới ô nhập mới;
- accessibility announcement đọc sai;
- pagination/cache sai query;
- state đổi qua nhiều frames khó kiểm thử.

Compose nên nhận **một snapshot nhất quán**. UI vẫn có thể kiểm tra `resultsForQuery` lần nữa như defense-in-depth.

## 8. Jetpack Compose chỉ hiển thị state được phép

### 8.1. Màn tìm kiếm mẫu

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotebookSearchScreen(
    viewModel: NotebookSearchViewModel
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val canonical = canonicalQuery(state.query)

    Column {
        OutlinedTextField(
            value = state.query,
            onValueChange = viewModel::onQueryChanged,
            label = { Text("Tìm ghi chú") },
            modifier = Modifier.fillMaxWidth(),
            singleLine = true
        )

        when {
            state.isLoading -> {
                CircularProgressIndicator()
            }

            state.errorMessage != null -> {
                Text(state.errorMessage ?: "")
                Button(onClick = viewModel::retry) {
                    Text("Thử lại")
                }
            }

            canonical.isEmpty() -> {
                Text("Nhập từ khóa để tìm ghi chú")
            }

            state.resultsForQuery != canonical -> {
                // Defense-in-depth trong trạng thái chuyển tiếp.
                Text("Đang chuẩn bị kết quả tìm kiếm")
            }

            state.results.isEmpty() -> {
                Text("Không có ghi chú phù hợp")
            }

            else -> {
                LazyColumn {
                    items(
                        items = state.results,
                        key = { note -> note.id }
                    ) { note ->
                        Column {
                            Text(text = note.title)
                            Text(text = note.snippet)
                        }
                    }
                }
            }
        }
    }
}
~~~

**Kiểm tra ý nghĩa từng nhánh:**

- Query rỗng → lời nhắc nhập.
- Loading → spinner và **không hiện kết quả cũ**.
- Response hiện hành rỗng → thông báo không có ghi chú.
- Response hiện hành thành công → hiển thị IDs của query hiện hành.
- Lỗi hiện hành → thông báo và nút Retry.
- R1 bị loại trong ViewModel → Compose không nhận snapshot sai; nếu một trạng thái chuyển tiếp bất thường lọt qua, `resultsForQuery` còn bảo vệ phần render.

### 8.2. Không gọi search trong Composable body

~~~kotlin
// CỐ Ý SAI: recompose có thể kích hoạt thêm request.
@Composable
fun BrokenNotebookScreen(query: String) {
    searchService.search(query) { /* write global results */ }
}
~~~

Recomposition có thể xảy ra vì nhiều nguyên nhân khác việc gõ. Side effects như network search không nên được chạy trực tiếp trong Composable body. `LaunchedEffect(query)` có thể dùng cho một tác vụ đã được scope đúng, nhưng trong bài **ViewModel** sở hữu input/query/results để unit test dễ dàng và tránh nhiều Composables đồng thời ghi chung state.

### 8.3. Stable keys không sửa race nhưng tránh lỗi nhận dạng row

`key={note.id}` trong `LazyColumn` giúp row có identity ổn định khi query đổi từ N01/N04 sang N02/N03. Nếu dùng list index, state của row có thể bị tái sử dụng sai. Tuy vậy **stable keys không thể chặn R1**; latest-generation guard vẫn là điều kiện bắt buộc.

### 8.4. Không dùng kết quả search để ghi đè dữ liệu Room

Search là **read intent**, không phải mutation nội dung. Không enqueue WorkManager cho mỗi ký tự gõ, không dùng một response summary cũ để `@Upsert` full Room entity làm mất body/revision mới, và không xóa pending outbox vì search result không chứa note.

Nếu có remote search, response thường chỉ nên cung cấp IDs/summaries để UI hiển thị hoặc liên kết dữ liệu đã có; Room vẫn là source of truth cho note editable/offline và phải có chính sách reconciliation riêng khi server thay đổi.


## 9. Unit test quyết định: trả “họp” trước, “kế” sau

### 9.1. Test cần thực sự có hai request đã phát

Một lỗi thiết kế test khá phổ biến:

~~~text
Test:
  onQueryChanged("kế")
  onQueryChanged("họp")  // thực hiện ngay, không advance 250ms
  fake.success(index=1, ...)

Thực tế:
  Debounce đã hủy lượt "kế" trước khi gửi.
  Fake chỉ ghi nhận một request "họp" ở index 0.
  Không có R1, nên không thể mô phỏng đảo response.
~~~

Vì vậy test đúng phải cho **R1 qua ngưỡng debounce**, xác nhận service nhận nó, rồi mới gửi `R2` và xác nhận service nhận request thứ hai.

### 9.2. Quy tắc đồng hồ ảo trong coroutines test

Dùng `kotlinx-coroutines-test` và một Main dispatcher thay thế trong JVM unit test. Không cần `Thread.sleep(500)` vì sleep dựa trên thời gian thật:

~~~kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import org.junit.rules.TestWatcher
import org.junit.runner.Description

@OptIn(ExperimentalCoroutinesApi::class)
class MainDispatcherRule(
    val dispatcher: TestDispatcher = StandardTestDispatcher()
) : TestWatcher() {

    override fun starting(description: Description) {
        Dispatchers.setMain(dispatcher)
    }

    override fun finished(description: Description) {
        Dispatchers.resetMain()
    }
}
~~~

Trong bài test ở đây, `runTest` dùng scheduler của `Dispatchers.Main` test dispatcher đã được set. `advanceTimeBy(250)` di chuyển thời gian ảo; `runCurrent()` thực thi công việc đang được lên lịch đúng mốc đó. **Đừng** mặc định delay được giải quyết nếu không chạy scheduler đúng cách.

### 9.3. Test chính với assertions tại T0/T1/T2

~~~kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class NotebookSearchRaceTest {

    @get:Rule
    val mainRule = MainDispatcherRule()

    @Test
    fun hopWinsEvenWhenKeResponseArrivesAfterIt() = runTest {
        val fake = ManualNoteSearchService()
        val vm = NotebookSearchViewModel(
            service = fake,
            debounceMs = 250L
        )

        // Bước 1: phát request R1("kế").
        vm.onQueryChanged("kế")
        advanceTimeBy(250)
        runCurrent()

        assertEquals(1, fake.requests.size)
        assertEquals("kế", fake.requests[0].query)

        // Bước 2: nhập "họp"; R1 bị cancel best-effort.
        vm.onQueryChanged("họp")

        // Ngay khi query đổi, không được hiện R1 result.
        assertEquals("họp", vm.uiState.value.query)
        assertTrue(vm.uiState.value.isLoading)
        assertTrue(vm.uiState.value.results.isEmpty())
        assertTrue(fake.requests[0].cancelRequested)

        // Phát R2("họp") sau debounce.
        advanceTimeBy(250)
        runCurrent()

        assertEquals(2, fake.requests.size)
        assertEquals(
            listOf("kế", "họp"),
            fake.requests.map { it.query }
        )

        // Bước 3: response R2 về TRƯỚC.
        fake.success(1, NotebookFixture.byHop)
        runCurrent()

        val afterHop = vm.uiState.value
        assertEquals("họp", afterHop.query)
        assertEquals("họp", afterHop.resultsForQuery)
        assertEquals(
            listOf("N02", "N03"),
            afterHop.results.map { it.id }
        )
        assertFalse(afterHop.isLoading)
        assertEquals(null, afterHop.errorMessage)

        // Bước 4: R1 bị cancel nhưng callback VẪN VỀ sau.
        fake.success(0, NotebookFixture.byKe)
        runCurrent()

        val finalState = vm.uiState.value
        assertEquals("họp", finalState.query)
        assertEquals("họp", finalState.resultsForQuery)
        assertEquals(
            listOf("N02", "N03"),
            finalState.results.map { it.id }
        )
        assertFalse(finalState.isLoading)
        assertEquals(null, finalState.errorMessage)
    }
}
~~~

**Test này chứng minh đúng điều gì?**

- `R1` và `R2` **đều đã được gửi**.
- Service đã nhận **cancel(R1)** nhưng fake vẫn có thể gọi callback R1.
- `R2` trả trước với **N02/N03**.
- `R1` trả sau với **N01/N04** nhưng không còn quyền cập nhật.
- UI state cuối cùng vẫn có query “họp”, kết quả đúng **và** `resultsForQuery="họp"`.
- State không bị stuck loading hoặc nhận một lỗi cũ.

**Test không tự chứng minh** backend tìm tiếng Việt đúng, Room migration đúng, WorkManager sync thành công hoặc UI có TalkBack semantics tốt. Các phần đó cần test riêng.

### 9.4. Vì sao test này có thể bắt lỗi mà test bình thường bỏ sót?

Nếu thay ViewModel bằng mã sai ở mục 3.4 (mọi callback ghi chung results), test có thể:

~~~text
after R2:
  [N02,N03]   PASS tại checkpoint giữa.

after R1:
  [N01,N04]   FAIL tại checkpoint cuối.
~~~

Nếu chỉ assert kết quả **ngay sau R2** và kết thúc test, mã lỗi sẽ được coi là xanh giả. Phải assert **lần nữa sau khi đã chủ động phát phản hồi R1 đến trễ**.

### 9.5. Điều chỉnh khi dùng fake suspend thay vì callback

Với `suspend fun search(query)`, `mapLatest/flatMapLatest` sẽ cancel downstream trước nếu hợp tác. Test phải điều khiển kết quả của từng request qua `CompletableDeferred` hoặc một `FakeGateway` được thiết kế rõ. Tuy nhiên, nếu hủy coroutine R1 trước khi fake cho phép hoàn tất, response R1 có thể **không bao giờ tới ViewModel**; bài đó chỉ kiểm tra cancellation, **không kiểm tra guard trước callback bất hợp tác**.

Do đó fake callback ở mục 6 được chọn cố ý cho bài `R2→R1` để tạo được tình huống khó một cách xác định.

## 10. Những regression tests bổ sung không thể bỏ

### 10.1. Lỗi cũ đến trễ không được xóa kết quả mới

~~~kotlin
@OptIn(ExperimentalCoroutinesApi::class)
@Test
fun oldErrorAfterNewSuccessIsIgnored() = runTest {
    val fake = ManualNoteSearchService()
    val vm = NotebookSearchViewModel(fake, debounceMs = 250)

    vm.onQueryChanged("kế")
    advanceTimeBy(250)
    runCurrent()

    vm.onQueryChanged("họp")
    advanceTimeBy(250)
    runCurrent()

    fake.success(1, NotebookFixture.byHop)
    runCurrent()

    // R1 trả lỗi muộn sau khi R2 đã thành công.
    fake.failure(0, IllegalStateException("Old request failed"))
    runCurrent()

    assertEquals("họp", vm.uiState.value.query)
    assertEquals(
        listOf("N02", "N03"),
        vm.uiState.value.results.map { it.id }
    )
    assertEquals(null, vm.uiState.value.errorMessage)
}
~~~

*Đoạn này được đặt như một test method bổ sung trong lớp có `@get:Rule mainRule = MainDispatcherRule()` và các imports từ mục 9.3.* Không đưa lỗi `Throwable.message` từ server trực tiếp ra UI nếu có PII hoặc URL chứa credential.

### 10.2. Gõ nhanh trong cửa sổ debounce chỉ phát yêu cầu cuối

~~~kotlin
@OptIn(ExperimentalCoroutinesApi::class)
@Test
fun debounceDropsUnsentIntermediateQuery() = runTest {
    val fake = ManualNoteSearchService()
    val vm = NotebookSearchViewModel(fake, debounceMs = 250)

    vm.onQueryChanged("k")
    advanceTimeBy(100)
    vm.onQueryChanged("kế")
    advanceTimeBy(100)
    vm.onQueryChanged("họp")

    // Chưa hết debounce cho query cuối.
    advanceTimeBy(249)
    runCurrent()
    assertTrue(fake.requests.isEmpty())

    // Đúng 250ms kể từ lần input cuối.
    advanceTimeBy(1)
    runCurrent()

    assertEquals(
        listOf("họp"),
        fake.requests.map { it.query }
    )
}
~~~

**Đây không phải test đảo R1/R2:** vì `R1` chưa từng được gửi. Nó xác minh **debounce** riêng. Không dùng kết quả này thay test mục 9.

### 10.3. Xóa query vô hiệu hóa callback đang chờ

~~~kotlin
@OptIn(ExperimentalCoroutinesApi::class)
@Test
fun clearingQueryIgnoresOldResponse() = runTest {
    val fake = ManualNoteSearchService()
    val vm = NotebookSearchViewModel(fake, debounceMs = 250)

    vm.onQueryChanged("kế")
    advanceTimeBy(250)
    runCurrent()
    assertEquals(1, fake.requests.size)

    vm.onQueryChanged("")
    assertTrue(fake.requests[0].cancelRequested)

    // Gateway bất hợp tác trả kết quả cũ.
    fake.success(0, NotebookFixture.byKe)
    runCurrent()

    assertEquals("", vm.uiState.value.query)
    assertTrue(vm.uiState.value.results.isEmpty())
    assertEquals(null, vm.uiState.value.resultsForQuery)
    assertFalse(vm.uiState.value.isLoading)
}
~~~

### 10.4. Cùng query xuất hiện hai lần vẫn phải kiểm tra generation

Ví dụ request order:

~~~text
g1 = search("kế")      -> request index 0
g2 = search("họp")     -> request index 1
g3 = search("kế")      -> request index 2

Return g3 first (fresh data [N01,N04]).
Return g1 later (stale version of "kế").
Assert result still belongs to g3, not g1,
even though canonicalQuery(g1)==canonicalQuery(g3).
~~~

Để chứng minh phân biệt g1 và g3 thật, fake nên trả **payload khác nhau** theo version dữ liệu trong hai response; nếu cả hai cùng là N01/N04 thì UI có thể sai nhưng assertion ID vẫn xanh. Ví dụ g1 trả N01/N04 với snippet `v-old`, g3 trả N01/N04 với snippet `v-new`. Khi g1 về cuối, snippet phải vẫn là `v-new`. Đây là lý do **query check một mình không đủ** nếu có refresh dữ liệu giữa hai lần tìm.

### 10.5. Current error phải hiện, current empty phải hiện

Hai ca độc lập:

~~~text
Case E1:
  onQueryChanged("họp") -> R1.
  R1 -> failure for CURRENT generation.
  Expected: error message; isLoading=false;
            results=[]; resultsForQuery=null.
  Retry -> new generation, error cleared, new request issued.

Case E2:
  onQueryChanged("xyz") -> R1.
  R1 -> success([]).
  Expected: query="xyz"; results=[];
            resultsForQuery="xyz"; isLoading=false;
            UI text="Không có ghi chú phù hợp".
~~~

Một số implementation chỉ xử lý success non-empty mà quên **empty/error** làm spinner không bao giờ tắt. Test những states này để phân biệt “không có kết quả” với “chưa trả lời”.

### 10.6. Fixture không được chứa N02/N03 trong kết quả “kế”

Nếu title/body một note vô tình chứa cả “kế” và “họp”, result sets có thể giao nhau, làm bài race khó nhận biết. Fixture bài cố ý **tách hai tập**. Khi kiểm tra production search có thể có note phù hợp cả hai; trong trường hợp đó phải dùng **result metadata/query ownership** và payload version để xác nhận stale response, không chỉ đếm IDs.

### 10.7. Không lấy tốc độ máy làm điều kiện thành công

Các dạng test dễ flaky:

- `Thread.sleep(200)` để “đợi server trả” và hy vọng R1 luôn chậm.
- Gọi API công khai trên mạng thật với độ trễ không kiểm soát.
- Dựa vào thứ tự callback của máy chạy CI mà không tự điều khiển.
- Assert state trước khi chạy `runCurrent()`.
- Dùng một mock trả về cùng danh sách cho mọi query.
- Chỉ assert số row = 2, không assert đúng ID và query.

**Thử nghiệm đảo phản hồi phải là một thí nghiệm do test điều khiển**, không phải chờ tình cờ trên thiết bị thật.


## 11. Nếu nguồn dữ liệu là Room Flow: vẫn phải khớp query hiện hành

### 11.1. Search offline-first cần một nguồn sự thật

Một ứng dụng sổ tay có thể tìm **hoàn toàn cục bộ** từ Room mà không gọi HTTP cho mỗi từ khóa. Khi người dùng offline, đó là chiến lược đáng ưu tiên nếu danh sách đã nằm trên máy:

~~~mermaid
flowchart LR
    U["Compose: query hiện tại"] --> V["ViewModel StateFlow"]
    V --> Q["Query normalized / debounce"]
    Q --> D["Room DAO Flow SELECT"]
    D --> R["Result + query ownership"]
    R --> V
    V --> U
    W["WorkManager sync"] --> T["Repository transaction"]
    T --> D
~~~

Room là source of truth của **nội dung ghi chú**. Worker chỉ cập nhật bảng qua Repository/transaction khi có dữ liệu/ACK hợp lệ; Room phát Flow mới, ViewModel vẽ lại **trong bộ lọc truy vấn đang hiện hành**.

**Điểm khác với callback demo:** Room `Flow` được collect theo vòng đời coroutine. Dùng `flatMapLatest` đúng giúp hủy collector cũ. Tuy nhiên, nếu tự tạo các `launchIn(GlobalScope)` riêng và mọi callback ghi chung `MutableStateFlow`, vẫn có thể tái tạo race R1→R2.

### 11.2. Tạo cột search index có quy tắc tiếng Việt rõ

Ví dụ schema rút gọn của app:

~~~kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [Index(value = ["accountId"])]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val searchText: String,
    val updatedAtMillis: Long,
    val pendingSync: Boolean
)
~~~

Trong mọi lần insert/edit được phép, Repository tạo `searchText` từ `title + body` bằng cùng quy tắc `canonicalQuery` (NFC/lowercase/trim theo policy), và ghi note + index **cùng transaction**. Cột này không tự xuất hiện trong bảng Room cũ; nếu thêm vào schema production phải có migration và backfill đầy đủ.

**Lưu ý:** một string `searchText` có thể chứa dấu '%' hoặc '_'. SQL `LIKE` xem chúng là wildcard. Cần escape khi muốn tìm **chuỗi ký tự literal**, đặc biệt với input do người dùng gõ.

### 11.3. DAO dùng parameter binding và escape ký tự wildcard

~~~kotlin
import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NotesDao {
    @Query(
        """
        SELECT noteId AS id, title, body AS snippet
        FROM notes
        WHERE accountId = :accountId
          AND searchText LIKE '%' || :escapedTerm || '%' ESCAPE '\'
        ORDER BY updatedAtMillis DESC, noteId ASC
        """
    )
    fun observeMatches(
        accountId: String,
        escapedTerm: String
    ): Flow<List<NoteSummary>>
}
~~~

Hàm escape input cho SQLite `LIKE` (Kotlin):

~~~kotlin
fun escapeForSqlLike(term: String): String =
    buildString {
        term.forEach { ch ->
            if (ch == '%' || ch == '_' || ch == '\\') {
                append('\\')
            }
            append(ch)
        }
    }
~~~

- `:escapedTerm` là **SQL bound parameter**, không nối user input trực tiếp thành SQL string; điều này ngăn một lớp SQL injection.
- `ESCAPE '\'` quy định `\` là escape char cho `LIKE` trong ví dụ này. Kiểm tra cú pháp và SQLite version thật trong dự án.
- `searchText` đã chuẩn hóa ở tầng ứng dụng; `NOCASE` của SQLite mặc định **không phải giải pháp Unicode case folding đầy đủ**.
- `ORDER BY updatedAtMillis DESC, noteId ASC` cho thứ tự ổn định, nhất là khi nhiều ghi chú cùng timestamp.
- Query cần filter `accountId` để không lộ kết quả của tài khoản khác.

Đây là một cách đơn giản cho bộ dữ liệu nhỏ. Khi danh sách lớn, có thể dùng Room FTS/index thích hợp; **không** tự tuyên bố `LIKE '%term%'` trên bảng lớn là tối ưu về hiệu năng.

### 11.4. Hướng triển khai `flatMapLatest` và một lớp bảo vệ input tức thời

Với Room Flow, có thể tạo một pipeline giữ metadata query cho từng kết quả:

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn

data class SearchReply(
    val query: String,
    val rows: List<NoteSummary>,
    val loading: Boolean
)

@OptIn(
    FlowPreview::class,
    ExperimentalCoroutinesApi::class
)
class OfflineNotebookSearchViewModel(
    private val dao: NotesDao,
    private val accountId: String
) : ViewModel() {

    private val rawQuery = MutableStateFlow("")

    fun onQueryChanged(text: String) {
        rawQuery.value = text
    }

    private val replies: Flow<SearchReply> =
        rawQuery
            .map(::canonicalQuery)
            .debounce(250L)
            .distinctUntilChanged()
            .flatMapLatest { query ->
                if (query.isEmpty()) {
                    flowOf(
                        SearchReply(
                            query = "",
                            rows = emptyList(),
                            loading = false
                        )
                    )
                } else {
                    dao.observeMatches(
                        accountId = accountId,
                        escapedTerm = escapeForSqlLike(query)
                    )
                        .map { rows ->
                            SearchReply(
                                query = query,
                                rows = rows,
                                loading = false
                            )
                        }
                        .onStart {
                            emit(
                                SearchReply(
                                    query = query,
                                    rows = emptyList(),
                                    loading = true
                                )
                            )
                        }
                }
            }

    val uiState: StateFlow<SearchUiState> =
        combine(rawQuery, replies) { raw, reply ->
            val latest = canonicalQuery(raw)

            if (latest != reply.query) {
                // Query input đã đổi, debounce chưa phát.
                SearchUiState(
                    query = raw,
                    isLoading = latest.isNotEmpty()
                )
            } else {
                SearchUiState(
                    query = raw,
                    results = reply.rows,
                    resultsForQuery =
                        latest.takeIf { it.isNotEmpty() },
                    isLoading = reply.loading
                )
            }
        }.stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000L),
            initialValue = SearchUiState()
        )
}
~~~

**Hai lớp bảo vệ khác nhau:**

1. `flatMapLatest` hủy collection/query cũ khi **debounced canonical query** đổi, để tránh các kết quả `Flow` cũ còn được collect.
2. `combine(rawQuery, replies)` phát trạng thái **loading + empty ngay khi raw input đổi**, kể cả trước khi debounce kết thúc. Nếu `reply.query != canonical(raw)`, kết quả cũ không hiển thị.

**Góc cần lưu ý:** `distinctUntilChanged` trên canonical query cố ý không phát lại nếu người dùng gõ khác hoa/thường nhưng chuẩn hóa thành cùng query. Với callback HTTP ở mục 7, `retry()` cố ý tạo generation mới; với Room Flow, sự thay đổi dữ liệu từ Room **đã làm Flow emit**, nên không cần retry giống HTTP. Nếu app có manual refresh cần một trigger riêng hoặc key refresh rõ.

### 11.5. Bản offline và bản remote không nhất thiết dùng cùng implementation

Hai cách khác mục tiêu:

- **Remote/callback service**: dùng token/generation guard ở điểm commit; nếu adapter hủy không hợp tác, R1 có thể đến muộn.
- **Room reactive Flow**: dùng `flatMapLatest` để collection đời trước không tiếp tục; `combine` che stale values trong khoảng debounce và giúp input nhất quán.
- **Hybrid**: search remote có thể trả metadata/suggestions nhưng nội dung note editable lấy từ Room; mọi response remote cũng cần query/account/generation identity.

Không ép một callback HTTP trả về ghi lại danh sách vào Room nếu chỉ để render search. Tránh làm nguồn dữ liệu của ứng dụng thành **hai bản copy độc lập có thể ghi đè nhau**.

### 11.6. WorkManager phát Room update có phá kết quả “họp” không?

Với fixture không đổi, Room emission mới trong khi query “họp” vẫn phải cho **N02/N03**. Nhưng nếu note N03 thực sự bị đổi title/body sang thứ không còn “họp”, khi Room cập nhật hợp lệ thì kết quả “họp” có thể chỉ còn N02. Đó là **dữ liệu mới hợp lệ**, không phải stale response.

Để bài test cố định N02/N03, **đóng băng fixture** trong kịch bản race, hoặc phân biệt event cập nhật Room như một test riêng. Không gọi mọi danh sách khác N02/N03 là race nếu dữ liệu thật đã đổi theo source of truth.

### 11.7. Tác động lên pagination và số lượng kết quả

Nếu tích hợp Paging 3:

- `Pager` phải được tạo/lọc theo **query key** và account scope.
- Khi query đổi, phải chuyển `PagingData` sang key mới, thường qua `flatMapLatest` và `collectLatest` ở nơi thích hợp.
- Không append trang của “kế” vào kết quả “họp”.
- Một `RemoteMediator` có cache/index theo query cần invalidate đúng khi đổi query và session.
- UI test cần xác nhận empty state, load state và IDs theo query, không chỉ số item count.

**Tuy nhiên**, với bài 5 note này **không cần Paging** để chứng minh điều kiện N02/N03; thêm Paging chỉ tăng số biến nếu mục tiêu đơn thuần là out-of-order callbacks.

## 12. Kiểm thử Compose, semantics và trải nghiệm người học

### 12.1. ViewModel test bắt logic; Compose test bắt render

Test mục 9 xác nhận `SearchUiState` cuối cùng đúng. Nhưng Compose có thể vẫn render sai nếu UI:

- nhớ một `remember { mutableStateListOf(...) }` cũ và không dùng state mới;
- append các note thay vì thay danh sách;
- hiển thị lỗi cũ ở Snackbar/Toast dù state đã clear;
- thiếu stable row keys, dẫn tới trạng thái row của N01 gắn sang N02;
- giữ keyboard/focus sai hoặc reset input khi recomposition.

Vì vậy cần thêm **Compose UI smoke test** trên emulator/device sau ViewModel tests.

### 12.2. Thêm test tags cho khả năng chọn node ổn định

Trong `NotebookSearchScreen` của mục 8 có thể gắn:

~~~kotlin
import androidx.compose.ui.platform.testTag

// Trên OutlinedTextField:
modifier = Modifier
    .fillMaxWidth()
    .testTag("note-query")

// Trên Column của từng item:
modifier = Modifier.testTag("note-row-" + note.id)
~~~

Trên thực tế, các dòng này là **thay thế modifier trong snippet mục 8**, không phải đặt độc lập trong Composable body. Test tag là cách chọn node ổn định; **không thay** nhãn accessibility cần thiết cho người dùng.

### 12.3. Các assertions cho Compose UI

Một flow smoke test có thể:

~~~text
Given:
  App/Compose screen đã render ViewModel với fake service.

When:
  Nhập "kế"; chờ request R1 được đăng ký.
  Đổi thành "họp"; chờ request R2 được đăng ký.
  Fake deliver R2 success [N02,N03].
Then:
  TextField "note-query" có text "họp".
  Row tags "note-row-N02" và "note-row-N03" hiện.
  Row tags N01/N04/N05 không tồn tại.

When:
  Fake deliver canceled R1 [N01,N04].
Then:
  Vẫn chỉ N02/N03.
  Không có stale error banner.
  Loading indicator đã tắt.
~~~

Khi viết Compose test thật, dùng `createComposeRule` hoặc `createAndroidComposeRule`, `onNodeWithTag`, `assertExists`, `assertDoesNotExist`, `performTextInput`, `performTextClearance` và điều khiển callback có chủ đích. `ComposeTestRule.waitForIdle()` **không tự đảm bảo** network API hoặc một background service đã hoàn thành; fake phải có công cụ đồng bộ/event latch hoặc test driver.

### 12.4. Không đánh đồng screenshot test với search correctness

Một golden/screenshot của trạng thái N02/N03 chứng minh **một frame trông đúng**. Nó không chứng minh R1 về sau không ghi đè state. Test race cần **hai checkpoints** trước và sau callback R1 đến trễ, rồi có thể thêm screenshot hay semantics assertion.

Tương tự, snapshot sau R2 với đúng hai cards không chứng minh thứ tự IDs nếu các card trông giống nhau; query/row semantics ID giúp kiểm chứng riêng.

### 12.5. Accessibility khi kết quả thay đổi

- Ô nhập có nhãn rõ “Tìm ghi chú”.
- Loading indicator/announcement không làm screen reader đọc dữ liệu của query cũ.
- “Không có ghi chú phù hợp” chỉ xuất hiện **khi request hiện hành thành công trả rỗng**, không phải lúc đang chờ.
- Khi results update, accessibility focus không bị chuyển về một row đã bị loại.
- Bàn phím và scroll vị trí vẫn dùng được trên màn hẹp/fontScale lớn.
- Không hiển thị nội dung ghi chú của account khác từ một callback chưa hết hạn sau logout.

Race correctness là nền tảng để thông điệp UI và accessibility **không nói dối** người dùng về truy vấn mà họ vừa thực hiện.


## 13. Ma trận race và regression tests của capstone

### 13.1. Hai tầng hợp đồng cần kiểm thử độc lập

**Tầng search data:**

~~~text
Given fixture N01..N05 không thay đổi:
search("kế")  -> [N01,N04].
search("họp") -> [N02,N03].
Không thiếu IDs, không IDs lạ, không duplicate.
~~~

**Tầng asynchronous ownership:**

~~~text
Given:
  "kế" requested first, "họp" requested second.
When:
  response for "họp" arrives before "kế".
Then:
  only last query "họp" may update current UI,
  final IDs exactly [N02,N03].
~~~

Nếu backend trả **sai dữ liệu của R2**, generation guard đúng không tự sửa backend. Ngược lại, backend trả đúng cả R1/R2 không tự đảm bảo UI chọn đúng response. Hai tầng bổ sung nhau.

### 13.2. Hai mươi trường hợp kiểm thử

| ID | Lịch diễn ra | Kết quả hoặc invariant | Điều kiểm chứng |
| --- | --- | --- | --- |
| **SRCH-01** | “kế” → R1 success | N01,N04 | Search data |
| **SRCH-02** | “họp” → R1 success | **N02,N03** | Search data |
| **SRCH-03** | “kế” R1→“họp” R2; R1 trước R2 | **N02,N03** cuối | Latest request |
| **SRCH-04** | “kế” R1→“họp” R2; **R2 trước R1** | **N02,N03** cả sau R1 | **Trọng tâm bài** |
| **SRCH-05** | R2 success rồi R1 failure muộn | N02,N03; không lỗi cũ | Guard cả failure |
| **SRCH-06** | R2 success rồi R1 empty muộn | N02,N03; không empty cũ | Guard empty |
| **SRCH-07** | Gõ “k”→“kế”→“họp” trong debounce | Chỉ gửi “họp” | Debounce, không đảo response |
| **SRCH-08** | R1 đã gửi, xóa input, R1 về muộn | [], query rỗng | Clear invalidates |
| **SRCH-09** | “kế” g1→“họp” g2→“kế” g3, g1 về sau g3 | Data **g3**, không g1 | Token hơn query text |
| **SRCH-10** | “họp” current success([]) | Empty state, không spinner | Empty success |
| **SRCH-11** | “họp” current failure | Error+Retry, không stale rows | Current error |
| **SRCH-12** | Service trả duplicate N02 | Dedupe policy hoặc báo bug | Không duplicate row key |
| **SRCH-13** | Account A→B khi callback A chưa về | Không dữ liệu A ở B | Session invalidation |
| **SRCH-14** | ViewModel cleared khi R1 pending | Không crash/leak state | Lifecycle/cancel |
| **SRCH-15** | Room emit từ Worker, query còn “họp” | Chỉ notes thực đang khớp “họp” | Source of truth |
| **SRCH-16** | N03 được đổi nội dung, không còn “họp” | Chỉ N02 | Không nhầm data update |
| **SRCH-17** | Hai requests “họp” do refresh | Chỉ lần request mới nhất | Generation |
| **SRCH-18** | Tiếng Việt dấu tổ hợp/viết hoa | Kết quả theo NFC policy | Canonical search |
| **SRCH-19** | Người dùng tìm literal `%` hoặc `_` | Không match tràn bảng | SQL LIKE escape |
| **SRCH-20** | R2 thuộc account A trả sau logout | Không hiện A dưới account B | Privacy gate |

**SRCH-07 không thay SRCH-04** vì chỉ gửi một request. **SRCH-16 không phải race** khi Room data thật đã đổi. Trong bài chính giữ fixture cố định để kết quả của query “họp” luôn là **N02,N03**.

### 13.3. Ưu tiên theo hậu quả

| Mức | Nhóm | Ý nghĩa |
| --- | --- | --- |
| **P0** | SRCH-13/SRCH-20 | Dữ liệu giữa account bị lộ |
| **P1** | SRCH-04/05/08/09 | Search hiện sai query hoặc lỗi cũ |
| **P1** | SRCH-15/17 | Source-of-truth/freshness sai |
| **P2** | SRCH-07/10/11 | Loading/error/empty UX |
| **P2** | SRCH-18/19 | Tiếng Việt/wildcard search |
| **P2** | SRCH-12/14 | Duplicate/leak theo mức độ thực |

Priority là gợi ý cho ứng dụng giả định, không phải phân cấp Android SDK bắt buộc.

### 13.4. Thứ tự phản hồi khác nhau, kết quả cuối phải mạch lạc

| Query hiện hành | Response đầu | Response sau | UI cuối |
| --- | --- | --- | --- |
| “họp” | R1 “kế”=[N01,N04] | R2 “họp”=[N02,N03] | **N02,N03** |
| “họp” | R2 “họp”=[N02,N03] | R1 “kế”=[N01,N04] | **N02,N03** |
| “họp” | R2 “họp”=[N02,N03] | R1 “kế”=ERROR | **N02,N03**, no stale error |
| “họp” | R2 “họp”=[N02,N03] | R1 “kế”=[] | **N02,N03**, no stale empty |
| “họp” | R1 “kế”=[N01,N04] | R2 “họp”=ERROR | **Error của R2** |
| "" | R1 “kế”=[N01,N04] | Không có R2 | **[]**, prompt nhập |

R2 error cho thấy query hiện hành **được phép báo lỗi của chính nó**; không ép N02/N03 nếu R2 thực sự thất bại. Kết quả chỉ N02/N03 là oracle khi **R2 success đúng fixture**.

### 13.5. Stale response khác stale data và stale session

- **Stale response**: R1 thuộc query cũ, bị loại bất kể payload hợp lệ cho “kế”.
- **Stale data**: R2 thuộc “họp” nhưng remote index cũ, generation guard không giải quyết backend freshness.
- **Stale session**: response thuộc account A đến sau khi chuyển B; phải invalidate theo account/session, không chỉ query.
- **Stale page**: page token thuộc lần tìm trước; cần query/page/generation ownership.

Một báo cáo capstone tốt chỉ rõ loại stale thay vì gọi mọi vấn đề là “mạng chậm”.


## 14. Chẩn đoán khi UI hoặc test vẫn cho kết quả sai

### 14.1. Bảng triệu chứng, nguyên nhân và cách sửa

| Triệu chứng | Nguyên nhân khả dĩ | Nơi cần kiểm tra |
| --- | --- | --- |
| Cuối còn N01,N04 | R1 ghi đè R2 | Generation guard tại callback R1 |
| Cuối có N01,N04,N02,N03 | Append thay vì replace | Snapshot theo query, không concat |
| Có N02,N03 nhưng error cũ | Chỉ guard success | Guard failure/empty |
| Input “họp” nhưng trong debounce vẫn N01,N04 | Chỉ clear khi gửi R2 | Clear ngay trong input event |
| Test không tìm được request index1 | Chưa gửi R2 hoặc R1 bị debounce hủy | Fake request log/scheduler |
| R1 không nhận cancel | Không gọi `inFlight?.cancel()` | ViewModel lifecycle |
| R1 nhận cancel nhưng vẫn ghi UI | Tin cancel là bảo đảm | Generation guard |
| Test xanh khi count=2 | Cả hai query đều có 2 rows | Assert IDs + current query |
| CI flaky | Thread.sleep, mạng thật, timer không kiểm soát | Manual fake + virtual clock |
| ViewModel state đúng, Compose vẫn cũ | UI tự giữ list hoặc collect sai | StateFlow + row identity |
| Lỗi cũ xuất hiện sau R2 | OnFailure không guard | Callback error path |
| Clear query rồi spinner mãi | Reset loading sai | Empty query state |
| “hop” không khớp “họp” | Chưa hỗ trợ accent folding | Product search policy |
| “HỌP” không khớp DB search | SQLite NOCASE Unicode hạn chế | Normalized index |
| `%` trả quá nhiều note | LIKE wildcard chưa escape | Parameter+ESCAPE |
| Room Flow trả result của query cũ | Nhiều collectors, không dùng latest | `flatMapLatest` + ownership |
| N03 mất sau sync | Note thực đã đổi | Room revision và SQL search |
| R1 không ghi UI nhưng vẫn tốn mạng | Cancel service không hợp tác | HTTP adapter/cleanup |
| Query “kế” lần thứ ba hiện snippet cũ | Guard chỉ so chữ query | Token generation |
| User B thấy note của A | Không invalidate session hoặc filter | Account guard + DAO |
| Loading tắt khi R1 về | Old callback ghi `isLoading=false` | Guard mọi field update |
| Callback sau navigation gây crash | Lifecycle/cancel không đúng | `onCleared`/scope |
| N03 rồi N02 đảo không mong muốn | Sort không ổn định | SQL ORDER BY + tie-breaker |

### 14.2. Quy trình điều tra theo thứ tự ít tốn công

1. Kiểm tra fixture N01–N05, từ khóa không bị trùng ngoài chủ đích.
2. Xác nhận **R1 đã được gửi** trước khi input đổi “họp”.
3. Xác nhận **R2 đã được gửi** và `R1.cancelRequested=true`.
4. Giao R2 trước: assert state **N02/N03, query “họp”, loading=false**.
5. Giao R1 sau: assert cả state **không đổi**.
6. Nếu fail, xem **chỗ commit MutableStateFlow** chứ không chỉ chỗ gọi service.
7. Áp guard cho success, error và empty.
8. Kiểm tra Compose đang collect chính ViewModel state, không giữ list phụ.
9. Với Room, kiểm tra account/query ownership khi Flow mới phát.
10. Chạy lại negative tests; không chỉ chạy lại đúng một UI screenshot.

### 14.3. Logging đủ để hiểu sự kiện, nhưng bảo vệ quyền riêng tư

Một log **chỉ chứa fake IDs/queries** của bài học:

~~~text
event=request_sent    index=0 generation=1 queryTag=ke
event=request_sent    index=1 generation=2 queryTag=hop
event=response        index=1 generation=2 ids=N02,N03
event=commit          generation=2 resultCount=2
event=response        index=0 generation=1 ids=N01,N04
event=discard_stale   generation=1 currentGeneration=2
finalQuery=hop
finalIds=N02,N03
~~~

Trong production, truy vấn tìm kiếm và snippet có thể chứa thông tin cá nhân. Không tự lưu raw queries, note titles, token, account identity vào analytics/logcat. Khi cần đo xu hướng có thể đếm aggregate `stale_response_discarded`, lỗi network hoặc latency đã xử lý quyền riêng tư.

### 14.4. Không tắt cancellation để dễ tạo bug

Không dùng `withContext(NonCancellable)` bọc toàn bộ HTTP search trong sản phẩm để cố tạo phản hồi cũ. Fake callback của bài đủ để tạo tình huống xấu một cách có kiểm soát. Production vẫn cần thực hiện cancellation, timeout và cleanup đúng thư viện.

### 14.5. Dấu hiệu test xanh giả

Một test có thể pass mà không kiểm tra race nếu:

- R1 bị debounce hủy **trước khi gửi**, không thể có đảo response.
- Fake không thể invoke callback sau cancel.
- Chỉ assert ngay sau R2, không có checkpoint **sau R1**.
- Chỉ assert count=2, không assert N02/N03 và result query.
- Test dùng cùng list cho mọi query.
- Dữ liệu thật có note trùng cả “kế” và “họp” nên lỗi khó nhận biết.
- ViewModel trong test khác instance ViewModel Compose sử dụng.
- CI retry test flaky tới khi pass mà không điều tra.

**Mọi report SRCH-04 cần chứa request order, response order và final state.**

## 15. Quy trình CI và release gate cho màn tìm kiếm

### 15.1. Bốn tầng bằng chứng

~~~mermaid
flowchart TD
    A["Pure search fixture N01..N05"] --> B["ViewModel deterministic race"]
    B --> C["Compose semantics/UI smoke"]
    C --> D["Room/Repository offline test"]
    D --> E["Device E2E representative"]
    E --> F{"Query ownership + privacy pass?"}
    F -->|"Không"| G["Fix + giữ regression"]
    F -->|"Có"| H["Review PR/release"]
~~~

- **Unit search:** normalization và search trả đúng IDs.
- **ViewModel race:** request ownership, loading/error transitions.
- **Compose:** text input, row identity, empty/error state, accessibility.
- **Room:** account filtering, reactivity, persistence và transaction.
- **Device:** keyboard/insets, lifecycle và offline→online scenario.

Một deterministic unit test mạnh thường phát hiện race tốt hơn một E2E test dựa vào may rủi network. Các tầng cần **bổ sung**, không thay thế nhau.

### 15.2. Thay đổi code nên chạy bộ test nào?

| Thay đổi | Regression checks |
| --- | --- |
| Đổi debounce 250→300ms | SRCH-07 và SRCH-04 với mốc mới |
| Đổi callback adapter | SRCH-04/05/08, cancel cleanup |
| Đổi ViewModel StateFlow | SRCH-03/04/05/09 + Compose |
| Đổi Room searchText/FTS | Query fixture, Unicode, LIKE, DAO |
| Đổi WorkManager sync | Room emissions và outbox correctness |
| Đổi account/logout | SRCH-13/20, privacy gate |
| Đổi pagination | Query/page/generation ownership |
| Đổi LazyColumn key | Row identity/Compose test |
| Đổi error/retry | Current/stale error tests |
| Đổi search cache | Freshness/session/response-order tests |

### 15.3. Điều kiện đánh dấu SRCH-04 PASS

~~~text
[ ] Search "kế" -> [N01,N04] trên fixture.
[ ] Search "họp" -> [N02,N03] trên fixture.
[ ] R1("kế") đã được gửi THẬT trước R2.
[ ] R2("họp") đã được gửi.
[ ] R1 nhận cancel request (best-effort).
[ ] Fake deliver response R2 trước.
[ ] Sau R2: query=họp, resultQuery=họp, IDs=[N02,N03].
[ ] Fake deliver canceled R1 sau.
[ ] Sau R1: vẫn chỉ IDs=[N02,N03].
[ ] Không stale error/empty/loading sai.
[ ] Debounce/clear được test tách riêng.
[ ] Compose/UI dùng StateFlow hiện hành, không append kết quả cũ.
[ ] Room/account filtering và privacy phù hợp.
[ ] Unit tests dùng virtual time, không sleep/network may rủi.
~~~

**Một ảnh UI cuối có N02/N03 không chứng minh hai response đã bị đảo**. Và unit test giả lập race xanh không bảo đảm mọi đường Play release; báo cáo phải nêu đúng phạm vi đã xác minh.

### 15.4. Mẫu kết quả có thể review

~~~yaml
testId: "SRCH-04"
fixture: "N01-to-N05"
execution: "JVM_COROUTINE_UNIT_TEST"
initialQuery: "kế"
latestQuery: "họp"
requestOrder: ["kế", "họp"]
responseOrder: ["họp", "kế"]
r1CancelRequested: true
r2ResultIds: ["N02", "N03"]
r1ResultIds: ["N01", "N04"]
finalResultIds: ["N02", "N03"]
finalResultsForQuery: "họp"
finalLoading: false
staleResponseDiscarded: true
result: "PASS"
~~~

Đây là **report giả lập**, chưa phải kết quả test chạy trên dự án. Nó giúp reviewer phân biệt bằng chứng có đủ hai requests và đảo response với một bài test “SearchTest PASSED” không nêu lịch sự kiện.

### 15.5. Quyết định khi một lớp fail

- R1 ghi đè R2: **FAIL**; sửa generation/query guard.
- R2 không trả N02/N03 với fixture không đổi: **FAIL search data**; sửa filter/service.
- State đúng nhưng Compose hiện N01/N04: **FAIL UI**; sửa mapping.
- Account mới thấy dữ liệu account cũ: **P0 privacy**, chặn release.
- R1 lỗi muộn làm màn R2 hiện error: **FAIL current-query state**.
- Test chưa phát đủ hai request: **INVALID TEST SETUP**, không gọi PASS.
- Đã có tất cả bằng chứng: chấp nhận **màn tìm kiếm** theo phạm vi test, rồi tiếp tục các gate toàn ứng dụng khác.


## 16. Bài thực hành: ép phản hồi “họp” thắng “kế”

### Quy ước chung

Ứng dụng dùng đúng `NotebookFixture` ở mục 2. Dữ liệu không đổi trừ khi mỗi bài ghi rõ:

~~~text
search("kế")  -> [N01,N04]
search("họp") -> [N02,N03]
search("xyz") -> []
search("")    -> []
canonicalQuery = NFC + trim + lowercase(Locale.ROOT).
Không bỏ dấu tiếng Việt.
Debounce = 250ms.
Khi query thay đổi, UI xóa kết quả cũ ngay.
~~~

**Các phần A–H độc lập**, ngoại trừ timeline trong mỗi phần. Không lấy callback/ACK/Room edit hoặc account switch của một phần áp dụng sang phần khác. Các mốc dùng **đồng hồ ảo**, không dựa vào network thật.

### Phần A — xác nhận tập dữ liệu

| ID | Tiêu đề | Snippet |
| --- | --- | --- |
| N01 | Kế hoạch ôn Kotlin | Viết bài tập Compose |
| N02 | Biên bản họp nhóm | Quyết định giao diện sổ tay |
| N03 | Lịch họp sprint | Thứ sáu, phòng B2 |
| N04 | Kế hoạch phát hành | Kiểm tra AAB và Play |
| N05 | Nhật ký đọc sách | Ghi chú StateFlow |

Câu hỏi:

1. `search("kế")` trả những IDs nào và theo thứ tự nào?
2. `search("họp")` trả những IDs nào và theo thứ tự nào?
3. `canonicalQuery(" HỌP ")` có giá trị gì?
4. “hop” có tự khớp “họp” theo policy bài không?
5. Vì sao `results.size==2` là assertion yếu? Đề xuất assertion mạnh hơn.
6. Query “xyz” trả thành công danh sách rỗng thì UI hiển thị thông điệp gì, có còn loading không?

### Phần B — đảo hai phản hồi có kiểm soát

~~~text
t=0ms:   onQueryChanged("kế").
t=250ms: flush scheduler, service đã nhận R1(g1,"kế").
t=300ms: onQueryChanged("họp").
t=550ms: flush scheduler, service đã nhận R2(g2,"họp").
t=600ms: fake deliver R2 success [N02,N03].
t=900ms: fake deliver R1 success [N01,N04],
         mặc dù cancel(R1) đã được yêu cầu ở t=300ms.
~~~

1. Có bao nhiêu requests được gửi thật?
2. Ở t=300ms, state có query, results, loading và generation nào?
3. Ở t=600ms, state cần là gì?
4. Ở t=900ms, R1 có quyền ghi UI không và state cuối là gì?
5. Nếu mọi callback đều được commit không guard, UI cuối có thể là gì?
6. Nếu R1 trả **failure** lúc t900 thay vì success, error cuối đúng là gì?
7. Vì sao chỉ gọi `cancel(R1)` không đủ kết luận test PASS?

### Phần C — debounce không phải đảo phản hồi

Timeline **độc lập**:

~~~text
t=0ms:   onQueryChanged("k").
t=100ms: onQueryChanged("kế").
t=200ms: onQueryChanged("họp").
t=449ms: test đếm các requests đã gửi.
t=450ms: flush scheduler ở mốc hết debounce.
~~~

1. Đến t449ms, có bao nhiêu requests đã phát?
2. Lúc t450ms, service nhận query nào?
3. “k” và “kế” có response để đảo không?
4. Có thể dùng test C thay test B không? Vì sao?
5. Muốn test B thật, phải làm gì trước khi nhập “họp”?

### Phần D — nhận diện giải pháp đúng

Xét năm đề xuất độc lập:

- **D1:** Chỉ dùng debounce 250ms, không guard.
- **D2:** Chỉ gọi `cancel()` cho request cũ.
- **D3:** Callback chỉ so `callback.query == currentQuery`.
- **D4:** Mọi response được `append` vào list nếu không duplicate IDs.
- **D5:** Tăng generation ngay khi input đổi; clear UI; cancel best-effort; chỉ commit nếu generation và canonical query khớp.

Câu hỏi:

1. Cách nào bảo vệ tình huống B ngay cả khi fake trả R1 sau cancel?
2. Nêu một counterexample cho từng D1–D4.
3. Vì sao D5 kiểm tra **cả** generation và canonical query?
4. Có nên bỏ cancellation khi đã có generation guard không? Vì sao?


### Phần E — cùng query quay lại và đổi account

**E1: ba generations, dữ liệu có version khác nhau**

~~~text
g1 search("kế")  -> R1, response sẽ chứa snippet "v-old".
g2 search("họp") -> R2.
g3 search("kế")  -> R3, response chứa snippet "v-new".

R3 trả trước và UI nhận N01,N04 với snippet v-new.
R1 trả MUỘN với N01,N04 và snippet v-old.
R2 cũng có thể trả muộn.
~~~

Câu hỏi:

1. Nếu chỉ so query string, callback R1 có thể được chấp nhận không?
2. Cần kiểm tra điều kiện nào để từ chối R1 và R2?
3. UI cuối thuộc generation nào, query gì và snippet version nào?

**E2: account/session thay đổi, ca độc lập**

~~~text
Account-A có hai note N02,N03.
R1 search("họp") của account-A đang chờ.
User logout account-A rồi login account-B.
R1 trả [N02,N03] của account-A.
~~~

4. Nếu ô query vẫn là “họp” trong account-B, chỉ so query/generation cũ có đủ an toàn không?
5. Những identity/state nào phải invalidate và filter đúng khi đổi account?
6. ViewModel tham chiếu mục 7 có tự triển khai session handling đầy đủ chưa?

### Phần F — Room Flow và ghi chú đổi nội dung thật

**F1:** Tìm “họp” khi Room có đủ năm notes cố định, `searchText` đã normalize và SQL account filter đúng.

**F2 — ca độc lập:** Sau khi “họp” hiện N02/N03, một edit hợp lệ thay `N03.title` bằng **“Lịch phát hành sprint”**, snippet vẫn **“Thứ sáu, phòng B2”**; transaction đồng thời cập nhật `searchText`.

1. Kết quả F1 là gì?
2. Sau edit F2, nếu Room query reactive đúng, kết quả “họp” là gì?
3. Mất N03 khỏi results có chứng minh stale response race không?
4. `flatMapLatest` giúp điều gì với các query `Flow`?
5. Vì sao `combine(rawQuery, replies)` cần thiết nếu debounce chưa phát query mới?
6. Nếu user tìm literal `%` mà không dùng `escapeForSqlLike`, có thể xảy ra gì?

### Phần G — stale error, current error và current empty

Ba ca **độc lập**:

~~~text
G1:
  R1("kế") sent; R2("họp") sent.
  R2 success [N02,N03].
  R1 failure(HTTP 500) arrives late.

G2:
  R1("họp") sent.
  R1 failure(HTTP 500), no newer query.

G3:
  R1("xyz") sent.
  R1 success([]).
~~~

1. G1: results/error/loading cuối như thế nào?
2. G2: results/error/loading cuối như thế nào?
3. Bấm Retry sau G2 nên tạo generation mới hay dùng generation cũ?
4. G3: tại sao “Không có ghi chú” khác với “Đang tìm…”?
5. Một implementation chỉ guard success, không guard failure, bị lỗi ở ca nào?

### Phần H — fast PR gate và kế hoạch hồi quy

Các chi phí là **số giả lập**, không phải benchmark:

| Test | Mục đích | Chi phí |
| --- | --- | ---: |
| **H1** | Search fixture + Unicode | 2 phút |
| **H2** | R2→R1 deterministic race | 3 phút |
| **H3** | Stale error/empty/clear | 2 phút |
| **H4** | Room account/DAO/Flow | 4 phút |
| **H5** | Compose UI semantics/rows | 5 phút |
| **H6** | Account-switch privacy | 4 phút |
| **H7** | Device offline/keyboard/lifecycle | 8 phút |

Ngân sách fast gate = **15 phút**.

1. Tính thời gian của `H1+H2+H3+H4+H6`.
2. Tính thời gian của `H1+H2+H3+H5` và số phút còn lại.
3. Nhóm nào đủ để tuyên bố **mọi** điều kiện release đã được xác minh?
4. Nếu H2 không phát request “kế” nhưng vẫn báo pass, phải xử lý sao?
5. Nếu H2 pass nhưng H6 phát hiện ghi chú account-A hiển thị dưới account-B, release decision là gì?
6. Tự đề xuất **ít nhất 12 test cases** theo mẫu:

~~~text
Test ID:
Given (query, fixture, account):
When (request order, response order, cancellation, edits):
Then (exact IDs, query/resultQuery, loading/error):
Layer (unit/ViewModel/Room/Compose/device):
Fault caught (deliberately broken implementation):
Priority:
~~~

Phải có: R2→R1, thứ tự bình thường, lỗi cũ, clear query, debounce, query lặp, current error/empty, Room update, account switch và Compose UI render. Không dùng “trông đúng” hoặc chỉ `results.size=2` làm oracle.


## 17. Đáp án và cách tự đối chiếu

### Đáp án A — kết quả tìm kiếm

**A1.** `search("kế")` trả **`[N01,N04]`**, theo thứ tự của fixture.

**A2.** `search("họp")` trả **`[N02,N03]`**. Đây là oracle phải giữ trong bài chính.

**A3.** `canonicalQuery(" HỌP ")` là **`"họp"`**: trim bỏ hai phía, lowercase, NFC.

**A4.** Không. Quy ước không bỏ dấu, nên “hop” không tự tương đương “họp”. Muốn hỗ trợ phải thiết kế accent folding/index và test riêng.

**A5.** Hai response “kế” và “họp” đều có 2 records; `size==2` sẽ pass cả khi stale results thay đúng results. Cần assert ít nhất:

~~~text
query == "họp"
resultsForQuery == "họp"
results.map { it.id } == ["N02","N03"]
no N01, no N04, no N05
~~~

**A6.** `search("xyz")` success([]) nên UI **“Không có ghi chú phù hợp”**, `isLoading=false`, `resultsForQuery="xyz"`, `results=[]`. Trong lúc còn loading thì chưa thể kết luận không có kết quả.

### Đáp án B — lịch đảo phản hồi

**B1.** Có **hai requests thật**: R1 gửi ở t250ms, R2 ở t550ms.

**B2.** Ngay tại t300ms khi người dùng nhập “họp”:

~~~text
query="họp"
results=[]
resultsForQuery=null
isLoading=true
errorMessage=null
generation=g2
R1.cancelRequested=true
~~~

**B3.** Sau response R2 tại t600ms:

~~~text
query="họp"
results=[N02,N03]
resultsForQuery="họp"
isLoading=false
errorMessage=null
generation=g2
~~~

**B4.** R1(g1) đến lúc t900, check `g1 != g2` → **discard callback**, không cập nhật state. State cuối **vẫn nguyên như B3**: chỉ N02/N03, query “họp”.

**B5.** Nếu callback nào cũng ghi đè chung `results`, cuối có thể là **`[N01,N04]`**. Nếu implementation còn append, có thể thành `[N02,N03,N01,N04]`. Cả hai sai.

**B6.** Nếu R1 trả lỗi muộn, `errorMessage` cuối **vẫn null**, N02/N03 vẫn hiển thị; lỗi thuộc request không còn hiện hành.

**B7.** `cancel(R1)` có thể không ngăn callback đã queued; fake cố tình gọi sau cancel. Vì vậy phải xác nhận **generation guard** bảo vệ state sau callback thực sự.

### Đáp án C — debounce không phải race test

**C1.** Đến t449ms, **0 requests** đã phát; các debounce trước bị hủy.

**C2.** Tại t450ms, chỉ một request `"họp"` được gửi vì input cuối xảy ra ở t200ms và 250ms chờ kết thúc ở t450ms.

**C3.** Không có request “k” hoặc “kế” được gửi nên **không có response của chúng** để đảo.

**C4.** Không dùng C thay B. C kiểm tra **giảm số request trước khi gửi**; B kiểm tra **response của request đã gửi** dù được cancel.

**C5.** Phải cho request “kế” vượt debounce, xác nhận fake.requests[0].query==`"kế"`, **sau đó** mới nhập “họp” và cho R2 được gửi.

### Đáp án D — đánh giá giải pháp

**D1.** Debounce không bảo vệ R1 **đã được gửi** ở t250ms khi người dùng thay query ở t300ms. R1 vẫn có thể về sau R2.

**D2.** `cancel()` là best-effort; fake vẫn invoke callback R1 dù cancelRequested=true. Nếu không guard, callback R1 ghi đè.

**D3.** Query string-only fail trong vòng `"kế" g1 → "họp" g2 → "kế" g3`. Callback g1 mang query `"kế"` vẫn bằng current query ở g3 nhưng thuộc yêu cầu **cũ** và có thể chứa dữ liệu cũ.

**D4.** Append response R2+R1 tạo `[N02,N03,N01,N04]` dù không có duplicate IDs. Đây là các kết quả thuộc **hai query khác nhau**.

**D5.** Là giải pháp phù hợp nhất trong các lựa chọn: clear UI, cancellation để tiết kiệm công việc, check generation để loại request cũ, check canonical query để giữ metadata đúng. Cần thêm **session/account guard** khi app cho phép đổi account trong lúc request đang chạy.

**D6.** Không bỏ cancellation: generation guard giữ UI đúng nhưng R1 vẫn có thể tốn HTTP/CPU/data nếu service không hủy. Cần cả **tính đúng** và **tài nguyên**, không chọn một bỏ một.

### Đáp án E — generation lặp và session

**E1.** Có. Khi g3 đang là “kế”, R1(g1) cũng mang query “kế”, nên query-only guard **cho R1 qua** nếu không kiểm tra generation.

**E2.** g1 và g2 đều bị từ chối khi current=g3. Điều kiện tối thiểu: `responseGeneration == currentGeneration` **và** canonical query của response trùng query hiện hành. Nếu có account/session, phải kiểm tra thêm identity đó.

**E3.** UI cuối thuộc **g3**, `query="kế"` và dữ liệu **v-new**. R1(v-old) đến muộn không được thay snippet; R2 “họp” muộn cũng bị loại.

**E4.** Không. Đổi account từ A sang B là một **lần thay đổi quyền sở hữu dữ liệu**, dù chuỗi query có thể không đổi. Query/generation từ input cũ chưa chắc đã phản ánh session mới nếu session change không làm tăng token.

**E5.** Phải invalidate các request cũ và clear UI khi logout/login, dùng account/session ID đúng trong Repository/DAO/service request, kiểm tra callback có thuộc session hiện hành và tránh cache dùng chung sai account. Không gửi mutation của A bằng token B; nguyên tắc này áp dụng cả WorkManager ngoài search.

**E6.** **Chưa.** `NotebookSearchViewModel` mục 7 được viết cho **một service đã được scope vào một account ổn định**. Với multi-account phải thêm cơ chế account/session generation, input event onAccountChanged hoặc tạo ViewModel/service instance theo session scope; không coi ví dụ một tài khoản là implementation đầy đủ quyền riêng tư.

### Đáp án F — Room Flow

**F1.** Kết quả đúng của search “họp” là **N02,N03**.

**F2.** Sau khi đổi N03.title thành “Lịch phát hành sprint” và body vẫn “Thứ sáu, phòng B2”, N03 không còn chuỗi “họp”. Kết quả cập nhật hợp lệ chỉ còn **N02**.

**F3.** Không. Đây là **note thực đã đổi**, Room Flow phát result mới đúng query; không phải phản hồi request cũ R1 ghi đè R2.

**F4.** `flatMapLatest` hủy collection của query cũ khi debounced query đổi, hạn chế việc các luồng Room Flow cũ phát tiếp vào pipeline hiện hành.

**F5.** Trong khoảng chờ debounce, kết quả của query cũ vẫn có thể nằm trong latest reply. `combine(rawQuery, replies)` so reply query với raw input mới; khi không khớp thì **chỉ hiển thị loading/empty** thay vì list cũ dưới ô text mới.

**F6.** Trong SQLite `LIKE`, `%` là wildcard khớp nhiều ký tự, `_` khớp một ký tự. Nếu không escape chúng, query literal có thể match nhiều note ngoài ý định. Dùng SQL bound parameter + `ESCAPE` với escape function phù hợp.

### Đáp án G — lỗi cũ, lỗi mới, empty result

**G1.** Cuối cùng `results=[N02,N03]`, `resultsForQuery="họp"`, `errorMessage=null`, `isLoading=false`. Lỗi 500 của R1 đến muộn phải **bị loại**.

**G2.** Đây là lỗi request **hiện hành**, nên `results=[]`, `resultsForQuery=null`, `errorMessage` chứa thông báo thử lại phù hợp, `isLoading=false`.

**G3.** Bấm Retry tạo **generation mới** (hoặc request identity mới tương đương), clear lỗi cũ, gửi lại query “họp” để callback cũ không thể được hiểu là response của lần Retry.

**G4.** G3 success([]) là **đã hoàn thành tìm và không có note**. Loading có nghĩa **đang chờ kết quả**; UI không nên báo “không có” trước khi request hiện hành thành công và trả rỗng.

**G5.** Implementation chỉ guard success nhưng không guard failure sẽ sai ở **G1**: lỗi R1 cũ đè thông tin của R2 mới.

### Đáp án H — ngân sách và test plan

**H1.** `2+3+2+4+4=15 phút`, còn **0 phút** trong budget fast gate đã cho (chưa tính overhead build/CI).

**H2.** `2+3+2+5=12 phút`, còn **3 phút**.

**H3.** **Không nhóm nào** đủ tuyên bố mọi điều kiện phát hành: nhóm 15 phút thiếu Compose UI/device checks; nhóm 12 phút thiếu Room/account privacy checks. Có thể phân bổ tests sang pipeline chạy song song hoặc release/nightly, nhưng không **bỏ P0 account privacy** chỉ vì fast PR budget.

**H4.** Nếu H2 chưa gửi “kế”, test **INVALID SETUP** chứ không PASS: phải điều khiển scheduler để phát R1, assert request count=2, sau đó deliver R2→R1.

**H5.** **BLOCK RELEASE** khi H6 phát hiện note A hiện trong account B (P0 privacy), dù H2 pass.

**H6.** Mười hai test cases mẫu:

| ID | Given/When | Then/Oracle | Layer |
| --- | --- | --- | --- |
| **H01** | Query “kế”, fixture cố định | N01,N04, resultQuery “kế” | Pure/Repository |
| **H02** | Query “họp”, fixture cố định | **N02,N03**, resultQuery “họp” | Pure/Repository |
| **H03** | R1 “kế”→R2 “họp”, R1 trước R2 | Sau R2 chỉ N02,N03 | ViewModel |
| **H04** | R1 “kế”→R2 “họp”, **R2 trước R1** | Sau cả hai vẫn N02,N03 | **ViewModel/P1** |
| **H05** | R2 success, R1 error cũ | N02,N03; error null | ViewModel |
| **H06** | R1 đã gửi, xóa input, R1 đến | [] và query rỗng | ViewModel |
| **H07** | Gõ liên tục trong debounce | Một request cuối được gửi | ViewModel |
| **H08** | Query g1=g3 “kế”, g1 data cũ | G3 data mới thắng | ViewModel |
| **H09** | Request hiện hành lỗi | Error/Retry, loading false | ViewModel |
| **H10** | Request “xyz” trả empty | Empty message, không loading | ViewModel/Compose |
| **H11** | Room edit N03 bỏ “họp” | Live results chỉ N02 | Room/Repository |
| **H12** | Logout A→login B khi callback A pending | Không note A, clear old state | **Auth/Privacy P0** |
| **H13** | Render “họp” trên Compose, fake R2→R1 | Có row tags N02,N03, không N01/N04 | Compose/device |

Bảng đưa **13 test** để đủ cả yêu cầu Compose. Khi triển khai, mỗi test cần thêm **fixture version, event order, cancellation flag, expected loading/error, priority, và test runtime**. Riêng H04 phải assert **hai checkpoints**: sau R2 và sau R1 đến muộn.


## 18. Checklist nghiệm thu capstone tìm kiếm

### 18.1. Trước khi đảo thứ tự response

- [ ] Fixture đúng N01–N05, không dùng dữ liệu người dùng thật.
- [ ] `search("kế")` trả **N01,N04**.
- [ ] `search("họp")` trả **N02,N03**.
- [ ] Không note nào vô tình chứa cả hai keywords trong fixture chính.
- [ ] Chuẩn hóa NFC/trim/lowercase rõ, không ngầm bỏ dấu.
- [ ] Kết quả có thứ tự/identity ổn định, không chỉ assert row count.
- [ ] UI state gồm query/results/resultsForQuery/loading/error.
- [ ] Request mới có generation khác request cũ.
- [ ] Logic tìm đúng data và logic nhận response được test riêng.
- [ ] Không log raw note/query người dùng thật vào CI artifacts.

### 18.2. Khi chạy SRCH-04

- [ ] `onQueryChanged("kế")` được gọi.
- [ ] Sau debounce fake thực sự nhận request R1.
- [ ] `onQueryChanged("họp")` được gọi khi R1 đang chờ.
- [ ] R1 được yêu cầu `cancel()` best-effort.
- [ ] Sau debounce lần hai fake thực sự nhận R2.
- [ ] Thứ tự request là `["kế","họp"]`.
- [ ] Fake trả **R2 trước**: result IDs `[N02,N03]`.
- [ ] State ngay sau R2: `query="họp"`, `resultsForQuery="họp"`, loading=false, error=null.
- [ ] Fake trả **R1 sau**, dù R1 đã nhận cancel.
- [ ] State sau R1 **không đổi**, không N01/N04/N05.
- [ ] Lỗi/empty response cũ không được ghi lên UI mới.
- [ ] Test `advanceTimeBy` và `runCurrent` ở đúng mốc.
- [ ] Không dùng `Thread.sleep` hoặc network thật để chọn response order.
- [ ] Có negative control/broken ViewModel để chứng minh test bắt bug khi cần.
- [ ] Chạy trên CI vẫn cho kết quả deterministic.

### 18.3. Khi nối Compose, Room và offline-first

- [ ] Compose TextField hiển thị query thực người dùng vừa nhập.
- [ ] Khi query đổi, xóa results/error **ngay**, không chờ debounce.
- [ ] UI collect đúng ViewModel `StateFlow` theo lifecycle.
- [ ] Row `LazyColumn` key theo note ID, không phải index.
- [ ] Empty-state chỉ hiện khi current request success([]).
- [ ] Current error có Retry; old error bị bỏ.
- [ ] ViewModel không append kết quả của query khác.
- [ ] Room DAO filter account và sử dụng bound SQL parameters.
- [ ] Search index chuẩn hóa; schema migration/backfill và update cùng note khi cần.
- [ ] Wildcard trong SQL `LIKE` được escape nếu tìm literal.
- [ ] `flatMapLatest` chặn collectors thuộc query cũ.
- [ ] `combine(rawQuery, replies)` che reply cũ trong thời gian debounce.
- [ ] Room update thật có thể thay kết quả hợp lệ; test data race được giữ cố định.
- [ ] Remote search summary không `@Upsert` full Room entity gây mất local edits.
- [ ] WorkManager không được enqueue mỗi lần gõ ký tự.
- [ ] Account/logout invalidates pending request, cache và UI theo session scope.
- [ ] Không note account A nào hiển thị cho account B.

### 18.4. Trước khi kết luận nghiệm thu

- [ ] SRCH-04 **đã chạy**; debounce-only test không thay thế nó.
- [ ] Stale failure, stale empty, clear query, repeated query đã được test.
- [ ] Current empty/error và Retry đã được test.
- [ ] Có test Unicode tiếng Việt, wildcard và account filtering.
- [ ] Compose UI smoke nhận đúng row N02/N03.
- [ ] Device test kiểm tra keyboard/focus/lifecycle khi phạm vi yêu cầu.
- [ ] Không đánh đồng ViewModel test pass với toàn bộ Room/Play release pass.
- [ ] Report ghi request order, response order, cancellation và state sau hai callbacks.
- [ ] Không gửi raw query/titles/account secrets trong analytics.
- [ ] Người review hiểu **cancellation không thay quyền commit response**.
- [ ] Mọi P0 privacy/data isolation đều đã được xử lý.
- [ ] Chỉ nói “đã kiểm thử” khi thực sự chạy được tests tương ứng.

### 18.5. Mẫu báo cáo PR

~~~text
Test: SRCH-04 / NotebookCapstone
Fixture: N01..N05, account-A, immutable
Normalization: NFC + lowercase, accent preserved
Debounce: 250ms virtual
Request order: R1("kế") -> R2("họp")
Cancel: R1.cancelRequested=true
Response order: R2([N02,N03]) -> R1([N01,N04])
After R2: query=họp, IDs=N02,N03, loading=false
After R1: query=họp, IDs=N02,N03, loading=false
resultsForQuery: họp
Stale error test: PASS/FAIL/NOT RUN
Room/Compose integration: PASS/FAIL/NOT RUN
Session/privacy test: PASS/FAIL/NOT RUN
Decision: PASS/FAIL/INCOMPLETE
Reviewer: ...
~~~

Chỉ ghi “hai kết quả hiện trên màn” là **bằng chứng yếu** vì query “kế” và query “họp” đều có hai note trong fixture.


## 19. Tổng kết và tài liệu tham khảo

### 19.1. Quyết định cho mỗi callback search

~~~mermaid
flowchart TD
    A["User input changed"] --> B["Increment generation"]
    B --> C["Clear results/error, show loading"]
    C --> D["Cancel debounce + old in-flight request"]
    D --> E{"Canonical query rỗng?"}
    E -->|"Có"| F["Hiển thị prompt, không gửi request"]
    E -->|"Không"| G["Debounce, gửi request với token"]
    G --> H["Callback success/error/empty"]
    H --> I{"Token == current generation?"}
    I -->|"Không"| J["DISCARD stale callback"]
    I -->|"Có"| K{"Query + account/session khớp?"}
    K -->|"Không"| J
    K -->|"Có"| L["Commit current SearchUiState"]
    L --> M["Compose render rows/empty/error hiện hành"]
~~~

**Lưu ý:** ViewModel callback ở mục 7 giả định account/session không đổi trong vòng đời của instance. Nếu ứng dụng có multi-account, phải mở rộng token/session key và invalidate mọi request khi user logout/login như mục 17/E.

### 19.2. Mười hai nguyên tắc cần nhớ

1. **Truy vấn cuối là “họp”**, nên kết quả cuối của fixture không đổi là **N02 và N03**.
2. **R1 được gửi trước R2**, nhưng **response R2 trả trước R1**; đó mới là đảo phản hồi.
3. **Debounce chỉ giảm request chưa gửi**, không chứng minh callback của R1 bị chặn.
4. **Cancel là best-effort**; fake cho callback vẫn tới sau khi đã gọi cancel.
5. **Generation guard quyết định quyền ghi state**, không phụ thuộc callback hoàn thành sớm hay muộn.
6. **Check cả query** để giữ metadata đúng; check thêm account/session khi hỗ trợ nhiều tài khoản.
7. **Clear kết quả ngay khi input đổi**, không giữ N01/N04 trong khi ô nhập đang ghi “họp”.
8. **Assert IDs và resultsForQuery**, không chỉ số row bằng hai.
9. **Phải assert sau R2 và sau R1 đến muộn**; chỉ checkpoint đầu có thể tạo test xanh giả.
10. **Room Flow/`flatMapLatest`/`combine`** giải quyết reactive local search theo query hiện tại, nhưng không thay idempotency và account filtering của tầng dữ liệu.
11. **Search không được ghi đè Room source of truth** hoặc mất note/outbox khi phản hồi cũ tới.
12. **Unit test, Compose test, Room integration và device smoke bổ sung nhau**, không thay thế.

### 19.3. Nguồn chính thức và chuyên sâu

1. [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow) — state hiện hành, hot flows và UI.
2. [Android Developers — UI state production](https://developer.android.com/topic/architecture/ui-layer/state-production) — ViewModel, state holders và unidirectional flow.
3. [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer) — tổ chức state/events trong ứng dụng Android.
4. [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state) — snapshot state, recomposition và side effects.
5. [Android Developers — Compose and other libraries](https://developer.android.com/develop/ui/compose/libraries) — `collectAsStateWithLifecycle`.
6. [Android Developers — Testing Kotlin coroutines](https://developer.android.com/kotlin/coroutines/test) — `runTest`, virtual time và test dispatcher.
7. [kotlinx.coroutines — flatMapLatest API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/flat-map-latest.html) — hủy collection trước khi query đổi.
8. [kotlinx.coroutines — debounce API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/debounce.html) — giới hạn emission khi input liên tục.
9. [kotlinx.coroutines — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html) — cooperative cancellation và cleanup.
10. [Android Developers — Compose UI testing](https://developer.android.com/develop/ui/compose/testing) — semantics, test tags và assertions.
11. [Android Developers — Compose testing cheatsheet](https://developer.android.com/develop/ui/compose/testing/testing-cheatsheet) — các API test UI phổ biến.
12. [Android Developers — Access data using Room DAOs](https://developer.android.com/training/data-storage/room/accessing-data) — `@Query`, bound parameters và Flow.
13. [Android Developers — Room overview](https://developer.android.com/training/data-storage/room) — local persistence.
14. [Android Developers — Full-text search in Room](https://developer.android.com/training/data-storage/room/defining-data#fts) — indexing khi cần scale.
15. [SQLite — LIKE operator](https://www.sqlite.org/lang_expr.html#the_like_glob_regexp_match_and_extract_operators) — wildcard, ESCAPE và Unicode limitations.
16. [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — Room source of truth và sync.
17. [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — công việc nền, khác request tìm kiếm tương tác.
18. [Android Developers — App architecture](https://developer.android.com/topic/architecture) — UI/Data layers, ViewModel/Repository.
19. [Android Developers — Compose performance best practices](https://developer.android.com/develop/ui/compose/performance/bestpractices) — tránh side effects/recomposition tốn kém.
20. [Android Developers — App testing](https://developer.android.com/training/testing) — unit, integration và instrumented tests.

### 19.4. Phạm vi ví dụ và STEP 4

- Mã N01–N05, hai từ “kế”/“họp”, mốc 250/550/600/900 ms, callback success/error và tất cả dữ liệu khác là **fixture giáo dục**, không phải dữ liệu của người dùng thật.
- Snippets Kotlin, Compose, Room DAO và test cần được đặt đúng package/source set, với dependencies AndroidX lifecycle, Room, Compose, coroutines-test và JUnit phù hợp. Đây không phải một Android project hoàn chỉnh có thể chạy trực tiếp từ file Markdown.
- `ManualNoteSearchService` là fake để **cố tình gửi callback sau cancel**, không phải networking implementation production.
- ViewModel callback mẫu chỉ giả định **một account/session ổn định**. Multi-account cần thêm session-aware cancellation/filter/guard và kiểm thử quyền riêng tư.
- Khi Room thực sự cập nhật nội dung ghi chú, kết quả của query hiện tại có thể đổi hợp lệ; yêu cầu cố định **N02/N03** áp dụng trong phép thử đảo response với fixture bất biến.
- **Chưa chạy Gradle, JVM unit test, instrumentation/device test, network thật hoặc Content QA chuyên môn ở STEP 6.** Đây là tài liệu **STEP 4**. Chỉ cập nhật field `status` trong YAML được giao **sau khi full Markdown readback PASS**.
