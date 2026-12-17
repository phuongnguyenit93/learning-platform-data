# Thiết kế quy tắc giải quyết xung đột theo nghiệp vụ

Trong ứng dụng Angular quản lý bất động sản cho thuê, hai người có thể cùng sửa một tin đăng, một người thay đổi giá thuê khi người khác đang xem trang, hoặc hai khách hàng cùng đặt một khung giờ tham quan còn đúng **một chỗ trống**. Các tình huống đều trông giống “dữ liệu đến không đúng thứ tự”, nhưng **quy tắc xử lý đúng không giống nhau**:

- Với hai thay đổi **mô tả** và **tiêu đề** độc lập, đôi khi có thể hòa giải bằng cách ghép hai thay đổi có kiểm chứng.
- Với **giá thuê**, một thay đổi bất ngờ có thể ảnh hưởng quyết định thương mại: cần xem lại báo giá và ý định người thao tác, không tự lấy giá có timestamp mới nhất.
- Với **suất đặt lịch cuối cùng**, chỉ backend có giao dịch nguyên tử mới có thể bảo đảm không nhận quá số chỗ. Client không được tự giải quyết bằng cách “ưu tiên người bấm trước” dựa trên đồng hồ trình duyệt.
- Với **lượt thích/yêu thích**, trạng thái mong muốn là “có” hoặc “không”, khác với lệnh toggle không có tính idempotent khi bị gửi lại.

Bài thuộc chương **Nhất quán dữ liệu**, module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Đề bài trực tiếp là **“Thiết kế quy tắc giải quyết xung đột theo nghiệp vụ”**.

Chúng ta không chỉ học cách bắt HTTP 409/412. Mục tiêu lớn hơn là **chuyển một yêu cầu nghiệp vụ thành chính sách xung đột có thể lập trình, quan sát, giải thích cho người dùng và kiểm thử được**. Một hệ thống đáng tin cậy phải giữ nguyên bất biến nghiệp vụ ngay cả khi hai trình duyệt thao tác đồng thời, response về ngược thứ tự, người dùng offline, hoặc một request đã được server xử lý nhưng response bị mất.

> **Phạm vi ví dụ:** Dữ liệu tin đăng, giá thuê, tên người thao tác, mã phiên bản và thời điểm đều là dữ liệu giả lập để học. Giá tiền ghi theo **VND/tháng**, số nguyên. Backend và API trong bài là hợp đồng minh họa, không phải dịch vụ thật. Các code snippets dùng TypeScript, Angular Signals, RxJS và NgRx theo phong cách hiện đại; cần đối chiếu phiên bản thực tế khi triển khai.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **race điều khiển luồng ở client** với **xung đột cập nhật dữ liệu trên server**.
2. Xác định bất biến, quyền thao tác, nguồn sự thật và tính nghiêm trọng của từng trường dữ liệu.
3. Lập ma trận quy tắc cho **chỉnh sửa nội dung**, **giá thuê**, **trạng thái tin đăng**, **đặt lịch**, **yêu thích** và **bản nháp offline**.
4. Giải thích vì sao **last-write-wins** và timestamp trên client không phải quy tắc mặc định an toàn.
5. Áp dụng optimistic concurrency bằng **strong ETag/`If-Match`**, revision và HTTP **412 Precondition Failed**.
6. Phân biệt 412 do phiên bản lỗi thời, 409 do quy tắc nghiệp vụ, 403 do quyền và 422 do dữ liệu không hợp lệ.
7. Thiết kế **three-way merge** từ bản gốc, bản người dùng sửa và phiên bản server mới nhất.
8. Chỉ cho tự hòa giải các trường độc lập theo **allowlist**, chuyển trường nhạy cảm hoặc cùng trường bị sửa khác nhau sang review.
9. Bảo đảm một tin đăng đã đóng không bị “hồi sinh” bởi response hoặc bản nháp cũ.
10. Thiết kế `PATCH` có precondition và backend transaction/conditional update để không mất cập nhật.
11. Bảo vệ quota/suất đặt lịch bằng **kiểm tra và cập nhật nguyên tử**, không dựa vào state local.
12. Dùng **idempotency key** cho command có thể bị gửi lặp mà không gây tác dụng nghiệp vụ hai lần.
13. Mô hình hóa giao diện `editing → saving → conflict/review → saved/error` mà không làm mất bản nháp.
14. Sử dụng Signals hoặc NgRx để quản lý các outcome, correlation ID và request ID theo đúng owner.
15. Chọn `switchMap` cho GET thay thế kết quả cũ, `exhaustMap`/`concatMap` hoặc policy keyed cho writes.
16. Kiểm thử kết quả cũ, HTTP 412/409, same-field conflict, disjoint-field merge, protected price và đóng tin đăng.
17. Phân biệt local optimistic state, server-confirmed state và báo giá/đơn đặt lịch đã xác nhận.
18. Thiết kế giao diện giải quyết conflict có so sánh bản gốc – bản đang sửa – bản server, không tự mất dữ liệu.
19. Xử lý nhiều tab, offline queue, thay đổi quyền, dữ liệu cache và thứ tự network không bảo đảm.
20. Viết một bộ unit/integration tests bảo vệ **bất biến nghiệp vụ**, không chỉ kiểm tra HTTP success.

## 1. Bối cảnh xuyên suốt: tin đăng, giá thuê và lịch xem nhà

Ta giả định một hệ thống quản lý tin đăng cho thuê có ba nhóm thao tác.

**A. Chỉnh sửa tin đăng:** Chủ nhà có thể sửa `title` và `description`, thêm thông tin đã được xác thực, rồi bấm Lưu. Hai phiên làm việc có thể mở cùng một tin đăng ở phiên bản cũ.

**B. Điều chỉnh giá:** Nhân sự được phân quyền có thể thay `monthlyRentVnd`. Giá của một đề nghị thuê đã được khách chấp nhận là **snapshot theo thỏa thuận**, không được cập nhật ngầm chỉ vì tin đăng thay giá.

**C. Đặt lịch tham quan:** Một khung giờ có `capacity=1`. Hai người có thể bấm “Xác nhận” gần như đồng thời; chỉ một yêu cầu hợp lệ được ghi nhận.

### 1.1. Fixture thống nhất

~~~ts
export type ListingStatus = 'open' | 'paused' | 'closed';

export interface ListingSnapshot {
  readonly id: string;
  readonly revision: number;
  readonly etag: string;
  readonly status: ListingStatus;
  readonly title: string;
  readonly description: string;
  readonly monthlyRentVnd: number;
}

export const listingV7: ListingSnapshot = {
  id: 'p1',
  revision: 7,
  etag: '"rev-7"',
  status: 'open',
  title: 'Studio gần hồ',
  description: 'Có ban công',
  monthlyRentVnd: 8_500_000,
};

export const listingV8: ListingSnapshot = {
  ...listingV7,
  revision: 8,
  etag: '"rev-8"',
  description: 'Có ban công và máy lạnh',
};

export const draftA = {
  title: 'Studio nhìn ra hồ',
  description: 'Có ban công',
  monthlyRentVnd: 8_500_000,
};
~~~

`revision` là số phiên bản trong business model; `etag` là validator HTTP kiểu opaque, đã bao gồm dấu ngoặc kép theo chuẩn header ở ví dụ. Đừng tự chuyển revision thành ETag nếu server không định nghĩa hợp đồng tương ứng.

### 1.2. Các actor và quyền giả định

| Vai trò | Có thể làm gì? | Không được mặc nhiên làm gì? |
| --- | --- | --- |
| Chủ nhà được ủy quyền | Chỉnh tiêu đề/mô tả tin đăng của mình | Sửa tin người khác, ghi đè vô điều kiện |
| Nhân sự quản lý giá | Đề xuất/duyệt giá theo chính sách | Ghi giá đã chấp nhận vào hợp đồng cũ |
| Người thuê | Yêu thích, gửi yêu cầu xem, chấp nhận báo giá | Sửa giá tin đăng, xác nhận chỗ khi đã hết |
| Hệ thống đặt lịch | Kiểm tra và xác nhận chỗ trong transaction | Dựa vào `slotsLeft` từ UI làm bằng chứng cuối |
| Quản trị được phân quyền | Đóng hoặc mở lại tin qua action chuyên biệt | Bỏ qua audit/invariants chỉ vì quyền cao |

Các quyền ở đây là **giả định của bài**. Backend phải kiểm tra quyền trong mỗi request, không tin một field `role` do client tự gửi.

### 1.3. Kết quả chờ đợi

- A sửa `title` dựa trên `listingV7`.
- B sửa `description` và lưu trước, server có `listingV8`.
- A gửi PATCH dựa trên ETag `"rev-7"` → server trả **412**.
- A tải phiên bản mới nhất, chạy chính sách so sánh ba bản. Vì thay đổi của A và B **không trùng trường** và hai trường thuộc allowlist, A có thể rebase title lên revision 8, nếu các bất biến khác vẫn hợp lệ.
- Nếu A sửa **giá thuê**, ngay cả khi B chỉ sửa mô tả, chính sách trong bài yêu cầu **review trước khi tiếp tục**.
- Nếu B đóng tin đăng, A **không được** tự mở lại tin chỉ bằng việc lưu draft cũ.

## 2. Định nghĩa “xung đột dữ liệu” theo nghiệp vụ

Không phải mọi response đến muộn đều là xung đột cần người dùng xử lý. Ta chia thành các nhóm:

| Nhóm | Ví dụ | Cách giải quyết chủ đạo |
| --- | --- | --- |
| **Stale read** | GET A về sau GET B | Hủy/loại A theo request identity |
| **Lost update** | A và B cùng sửa revision 7, B ghi đè A | Conditional write/ETag |
| **Concurrent independent edits** | A sửa title, B sửa description | Three-way merge có policy |
| **Same-field conflict** | A và B sửa title khác nhau | Cho user/owner chọn bản đúng |
| **Business invariant conflict** | Hai người đặt chỗ cuối cùng | Atomic transaction, 409 |
| **Authorization conflict** | Người sửa bị thu hồi quyền | Từ chối 403, không tự rebase |
| **Duplicate command** | Retry POST sau timeout | Idempotency key/dedup ở server |
| **State transition conflict** | Tin đã đóng nhưng client muốn ghi trạng thái cũ | Domain state machine, không revive |
| **Cache/version conflict** | GET snapshot cũ ghi lùi sau PATCH | Revision/invalidation/reconciliation |
| **Offline replay conflict** | Queue lệnh từ hôm trước khi business rule đổi | Revalidate khi đồng bộ, cần review |

### 2.1. Stale response khác lost update

~~~text
GET A -> GET B -> response B -> response A
~~~

`switchMap` có thể unsubscribe GET A; reducer có thể check request ID trước khi commit. Đây là **đúng luồng dữ liệu ở client**.

~~~text
Client A GET rev7
Client B GET rev7
Client B PATCH rev7 -> rev8
Client A PATCH rev7 -> ?
~~~

Trong trường hợp thứ hai, client A có thể vẫn là request “mới nhất” trên chính màn hình A nhưng dữ liệu đã bị sửa trên server. `switchMap` **không giải quyết được lost update**; phải có precondition nguyên tử ở backend.

### 2.2. Một version mới không tự có nghĩa là “người đó đúng”

Revision 8 chỉ nói server đã commit một thay đổi sau revision 7 theo thứ tự của **resource đó**. Nó không cho biết B có quyền chỉnh giá hay A cần bỏ bản nháp. Quy tắc nghiệp vụ phải quyết định phần nào có thể giữ, phần nào buộc người dùng xác nhận.

### 2.3. Xung đột có thể xảy ra dù hai fields khác nhau

Giả sử A đổi mô tả thành “Giá đã bao gồm phí dịch vụ” còn B đổi `monthlyRentVnd`. Dù khác fields, ý nghĩa thương mại có thể phụ thuộc nhau. Vì vậy **“khác trường thì luôn merge” là quy tắc thiếu an toàn**; chỉ merge các trường được nghiệp vụ xác nhận độc lập.

## 3. Bắt đầu từ bất biến, không bắt đầu từ operator RxJS

**Bất biến nghiệp vụ** (business invariant) là điều bắt buộc đúng sau mọi transaction đã commit, kể cả hai request song song.

| Invariant | Chủ sở hữu xác thực | Thao tác ảnh hưởng | Khi xung đột |
| --- | --- | --- | --- |
| Giá thuê không âm, theo bước giá quy định | Server domain validation | Sửa giá | 422 nếu dữ liệu sai |
| Chỉ người có quyền được sửa giá | Server authorization | Sửa giá | 403, không tự retry |
| Tin `closed` không nhận PATCH nội dung thường | Server state machine | Sửa/đóng tin | 409 hoặc 412 tùy nguyên nhân |
| Số chỗ đã xác nhận không vượt `capacity` | Transaction/DB | Đặt/hủy lịch | 409, không thể “merge” |
| Báo giá đã được chấp thuận giữ snapshot | Server contract/quote | Đổi giá tin | Không sửa ngược hợp đồng |
| Mỗi logical booking command chỉ ghi một lần | Server idempotency/unique key | Retry POST | Trả cùng kết quả hoặc fail rõ |
| Dữ liệu người thuê không lộ giữa tenant | Server authorization/isolation | Mọi thao tác | 403/404 theo policy |
| Cập nhật phải dựa phiên bản hợp lệ | Server conditional update | PATCH/DELETE | 412 nếu precondition không đúng |

### 3.1. Câu hỏi thiết kế đầu tiên

> Nếu hai thao tác xảy ra gần nhau, có kết quả nào **không bao giờ được phép tồn tại** hay không?

Với lịch tham quan capacity=1: không được có 2 booking confirmed. Với tin đóng: không được âm thầm mở lại bằng PATCH description. Với nháp title: có thể có hai candidate hợp lệ nhưng người dùng cần quyết định dùng cái nào.

### 3.2. Bất biến mạnh và dữ liệu có thể hòa giải

- **Mạnh / cần server transaction:** số chỗ, quyền thao tác, hợp đồng, thanh toán, phiên bản được phép ghi.
- **Có thể hòa giải khi xác minh độc lập:** title, description, preferences không nhạy cảm.
- **Local ephemeral:** trạng thái panel mở, input chưa submit, tab đang chọn — không cần biến thành xung đột server.
- **Event history:** lệnh lưu, xác nhận đặt chỗ — không được rút gọn thành một giá trị cuối nếu từng lần đều có tác dụng nghiệp vụ.

### 3.3. Khi một invariant trải qua nhiều resources

Ví dụ booking capacity và reservation record nằm ở hai bảng; kiểm tra capacity một nơi rồi INSERT ở nơi khác không cùng transaction có thể vi phạm invariant. Conditional write trên **mỗi riêng tin đăng** không đủ thay cho transaction đa bảng hoặc unique constraint đúng cấu trúc.

## 4. Ma trận quyết định: không có “một chiến lược cho mọi dữ liệu”

| Tài nguyên / lệnh | Loại dữ liệu | Khi cùng lúc xảy ra | Quy tắc đề xuất | Quyết định cuối |
| --- | --- | --- | --- | --- |
| Title | Text biên tập | Cả hai sửa cùng field khác nhau | Review, không blind overwrite | Người có quyền |
| Description | Text biên tập | Local sửa, remote không sửa field này | Auto-rebase nếu độc lập | Policy + CAS |
| Price | Giá thương mại | Có concurrent revision | Bắt xem lại giá/quote, không auto | Người được phép |
| Status closed | State transition | Draft cũ gửi lại | Closed thắng thao tác PATCH thường | Server |
| Slot tham quan | Counter có trần | Còn 1 slot, hai request | Atomic reserve, một thành công | DB transaction |
| Favorite | Preference theo người dùng | Add/remove lặp | Set desired state, idempotent | Server theo owner |
| Local form draft | Input tạm | Server cập nhật lúc đang gõ | Giữ draft, đánh dấu conflict | UI + user |
| Search query | State mới nhất | User gõ liên tiếp | Latest-only (`switchMap`) | Client UI |
| Save note command | Lệnh ghi | Double click | Single-flight/keyed policy | Client + server |
| Accepted quote | Snapshot có ràng buộc | Giá tin đổi sau chấp nhận | Giữ quote cũ, tạo offer mới | Server/hợp đồng |

### 4.1. Chọn “auto”, “review” hay “reject” bằng rủi ro

- **Auto-rebase** chỉ khi chứng minh được thay đổi độc lập, không làm sai invariant và backend còn bảo đảm precondition.
- **Review-required** khi có hai ý định hợp lệ nhưng không đủ thông tin để biết ý nào nên thắng (title/price).
- **Reject** khi yêu cầu vi phạm quyền, capacity, trạng thái đóng hoặc điều kiện hợp đồng.

Đây là ba **kết quả nghiệp vụ khác nhau**, không nên gộp thành một biến `hasConflict:boolean`.

### 4.2. Không đặt ưu tiên theo tốc độ mạng

“Request nào hoàn tất trước thì thắng” không phản ánh quyền hạn; mạng chậm không có nghĩa người dùng ít ưu tiên hơn. Nếu tổ chức có rule “đã được quản lý duyệt có quyền cao hơn đề xuất chưa duyệt”, rule đó phải được biểu diễn bằng **domain status/role đã kiểm chứng ở server**, không suy từ thời điểm response tới trình duyệt.

## 5. Nguồn sự thật và quyền giải quyết

Có ba tầng thường bị nhầm:

