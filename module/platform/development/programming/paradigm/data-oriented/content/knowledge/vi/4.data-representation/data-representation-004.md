# Sealed type và biểu diễn dữ liệu có nhiều biến thể

Trong **DATA_ORIENTED_PROGRAMMING**, thiết kế dữ liệu tốt giúp người đọc biết **một giá trị có thể mang những dạng nào**, mỗi dạng chứa thông tin gì và chương trình phải xử lý ra sao. Khi cùng một khái niệm nghiệp vụ có nhiều trường hợp loại trừ nhau, **sealed type** (kiểu có tập biến thể được giới hạn) là một cách diễn đạt hữu ích. Thay vì tạo một cấu trúc chứa nhiều trường tùy chọn rồi suy đoán trạng thái hợp lệ, ta biểu diễn rõ từng biến thể và viết các phép biến đổi xử lý chúng.

Bài học thuộc chương **Biểu diễn dữ liệu**, đặt sealed type trong mục tiêu rộng hơn của lập trình lấy dữ liệu làm trung tâm: hợp đồng dữ liệu rõ ràng, giảm trạng thái biến đổi, tách xử lý khỏi dữ liệu. Phần cuối xem xét chi phí biểu diễn trên bộ nhớ, tính cục bộ, xử lý theo lô, ECS và SIMD khi yêu cầu hiệu năng tăng lên.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

- Nhận biết bài toán có nhiều **biến thể loại trừ nhau** và lý do kiểu chứa hàng loạt trường `null` dễ tạo ra trạng thái không hợp lệ.
- Giải thích sealed type như một **kiểu tổng** (*sum type*) và phân biệt nó với **kiểu tích** (*product type*), `enum` hoặc kiểu có trường tùy chọn.
- Viết một mô hình sealed type trong Kotlin, dùng `when` để xử lý đủ biến thể mà không cần nhánh `else` che giấu thiếu sót.
- Dùng *discriminated union* trong TypeScript để áp dụng cùng ý tưởng, đồng thời hiểu giới hạn của kiểm tra kiểu khi nhận dữ liệu bên ngoài.
- Lựa chọn ranh giới mô-đun, cách kiểm thử và cách biểu diễn dữ liệu phù hợp với bài toán cũng như yêu cầu hiệu năng.

## 2. Vấn đề: một bản ghi có quá nhiều trạng thái ngầm

Giả sử hệ thống nhập danh mục sản phẩm từ CSV. Mỗi dòng sau xử lý chỉ có thể rơi vào **một** trong ba tình huống:

1. **Được chấp nhận:** có mã sản phẩm và số lượng hợp lệ.
2. **Bị từ chối:** dữ liệu sai, kèm nguyên nhân để báo cho người dùng.
3. **Bỏ qua:** dòng trống, không được tính là lỗi.

Một cách biểu diễn thiếu chặt chẽ là:

```kotlin
data class RowResultLoose(
    val status: String,
    val sku: String?,
    val quantity: Int?,
    val errorMessage: String?
)
```

Kiểu trên cho phép tạo ra các giá trị khó hiểu hoặc mâu thuẫn:

```kotlin
RowResultLoose("accepted", null, null, "Sai số lượng")
RowResultLoose("rejected", "SKU-01", 3, null)
RowResultLoose("mystery", null, null, null)
```

Mọi trường hợp đều hợp lệ về **kiểu tĩnh** nhưng không phù hợp với hợp đồng nghiệp vụ. Mỗi hàm tiêu thụ dữ liệu lại phải kiểm tra `status`, đoán trường nào có thể `null` và tự quyết định khi gặp giá trị không xác định. Nếu một hàm quên kiểm tra, lỗi có thể xuất hiện rất xa nơi dữ liệu được tạo.

Thiết kế tốt hơn là để cấu trúc dữ liệu tự nói rằng *dòng được chấp nhận bắt buộc có `item`; dòng bị từ chối bắt buộc có `reason`; dòng trống không cần mang các thông tin ấy*. Đây là cách làm giảm **trạng thái không hợp lệ có thể biểu diễn được**, chứ không chỉ là đổi tên các trường.

## 3. Cách hiểu: kiểu tích và kiểu tổng

**Kiểu tích (product type)** kết hợp nhiều giá trị cùng tồn tại. Ví dụ `ImportedItem` gồm `sku` **và** `quantity`:

