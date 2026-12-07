# Mô hình hóa trạng thái nghiệp vụ bằng kiểu thay cho nhiều cờ boolean

Một yêu cầu phê duyệt có thể ở trạng thái **nháp**, **đang chờ duyệt**, **đã duyệt**, **bị từ chối** hoặc **đã hủy**. Nếu tất cả được lưu bằng các cờ `isSubmitted`, `isApproved`, `isRejected`, `isCancelled`, lập trình viên phải luôn tự nhớ những tổ hợp nào hợp lệ. Chỉ cần một đoạn code quên tắt `isRejected` khi bật `isApproved`, hệ thống đã có yêu cầu vừa bị từ chối vừa được phê duyệt.

Trong chương **Kiểu và mô hình dữ liệu** của module **FUNCTIONAL_PROGRAMMING**, ta tìm hiểu cách đưa **những trạng thái loại trừ nhau** thành **các biến thể kiểu dữ liệu**, để chương trình diễn đạt quy tắc nghiệp vụ bằng cấu trúc thay vì bằng một tập hợp cờ phải đồng bộ thủ công.

~~~text
Mô hình nhiều cờ:

Request {
  submitted: boolean
  approved: boolean
  rejected: boolean
  cancelled: boolean
  reviewerId: String?
  rejectionReason: String?
}

       2^4 = 16 tổ hợp cờ
                |
                v
       Nhiều tổ hợp vô nghĩa

Mô hình theo kiểu:

                 RequestState
                      |
       +--------------+--------------+
       |              |              |
      Draft        Pending        Approved
                                      ...
       |              |              |
  dữ liệu nháp   thời điểm gửi   người duyệt,
                                thời điểm duyệt
~~~

Một trạng thái **đúng kiểu** không nhất thiết đã **đúng toàn bộ nghiệp vụ**. Dùng `sealed interface` có thể ngăn đối tượng mang đồng thời hai biến thể `Approved` và `Rejected`, nhưng nó không tự chứng minh **ai có quyền duyệt**, **khi nào được duyệt** hoặc **dữ liệu đã ghi database có hợp lệ**. Bài học sẽ phân biệt rõ những mức bảo đảm này.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **boolean blindness**, số tổ hợp \(2^n\), và vì sao nhiều cờ trạng thái gây lỗi.
- Phân biệt **product type** (*có đồng thời các trường*) với **sum type** (*một trong các trường hợp*), và hiểu cách kết hợp chúng.
- Dùng `enum`, `sealed interface`, `record` và value object để mô hình hóa các trạng thái có dữ liệu riêng.
- Thiết kế **bảng chuyển trạng thái**, trả lỗi có kiểu cho chuyển trạng thái không hợp lệ.
- Dùng **hàm thuần** nhận trạng thái bất biến và một hành động để tạo trạng thái tiếp theo mà không sửa dữ liệu cũ.
- Hiểu sự khác biệt giữa **hợp lệ về kiểu**, **hợp lệ theo invariant**, **được phép về nghiệp vụ** và **được commit thành công**.
- Đặt **I/O, kiểm quyền, đồng hồ, giao dịch và audit** vào ranh giới thích hợp.
- Kiểm thử **toàn bộ cạnh của state machine**, các nhánh lỗi, tính bất biến và xung đột cập nhật.
- Nhận ra khi nào chỉ cần một `enum` hoặc một `boolean` thay vì tạo cả hệ thống typestate phức tạp.

Ví dụ xuyên suốt dùng **Java 17**, không cần preview features. Các câu lệnh `switch` trên pattern của `sealed` **không** được sử dụng vì chúng yêu cầu chế độ preview trong Java 17; thay vào đó dùng `instanceof` pattern matching đã được hỗ trợ.

## 1. Vấn đề: số tổ hợp của nhiều cờ tăng rất nhanh

Với \(n\) cờ boolean độc lập, số tổ hợp có thể biểu diễn là:

\[
2^n.
\]

Nếu có bốn cờ trạng thái:

\[
2^4=16.
\]

Nhưng nghiệp vụ chỉ có năm tình trạng cơ bản: `Draft`, `Pending`, `Approved`, `Rejected`, `Cancelled`. Các tổ hợp như `approved=true` và `rejected=true` **không mô tả một trạng thái hợp lệ** trong quy trình này.

~~~java
record ApprovalFlags(
    boolean submitted,
    boolean approved,
    boolean rejected,
    boolean cancelled
) {}

var impossible = new ApprovalFlags(
    true, true, true, true
); // Java vẫn cho tạo đối tượng.
~~~

`record` tự cung cấp constructor, `equals`, `hashCode`, `toString`, nhưng **không tự xác định luật nghiệp vụ**. Dù record bất biến, nó vẫn có thể biểu diễn tổ hợp trạng thái sai.

### 1.1. Có 16 tổ hợp không có nghĩa có 16 trạng thái hợp lệ

Một cách gán cờ thông thường:

| Trạng thái | submitted | approved | rejected | cancelled |
| --- | --- | --- | --- | --- |
| Draft | false | false | false | false |
| Pending | true | false | false | false |
| Approved | true | true | false | false |
| Rejected | true | false | true | false |
| Cancelled | tùy nguồn | false | false | true |

Ngay cả hàng `Cancelled` đã cho thấy một quyết định còn mơ hồ: yêu cầu hủy từ nháp khác yêu cầu hủy khi đang chờ duyệt. Nếu phải dùng cờ `submitted` để giải thích lịch sử, chúng ta đang trộn **trạng thái hiện tại** với **thông tin quá trình**.

Nếu thêm `paid`, `shipped`, `refunded`, `archived`, số tổ hợp trở thành \(2^8=256\). Không phải mọi tổ hợp đều sai; một số cờ thực sự **độc lập**, ví dụ `emailVerified` và `marketingOptIn`. Vấn đề là **dùng nhiều cờ để biểu diễn các trường hợp vốn loại trừ nhau hoặc có ràng buộc phụ thuộc phức tạp**.

### 1.2. Cờ và null thường đi cùng nhau

~~~java
record ApprovalRequest(
    boolean approved,
    boolean rejected,
    String reviewerId,
    String rejectionReason
) {}
~~~

API này vẫn cho tạo:

~~~java
new ApprovalRequest(false, false, "bob", "Thiếu hồ sơ");
new ApprovalRequest(true, false, null, "Bị từ chối");
new ApprovalRequest(true, true, "bob", "Sai dữ liệu");
~~~

Để hiểu ý nghĩa, mọi caller phải tự kiểm nhiều quan hệ:

- Nếu đã duyệt, phải có người duyệt.
- Nếu bị từ chối, phải có lý do và người xem xét.
- Nếu đang chờ duyệt, chưa có lý do từ chối.
- Không thể vừa duyệt vừa từ chối.

Các điều kiện được lặp lại ở **constructor, API, UI, database mapper, serializer, test và service**, khiến một nơi bỏ sót dễ tạo dữ liệu không nhất quán.

## 2. Boolean blindness: kiểu `boolean` không nói “điều gì”

Xét một API:

~~~java
sendNotification(user, true, false, true);
~~~

Ba đối số `true`, `false`, `true` có thể lần lượt là:

~~~text
urgent?
sendEmail?
includeAttachment?
~~~

Compiler chỉ thấy **ba boolean**, không giúp người đọc phân biệt ý nghĩa. Đây là *boolean blindness* — mất ngữ nghĩa khi biểu diễn những khái niệm khác nhau bằng cùng kiểu `boolean`.

### 2.1. Không phải mọi boolean là xấu

~~~java
boolean isEmpty = list.isEmpty();
boolean hasPermission = accessPolicy.allows(user, resource);
~~~

Các giá trị trên là **câu hỏi đúng/sai thực sự**, thường phù hợp với boolean. Không cần biến mọi predicate thành một `sealed interface`.

Vấn đề xuất hiện khi `boolean`:

- Là một **trạng thái nghiệp vụ gồm nhiều phương án loại trừ nhau**.
- Đi kèm nhiều cờ liên quan phải được đồng bộ.
- Quyết định sự **có mặt của các field khác**.
- Mang ý nghĩa khác nhau tại những thời điểm trong vòng đời.
- Xuất hiện như tham số vô danh trong API nhiều đối số.

### 2.2. Thay cờ “mode” bằng kiểu có tên

Thay vì:

~~~java
// Khó đọc:
renderReport(data, true, false);
~~~

ta có thể dùng:

~~~java
enum ReportFormat { PDF, CSV }
enum DetailLevel { SUMMARY, FULL }

renderReport(data, ReportFormat.PDF, DetailLevel.SUMMARY);
~~~

Đây là trường hợp **enum** đủ tốt nếu mỗi lựa chọn chỉ có tên, chưa có dữ liệu đặc thù hoặc đường chuyển phức tạp. Không cần `sealed` ở mọi nơi.

## 3. Product type: kết hợp những dữ liệu cùng tồn tại

Một **product type** chứa nhiều thành phần cùng lúc. Trong Java, `record` là công cụ tự nhiên:

~~~java
record Money(long minorUnits, String currency) {}

record RequestData(
    String requestId,
    String ownerId,
    String description,
    Money amount
) {}
~~~

Mỗi `RequestData` có *đồng thời* mã yêu cầu, người tạo, mô tả và số tiền. Đây không phải lựa chọn “hoặc request ID hoặc amount”; các trường cùng tạo nên một **giá trị**.

### 3.1. Bất biến cấu trúc chưa đủ cho invariant

Ví dụ trên vẫn chấp nhận `Money(-20, "")` nếu không có constructor kiểm tra. Một value object tốt cần bảo vệ luật của nó:

~~~java
record Money(long minorUnits, String currency) {
    Money {
        if (minorUnits < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        java.util.Objects.requireNonNull(currency, "currency");
        if (!currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency");
        }
    }
}
~~~

`[A-Z]{3}` là kiểm tra **hình dạng mã**, không xác nhận mã đó được hỗ trợ hoặc tồn tại trong danh sách tiền tệ của hệ thống; production cần policy cụ thể. Bài đang minh họa **kiểu và invariant**, không đưa ra quy tắc tài chính phổ quát.

### 3.2. Product type phù hợp với dữ liệu chung cho mọi trạng thái

Mã yêu cầu, chủ sở hữu và số tiền đã được chốt có thể nằm trong một `RequestData` bất biến và được **chia sẻ** giữa `Draft`, `Pending`, `Approved`, `Rejected`, `Cancelled`. Không cần copy thủ công từng field khi chuyển trạng thái.

## 4. Sum type: một trong nhiều trường hợp có nghĩa

Một **sum type** biểu diễn giá trị thuộc **một trong các biến thể**.

Trong Java 17:

~~~java
sealed interface ApprovalState
    permits Draft, Pending, Approved, Rejected, Cancelled {}

record Draft(RequestData data)
    implements ApprovalState {}

record Pending(RequestData data, java.time.Instant submittedAt)
    implements ApprovalState {}

record Approved(
    RequestData data,
    java.time.Instant submittedAt,
    java.time.Instant approvedAt,
    String approvedBy
) implements ApprovalState {}

record Rejected(
    RequestData data,
    java.time.Instant submittedAt,
    java.time.Instant rejectedAt,
    String reviewedBy,
    String reason
) implements ApprovalState {}

record Cancelled(
    RequestData data,
    java.time.Instant cancelledAt,
    String cancelledBy,
    String reason
) implements ApprovalState {}
~~~

Một `ApprovalState` là **một biến thể cụ thể**. Không có constructor nhận đồng thời `approved=true` và `rejected=true`: chương trình không còn biểu diễn hai tình trạng ấy bằng **hai cờ trên cùng object**.

### 4.1. “Sum of products”

Mô hình thường có dạng:

~~~text
ApprovalState
    = Draft(RequestData)
    | Pending(RequestData, submittedAt)
    | Approved(RequestData, submittedAt, approvedAt, approvedBy)
    | Rejected(RequestData, submittedAt, rejectedAt, reviewedBy, reason)
    | Cancelled(RequestData, cancelledAt, cancelledBy, reason)
~~~

**Sum** diễn tả “một trong năm trường hợp”; mỗi nhánh là một **product** chứa những field cần thiết cho trường hợp ấy.

### 4.2. Dữ liệu chỉ xuất hiện ở trạng thái cần nó

Với mô hình cờ, `rejectionReason` có thể null hoặc tồn tại dù chưa bị từ chối. Với sum type:

- `Rejected` **bắt buộc mang** `reason`.
- `Approved` **bắt buộc mang** `approvedBy`.
- `Draft` **không có** `approvedAt` hoặc `reason`.

Nếu lý do từ chối khác rỗng là invariant, constructor `Rejected` còn phải kiểm `reason.isBlank()`. Như vậy **hình dạng** được biểu diễn bằng kiểu, và **điều kiện giá trị** được bảo vệ trong constructor.

### 4.3. “Illegal states unrepresentable” có giới hạn

Khẩu hiệu *make illegal states unrepresentable* có nghĩa: dùng cấu trúc kiểu để làm **nhiều tổ hợp vô nghĩa không thể tạo ra** bằng API bình thường. Nó **không** có nghĩa mọi trạng thái hợp lệ về cấu trúc đều được phép xuất hiện trong lịch sử nghiệp vụ.

Ví dụ, `new Approved(...)` có thể được gọi trực tiếp nếu constructor mở cho caller; kiểu `Approved` tự nó không chứng minh đã đi qua `Pending`. Bảo đảm chuyển trạng thái đòi **API tạo/chuyển có kiểm soát, quyền truy cập constructor phù hợp và giao thức lưu trữ**.

## 5. `enum` hay `sealed interface`?

Một `enum` đủ nếu ta chỉ cần **tên pha**:

~~~java
enum Status {
    DRAFT, PENDING, APPROVED, REJECTED, CANCELLED
}
~~~

Nhưng nếu các pha mang **dữ liệu khác nhau**, một `enum` + loạt field nullable lại mang vấn đề cũ:

~~~java
record RequestWithEnum(
    Status status,
    String approvedBy,
    String rejectionReason
) {}
~~~

Vẫn có `status=APPROVED` và `approvedBy=null` hoặc `rejectionReason` được điền sai. Có hai hướng:

| Điều kiện | Lựa chọn |
| --- | --- |
| Chỉ cần một nhãn; mọi trường dùng chung | `enum` + value object bảo vệ invariant |
| Mỗi pha có dữ liệu riêng | `sealed interface` + `record` biến thể |
| Nhiều chiều trạng thái thực sự độc lập | Nhiều kiểu/enum trực giao, không ép thành một trục |
| Cần giới hạn lệnh theo pha ở compile time | Typestate/generic wrappers với factory phù hợp |
| Hệ thống lưu trạng thái ngoài Java (DB/API) | Schema, decoder và validation bổ sung |

**Không nhất thiết thay mọi boolean bằng hierarchy lớn.** Chọn cấu trúc nhỏ nhất diễn đạt đúng những ràng buộc quan trọng.

## 6. Phân biệt trạng thái loại trừ nhau với các trục độc lập

Giả sử một tài khoản có:

- Trạng thái vòng đời: `NEW`, `ACTIVE`, `SUSPENDED`, `CLOSED`.
- Kênh thông báo: `EMAIL`, `SMS`, `PUSH` có thể bật đồng thời.
- Mức quyền: `VIEWER`, `EDITOR`, `ADMIN`.

Đây là **nhiều chiều khác nhau**. Nếu cố tạo một enum:

~~~text
ACTIVE_VIEWER_EMAIL
ACTIVE_EDITOR_EMAIL_SMS
SUSPENDED_ADMIN_PUSH
...
~~~

số biến thể sẽ tăng theo tích số lựa chọn, còn khó bảo trì hơn các boolean ban đầu.

Một thiết kế hợp lý:

~~~java
enum Lifecycle { NEW, ACTIVE, SUSPENDED, CLOSED }
enum Role { VIEWER, EDITOR, ADMIN }
enum Channel { EMAIL, SMS, PUSH }

record AccountConfig(
    Lifecycle lifecycle,
    Role role,
    java.util.Set<Channel> channels
) {
    AccountConfig {
        java.util.Objects.requireNonNull(lifecycle);
        java.util.Objects.requireNonNull(role);
        channels = java.util.Set.copyOf(channels);
    }
}
~~~

`Set<Channel>` là một **tập nhiều lựa chọn**; ba cờ độc lập cho phép cấu hình đủ các tổ hợp cũng có thể hợp lý. Nếu có ràng buộc “CLOSED không được gửi thông báo”, đặt nó vào **transition/policy**, không tự động tạo hàng trăm lớp.

### 6.1. Khi nào một tập boolean thực sự mang ý nghĩa độc lập?

Nếu `canRead`, `canWrite`, `canExport` là các đặc quyền có thể bật/tắt độc lập, ba boolean hoặc `Set<Permission>` có thể diễn đạt đúng miền. Chỉ nên chuyển thành sum type khi chúng **đại diện cho các trạng thái loại trừ nhau**, không phải khi chúng tình cờ xuất hiện cạnh nhau.

### 6.2. Tránh trạng thái lặp

Nếu `status == APPROVED` đã xác định rằng yêu cầu được duyệt, không nên đồng thời lưu `boolean isApproved` có thể sửa riêng. Đây là **dữ liệu dẫn xuất**:

~~~java
static boolean isApproved(ApprovalState state) {
    return state instanceof Approved;
}
~~~

Hàm trên tính từ **một nguồn sự thật**, thay vì giữ hai field phải đồng bộ. Predicate boolean ở đây hoàn toàn phù hợp: nó **đặt câu hỏi về state**, không được dùng để thay thế state.

## 7. Lập bảng chuyển trạng thái trước khi viết code

Việc có năm biến thể kiểu chưa mô tả **đường chuyển hợp lệ**. Cần bảng trạng thái:

| Từ trạng thái | Hành động | Sang trạng thái | Điều kiện bổ sung |
| --- | --- | --- | --- |
| `Draft` | `Submit` | `Pending` | Người gửi là chủ yêu cầu |
| `Draft` | `Cancel` | `Cancelled` | Người hủy là chủ yêu cầu, lý do hợp lệ |
| `Pending` | `Approve` | `Approved` | Người duyệt khác chủ; quyền duyệt đã được xác thực |
| `Pending` | `Reject` | `Rejected` | Người xét khác chủ; lý do hợp lệ |
| `Pending` | `Cancel` | `Cancelled` | Người hủy là chủ yêu cầu |
| `Approved` | Bất kỳ hành động trong bảng | Không đổi | Trạng thái kết thúc của ví dụ |
| `Rejected` | Bất kỳ hành động trong bảng | Không đổi | Trạng thái kết thúc của ví dụ |
| `Cancelled` | Bất kỳ hành động trong bảng | Không đổi | Trạng thái kết thúc của ví dụ |

**Quy tắc của bài:** không cho phê duyệt yêu cầu chưa gửi; không cho duyệt và từ chối cùng một lần; không cho hủy sau khi đã duyệt. Một sản phẩm thật có thể cần *reopen*, *appeal*, *withdraw* hoặc *revoke approval* — mỗi tính năng phải được thêm vào **bảng chuyển trạng thái** và có test.

~~~text
       +------------------+
       | Draft            |
       +------------------+
          | Submit    \ Cancel
          v            \
       +------------------+            +------------------+
       | Pending          |----------->| Cancelled        |
       +------------------+  Cancel    +------------------+
          |       |
   Approve|       |Reject
          v       v
   +----------+ +----------+
   | Approved | | Rejected |
   +----------+ +----------+