~~~mermaid
flowchart LR
  U[User draft] --> C[Client command]
  C --> S[Server validation + transaction]
  S --> V[Server-confirmed version]
  V --> D[Client cache / Signals / NgRx]
  D --> UI[ViewModel]
  S -->|409/412| X[Conflict outcome]
  X --> R[Review / Rebase]
  R --> C
~~~

### 5.1. Bản nháp là nguồn sự thật của **ý định chưa lưu**

User đã gõ một câu mô tả nhưng chưa lưu thì client **phải giữ nó**, kể cả server trả phiên bản mới. Nhận GET mới rồi `form.patchValue(server)` vô điều kiện là xóa ý định chưa commit.

### 5.2. Server là nguồn sự thật của **trạng thái đã xác nhận**

Client có thể tạm hiện “Đang lưu” hoặc optimistic preview, nhưng chỉ response thành công có version/ETag mới xác nhận một bản ghi được commit. Backend vẫn phải kiểm tra authorization, validation và transactions.

### 5.3. “Server wins” có nghĩa khác “người dùng mất nháp”

Nếu bản ghi đã đóng, server từ chối PATCH là đúng. Nhưng UI vẫn có thể giữ bản nháp trong bộ nhớ/cho phép sao chép hoặc tải bản nháp xuống theo policy, thay vì xóa mọi thay đổi người dùng đã nhập.

### 5.4. Tránh tin vào client role hoặc business timestamp

Không cho client gửi `role:'admin'` để “được ghi đè”; backend xác thực session/claims. Không để timestamp từ trình duyệt quyết định ai viết cuối cùng khi hai thiết bị lệch giờ. Nếu cần thời điểm pháp lý, dùng mốc do server xác lập và audit.

## 6. Thiết kế chính sách theo trường dữ liệu

Ta dùng một **allowlist** có thể review trong code và yêu cầu nghiệp vụ.

| Field | Người được chỉnh | Có auto-rebase khi ETag cũ? | Điều kiện bổ sung |
| --- | --- | --- | --- |
| `title` | Chủ tin đã xác thực | Có nếu server chưa sửa title | Tin còn open, không bị đổi policy |
| `description` | Chủ tin đã xác thực | Có nếu server chưa sửa description | Không làm sai quy tắc mô tả/giá |
| `monthlyRentVnd` | Vai trò quản lý giá | **Không trong bài này** | Phải xem giá hiện tại và quote liên quan |
| `status` | Workflow riêng | Không qua PATCH content | Chỉ transitions được cho phép |
| `revision/etag` | Server | Không editable | Chỉ dùng làm precondition |
| `confirmedCount` | Booking backend | Không editable | Transaction kiểm capacity |

### 6.1. Một trường “an toàn” vẫn có điều kiện

Title và description chỉ **được cho tự hòa giải** nếu có hợp đồng rằng việc đổi một trường không thay đổi cách hiểu của trường kia. Khi description chứa điều khoản giá, chính sách có thể yêu cầu review cả description khi price thay đổi.

### 6.2. Không đưa `status` vào generic PATCH

Một yêu cầu như:

~~~json
{"title":"Studio mới","status":"open"}
~~~

có thể vô tình mở lại tin đã bị đóng. Trong bài, PATCH nội dung chỉ chấp nhận những trường allowlist; `open/close` đi qua **command nghiệp vụ riêng** với quyền và transition guard.

### 6.3. Price thay đổi cần tôn trọng báo giá snapshot

Một khách đã chấp nhận quote có `monthlyRentVnd=8_500_000` phải tiếp tục thấy đúng quote/hợp đồng đã xác nhận, ngay cả khi listing công khai đổi thành 9.000.000. Không để selector đọc “giá mới nhất từ listing” rồi ghi lên hợp đồng đã chấp nhận.

## 7. Các phương án giải quyết xung đột và mức độ an toàn

### 7.1. Last-write-wins (LWW)

Một storage có thể chọn bản ghi có timestamp lớn nhất. LWW đơn giản nhưng **có thể làm mất thay đổi hợp lệ**; đồng hồ client có thể lệch; hành vi “ai gửi request sau thì thắng” có thể không phù hợp hợp đồng. LWW chỉ chấp nhận với dữ liệu **cho phép mất intermediate writes** và đã đánh giá rủi ro, ví dụ một preference không quan trọng với owner duy nhất.

### 7.2. Server-wins

Server giữ version hiện tại và từ chối client stale. Hợp lý cho quyền/trạng thái đóng/capacity. Nhưng UI vẫn cần chỉ rõ vì sao lưu thất bại và giữ bản nháp.

### 7.3. Client-wins hoặc force overwrite

Chỉ cân nhắc khi người dùng có **quyền nghiệp vụ** và đã được cảnh báo, server nhận một command riêng có audit/expected version thích hợp. Không “sửa 412 bằng cách bỏ `If-Match`” như một retry mặc định.

### 7.4. Three-way merge

So sánh **base**, **local draft** và **latest server** để biết trường nào được sửa phía nào. Chỉ hợp nhất thay đổi **không xung đột và được policy cho phép**. Nếu cùng field được sửa khác nhau, chuyển review.

### 7.5. CRDT / merge cấu trúc theo phép toán

Có thể dùng với một số dữ liệu cộng tác/offline (sets, counters, text editor) nếu **mô hình dữ liệu và phép toán** cho phép eventual convergence. Nhưng CRDT không tự bảo đảm “chỉ được đặt một suất cuối”, authorization hoặc tiền/hợp đồng. Tính hội tụ kỹ thuật không thay quy tắc nghiệp vụ.

### 7.6. Transaction và compare-and-set (CAS)

Với bất biến mạnh, backend phải kiểm tra precondition và cập nhật nguyên tử. Client có thể đề nghị hòa giải nhưng **server là nơi thực thi quyền và invariant**.

## 8. HTTP 409, 412 và các status khác cần phân biệt

| Status | Ý nghĩa thường dùng trong hợp đồng bài | Client nên làm gì? |
| --- | --- | --- |
| **200/204** | Command đã được chấp nhận/commit | Dùng server-confirmed version; xử lý body nếu có |
| **401** | Chưa được xác thực | Quy trình đăng nhập, không force overwrite |
| **403** | Không được phép làm việc này | Dừng, giải thích quyền |
| **404/410** | Resource không tồn tại/đã hết hiệu lực | Xử lý không thể sửa, bảo vệ draft |
| **409 Conflict** | Vi phạm quy tắc nghiệp vụ/transaction | Hiển thị kết quả nghiệp vụ, không tự merge |
| **412 Precondition Failed** | `If-Match`/precondition không đúng | Tải latest, phân loại conflict |
| **422 Unprocessable Content** | Payload hợp lệ cú pháp nhưng vi phạm validation | Hiển thị lỗi field, không retry mù |
| **428 Precondition Required** | Server yêu cầu conditional request | Bổ sung ETag đúng, không bypass |
| **429/503** | Rate limit/tạm thời không sẵn sàng | Backoff/retry theo chính sách và tính idempotent |

Các status phản ánh **hợp đồng API cụ thể**; 409 cũng có thể được server chọn cho stale version trong hệ thống khác. Ở bài này ta thống nhất: **412 cho ETag mismatch**, **409 cho domain invariant conflict** (ví dụ slot hết), **422 cho validation**.

### 8.1. 412 không có nghĩa cứ GET lại rồi ghi đè

ETag mismatch là dấu hiệu **phải đối chiếu lại ý định**. Client chưa biết field nào thay đổi hoặc giá/hợp đồng đã thay đổi ra sao. Chỉ sau khi tải latest và chạy policy mới quyết định auto-rebase, review hay reject.

### 8.2. 409 không giống “mạng chậm, thử lại ngay”

Hai người cùng đặt slot capacity=1: một người được xác nhận, người còn lại nhận 409. Retry cùng slot không làm capacity tăng. UI nên đề xuất **slot khác** hoặc danh sách chờ có quy tắc.

### 8.3. 403 không phải conflict để user tự chọn bản nào thắng

Nếu người dùng bị thu hồi quyền sửa giá, việc hiển thị nút “Ghi đè phiên bản server” không hợp lệ. Client không được giữ lệnh stale rồi retry bằng một header role tự chế.

### 8.4. Response phải có mã lỗi nghiệp vụ ổn định

Ngoài HTTP status, nên có machine-readable code như `SLOT_FULL`, `LISTING_CLOSED`, `PRICE_REVIEW_REQUIRED`, `STALE_VERSION`. UI dùng code này để chọn trải nghiệm đúng; **không parse message tự do** vì message có thể đổi ngôn ngữ.


## 9. Optimistic concurrency: `revision` và strong ETag

**Optimistic concurrency control** cho phép nhiều người đọc cùng lúc, nhưng chỉ nhận write nếu phiên bản server tại thời điểm commit còn đúng precondition. Nó không cần lock suốt thời gian user mở form.

### 9.1. Chuỗi có điều kiện

~~~mermaid
sequenceDiagram
  participant A as Editor A
  participant B as Editor B
  participant S as Server
  A->>S: GET p1
  S-->>A: revision 7, ETag "rev-7"
  B->>S: GET p1
  S-->>B: revision 7, ETag "rev-7"
  B->>S: PATCH description, If-Match "rev-7"
  S-->>B: 200, revision 8, ETag "rev-8"
  A->>S: PATCH title, If-Match "rev-7"
  S-->>A: 412 STALE_VERSION
  A->>S: GET p1
  S-->>A: latest revision 8
  Note over A: Three-way decision
  A->>S: PATCH title, If-Match "rev-8"
  S-->>A: 200, revision 9, ETag "rev-9"
~~~

Lượt PATCH cuối chỉ thực hiện **khi policy cho auto-rebase** và quyền vẫn hợp lệ. Nếu sửa giá hoặc cùng field có hai ý định khác nhau, flow chuyển sang review, không tự gửi PATCH cuối.

### 9.2. ETag là validator, không phải đồng hồ

Trong ví dụ, `ETag: "rev-7"` là **strong ETag** đại diện representation mà server định nghĩa. Không làm:

~~~ts
// Không đáng tin: dựng validator tùy tiện từ clock client.
const ifMatch = new Date().toISOString();
~~~

Không giả định `ETag` luôn bằng `revision` hay JSON hash của body. ETag là giá trị opaque do server cấp; client phải lưu và gửi lại **nguyên văn** để so precondition.

### 9.3. Header đúng hình thức

~~~http
PATCH /api/listings/p1
If-Match: "rev-7"
Idempotency-Key: edit-cmd-101
Content-Type: application/json

{"title":"Studio nhìn ra hồ"}
~~~

Nếu server đang có `ETag "rev-8"`, theo hợp đồng bài trả:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/json

{"code":"STALE_VERSION"}
~~~

Sau khi GET latest, client chỉ gửi patch title với `If-Match: "rev-8"` nếu pure resolver trả `auto-rebase`.

### 9.4. Strong vs weak ETag

Weak ETag có tiền tố `W/` và không có ý nghĩa thay thế trực tiếp strong validator cho `If-Match`. Server cần cung cấp validator phù hợp cho conditional writes. Nếu API trả `W/"rev-7"` nhưng yêu cầu `If-Match` strong, phải thống nhất lại contract thay vì tự bỏ `W/`.

### 9.5. ETag có thể bị thiếu trong Angular do CORS

Nếu backend khác origin, browser chỉ cho JavaScript đọc header `ETag` khi server cho phép qua CORS response exposure phù hợp, ví dụ `Access-Control-Expose-Headers: ETag`. Không dùng fallback `'*'` hay patch không điều kiện khi đọc ETag thất bại; coi đây là lỗi hợp đồng/API.

## 10. Three-way merge: ba góc nhìn không thể rút còn hai

Muốn biết field nào thực sự xung đột, cần:

- **Base (B):** snapshot user đã nhìn thấy khi bắt đầu chỉnh sửa.
- **Local draft (L):** giá trị user muốn lưu.
- **Latest server (S):** snapshot server sau người khác chỉnh.

### 10.1. Quy tắc per-field

| B | L | S | Giải thích | Quyết định chung cho field an toàn |
| --- | --- | --- | --- | --- |
| A | A | A | Không ai đổi | Giữ A |
| A | B | A | Chỉ local đổi | Có thể lấy B |
| A | A | B | Chỉ server đổi | Giữ B |
| A | B | B | Cả hai đạt cùng B | Không phải xung đột |
| A | B | C | Hai thay đổi khác nhau | Review |
| A | B | A, nhưng field nhạy cảm và revision mới | Không chắc hợp đồng thương mại | Review theo policy |

Nếu chỉ so Local với Latest, ta không phân biệt được Local có thật sự sửa hay chỉ giữ giá trị cũ. **Base là yếu tố làm nên three-way merge**.

### 10.2. Ví dụ hai trường độc lập

~~~text
                  TITLE                  DESCRIPTION
Base v7:           Studio gần hồ          Có ban công
Local A:           Studio nhìn ra hồ      Có ban công
Server v8:         Studio gần hồ          Có ban công và máy lạnh

Merged preview:    Studio nhìn ra hồ      Có ban công và máy lạnh
Patch gửi lại:     {title:"Studio nhìn ra hồ"}
Precondition:      If-Match: "rev-8"
~~~

Ta không gửi lại `description` cũ của A. Nếu gửi cả object Local A như một PUT toàn bộ, description B vừa sửa có thể bị mất; dùng PATCH tối thiểu là một phần của giải pháp.

### 10.3. Ví dụ same-field

~~~text
Base v7 title:     Studio gần hồ
Local A title:     Studio nhìn ra hồ
Server v8 title:   Studio có hồ bơi
~~~

Cả A và B đều sửa title khác nhau. Không có quy tắc kỹ thuật nào tự biết title nào “đúng”. Policy trong bài trả `review-required` cùng cả ba giá trị cho người có quyền chọn.

### 10.4. Ví dụ convergent edits

~~~text
Base v7 title:     Studio gần hồ
Local A title:     Studio nhìn ra hồ
Server v8 title:   Studio nhìn ra hồ
~~~

Nếu hai ý định trùng nhau, title đã ở giá trị mong muốn, **không cần gửi patch title lần nữa**. Với các fields khác còn thay đổi, vẫn phải xem chính sách các fields đó trước khi lưu.

### 10.5. Auto merge không đồng nghĩa “đã lưu”

Kết quả three-way merge chỉ là **quyết định local** về patch có thể thử gửi. Nó không vượt được `If-Match` của revision mới; từ lúc GET latest đến lúc PATCH, một client C có thể lại sửa tin, tạo 412 mới.

## 11. Thiết kế kiểu kết quả có giải thích, không trả boolean

Một resolver tốt không chỉ trả `true/false`. UI và các test cần biết **vì sao** auto/review/reject.

~~~ts
export interface ListingDraft {
  readonly title: string;
  readonly description: string;
  readonly monthlyRentVnd: number;
}

export type EditableField = keyof ListingDraft;

export type ListingPatch = Partial<ListingDraft>;

export type ReviewCode =
  | 'different-record'
  | 'unexpected-revision'
  | 'listing-not-editable'
  | 'same-field'
  | 'price-requires-review';

export interface ReviewIssue {
  readonly code: ReviewCode;
  readonly field?: EditableField;
}

export type RebaseDecision =
  | {
      readonly kind: 'already-applied';
      readonly latest: ListingSnapshot;
    }
  | {
      readonly kind: 'auto-rebase';
      readonly latest: ListingSnapshot;
      readonly patch: ListingPatch;
      readonly expectedEtag: string;
    }
  | {
      readonly kind: 'review-required';
      readonly latest: ListingSnapshot;
      readonly draft: ListingDraft;
      readonly issues: readonly ReviewIssue[];
    };
~~~

### 11.1. `already-applied` khác `auto-rebase`

Nếu server đã có tất cả giá trị user muốn, không cần PATCH thêm. Có thể báo “Các thay đổi đã có trên máy chủ” sau khi xác minh latest. Nếu còn một vài fields phải lưu, trả patch tối thiểu.

### 11.2. `review-required` không làm mất draft

Kết quả chứa **cả latest và draft**, cùng `issues`. UI giữ giá trị người dùng đã gõ và cho xem đối chiếu; không lập tức gán FormControl bằng latest.

### 11.3. Tránh sinh lỗi string tự do trong business rule

`code:'same-field'` ổn định cho tests/i18n/analytics; chuỗi “Hai người đang chỉnh…” là phần trình bày UI có thể dịch. Không parse nguyên văn error message từ HTTP để quyết định nghiệp vụ.

## 12. Viết pure function quyết định hòa giải

Hàm dưới đây được **chỉ gọi sau khi PATCH bị 412** và client đã GET latest. Nó không gọi HTTP, không dispatch Action, không đọc thời gian và không tự lưu.

~~~ts
// conflict-policy.ts
const editableFields: readonly EditableField[] = [
  'title',
  'description',
  'monthlyRentVnd',
];