```text
ImportedItem = Sku × Quantity
```

**Kiểu tổng (sum type)** cho phép một giá trị thuộc **một trong nhiều biến thể**:

```text
RowOutcome = Accepted(ImportedItem)
           | Rejected(RejectReason)
           | Ignored
```

Nếu mỗi kết quả còn có số dòng, ta gắn `lineNo` vào từng biến thể. Một `RowOutcome` tại thời điểm xử lý sẽ là `Accepted`, `Rejected` **hoặc** `Ignored`; không phải cả ba đồng thời. Dấu `|` ở đây chỉ sự lựa chọn giữa các dạng dữ liệu, không phải toán tử bit.

Trong một **sealed hierarchy**, tập các lớp triển khai trực tiếp được kiểm soát trong phạm vi mà ngôn ngữ quy định. Trình biên dịch vì thế có thể hỗ trợ **phân tích tính đầy đủ** (*exhaustiveness checking*): đã xử lý mọi dạng dữ liệu được phép hay chưa. Kotlin có từ khóa `sealed` trực tiếp; Java hỗ trợ `sealed class/interface` và danh sách `permits`; TypeScript dùng *union* với trường phân biệt (*discriminant*) để đạt tác dụng tương tự tại thời điểm kiểm tra kiểu, dù không có từ khóa `sealed` cho union.

| Cách mô hình | Phù hợp khi | Hạn chế cần nhớ |
| --- | --- | --- |
| Một `data class` nhiều trường nullable | Một vài thông tin thực sự có thể vắng mặt độc lập | Dễ cho phép tổ hợp trạng thái trái quy tắc nếu các trường thực chất phụ thuộc nhau |
| `enum` | Chỉ cần một tập nhãn hoặc một số thuộc tính chung đơn giản | Khó diễn tả mỗi trường hợp bắt buộc có **cấu trúc dữ liệu khác nhau** |
| Sealed type / tagged union | Có tập trường hợp nghiệp vụ hữu hạn, mỗi trường hợp có dữ liệu riêng | Thêm biến thể sẽ ảnh hưởng các nơi xử lý đầy đủ; cần quản lý phiên bản dữ liệu qua ranh giới hệ thống |
| Giao diện mở cho plugin | Bên ngoài cần bổ sung triển khai độc lập | Không thể luôn liệt kê toàn bộ biến thể tại thời điểm biên dịch |

`sealed` không tự bảo đảm mọi quy tắc miền: chẳng hạn `quantity: Int` vẫn có thể là số âm. Nó chỉ giúp ràng buộc **hình dạng và mối quan hệ giữa các trường theo từng biến thể**. Những bất biến nằm bên trong một biến thể vẫn cần xác thực hoặc một hàm tạo có kiểm soát.

## 4. Ví dụ Kotlin: kết quả xử lý từng dòng CSV

Chúng ta tách **biểu diễn dữ liệu** khỏi **phép biến đổi**. Hàm `parseLine` chỉ nhận các chuỗi đã đọc từ một dòng CSV, kiểm tra chúng và trả về một giá trị thuộc kiểu `RowOutcome`. Hàm này không tự mở tệp, gửi HTTP hay ghi vào cơ sở dữ liệu.

### 4.1. Khai báo các biến thể và dữ liệu đi kèm

Ví dụ sau sử dụng Kotlin 1.9+ để có `data object`:

```kotlin
data class ImportedItem(
    val sku: String,
    val quantity: Int
)

sealed interface RejectReason {
    data object MissingSku : RejectReason
    data class BadQuantity(val rawValue: String) : RejectReason
}

sealed interface RowOutcome {
    val lineNo: Int

    data class Accepted(
        override val lineNo: Int,
        val item: ImportedItem
    ) : RowOutcome

    data class Rejected(
        override val lineNo: Int,
        val reason: RejectReason
    ) : RowOutcome

    data class Ignored(
        override val lineNo: Int
    ) : RowOutcome
}
```

Ở đây:

- Mọi kết quả đều có `lineNo` để truy vết dòng nguồn.
- `Accepted` có `item` hợp lệ theo quy tắc kiểm tra mà bộ phân tích áp dụng.
- `Rejected` mang `reason` là một sealed type khác, giúp phân biệt thiếu SKU với số lượng sai mà không phải tìm kiếm trong chuỗi thông báo lỗi.
- `Ignored` không có `item` hay `reason`; người dùng kiểu này không phải xử lý các trường vô nghĩa.