  Approved / Rejected / Cancelled:
  terminal states trong mô hình này.
~~~

### 7.1. “Được phép” không chỉ phụ thuộc loại state

Ngay cả `Pending + Approve` cũng chưa đủ. Cần xét:

- Actor có phải người được xác thực không?
- Actor có role/quyền hợp lệ tại thời điểm quyết định không?
- Actor có bị cấm tự duyệt yêu cầu của mình không?
- Thời điểm quyết định có hợp lệ với `submittedAt` không?
- Snapshot mà client đọc có còn là phiên bản được phép cập nhật không?

Những điều kiện trên thuộc các lớp **authorization, validation, transition và concurrency** khác nhau. Ta sẽ biểu diễn những điều kiện cần thiết bằng input có tên và lỗi có kiểu.

### 7.2. Không viết các nhánh chuyển bằng cờ rời rạc

~~~java
// Dễ phát sinh state sai khi có nhiều nhánh:
// request.setApproved(true);
// request.setPending(false);
// request.setRejected(false);
// request.setApprovedBy(actor);
~~~

Chỉ cần exception xảy ra giữa các setter hoặc một field bị bỏ sót là object có thể tạm ở trạng thái trái luật. Thay vào đó, **tạo nguyên một giá trị `Approved` bất biến**, rồi công bố nó theo giao thức nhất quán.

## 8. Trạng thái, hành động và sự kiện là ba khái niệm khác nhau

Một state machine thực dụng cần ít nhất ba ý tưởng:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **State** | Sự thật hiện tại của aggregate | `Pending(request,submittedAt)` |
| **Action/Command** | Yêu cầu thực hiện một thay đổi | `Approve(actorId)` |
| **Event** | Điều đã xảy ra sau khi một thay đổi hợp lệ được chấp nhận | `ApprovalGranted(requestId,actorId,at)` |

**Action không phải sự kiện đã xảy ra.** Client có thể gửi `Approve` nhưng bị từ chối vì yêu cầu đã hủy. Khi đó **không** được ghi event “đã duyệt”.

~~~text
snapshot + action + explicit context
                  |
                  v
           pure transition
            /           \
           v             v
     Rejected(error)    Accepted(newSnapshot,event)
           |             |
           v             v
    report to caller    shell commits and publishes
~~~

Một action có thể dẫn tới nhiều sự kiện nếu nghiệp vụ yêu cầu, ví dụ `Approve` vừa tạo `Approved` vừa tạo yêu cầu thông báo. Bài thực hành sử dụng **một `TransitionEvent`** cho mỗi chuyển trạng thái để dễ quan sát.

### 8.1. Vì sao không ghi event trực tiếp trong transition?

~~~java
// Không phải functional core:
// if (action instanceof Approve) {
//     database.save(state);
//     emailService.sendApproved(...);
//     return new Approved(...);
// }
~~~

Nếu ghi DB/email giữa lúc xây giá trị mới, lỗi I/O có thể khiến **một phần hiệu ứng đã xảy ra** nhưng state chưa được commit. Trong phong cách hàm:

~~~text
decide(snapshot, action, now) -> Result<Decision>
Decision = (newSnapshot, event)
~~~

`decide` chỉ **tính quyết định**. Shell chịu trách nhiệm transaction, idempotency, outbox và phát event sau khi commit.

### 8.2. Event không nên bị nhầm với trạng thái hiện hành

`Approved` là trạng thái hiện hành; `APPROVED` event là **bản ghi về lần chuyển**. Nếu hệ thống cần biết lịch sử nhiều lần gửi, rút đơn, mở lại, phải lưu event/history hoặc dữ liệu quá trình riêng. Không nên chồng hàng loạt boolean `wasSubmitted`, `everRejected`, `currentlyApproved` lên cùng object mà không tách **lịch sử** khỏi **trạng thái hiện tại**.

## 9. Mô hình hóa hành động bằng kiểu thay cho `doApprove=true`

Một API nhiều cờ có thể trông như:

~~~java
// Cần đọc tên method/luồng xử lý mới biết hai flag có ý nghĩa gì:
// update(request, true, false, false, actorId, reason);
~~~

Chuyển sang một **sum type của các hành động**:

~~~java
sealed interface ApprovalAction
    permits Submit, Approve, Reject, Cancel {}

record Submit(String actorId) implements ApprovalAction {}
record Approve(String actorId) implements ApprovalAction {}
record Reject(String actorId, String reason)
    implements ApprovalAction {}
record Cancel(String actorId, String reason)
    implements ApprovalAction {}
~~~

Lúc gọi:

~~~java
ApprovalAction action = new Reject(
    "reviewer-7", "Thiếu chữ ký"
);
~~~

Ta không còn phải đoán cờ nào đại diện cho reject, hoặc vì sao một lý do từ chối được gửi kèm action approve.

### 9.1. Action cũng cần invariant

`new Reject("",null)` vẫn sai. Constructor nên đảm bảo `actorId` không rỗng và `reason` khác blank. Nếu dữ liệu thô đến từ HTTP, **adapter phải validate** request JSON rồi mới tạo action domain. Lỗi ở constructor có thể được dùng để phát hiện programmer misuse; lỗi đầu vào dự kiến nên trở thành response validation phù hợp.

### 9.2. Chọn action có dữ liệu riêng

`Submit` có thể chỉ cần `actorId`. `Reject` cần thêm `reason`, còn `Approve` không nên đòi `reason` không có ý nghĩa. Đây là lợi ích của sum of products: **mỗi biến thể chứa đúng dữ liệu cần để thực hiện nghiệp vụ của nó**.

## 10. Chuyển trạng thái là một phép biến đổi thuần

Ý tưởng toán học:

\[
\delta:S\times A\times C\to Result(S',E),
\]

trong đó:

- \(S\) là trạng thái hiện hành.
- \(A\) là hành động.
- \(C\) là **ngữ cảnh giá trị tường minh**, như thời điểm `Instant` và quyền đã xác thực.
- \(S'\) là trạng thái sau chuyển.
- \(E\) là lỗi nghiệp vụ có kiểu.

Với Java, có thể mô tả:

~~~java
// Chữ ký minh họa, code chạy đầy đủ ở phần sau.
static Result<Decision> decide(
    Snapshot current,
    ApprovalAction action,
    Instant occurredAt
);
~~~

Hàm **không** thay đổi `current`. Với cùng ba giá trị đầu vào, nó trả **cùng quyết định theo giá trị** hoặc cùng lỗi.

### 10.1. Tại sao phải truyền `Instant occurredAt`?

~~~java
// Impure về thời gian:
// Instant now = Instant.now();
// return new Approved(data, now, reviewer);
~~~

Nếu `now()` được gọi bên trong core, cùng state và action ở hai lần chạy có thể tạo hai output khác. Lớp shell lấy thời gian một lần:

~~~text
Shell: now = clock.instant()
             |
             v
Core: decide(current, action, now)
~~~

Khi test cần mô phỏng thời điểm, chỉ truyền `Instant.parse(...)`, không fake toàn bộ JVM clock.

### 10.2. Vì sao state output nên bất biến?

Nếu một hàm sửa `current` và return chính object đó:

~~~java
// current.setApproved(true);
// return current;
~~~

caller đang giữ snapshot cũ có thể thấy giá trị thay đổi. Trong FP, **state trước và sau** là hai giá trị tách biệt, có thể đưa vào log, so sánh hoặc kiểm thử:

~~~text
S0: Draft
S1: Pending
S2: Approved

S0, S1 vẫn quan sát đúng sau khi S2 được tạo.
~~~

Một implementation được phép dùng **local mutable buffer** trong quá trình xây giá trị, miễn không sửa source và không rò mutable reference. Tính thuần là **hành vi quan sát được**, không phải đếm số câu lệnh gán.

## 11. Lỗi có kiểu: chuyển sai không phải “trạng thái đặc biệt”

Khi cố `Approve` một `Draft`, không nên tạo `Approved(false)` hay `null`. Ta cần một **kết quả thất bại có nghĩa**:

~~~java
enum ErrorCode {
    INVALID_TRANSITION,
    NOT_OWNER,
    SELF_REVIEW,
    BACKDATED_ACTION,
    REVISION_EXHAUSTED
}

record DomainError(ErrorCode code, String message) {}
~~~

Một kiểu `Result<T>` có hai trường hợp:

~~~text
Result<T>
  = Ok(T)
  | Err(DomainError)
~~~

Ví dụ:

~~~text
decide(Draft, Approve(reviewer), timestamp)
   -> Err(INVALID_TRANSITION)

decide(Pending, Approve(owner), timestamp)
   -> Err(SELF_REVIEW)

decide(Pending, Approve(otherReviewer), timestamp)
   -> Ok(Decision(Approved(...), event))
~~~

**Lỗi từ chối chuyển trạng thái không phải biến thể trạng thái mới.** Nếu đưa `INVALID_TRANSITION` vào chính enum trạng thái, chương trình có thể vô tình lưu một aggregate “đang lỗi” như một pha nghiệp vụ bình thường.

### 11.1. Phân biệt lỗi dự kiến với lỗi lập trình

| Trường hợp | Cách xử lý thích hợp |
| --- | --- |
| Client cố duyệt yêu cầu đã hủy | `Err(INVALID_TRANSITION)` |
| Người tạo tự duyệt | `Err(SELF_REVIEW)` |
| Người khác cố hủy yêu cầu | `Err(NOT_OWNER)` |
| Action có `actorId=null` được tạo trực tiếp từ code | Constructor fail fast hoặc validate raw payload |
| Database timeout khi commit | Lỗi hạ tầng/transaction riêng |
| CAS thất bại do revision cũ | Conflict của lớp persistence, không phải trạng thái `Cancelled` |

Một `Result` chỉ giúp **biểu diễn các lỗi đã được dự kiến**. Nó không tự ngăn `OutOfMemoryError`, một callback ném exception hay transaction thất bại.

## 12. Java 17 `sealed` và giới hạn kiểm tra exhaustive

`sealed interface` giới hạn các lớp **được phép implement**, tạo một tập biến thể được biết trước trong cùng module/package phù hợp với quy tắc Java:

~~~java
sealed interface DecisionState
    permits Working, Done, Failed {}

record Working() implements DecisionState {}
record Done(String by) implements DecisionState {}
record Failed(String reason) implements DecisionState {}
~~~

Khi code tiêu thụ state:

~~~java
static String describe(DecisionState s) {
    if (s instanceof Working) {
        return "Đang làm";
    }
    if (s instanceof Done d) {
        return "Xong bởi " + d.by();
    }
    if (s instanceof Failed f) {
        return "Thất bại: " + f.reason();
    }
    throw new IllegalStateException("Unhandled state");
}
~~~

Trong **Java 17 không bật preview**, ta dùng `instanceof` pattern như trên. Compiler biết tập biến thể sealed, nhưng **chuỗi `if` không được compiler bảo đảm exhaustive** theo nghĩa pattern switch hiện đại. Nếu thêm một biến thể mới, reviewer cần cập nhật hàm `describe` và test. Pattern matching for `switch` mới xuất hiện dạng preview ở những bản Java trước khi được hoàn thiện ở phiên bản sau; **không dùng Java 21 switch pattern mà nói là code Java 17 mặc định**.

### 12.1. `sealed` không thay tính toàn phần của constructor

~~~java
record Done(String by) implements DecisionState {}
~~~

Vẫn có thể `new Done(null)` nếu constructor không validate. `sealed` giới hạn **các biến thể**, không tự bảo vệ **giá trị nội bộ từng biến thể**.

### 12.2. Hạn chế khả năng tạo trạng thái

Nếu muốn mọi đối tượng `Approved` chỉ do domain service được phép tạo, có thể:

- Đặt các implementation trong class bao ngoài với modifier **`private`** phù hợp.
- Chỉ expose API `decide`/factory và **không expose constructor** trực tiếp.
- Dùng `sealed` + `record` với invariant ở constructor, kiểm quyền ở boundary.
- Giữ type persistence/DTO riêng và **không cho deserialize bỏ qua validation**.

Không thể lấy một **serialized string `"APPROVED"`** rồi xem nó là bằng chứng đã qua phê duyệt đúng trình tự. Type-state trong JVM **không phải bằng chứng lịch sử hoặc authorization của database**.

## 13. Thiết kế trạng thái với metadata phiên bản

Nếu nhiều người cùng xử lý một yêu cầu, cùng lúc có thể có:

~~~text
Reviewer A đọc Pending, revision=7.
Reviewer B đọc Pending, revision=7.
Reviewer A duyệt -> Approved, revision=8.
Reviewer B từ chối -> Rejected, revision=8?
~~~

Nếu cả hai ghi đè nhau mà không kiểm xung đột, hệ thống có thể làm mất quyết định trước. Ta có thể gói:

~~~java
record Snapshot(long revision, ApprovalState state) {
    Snapshot {
        if (revision < 0) {
            throw new IllegalArgumentException("Negative revision");
        }
        java.util.Objects.requireNonNull(state);
    }
}
~~~

Hàm thuần `decide` tạo **candidate snapshot** có `revision+1`. Nhưng việc **candidate nào được commit** là trách nhiệm storage:

~~~text
read Snapshot(revision=7)
       |
       v
decide(...) -> candidate(revision=8)
       |
       v
CAS/UPDATE ... WHERE revision = 7
       |
     success? ----- no ---> conflict/retry/reload
       |
      yes
       v
persist candidate + audit/outbox
~~~

### 13.1. Đọc được hai state hợp lệ không có nghĩa commit được cả hai

`Approved` và `Rejected` là **hai biến thể hợp lệ về kiểu**; nhưng chúng không được **cùng là trạng thái hiện hành cho cùng một request/revision**. Atomic compare-and-set hoặc optimistic locking chặn lost update khi có tranh chấp.

### 13.2. Revision không phải bằng chứng quyền hạn

Nếu client biết revision mới nhất, điều đó **không** cho phép client tự duyệt. Authorization cần xác định actor, tenant, vai trò và chính sách truy cập. Đôi khi quyền thay đổi trong lúc request xử lý; shell phải đặt kiểm quyền tại một **thời điểm/transaction** phù hợp.

### 13.3. `long` cũng có giới hạn

Với `revision=Long.MAX_VALUE`, cộng 1 gây overflow. Domain có thể trả `Err(REVISION_EXHAUSTED)` hoặc dùng chiến lược epoch/version thích hợp. Không được âm thầm quay về số âm rồi dùng revision để kiểm optimistic concurrency.

## 14. Hiệu ứng được tạo thành dữ liệu, không chạy khi tính toán

Sau `decide`, thay vì gọi trực tiếp:

~~~java
// sendEmail(request.ownerId(), "Approved");
// auditRepository.write(...);
~~~

ta tạo một event như:

~~~text
TransitionEvent(
  requestId="REQ-01",
  from=DRAFT,
  to=PENDING,
  actorId="alice",
  occurredAt="2026-12-07T10:00:00Z",
  fromRevision=0,
  toRevision=1
)
~~~

`TransitionEvent` là **giá trị mô tả việc nên ghi nhận**, không phải bằng chứng tự động rằng event đã commit. Shell có thể:

1. Mở transaction.
2. Kiểm expected revision.
3. Lưu snapshot và event/outbox trong cùng transaction.
4. Commit.
5. Một worker khác phát notification từ outbox theo cơ chế retry/idempotency.

Với cách đó, chức năng core dễ test mà không cần database/email. Shell vẫn phải xử lý mất kết nối, duplicate delivery, authorization và consistency; **kiểu sum/record không làm các tác dụng phụ biến mất**.

## 15. Case study: phê duyệt yêu cầu chi tiêu

Ta thiết kế một state machine cho yêu cầu chi tiêu nội bộ, dùng **immutable values** và các trạng thái riêng thay cho bốn cờ. Mục tiêu là minh họa tư duy **lập trình hàm ở cấp mô hình dữ liệu**, không phải cung cấp một hệ thống thanh toán/phê duyệt đủ chính sách cho doanh nghiệp thật.

### 15.1. Những điều được giả định

- Một yêu cầu có ID, chủ sở hữu, mô tả, số tiền nguyên theo đơn vị nhỏ nhất và mã tiền tệ.
- Người tạo được `Submit` hoặc `Cancel` từ `Draft`.
- Người tạo được `Cancel` khi `Pending`.
- Người khác chủ sở hữu được `Approve`/`Reject` khi `Pending`, **sau khi shell đã xác thực quyền reviewer**.
- Reviewer không được tự phê duyệt yêu cầu do mình tạo.
- `Approved`, `Rejected`, `Cancelled` là các trạng thái kết thúc.
- Lý do từ chối/hủy không được blank.
- `Instant` thực hiện hành động do bên ngoài cung cấp và không được trước `submittedAt` đối với các quyết định trên `Pending`.
- Mọi chuyển hợp lệ tăng `revision` đúng 1, phát ra một `TransitionEvent` dạng **giá trị**.
- `decide` không tự gửi email, lưu DB hoặc sinh đồng hồ.

### 15.2. Những điều không được tự suy từ kiểu

Kiểu `ActorId("reviewer-1")` **không chứng minh** người đó đã đăng nhập hay có quyền. `Approve` không có nghĩa event đã commit. Mã tiền tệ `[A-Z]{3}` không có nghĩa mọi mã đều được hỗ trợ. Ví dụ cũng **không** triển khai thuế, chuyển đổi tiền, refund hoặc nhiều bước duyệt; nếu thêm chúng phải mở rộng đặc tả và test.

## 16. Mã Java 17 hoàn chỉnh: `TypedApprovalDemo`

Chương trình dưới đây là một tệp `TypedApprovalDemo.java` độc lập, dùng JDK 17 không cần preview features. Các kiểu bên trong là minh họa API ở phạm vi package; nếu đóng thành thư viện, cần cân nhắc **ẩn constructor/implementation state**, factory và ranh giới public API để tránh caller tạo state bypass workflow.

~~~java
import java.math.BigInteger;
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Function;

public final class TypedApprovalDemo {
    private TypedApprovalDemo() {}

    record ActorId(String value) {
        ActorId {
            value = Objects.requireNonNull(value, "actor").strip();
            if (value.isEmpty() || value.length() > 64) {
                throw new IllegalArgumentException("Invalid actor");
            }
        }
    }

    // Dữ liệu chung: tồn tại ở mọi trạng thái.
    record RequestData(
        String requestId,
        ActorId owner,
        String description,
        BigInteger amountMinor,
        String currency
    ) {
        RequestData {
            requestId = Objects.requireNonNull(
                requestId, "requestId"
            ).strip();
            Objects.requireNonNull(owner, "owner");
            description = Objects.requireNonNull(
                description, "description"
            ).strip();
            Objects.requireNonNull(amountMinor, "amountMinor");
            currency = Objects.requireNonNull(
                currency, "currency"
            ).strip();

            if (requestId.isEmpty() || description.isEmpty()
                    || amountMinor.signum() <= 0
                    || !currency.matches("[A-Z]{3}")) {
                throw new IllegalArgumentException(
                    "Invalid request data"
                );
            }
        }
    }

    // Một state thuộc đúng một biến thể.
    sealed interface State
        permits Draft, Pending, Approved, Rejected, Cancelled {
        RequestData request();
    }

    record Draft(RequestData request) implements State {
        Draft {
            Objects.requireNonNull(request, "request");
        }
    }

    record Pending(
        RequestData request,
        Instant submittedAt
    ) implements State {
        Pending {
            Objects.requireNonNull(request, "request");
            Objects.requireNonNull(submittedAt, "submittedAt");
        }
    }

    record Approved(
        RequestData request,
        Instant submittedAt,
        Instant approvedAt,
        ActorId approvedBy
    ) implements State {
        Approved {
            Objects.requireNonNull(request, "request");
            Objects.requireNonNull(submittedAt, "submittedAt");
            Objects.requireNonNull(approvedAt, "approvedAt");
            Objects.requireNonNull(approvedBy, "approvedBy");
            if (approvedAt.isBefore(submittedAt)
                    || approvedBy.equals(request.owner())) {
                throw new IllegalArgumentException(
                    "Invalid approval"
                );
            }
        }
    }

    record Rejected(
        RequestData request,
        Instant submittedAt,
        Instant rejectedAt,
        ActorId reviewedBy,
        String reason
    ) implements State {
        Rejected {
            Objects.requireNonNull(request, "request");
            Objects.requireNonNull(submittedAt, "submittedAt");
            Objects.requireNonNull(rejectedAt, "rejectedAt");
            Objects.requireNonNull(reviewedBy, "reviewedBy");
            reason = Objects.requireNonNull(
                reason, "reason"
            ).strip();
            if (rejectedAt.isBefore(submittedAt)
                    || reviewedBy.equals(request.owner())
                    || reason.isEmpty()) {
                throw new IllegalArgumentException(
                    "Invalid rejection"
                );
            }
        }
    }

    record Cancelled(
        RequestData request,
        Instant cancelledAt,
        ActorId cancelledBy,
        String reason
    ) implements State {
        Cancelled {
            Objects.requireNonNull(request, "request");
            Objects.requireNonNull(cancelledAt, "cancelledAt");
            Objects.requireNonNull(cancelledBy, "cancelledBy");
            reason = Objects.requireNonNull(
                reason, "reason"
            ).strip();
            if (!cancelledBy.equals(request.owner())
                    || reason.isEmpty()) {
                throw new IllegalArgumentException(
                    "Invalid cancellation"
                );
            }
        }
    }

    enum Phase {
        DRAFT, PENDING, APPROVED, REJECTED, CANCELLED
    }

    // Dành cho UI/reporting; không lưu thêm boolean isApproved.
    static Phase phase(State state) {
        Objects.requireNonNull(state, "state");
        if (state instanceof Draft) return Phase.DRAFT;
        if (state instanceof Pending) return Phase.PENDING;
        if (state instanceof Approved) return Phase.APPROVED;
        if (state instanceof Rejected) return Phase.REJECTED;
        if (state instanceof Cancelled) return Phase.CANCELLED;
        throw new IllegalStateException("Unhandled state");
    }

    record Snapshot(long revision, State state) {
        Snapshot {
            if (revision < 0) {
                throw new IllegalArgumentException(
                    "Negative revision"
                );
            }
            Objects.requireNonNull(state, "state");
        }
    }

    static Snapshot initial(RequestData request) {
        return new Snapshot(0, new Draft(request));
    }

    // Mỗi action chứa đúng dữ liệu cần cho hành động ấy.
    sealed interface Action
        permits Submit, Approve, Reject, Cancel {
        ActorId actor();
    }

    record Submit(ActorId actor) implements Action {
        Submit {
            Objects.requireNonNull(actor, "actor");
        }
    }

    record Approve(ActorId actor) implements Action {
        Approve {
            Objects.requireNonNull(actor, "actor");
        }
    }

    record Reject(
        ActorId actor,
        String reason
    ) implements Action {
        Reject {
            Objects.requireNonNull(actor, "actor");
            reason = Objects.requireNonNull(
                reason, "reason"
            ).strip();
            if (reason.isEmpty()) {
                throw new IllegalArgumentException(
                    "Blank rejection reason"
                );
            }
        }
    }

    record Cancel(
        ActorId actor,
        String reason
    ) implements Action {
        Cancel {
            Objects.requireNonNull(actor, "actor");
            reason = Objects.requireNonNull(
                reason, "reason"
            ).strip();
            if (reason.isEmpty()) {
                throw new IllegalArgumentException(
                    "Blank cancellation reason"
                );
            }
        }
    }

    enum ErrorCode {
        INVALID_TRANSITION,
        NOT_OWNER,
        SELF_REVIEW,
        BACKDATED_ACTION,
        REVISION_EXHAUSTED,
        STALE_REVISION
    }

    record DomainError(ErrorCode code, String detail) {
        DomainError {
            Objects.requireNonNull(code, "code");
            detail = Objects.requireNonNull(
                detail, "detail"
            ).strip();
            if (detail.isEmpty()) {
                throw new IllegalArgumentException(
                    "Error detail required"
                );
            }
        }
    }

    // Kết quả có kiểu: thành công hoặc lỗi nghiệp vụ dự kiến.
    sealed interface Result<T> permits Ok, Err {
        <U> Result<U> map(
            Function<? super T, ? extends U> mapper);

        <U> Result<U> flatMap(
            Function<? super T, ? extends Result<U>> mapper);
    }

    record Ok<T>(T value) implements Result<T> {
        Ok {
            Objects.requireNonNull(value, "value");
        }

        @Override
        public <U> Result<U> map(
                Function<? super T, ? extends U> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return new Ok<>(
                Objects.requireNonNull(
                    mapper.apply(value), "mapped value"
                )
            );
        }

        @Override
        public <U> Result<U> flatMap(
                Function<? super T, ? extends Result<U>> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return Objects.requireNonNull(
                mapper.apply(value), "mapped result"
            );
        }
    }

    record Err<T>(DomainError error) implements Result<T> {
        Err {
            Objects.requireNonNull(error, "error");
        }

        @Override
        public <U> Result<U> map(
                Function<? super T, ? extends U> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return new Err<>(error);
        }

        @Override
        public <U> Result<U> flatMap(
                Function<? super T, ? extends Result<U>> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return new Err<>(error);
        }
    }

    private static <T> Result<T> error(
            ErrorCode code, String detail) {
        return new Err<>(new DomainError(code, detail));
    }

    // Event là một giá trị để shell lưu sau khi commit.
    record TransitionEvent(
        String requestId,
        Phase from,
        Phase to,
        ActorId actor,
        Instant occurredAt,
        long previousRevision,
        long revision
    ) {
        TransitionEvent {
            Objects.requireNonNull(requestId, "requestId");
            Objects.requireNonNull(from, "from");
            Objects.requireNonNull(to, "to");
            Objects.requireNonNull(actor, "actor");
            Objects.requireNonNull(occurredAt, "occurredAt");
            if (requestId.isBlank()
                    || from == to
                    || previousRevision < 0
                    || previousRevision == Long.MAX_VALUE
                    || revision != previousRevision + 1) {
                throw new IllegalArgumentException(
                    "Invalid transition event"
                );
            }
        }
    }

    record Decision(
        Snapshot snapshot,
        TransitionEvent event
    ) {
        Decision {
            Objects.requireNonNull(snapshot, "snapshot");
            Objects.requireNonNull(event, "event");
            if (snapshot.revision() != event.revision()
                    || !snapshot.state().request().requestId()
                        .equals(event.requestId())
                    || phase(snapshot.state()) != event.to()) {
                throw new IllegalArgumentException(
                    "Decision does not reconcile"
                );
            }
        }
    }

    // FUNCTIONAL CORE: chỉ tính một quyết định mới.
    static Result<Decision> decide(
            Snapshot current,
            Action action,
            Instant occurredAt) {
        Objects.requireNonNull(current, "current");
        Objects.requireNonNull(action, "action");
        Objects.requireNonNull(occurredAt, "occurredAt");

        if (current.revision() == Long.MAX_VALUE) {
            return error(
                ErrorCode.REVISION_EXHAUSTED,
                "Revision limit reached"
            );
        }

        State before = current.state();
        State next;
        ActorId actor = action.actor();

        if (before instanceof Draft draft) {
            if (action instanceof Submit) {
                if (!actor.equals(draft.request().owner())) {
                    return error(
                        ErrorCode.NOT_OWNER,
                        "Only owner may submit"
                    );
                }
                next = new Pending(
                    draft.request(), occurredAt
                );
            } else if (action instanceof Cancel cancel) {
                if (!actor.equals(draft.request().owner())) {
                    return error(
                        ErrorCode.NOT_OWNER,
                        "Only owner may cancel"
                    );
                }
                next = new Cancelled(
                    draft.request(), occurredAt,
                    actor, cancel.reason()
                );
            } else {
                return error(
                    ErrorCode.INVALID_TRANSITION,
                    "Draft accepts Submit or Cancel"
                );
            }
        } else if (before instanceof Pending pending) {
            if (action instanceof Submit) {
                return error(
                    ErrorCode.INVALID_TRANSITION,
                    "Pending cannot be submitted again"
                );
            }
            if (occurredAt.isBefore(pending.submittedAt())) {
                return error(
                    ErrorCode.BACKDATED_ACTION,
                    "Action precedes submission"
                );
            }

            if (action instanceof Approve) {
                if (actor.equals(pending.request().owner())) {
                    return error(
                        ErrorCode.SELF_REVIEW,
                        "Owner cannot approve"
                    );
                }
                next = new Approved(
                    pending.request(),
                    pending.submittedAt(),
                    occurredAt,
                    actor
                );
            } else if (action instanceof Reject reject) {
                if (actor.equals(pending.request().owner())) {
                    return error(
                        ErrorCode.SELF_REVIEW,
                        "Owner cannot reject"
                    );
                }
                next = new Rejected(
                    pending.request(),
                    pending.submittedAt(),
                    occurredAt,
                    actor,
                    reject.reason()
                );
            } else if (action instanceof Cancel cancel) {
                if (!actor.equals(pending.request().owner())) {
                    return error(
                        ErrorCode.NOT_OWNER,
                        "Only owner may cancel"
                    );
                }
                next = new Cancelled(
                    pending.request(),
                    occurredAt,
                    actor,
                    cancel.reason()
                );
            } else {
                return error(
                    ErrorCode.INVALID_TRANSITION,
                    "Unsupported action from Pending"
                );
            }
        } else {
            return error(
                ErrorCode.INVALID_TRANSITION,
                "Terminal state cannot transition"
            );
        }

        long nextRevision = current.revision() + 1;
        Snapshot nextSnapshot = new Snapshot(
            nextRevision, next
        );
        TransitionEvent event = new TransitionEvent(
            before.request().requestId(),
            phase(before),
            phase(next),
            actor,
            occurredAt,
            current.revision(),
            nextRevision
        );
        return new Ok<>(new Decision(nextSnapshot, event));
    }

    // IMPERATIVE SHELL minh họa: publish một snapshot nguyên vẹn.
    static final class InMemoryApprovalStore {
        private final AtomicReference<Snapshot> current;

        InMemoryApprovalStore(RequestData request) {
            current = new AtomicReference<>(initial(request));
        }

        Snapshot snapshot() {
            return current.get();
        }

        // Một lần thử. Nếu reader giữ revision cũ: trả conflict.
        // Không ghi audit: store này chỉ là demo in-memory.
        Result<Decision> tryApply(
                long expectedRevision,
                Action action,
                Instant occurredAt) {
            Snapshot observed = current.get();
            if (observed.revision() != expectedRevision) {
                return error(
                    ErrorCode.STALE_REVISION,
                    "Snapshot revision changed"
                );
            }

            Result<Decision> candidate =
                decide(observed, action, occurredAt);
            if (candidate instanceof Err<?>) {
                return candidate;
            }

            if (candidate instanceof Ok<?> ok) {
                Decision decision = (Decision) ok.value();
                boolean committed = current.compareAndSet(
                    observed, decision.snapshot()
                );
                return committed
                    ? new Ok<>(decision)
                    : error(
                        ErrorCode.STALE_REVISION,
                        "Concurrent update won"
                    );
            }
            throw new IllegalStateException("Unknown Result");
        }
    }

    public static void main(String[] args) {
        ActorId alice = new ActorId("alice");
        ActorId bob = new ActorId("bob");
        RequestData request = new RequestData(
            "REQ-001", alice, "Mua sách kỹ thuật",
            BigInteger.valueOf(250_000), "VND"
        );
        Instant t0 = Instant.parse("2026-12-07T09:00:00Z");
        Instant t1 = Instant.parse("2026-12-07T10:00:00Z");

        Snapshot draft = initial(request);
        Result<Decision> submitted = decide(
            draft, new Submit(alice), t0
        );
        System.out.println(submitted);

        if (submitted instanceof Ok<?> ok) {
            Snapshot pending =
                ((Decision) ok.value()).snapshot();
            System.out.println(phase(draft.state())); // DRAFT
            System.out.println(phase(pending.state())); // PENDING

            System.out.println(decide(
                pending, new Approve(alice), t1
            )); // Err(SELF_REVIEW)

            System.out.println(decide(
                pending, new Approve(bob), t1
            )); // Ok(Approved, revision 2)
        }

        InMemoryApprovalStore store =
            new InMemoryApprovalStore(request);
        Snapshot old = store.snapshot();
        System.out.println(store.tryApply(
            0, new Submit(alice), t0
        )); // Ok, current revision 1.
        System.out.println(store.tryApply(
            old.revision(), new Cancel(alice, "Đổi ý"), t1
        )); // Err(STALE_REVISION)
    }
}
~~~

### 16.1. Vì sao code dùng `instanceof` thay vì `switch` pattern?

Java 17 hỗ trợ pattern matching cho `instanceof` dưới dạng ổn định. Pattern matching cho `switch` trên kiểu sealed ở Java 17 là **preview feature**, nên ví dụ không phụ thuộc `--enable-preview`.

`phase(State)` và `decide(...)` còn có nhánh dự phòng nếu gặp biến thể không xử lý. Khi mở rộng `State` hoặc `Action`, cần **đọc lại transition table, cập nhật code và test**; không nên suy rằng `if` chain tự được compiler kiểm exhaustive.

### 16.2. Vì sao có `RequestData` dùng chung?

`Draft`, `Pending`, `Approved`, `Rejected`, `Cancelled` đều giữ cùng một giá trị `RequestData` chứa các thành phần bất biến. Khi chuyển state, không cần `setSubmitted(true)` hay copy từng field. Có thể **chia sẻ reference** của dữ liệu nền mà không sợ một state sửa hộ state khác.

### 16.3. `Instant` làm transition tái lập được

Không gọi `Instant.now()` trong `decide`. Với cùng `Snapshot`, `Action` và `Instant` đã chọn, `decide` trả cùng `Result` theo **value equality**; điều này giúp unit test, replay, property testing và reasoning về lỗi.

### 16.4. Vì sao `Decision` chứa cả event?

Core tạo ra **giá trị trạng thái mới** và **giá trị sự kiện dự kiến** cùng một lúc. Constructor `Decision` kiểm revision, request ID và pha đích khớp nhau. Tuy nhiên, một `Decision` vẫn chưa phải lịch sử đã lưu: tính đúng về **transactional commit + outbox** phải được kiểm ở shell/database thực.

### 16.5. Ví dụ về giới hạn truy cập constructor

Trong chương trình trên, các record nằm ở phạm vi package để test cùng package có thể dựng fixture. Điều này cũng có nghĩa code khác trong cùng package có thể trực tiếp tạo `Approved` nếu constructor được phép truy cập. Với sản phẩm, có thể **ẩn biến thể trong class domain** và chỉ expose factory/transition:

~~~text
API công khai:
  RequestData.validated(...)
  Snapshot.initial(...)
  decide(snapshot,action,at)
  Snapshot.phase() / read-only projections

Implementation private:
  Draft, Pending, Approved, Rejected, Cancelled
~~~

`sealed` giới hạn subtype nhưng **không tự kiểm việc người dùng gọi constructor**. Việc bảo vệ tính hợp lệ của persisted state còn cần mapping/validation và hạn chế đường ghi ngoài API.

### 16.6. Một giới hạn được cố ý giữ riêng: authorization

Ví dụ cấm chủ đơn tự duyệt (`SELF_REVIEW`), nhưng `actor != owner` **không đủ** để chứng minh actor được cấp quyền xét duyệt, thuộc cùng tenant hay có hạn mức chi tiêu phù hợp. Điều đó phải được xác thực ở một **boundary tin cậy** và được truyền vào core qua một giá trị authorization đã kiểm tra, hoặc được kiểm trong transaction theo policy doanh nghiệp. Không lấy sự tồn tại của `ActorId` làm bằng chứng xác thực.

## 17. Phân tích từng tuyến chuyển trạng thái trong case study

### 17.1. `Draft -> Pending`

~~~text
Input:
  Snapshot(0, Draft(request))
  Submit(owner)
  occurredAt = 2026-12-07T09:00Z

Output:
  Ok(
    Snapshot(1, Pending(request, 09:00Z)),
    Event(DRAFT -> PENDING, actor=owner, 0 -> 1)
  )
~~~

`request` là **giá trị được dùng chung** giữa hai phiên bản; không có `draft.submitted=true`. Nếu người khác chủ cố `Submit`, trả `Err(NOT_OWNER)` và không tạo version mới.

### 17.2. `Pending -> Approved`

~~~text
Input:
  Snapshot(1, Pending(request, submittedAt=09:00Z))
  Approve(reviewer)
  occurredAt = 10:00Z

Điều kiện:
  reviewer != owner
  occurredAt >= submittedAt

Output:
  Ok(Snapshot(2, Approved(...)), Event(PENDING -> APPROVED))
~~~

Nếu reviewer chính là owner, trả `SELF_REVIEW`. Nếu thời gian là 08:00Z, trả `BACKDATED_ACTION`. **Không** chuyển sang `Approved` rồi gắn thêm cờ `hasError`.

### 17.3. `Pending -> Rejected`

`Reject(reviewer,reason)` bắt buộc có lý do và người xem xét; `Rejected` giữ **người xét, thời gian và lý do** trong chính biến thể. Điều này giúp UI hoặc audit xuất lý do mà không phải kiểm một `rejectionReason` nullable trên mọi trạng thái.

### 17.4. `Draft/Pending -> Cancelled`

Trong chính sách minh họa, chỉ **chủ yêu cầu** được hủy. `Cancelled` giữ thời điểm, người hủy và lý do; event ghi **pha nguồn** là `DRAFT` hoặc `PENDING`, nên không cần thêm cờ `wasSubmitted` vào `Cancelled` chỉ để đoán lịch sử.

Nếu sản phẩm cần thời điểm gửi sau khi hủy, có thể **bổ sung field phù hợp** hoặc tra lịch sử event có tính toàn vẹn, thay vì khôi phục bằng một cờ không được kiểm.

### 17.5. Trạng thái kết thúc

`Approved`, `Rejected`, `Cancelled` không nhận action mới trong **bảng của bài**. Từ những trạng thái đó, `decide` trả `Err(INVALID_TRANSITION)`. Nếu sau này nghiệp vụ cần “mở lại yêu cầu bị từ chối”, phải thêm **một action có tên, một cạnh chuyển và test**; đừng chỉ đặt `rejected=false`.

## 18. JUnit Jupiter: kiểm đúng trạng thái, không chỉ đúng chuỗi hiển thị

Với state machine, đơn vị kiểm thử quan trọng nhất là **cạnh chuyển hợp lệ** và **cạnh chuyển không hợp lệ**. Kiểm một `toString()` có chữ `Approved` không đủ: ta phải kiểm snapshot cũ, version mới, event và lỗi.

Đặt class test sau trong **cùng package** với `TypedApprovalDemo`, dùng **JUnit Jupiter 5**. Tài liệu thuộc STEP 4; mã kiểm thử được viết để minh họa, chưa chạy biên dịch hoặc JUnit trong lượt soạn nội dung này.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.time.Instant;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;
import org.junit.jupiter.api.Test;

class TypedApprovalDemoTest {
    private static final Instant T0 =
        Instant.parse("2026-12-07T09:00:00Z");
    private static final Instant T1 =
        Instant.parse("2026-12-07T10:00:00Z");

    private static TypedApprovalDemo.ActorId alice() {
        return new TypedApprovalDemo.ActorId("alice");
    }

    private static TypedApprovalDemo.ActorId bob() {
        return new TypedApprovalDemo.ActorId("bob");
    }

    private static TypedApprovalDemo.RequestData data() {
        return new TypedApprovalDemo.RequestData(
            "REQ-01", alice(), "Thiết bị học tập",
            BigInteger.valueOf(500_000), "VND"
        );
    }

    private static TypedApprovalDemo.Snapshot draft() {
        return TypedApprovalDemo.initial(data());
    }

    private static TypedApprovalDemo.Decision success(
            TypedApprovalDemo.Result<
                TypedApprovalDemo.Decision> result) {
        if (result instanceof TypedApprovalDemo.Ok<?> ok) {
            return (TypedApprovalDemo.Decision) ok.value();
        }
        fail("Expected Ok, got " + result);
        throw new AssertionError("unreachable");
    }

    private static TypedApprovalDemo.ErrorCode failureCode(
            TypedApprovalDemo.Result<?> result) {
        if (result instanceof TypedApprovalDemo.Err<?> err) {
            return err.error().code();
        }
        fail("Expected Err, got " + result);
        throw new AssertionError("unreachable");
    }

    private static TypedApprovalDemo.Snapshot pending() {
        return success(TypedApprovalDemo.decide(
            draft(), new TypedApprovalDemo.Submit(alice()), T0
        )).snapshot();
    }

    @Test
    void submitProducesPendingAndEventWithoutMutatingDraft() {
        var old = draft();
        var decision = success(TypedApprovalDemo.decide(
            old, new TypedApprovalDemo.Submit(alice()), T0
        ));

        assertEquals(TypedApprovalDemo.Phase.DRAFT,
            TypedApprovalDemo.phase(old.state()));
        assertEquals(TypedApprovalDemo.Phase.PENDING,
            TypedApprovalDemo.phase(decision.snapshot().state()));
        assertEquals(0, old.revision());
        assertEquals(1, decision.snapshot().revision());
        assertEquals(TypedApprovalDemo.Phase.DRAFT,
            decision.event().from());
        assertEquals(TypedApprovalDemo.Phase.PENDING,
            decision.event().to());
        assertEquals(T0, decision.event().occurredAt());
        assertEquals("REQ-01", decision.event().requestId());
    }

    @Test
    void draftCannotBeApprovedDirectly() {
        var result = TypedApprovalDemo.decide(
            draft(), new TypedApprovalDemo.Approve(bob()), T1
        );

        assertEquals(TypedApprovalDemo.ErrorCode.INVALID_TRANSITION,
            failureCode(result));
    }

    @Test
    void draftCanBeCancelledOnlyByOwner() {
        var old = draft();
        var success = success(TypedApprovalDemo.decide(
            old, new TypedApprovalDemo.Cancel(alice(), "Đổi ý"), T0
        ));

        assertEquals(TypedApprovalDemo.Phase.CANCELLED,
            TypedApprovalDemo.phase(success.snapshot().state()));
        assertEquals(TypedApprovalDemo.Phase.DRAFT,
            success.event().from());
        assertEquals(TypedApprovalDemo.Phase.CANCELLED,
            success.event().to());
        assertEquals(1, success.snapshot().revision());

        assertEquals(TypedApprovalDemo.ErrorCode.NOT_OWNER,
            failureCode(TypedApprovalDemo.decide(
                old, new TypedApprovalDemo.Cancel(bob(), "Đổi ý"), T0
            )));
    }

    @Test
    void submitByNonOwnerIsRejected() {
        assertEquals(TypedApprovalDemo.ErrorCode.NOT_OWNER,
            failureCode(TypedApprovalDemo.decide(
                draft(), new TypedApprovalDemo.Submit(bob()), T0
            )));
    }

    @Test
    void pendingCanBeApprovedByDifferentActor() {
        var old = pending();
        var decision = success(TypedApprovalDemo.decide(
            old, new TypedApprovalDemo.Approve(bob()), T1
        ));

        assertEquals(TypedApprovalDemo.Phase.PENDING,
            TypedApprovalDemo.phase(old.state()));
        assertEquals(TypedApprovalDemo.Phase.APPROVED,
            TypedApprovalDemo.phase(decision.snapshot().state()));
        assertEquals(2, decision.snapshot().revision());
        assertEquals(TypedApprovalDemo.Phase.PENDING,
            decision.event().from());
        assertEquals(bob(), decision.event().actor());
    }

    @Test
    void pendingCanBeRejectedWithReason() {
        var decision = success(TypedApprovalDemo.decide(
            pending(), new TypedApprovalDemo.Reject(
                bob(), "Thiếu chữ ký"
            ), T1
        ));

        assertEquals(TypedApprovalDemo.Phase.REJECTED,
            TypedApprovalDemo.phase(decision.snapshot().state()));
        var state =
            (TypedApprovalDemo.Rejected) decision.snapshot().state();
        assertEquals("Thiếu chữ ký", state.reason());
        assertEquals(bob(), state.reviewedBy());
    }

    @Test
    void pendingCanBeCancelledByOwner() {
        var decision = success(TypedApprovalDemo.decide(
            pending(), new TypedApprovalDemo.Cancel(
                alice(), "Không còn nhu cầu"
            ), T1
        ));

        assertEquals(TypedApprovalDemo.Phase.CANCELLED,
            TypedApprovalDemo.phase(decision.snapshot().state()));
        assertEquals(TypedApprovalDemo.Phase.PENDING,
            decision.event().from());
    }

    @Test
    void ownerCannotReviewOwnPendingRequest() {
        for (var action : List.of(
                new TypedApprovalDemo.Approve(alice()),
                new TypedApprovalDemo.Reject(
                    alice(), "Không hợp lệ")
            )) {
            assertEquals(TypedApprovalDemo.ErrorCode.SELF_REVIEW,
                failureCode(TypedApprovalDemo.decide(
                    pending(), action, T1
                )));
        }
    }

    @Test
    void pendingCannotBeSubmittedAgain() {
        assertEquals(TypedApprovalDemo.ErrorCode.INVALID_TRANSITION,
            failureCode(TypedApprovalDemo.decide(
                pending(), new TypedApprovalDemo.Submit(alice()), T1
            )));
    }

    @Test
    void actionBeforeSubmissionIsRejected() {
        var tooEarly = Instant.parse("2026-12-07T08:00:00Z");
        assertEquals(TypedApprovalDemo.ErrorCode.BACKDATED_ACTION,
            failureCode(TypedApprovalDemo.decide(
                pending(), new TypedApprovalDemo.Approve(bob()),
                tooEarly
            )));
    }

    @Test
    void terminalStatesRejectFurtherTransitions() {
        var base = pending();
        var approved = success(TypedApprovalDemo.decide(
            base, new TypedApprovalDemo.Approve(bob()), T1
        )).snapshot();
        var rejected = success(TypedApprovalDemo.decide(
            base, new TypedApprovalDemo.Reject(
                bob(), "Thiếu hồ sơ"
            ), T1
        )).snapshot();
        var cancelled = success(TypedApprovalDemo.decide(
            base, new TypedApprovalDemo.Cancel(
                alice(), "Đổi ý"
            ), T1
        )).snapshot();

        for (var state : List.of(
                approved, rejected, cancelled)) {
            assertEquals(TypedApprovalDemo.ErrorCode.INVALID_TRANSITION,
                failureCode(TypedApprovalDemo.decide(
                    state, new TypedApprovalDemo.Approve(bob()), T1
                )));
        }
    }

    @Test
    void twoPureCallsHaveEqualValues() {
        var old = pending();
        var action = new TypedApprovalDemo.Approve(bob());

        var first = TypedApprovalDemo.decide(old, action, T1);
        var second = TypedApprovalDemo.decide(old, action, T1);

        assertEquals(first, second);
        assertEquals(1, old.revision());
        assertEquals(TypedApprovalDemo.Phase.PENDING,
            TypedApprovalDemo.phase(old.state()));
    }

    @Test
    void rejectedConstructionMustCarryValidReason() {
        assertThrows(IllegalArgumentException.class,
            () -> new TypedApprovalDemo.Reject(bob(), " "));
        assertThrows(IllegalArgumentException.class,
            () -> new TypedApprovalDemo.Cancel(alice(), " "));
    }

    @Test
    void directStateConstructionStillChecksInvariants() {
        assertThrows(IllegalArgumentException.class,
            () -> new TypedApprovalDemo.Approved(
                data(), T0, T1, alice()
            ));
        assertThrows(IllegalArgumentException.class,
            () -> new TypedApprovalDemo.Rejected(
                data(), T0,
                Instant.parse("2026-12-07T08:00:00Z"),
                bob(), "Không duyệt"
            ));
    }

    @Test
    void revisionOverflowDoesNotWrap() {
        var old = new TypedApprovalDemo.Snapshot(
            Long.MAX_VALUE, draft().state()
        );

        assertEquals(TypedApprovalDemo.ErrorCode.REVISION_EXHAUSTED,
            failureCode(TypedApprovalDemo.decide(
                old, new TypedApprovalDemo.Submit(alice()), T0
            )));
    }

    @Test
    void failureSkipsDownstreamMappers() {
        var count = new AtomicInteger();
        TypedApprovalDemo.Result<Integer> bad =
            new TypedApprovalDemo.Err<>(
                new TypedApprovalDemo.DomainError(
                    TypedApprovalDemo.ErrorCode.INVALID_TRANSITION,
                    "Invalid transition"
                )
            );

        var mapped = bad.map(x -> {
            count.incrementAndGet();
            return x + 1;
        });
        var bound = bad.flatMap(x -> {
            count.incrementAndGet();
            return new TypedApprovalDemo.Ok<>(x + 1);
        });

        assertEquals(0, count.get());
        assertEquals(bad, mapped);
        assertEquals(bad, bound);
    }

    @Test
    void resultMapAndFlatMapObeyIdentityAndAssociativity() {
        Function<Integer, TypedApprovalDemo.Result<Integer>> add =
            x -> new TypedApprovalDemo.Ok<>(x + 2);
        Function<Integer, TypedApprovalDemo.Result<String>> label =
            x -> new TypedApprovalDemo.Ok<>("value=" + x);

        TypedApprovalDemo.Result<Integer> good =
            new TypedApprovalDemo.Ok<>(3);
        TypedApprovalDemo.Result<Integer> bad =
            new TypedApprovalDemo.Err<>(
                new TypedApprovalDemo.DomainError(
                    TypedApprovalDemo.ErrorCode.NOT_OWNER, "Not owner"
                )
            );

        for (var item : List.of(good, bad)) {
            assertEquals(item,
                item.map(Function.identity()));
            assertEquals(item,
                item.flatMap(x -> new TypedApprovalDemo.Ok<>(x)));
            assertEquals(
                item.flatMap(add).flatMap(label),
                item.flatMap(x -> add.apply(x).flatMap(label))
            );
        }
    }

    @Test
    void storeRejectsStaleRevisionWithoutOverwritingState() {
        var store = new TypedApprovalDemo.InMemoryApprovalStore(data());
        var old = store.snapshot();
        success(store.tryApply(
            old.revision(), new TypedApprovalDemo.Submit(alice()), T0
        ));

        var rejected = store.tryApply(
            old.revision(),
            new TypedApprovalDemo.Cancel(alice(), "Đổi ý"), T1
        );

        assertEquals(TypedApprovalDemo.ErrorCode.STALE_REVISION,
            failureCode(rejected));
        assertEquals(TypedApprovalDemo.Phase.PENDING,
            TypedApprovalDemo.phase(store.snapshot().state()));
        assertEquals(TypedApprovalDemo.Phase.DRAFT,
            TypedApprovalDemo.phase(old.state()));
    }

    @Test
    void competingReviewersCannotBothCommit() throws Exception {
        var store = new TypedApprovalDemo.InMemoryApprovalStore(data());
        success(store.tryApply(
            0, new TypedApprovalDemo.Submit(alice()), T0
        ));
        long expectedRevision = store.snapshot().revision();

        var ready = new CountDownLatch(2);
        var start = new CountDownLatch(1);
        var pool = Executors.newFixedThreadPool(2);

        try {
            Future<TypedApprovalDemo.Result<TypedApprovalDemo.Decision>>
                approve = pool.submit(() -> {
                    ready.countDown();
                    start.await();
                    return store.tryApply(
                        expectedRevision,
                        new TypedApprovalDemo.Approve(bob()), T1
                    );
                });

            Future<TypedApprovalDemo.Result<TypedApprovalDemo.Decision>>
                reject = pool.submit(() -> {
                    ready.countDown();
                    start.await();
                    return store.tryApply(
                        expectedRevision,
                        new TypedApprovalDemo.Reject(
                            new TypedApprovalDemo.ActorId("charlie"),
                            "Thiếu hồ sơ"
                        ), T1
                    );
                });

            assertTrue(ready.await(30, TimeUnit.SECONDS));
            start.countDown();
            var first = approve.get(30, TimeUnit.SECONDS);
            var second = reject.get(30, TimeUnit.SECONDS);

            int successes = 0;
            for (var result : List.of(first, second)) {
                if (result instanceof TypedApprovalDemo.Ok<?>) {
                    successes++;
                } else {
                    assertEquals(
                        TypedApprovalDemo.ErrorCode.STALE_REVISION,
                        failureCode(result)
                    );
                }
            }

            assertEquals(1, successes);
            assertEquals(2, store.snapshot().revision());
            assertTrue(
                TypedApprovalDemo.phase(store.snapshot().state())
                    == TypedApprovalDemo.Phase.APPROVED
                || TypedApprovalDemo.phase(store.snapshot().state())
                    == TypedApprovalDemo.Phase.REJECTED
            );
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

### 18.1. Tại sao phải kiểm cả event và snapshot?

Một implementation có thể đưa state sang `Approved` đúng, nhưng event lại ghi `from=DRAFT` hoặc `revision=9` sai. Nếu shell dùng event để audit hoặc gửi notification, dữ liệu phụ trợ không nhất quán dù UI nhìn thấy trạng thái đúng.

### 18.2. Vì sao old snapshot phải còn đọc được?

Nếu cập nhật sửa một object `Pending` tại chỗ, test có thể thấy `old` trở thành `Approved` sau khi commit. Đó là hành vi sai với mô hình **snapshot bất biến**. Trong ví dụ, `Snapshot` là record, các state và `RequestData` đều là value objects nên chuyển trạng thái chỉ tạo **giá trị mới**.

### 18.3. Test concurrency có giới hạn

Latch tạo cơ hội hai worker tranh chấp cùng expected revision, nhưng một lần test pass **không chứng minh mọi interleaving**. Tính đúng đắn của commit phụ thuộc ngữ nghĩa `AtomicReference.compareAndSet`. Khi làm với database thật, phải kiểm optimistic locking/transaction và các side effect phát sinh cùng commit.

### 18.4. Test không thay việc kiểm quyền

Test `ownerCannotReviewOwnPendingRequest` chỉ chứng minh ràng buộc **không tự duyệt**, không chứng minh `bob` có quyền pháp lý/nội bộ xét duyệt. API production cần test authorization ở shell hoặc đưa giá trị `AuthorizedReviewer` được tạo từ một boundary đáng tin vào core, cùng quy tắc freshness của quyền.

## 19. Kiểm thử theo bảng chuyển trạng thái

Ngoài các test riêng, có thể lập **bảng bao phủ**:

| State | Submit | Approve | Reject | Cancel |
| --- | --- | --- | --- | --- |
| Draft | Hợp lệ với owner | INVALID | INVALID | Hợp lệ với owner |
| Pending | INVALID | Hợp lệ với reviewer | Hợp lệ với reviewer | Hợp lệ với owner |
| Approved | INVALID | INVALID | INVALID | INVALID |
| Rejected | INVALID | INVALID | INVALID | INVALID |
| Cancelled | INVALID | INVALID | INVALID | INVALID |

Có 5 trạng thái và 4 loại action, tức **20 cặp state/action** ở cấp loại. Tối thiểu cần kiểm mỗi cặp đúng hoặc sai, rồi bổ sung **ràng buộc bên trong** cho actor, thời điểm, lý do và revision.

### 19.1. Các property quan trọng hơn một vài ví dụ

Với mọi input domain hợp lệ, trong phạm vi đủ tài nguyên:

~~~text
Nếu decide(s,a,t) = Ok(d):
  d.snapshot.revision = s.revision + 1
  d.event.previousRevision = s.revision
  d.event.revision = d.snapshot.revision
  d.event.from = phase(s.state)
  d.event.to = phase(d.snapshot.state)
  d.event.requestId = s.state.request.requestId
  d.snapshot.state.request = s.state.request
  s vẫn giữ nguyên giá trị

Nếu decide(s,a,t) = Err(error):
  Không có Decision mới được trả cho caller để commit.
  s vẫn giữ nguyên giá trị.
~~~

Lưu ý: với API chỉ trả `Result<Decision>`, việc không có Decision **không tự chứng minh hệ thống ngoài không ghi DB**. Đó là trách nhiệm gọi `decide` đúng cách và commit ở shell.

### 19.2. Sinh action với điều kiện hợp lệ

Generator có thể tạo:

- `Draft` với `Submit(owner)`, `Cancel(owner,nonBlankReason)`.
- `Pending` với `Approve(other)`, `Reject(other,reason)` và `Cancel(owner,reason)`.
- Terminal states với mọi action hợp lệ về cấu trúc.
- Time trùng submittedAt và time trước/sau submittedAt.
- Revision `0`, số trung bình và `Long.MAX_VALUE`.

Khi property fail, framework có thể shrink về chuỗi `Draft -> Pending -> Approve(owner)` để lộ lỗi **self-review**; hoặc `Draft -> Pending -> Approve(reviewer)` với một timestamp trước lúc gửi để lộ lỗi **thời gian**.

### 19.3. Đừng dựa hoàn toàn vào chính implementation để sinh expected

Nếu expected được lấy từ `phase(decide(...))` để lại so với chính `phase(decide(...))`, test không phát hiện gì. Hãy có một **reference transition table độc lập**, các ca rõ ràng tính tay, và invariant event/snapshot riêng để phát hiện implementation sai.

## 20. Typestate: chặn một số hành động ngay ở compile time

Mô hình `decide(Snapshot,Action)` kiểm trạng thái ở **runtime**. Dù caller đang có `Approved`, compiler vẫn cho gọi `decide(approved,new Approve(...))`, rồi hàm trả `Err(INVALID_TRANSITION)`.

Một hướng khác là **typestate**: trạng thái trở thành **type parameter** để một số thao tác chỉ khả dụng trên kiểu phù hợp.

### 20.1. Ví dụ typestate tối giản

~~~java
import java.util.Objects;

sealed interface PhaseTag permits DraftTag, SentTag {}
record DraftTag() implements PhaseTag {}
record SentTag() implements PhaseTag {}

record TypedDocument<S extends PhaseTag>(
    String id, S phase
) {
    TypedDocument {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(phase, "phase");
        if (id.isBlank()) {
            throw new IllegalArgumentException("Blank id");
        }
    }
}

final class DocumentActions {
    private DocumentActions() {}

    static TypedDocument<SentTag> submit(
            TypedDocument<DraftTag> draft) {
        return new TypedDocument<>(
            draft.id(), new SentTag()
        );
    }
}
~~~

Khi đó:

~~~java
TypedDocument<DraftTag> draft =
    new TypedDocument<>("DOC-1", new DraftTag());
TypedDocument<SentTag> sent = DocumentActions.submit(draft);

// KHÔNG BIÊN DỊCH:
// DocumentActions.submit(sent);
~~~

`submit` chỉ nhận `TypedDocument<DraftTag>`. Compiler không cho truyền `TypedDocument<SentTag>` vào đó. Đây là **bảo đảm kiểu tĩnh** hữu ích khi caller chắc chắn biết pha hiện tại.

### 20.2. Typestate không tự chứng minh lịch sử

Đoạn minh họa vẫn cho tạo:

~~~java
TypedDocument<SentTag> forged =
    new TypedDocument<>("DOC-1", new SentTag());
~~~

Nó **hợp lệ về kiểu** nhưng chưa chắc đã đi qua `submit`. Muốn bảo vệ chặt, cần **ẩn constructor/factory** hoặc API tạo giá trị có kiểm soát. Runtime reflection, deserialization hoặc dữ liệu database còn có thể đi qua các ranh giới khác nhau; không thể coi generics là cơ chế xác thực bảo mật.

### 20.3. Type erasure và collection nhiều trạng thái

Nếu cần giữ cùng lúc:

~~~text
TypedDocument<DraftTag>
TypedDocument<SentTag>
TypedDocument<ApprovedTag>
~~~

trong cùng một collection, Java generics bị **type erasure** và caller thường phải xử lý một kiểu bao quát rồi thu hẹp động. Đây là nơi **sealed ADT/runtime state machine** thường dễ triển khai hơn typestate thuần.

### 20.4. Chọn typestate ở đâu?

Typestate đáng cân nhắc khi:

- Chuỗi thao tác **ngắn và luôn có thứ tự rõ**.
- API là thư viện với caller biết trạng thái qua type, ví dụ `Builder<Incomplete>` và `Builder<Complete>`.
- Muốn compiler chặn thao tác `send()` trước khi `build()`/`validate()`.
- Có thể ẩn constructor và kiểm soát đường tạo đối tượng.

Runtime state machine phù hợp hơn khi trạng thái đến từ **database, event, HTTP, message queue**, phải chuyển giữa nhiều lựa chọn động hoặc phân quyền ở thời điểm runtime. Có thể **kết hợp hai phương pháp**: validated state ADT ở domain, typestate ở một vài API nội bộ quan trọng.

## 21. Một trạng thái không phải lúc nào cũng nằm trên một trục duy nhất

Xét đơn hàng thương mại điện tử:

~~~text
PaymentState:
  NotCharged | Authorized | Captured | Refunded

FulfillmentState:
  NotPacked | Packed | Shipped | Delivered
~~~

Hai quy trình có thể tiến triển độc lập ở một mức độ nhất định. Nếu gộp mọi trường hợp thành:

~~~text
CapturedAndPacked
CapturedAndShipped
AuthorizedAndPacked
RefundedAndDelivered
...
~~~

số biến thể tăng nhanh. Một lựa chọn rõ ràng hơn là **product của hai sum types**:

~~~java
record OrderProgress(
    PaymentState payment,
    FulfillmentState fulfillment
) {}
~~~

Mỗi trục được biểu diễn bằng `sealed`/`enum` tương ứng, còn **quy tắc kết hợp** được giữ ở policy:

~~~text
Không Ship khi payment chưa đạt điều kiện.
Không Capture hai lần cùng payment intent.
Không Refund tiền chưa Capture.
~~~

Nếu cần bảo đảm một số tổ hợp bị loại bỏ từ cấu trúc kiểu, có thể thiết kế một cấp aggregate/state khác. Nhưng không nên làm hierarchy hàng trăm lớp chỉ vì “không bao giờ dùng boolean”.

### 21.1. Trạng thái có tính trực giao

Ví dụ người dùng có **trạng thái tài khoản** và **tùy chọn nhận thông báo**. Trạng thái tài khoản có thể là sum type; tùy chọn thông báo là `Set<Channel>`. Việc mô hình hóa đúng cần hiểu **các chiều có loại trừ nhau hay không**, không dựa trên sở thích về cú pháp.

### 21.2. Khi nào trạng thái dẫn xuất không nên lưu?

Các field:

~~~text
isApproved = state instanceof Approved
canCancel = state instanceof Draft || state instanceof Pending
~~~

thường có thể **tính từ state và policy**. Nếu lưu chúng cùng `state`, cần cơ chế đồng bộ để không bị stale. Với FP, một hàm `canCancel(state,actor)` thuần dễ test hơn cờ `canCancel` cập nhật bởi nhiều handler.

### 21.3. Khi nào cần lưu dữ liệu dẫn xuất?

Một report có thể cần lưu **projection/cache** để truy vấn nhanh. Khi đó field như `isApproved` là **read model dẫn xuất có version**, không phải nguồn sự thật thứ hai trong aggregate. Phải có chiến lược rebuild/invalidation nếu nó lệch khỏi domain event/state.

## 22. Đọc trạng thái từ database và JSON: giới hạn của kiểu trong JVM

Một giá trị enum hoặc sealed record được tạo đúng trong JVM **không tự làm dữ liệu bên ngoài đúng**. Bản ghi từ database có thể chứa:

~~~json
{
  "status": "APPROVED",
  "approvedBy": null,
  "submittedAt": "2026-12-07T10:00:00Z",
  "approvedAt": "2026-12-07T09:00:00Z"
}
~~~

Nó mâu thuẫn ít nhất hai invariant: thiếu reviewer và `approvedAt` trước `submittedAt`. Nếu deserialize thẳng vào một DTO với nullable fields rồi đưa qua domain mà **không validate**, nhiều lợi ích của sum type sẽ bị vô hiệu hóa.

### 22.1. Ranh giới giải mã có kiểu

~~~text
JSON / DB Row / Event Payload
            |
            v
   parse fields, check schema version
            |
            v
   validate required fields/invariants
            |
       +----+----+
       |         |
       v         v
   Failure     Valid State
                 |
                 v
       Core transition/query
~~~

Một parser/mapper có thể trả `Result<State,DecodeError>` để phân biệt:

- Thiếu field bắt buộc.
- Status không được hỗ trợ.
- Timestamp không parse được hoặc sai thứ tự.
- `approvedBy` sai/thiếu khi `APPROVED`.
- Số tiền sai currency/giới hạn.
- Phiên bản schema không tương thích.

### 22.2. `switch` trên enum/string vẫn hữu ích

Với Java 17, `switch` thông thường trên string/enum là cú pháp ổn định:

~~~java
static String normalizedStatus(String rawStatus) {
    if (rawStatus == null) {
        throw new IllegalArgumentException("Missing status");
    }
    return switch (rawStatus) {
        case "DRAFT" -> "DRAFT";
        case "PENDING" -> "PENDING";
        case "APPROVED" -> "APPROVED";
        case "REJECTED" -> "REJECTED";
        case "CANCELLED" -> "CANCELLED";
        default -> throw new IllegalArgumentException(
            "Unsupported status: " + rawStatus
        );
    };
}
~~~

Đây mới kiểm **nhãn**, chưa dựng được một `Approved` đúng. Khi map sang state, vẫn cần kiểm những field riêng theo pha, constructor invariant, authorization và revision.

### 22.3. Dữ liệu hợp lệ về hình dạng chưa chứng minh chuỗi sự kiện

Một DB row `APPROVED` có đủ `approvedBy`, `approvedAt` hợp lệ vẫn **không chứng minh**:

- Người duyệt được cấp quyền lúc commit.
- Trạng thái trước đó thực sự là `PENDING`.
- Event được lưu đúng.
- Không có một commit cạnh tranh bị ghi đè.

Đó là lý do cần **transaction, audit/outbox, optimistic locking, access control** ngoài mô hình kiểu. Không dùng `record` như thay thế cho lịch sử xác thực.

### 22.4. Lưu state và event phải có cùng nguồn sự thật

Nếu cập nhật `state` thành `APPROVED` nhưng ghi audit event thất bại, hệ thống có thể mất bằng chứng duyệt. Nếu ghi event trước rồi transaction state rollback, ta có một event chưa xảy ra. Một lựa chọn điển hình là **lưu state và outbox/event trong cùng transaction**, rồi phát ra ngoài sau commit.

Một event gửi hai lần cần được downstream xử lý bằng **idempotency key**, deduplication hoặc giao thức cụ thể. Tính thuần của `decide` không bảo đảm exactly-once delivery.

## 23. API evolution: thêm một trạng thái không chỉ sửa enum

Giả sử nghiệp vụ bổ sung **`NeedsRevision`**: reviewer yêu cầu tác giả sửa hồ sơ rồi gửi lại. Để mở rộng có kiểm soát:

1. Thêm `NeedsRevision(RequestData,reviewer,reason,at)` vào sum type.
2. Cập nhật danh sách `permits` của sealed interface.
3. Thêm `RequestRevision` action cùng dữ liệu bắt buộc.
4. Thêm cạnh `Pending -> NeedsRevision`.
5. Xác định `NeedsRevision -> Pending` qua hành động `Resubmit`.
6. Cập nhật policy về quyền actor và timestamp.
7. Cập nhật `phase`, UI mapping, serializers, database schema.
8. Bổ sung các ca success/failure cho state mới trong test matrix.
9. Xác định cách dữ liệu cũ không có pha này được đọc.
10. Cập nhật event schema/version và consumer hiểu event mới.

Một compiler có hỗ trợ **exhaustive pattern switch** có thể giúp phát hiện vài nhánh chưa xử lý; với code `instanceof` Java 17 như bài, cần test/review để tránh fallback vô tình che state mới.

### 23.1. Tính tương thích public API

`sealed` tạo một tập biến thể đóng: code ngoài không thể tùy tiện thêm subtype. Đây là lợi thế cho tính nhất quán nhưng có đánh đổi khi muốn hệ plugin mở rộng state. Nếu nghiệp vụ thật sự cần extension bên ngoài, phải chọn thiết kế khác hoặc một extension point tách biệt.

### 23.2. Không làm UI độc lập với miền

UI có thể hiện `"Đã duyệt"`, `"Đang chờ"` theo `Phase`. Nhưng UI **không được tự đặt status mới** chỉ bằng thay label. Sự thật nghiệp vụ phải đến từ domain transition đã commit. Những nhãn hiển thị là projection, có thể dịch và thay đổi mà không sửa core.

### 23.3. Version hóa schema khác revision của một aggregate

`revision=8` là phiên bản **một yêu cầu cụ thể** trong workflow. `schemaVersion=3` là phiên bản **hình thức dữ liệu** dùng để serialize. Chúng không thay thế nhau; một yêu cầu revision 100 vẫn có thể được lưu theo schema version 2.

## 24. Đánh đổi: tính biểu đạt, số kiểu và chi phí thay đổi

So với `boolean`:

| Khía cạnh | Nhiều cờ boolean | `enum` đơn giản | Sealed sum of records |
| --- | --- | --- | --- |
| Code ban đầu | Ít class, nhiều điều kiện | Nhẹ, có tên pha | Nhiều type hơn |
| Trạng thái loại trừ nhau | Caller phải tự đồng bộ cờ | Có một nhãn | Có một biến thể |
| Dữ liệu riêng từng pha | Nullable fields/cờ phụ | Thường vẫn cần nullable | Chỉ ở subtype cần |
| Chuyển trạng thái hợp lệ | `if` phân tán | Cần policy riêng | Cần transition function riêng |
| Kiểm thử | Dễ bỏ sót tổ hợp cờ | Theo enum transitions | Theo state/action matrix |
| Version dữ liệu | Có nguy cơ stale flags | Gọn | Có thể gói immutable snapshot |
| Thêm trạng thái mới | Thêm cờ và invariant phức tạp | Thêm enum và switch | Thêm subtype + consumers |
| Serializers/ORM | Thường ánh xạ dễ, nhưng mâu thuẫn | Rõ status | Cần mapping biến thể |
| Team familiarity | Phổ biến nhưng rủi ro với domain phức tạp | Cao | Cần hiểu ADT/sealed/record |

### 24.1. Khi enum đủ

Nếu chỉ cần `ACTIVE`, `DISABLED`, `ARCHIVED`, không có field riêng và transitions ít, `enum Status` với hàm kiểm tra transition có thể là lựa chọn **đơn giản và đủ an toàn**.

### 24.2. Khi sealed rõ ràng hơn

Khi `Approved` cần `approvedBy`, `Rejected` cần `reason`, `Pending` cần `submittedAt`, và những dữ liệu ấy **không hợp lệ ở trạng thái khác**, sealed variants diễn đạt đúng điều đó trực tiếp.

### 24.3. Khi không nên ép toàn bộ thành một hierarchy

Một `Order` có nhiều khía cạnh như payment, shipment, communication preferences. Nếu chúng thật sự độc lập, dùng **product of sums** và policy quan hệ có thể sáng sủa hơn tạo `PaidPackedEmailSubscribedAndShipped` kiểu khổng lồ.

### 24.4. Độ lớn state-space vẫn tồn tại

Kiểu sum giảm **số trạng thái có thể biểu diễn vô nghĩa**, nhưng không tự làm nghiệp vụ đơn giản. Với nhiều policy, các trạng thái hợp lệ thực sự vẫn có thể rất nhiều; cần tách bounded contexts, giữ state machine nhỏ và kiểm ràng buộc giữa những trục thay vì che sự phức tạp sau một boolean mới.

### 24.5. Hiệu năng và cấp phát

Tạo `new Pending(...)` rồi `new Approved(...)` có thêm object so với mutate field. Nhưng immutable state:

- Giảm nguy cơ alias khi nhiều caller giữ snapshot.
- Dễ replay, compare và dùng trong pure function.
- Dễ chụp một version nhất quán cho reader concurrent.

Ngược lại, với vòng lặp hàng triệu bước cực nóng, object allocation/GC có thể đáng kể; đo bằng profiler/JMH và chọn kỹ thuật tối ưu phù hợp. Không khẳng định *sum type luôn nhanh hơn mutable flags*; ưu điểm chính là **ngữ nghĩa, khả năng kiểm chứng và ranh giới trạng thái**.

## 25. Những ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
| --- | --- |
| “Dùng boolean là sai trong FP.” | Boolean rất đúng cho predicate, sai khi thay một trạng thái nhiều biến thể có invariant. |
| “Có bốn cờ thì chắc chắn có 16 trạng thái nghiệp vụ.” | 16 tổ hợp biểu diễn được, nhưng nhiều tổ hợp không hợp lệ. |
| “Chỉ cần `record` là không thể có state sai.” | Record bất biến nhưng vẫn có thể mang nhiều cờ mâu thuẫn/field null. |
| “`sealed` giúp mọi action luôn hợp lệ.” | Sealed giới hạn subtype; transition policy còn cần kiểm trạng thái hiện hành. |
| “Subtype `Approved` chứng minh đã được duyệt hợp pháp.” | Constructor có thể được gọi/bypass; cần authorization, provenance và commit. |
| “Một `enum Status` luôn đủ cho mọi workflow.” | Field đặc thù theo trạng thái vẫn có thể nullable/sai invariant. |
| “Mọi boolean nên thành một subtype.” | Cờ độc lập và predicate vẫn có thể dùng boolean/Set. |
| “Không cần error type; chỉ return null nếu sai transition.” | Caller khó biết lý do và có nguy cơ NPE. |
| “Action và event giống nhau.” | Action là yêu cầu; event là kết quả đã được chấp nhận/commit theo giao thức. |
| “Tạo event trong core đồng nghĩa đã ghi audit.” | Event ở core chỉ là một giá trị; shell phải persist. |
| “Một hàm transition thuần không thể trả lỗi.” | Nó có thể trả `Result` bất biến và được quyết định bởi input. |
| “`Instant.now()` trong constructor không ảnh hưởng replay.” | Clock tạo đầu vào ẩn, cùng action có thể sinh output khác. |
| “`ActorId` có nghĩa actor được xác thực.” | Kiểu ID không chứng minh đăng nhập/role/tenant. |
| “Khác owner là đủ quyền approve.” | Cần chính sách quyền thực tế ở boundary đáng tin. |
| “`AtomicReference` tự giải quyết luật phê duyệt.” | CAS chống lost update ở reference, không quyết định ai được approve. |
| “Nếu hai candidate đều đúng kiểu thì được commit cả hai.” | Optimistic concurrency cần chặn stale revision. |
| “`List.copyOf` làm snapshot ORM nguyên tử.” | Copy cấu trúc không thay transaction/lock khi dữ liệu thay đổi đồng thời. |
| “Thêm một subtype sealed không cần sửa consumer.” | Projection, serializer, UI và bảng transition có thể cần cập nhật. |
| “Generic typestate bảo đảm người dùng không thể tạo state giả.” | Nếu constructor mở/deserialization bypass, lịch sử vẫn không được chứng minh. |
| “Typestate thay thế việc kiểm trạng thái runtime từ DB.” | Dữ liệu ngoài cần decode/validate trước khi vào domain. |
| “Bỏ field isApproved thì không được hỏi đã duyệt chưa.” | Hàm `state instanceof Approved` là predicate dẫn xuất hợp lệ. |
| “Cần một enum cho mọi tổ hợp payment và shipment.” | Nhiều trục độc lập nên mô hình hóa bằng product of sums và policy kết hợp. |
| “Dùng Result bảo đảm không bao giờ throw.” | Constructor, bug và runtime/resource failure vẫn có thể throw. |
| “Đúng domain state là tự đảm bảo email gửi một lần.” | Delivery, retry/idempotency thuộc shell/outbox. |

### 25.1. Hỏi thế nào khi review một thiết kế nhiều cờ?

Thay vì hỏi “có bỏ hết boolean chưa?”, hãy hỏi:

> **Những trạng thái nào loại trừ nhau, biến thể nào cần dữ liệu riêng, những chuyển đổi nào hợp lệ, và ai kiểm tra quyền cùng xung đột khi commit?**

Nếu câu trả lời đủ rõ, ta thường chọn được một thiết kế sum/product nhỏ gọn mà không đẩy mọi trách nhiệm vào một lớp khổng lồ.

## 26. Bài tập thực hành có lời giải

Các bài tập tăng dần từ nhận diện tổ hợp sai tới thiết kế API và kiểm thử state machine. Với những bài về phê duyệt, dùng **quy tắc minh họa của `TypedApprovalDemo`**, không tự suy từ quy trình của một tổ chức cụ thể.

### Bài 1 — Đếm tổ hợp cờ

Một `RequestFlags` có năm boolean: `submitted`, `approved`, `rejected`, `cancelled`, `archived`. Có bao nhiêu tổ hợp có thể biểu diễn nếu chưa đặt invariant?

**Lời giải:** \(2^5=32\) tổ hợp. Con số này **không** nói tất cả 32 trường hợp đều là trạng thái hợp lệ. Một số cờ như `archived` có thể độc lập với vòng đời, nên cần xác định miền nghiệp vụ trước khi thay bằng một sum type.

### Bài 2 — Phát hiện trạng thái mâu thuẫn

~~~java
record Flags(boolean approved, boolean rejected) {}
var x = new Flags(true, true);
~~~

**Câu hỏi:** `x` có hợp lệ về Java type không, và có hợp lệ nếu quy trình cấm duyệt và từ chối đồng thời không?

**Lời giải:** Hợp lệ về **type** vì constructor nhận hai boolean. Không hợp lệ theo **nghiệp vụ**. Dùng sum type `Approved | Rejected | Pending` giúp không có hai cờ true trên cùng một state.

### Bài 3 — Boolean blindness

~~~java
notifyUser(user, true, false, true);
~~~

Vì sao API khó review?

**Lời giải:** Không rõ ba giá trị lần lượt đại diện cho điều gì. Nếu chúng là lựa chọn loại trừ nhau, dùng `enum`/sealed state; nếu là các tùy chọn độc lập, dùng **options record** hoặc tập enum có tên. Không bắt buộc mọi tùy chọn phải thành state type.

### Bài 4 — Boolean đúng ngữ nghĩa

`boolean isEmpty(List<?> items)` có cần đổi thành sealed sum type không?

**Lời giải:** Không. Đây là predicate trả lời một câu hỏi đúng/sai rõ. Boolean phù hợp; bài học phản đối **dùng cờ để mã hóa một state machine nhiều biến thể**, không phản đối boolean nói chung.

### Bài 5 — Product type

`record Person(String name, int age)` là sum hay product type?

**Lời giải:** Là **product type**: mỗi `Person` chứa đồng thời `name` và `age`. Constructor còn phải kiểm invariant như tên khác rỗng, tuổi trong miền hợp lệ.

### Bài 6 — Sum type

`sealed interface AuthResult permits SignedIn, Denied` là mô hình kiểu gì?

**Lời giải:** Một **sum type** có hai lựa chọn. `SignedIn` và `Denied` có thể là hai record chứa dữ liệu riêng như session token/denial reason; mỗi lần nhận `AuthResult` chỉ thuộc một biến thể cụ thể.

### Bài 7 — Dữ liệu chỉ tồn tại trong trạng thái riêng

Vì sao nên cho `Rejected` chứa `reason` thay vì đặt `String rejectionReason` trong mọi `Request`?

**Lời giải:** Nhờ vậy API của `Rejected` luôn có nơi giữ lý do, còn `Draft/Pending/Approved` không mang field không có nghĩa. Constructor `Rejected` phải chặn `null`/blank. Với field nullable chung, caller phải kiểm nhiều cờ và null theo từng nhánh.

### Bài 8 — Enum đủ hay chưa?

Một job chỉ có nhãn `NEW`, `RUNNING`, `DONE`, không lưu progress hoặc dữ liệu khác theo pha. Nên bắt đầu bằng gì?

**Lời giải:** `enum JobStatus` thường đủ. Nếu sau này `RUNNING` cần `startedAt`, `DONE` cần `result` và `FAILED` cần `error`, hãy cân nhắc sum type với dữ liệu riêng, thay vì tăng dần nullable fields.

### Bài 9 — Hai trục trạng thái độc lập

Một đơn hàng vừa có `PaymentState`, vừa có `DeliveryState`. Nên tạo một enum cho mọi cặp tổ hợp không?

**Lời giải:** Không mặc định. Dùng **product của hai sum types** và chính sách kiểm quan hệ như “chỉ ship khi thanh toán đạt yêu cầu”. Một enum tổng hợp có thể phình theo tích số biến thể.

### Bài 10 — Predicate dẫn xuất

Viết `isApproved(State state)` từ kiểu trong case study.

**Lời giải:**

~~~java
static boolean isApproved(TypedApprovalDemo.State state) {
    return state instanceof TypedApprovalDemo.Approved;
}
~~~

Không lưu thêm một field `approved` trong `Snapshot`, vì nó đã được xác định từ biến thể state.

### Bài 11 — Chuyển sai từ Draft

`decide(initial(request), Approve(bob), at)` trả gì?

**Lời giải:** `Err(INVALID_TRANSITION)`. `Draft` chỉ nhận `Submit` hoặc `Cancel` theo bảng nghiệp vụ của bài.

### Bài 12 — Ai được Submit?

Người tạo request là `alice`. `Submit(bob)` trên `Draft` hợp lệ không?

**Lời giải:** Không, trả `Err(NOT_OWNER)`. Điều kiện này kiểm **quyền sở hữu trong snapshot**; hệ thống vẫn phải xác thực `bob` có thực sự là actor đang gọi API hay không.

### Bài 13 — Không tự duyệt

Request của `alice` đã `Pending`. `Approve(alice)` trả gì?

**Lời giải:** `Err(SELF_REVIEW)` theo rule minh họa. Tách rule khỏi một cờ `isOwner` lưu riêng vì chủ có thể được xác định từ `request.owner`.

### Bài 14 — Thời điểm sai

`Pending` có `submittedAt=10:00Z`; gọi `Reject(bob,reason)` với `occurredAt=09:00Z`. Kết quả?

**Lời giải:** `Err(BACKDATED_ACTION)`. Để giữ phép chuyển thuần và dễ test, `Instant` phải được truyền như một giá trị, không gọi `now()` bên trong.

### Bài 15 — Lý do trống

Vì sao `new Reject(bob,"  ")` phải bị từ chối ở constructor?

**Lời giải:** Trong domain, mọi `Reject` đều phải có lý do có nghĩa. Dùng `strip()` rồi kiểm blank; không tạo action hợp lệ về type nhưng vô nghĩa về nội dung. Với HTTP raw data, adapter nên trả lỗi validation dễ hiểu thay vì để exception constructor lọt ra response 500.

### Bài 16 — Action khác event

Client gửi `Approve(bob)` vào yêu cầu đã `Cancelled`. Có được phát event `APPROVED` không?

**Lời giải:** Không. Action là **đề nghị**; `decide` trả `Err(INVALID_TRANSITION)` nên không có `Decision` hợp lệ để commit. Event chỉ được ghi nhận sau giao thức chấp nhận/commit thành công.

### Bài 17 — Pure transition

Hai lần gọi `decide(s,action,Instant.parse("2026-12-07T10:00:00Z"))` với cùng values đầu vào nên có đặc tính nào?

**Lời giải:** Cùng **giá trị `Result` theo `equals`** và không sửa `s`, nếu các kiểu value bất biến và không có phụ thuộc ẩn. Không yêu cầu hai `Ok` là cùng object reference (`==`).

### Bài 18 — Vì sao truyền thời gian?

Nếu `decide` gọi `Instant.now()` khi tạo `Approved`, hậu quả gì?

**Lời giải:** Kết quả có thể khác khi chạy lại với cùng state và action; khó tái hiện lỗi và property test. Shell nên lấy clock rồi truyền một `Instant` vào core.

### Bài 19 — Revision tăng bao nhiêu?

`Snapshot(4,Pending)` được `Approve(bob)` hợp lệ. Revision và event sau chuyển là gì?

**Lời giải:** Snapshot mới revision **5**; event có `previousRevision=4`, `revision=5`, `from=PENDING`, `to=APPROVED`. Snapshot revision 4 cũ vẫn nguyên.

### Bài 20 — Lost update

Hai reviewer cùng đọc revision 5, một người approve và một người reject. Có nên cho cả hai ứng viên ghi thành current không?

**Lời giải:** Không. Optimistic `CAS`/`UPDATE WHERE revision=5` cho tối đa **một commit thành công**; người còn lại nhận conflict/reload. Cả hai candidate có thể đúng về kiểu nhưng chỉ một state được commit.

### Bài 21 — CAS không phải authorization

Người dùng không có quyền approve nhưng biết đúng revision. CAS thành công có chứng minh quyết định hợp pháp không?

**Lời giải:** Không. CAS chỉ kiểm reference/version đồng thời. Authorization, tenant scope, role và quy tắc xét duyệt phải được xác thực ở boundary tin cậy và có tính nhất quán với transaction.

### Bài 22 — Version overflow

`Snapshot.revision=Long.MAX_VALUE` được gọi `Submit(owner)`; hàm có được tăng lên số âm không?

**Lời giải:** Không. Code trả `Err(REVISION_EXHAUSTED)`. Hệ thống thật cần chiến lược version/epoch hoặc ID khác nếu miền thực sự có thể chạm giới hạn.

### Bài 23 — Typestate chặn lỗi nào?

~~~text
submit : TypedDocument<DraftTag> -> TypedDocument<SentTag>
~~~

Tại sao `submit(TypedDocument<SentTag>)` không biên dịch?

**Lời giải:** Phương thức đòi type parameter `DraftTag`, còn caller có `SentTag`. Đây là lỗi được phát hiện **trước runtime**, với điều kiện API đã khai báo generic đúng và không dùng raw types/unchecked casts.

### Bài 24 — Typestate và constructor giả

Một caller gọi trực tiếp `new TypedDocument<>("X",new SentTag())`. Typestate có chứng minh tài liệu từng được Submit không?

**Lời giải:** Không. Cần **ẩn constructor** hoặc factory có kiểm soát và validation từ storage; generics không là bằng chứng lịch sử hoặc tính hợp pháp của action đã commit.

### Bài 25 — Java 17 pattern matching

Java 17 không bật preview có viết `switch(state) { case Approved a -> ... }` như ví dụ Java 21 không?

**Lời giải:** Không dùng như cú pháp mặc định Java 17: pattern matching for `switch` ở Java 17 thuộc preview. Dùng `instanceof Approved a` hoặc `switch` thông thường trên enum. Không khẳng định chuỗi `if instanceof` tự được compiler kiểm exhaustive.

### Bài 26 — Database có thể chứa state sai

DB trả `status=APPROVED`, `approvedBy=null`, `approvedAt` trước `submittedAt`. Chỉ parse chuỗi `"APPROVED"` thành enum đã đủ không?

**Lời giải:** Chưa. Phải decode và validate **các field theo pha** trước khi tạo `Approved`; cũng cần kiểm phiên bản schema và dữ liệu có hợp lý không. Kiểu runtime không tự chứng minh quyền duyệt hay lịch sử commit.

### Bài 27 — Snapshot và lịch sử

`Cancelled` trong bài không lưu `submittedAt` dù việc hủy có thể đến từ `Pending`. Có thể suy lịch sử từ một cờ `wasSubmitted` không?

**Lời giải:** Có thể thêm dữ liệu lịch sử theo nhu cầu, nhưng cờ sẽ cần bảo vệ invariant và có thể lệch. `TransitionEvent.from` lưu pha nguồn của **chính lần hủy**, còn lịch sử đầy đủ cần event log/audit hoặc field domain được thiết kế rõ. Không suy từ trạng thái cuối rằng mọi dữ kiện lịch sử đã có.

### Bài 28 — Thêm `NeedsRevision`

Reviewer muốn yêu cầu tác giả sửa hồ sơ thay vì reject hẳn. Cần thay đổi gì?

**Lời giải:** Thêm subtype `NeedsRevision` với `reason/reviewer/at`, action `RequestRevision`, `Resubmit` nếu cần, các cạnh trong bảng, quyền actor, time rules, test matrix, serialization, UI, migration và event schema. Không chỉ bật cờ `needsRevision` trên `Pending`.

### Bài 29 — Thiết kế state theo một cờ độc lập

Một tài khoản đang `ACTIVE` có tùy chọn `marketingOptIn`. Có nên tạo hai subtype `ActiveMarketing` và `ActiveNoMarketing`?

**Lời giải:** Không nhất thiết. Nếu tùy chọn thực sự độc lập với trạng thái vòng đời, dùng `Account(LifecycleState, boolean marketingOptIn)` hoặc value object preferences. Chỉ đưa vào state machine nếu toggle có invariant/quyền/lịch sử riêng khiến nó trở thành quy trình nghiệp vụ cần được quản lý.

### Bài 30 — Refactor nhiều cờ thành mô hình kiểu

Cho API:

~~~java
record LegacyRequest(
    boolean submitted,
    boolean approved,
    boolean rejected,
    boolean cancelled,
    String reviewer,
    String reason
) {}
~~~

Hãy đề xuất mô hình tốt hơn và kiểm thử thiết yếu.

**Gợi ý lời giải:**

1. Dùng `RequestData` cho dữ liệu chung.
2. Dùng `sealed interface State` với `Draft`, `Pending`, `Approved`, `Rejected`, `Cancelled`, mỗi biến thể chứa field riêng và constructor bảo vệ invariant.
3. Tạo `Action` tương ứng cho `Submit`, `Approve`, `Reject`, `Cancel`.
4. Viết `decide(Snapshot,Action,Instant) -> Result<Decision>` **không sửa input**.
5. Dùng revision/CAS hoặc optimistic locking khi công bố state.
6. Kiểm đủ state/action matrix, self-review, reason blank, timestamp, stale revision, event consistency và old snapshot.
7. Đặt I/O, quyền actor, DB/audit, email và retry ở shell có transaction.

Mục đích không phải chỉ “thêm sealed interface”, mà là chuyển từ **một tập các cờ có thể mâu thuẫn** sang **một tập các giá trị có nghĩa và những phép chuyển hợp lệ có thể kiểm thử**.

## 27. Mẫu đánh giá thiết kế trước và sau refactor

Khi review một domain đang dùng nhiều cờ, đừng chỉ đếm **số class mới**. Hãy yêu cầu **phản ví dụ và bằng chứng**.

| Tiêu chí | Mô hình nhiều boolean | Mô hình kiểu + transition |
| --- | --- | --- |
| Tổ hợp `approved && rejected` | Có thể tạo nếu không tự kiểm | Không có hai field trên cùng biến thể |
| Lý do từ chối có bắt buộc? | `reason` có thể null ở mọi pha | `Rejected` có field bắt buộc + constructor check |
| Ai được duyệt? | Rule phân tán ở setter/service | Rule nằm ở transition + authorization boundary |
| Có thể bỏ qua Pending? | Setter có thể bật `approved` trực tiếp | API `decide` không cho `Draft -> Approved` |
| Có giữ được snapshot cũ? | Mutable object dễ đổi qua alias | State record bất biến tạo version mới |
| Hai reviewer cùng commit? | Dễ lost update nếu ghi đè | Revision/CAS hoặc optimistic DB transaction |
| Có audit rõ? | Có thể chỉ ghi trạng thái cuối | Decision trả event; shell commit theo policy |
| Mở rộng thêm trạng thái | Thêm boolean, tăng tổ hợp | Thêm biến thể/cạnh/consumer + tests |
| Đọc từ database | Có thể nạp cờ mâu thuẫn | Mapper dựng validated state và kiểm invariant |
| Chi phí phát triển | Ít type ban đầu | Nhiều type hơn, nhưng rõ hợp đồng |

### 27.1. Cách chấm một PR refactor

Có thể dùng ba mức:

- **Chưa đạt:** vẫn cho tạo trạng thái mâu thuẫn qua API bình thường, không có test nhánh lỗi hoặc event không khớp snapshot.
- **Đạt trong miền được định nghĩa:** state variants, transition policy và invariant rõ, test các cạnh và tách I/O; các giới hạn production được ghi nhận.
- **Sẵn sàng xem xét triển khai:** ngoài domain còn có schema/migration, authorization, optimistic locking, outbox, idempotency, monitoring và integration tests phù hợp.

Đừng dùng tổng điểm để bù một **blocker về quyền phê duyệt, lost update hoặc dữ liệu tài chính sai**. Một mô hình kiểu đẹp nhưng cho người không có quyền duyệt vẫn không được đưa vào production.

### 27.2. Một báo cáo review ngắn

~~~text
Use case: Request approval workflow

State variants:
  Draft | Pending | Approved | Rejected | Cancelled

Product fields:
  RequestData(requestId, owner, description, amount, currency)

State-specific fields:
  Pending: submittedAt
  Approved: approvedAt, approvedBy
  Rejected: rejectedAt, reviewedBy, reason
  Cancelled: cancelledAt, cancelledBy, reason

Actions:
  Submit | Approve | Reject | Cancel

Pure core:
  decide(snapshot, action, occurredAt) -> Result<Decision>

Effectful boundary:
  authenticate, authorize, read snapshot, commit,
  persist audit/outbox, publish notification

Concurrency:
  optimistic revision or CAS

Evidence:
  transition matrix tests, old snapshot immutable,
  event consistency, invalid constructors,
  stale revision and concurrent review tests

Limitations:
  no multi-stage review, withdrawal/reopen, payment,
  durable transaction, or role-based authorization demo
~~~

Đoạn report đủ để người khác hiểu **kiểu nào là nguồn sự thật**, ranh giới nào có tác dụng phụ, và còn thiếu những phần gì trước khi dùng cho hệ thống thật.

## 28. Checklist mô hình trạng thái nghiệp vụ bằng kiểu

### 28.1. Phân tích miền

1. **Có những trạng thái nghiệp vụ loại trừ nhau nào?**
2. **Những cờ hiện tại là trạng thái hay predicate dẫn xuất?**
3. **Có bao nhiêu tổ hợp cờ về mặt lý thuyết?**
4. **Những tổ hợp nào vô nghĩa hoặc trái chính sách?**
5. **Có chiều trạng thái nào thật sự độc lập cần giữ riêng không?**
6. **Dữ liệu chung của mọi pha đã được tách thành value object chưa?**
7. **Dữ liệu chỉ có ý nghĩa trong một pha đã đặt đúng biến thể chưa?**
8. **Mỗi biến thể đã kiểm null/blank/range/time invariant chưa?**
9. **Có field trùng lặp có thể dẫn xuất từ state không?**
10. **Có dùng enum đơn giản khi không cần subtype riêng không?**

### 28.2. Kiểu và chuyển trạng thái

11. **Có dùng `sealed interface`/record hoặc cấu trúc tương đương để giới hạn biến thể không?**
12. **Một caller có thể tạo `Approved` giả bằng constructor mở không?**
13. **Có bảng transition từ state/action sang state rõ ràng không?**
14. **Có action riêng với dữ liệu riêng thay vì các tham số boolean không?**
15. **Có ngăn đường chuyển trái nghiệp vụ như `Draft -> Approved` không?**
16. **Các trạng thái kết thúc có chính sách xử lý action rõ không?**
17. **Có phân biệt action được yêu cầu với event đã chấp nhận/commit không?**
18. **`decide` có nhận snapshot, action và context tường minh không?**
19. **Có lỗi `Result` có kiểu cho chuyển trạng thái sai không?**
20. **Có phân biệt lỗi miền dự kiến với bug/hạ tầng không?**

### 28.3. Purity, bất biến và quyền

21. **Mỗi transition có tạo state mới thay vì sửa object cũ không?**
22. **State và dữ liệu lồng bên trong có bất biến đủ sâu không?**
23. **Có tránh đọc clock/random/DB live ngay trong core không?**
24. **Có bắt `Instant`, policy và những đầu vào ảnh hưởng output thành giá trị rõ không?**
25. **Có test hai lần gọi cùng input cho cùng value equality không?**
26. **Có bảo đảm người gọi thật sự là actor đã xác thực không?**
27. **Có kiểm role, tenant, hạn mức và separation of duties ở boundary tin cậy không?**
28. **Có phân biệt `ActorId` với bằng chứng actor được cấp quyền không?**
29. **Có tách email/log/audit/persistence khỏi pure transition không?**
30. **Có kiểm effect chỉ xảy ra sau commit thành công không?**

### 28.4. Concurrency và persistence

31. **Có revision/version per aggregate không?**
32. **Có CAS/optimistic locking để tránh mất update khi hai reviewer tranh chấp không?**
33. **Có xử lý stale revision thành conflict thay vì âm thầm ghi đè không?**
34. **Có tránh overflow hoặc tái sử dụng revision nguy hiểm không?**
35. **Có transaction cho state và event/outbox cùng lúc không?**
36. **Có idempotency/retry cho notification và các side effect không?**
37. **Mapper DB/JSON có validate field theo từng pha trước khi dựng state không?**
38. **Có schema version riêng với revision của aggregate không?**
39. **Có kế hoạch migration khi thêm action/state mới không?**
40. **Có test integration cho quyền, transaction, concurrency và decoder không?**

Checklist chỉ hữu ích nếu gắn với **test, constraint hoặc phản ví dụ cụ thể**. Việc tick tất cả mà không đọc transition table hay không thử stale revision vẫn không chứng minh hệ thống đúng.

## 29. Tổng kết: dùng kiểu để diễn đạt lựa chọn, dùng hàm để bảo vệ chuyển đổi

Với nhiều cờ boolean, chương trình có thể biểu diễn vô số tổ hợp mâu thuẫn:

~~~text
RequestFlags:
  approved=true
  rejected=true
  cancelled=true
  reviewerId=null

=> Đối tượng có thể tạo, nhưng vô nghĩa với nghiệp vụ.
~~~

Với **sum type của các product type**:

~~~text
                  RequestState
                       |
          +------------+-------------+
          |            |             |
        Draft        Pending       Approved
          |            |             |
       RequestData  submittedAt   approvedBy,
                                 approvedAt

          +------------+
          |            |
        Rejected     Cancelled
          |            |
        reason       reason
        reviewer     cancelledBy
~~~

Mỗi giá trị ở đúng **một biến thể**, và các field riêng chỉ xuất hiện khi có nghĩa. `record` giúp diễn đạt giá trị bất biến; `sealed` làm tập biến thể có kiểm soát. Tuy nhiên, **không có kiểu nào thay hoàn toàn bảng transition, authorization, validation và transaction**.

Một phương pháp thiết kế thực dụng:

~~~text
1. Xác định các trạng thái loại trừ nhau.
2. Tách dữ liệu chung và dữ liệu riêng theo pha.
3. Chọn enum hoặc sealed sum type phù hợp.
4. Bảo vệ invariant của mỗi value object.
5. Ghi bảng chuyển trạng thái + action có kiểu.
6. Viết pure decide(snapshot, action, context).
7. Trả Result<Decision> thay vì sửa nhiều cờ.
8. Để shell kiểm quyền, commit và phát event.
9. Kiểm cả cạnh đúng/sai, snapshot, revision và race.
10. Khi mở rộng quy trình, cập nhật type + policy + test.
~~~

**Điểm cốt lõi của FUNCTIONAL_PROGRAMMING:** trạng thái không nhất thiết là một tập field có thể sửa, mà có thể là **một giá trị bất biến được mô tả rõ bằng kiểu**. Chuyển trạng thái khi đó là **một hàm từ trạng thái và hành động sang trạng thái mới hoặc lỗi có kiểu**. Nhờ cách thiết kế này, nhiều trường hợp sai trở nên **khó biểu diễn hơn**, logic được **tập trung và kiểm thử được**, còn tác dụng phụ được **cô lập tại nơi có giao thức bảo đảm**.

Hãy chọn mô hình theo **ngữ nghĩa nghiệp vụ**: dùng boolean cho một câu hỏi đúng/sai, `enum` cho lựa chọn đơn giản, `sealed`/sum type cho các pha có dữ liệu riêng, và typestate khi cần chặn lời gọi sai ngay lúc biên dịch. Sự cải thiện đến từ **hợp đồng rõ, giá trị bất biến và chuyển đổi có kiểm chứng**, không phải từ việc loại bỏ mọi chữ `boolean` khỏi mã nguồn.