export function decideStaleEdit(
  base: ListingSnapshot,
  draft: ListingDraft,
  latest: ListingSnapshot,
): RebaseDecision {
  if (base.id !== latest.id) {
    return {
      kind: 'review-required',
      latest,
      draft,
      issues: [{ code: 'different-record' }],
    };
  }

  // Server revision và ETag phải chứng minh đây là
  // một bản mới hơn theo contract của endpoint.
  if (
    latest.revision <= base.revision ||
    latest.etag === base.etag
  ) {
    return {
      kind: 'review-required',
      latest,
      draft,
      issues: [{ code: 'unexpected-revision' }],
    };
  }

  // Một PATCH nội dung thường không thể mở lại tin đã đóng
  // hoặc bỏ qua workflow khi tin bị tạm ngưng.
  if (latest.status !== 'open') {
    return {
      kind: 'review-required',
      latest,
      draft,
      issues: [{ code: 'listing-not-editable' }],
    };
  }

  const patch: {
    title?: string;
    description?: string;
    monthlyRentVnd?: number;
  } = {};

  const issues: ReviewIssue[] = [];

  for (const field of editableFields) {
    const before = base[field];
    const local = draft[field];
    const server = latest[field];

    // Người dùng không sửa field này.
    if (Object.is(local, before)) {
      continue;
    }

    // Cả local và server đã đạt cùng giá trị mong muốn.
    if (Object.is(local, server)) {
      continue;
    }

    // Price là field nhạy cảm: trên phiên bản stale,
    // không tự quyết định thay giá kể cả khác field.
    if (field === 'monthlyRentVnd') {
      issues.push({
        code: 'price-requires-review',
        field,
      });
      continue;
    }

    // Cùng field được hai bên sửa khác nhau.
    if (!Object.is(server, before)) {
      issues.push({
        code: 'same-field',
        field,
      });
      continue;
    }

    // Đúng field independent, chỉ local thay đổi.
    if (field === 'title') {
      patch.title = draft.title;
    } else if (field === 'description') {
      patch.description = draft.description;
    }
  }

  if (issues.length > 0) {
    return {
      kind: 'review-required',
      latest,
      draft,
      issues,
    };
  }

  if (Object.keys(patch).length === 0) {
    return {
      kind: 'already-applied',
      latest,
    };
  }

  return {
    kind: 'auto-rebase',
    latest,
    patch,
    expectedEtag: latest.etag,
  };
}
~~~

### 12.1. Điều kiện quan trọng: allowlist phải được nghiệp vụ duyệt

Trong lab, title và description được coi độc lập. Nếu hệ thống có constraint “title/description chứa điều khoản bắt buộc khớp giá”, phải bổ sung **cross-field validation** hoặc đưa các thay đổi có liên quan vào review. Pure function này là **một chính sách được chỉ định rõ**, không phải bộ merge “đúng cho mọi doanh nghiệp”.

### 12.2. Tại sao price được xử lý trước cùng-field conflict?

Nếu user muốn đổi giá trong khi server có revision mới, ta yêu cầu review **bất kể server có đổi giá hay chỉ đổi text**. Điều này phản ánh mức nhạy cảm của quyết định thương mại. Nếu price đã trùng với mong muốn ở latest, code coi đã hội tụ và không gửi lại giá; server vẫn phải kiểm tra quote/authorization của mọi thay đổi khác.

### 12.3. Không mutate input

Hàm không thay `base`, `draft` hay `latest`. Nó tạo `patch` mới. Sau khi nhận kết quả, caller có thể so reference/value trong unit test và lưu bản nháp chưa hòa giải.

### 12.4. Trong tình huống no local changes

Nếu draft bằng base, server đã đổi nhưng user không sửa gì, kết quả sẽ là `already-applied`; UI có thể làm mới baseline từ latest. Đó là **không cần write**, không phải ý định user đã ghi gì đó vào server.

### 12.5. Cẩn thận với giá trị dạng object/list

Thuật toán dùng `Object.is` trên primitive strings/numbers. Với nested objects, arrays, localized rich text hay collaborative documents, `Object.is` không phát hiện semantic equality/diff đúng ý nghĩa. Cần schema-aware comparator, patch ops hoặc policy riêng; không mở rộng generic bằng cách `JSON.stringify` tất cả fields.

## 13. Phân tích từng kết quả của resolver

### 13.1. Khác trường và an toàn: auto-rebase

~~~ts
const decision = decideStaleEdit(
  listingV7,
  draftA,
  listingV8,
);

expect(decision.kind).toBe('auto-rebase');

if (decision.kind === 'auto-rebase') {
  expect(decision.patch).toEqual({
    title: 'Studio nhìn ra hồ',
  });

  expect(decision.expectedEtag).toBe('"rev-8"');
}
~~~

Caller có thể gửi `PATCH {title:...}` với `If-Match: "rev-8"`, **không gửi lại mô tả cũ**.

### 13.2. Cùng trường sửa khác nhau: review

~~~ts
const remoteTitle = {
  ...listingV7,
  revision: 8,
  etag: '"rev-8"',
  title: 'Studio sát hồ',
};

const decision = decideStaleEdit(
  listingV7,
  draftA,
  remoteTitle,
);

expect(decision.kind).toBe('review-required');

if (decision.kind === 'review-required') {
  expect(decision.issues).toContain(
    jasmine.objectContaining({
      code: 'same-field',
      field: 'title',
    }),
  );
}
~~~

Hai giá trị title đều là đề xuất hợp lệ; UI phải cho so sánh với base và lựa chọn rõ ràng.

### 13.3. Giá thuê thay trong lúc người khác sửa: review

~~~ts
const priceDraft: ListingDraft = {
  title: listingV7.title,
  description: listingV7.description,
  monthlyRentVnd: 9_000_000,
};

const decision = decideStaleEdit(
  listingV7,
  priceDraft,
  listingV8,
);

expect(decision.kind).toBe('review-required');

if (decision.kind === 'review-required') {
  expect(decision.issues).toEqual([
    {
      code: 'price-requires-review',
      field: 'monthlyRentVnd',
    },
  ]);
}
~~~

Đơn vị là VND/tháng. Giá 9.000.000 trong fixture là yêu cầu local, **không được server công nhận** cho đến khi người có quyền xác nhận và conditional write thành công.

### 13.4. Tin đã đóng: không revive

~~~ts
const closedV8: ListingSnapshot = {
  ...listingV7,
  revision: 8,
  etag: '"rev-8"',
  status: 'closed',
};

const decision = decideStaleEdit(
  listingV7,
  draftA,
  closedV8,
);

expect(decision.kind).toBe('review-required');

if (decision.kind === 'review-required') {
  expect(decision.issues[0].code)
    .toBe('listing-not-editable');
}
~~~

`closed` không có nghĩa “cứ thêm `status:'open'` vào PATCH là sửa được”. Reopen cần command nghiệp vụ riêng có quyền và audit.

### 13.5. Cả hai đổi title thành cùng một giá trị

~~~ts
const converged: ListingSnapshot = {
  ...listingV7,
  revision: 8,
  etag: '"rev-8"',
  title: 'Studio nhìn ra hồ',
};

const decision = decideStaleEdit(
  listingV7,
  draftA,
  converged,
);

expect(decision.kind).toBe('already-applied');
~~~

Không cần gửi PATCH lần nữa. Tuy nhiên nếu còn thay đổi ở description, kết quả có thể là auto-rebase patch description.

## 14. Bản hợp nhất là **đề xuất**, không phải snapshot đã commit

Giả sử resolver trả:

~~~ts
const candidate = {
  ...decision.latest,
  ...decision.patch,
};
~~~

Đây chỉ là **preview**. Nó đang mang `revision/etag` của latest dù nội dung chứa thay đổi local chưa được server lưu, nên **không được** dùng `candidate` như `serverConfirmedSnapshot`.

### 14.1. Tách type khi cần kiểm soát trạng thái

~~~ts
interface MergePreview {
  readonly baseRevision: number;
  readonly expectedEtag: string;
  readonly proposedPatch: ListingPatch;
  readonly display: ListingDraft;
}

function toPreview(
  decision: Extract<
    RebaseDecision,
    { kind: 'auto-rebase' }
  >,
): MergePreview {
  return {
    baseRevision: decision.latest.revision,
    expectedEtag: decision.expectedEtag,
    proposedPatch: decision.patch,
    display: {
      title:
        decision.patch.title ??
        decision.latest.title,
      description:
        decision.patch.description ??
        decision.latest.description,
      monthlyRentVnd:
        decision.patch.monthlyRentVnd ??
        decision.latest.monthlyRentVnd,
    },
  };
}
~~~

### 14.2. Vì sao preview không đụng vào saved state?

Nếu UI đánh dấu `saved` ngay lúc tính preview, user có thể rời màn hình dù PATCH sau đó bị 412 hoặc 409 tiếp. Hãy để trạng thái “Đang gửi bản hợp nhất”, sau response 2xx + ETag mới mới chuyển `saved`.

### 14.3. Lần hòa giải tiếp theo vẫn có thể thất bại

Một client C có thể lưu revision 9 giữa lúc A GET revision 8 và PATCH. Khi đó A nhận thêm 412. Policy nên **giới hạn số lượt tự rebase** (ví dụ tối đa 1 lần) và chuyển review nếu tiếp tục có tranh chấp, thay vì loop không giới hạn.

## 15. Backend phải kiểm tra và cập nhật trong **cùng transaction**

Một check tách rời là không đủ:

~~~text
A: SELECT revision=7
B: SELECT revision=7
A: UPDATE -> revision=8
B: UPDATE -> revision=8   # lost update nếu không có guard
~~~

### 15.1. Conditional update minh họa

~~~sql
-- Pseudocode SQL: cú pháp RETURNING tùy hệ quản trị.
BEGIN;

-- Server xác thực actor và quyền sửa trước/sát thời điểm commit.
-- Server chỉ nhận fields allowlist đã được validate.

UPDATE rental_listings
SET
  title = :new_title,
  revision = revision + 1
WHERE
  id = :id
  AND revision = :expected_revision
  AND status = 'open'
RETURNING id, revision, title, description, monthly_rent_vnd;

-- Nếu không có row:
--   phân biệt không tồn tại/quyền, stale revision, closed;
--   rollback rồi trả status/code thích hợp.

COMMIT;
~~~

**Chú ý:** Đây là SQL minh họa cho PATCH title, không phải triển khai đầy đủ field-level patch, ETag, permission hoặc audit. Điều kiện compare-and-set nằm trong **UPDATE nguyên tử** (hoặc transaction có lock tương đương), không nằm trong một `SELECT` ở request trước rồi `UPDATE` không điều kiện sau.

### 15.2. Mapping ETag sang revision ở server

Server có thể sinh strong ETag từ revision và thông tin representation phù hợp; client **không** tự suy ra logic đó. Khi nhận `If-Match`, server phải so với validator hiện hành có kiểm tra theo quy tắc HTTP và transaction/cơ chế atomic tương ứng.

### 15.3. Khi row count = 0

Không tự coi mọi trường hợp là 412:

- Resource không tồn tại → 404/410 theo policy.
- Actor không được phép → 403/404 tùy chính sách tránh lộ resource.
- Tin không còn open → 409 `LISTING_NOT_EDITABLE`, hoặc 412 nếu validator cũng đã đổi; hợp đồng cần định nghĩa cách ưu tiên.
- Revision/validator không còn khớp → 412 `STALE_VERSION`.

Việc xác định lý do cũng phải tránh leak thông tin người dùng không được phép xem.

### 15.4. Server bảo vệ tất cả đường ghi

Nếu có REST PATCH, GraphQL mutation, job nền và admin tool cùng sửa tin, **mọi đường ghi** phải tuân thủ invariant/revision policy. Client NgRx reducer không thể bảo vệ database khỏi một đường cập nhật không có precondition.

### 15.5. Audit và transaction boundary

Audit record “ai, hành động gì, revision trước/sau, lý do cho override” nên gắn với transaction commit hoặc cơ chế outbox đáng tin cậy. Không dựa vào console client để làm bằng chứng thay đổi giá hay trạng thái tin.

## 16. Đặt chỗ cuối: conflict không thể giải bằng UI merge

Một khung giờ xem nhà có:

~~~ts
interface ViewingSlot {
  readonly slotId: string;
  readonly capacity: number;
  readonly confirmedCount: number;
  readonly status: 'open' | 'closed';
}
~~~

Fixture:

~~~text
slotId = slot-09
capacity = 1
confirmedCount = 0
status = open
~~~

Hai khách cùng bấm “Đặt lịch”. Nếu cả hai browser đọc `confirmedCount=0` rồi tự tăng và hiển thị đã xác nhận, **bất biến confirmedCount ≤ capacity có thể bị phá**.

### 16.1. Giao dịch tối thiểu minh họa

~~~sql
BEGIN;

-- Giao dịch phải chạy trên DB/lớp storage có
-- guarantee atomic/serialization tương ứng.
UPDATE viewing_slots
SET
  confirmed_count = confirmed_count + 1,
  revision = revision + 1
WHERE
  slot_id = :slot_id
  AND status = 'open'
  AND confirmed_count < capacity
RETURNING slot_id, confirmed_count;

-- 0 row: ROLLBACK, trả 409 SLOT_FULL/CLOSED.
-- 1 row: tiếp tục transaction.

INSERT INTO reservations (
  reservation_id,
  slot_id,
  actor_id,
  status
)
VALUES (
  :reservation_id,
  :slot_id,
  :actor_id,
  'confirmed'
);

-- Unique constraints và idempotency record phải
-- nằm trong cùng transaction hoặc protocol đáng tin.
COMMIT;
~~~

Nếu INSERT reservation thất bại, **transaction phải rollback cả phép tăng counter**. Việc dùng transaction không tùy biến theo số client; nó bảo đảm bất biến được giữ dưới các thao tác cạnh tranh theo consistency guarantee của storage engine.

### 16.2. UI có thể làm gì khi 409?

- Hiển thị “Khung giờ này đã hết chỗ”.
- Giữ các thông tin người dùng đã điền nhưng **không** đặt status confirmed.
- Tải các slot khác hoặc cho phép vào waitlist nếu sản phẩm hỗ trợ.
- Không tự giảm capacity, không force confirm, không retry vô hạn cùng slot.

### 16.3. Không dùng timestamp client để “ai đến trước”

Server/DB quyết định thứ tự commit theo transaction protocol. Đồng hồ client của hai người khác nhau; `Date.now()` không phải bằng chứng đặt chỗ trước. Nếu quy tắc công bằng yêu cầu queue/FIFO, backend phải cung cấp hệ hàng đợi/ordering rõ ràng.

### 16.4. Invariant có thể cần nhiều unique constraints

Ngoài capacity, hệ thống có thể yêu cầu “một người chỉ được một booking cùng slot”. Tạo unique key thích hợp (ví dụ `(slot_id, actor_id)` cho booking đang hiệu lực với partial uniqueness theo DB) hoặc check cùng transaction; capacity guard **không tự ngăn một người đặt hai chỗ** nếu capacity lớn hơn 1.


## 17. Idempotency: một lệnh nghiệp vụ không được tạo tác dụng hai lần

Giả sử người dùng bấm Đặt lịch, server đã xác nhận booking nhưng response bị mất. Client thấy timeout, thử lại. Nếu không có cơ chế idempotency, server có thể tạo **hai booking** hoặc tính phí hai lần.

### 17.1. Logical command và transport attempt

~~~text
User intent:     book slot-09 for user X
Command key:     book-1001
Transport #1:    POST with Idempotency-Key book-1001
Response:        lost / timed out
Transport #2:    POST with Idempotency-Key book-1001
Expected:        server returns recorded outcome,
                 not a second reservation
~~~

`Idempotency-Key` chỉ có tác dụng nếu **server triển khai** việc lưu/so request, có scope và TTL rõ. Gắn header vào request mà backend bỏ qua không làm lệnh idempotent.

### 17.2. Quy tắc key

- Tạo **key mới** cho một logical command mới.
- Dùng **cùng key** khi retry *chính request với cùng payload và ngữ nghĩa* do response bị mất.
- Scope key theo actor/tenant/endpoint theo thiết kế backend để tránh đụng nhau hoặc tái sử dụng sai.
- Server kiểm tra fingerprint của payload: **cùng key nhưng payload khác** phải bị từ chối rõ, không lấy kết quả cũ cho việc mới.
- Lưu kết quả/transaction outcome theo retention được công bố.
- Nếu rebase làm thay payload/ETag, đó có thể là **một write attempt với precondition mới**: dùng key mới theo contract và liên kết qua trace/original intent.

### 17.3. Điều gì `exhaustMap` không làm được?

`exhaustMap` ở client có thể bỏ lần click thứ hai khi request đầu đang pending; nó không xử lý trường hợp app bị reload, browser khác gửi cùng command, response thất lạc hoặc server đã commit trước khi client unsubscribe. **Idempotency phải được xác nhận ở backend.**

### 17.4. Favorite dùng “desired state” khi cần idempotent

~~~http
PUT /api/me/favorites/p1
Content-Type: application/json

{"favorite":true}
~~~

Có thể dùng `PUT` với ý định “đặt trạng thái favorite=true”, thay vì API `POST /toggle` gây đảo lại trạng thái khi retry. Backend vẫn phải thực thi quyền, tính idempotency theo representation và transaction thích hợp. Việc gửi lại cùng desired state không tạo một phép đảo thứ hai.

### 17.5. Đặt chỗ phải có cả idempotency và capacity guard

- **Capacity** bảo vệ tổng số chỗ được xác nhận.
- **Idempotency** bảo vệ một logical booking khỏi lặp lại.
- **Unique constraint** có thể bảo vệ một actor không tạo duplicate active reservation.

Ba quy tắc không thay thế lẫn nhau. Một flow đúng cần kiểm thử cả concurrent actors và retry của một actor.

## 18. Thiết kế state machine cho UI chỉnh sửa có xung đột

State giao diện phải phân biệt **dữ liệu đang chỉnh** với **dữ liệu server đã xác nhận**.