Trong Kotlin, các lớp kế thừa **trực tiếp** một sealed class/interface phải tuân theo giới hạn cùng package và cùng module theo quy tắc của ngôn ngữ. Vì vậy, phạm vi biến thể không thể bị mở rộng tùy ý từ một module phụ thuộc. Đây là đặc điểm quan trọng khi dùng sealed type làm hợp đồng nội bộ.

### 4.2. Hàm biến đổi nhận đầu vào, trả dữ liệu

Ta quy định: dòng trống cả hai trường thì bỏ qua; SKU trống thì từ chối; số lượng phải là số nguyên dương nằm trong miền `Int`. `lineNo` phải lớn hơn hoặc bằng `1` và do tầng đọc CSV cấp phát.

```kotlin
fun parseLine(
    lineNo: Int,
    skuText: String?,
    quantityText: String?
): RowOutcome {
    require(lineNo >= 1) { "lineNo phải >= 1" }

    val sku = skuText?.trim().orEmpty()
    val rawQuantity = quantityText?.trim().orEmpty()

    if (sku.isEmpty() && rawQuantity.isEmpty()) {
        return RowOutcome.Ignored(lineNo)
    }

    if (sku.isEmpty()) {
        return RowOutcome.Rejected(lineNo, RejectReason.MissingSku)
    }

    val quantity = rawQuantity.toIntOrNull()
    if (quantity == null || quantity <= 0) {
        return RowOutcome.Rejected(
            lineNo,
            RejectReason.BadQuantity(rawQuantity)
        )
    }

    return RowOutcome.Accepted(
        lineNo,
        ImportedItem(sku, quantity)
    )
}
```

Để hiểu kết quả, chỉ cần biết `lineNo`, `skuText` và `quantityText`: hàm không đọc trạng thái chia sẻ, không sửa đầu vào và không phát sinh I/O. `require` kiểm tra tiền điều kiện do **lập trình viên gọi hàm** chịu trách nhiệm; các lỗi dữ liệu CSV dự kiến đi qua biến thể `Rejected`. Cách phân biệt này giúp lỗi lập trình và lỗi nghiệp vụ có đường xử lý khác nhau.

Một hạn chế có chủ ý: vì `ImportedItem` có constructor công khai, mã khác vẫn có thể tự tạo `ImportedItem("", -1)`. Trong hệ thống cần bất biến trên **mọi** đối tượng `ImportedItem`, hãy kiểm soát quá trình tạo đối tượng (ví dụ constructor bị giới hạn và factory có xác thực), không chỉ trông chờ vào `parseLine`.

### 4.3. Phép xử lý đầy đủ bằng `when`

```kotlin
fun describe(outcome: RowOutcome): String = when (outcome) {
    is RowOutcome.Accepted ->
        "${outcome.lineNo}: nhận ${outcome.item.sku} x ${outcome.item.quantity}"

    is RowOutcome.Rejected -> when (val reason = outcome.reason) {
        RejectReason.MissingSku ->
            "${outcome.lineNo}: lỗi thiếu SKU"
        is RejectReason.BadQuantity ->
            "${outcome.lineNo}: số lượng không hợp lệ '${reason.rawValue}'"
    }

    is RowOutcome.Ignored ->
        "${outcome.lineNo}: bỏ qua dòng trống"
}
```

Hàm `describe` là một **phép biến đổi giá trị thành chuỗi**. Vì cả hai `when` đều được dùng như biểu thức và **không có `else`**, trình biên dịch Kotlin kiểm tra chúng bao phủ các biến thể hiện có. Nếu ta bổ sung `RowOutcome.Duplicate`, những điểm xử lý chưa có nhánh cho kiểu mới sẽ xuất hiện lỗi biên dịch, buộc ta cân nhắc ngữ nghĩa cho trường hợp mới.

```kotlin
val outcomes = listOf(
    parseLine(1, "SKU-01", "3"),
    parseLine(2, "  ", "2"),
    parseLine(3, "", "")
)

outcomes.map(::describe).forEach(::println)
```

Kết quả mong đợi:

```text
1: nhận SKU-01 x 3
2: lỗi thiếu SKU
3: bỏ qua dòng trống
```