~~~ts
export interface EditorDocument {
  readonly base: ListingSnapshot;
  readonly draft: ListingDraft;
}

export type FailureCategory =
  | 'network'
  | 'server'
  | 'unauthenticated'
  | 'forbidden'
  | 'not-found'
  | 'validation';

export type EditorPhase =
  | { readonly kind: 'idle' }
  | {
      readonly kind: 'saving';
      readonly commandId: string;
      readonly expectedEtag: string;
    }
  | {
      readonly kind: 'saved';
      readonly revision: number;
    }
  | {
      readonly kind: 'conflict';
      readonly decision: RebaseDecision;
      readonly commandId: string;
    }
  | {
      readonly kind: 'domain-rejected';
      readonly code: 'LISTING_CLOSED' | 'PRICE_REVIEW_REQUIRED' | 'UNKNOWN';
    }
  | {
      readonly kind: 'failed';
      readonly category: FailureCategory;
    };
~~~

### 18.1. Chuyển trạng thái cho một lần lưu

~~~mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Saving: Người dùng bấm Lưu
    Saving --> Saved: 2xx + version mới
    Saving --> Conflict: HTTP 412 + GET latest
    Saving --> DomainRejected: HTTP 409
    Saving --> Failed: Network / 5xx
    Conflict --> Saving: Chấp nhận rebase hoặc chọn lại rồi lưu
    Conflict --> Idle: Giữ bản nháp, đóng panel review
    Failed --> Saving: Retry có policy
    Saved --> Idle: Người dùng sửa tiếp
~~~

**Không có mũi tên `Saving → Saved` chỉ vì local merge thành công.** Một PATCH mới phải được server commit và trả kết quả hợp lệ.

### 18.2. Draft phải sống qua HTTP 412

Khi 412, client không làm:

~~~ts
// Anti-pattern: ghi đè tất cả input người dùng.
form.patchValue(latest);
~~~

Thay vào đó, giữ `base/draft` riêng và trình bày `latest`. Nếu người dùng chấp nhận server version cho một field, đó là quyết định riêng được ghi nhận, không phải side effect của HTTP catch.

### 18.3. Loading theo command ID

Nếu có nhiều lệnh lưu nối tiếp, `saveSucceeded` của lệnh cũ không được làm nút Save của lệnh mới biến thành “Đã lưu”. Lưu `commandId` active trong phase và guard khi xử lý outcome.

### 18.4. Chọn chính sách khi user sửa tiếp trong lúc saving

Lab chọn **khóa các inputs của cùng editor khi `saving`** để tránh response thành công ghi đè một draft mới đang sửa. Nếu sản phẩm muốn cho chỉnh tiếp lúc pending, phải lưu snapshot draft theo `commandId` và chỉ cập nhật baseline/field dirty phù hợp sau response; không thể chỉ `this.draft.set(serverResponse)` vô điều kiện.

## 19. API adapter Angular: lấy ETag, PATCH có precondition

Chúng ta tách HTTP ra khỏi pure conflict policy. API này giả định backend trả **revision trong JSON body** và **strong ETag trong response header**.

~~~ts
// listing-api.ts
import { Injectable, inject } from '@angular/core';
import {
  HttpClient,
  HttpHeaders,
  HttpResponse,
} from '@angular/common/http';
import {
  Observable,
  map,
} from 'rxjs';

export type ListingBody = Omit<ListingSnapshot, 'etag'>;

export function decodeSnapshot(
  response: HttpResponse<ListingBody>,
): ListingSnapshot {
  const body = response.body;
  const etag = response.headers.get('ETag');

  if (
    body === null ||
    etag === null ||
    etag.startsWith('W/')
  ) {
    throw new Error(
      'Không có strong ETag hoặc body hợp lệ.',
    );
  }

  return {
    ...body,
    etag,
  };
}

@Injectable({ providedIn: 'root' })
export class ListingApi {
  private readonly http = inject(HttpClient);

  get(id: string): Observable<ListingSnapshot> {
    const url =
      '/api/listings/' + encodeURIComponent(id);

    return this.http.get<ListingBody>(
      url,
      { observe: 'response' },
    ).pipe(
      map(decodeSnapshot),
    );
  }

  patch(
    id: string,
    patch: ListingPatch,
    expectedEtag: string,
    commandKey: string,
  ): Observable<ListingSnapshot> {
    const url =
      '/api/listings/' + encodeURIComponent(id);

    const headers = new HttpHeaders({
      'If-Match': expectedEtag,
      'Idempotency-Key': commandKey,
    });

    return this.http.patch<ListingBody>(
      url,
      patch,
      {
        headers,
        observe: 'response',
      },
    ).pipe(
      map(decodeSnapshot),
    );
  }
}
~~~

### 19.1. Response body/ETag là một cặp

`decodeSnapshot` không dùng body cũ kèm ETag của request khác. Một response 2xx phải trả đúng snapshot đã commit cùng validator của snapshot đó. Nếu server trả 204 không body, cần thiết kế adapter khác (ví dụ đọc ETag và GET lại), thay vì cast `null as ListingBody`.

### 19.2. Không dùng `If-Match:'*'` làm cách “sửa lỗi”

Wildcard `If-Match:*` có ý nghĩa conditional khác và không bảo vệ khỏi overwrite theo revision mong muốn. Không sửa lỗi 412 bằng cách đưa `'*'` hoặc bỏ header trừ khi đó là **một command override riêng** có policy/authorization/audit rõ.

### 19.3. Dữ liệu response vẫn cần runtime validation nếu không tin cậy

Type generic trong `HttpClient.get<ListingBody>` không chứng minh JSON đúng shape. Production nên decode/check `id`, revision, monetary units và status ở boundary. Snippet trên chỉ minh họa ETag/HTTP flow; đừng xem nó là validation hoàn chỉnh.

### 19.4. Header qua CORS và tests

Nếu ETag không được expose qua CORS, `headers.get('ETag')` có thể trả null trong browser dù server có phát. Integration test cần phản ánh header này và backend CORS policy. Không tự sinh ETag ở client để test pass.

### 19.5. API adapter không dispatch NgRx action

`ListingApi` chỉ trả Observable; caller quyết định concurrency và state transition. Nếu service tự `subscribe()` rồi cập nhật UI, Effect/ComponentStore không còn sở hữu vòng đời request, việc chống kết quả đến muộn trở nên khó hơn.

## 20. Signals: một editor owner giữ snapshot, draft và phase

Mẫu component-scoped service giúp mỗi editor tab có vòng đời tách biệt. Bài này không yêu cầu toàn bộ state phải lên root NgRx Store; **bản nháp chưa lưu thường thuộc component/editor**, còn server-confirmed cache có thể dùng chung.

~~~ts
// listing-editor.state.ts — phần dữ liệu
import {
  DestroyRef,
  Injectable,
  computed,
  inject,
  signal,
} from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import {
  Subject,
  catchError,
  exhaustMap,
  map,
  of,
} from 'rxjs';
import {
  takeUntilDestroyed,
} from '@angular/core/rxjs-interop';

export function asDraft(
  snapshot: ListingSnapshot,
): ListingDraft {
  return {
    title: snapshot.title,
    description: snapshot.description,
    monthlyRentVnd: snapshot.monthlyRentVnd,
  };
}

export function diffDraft(
  base: ListingSnapshot,
  draft: ListingDraft,
): ListingPatch {
  const patch: {
    title?: string;
    description?: string;
    monthlyRentVnd?: number;
  } = {};

  if (draft.title !== base.title) {
    patch.title = draft.title;
  }

  if (draft.description !== base.description) {
    patch.description = draft.description;
  }

  if (draft.monthlyRentVnd !== base.monthlyRentVnd) {
    patch.monthlyRentVnd = draft.monthlyRentVnd;
  }

  return patch;
}

export interface SaveCommand {
  readonly commandId: string;
  readonly base: ListingSnapshot;
  readonly draft: ListingDraft;
  readonly patch: ListingPatch;
}

type SaveOutcome =
  | {
      readonly kind: 'success';
      readonly command: SaveCommand;
      readonly saved: ListingSnapshot;
    }
  | {
      readonly kind: 'stale';
      readonly command: SaveCommand;
      readonly latest: ListingSnapshot;
    }
  | {
      readonly kind: 'domain-rejected';
      readonly command: SaveCommand;
      readonly code:
        'LISTING_CLOSED' |
        'PRICE_REVIEW_REQUIRED' |
        'UNKNOWN';
    }
  | {
      readonly kind: 'failed';
      readonly command: SaveCommand;
      readonly category: FailureCategory;
    };

export function classifySaveFailure(
  error: unknown,
): FailureCategory {
  if (error instanceof HttpErrorResponse) {
    if (error.status === 401) {
      return 'unauthenticated';
    }

    if (error.status === 403) {
      return 'forbidden';
    }

    if (error.status === 404 || error.status === 410) {
      return 'not-found';
    }

    if (error.status === 422) {
      return 'validation';
    }

    if (error.status >= 500) {
      return 'server';
    }
  }

  return 'network';
}
~~~

### 20.1. Pure helpers không đọc state Signal

`asDraft` và `diffDraft` là hàm thuần, có thể test không cần Angular TestBed. Việc tính patch dựa trên **base** người dùng đã nhận ban đầu, không dựa vào một `latest` vừa được cập nhật mà chưa xử lý conflict.

### 20.2. Lưu command snapshot trước HTTP

`SaveCommand` chứa cả `base`, `draft` và `patch` tại thời điểm user bấm Lưu. Nếu input được phép sửa trong lúc pending, callback vẫn biết nó đang xác nhận **bản draft nào**, không đọc nhầm một biến mutable `currentDraft` đã thay.

### 20.3. Ý nghĩa của `commandId`

Trong lab, `commandId` được caller cấp như `edit-101` và chuyển làm idempotency key; trong production cần generator đủ uniqueness theo contract backend. Cùng logical request được retry sau lỗi transport dùng key theo policy server; nếu rebase làm thay payload/ETag, tạo **key mới** để tránh tái sử dụng cùng key với payload khác.

## 21. Signals + RxJS: xử lý save, stale, review theo owner

Tiếp tục xây service ở mục 20:

~~~ts
// listing-editor.state.ts — nối tiếp
@Injectable()
export class ListingEditorState {
  private readonly api = inject(ListingApi);
  private readonly destroyRef = inject(DestroyRef);

  private readonly _document =
    signal<EditorDocument | null>(null);

  private readonly _phase =
    signal<EditorPhase>({ kind: 'idle' });

  readonly document = this._document.asReadonly();
  readonly phase = this._phase.asReadonly();

  readonly dirty = computed(() => {
    const doc = this._document();

    return doc !== null &&
      Object.keys(diffDraft(doc.base, doc.draft)).length > 0;
  });

  private readonly commands = new Subject<SaveCommand>();

  constructor() {
    this.commands.pipe(
      // Một editor instance: một save active tại một thời điểm.
      exhaustMap(command =>
        this.api.patch(
          command.base.id,
          command.patch,
          command.base.etag,
          command.commandId,
        ).pipe(
          map(saved => ({
            kind: 'success',
            command,
            saved,
          } as const)),

          catchError(error => {
            if (
              error instanceof HttpErrorResponse &&
              error.status === 412
            ) {
              // HTTP 412 -> đọc latest, chưa tự ghi lại.
              return this.api.get(command.base.id).pipe(
                map(latest => ({
                  kind: 'stale',
                  command,
                  latest,
                } as const)),

                catchError(latestError => of({
                  kind: 'failed',
                  command,
                  category: classifySaveFailure(latestError),
                } as const)),
              );
            }

            if (
              error instanceof HttpErrorResponse &&
              error.status === 409
            ) {
              const apiCode = error.error?.code;
              const code =
                apiCode === 'LISTING_CLOSED'
                  ? 'LISTING_CLOSED' as const
                  : apiCode === 'PRICE_REVIEW_REQUIRED'
                    ? 'PRICE_REVIEW_REQUIRED' as const
                    : 'UNKNOWN' as const;

              return of({
                kind: 'domain-rejected',
                command,
                code,
              } as const);
            }

            return of({
              kind: 'failed',
              command,
              category: classifySaveFailure(error),
            } as const);
          }),
        ),
      ),

      takeUntilDestroyed(this.destroyRef),
    ).subscribe((outcome: SaveOutcome) => {
      this.applyOutcome(outcome);
    });
  }

  open(snapshot: ListingSnapshot): void {
    // Lab không cho thay editor đang saving bằng dữ liệu khác.
    if (this._phase().kind === 'saving') {
      return;
    }

    this._document.set({
      base: snapshot,
      draft: asDraft(snapshot),
    });

    this._phase.set({ kind: 'idle' });
  }

  updateDraft(next: ListingDraft): void {
    if (this._phase().kind === 'saving') {
      return;
    }

    this._document.update(doc =>
      doc === null
        ? null
        : { ...doc, draft: { ...next } },
    );

    // Validation/server failures có thể sửa để thử lại;
    // thiếu quyền, chưa login hoặc resource đã xóa không
    // được biến thành một lần retry mù chỉ vì sửa input.
    const phase = this._phase();
    if (
      phase.kind === 'saved' ||
      (phase.kind === 'failed' &&
        (phase.category === 'network' ||
         phase.category === 'server' ||
         phase.category === 'validation'))
    ) {
      this._phase.set({ kind: 'idle' });
    }
  }

  save(commandId: string): void {
    const doc = this._document();
    const phase = this._phase();

    if (
      doc === null ||
      phase.kind === 'saving' ||
      phase.kind === 'conflict' ||
      phase.kind === 'domain-rejected' ||
      (phase.kind === 'failed' &&
        (phase.category === 'unauthenticated' ||
         phase.category === 'forbidden' ||
         phase.category === 'not-found'))
    ) {
      return;
    }

    const patch = diffDraft(doc.base, doc.draft);

    if (Object.keys(patch).length === 0) {
      return;
    }

    const command: SaveCommand = {
      commandId,
      base: doc.base,
      draft: doc.draft,
      patch,
    };

    this._phase.set({
      kind: 'saving',
      commandId,
      expectedEtag: doc.base.etag,
    });

    this.commands.next(command);
  }

  private applyOutcome(outcome: SaveOutcome): void {
    const phase = this._phase();

    // Không cho outcome thuộc command cũ đổi state mới.
    if (
      phase.kind !== 'saving' ||
      phase.commandId !== outcome.command.commandId
    ) {
      return;
    }

    if (outcome.kind === 'success') {
      this._document.set({
        base: outcome.saved,
        draft: asDraft(outcome.saved),
      });

      this._phase.set({
        kind: 'saved',
        revision: outcome.saved.revision,
      });

      return;
    }

    if (outcome.kind === 'stale') {
      const decision = decideStaleEdit(
        outcome.command.base,
        outcome.command.draft,
        outcome.latest,
      );

      if (decision.kind === 'already-applied') {
        this._document.set({
          base: outcome.latest,
          draft: asDraft(outcome.latest),
        });
        this._phase.set({
          kind: 'saved',
          revision: outcome.latest.revision,
        });
        return;
      }

      // Giữ nguyên draft đang sửa; chưa tự PATCH lần hai.
      this._phase.set({
        kind: 'conflict',
        decision,
        commandId: outcome.command.commandId,
      });

      return;
    }

    if (outcome.kind === 'domain-rejected') {
      this._phase.set({
        kind: 'domain-rejected',
        code: outcome.code,
      });
      return;
    }

    this._phase.set({
      kind: 'failed',
      category: outcome.category,
    });
  }
}
~~~

### 21.1. Tại sao dùng `exhaustMap` thay vì `switchMap` cho PATCH?

`switchMap` unsubscribe save cũ khi một command mới tới, nhưng server có thể đã commit PATCH cũ. Một editor instance đơn giản chọn **single-flight**: trong khi saving, nút Save bị disable và `exhaustMap` là lớp bảo vệ nếu event lặp. Sau outcome, người dùng có thể gửi lệnh tiếp theo với key mới.

### 21.2. Single-flight chỉ trong scope của service instance

Nếu store ở root và có nhiều editor IDs, một `exhaustMap` toàn cục có thể bỏ save cho p2 khi p1 đang lưu; đó là policy sai. Ở bài service là **component-scoped** cho một editor. Khi nhiều entities chia sẻ service, cần keyed queue/concurrency policy chứ không dùng một flag global.

### 21.3. Vì sao không tự auto-rebase trong `catchError`?

HTTP 412 phải mở policy decision và có thể cần review giá/cùng-field/closed. Code cố ý dừng ở `phase:'conflict'`, kể cả khi kết quả là `auto-rebase` để demo có thể cho người dùng xem preview hoặc quyết định bật auto-retry trong phần cấu hình khác.

### 21.4. HTTP GET latest lỗi cũng không làm outer commands stream chết

`catchError` cho GET sau 412 được đặt **bên trong inner**. Nếu latest GET lỗi, outcome chuyển `failed` và outer `Subject` vẫn nhận command mới. `classifySaveFailure` phân biệt 401 (chưa xác thực), 403 (không có quyền), 404/410, 422 và 5xx thay vì gộp mọi sự cố thành lỗi mạng; một UX thật phải quyết định riêng trường hợp nào có thể retry. Không đặt một `catchError(() => EMPTY)` ngoài toàn bộ pipeline rồi coi editor luôn còn sống.

### 21.5. Save success không phải lúc nào cũng cho phép ghi đè draft

Code khóa sửa khi saving, vì vậy response success có thể dùng để đặt lại base/draft. Nếu sản phẩm cho phép sửa trong lúc pending, phải kiểm tra snapshot draft theo command và giữ các thay đổi mới hơn; không thể áp dụng toàn bộ `asDraft(saved)` vào form một cách mù quáng.

### 21.6. Nút Save phải có commandId mới cho lệnh mới

Trong code, `save(commandId)` không tự sinh ID để dễ test. Caller có thể gọi `save(idFactory.next())`; khi Retry cùng **transport attempt** cần giữ key theo contract backend, còn khi user chọn rebase patch khác thì key mới. Đừng dùng chuỗi cố định `'edit-1'` cho mọi lần Lưu production.

## 22. Từ màn conflict sang một lượt lưu mới có kiểm chứng

Phân loại resolver tạo ra ba kết quả:

~~~text
412 -> GET latest
      |
      +-- already-applied -> cập nhật baseline từ latest, không PATCH
      |
      +-- auto-rebase -> preview thay đổi, tùy policy cho thử PATCH
      |
      +-- review-required -> user/owner chọn field, không tự ghi
~~~

### 22.1. Khi user đồng ý áp dụng bản rebase an toàn

~~~ts
// Phần method minh họa đặt bên trong ListingEditorState
confirmSafeRebase(newCommandId: string): void {
  const phase = this._phase();

  if (
    phase.kind !== 'conflict' ||
    phase.decision.kind !== 'auto-rebase'
  ) {
    return;
  }

  const decision = phase.decision;
  const latest = decision.latest;

  const rebasedDraft: ListingDraft = {
    ...asDraft(latest),
    ...decision.patch,
  };

  // Dùng latest làm base; patch chỉ là phần local đủ điều kiện.
  this._document.set({
    base: latest,
    draft: rebasedDraft,
  });

  this._phase.set({ kind: 'idle' });
  this.save(newCommandId);
}
~~~

**Cần lưu ý:** Đây là method thêm vào class ở mục 21, nơi đã có `_document`, `_phase` và `save`. Trong UI production, cung cấp preview và thao tác xác nhận trước khi gọi. Nếu muốn auto-retry không cần click, chỉ bật cho policy cho phép và giới hạn số lượt 412.

### 22.2. Nếu lại nhận 412

Không tự chạy vô hạn vòng `GET latest → decide → PATCH`. Giới hạn tự rebase (ví dụ một lần) rồi đưa đến UI conflict có ngữ cảnh và yêu cầu người thao tác xem bản mới nhất. Liên kết các attempts bằng trace ID, nhưng dùng idempotency keys phù hợp cho payload mới.

### 22.3. Cùng-field conflict cần lựa chọn rõ

Giao diện có thể cho người dùng chọn:

- **Giữ bản server**: bỏ thay đổi local **trên field đó**, giữ các fields khác có thể hợp lệ.
- **Dùng bản tôi sửa**: tạo một **lệnh mới** sau khi người dùng xem thay đổi server và còn quyền; vẫn gửi `If-Match` latest, không bỏ precondition.
- **Chỉnh lại**: nhập một giá trị thứ ba, revalidate và save với precondition mới.

Không có nút “Cố ghi đè” bỏ header vì như vậy che mất một xung đột khác có thể xuất hiện trong lúc review.

### 22.4. Giá thuê cần màn hình review riêng

Ngoài base/local/latest, có thể cần thông tin báo giá đang mở, chính sách bước giá, vai trò được duyệt và điều kiện hợp đồng. Đây là ví dụ điển hình nơi **schema-aware business validation** quan trọng hơn thuật toán merge generic.

## 23. NgRx Store: action outcome phải giữ ngữ cảnh command

Nếu feature dùng NgRx Store thay cho component-scoped Signals, giữ **nguyên tắc nghiệp vụ giống nhau**: reducer thuần, Effect gọi API, selector dẫn xuất trạng thái để UI hiển thị.

~~~ts
// listing-edit.actions.ts
import {
  createActionGroup,
  props,
} from '@ngrx/store';

export const ListingEditActions = createActionGroup({
  source: 'Listing Editor',
  events: {
    'Save Requested': props<{
      readonly command: SaveCommand;
    }>(),

    'Save Succeeded': props<{
      readonly commandId: string;
      readonly saved: ListingSnapshot;
    }>(),

    'Save Stale': props<{
      readonly commandId: string;
      readonly decision: RebaseDecision;
    }>(),

    'Save Domain Rejected': props<{
      readonly commandId: string;
      readonly code: string;
    }>(),

    'Save Failed': props<{
      readonly commandId: string;
      readonly category: FailureCategory;
    }>(),
  },
});
~~~

Trong ví dụ, `SaveCommand` chứa draft của tin đăng công khai giả. **Production action DevTools có thể ghi toàn payload**, nên không đưa PII, địa chỉ riêng, token hoặc nội dung nhạy cảm vào action log. Với draft nhạy cảm, cân nhắc component-scoped service và chỉ dispatch outcome metadata đủ cần thiết.

### 23.1. Reducer giữ active command ID

~~~ts
interface ListingEditorStoreState {
  readonly phase: EditorPhase;
}

const initialEditor: ListingEditorStoreState = {
  phase: { kind: 'idle' },
};

export const listingEditorReducer = createReducer(
  initialEditor,

  on(
    ListingEditActions.saveRequested,
    (state, { command }) => ({
      ...state,
      phase: {
        kind: 'saving' as const,
        commandId: command.commandId,
        expectedEtag: command.base.etag,
      },
    }),
  ),

  on(
    ListingEditActions.saveSucceeded,
    (state, { commandId, saved }) => {
      const phase = state.phase;

      if (
        phase.kind !== 'saving' ||
        phase.commandId !== commandId
      ) {
        return state;
      }

      return {
        ...state,
        phase: {
          kind: 'saved' as const,
          revision: saved.revision,
        },
      };
    },
  ),

  on(
    ListingEditActions.saveStale,
    (state, { commandId, decision }) => {
      const phase = state.phase;

      if (
        phase.kind !== 'saving' ||
        phase.commandId !== commandId
      ) {
        return state;
      }

      return {
        ...state,
        phase: {
          kind: 'conflict' as const,
          decision,
          commandId,
        },
      };
    },
  ),
);
~~~

`createReducer`/`on` phải được import từ `@ngrx/store` khi tách file; đoạn này minh họa ba transitions trọng tâm. Các outcomes `domainRejected` và `failed` thêm handler guard tương tự. Không ghi HTTP hay gọi clock ngay trong reducer.

### 23.2. NgRx Effect xử lý command, không sửa Store thủ công

~~~ts
// Minh họa một Effect theo owner của một editor.
readonly save$ = createEffect(() =>
  this.actions$.pipe(
    ofType(ListingEditActions.saveRequested),
    exhaustMap(({ command }) =>
      this.api.patch(
        command.base.id,
        command.patch,
        command.base.etag,
        command.commandId,
      ).pipe(
        map(saved =>
          ListingEditActions.saveSucceeded({
            commandId: command.commandId,
            saved,
          }),
        ),

        catchError(error => {
          if (
            error instanceof HttpErrorResponse &&
            error.status === 412
          ) {
            return this.api.get(command.base.id).pipe(
              map(latest =>
                ListingEditActions.saveStale({
                  commandId: command.commandId,
                  decision: decideStaleEdit(
                    command.base,
                    command.draft,
                    latest,
                  ),
                }),
              ),
              catchError(refreshError =>
                of(ListingEditActions.saveFailed({
                  commandId: command.commandId,
                  category: classifySaveFailure(refreshError),
                })),
              ),
            );
          }

          if (
            error instanceof HttpErrorResponse &&
            error.status === 409
          ) {
            const apiCode = error.error?.code;
            const code =
              apiCode === 'LISTING_CLOSED'
                ? 'LISTING_CLOSED'
                : apiCode === 'PRICE_REVIEW_REQUIRED'
                  ? 'PRICE_REVIEW_REQUIRED'
                  : 'UNKNOWN';

            return of(ListingEditActions.saveDomainRejected({
              commandId: command.commandId,
              code,
            }));
          }

          return of(ListingEditActions.saveFailed({
            commandId: command.commandId,
            category: classifySaveFailure(error),
          }));
        }),
      ),
    ),
  ),
);
~~~

Đây là **field minh họa bên trong class Effect** có `actions$`, `api` và imports RxJS/NgRx tương ứng; không phải file độc lập đầy đủ. Khi tách file, chuyển helper `classifySaveFailure` sang module domain/HTTP dùng chung thay vì buộc Effect import component-scoped store. Một `exhaustMap` global qua **mọi listing IDs** sẽ bỏ save của p2 khi p1 đang lưu: chỉ dùng khi thật sự có một editor active hoặc thay bằng keyed serialization. NgRx Effects không tự áp đúng scope nghiệp vụ chỉ nhờ tên action.

### 23.3. Selector và `selectSignal`

Một selector có thể trả `phase` và metadata conflict cho UI; Angular component đọc bằng `store.selectSignal(selectEditorVm)`. Không lưu một bản sao WritableSignal `isSaving` cạnh NgRx Store rồi cập nhật rời rạc. Với bản nháp chưa lưu, chủ sở hữu có thể vẫn là Reactive Form/component trong khi Store giữ server-confirmed snapshot/phase.

### 23.4. Action outcome cũ có thể đến sau action mới

Reducer phải kiểm tra `commandId` trước khi ghi phase. Đây là **bảo vệ thứ tự ở client**; server vẫn phải bảo vệ write bằng ETag/transaction. Hai lớp cần cho hai lỗi khác nhau.

## 24. GET snapshot đến muộn sau PATCH: request ID chưa đủ

Một tình huống khó hơn stale search thông thường:

~~~text
t0: GET listing p1 bắt đầu, server đọc revision 7
t1: PATCH title p1 thành công, server revision 8
t2: Store ghi revision 8 từ PATCH response
t3: GET t0 trả revision 7, không còn GET mới hơn
t4: Nếu Store thay snapshot vô điều kiện -> UI lùi về revision 7
~~~

Ở đây GET có thể vẫn là **request mới nhất của pipeline GET**, nhưng không phải **snapshot mới nhất của entity**. Guard request ID theo stream không đủ.

### 24.1. Lưu revision theo entity

~~~ts
export function acceptServerSnapshot(
  current: ListingSnapshot | null,
  incoming: ListingSnapshot,
): ListingSnapshot {
  if (current === null) {
    return incoming;
  }

  if (current.id !== incoming.id) {
    // Caller phải xác minh selected entity/key.
    return current;
  }

  // Chỉ áp dụng khi API bảo đảm revision tăng
  // theo mọi cập nhật liên quan đến representation.
  if (incoming.revision <= current.revision) {
    return current;
  }

  return incoming;
}
~~~

### 24.2. Điều kiện để so revision hợp lệ

`revision` phải được server định nghĩa là **monotonic theo cùng entity và toàn bộ fields liên quan**. Không so revision của p1 với p2, hoặc của resource `listing` với `quote` nếu chúng có counters riêng. Hàm minh họa giữ `current` khi incoming revision bằng hoặc thấp hơn; nếu **equal revision nhưng payload/ETag khác**, đó là dấu hiệu bất nhất contract cần chẩn đoán riêng, không tự chọn ngẫu nhiên.

### 24.3. Cache key khác selected ID

Nếu người dùng chuyển p1→p2, một response GET p1 đến muộn không được áp dụng vào màn p2 chỉ vì revision p1 lớn hơn. Kiểm tra **entity key + request identity + revision/ETag** theo đúng tầng.

### 24.4. Accepted quote không đọc giá mới từ listing

Một hợp đồng đã được chấp nhận với `monthlyRentVnd=8_500_000` giữ snapshot giá trong quote. Khi listing revision 9 đổi giá thành 9.000.000, selector cho hợp đồng không được tham chiếu giá mới chỉ vì “dùng chung entity cache” — **ownership và mốc thương mại khác nhau**.

### 24.5. Nếu GET và PATCH cùng tồn tại, cần invalidate đúng

Sau PATCH success, có thể cập nhật cache entity theo revision mới, đồng thời invalidate các query aggregates/list pages chứa entity hoặc refetch. Không `setAll` một trang mà làm mất toàn bộ cache của các trang khác; không áp dụng GET cũ mà bỏ qua revision guard.


## 25. Offline replay không được bỏ qua phiên bản và quyền

Một bản nháp được lưu khi mất mạng là **ý định chưa commit**, không phải bản ghi đã được server xác nhận.

~~~ts
interface OfflineEdit {
  readonly id: string;
  readonly base: ListingSnapshot;
  readonly draft: ListingDraft;
  readonly logicalCommandId: string;
  readonly savedAtClientMs: number;
}
~~~

### 25.1. Hợp đồng đồng bộ lại

~~~text
Kết nối lại
  ↓
Xác thực actor/tenant và quyền hiện hành
  ↓
GET latest + ETag
  ↓
Three-way decision
  ├─ auto-rebase: PATCH các fields cho phép với If-Match
  ├─ review-required: giữ draft, hiển thị xung đột
  └─ closed/permission denied: không commit; hướng dẫn đúng quy trình
  ↓
Chỉ xác nhận "Đã đồng bộ" sau server success
~~~

Đừng phát lại mọi PATCH offline bằng `mergeMap` không điều kiện. Nếu các operations phụ thuộc thứ tự, cần queue theo entity/command, đánh dấu attempt và chỉ tiếp tục khi lệnh trước được xác nhận. Với entity độc lập, có thể cho concurrency có kiểm soát.

### 25.2. Timestamp local không có quyền phân xử

`savedAtClientMs` hữu ích để người dùng biết bản nháp đã lưu lúc nào theo thiết bị. Nó không chứng minh người này thao tác “sớm hơn” người kia khi hai máy có clock khác nhau. Policy phải dùng server revision, actor/role, invariant và transaction.

### 25.3. Booking offline không được hiển thị Confirmed

Trong chế độ offline, UI có thể ghi “Yêu cầu đặt lịch đang chờ gửi”, **không** ghi “Đã xác nhận suất cuối”. Sau khi online, backend phải kiểm capacity và idempotency; có thể trả 409 dù client từng thấy slot trống.

### 25.4. An toàn dữ liệu trong local persistence

LocalStorage/IndexedDB có thể giữ data sau logout. Không lưu token/PII/địa chỉ riêng hoặc nội dung nhạy cảm nếu không có chính sách bảo mật, TTL, xóa theo phiên và cô lập tenant. Offline queue cần cân nhắc tác động nếu user đổi tài khoản.

## 26. Nhiều tab và cập nhật server push

Hai tab đang sửa cùng tin là hai independent editors. Tab A có base v7; Tab B lưu v8. BroadcastChannel hoặc websocket chỉ giúp **phát hiện sớm** thay đổi, không thay thế precondition ở server.

### 26.1. BroadcastChannel là hint, không là bản ghi xác nhận

~~~ts
// Chỉ chạy trong browser hỗ trợ BroadcastChannel.
const channel = new BroadcastChannel('listing-updates');

channel.postMessage({
  id: 'p1',
  revision: 8,
});

// Tab khác nhận thông điệp -> có thể GET latest.
~~~

Không tin revision đến từ channel như bằng chứng actor có quyền; không tự `form.patchValue(remote)` nếu người dùng đang sửa. Server vẫn phải kiểm tra `If-Match` và authorization khi PATCH.

### 26.2. Websocket push khi đang chỉnh sửa

Nếu server gửi `listingUpdated(p1,v8)`, giao diện có thể hiển thị “Dữ liệu đã đổi ở phiên khác”. Đừng viết lại cả draft: chỉ cập nhật server-confirmed cache theo policy, giữ draft và yêu cầu review khi cần.

### 26.3. Compare revision đúng scope

Revision của p1 không so với p2 hay revision của booking slot. Nếu nhiều bounded contexts có version riêng, chỉ compare theo resource type + entity ID + contract về tính đơn điệu.

### 26.4. Cấu hình multicasting không thay transaction

`shareReplay` có thể giảm request duplicate từ nhiều consumers nhưng không đảm bảo hai tabs cùng thấy latest hay không ghi đè nhau. Chia sẻ Observable là policy về **client subscriptions**, không phải consistency guarantee của storage.

## 27. Thiết kế UX giải quyết xung đột

Một kết quả `review-required` phải cung cấp đủ dữ kiện để user đưa quyết định, không chỉ xuất hiện toast “Lưu thất bại”.

### 27.1. So sánh ba bản cho same-field

| Trường | Base v7 | Bản bạn sửa | Latest v8 |
| --- | --- | --- | --- |
| Title | Studio gần hồ | Studio nhìn ra hồ | Studio sát hồ |
| Mô tả | Có ban công | Có ban công | Có ban công |
| Giá VND/tháng | 8.500.000 | 8.500.000 | 8.500.000 |

UI cần thể hiện rõ local draft chưa được server xác nhận. Với field xung đột, cung cấp lựa chọn “Giữ bản máy chủ”, “Tiếp tục chỉnh” hoặc “Dùng bản tôi sửa **sau khi xem lại**”. Phương án cuối vẫn gửi với ETag mới, không force overwrite.

### 27.2. Price review cần thông tin ngoài ba con số

Nếu base=8.500.000, local=9.000.000 và latest=8.700.000 VND/tháng, còn phải xác định quyền duyệt giá, chính sách thay đổi, các quote đang mở/đã chấp nhận. Không để một nút “Giữ bản tôi” bỏ qua approval.