`println` nằm ở phía **sử dụng kết quả**; bản thân `parseLine` và `describe` không phụ thuộc vào console. Cùng dữ liệu đó có thể được xuất ra giao diện, lưu thành báo cáo hoặc trả từ API mà không sửa các phép biến đổi cốt lõi.

### 4.4. Tách xử lý nhiều dòng khỏi I/O

Một pipeline có thể trông như sau:

```mermaid
flowchart LR
    A["Đọc CSV<br/>I/O"] --> B["Tách cột<br/>kiểm tra cú pháp CSV"]
    B --> C["parseLine<br/>biến đổi"]
    C --> D{"RowOutcome"}
    D -->|Accepted| E["Tổng hợp mục hợp lệ"]
    D -->|Rejected| F["Tổng hợp lỗi"]
    D -->|Ignored| G["Đếm dòng bỏ qua"]
    E --> H["Điều phối ghi kết quả<br/>I/O"]
    F --> H
    G --> H
```

Việc tách cột ở đây giả định một **trình đọc CSV đúng chuẩn**, có khả năng xử lý dấu nháy và dấu phẩy trong trường dữ liệu; `parseLine` chỉ nhận các trường đã được đọc, không thay thế thư viện phân tích CSV. Bằng cách giữ mỗi ranh giới rõ ràng, có thể kiểm thử lỗi định dạng tệp riêng với lỗi dữ liệu nghiệp vụ.

## 5. TypeScript: discriminated union là cùng một cách tư duy

TypeScript không có cấu trúc `sealed` giống Kotlin. Thay vào đó, ta khai báo **union của các kiểu đối tượng** có một trường nhãn chung như `kind`:

```ts
type Item = Readonly<{ sku: string; quantity: number }>;

type RejectReason =
  | Readonly<{ kind: "missing_sku" }>
  | Readonly<{ kind: "bad_quantity"; rawValue: string }>;

type RowOutcome =
  | Readonly<{
      kind: "accepted";
      lineNo: number;
      item: Item;
    }>
  | Readonly<{
      kind: "rejected";
      lineNo: number;
      reason: RejectReason;
    }>
  | Readonly<{
      kind: "ignored";
      lineNo: number;
    }>;

function assertNever(value: never): never {
  throw new Error(`Unrecognized variant: ${JSON.stringify(value)}`);
}

function classify(outcome: RowOutcome): string {
  switch (outcome.kind) {
    case "accepted":
      return `Nhận ${outcome.item.sku}`;
    case "rejected":
      return `Từ chối dòng ${outcome.lineNo}`;
    case "ignored":
      return `Bỏ qua dòng ${outcome.lineNo}`;
    default:
      return assertNever(outcome);
  }
}
```

Nhờ trường `kind`, TypeScript thu hẹp kiểu ở mỗi nhánh. Sau ba nhánh hợp lệ, `outcome` có kiểu `never`; khi thêm một biến thể mới mà quên cập nhật `classify`, lời gọi `assertNever(outcome)` không còn hợp lệ về kiểu và sẽ báo lỗi trong bước type-check.

Không nên nhầm điều này với bảo đảm dữ liệu nhận từ mạng sẽ luôn hợp lệ. TypeScript chỉ kiểm tra kiểu khi phát triển; **JSON nhận được tại runtime** vẫn có thể mang `kind: "unknown"`, thiếu `item` hoặc có `quantity: "abc"`. Đầu vào chưa tin cậy phải đi qua hàm xác thực/giải mã từ `unknown` sang `RowOutcome`. Dùng ép kiểu `as RowOutcome` không phải xác thực. `Readonly` cũng chỉ hạn chế thao tác gán qua kiểu tĩnh, không tự đóng băng đối tượng tại runtime.

## 6. Chọn ranh giới biến thể cho đúng

Không phải cứ thấy một trường `status` là phải tạo sealed type. Câu hỏi cốt lõi: **trường hợp này có thay đổi cấu trúc dữ liệu bắt buộc hoặc quy tắc xử lý hay không?**

### 6.1. Khi các dạng loại trừ nhau

Ví dụ phản hồi thanh toán gồm `Authorized(authorizationId)`, `Declined(reason)` và `Pending(expectedAt)`. Một bản ghi chứa cả `authorizationId?`, `reason?`, `expectedAt?` rất dễ cho phép trường hợp vừa được duyệt vừa bị từ chối. Dùng sealed type giúp mỗi biến thể chỉ mang trường có nghĩa với nó.