### 27.3. Domain conflict khác text conflict

Với `SLOT_FULL`, UI phải đưa ra khung giờ khác hoặc waitlist (nếu hỗ trợ). Không có “chọn phiên bản slot của bạn” vì capacity là invariant server. Với `LISTING_CLOSED`, có thể giữ draft để sao chép nhưng không thể gửi PATCH content để mở lại.

### 27.4. Khả năng tiếp cận và bảo toàn input

- Hiển thị status “Đang lưu”, “Cần xem lại”, “Đã lưu”, “Không thể xác nhận” với text, không chỉ màu.
- Dùng `role="alert"` khi có lỗi cần chú ý; không làm focus nhảy vô cớ.
- Khi modal mở, giữ hoặc quản lý focus phù hợp; trước khi đóng nên cảnh báo nếu có dirty draft.
- Không đưa tài khoản khác hoặc dữ liệu private vào bảng conflict nếu actor không có quyền xem.
- Tắt nút Save khi một lệnh đang pending; hiển thị lý do rõ.

### 27.5. Bỏ thao tác lưu khác bỏ bản nháp

Một người có thể quyết định dừng gửi PATCH nhưng vẫn muốn giữ đoạn mô tả đã viết. UI nên tách `cancelSaving` và `discardDraft` thành hai ý nghĩa, với policy dữ liệu phù hợp.

## 28. Trace và audit: phân biệt ý định với giao dịch commit

~~~ts
interface ConflictTrace {
  readonly traceId: string;
  readonly commandId: string;
  readonly resourceType: 'listing' | 'slot' | 'quote';
  readonly resourceId: string; // chỉ khi policy cho phép
  readonly baseRevision?: number;
  readonly latestRevision?: number;
  readonly operation: 'edit' | 'reserve' | 'close' | 'accept';
  readonly outcome:
    | 'stale'
    | 'auto-rebase-eligible'
    | 'manual-review'
    | 'domain-rejected'
    | 'committed';
  readonly reasonCode?: string;
}
~~~

### 28.1. Không log raw draft để debug conflict

Title/description có thể chứa địa chỉ, tên riêng, điều khoản. Không ghi token, email, số điện thoại, raw request body hoặc dữ liệu người thuê vào console/telemetry. Ghi metadata cho phép như command ID, revision và reason code; chính sách lưu trữ và quyền truy cập log cũng là một phần thiết kế.

### 28.2. Client telemetry khác server audit

- Client trace cho biết user đã bấm Lưu/Retry, nhận 412, mở panel review.
- Server audit cho biết actor nào được xác thực, precondition nào đã được kiểm, revision nào đã commit.
- Database constraints/transactions bảo vệ invariant dưới concurrency.

Không dùng console client làm bằng chứng duy nhất rằng tiền/giá/hợp đồng đã thực sự thay đổi.

### 28.3. Cùng một intent có thể nhiều write attempts

~~~text
trace=edit-session-7
  edit-101 / If-Match rev7 -> 412
  GET rev8 -> decision auto-rebase title
  edit-102 / If-Match rev8 -> 200 rev9
~~~

Key mới ở write thứ hai phản ánh payload/expected ETag mới theo contract, nhưng cả hai cùng một trace nghiệp vụ. Không đếm “hai HTTP” rồi kết luận user double-click khi đó là conflict resolution hợp lệ.

## 29. Unit test pure conflict policy

Test không cần Angular TestBed hoặc HTTP. Dùng Jasmine-style assertions; điều chỉnh framework nếu project dùng Jest/Vitest.

~~~ts
// conflict-policy.spec.ts
describe('decideStaleEdit', () => {
  it('auto-rebase title nhưng giữ description mới của server', () => {
    const result = decideStaleEdit(
      listingV7,
      draftA,
      listingV8,
    );

    expect(result.kind).toBe('auto-rebase');

    if (result.kind === 'auto-rebase') {
      expect(result.patch).toEqual({
        title: 'Studio nhìn ra hồ',
      });
      expect(result.expectedEtag).toBe('"rev-8"');
      expect(result.patch.description).toBeUndefined();
    }
  });

  it('same-field title khác nhau thì cần review', () => {
    const remote: ListingSnapshot = {
      ...listingV7,
      revision: 8,
      etag: '"rev-8"',
      title: 'Studio sát hồ',
    };

    const result = decideStaleEdit(
      listingV7,
      draftA,
      remote,
    );

    expect(result.kind).toBe('review-required');

    if (result.kind === 'review-required') {
      expect(result.issues).toContain(
        jasmine.objectContaining({
          code: 'same-field',
          field: 'title',
        }),
      );
      expect(result.draft).toBe(draftA);
    }
  });

  it('giá local đổi trên phiên bản stale cần review', () => {
    const priceDraft: ListingDraft = {
      ...asDraft(listingV7),
      monthlyRentVnd: 9_000_000,
    };

    const result = decideStaleEdit(
      listingV7,
      priceDraft,
      listingV8,
    );

    expect(result.kind).toBe('review-required');

    if (result.kind === 'review-required') {
      expect(result.issues).toEqual([
        {
          code: 'price-requires-review',
          field: 'monthlyRentVnd',
        },
      ]);
    }
  });

  it('tin đã closed không được auto-rebase', () => {
    const closed: ListingSnapshot = {
      ...listingV7,
      revision: 8,
      etag: '"rev-8"',
      status: 'closed',
    };

    const result = decideStaleEdit(
      listingV7,
      draftA,
      closed,
    );

    expect(result.kind).toBe('review-required');

    if (result.kind === 'review-required') {
      expect(result.issues[0].code)
        .toBe('listing-not-editable');
    }
  });

  it('hai người cùng muốn một title -> không cần write', () => {
    const converged: ListingSnapshot = {
      ...listingV7,
      revision: 8,
      etag: '"rev-8"',
      title: draftA.title,
    };

    expect(decideStaleEdit(
      listingV7,
      draftA,
      converged,
    ).kind).toBe('already-applied');
  });

  it('không có local edits -> already-applied', () => {
    const result = decideStaleEdit(
      listingV7,
      asDraft(listingV7),
      listingV8,
    );

    expect(result.kind).toBe('already-applied');
  });

  it('khác ID không được merge', () => {
    const p2: ListingSnapshot = {
      ...listingV8,
      id: 'p2',
    };

    const result = decideStaleEdit(
      listingV7,
      draftA,
      p2,
    );

    expect(result.kind).toBe('review-required');
  });

  it('revision không tăng sau 412 phải fail closed', () => {
    const invalid: ListingSnapshot = {
      ...listingV7,
      etag: '"unrelated"',
    };

    const result = decideStaleEdit(
      listingV7,
      draftA,
      invalid,
    );

    expect(result.kind).toBe('review-required');

    if (result.kind === 'review-required') {
      expect(result.issues[0].code)
        .toBe('unexpected-revision');
    }
  });
});
~~~

### 29.1. Test bất biến references và payload

~~~ts
it('pure resolver không mutate input', () => {
  const base = Object.freeze({ ...listingV7 });
  const draft = Object.freeze({ ...draftA });
  const latest = Object.freeze({ ...listingV8 });

  decideStaleEdit(base, draft, latest);

  expect(base).toEqual(listingV7);
  expect(draft).toEqual(draftA);
  expect(latest).toEqual(listingV8);
});
~~~

`Object.freeze` ở đây đủ với các fixtures primitive/flat. Với nested arrays/objects, dùng deep freeze hoặc snapshots tương ứng. Chỉ assert `result.kind` chưa đủ: một auto-rebase sai có thể chứa cả description cũ và vẫn tạo mất cập nhật.

## 30. HTTP test: ETag và PATCH conditional

`ListingApi` dùng `observe:'response'` để đọc ETag. Test bằng `HttpTestingController`, không kết nối backend thật.

~~~ts
// listing-api.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

function bodyOnly(snapshot: ListingSnapshot): ListingBody {
  const { etag, ...body } = snapshot;
  return body;
}

describe('ListingApi conditional updates', () => {
  let api: ListingApi;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    api = TestBed.inject(ListingApi);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('GET lấy strong ETag từ header', () => {
    let actual: ListingSnapshot | undefined;

    api.get('p1').subscribe(value => {
      actual = value;
    });

    const req = http.expectOne('/api/listings/p1');
    expect(req.request.method).toBe('GET');

    req.flush(bodyOnly(listingV7), {
      headers: { ETag: '"rev-7"' },
    });

    expect(actual).toEqual(listingV7);
  });

  it('PATCH gửi đúng If-Match/key, body không chứa fields cũ', () => {
    let result: ListingSnapshot | undefined;

    api.patch(
      'p1',
      { title: 'Studio nhìn ra hồ' },
      '"rev-8"',
      'edit-102',
    ).subscribe(value => {
      result = value;
    });

    const req = http.expectOne('/api/listings/p1');

    expect(req.request.method).toBe('PATCH');
    expect(req.request.headers.get('If-Match'))
      .toBe('"rev-8"');
    expect(req.request.headers.get('Idempotency-Key'))
      .toBe('edit-102');
    expect(req.request.body).toEqual({
      title: 'Studio nhìn ra hồ',
    });

    const saved: ListingSnapshot = {
      ...listingV8,
      revision: 9,
      etag: '"rev-9"',
      title: 'Studio nhìn ra hồ',
    };

    req.flush(bodyOnly(saved), {
      headers: { ETag: '"rev-9"' },
    });

    expect(result).toEqual(saved);
  });

  it('không có ETag thì không tạo snapshot giả', () => {
    let error: unknown;

    api.get('p1').subscribe({
      error: e => { error = e; },
    });

    http.expectOne('/api/listings/p1')
      .flush(bodyOnly(listingV7));

    expect(error).toBeDefined();
  });

  it('HTTP 412 phải vào error branch', () => {
    let status: number | undefined;

    api.patch(
      'p1',
      { title: 'Studio nhìn ra hồ' },
      '"rev-7"',
      'edit-101',
    ).subscribe({
      error: e => { status = e.status; },
    });

    http.expectOne('/api/listings/p1').flush(
      { code: 'STALE_VERSION' },
      {
        status: 412,
        statusText: 'Precondition Failed',
      },
    );

    expect(status).toBe(412);
  });
});
~~~

### 30.1. HttpTestingController chỉ kiểm tra phía client

Test này chứng minh adapter phát HTTP đúng header/body và nhận response mô phỏng. Nó **không** chứng minh database có CAS transaction hay permissions. Bài kiểm thử backend phải thực sự chạy hai writes song song mới xác minh được invariant dưới cạnh tranh.

### 30.2. Vì sao provider theo thứ tự?

Angular HTTP testing provider thay backend của HttpClient; dùng `provideHttpClient()` trước `provideHttpClientTesting()`. Đảo thứ tự hoặc thiếu provider có thể làm test dùng backend không mong muốn.

### 30.3. 412 chưa có nghĩa UI đã hiện review

Test adapter chỉ thấy error. Để chứng minh toàn flow 412 → GET latest → decide → review → PATCH mới, cần integration test của `ListingEditorState`/NgRx Effect và trạng thái UI.


## 31. Integration test: 412 → GET latest → xác nhận rebase → saved

Test này dùng `ListingEditorState` thật với API HTTP giả. Không dựng resource mới sau 412; cùng editor instance phải giữ draft, phân loại và tiếp tục lưu nếu người dùng đồng ý.

~~~ts
// listing-editor.state.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('ListingEditorState conflict flow', () => {
  let editor: ListingEditorState;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        ListingEditorState,
      ],
    });

    editor = TestBed.inject(ListingEditorState);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
  });

  it('giữ draft sau 412, rebase title và lưu revision 9', () => {
    // GIVEN: A mở v7 và sửa title.
    editor.open(listingV7);
    editor.updateDraft(draftA);

    expect(editor.dirty()).toBeTrue();

    // WHEN: A bắt đầu lưu theo base v7.
    editor.save('edit-101');

    expect(editor.phase().kind).toBe('saving');

    const first = http.expectOne('/api/listings/p1');

    expect(first.request.method).toBe('PATCH');
    expect(first.request.headers.get('If-Match'))
      .toBe('"rev-7"');
    expect(first.request.body).toEqual({
      title: 'Studio nhìn ra hồ',
    });

    // B đã lưu v8: precondition của A không còn đúng.
    first.flush(
      { code: 'STALE_VERSION' },
      {
        status: 412,
        statusText: 'Precondition Failed',
      },
    );

    // Editor phải GET latest, không tự ghi đè.
    const getLatest = http.expectOne('/api/listings/p1');

    expect(getLatest.request.method).toBe('GET');

    getLatest.flush(bodyOnly(listingV8), {
      headers: { ETag: '"rev-8"' },
    });

    expect(editor.phase().kind).toBe('conflict');
    expect(editor.document()?.draft).toEqual(draftA);

    const phase = editor.phase();

    expect(phase.kind).toBe('conflict');

    if (phase.kind === 'conflict') {
      expect(phase.decision.kind)
        .toBe('auto-rebase');

      if (phase.decision.kind === 'auto-rebase') {
        expect(phase.decision.patch).toEqual({
          title: 'Studio nhìn ra hồ',
        });
      }
    }

    // THEN: người dùng chấp nhận preview rebase.
    editor.confirmSafeRebase('edit-102');

    const second = http.expectOne('/api/listings/p1');

    expect(second.request.method).toBe('PATCH');
    expect(second.request.headers.get('If-Match'))
      .toBe('"rev-8"');
    expect(second.request.headers.get('Idempotency-Key'))
      .toBe('edit-102');
    expect(second.request.body).toEqual({
      title: 'Studio nhìn ra hồ',
    });

    const saved: ListingSnapshot = {
      ...listingV8,
      title: 'Studio nhìn ra hồ',
      revision: 9,
      etag: '"rev-9"',
    };

    second.flush(bodyOnly(saved), {
      headers: { ETag: '"rev-9"' },
    });

    expect(editor.phase().kind).toBe('saved');
    expect(editor.document()?.base).toEqual(saved);
    expect(editor.document()?.draft)
      .toEqual(asDraft(saved));
    expect(editor.dirty()).toBeFalse();

    // B's updated description phải được giữ.
    expect(editor.document()?.base.description)
      .toBe('Có ban công và máy lạnh');
  });
});
~~~

### 31.1. Vì sao test đúng thứ tự GET latest?

Nếu code nhận 412 rồi lập tức PATCH lại với `If-Match: "rev-7"` hoặc bỏ If-Match, logic có nguy cơ loop hoặc lost update. Test đòi **GET v8 trước khi quyết định** và PATCH thứ hai có validator mới.

### 31.2. Test không gọi `confirmSafeRebase` khi decision là review

~~~ts
it('same-field conflict không tự tạo PATCH thứ hai', () => {
  editor.open(listingV7);
  editor.updateDraft(draftA);
  editor.save('edit-101');

  http.expectOne('/api/listings/p1').flush(
    { code: 'STALE_VERSION' },
    { status: 412, statusText: 'Precondition Failed' },
  );

  const remote: ListingSnapshot = {
    ...listingV7,
    revision: 8,
    etag: '"rev-8"',
    title: 'Studio sát hồ',
  };

  http.expectOne('/api/listings/p1').flush(
    bodyOnly(remote),
    { headers: { ETag: '"rev-8"' } },
  );

  const phase = editor.phase();

  expect(phase.kind).toBe('conflict');

  if (phase.kind === 'conflict') {
    expect(phase.decision.kind).toBe('review-required');
  }

  editor.confirmSafeRebase('edit-102');

  http.expectNone(req =>
    req.url === '/api/listings/p1' &&
    req.method === 'PATCH',
  );

  expect(editor.document()?.draft).toEqual(draftA);
});
~~~

### 31.3. Test giá thay đổi bắt buộc review

~~~ts
it('price local trên stale version cần review', () => {
  editor.open(listingV7);

  editor.updateDraft({
    ...asDraft(listingV7),
    monthlyRentVnd: 9_000_000,
  });

  editor.save('price-101');

  http.expectOne('/api/listings/p1').flush(
    { code: 'STALE_VERSION' },
    { status: 412, statusText: 'Precondition Failed' },
  );

  http.expectOne('/api/listings/p1').flush(
    bodyOnly(listingV8),
    { headers: { ETag: '"rev-8"' } },
  );

  const phase = editor.phase();

  expect(phase.kind).toBe('conflict');

  if (phase.kind === 'conflict') {
    expect(phase.decision.kind).toBe('review-required');

    if (phase.decision.kind === 'review-required') {
      expect(phase.decision.issues[0].code)
        .toBe('price-requires-review');
    }
  }

  expect(editor.document()?.draft.monthlyRentVnd)
    .toBe(9_000_000);
});
~~~

### 31.4. Test 409 không mở flow rebase

~~~ts
it('domain 409 giữ draft, không tự GET latest', () => {
  editor.open(listingV7);
  editor.updateDraft(draftA);
  editor.save('edit-101');

  http.expectOne('/api/listings/p1').flush(
    { code: 'LISTING_CLOSED' },
    { status: 409, statusText: 'Conflict' },
  );

  expect(editor.phase().kind).toBe('domain-rejected');
  expect(editor.document()?.draft).toEqual(draftA);

  http.expectNone(req =>
    req.url === '/api/listings/p1' &&
    req.method === 'GET',
  );
});
~~~

**Giới hạn của snippet:** Service ở mục 21 chỉ nhận hai business codes `LISTING_CLOSED` và `PRICE_REVIEW_REQUIRED` từ HTTP 409 qua allowlist; code khác thành `UNKNOWN`. Test trên xác minh nhóm `domain-rejected`. Khi làm UI, dùng mã nghiệp vụ đã kiểm chứng, không lấy raw message từ server hoặc user input làm chuỗi nội dung đáng tin.

### 31.5. Test bấm Lưu hai lần khi pending

~~~ts
it('một editor single-flight không tạo hai PATCH', () => {
  editor.open(listingV7);
  editor.updateDraft(draftA);

  editor.save('edit-101');
  const pending = http.expectOne('/api/listings/p1');

  editor.save('edit-102');

  // Nếu bị double submit, sẽ còn một PATCH thứ hai.
  http.expectNone(req =>
    req.method === 'PATCH' &&
    req.url === '/api/listings/p1',
  );

  const saved: ListingSnapshot = {
    ...listingV7,
    revision: 8,
    etag: '"rev-8"',
    title: draftA.title,
  };

  pending.flush(bodyOnly(saved), {
    headers: { ETag: '"rev-8"' },
  });

  expect(editor.phase().kind).toBe('saved');
});
~~~

### 31.6. Test phase sau response cũ

Với service có `commandId` guard, một outcome của command cũ không được thay `phase` của command mới. Test có thể gọi handler reducer thuần (nếu dùng NgRx) hoặc dùng controlled Observables để phát outcome ra ngược thứ tự. Trong service single-flight ở lab, hai writes không đồng thời trong một instance, nhưng **tầng server vẫn có nhiều actor** nên precondition là bắt buộc.


### 31.7. Test 403: không được coi là conflict có thể tự giải

~~~ts
it('403 không tải latest và không được retry mù', () => {
  editor.open(listingV7);
  editor.updateDraft(draftA);
  editor.save('edit-101');

  http.expectOne('/api/listings/p1').flush(
    { code: 'PERMISSION_DENIED' },
    { status: 403, statusText: 'Forbidden' },
  );

  const phase = editor.phase();

  expect(phase.kind).toBe('failed');

  if (phase.kind === 'failed') {
    expect(phase.category).toBe('forbidden');
  }

  editor.save('edit-102');

  http.expectNone(req =>
    req.url === '/api/listings/p1',
  );

  // Bản nháp vẫn được giữ cho thông báo/copy theo policy.
  expect(editor.document()?.draft).toEqual(draftA);
});
~~~

### 31.8. Test 422: validation khác lỗi mạng

~~~ts
it('422 giữ bản nháp để user sửa rồi gửi lệnh mới', () => {
  editor.open(listingV7);
  editor.updateDraft({
    ...asDraft(listingV7),
    title: '',
  });

  editor.save('edit-101');

  http.expectOne('/api/listings/p1').flush(
    { code: 'TITLE_REQUIRED' },
    { status: 422, statusText: 'Unprocessable Content' },
  );

  const phase = editor.phase();

  expect(phase.kind).toBe('failed');

  if (phase.kind === 'failed') {
    expect(phase.category).toBe('validation');
  }

  // User sửa field thật, không force overwrite.
  editor.updateDraft({
    ...asDraft(listingV7),
    title: 'Studio mới hợp lệ',
  });

  expect(editor.phase().kind).toBe('idle');

  editor.save('edit-102');

  const retry = http.expectOne('/api/listings/p1');

  expect(retry.request.headers.get('If-Match'))
    .toBe('"rev-7"');
  expect(retry.request.body).toEqual({
    title: 'Studio mới hợp lệ',
  });

  retry.flush(bodyOnly({
    ...listingV7,
    title: 'Studio mới hợp lệ',
    revision: 8,
    etag: '"rev-8"',
  }), {
    headers: { ETag: '"rev-8"' },
  });

  expect(editor.phase().kind).toBe('saved');
});
~~~

Các tests này chứng minh phân loại lỗi ảnh hưởng trực tiếp đến **chính sách tương tác**: 403 không tự retry, còn 422 có thể cho sửa payload để thử lại (vẫn dùng precondition). Chúng không thay cho server authorization/validation tests.

## 32. Backend concurrency tests: chỗ cuối chỉ được confirm một lần

HTTP client test không chứng minh server giữ capacity trong race. Backend cần integration test chạy **hai giao dịch độc lập cạnh tranh**.

### 32.1. Dữ kiện

~~~text
slot-09:
  capacity = 1
  confirmedCount = 0
  status = open

actor A:
  commandKey = book-A-1

actor B:
  commandKey = book-B-1
~~~

### 32.2. Điều kiện pass

- Gửi hai booking commands cạnh tranh, đồng bộ rào chắn gần điểm commit.
- Đúng **một** thành công và **một** `409 SLOT_FULL` (theo contract đã chọn).
- DB có đúng **một** reservation confirmed.
- `confirmedCount===1`, không vượt `capacity===1`.
- Audit có actor/transaction phù hợp, không hai confirmed receipts.
- Khi request thành công được retry **cùng idempotency key/payload**, không tạo reservation thứ hai.
- Nếu một transaction fail sau bước tăng counter nhưng trước INSERT, toàn transaction rollback: `confirmedCount` không bị tăng “mồ côi”.

### 32.3. Test outline (pseudocode)

~~~ts
// PSEUDOCODE: cần backend test harness + transaction barrier.
const slot = await createSlot({
  capacity: 1,
  confirmedCount: 0,
});

const [resultA, resultB] = await Promise.all([
  book(slot.id, actorA, 'book-A-1'),
  book(slot.id, actorB, 'book-B-1'),
]);

const successes = [resultA, resultB].filter(
  result => result.status === 'confirmed',
);

const conflicts = [resultA, resultB].filter(
  result => result.code === 'SLOT_FULL',
);

expect(successes).toHaveLength(1);
expect(conflicts).toHaveLength(1);

const latest = await getSlot(slot.id);
const reservations = await getConfirmedReservations(slot.id);

expect(latest.confirmedCount).toBe(1);
expect(reservations).toHaveLength(1);
~~~

`Promise.all` riêng nó **không bảo đảm** hai DB transactions thật sự cùng tranh ở điểm nhạy cảm. Test backend mạnh nên dùng barrier/transaction controls/instrumentation phù hợp để tạo contention, thử lặp và kiểm tra constraint. Đề bài đang ở STEP 4 viết Markdown; không có backend thật để chạy test này.

### 32.4. Test quyền và state transitions

Cũng cần test actor không có quyền sửa price nhận 403; tin `closed` không nhận PATCH content; reopen nếu được phép phải đi qua command riêng có audit. Những tình huống này không thể giải bằng việc frontend cập nhật state lạc quan.

## 33. Bảng chính sách có thể ký duyệt với nghiệp vụ

Đối với hệ thống thật, một bảng quyết định nên có ít nhất các cột sau:

| Trường | Mục đích |
| --- | --- |
| Resource / operation | Tin đăng/giá/lịch/quote, hành động cụ thể |
| Actor / quyền | Ai có thể làm, quyền kiểm tra ở đâu |
| Business invariant | Điều không được vi phạm |
| Conflict signal | 412, 409, revision gap, duplicate key |
| Authority | Server, approver, user owner hay workflow |
| Automatic policy | Auto-rebase? Reject? Queue? |
| Manual policy | Ai được chọn/duyệt, cần xem thông tin gì |
| UX outcome | Message, dirty draft, retry button, lựa chọn khác |
| Audit requirement | Actor, revision, transaction ID, reason |
| Test evidence | Unit, HTTP, backend contention, end-to-end |

### 33.1. Ví dụ policy đã điền: sửa title

~~~text
Resource:        listing p1
Operation:       PATCH title
Actor:           verified listing owner
Invariant:       listing.status=open, title hợp lệ
Conflict:        412 If-Match mismatch
Automatic:       nếu server.title==base.title và
                 không có cross-field constraint -> auto-rebase
Manual:          nếu local.title và server.title khác base
UX:              ba cột base/local/latest
Audit:           revision before/after + actor
Tests:           pure merge, 412 flow, CAS backend
~~~

### 33.2. Ví dụ policy đã điền: giá thuê

~~~text
Resource:        listing p1 + quotes liên quan
Operation:       price change
Actor:           role được ủy quyền
Invariant:       approved quote snapshot không bị sửa ngầm
Conflict:        concurrent listing revision, quote/status đổi
Automatic:       KHÔNG auto-rebase giá trong bài
Manual:          xem latest price, quotes, quyền và approval
UX:              "Cần xem lại thay đổi giá"
Audit:           actor, expectedVersion, approved reason
Tests:           protected field, 412, permission, quote immutability
~~~

### 33.3. Ví dụ policy đã điền: booking slot cuối

~~~text
Resource:        slot-09
Operation:       confirm reservation
Actor:           authorized renter
Invariant:       confirmedCount <= capacity
Conflict:        atomic UPDATE no row / 409 SLOT_FULL
Automatic:       reject booking thứ hai
Manual:          chọn slot khác hoặc waitlist
UX:              không hiển thị "confirmed" trước server success
Audit:           booking ID, actor, slot, transaction
Tests:           two concurrent actors, retry same key, rollback
~~~

### 33.4. Thay đổi chính sách là một thay đổi có migration risk

Nếu doanh nghiệp chuyển từ auto-merge title sang review tất cả nội dung, phải cập nhật pure policy, UI, server contract và tests. Nếu thêm field `depositVnd`, không vô tình đưa vào generic auto-merge bằng cách mở rộng loop tất cả keys; **allowlist** phải được review.


## 34. Các antipattern giải quyết xung đột

| Antipattern | Rủi ro | Cách thiết kế đúng hơn |
| --- | --- | --- |
| “Dữ liệu nào về cuối thì thắng” | Mất thay đổi hợp lệ | Version/ETag và policy theo field |
| Dùng timestamp client chọn người thắng | Clock skew, spoof | Server transaction/revision, quyền |
| Bỏ `If-Match` khi gặp 412 | Lost update, overwrite | GET latest, review/rebase rồi CAS |
| Retry PATCH 412 không đổi gì | Loop, không giải conflict | Phân loại và dùng ETag mới có policy |
| Coi 409 là lỗi mạng rồi retry ngay | Booking trùng, spam | Domain outcome và phương án khác |
| Dùng `switchMap` cho mọi POST/PATCH | Client cancel nhưng server có thể commit | Single-flight/keyed queue/idempotency |
| Một `loading:boolean` cho nhiều writes | Spinner sai khi lệnh chồng nhau | Trạng thái theo resource/command ID |
| Merge mọi fields khác nhau tự động | Vỡ invariant cross-field | Allowlist, dependency checks |
| Cho price cùng policy với description | Thay giá vô ý | Protected field + review/approval |
| `form.patchValue(latest)` sau 412 | Xóa bản nháp user | Giữ base/local/latest riêng |
| PUT cả object draft cũ sau rebase | Ghi đè field B mới sửa | PATCH chỉ fields cần thay |
| Đưa `status:'open'` vào content PATCH | Hồi sinh tin closed | Command reopen riêng |
| Client tự `confirmedCount++` | Overbooking | Transaction/conditional update |
| Check capacity bằng GET rồi INSERT | TOCTOU race | Atomic write + constraint |
| Chỉ dùng idempotency, không check capacity | Nhiều actors vẫn overbook | Capacity guard + idempotency |
| Chỉ dùng capacity, không dedup lệnh | Một actor có thể đặt lặp | Unique constraint/key |
| Retry POST với key mới sau timeout | Duplicate side effect | Same key cho cùng logical command |
| Dùng same key cho payload rebase khác | Server trả sai cached outcome | Key mới cho attempt mới theo contract |
| Dùng client role để force write | Bypass authorization | Server kiểm quyền |
| Dùng generic Error.message để phân policy | Lỗi do đổi ngôn ngữ | Stable domain error codes |
| Tất cả lỗi là `failed:'network'` | Retry sai 403/422 | Phân loại forbidden/validation/server |
| Catch 412 rồi `of(base)` | UI báo saved giả | Trạng thái conflict, GET latest |
| Store draft và confirmed trong một object | Không biết gì đã commit | Tách baseline/unsaved draft |
| GET cũ được ghi sau PATCH mới | Dữ liệu lùi revision | Entity key + revision guard |
| So revision p1 với p2 | Bỏ kết quả hợp lệ | Scope version theo entity |
| Accepted quote đọc giá listing latest | Thay đổi hợp đồng ngầm | Snapshot quote riêng |
| Effects được provide trùng | Hai writes cho một action | Provider owner rõ, exact-count test |
| Reducer làm HTTP hoặc telemetry | Không thuần/replay sai | Effects/API, reducer thuần |
| Retry toàn bộ outbox offline song song | Vi phạm dependency | Queue keyed/order + revalidate |
| Copy raw payload vào logs | Rò PII, bí mật | Structured metadata allowlist |
| Chỉ test state cuối | Bỏ sót HTTP thừa và race | Assert requests, intermediate transitions |
| Coi HTTP cancel là server rollback | Quyết định sai về ghi | Backend confirmation/read-back |
| Tự “resolve” status closed | Vượt state machine | Admin workflow riêng có audit |
| Không giới hạn auto-rebase | Retry storm khi tranh chấp liên tục | Bounded attempts rồi review |
| Tắt lỗi bằng optimistic success | UI nói đã lưu khi chưa commit | Pending/confirmed rõ ràng |

### 34.1. Câu hỏi chẩn đoán ngắn

Khi thấy state sai, hỏi **nguyên nhân thuộc lớp nào**:

1. **Client sequencing:** response GET cũ ghi lên GET mới?
2. **Entity version:** GET cũ ghi đè PATCH đã commit?
3. **Write precondition:** PATCH stale thiếu ETag?
4. **Domain invariant:** slot hết hoặc tin closed?
5. **Authorization:** actor hết quyền?
6. **Duplicate command:** user retry sau timeout?
7. **UI merge:** draft bị reset khi GET latest?
8. **Backend transaction:** check và write không nguyên tử?

Chỉ sau khi định đúng lớp mới chọn operator/guard/policy phù hợp.

## 35. Checklist review chính sách xung đột

### 35.1. Business invariants và ownership

1. **Đã xác định resource/operation và quyền actor chưa?**
2. **Đã ghi rõ điều tuyệt đối không được xảy ra sau commit chưa?**
3. **Có phân biệt confirmed state với local draft/preview không?**
4. **Có định nghĩa source of truth cho mỗi field không?**
5. **Có các state transitions hợp lệ/không hợp lệ không?**
6. **Tin closed có bị chặn PATCH content thông thường không?**
7. **Giá, tiền đặt cọc, quote/hợp đồng có được phân loại protected fields không?**
8. **Trường có phụ thuộc chéo nào khiến disjoint merge không an toàn không?**
9. **Mỗi quyết định reject/review/auto có rationale rõ không?**
10. **Backend kiểm tra quyền thay vì tin role từ client không?**

### 35.2. Protocol và concurrency

11. **Mỗi snapshot có server revision và strong ETag hợp lệ không?**
12. **GET/2xx response trả body và ETag tương ứng không?**
13. **Client gửi nguyên văn `If-Match`, không tự dựng validator không?**
14. **CORS có cho đọc ETag trong browser không?**
15. **Backend compare-and-set trong transaction/atomic write không?**
16. **Có phân biệt 412 stale với 409 domain conflict không?**
17. **403/422 có bị retry mù như network error không?**
18. **Các đường ghi từ admin/job/API khác có tuân thủ invariant không?**
19. **Booking capacity được bảo vệ bằng atomic update/constraint không?**
20. **Cùng actor/key retry có tạo duplicate side effect không?**
21. **Cùng idempotency key nhưng payload khác có bị từ chối không?**
22. **Retry sau timeout có policy về key và transaction outcome không?**
23. **Có giới hạn số lần tự rebase/retry không?**
24. **Version có scope entity rõ và monotonic đúng contract không?**
25. **Server audit gắn với commit, actor và revision không?**

### 35.3. Pure merge policy

26. **Three-way compare dùng base/local/latest, không chỉ hai giá trị không?**
27. **Auto-rebase chỉ cho fields trong allowlist không?**
28. **Same-field khác nhau có chuyển review không?**
29. **Cùng thay đổi đến cùng giá trị có được nhận là hội tụ không?**
30. **Price stale có bắt buộc review theo policy không?**
31. **Closed/paused/permission changes có chặn auto-merge không?**
32. **Auto-rebase chỉ gửi patch fields local, giữ server fields mới không?**
33. **Candidate preview có bị hiểu nhầm là snapshot đã commit không?**
34. **Lần PATCH sau hòa giải vẫn dùng ETag latest không?**
35. **Nếu lại nhận 412, có fail sang review thay vì loop không?**
36. **Pure resolver có immutable và deterministic không?**

### 35.4. Angular/RxJS/NgRx và UX

37. **Component giữ draft qua HTTP 412 không?**
38. **Save outcome có command ID guard để bỏ kết quả cũ không?**
39. **Nguồn GET và write có concurrency operator riêng không?**
40. **`switchMap` có bị lạm dụng cho writes không?**
41. **`exhaustMap` có đúng scope một editor thay vì global không?**
42. **`catchError` nằm trong inner để stream còn nghe lệnh mới không?**
43. **Có phân biệt `saving`, `conflict`, `saved` và `failed` không?**
44. **Có màn so base/local/latest và quyền lựa chọn rõ không?**
45. **Có thao tác bỏ draft khác thao tác hủy gửi request không?**
46. **Cache GET cũ có bị chặn theo revision sau PATCH không?**
47. **Accepted quote giữ snapshot thay vì đọc listing price mới không?**
48. **Offline outbox có tái xác thực và kiểm precondition không?**
49. **Nhiều tabs/websocket chỉ dùng làm hint, không thay server CAS không?**
50. **Telemetry có tránh token, PII và raw payload không?**