### 6.2. Khi các thuộc tính độc lập

Nếu một đơn hàng có **kênh bán** (`online`/`in_store`) và **mức ưu tiên** (`normal`/`urgent`) độc lập, không nhất thiết tạo bốn biến thể `OnlineNormal`, `OnlineUrgent`, `InStoreNormal`, `InStoreUrgent`. Hai trường riêng biệt mô tả tốt hơn tích Descartes của các lựa chọn. Tạo biến thể cho mọi tổ hợp sẽ gây **bùng nổ số trường hợp** và khiến mỗi thay đổi phải sửa nhiều nhánh.

### 6.3. Khi cần một tập triển khai mở

Nếu ứng dụng cho phép plugin bên ngoài đăng ký bộ xử lý mới, một giao diện mở thường phù hợp hơn mô hình đóng. Sealed type có ích khi hệ thống **cần biết trước các trường hợp** để xử lý đầy đủ; việc đóng tập biến thể có thể trở thành trở ngại nếu yêu cầu thực tế là mở rộng không cần biên dịch lại.

### 6.4. Phân biệt mô hình trạng thái và máy trạng thái

Sealed type giúp diễn đạt rằng tại một thời điểm thanh toán có thể là `Pending`, `Authorized` hoặc `Declined`; nó **không tự bảo đảm** chuyển trạng thái nào được phép. Nếu quy tắc cấm `Declined → Authorized` hay yêu cầu kiểm tra phiên bản khi cập nhật, cần một **hàm chuyển trạng thái** có hợp đồng rõ và một cơ chế lưu trữ bảo đảm nhất quán. Có thể biểu diễn kết quả chuyển bằng một kiểu tổng khác, ví dụ `TransitionAccepted(newState)` hoặc `TransitionRejected(reason)`.

## 7. Biên hệ thống, phiên bản và tương thích dữ liệu

Mô hình sealed thường có tập trường hợp đóng **trong mã nguồn hiện tại**. Nhưng dữ liệu đi qua API, message queue hoặc được lưu nhiều năm có thể đến từ **phiên bản khác**. Phải tách hai việc:

1. **Giải mã dữ liệu ngoài:** kiểm tra schema, trường phân biệt, kiểu/miền giá trị và phiên bản; biến dữ liệu không tin cậy thành kiểu miền hợp lệ, hoặc trả lỗi rõ ràng.
2. **Xử lý dữ liệu miền:** sau giải mã, sử dụng sealed type/union và kiểm tra tính đầy đủ trong các phép biến đổi.

Ví dụ hợp đồng JSON gửi qua mạng có thể dùng:

```json
{
  "schemaVersion": 1,
  "kind": "rejected",
  "lineNo": 2,
  "reason": {
    "kind": "missing_sku"
  }
}
```

Khi bên gửi thêm `kind: "duplicate"` ở phiên bản mới, bên nhận cũ cần một **chính sách tương thích**: từ chối dữ liệu với mã lỗi được định nghĩa, đưa vào hàng chờ kiểm tra, hoặc ánh xạ thành biến thể `Unknown` nếu nghiệp vụ thực sự cho phép. Không nên thêm nhánh `else` im lặng cho mọi biến thể rồi giả sử kết quả vẫn đúng.

Nếu có kiểu `Unknown(rawKind, rawPayload)`, đó là một **quyết định thiết kế được công bố** trong hợp đồng; mã xử lý phải có phương án cho nó và không được đối xử như dữ liệu `Accepted`. Với dữ liệu bền vững (lưu trong DB/sự kiện), việc đổi tên nhãn biến thể hoặc cấu trúc payload thường cần chiến lược phiên bản và di chuyển dữ liệu.

## 8. Hợp đồng và kiểm thử

Một sealed type giúp tổ chức kiểm thử thành **ma trận biến thể**. Với ví dụ CSV:

| Đầu vào hoặc tình huống | Biến thể/kết quả mong đợi |
| --- | --- |
| SKU `"A"`, số lượng `"2"` | `Accepted(lineNo, ImportedItem("A", 2))` |
| SKU và số lượng đều trống hoặc chỉ có khoảng trắng | `Ignored` |
| SKU rỗng, số lượng `"2"` | `Rejected(MissingSku)` |
| SKU `"A"`, số lượng `"0"`, `"-1"`, `"2.5"` hoặc `"abc"` | `Rejected(BadQuantity)` |
| SKU `"A"`, số lượng vượt giới hạn `Int` | `Rejected(BadQuantity)` do `toIntOrNull()` trả `null` |
| Số dòng bằng `0` hoặc âm | Lỗi tiền điều kiện `IllegalArgumentException` từ `require` |
| Bổ sung một biến thể `Duplicate` | Các `when` biểu thức chưa xử lý kiểu này cần được sửa để biên dịch |

Ngoài các kiểm thử ví dụ, nên kiểm tra các tính chất:

- `parseLine` với cùng đầu vào trả các giá trị bằng nhau, không sửa giá trị đầu vào và không làm I/O.
- Mọi kết quả `Accepted` tạo ra từ `parseLine` có `sku` khác rỗng và `quantity > 0`.
- Mỗi kết quả có đúng **một** biến thể và dòng nguồn được giữ lại trong `lineNo`.
- Khi gặp một giá trị thuộc mỗi biến thể, phép biến đổi báo cáo/hiển thị trả đầu ra theo hợp đồng.

Kiểm tra tính đầy đủ ở compile time bổ sung cho kiểm thử, nhưng **không thay thế** kiểm thử nghiệp vụ. Trình biên dịch xác nhận đã có nhánh cho `Rejected`; nó không chứng minh thông điệp lỗi hay quy tắc từ chối trong nhánh đó là đúng.

## 9. Liên hệ đến bố trí bộ nhớ, tính cục bộ, ECS và SIMD

Lợi thế đầu tiên của sealed type là **hợp đồng rõ và khả năng lập luận**. Nó không mặc nhiên làm chương trình nhanh hơn. Trong môi trường JVM, mỗi instance `data class` thường là một đối tượng có overhead; danh sách các đối tượng nhiều biến thể có thể tốn bộ nhớ, tham chiếu và chi phí cấp phát. Cách `when` được biên dịch, dự đoán nhánh và tính cục bộ cũng ảnh hưởng thời gian chạy. Các đặc tính cụ thể phải được đo trên runtime và workload thực tế.

Giả sử có hàng triệu dòng CSV nhưng công việc nóng nhất chỉ là cộng `quantity` của những dòng `Accepted`. Có hai cách tổ chức đáng cân nhắc:

| Cách bố trí | Đặc điểm | Khi đáng cân nhắc |
| --- | --- | --- |
| Danh sách `RowOutcome` chứa các biến thể | Dễ diễn giải, truy vết được từng dòng, phù hợp kiểm tra/ghi nhận lỗi | Pipeline nghiệp vụ có nhiều nhánh, khối lượng vừa hoặc yêu cầu kiểm toán cao |
| Tách các dòng `Accepted` thành các cột hoặc mảng dữ liệu đồng nhất | Quét tuần tự một số trường, giảm truy cập dữ liệu không liên quan; có thể thuận lợi cho batch/SIMD | Đường xử lý nóng có số lượng phần tử lớn, sau khi benchmark cho thấy lợi ích |

Ví dụ *array of structures* (AoS) lưu `[{sku, quantity}, ...]`, còn *structure of arrays* (SoA) lưu `skus[]` và `quantities[]` riêng. SoA có thể giảm lưu lượng bộ nhớ khi chỉ quét số lượng, nhưng cũng có chi phí chuyển đổi, đồng bộ chỉ số và đôi khi làm khó việc truy vết dòng. Khi dùng `Int32Array` hay vùng nhớ cố định, phải làm rõ giới hạn miền số; một phép chuyển đổi làm tràn số có thể thay đổi kết quả nghiệp vụ.

Trong **ECS** (Entity Component System), thành phần thường được lưu theo nhóm dữ liệu đồng nhất để hệ thống quét nhanh; sealed type vẫn hữu ích cho **lệnh, thông báo hoặc kết quả xử lý** có nhiều biến thể, nhưng không nhất thiết là cấu trúc tối ưu cho mọi thành phần ở vòng lặp nóng. **SIMD** khai thác phép toán giống nhau trên nhiều phần tử, nên đặc biệt phù hợp với các lô dữ liệu đã tách nhánh và có bố trí thuận lợi; nó không tự tăng tốc một danh sách đối tượng đa hình chứa nhiều lỗi và các chuỗi ký tự.