### 35.5. Bằng chứng kiểm thử bắt buộc

| Policy | Test tối thiểu |
| --- | --- |
| Auto merge disjoint text | Pure test: patch chỉ chứa local field |
| Same-field conflict | Pure test: review-required, giữ draft |
| Price protected | Pure test: concurrent price edit → review |
| Closed listing | Pure test + server integration |
| Conditional write | HTTP test If-Match + backend CAS contention |
| Lost-update protection | Hai editors cùng base, chỉ một write đầu commit |
| Rebase successful | 412 → GET v8 → PATCH ETag v8 → saved v9 |
| Race rebase lần 2 | 412 lặp → bounded review |
| Booking capacity=1 | Concurrent two-actor server test, 1 success |
| Duplicate booking | Retry same idempotency key không tạo thêm record |
| Network/403/422 | Không gộp thành “stale conflict” |
| GET cũ sau PATCH | Entity revision guard, không downgrade |
| UI unsaved draft | Form vẫn giữ nội dung qua HTTP 412 |
| NgRx stale action | Reducer command ID guard |
| Offline replay | Refresh latest/precondition/rights trước commit |

## 36. Bài tập tự luyện theo tình huống

**Dữ liệu chung:** `listingV7` có ID `p1`, title “Studio gần hồ”, description “Có ban công”, giá 8.500.000 VND/tháng, `revision=7`, `ETag="rev-7"`, `status=open`. `listingV8` đổi description thành “Có ban công và máy lạnh”, `revision=8`, `ETag="rev-8"`. Một slot tham quan `slot-09` có `capacity=1` và `confirmedCount=0`. Mỗi bài dưới đây là **tình huống riêng**, không cộng dồn các ca độc lập.

### Bài 1 — Phân loại xung đột

Một GET A về sau GET B; một PATCH A bị 412; một booking bị 409. Chỉ rõ loại conflict và tầng chịu trách nhiệm giải quyết từng trường hợp.

### Bài 2 — Viết business invariant

Viết ít nhất 5 invariants cho tin đăng, giá, slot và quote đã được khách chấp nhận. Phân loại invariant nào cần server transaction.

### Bài 3 — Actor/authority

Người thuê gửi payload `{monthlyRentVnd:1}` với field `role:'admin'`. Server và UI phải làm gì? Vì sao client role không có giá trị phân quyền?

### Bài 4 — Hai fields độc lập

A sửa title “Studio nhìn ra hồ” trên v7; B lưu description mới thành v8. Cho biết patch tối thiểu của A sau 412 và header If-Match.

### Bài 5 — Same-field

A sửa title “Studio nhìn ra hồ”, B sửa title “Studio sát hồ”. Tạo `ReviewIssue` và mô tả ba lựa chọn UI hợp lệ.

### Bài 6 — Cùng giá trị

A và B đều sửa title thành “Studio nhìn ra hồ”; B lưu trước. Sau 412, A cần gửi PATCH nữa không? Nêu kết quả resolver.

### Bài 7 — Giá thuê

A sửa giá thành 9.000.000 VND/tháng từ base v7; B chỉ sửa description thành v8. Vì sao bài chọn review, không auto-merge price?

### Bài 8 — Tin đóng

A có draft sửa title trên v7, B đóng tin thành v8. Client có được gửi PATCH `{title,...,status:'open'}` không? Lệnh nào cần workflow riêng?

### Bài 9 — Mô hình kiểu dữ liệu

Viết TypeScript discriminated union phân biệt `already-applied`, `auto-rebase` và `review-required`, kèm metadata cần UI hiển thị.

### Bài 10 — Pure three-way merge

Viết hàm thuần tính patch của các fields title/description. Với B và S chỉ đổi mô tả, patch cuối phải chứa gì, tuyệt đối không chứa gì?

### Bài 11 — Field dependency

Giả sử title chứa số tiền thuê và description chứa điều khoản thanh toán. Vì sao “title khác price field” chưa đủ để tự merge? Chính sách cần thay như thế nào?

### Bài 12 — ETag

Giải thích vì sao `If-Match: "rev-7"` thất bại khi server ở v8 và vì sao `If-Match:*` không phải cách khắc phục hợp lệ.

### Bài 13 — 409 vs 412 vs 422

Phân loại: ETag mismatch; booking hết slot; giá âm; actor bị thu hồi quyền. Nêu HTTP code theo contract bài.

### Bài 14 — HTTP adapter

Viết một `ListingApi.patch` trả Observable, có `If-Match` và `Idempotency-Key`; giải thích việc đọc ETag từ response header và lỗi CORS.

### Bài 15 — Atomic write

Một backend thực hiện SELECT revision rồi UPDATE không guard. Vẽ lịch A/B để gây lost update; sửa bằng UPDATE có precondition nguyên tử.

### Bài 16 — Booking slot cuối

Hai actors cùng đặt slot-09. Đề xuất test backend với hai transactions và các assertions về số success, số 409, confirmedCount và reservation records.

### Bài 17 — Booking retry

Một POST booking đã commit nhưng response bị mất. Client retry với key nào? Server phải giữ dữ liệu gì để tránh đặt lặp?

### Bài 18 — Key dùng sai payload

Command `edit-101` gửi patch title; lần rebase gửi patch khác và ETag mới nhưng tái dùng `edit-101`. Vì sao có nguy cơ trả cached outcome sai?

### Bài 19 — Save double click

Một editor phát hai events Save khi PATCH đầu chưa hoàn tất. `exhaustMap` giúp gì, còn bảo đảm nào vẫn phải đặt ở server?

### Bài 20 — Save p1/p2 song song

Cùng một root Effect dùng `exhaustMap` cho mọi entity. Save p1 đang pending, user Save p2. Điều gì sai? Thiết kế keyed concurrency ra sao?

### Bài 21 — Chuỗi 412 → 200

Từ v7/v8 như bài: mô tả chính xác request order, headers, quyết định resolver và state phase khi lưu title thành v9.

### Bài 22 — 412 lần hai

A đã rebase trên v8, C lại commit v9 trước PATCH của A. Có nên tự động lặp mãi không? Đề xuất giới hạn/review.

### Bài 23 — HTTP 409 là closed

Server trả `409 LISTING_CLOSED`. Client có nên tự GET rồi auto-rebase title không? Phải giữ draft và UI thế nào?

### Bài 24 — Không mất input

Tạo test mô phỏng user gõ title, nhận 412, GET latest. Assertion nào chứng minh draft chưa bị ghi đè bởi server response?

### Bài 25 — GET sau PATCH

GET p1 rev7 đang pending; PATCH trả p1 rev8, rồi GET rev7 tới muộn. Request ID của GET vẫn current. Viết hàm nhận snapshot theo revision để không downgrade.

### Bài 26 — Quote snapshot

Khách chấp nhận quote giá 8.500.000 VND/tháng; sau đó listing price đổi 9.000.000. Selector trang hợp đồng phải đọc field ở đâu và vì sao?

### Bài 27 — Offline replay

User giữ draft v7 trong offline, server đã closed v9 khi online lại. Mô tả sequence reconnect và kết quả UI; có được gửi PATCH không điều kiện không?

### Bài 28 — Multi-tab

Tab B gửi BroadcastChannel “p1 rev8”. Tab A có draft chưa lưu. Tab A nên làm gì trước khi Save và không được làm gì với FormControl?

### Bài 29 — Telemetry

Thiết kế bản ghi an toàn nối hai attempts `edit-101` và `edit-102` mà không log raw description, token, tên người thuê.

### Bài 30 — Tự thiết kế policy đầy đủ

Thêm field `depositVnd` và command `priceApproved`. Thiết kế actor/permission, protected status, conflict rule, API precondition, UI review và ít nhất 8 tests. Nêu điều kiện dữ liệu không được auto merge.

## 37. Gợi ý tự đối chiếu

<details>
<summary>Mở gợi ý sau khi tự giải bài</summary>

1. GET stale: client request sequencing; PATCH 412: optimistic concurrency/three-way policy; booking 409: server invariant.
2. Ví dụ capacity, quyền, closed transitions, quote snapshot, nonnegative price. Capacity/booking và multi-resource quote cần server transaction/constraints.
3. Backend xác thực actor; 403 nếu không được phép, payload role client không cấp quyền. UI giải thích, không force.
4. Patch chỉ `{title:'Studio nhìn ra hồ'}` với `If-Match: "rev-8"`.
5. `{code:'same-field',field:'title'}`; giữ server, chọn local sau review và conditional save, hoặc chỉnh lại.
6. `already-applied` nếu không còn local field khác cần lưu; không PATCH lại title.
7. Price là protected: có thể ảnh hưởng quote/approval; review trước khi commit.
8. Không được. Reopen là domain command riêng được phân quyền/audit.
9. Dùng `kind` discriminator, giữ latest, draft và issues, expectedEtag khi auto.
10. Chỉ local title; không chứa description cũ từ base, không mutate latest.
11. Có cross-field invariant; bổ sung dependency validation hoặc chuyển review thay vì auto.
12. Server ETag v8 khác v7; wildcard không bảo vệ version cũ và có thể mất cập nhật.
13. 412, 409, 422, 403 tương ứng.
14. HttpClient patch `observe:'response'` và HttpHeaders; ETag cần expose qua CORS.
15. A/B đọc rev7 rồi update không guard; `UPDATE...WHERE revision=7`/CAS chỉ một lần commit thành công.
16. Chính xác một confirmed, một SLOT_FULL, confirmedCount=1, một reservation; cần contention test/DB constraints.
17. Cùng logical command/payload dùng cùng key; server lưu fingerprint và outcome, không tạo booking mới.
18. Key dùng cùng payload semantics; rebase thay payload phải dùng key mới theo contract và cùng trace tổng.
19. Client bỏ double click trong một owner; backend vẫn phải idempotent và kiểm invariant.
20. Root exhaustMap bỏ p2; dùng separate per-entity owner hoặc keyed queue, không một flag global.
21. PATCH rev7→412, GET rev8, decide title auto, PATCH title If-Match rev8→200 rev9, state saved sau server commit.
22. Bound auto-rebase, chuyển review sau số lần giới hạn, không loop vô hạn.
23. Không tự merge khi closed; giữ draft, hiện domain-rejected và hướng dẫn phù hợp.
24. `editor.document()?.draft===draftA` theo giá trị; phase conflict, latest riêng, không patchValue vô điều kiện.
25. Chỉ nhận incoming nếu đúng entity key và revision không thấp hơn confirmed current theo contract.
26. Quote/hợp đồng đã chấp nhận giữ snapshot giá riêng, không đọc listing latest.
27. Reauthenticate/GET latest; closed→review/reject, không PATCH không điều kiện; giữ draft theo policy.
28. Hiển thị có phiên bản mới, refetch latest và so sánh; không tự ghi latest vào FormControl đang dirty.
29. Trace chung, hai command IDs, base/latest revisions, outcome/reason code, không raw draft/PII.
30. Deposit protected, quyền quản lý, approval workflow và snapshot quote; test stale, quyền, 412, 409, 422, revision, quote immutability, retry/idempotency.

</details>

### 37.1. Cách tự chấm bài

Với mỗi bài, kiểm tra đủ bốn câu:

- **Given:** Ai đang thao tác, base revision nào, server đang ở version nào?
- **When:** Action/HTTP/transaction xảy ra thế nào?
- **Then:** Auto, review hay reject? Có patch/side effect nào thật sự được commit?
- **Invariant:** Điều gì bắt buộc còn đúng sau tất cả request cạnh tranh?

Không coi một lời giải “dùng `switchMap` để lấy bản mới nhất” là đủ nếu bài toán yêu cầu server CAS, quyền và transaction.

## 38. Tài liệu tham khảo và giới hạn triển khai

- [MDN – If-Match](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/If-Match): HTTP conditional requests và strong validators.
- [MDN – ETag](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/ETag): ETag và caching/concurrency.
- [MDN – 409 Conflict](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/409): xung đột tài nguyên.
- [MDN – 412 Precondition Failed](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/412): precondition HTTP không đúng.
- [Angular – HTTP client](https://angular.dev/guide/http): request, headers, HttpResponse và Observables.
- [Angular – HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController`, `flush` và request assertions.
- [Angular – Signals](https://angular.dev/guide/signals): `signal`, `computed` và ownership của state.
- [Angular – RxJS interop](https://angular.dev/ecosystem/rxjs-interop): vòng đời subscriptions.
- [RxJS – exhaustMap](https://rxjs.dev/api/operators/exhaustMap): chính sách bỏ input mới khi inner đang active.
- [RxJS – concatMap](https://rxjs.dev/api/operators/concatMap): tuần tự hóa operations.
- [RxJS – switchMap](https://rxjs.dev/api/operators/switchMap): hủy inner cũ khi input mới tới.
- [NgRx Store – Reducers](https://ngrx.io/guide/store/reducers): reducer purity và state transitions.
- [NgRx Effects](https://ngrx.io/guide/effects): hành động bất đồng bộ và action outcomes.
- [PostgreSQL – Transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html): isolation, cạnh tranh và transaction semantics.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): liên kết traces qua services.

### 38.1. Code và DB syntax phải khớp môi trường thật

Bài dùng TypeScript/Angular/NgRx theo phong cách hiện đại, SQL pseudocode có `RETURNING` và strong ETag theo hợp đồng minh họa. Khi triển khai thực, phải kiểm tra major versions, schema thực tế, transaction isolation, quyền, CORS, business codes, validator từ server và test runner. Không suy `RETURNING` có cú pháp giống nhau ở mọi cơ sở dữ liệu.

### 38.2. Chưa chạy Content QA hoặc project build

Nội dung này được ghi ở **STEP 4**. Chưa chạy test suite trong repository, kiểm tra học thuật chuyên môn hoặc benchmark. Bước QA tiếp theo cần xác minh toàn bộ snippet ghép file, version APIs, import/type compatibility và các giả định backend của dự án.

### 38.3. Không dùng số liệu minh họa làm dữ liệu thương mại

Giá 8.500.000, 8.700.000 và 9.000.000 VND/tháng, quota=1, revisions 7/8/9 và tên các actor là fixtures. Chính sách thực về giá, đặt cọc, quyền và hợp đồng phải do nghiệp vụ/pháp lý/phần mềm backend của tổ chức định nghĩa, không tự suy từ ví dụ này.

## 39. Tổng kết

- **Xung đột là quyết định nghiệp vụ trước khi là vấn đề RxJS.** Bắt đầu từ invariant, quyền và nguồn sự thật.
- **Stale GET, stale PATCH và capacity conflict là ba vấn đề khác nhau.** `switchMap`/request ID xử lý sequencing ở client; ETag/CAS xử lý lost update; transaction/constraint giữ invariant.
- **Không có quy tắc “last-write-wins” an toàn cho tất cả dữ liệu.** Timestamp client không quyết định người có quyền.
- **Three-way merge dùng base, local và latest.** Chỉ auto-rebase fields independent được allowlist; same-field khác nhau phải review.
- **Giá, quote, trạng thái closed và booking cần policy riêng.** Không tự overwrite, không tự hồi sinh tin và không xác nhận slot vượt capacity.
- **PATCH sau conflict vẫn có `If-Match` mới.** Một preview auto-merge chưa phải commit, và 412 lặp phải có giới hạn.
- **Idempotency bảo vệ retry của logical command; transaction bảo vệ invariant.** Không thay thế hai việc này bằng một operator ở client.
- **Giữ bản nháp riêng với server-confirmed state.** Đừng xóa input khi GET latest hoặc 412 đến.
- **Signals/NgRx biểu diễn state rõ ràng; RxJS Effects sở hữu async operations.** Lựa chọn `exhaustMap`, `concatMap`, `switchMap` theo semantics nghiệp vụ và scope đúng.
- **GET cũ sau PATCH cần revision guard trên entity.** Request ID mới nhất của một stream không nhất thiết là bản dữ liệu mới nhất.
- **UI phải cho người dùng hiểu nguyên nhân và quyền lựa chọn.** “Cần xem lại”, “Đã xác nhận” và “Không thể đặt chỗ” không phải cùng một lỗi chung.
- **Test cả client lẫn server.** Pure merge test, HTTP 412/409, integration editor flow, backend contention, idempotency và audit mới tạo đủ bằng chứng.
- **Công việc chưa xác nhận không được nói là đã hoàn thành.** Khi client bị cancel hoặc mạng lỗi, server có thể đã commit; cần read-back/operation tracking đúng hợp đồng.

Một thiết kế giải quyết xung đột tốt không chỉ bảo đảm “màn hình hiện giá trị mới nhất”. Nó trả lời được: **ai có quyền quyết định, dữ liệu nào được phép hòa giải, bất biến nào phải giữ, hành động nào đã thật sự commit, và người dùng sẽ làm gì khi hai ý định hợp lệ không thể tự ghép**. Khi các câu trả lời này được chuyển thành quy tắc thuần, precondition/transaction ở server, state machine ở Angular và bộ test xác định, ứng dụng có thể duy trì tính nhất quán ngay cả dưới những luồng sự kiện bất đồng bộ phức tạp.