Trình tự quyết định thực tế là: xác định hợp đồng và bảo đảm tính đúng → đo throughput, độ trễ, số lần cấp phát, GC hoặc cache miss trong tải đại diện → chỉ chuyển phần xử lý nóng sang dạng lô/cột khi lợi ích vượt chi phí phức tạp. Có thể giữ **API miền** dưới dạng sealed type, đồng thời tối ưu biểu diễn **nội bộ** cho một bước chuyên biệt.

## 10. Những sai lầm cần tránh

- **Một biến thể nhưng vẫn để nhiều trường tùy chọn vô nghĩa:** ví dụ `Accepted(item?, reason?)`. Nếu một trường là bắt buộc riêng cho biến thể, hãy đưa nó thành trường không nullable của biến thể đó.
- **Dùng `else` cho mọi xử lý:** nhánh mặc định rộng có thể che mất yêu cầu cập nhật khi thêm trường hợp mới. Ưu tiên `when` biểu thức đầy đủ hoặc `assertNever` ở nơi cần chủ động xử lý mọi biến thể.
- **Tin rằng kiểu tĩnh xác thực dữ liệu ngoài:** API, JSON, database hoặc cast không tin cậy có thể chứa dữ liệu sai hình dạng. Phải giải mã/kiểm tra tại biên.
- **Nhầm sealed type với mọi bất biến nghiệp vụ:** `Accepted(quantity = -3)` vẫn có thể được tạo nếu constructor không kiểm soát. Xác thực từng trường và ràng buộc quan hệ giữa các trường.
- **Biến mọi cờ độc lập thành một lớp con:** tạo ra quá nhiều tổ hợp, tăng việc bảo trì. Chỉ dùng biến thể khi chúng có ý nghĩa loại trừ nhau và hành vi cần phân biệt.
- **Lẫn trạng thái hiện tại với quy tắc chuyển trạng thái:** kiểu dữ liệu thể hiện trạng thái có thể có; hàm chuyển và tầng lưu trữ phải bảo vệ quy tắc thay đổi trạng thái.
- **Tối ưu biểu diễn trước khi đo:** sealed hierarchy rõ nghĩa có thể tốt cho logic nghiệp vụ nhưng không lý tưởng cho vòng lặp dữ liệu cực lớn. Hãy đo và tối ưu cục bộ.

## 11. Bài tập vận dụng

Một hệ thống xử lý yêu cầu hoàn tiền nhận kết quả kiểm tra từ bộ phận nghiệp vụ. Kết quả có thể là:

- `Approved`: có `refundId` và `amountMinor` (số tiền theo đơn vị nhỏ nhất của tiền tệ).
- `Rejected`: có một mã lý do thuộc danh sách hữu hạn.
- `PendingReview`: có thời điểm hẹn xem xét tiếp.

**Yêu cầu:** (1) viết sealed type hoặc discriminated union cho ba biến thể; (2) viết một hàm thuần chuyển kết quả thành thông điệp hiển thị và bảo đảm xử lý đầy đủ; (3) liệt kê bất biến của `amountMinor` và thời điểm hẹn; (4) nêu cách giải mã JSON từ dịch vụ ngoài và cách xử lý một `kind` mới chưa được hỗ trợ; (5) đề xuất phép đo cần có trước khi thay cấu trúc hiện tại bằng lô dữ liệu dạng cột.

**Gợi ý tự kiểm tra:** `Approved` không nên chứa `reason` hay `reviewAt`, `Rejected` không nên buộc có `amountMinor`. Một kết quả `kind` lạ không được tự suy diễn thành `Approved`. Nếu thêm `Cancelled`, trình biên dịch nên giúp tìm những hàm hiển thị/chuyển đổi cần cập nhật. Các phép toán về tiền phải nêu rõ miền số, đơn vị, chính sách làm tròn và kiểm tra tràn.

**Ghi nhớ:** sealed type làm tập trường hợp hợp lệ hiện ra ngay trong mô hình dữ liệu. Khi kết hợp với các phép biến đổi có đầu vào/đầu ra rõ ràng, việc kiểm thử và thay đổi quy tắc trở nên dễ theo dõi hơn. Sau khi xác nhận tính đúng, ta mới quyết định liệu biểu diễn đó có cần được chuyển đổi bên trong thành dạng tối ưu cho bộ nhớ, xử lý theo lô hay SIMD hay không.
