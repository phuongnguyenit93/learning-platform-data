# Phân trang, tìm kiếm và xử lý lỗi khi quản lý nhiều đối tượng

Một script quản trị Keycloak có thể hoạt động đúng với vài user nhưng thất bại khi xử lý hàng chục nghìn đối tượng. Lỗi thường không nằm ở cú pháp một request, mà ở cách duyệt nhiều trang, nhận diện đúng tài nguyên, retry sau gián đoạn và xác định những gì thật sự đã hoàn tất.

Bài học tập trung vào Admin REST API, dùng user làm ví dụ chính rồi mở rộng sang client, group và organization. Các ví dụ áp dụng đa nền tảng, không phụ thuộc Java hoặc Spring. Hợp đồng tham số cần đối chiếu đúng phiên bản Keycloak đang chạy.

## 1. Xác định phạm vi công việc trước khi duyệt dữ liệu

Một công việc hàng loạt cần biết rõ:

```text
Server và realm đích
Loại đối tượng và điều kiện chọn
Danh tính quản trị cùng phạm vi quyền nhìn thấy dữ liệu
Thay đổi mong muốn
Giới hạn số lượng và concurrency
Cách ghi checkpoint, đối chiếu và báo kết quả
```

Không suy ra rằng danh sách một tài khoản quản trị đọc được là toàn bộ tài nguyên trong realm. Quyền quản trị chi tiết có thể lọc kết quả, còn user federation có thể ảnh hưởng nguồn và hành vi tìm kiếm.

Nên bắt đầu bằng chế độ chỉ lập kế hoạch: thu ID, lý do chọn và thay đổi dự kiến. Bước áp dụng chỉ xử lý những ID đã được xác định, với kiểm tra trạng thái hiện hành phù hợp.

## 2. Hiểu `first` và `max` trong offset pagination

Nhiều endpoint Admin REST API dùng:

- `first`: offset, số vị trí bắt đầu trong tập kết quả theo hợp đồng endpoint.
- `max`: số kết quả tối đa yêu cầu cho một trang.

Ví dụ lấy trang user đầu tiên:

```bash
curl --silent --show-error --fail-with-body --get \
  'https://identity.example.org/admin/realms/learning-prod/users' \
  --header "Authorization: Bearer ${ADMIN_ACCESS_TOKEN}" \
  --data-urlencode 'first=0' \
  --data-urlencode 'max=100' \
  --data-urlencode 'briefRepresentation=true'
```

Token được cấp trước bằng danh tính có quyền phù hợp và không được in ra log. Realm trong đường dẫn là tên realm, không phải ID nội bộ.

Với endpoint user được tham chiếu, phản hồi thành công là một mảng các representation. Các tham số được mô tả trong [Keycloak Admin REST API — Users](https://www.keycloak.org/docs-api/26.8.1/rest-api/index.html#_users).

### 2.1. Không mặc định mọi endpoint có cùng hợp đồng

Endpoint user, group con, organization và các danh sách quan hệ có thể khác nhau về:

| Khía cạnh | Điều cần kiểm tra |
|---|---|
| Mặc định trang | Có endpoint mặc định số lượng nhỏ hơn endpoint khác |
| Tham số tìm kiếm | `search`, bộ lọc field, `q`, `exact` không cùng nghĩa ở mọi nơi |
| Representation | Đầy đủ hay brief, có lồng hierarchy hay không |
| Quyền nhìn thấy | Kết quả có thể được lọc theo quyền caller |
| Thứ tự | Không mặc định có sort theo ID hoặc một thứ tự có thể yêu cầu tùy ý |
| Điều kiện kết thúc | Phải dựa trên hợp đồng và hành vi đã kiểm chứng của endpoint |

Không đặt `max` âm hoặc rất lớn chỉ để cố tải toàn bộ realm một lần. Điều đó có thể làm tăng bộ nhớ, độ trễ và tải cho database hoặc federation backend.

### 2.2. Mảng rỗng phải là kết quả hợp lệ, không phải lỗi bị che

Chỉ xem `[]` là một trang rỗng khi request đã thành công và JSON có đúng kiểu dữ liệu mong đợi. Không biến timeout, HTML từ proxy, lỗi parse hoặc `403` thành mảng rỗng rồi kết luận đã duyệt xong.

Tương tự, `204 No Content` của một endpoint mutation không phải JSON để luôn gọi parser. Bộ xử lý HTTP cần tôn trọng status và response contract của từng thao tác.

## 3. Ví dụ duyệt trang để lập inventory

Đoạn JavaScript sau minh họa cấu trúc điều phối. `readPage` là hàm HTTP đã có timeout và kiểm tra lỗi; `saveCandidate` ghi một candidate duy nhất theo khóa run/realm/ID. Đây không phải SDK Keycloak.

```javascript
async function collectUserCandidates({
  readPage,
  saveCandidate,
  pageSize = 100,
  maxPages = 10000
}) {
  let first = 0;
  let received = 0;

  for (let pageNumber = 0; pageNumber < maxPages; pageNumber++) {
    const users = await readPage({
      first,
      max: pageSize,
      briefRepresentation: true
    });

    if (!Array.isArray(users)) {
      throw new Error('Phản hồi danh sách user không hợp lệ');
    }

    if (users.length === 0) {
      return { received, pagesRead: pageNumber + 1 };
    }

    for (const user of users) {
      if (!user || typeof user.id !== 'string' || user.id.length === 0) {
        throw new Error('User không có định danh hợp lệ');
      }

      await saveCandidate({ id: user.id, username: user.username });
    }

    received += users.length;
    first += users.length;
  }

  throw new Error('Vượt giới hạn trang; cần kiểm tra trước khi tiếp tục');
}
```

Ví dụ dùng số lượng hàng nhận được để tiến offset và dừng ở trang rỗng, trong điều kiện endpoint có hợp đồng phù hợp. Không lấy đây làm iterator dùng được cho mọi API. Nếu endpoint có giới hạn hoặc quy tắc khác, adapter phân trang phải phản ánh quy tắc đó.

`saveCandidate` cần chống trùng bằng ID; với khối lượng lớn nên dùng một kho checkpoint có ràng buộc duy nhất thay vì giữ mọi object đầy đủ trong RAM. Các ID là giá trị opaque: không ép mọi user ID phải là UUID nếu nguồn federation sử dụng định dạng khác.

Trong giai đoạn này không sửa những đối tượng đang được quét. Mã duyệt trang không tạo snapshot nhất quán của một tập dữ liệu đang thay đổi.

## 4. Offset có thể bỏ sót khi vừa đọc vừa thay đổi

Giả sử danh sách user bị vô hiệu hóa gồm:

```text
U1, U2, U3, U4, U5, U6
```

Script đọc `first=0,max=2`, nhận U1 và U2 rồi bật lại hai user này. Danh sách lọc theo `enabled=false` lúc đó còn:

```text
U3, U4, U5, U6
```

Nếu script đọc tiếp `first=2,max=2`, nó có thể nhận U5 và U6. U3 và U4 bị bỏ qua do các hàng trước đã biến mất khỏi tập kết quả.

Lỗi tương tự xảy ra khi xóa đối tượng trong lúc phân trang hoặc sửa một thuộc tính đang dùng làm bộ lọc/thứ tự.

### 4.1. Tách quét ID khỏi áp dụng thay đổi

Một quy trình chắc chắn hơn:

```mermaid
flowchart LR
    S[Quét danh sách trong phạm vi đọc] --> P[Lưu candidate ID và điều kiện]
    P --> R[Đọc trạng thái mới nhất từng ID]
    R --> V[Kiểm tra còn đúng điều kiện]
    V --> M[Áp dụng thay đổi có kiểm soát]
    M --> B[Đọc lại / đối chiếu]
    B --> C[Ghi checkpoint theo đối tượng]
```

Tách hai bước tránh việc chính script làm co hoặc đổi thứ tự tập đang quét. Tuy nhiên người khác hoặc tiến trình đồng bộ vẫn có thể thay đổi dữ liệu giữa các trang.

### 4.2. Chống trùng không đồng nghĩa không bỏ sót

Deduplicate ID giúp không thực hiện cùng đối tượng nhiều lần. Nó không phát hiện được mọi đối tượng chưa từng xuất hiện do tập kết quả thay đổi.

Khi yêu cầu phải có một inventory hoàn chỉnh tại một thời điểm, cần thiết kế cửa sổ kiểm soát thay đổi, nguồn danh sách có snapshot phù hợp hoặc cơ chế đối chiếu bổ sung. Không tự thêm tham số cursor, sort hay snapshot mà endpoint Keycloak không hỗ trợ.

Trong một hệ thống luôn thay đổi, có thể dùng các vòng đối soát theo nguồn có thẩm quyền và ghi rõ giới hạn của từng lần quét. Không báo “toàn bộ realm tại thời điểm T” nếu chỉ duyệt offset trong lúc dữ liệu biến động liên tục.

## 5. Tìm kiếm để chọn ứng viên, ID để tác động

Tìm kiếm mơ hồ phù hợp cho người vận hành khám phá dữ liệu. Nó không nên trực tiếp chọn mục tiêu cho thao tác nhạy cảm.

Ví dụ tìm username chính xác trên endpoint user:

```bash
curl --silent --show-error --fail-with-body --get \
  'https://identity.example.org/admin/realms/learning-prod/users' \
  --header "Authorization: Bearer ${ADMIN_ACCESS_TOKEN}" \
  --data-urlencode 'username=svc-course-sync' \
  --data-urlencode 'exact=true' \
  --data-urlencode 'first=0' \
  --data-urlencode 'max=20'
```

`exact` áp dụng theo mô tả endpoint, không tự làm mọi tham số tìm kiếm ở mọi tài nguyên trở thành exact. Dùng bộ lọc theo field khi cần nhắm một field, thay vì một `search` tổng quát có thể khớp username, tên hoặc email.

Sau tìm kiếm, kiểm tra số kết quả, realm, định danh và những điều kiện chọn. Nếu mong đúng một đối tượng mà nhận nhiều hoặc không rõ ràng, không chọn `results[0]` để tiếp tục.

### 5.1. Email không phải khóa toàn cục mặc định

Không giả định một email luôn xác định duy nhất một user trong mọi cấu hình realm/federation. Không tự ghép hoặc xóa tài khoản chỉ dựa trên email giống nhau.

Tương tự, client ID dạng tên và ID nội bộ của client là các giá trị khác nhau. Nhiều endpoint client yêu cầu ID nội bộ ở path, không phải chuỗi `clientId` hiển thị. Group có cùng tên ở các nhánh khác nhau cũng cần phân biệt bằng ID/phạm vi.

### 5.2. Mã hóa query và giữ nguyên ngữ nghĩa

Dùng bộ dựng query của thư viện hoặc `--data-urlencode`. Ký tự `+`, `&`, khoảng trắng hoặc dấu ngoặc kép trong dữ liệu không được ghép thẳng vào URL theo cách làm đổi tham số.

Không trộn nhiều tham số search mà chưa hiểu precedence của endpoint. Một API có thể bỏ qua một số bộ lọc khi `search` tổng quát hiện diện. Cần thử bằng dữ liệu đại diện và đối chiếu tài liệu phiên bản.

## 6. Kết quả tìm kiếm chịu ảnh hưởng của quyền và nguồn dữ liệu

Khi dùng fine-grained admin permissions, Keycloak có cơ chế lọc những tài nguyên caller được xem trong truy vấn. Một service account quyền hẹp có thể nhận ít user hơn tài khoản realm admin. Cơ chế này được mô tả trong [Defining permissions for viewing realm resources](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_fine_grain_permissions).

Vì vậy:

- Không coi danh sách rỗng là bằng chứng chắc chắn không tồn tại tài nguyên trong toàn realm.
- Không dùng tài khoản toàn quyền để kiểm chứng inventory mà automation quyền hẹp sẽ thực hiện rồi giả định kết quả giống nhau.
- Không cấp thêm `realm-admin` chỉ để số lượng trả về “đúng hơn” khi chưa xác định phạm vi cần thiết.

User federation cũng có thể làm truy vấn đi đến nguồn ngoài và phát sinh thêm độ trễ hoặc hành vi import theo cấu hình. Một job đọc số lượng lớn không nên được coi là không có tác động vận hành chỉ vì dùng GET.

Endpoint `count` hữu ích cho quan sát, nhưng phải cùng điều kiện lọc, cùng danh tính và đúng ngữ nghĩa phiên bản. Không lấy một count ở đầu job làm số trang bất biến trong khi dữ liệu hoặc quyền vẫn đổi.

## 7. Phân loại lỗi trước khi quyết định retry

| Tình huống | Cách xử lý theo hướng thiết kế |
|---|---|
| `400` | Kiểm tra payload, field và điều kiện; thường không retry nguyên trạng |
| `401` | Kiểm tra token/luồng xác thực; có thể lấy token mới và thử lại trong giới hạn phù hợp |
| `403` | Xác định thiếu quyền hoặc phạm vi không được phép; không lặp cùng request để hy vọng thành công |
| `404` | Đối chiếu realm/ID và trạng thái hiện tại; có thể đối tượng đã bị thay đổi/xóa |
| `409` | Xung đột trạng thái hoặc định danh; đọc lại và quyết định theo trạng thái mong muốn |
| `429` | Giảm tốc, xử lý `Retry-After` nếu có, giới hạn concurrency |
| `5xx` hoặc lỗi mạng | Phân loại lỗi tạm thời và xem request có thể đã được thực hiện chưa |
| `2xx` nhưng body sai schema | Lỗi hợp đồng hoặc thành phần trung gian, không coi là thành công hợp lệ |

Đây là bảng phân loại, không thay tài liệu từng endpoint. Mã lỗi có thể do Keycloak, proxy hoặc thành phần trung gian tạo ra.

### 7.1. Không tạo vòng lặp refresh vô hạn

Nếu hàng trăm worker cùng gặp token hết hạn rồi đồng thời xin token mới, job có thể tạo thêm tải lớn. Cần điều phối lấy token, timeout và số lần thử lại.

Một `403` không được sửa bằng cách refresh liên tục. Audience/client/role scope hoặc policy sai cũng cần chẩn đoán, không cấp thêm quyền ngẫu nhiên.

### 7.2. Not found không luôn là thành công

Với một kế hoạch xóa theo ID đã xác nhận, đối tượng không còn tồn tại có thể phù hợp trạng thái mong muốn. Nhưng `404` do sai realm hoặc sai URL không thể được ghi như “đã xóa thành công”.

Với kế hoạch cập nhật, đối tượng biến mất có thể cần trạng thái skipped/conflict riêng. Không tự tạo một đối tượng mới để thay thế khi nhiệm vụ chỉ là cập nhật đối tượng hiện có.

## 8. Retry phải xét idempotency và kết quả không rõ

Timeout chỉ nói client chưa nhận được kết quả đúng hạn. Nó không chứng minh máy chủ chưa thực hiện request.

Ví dụ:

```text
Client gửi POST tạo user
Keycloak đã tạo thành công
Kết nối đứt trước khi client nhận response
Client gửi lại POST
```

Lần sau có thể gặp xung đột, hoặc tạo tác động khác nếu cơ chế định danh cho phép. Không mặc định mọi POST đều an toàn để retry.

[RFC 9110 về HTTP semantics](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2) phân biệt tính idempotent của phương thức. Trong thực tế quản trị, còn phải xem ngữ nghĩa endpoint, điều kiện nghiệp vụ và tác động đi kèm.

### 8.1. Đối chiếu trạng thái sau kết quả không rõ

Một chiến lược theo trạng thái mong muốn:

```text
Gửi mutation
    -> nhận thành công rõ: đọc lại/kiểm chứng theo yêu cầu
    -> nhận lỗi xác định: phân loại và ghi kết quả
    -> timeout hoặc mất kết nối: đánh dấu uncertain
         -> tra lại theo ID/khóa định danh đáng tin
         -> nếu đã đạt trạng thái mong muốn: ghi verified
         -> nếu chưa đạt và có thể retry an toàn: retry có giới hạn
         -> nếu không xác định được: giữ uncertain để xử lý
```

`409` sau POST không tự chứng minh đối tượng hiện có là đối tượng job đã tạo. Cần kiểm tra khóa và thuộc tính sở hữu thích hợp, không chỉ trùng một tên hiển thị.

Nếu response tạo có `Location` hoặc ID, lưu lại theo hợp đồng. Chỉ sử dụng Location trong nguồn/path được phép khi theo liên kết; không gửi token quản trị đến một URL bất kỳ do thành phần không đáng tin trả về.

### 8.2. Backoff có giới hạn

Có thể dùng exponential backoff với jitter để tránh worker retry cùng lúc. Ví dụ khái niệm:

```text
delay = random(0, min(cap, base * 2^attempt))
```

Phải có số lần thử, deadline toàn thao tác và concurrency tối đa. Khi có `Retry-After`, diễn giải đúng dạng số giây hoặc thời gian HTTP. Nếu mốc chờ vượt ngân sách công việc, trì hoãn hoặc dừng có trạng thái, không bỏ qua chỉ dẫn rồi retry sớm.

Không giả định mọi endpoint Keycloak đều có cùng rate limiting hoặc luôn trả `429`; giới hạn có thể đến từ gateway hoặc hệ thống bảo vệ phía trước.

## 9. Batch có checkpoint theo đối tượng, không chỉ theo trang

Lưu “đã đọc đến offset 1000” không đủ để biết user nào đã cập nhật thành công, đặc biệt sau khi tập kết quả thay đổi.

Một trạng thái từng đối tượng có thể gồm:

```json
{
  "run_id": "user-policy-sync-2026-11-30",
  "realm": "learning-prod",
  "object_id": "user-id-7c12",
  "operation": "update-approved-attribute",
  "state": "verified",
  "attempts": 1,
  "plan_version": "v2"
}
```

Đây là schema điều phối minh họa, không phải object Keycloak dựng sẵn. Các trạng thái có thể gồm planned, running, verified, already-correct, skipped, failed và uncertain theo nhu cầu.

Checkpoint cần được ghi bền vững và chống trùng bằng khóa của job/realm/object. Khi khởi động lại, đọc trạng thái thật trước khi lặp lại những mutation không rõ kết quả.

Không đánh dấu job hoàn tất chỉ vì vòng lặp không ném exception. Nếu còn failed, uncertain hoặc chưa xử lý, báo cáo phải thể hiện đúng các phần đó.

## 10. Hạn chế thay đổi ngoài ý định và cạnh tranh cập nhật

Giữa thời điểm lập kế hoạch và cập nhật, một quản trị viên khác có thể sửa cùng đối tượng. Cần đọc lại những field có liên quan và kiểm tra đối tượng còn đáp ứng điều kiện kế hoạch.

Không mặc định Admin REST API luôn hỗ trợ `ETag`/`If-Match`, version hoặc transaction nhiều request theo cùng cách. Nếu endpoint không cung cấp kiểm soát cạnh tranh phù hợp, phải dùng cơ chế điều phối, giới hạn cửa sổ ghi hoặc đối soát theo kiến trúc.

Khi tạo payload cập nhật:

- Chỉ đưa những field cần thiết và được phép theo hợp đồng endpoint.
- Phân biệt bỏ field, giá trị `null` và danh sách rỗng.
- Không gửi lại nguyên representation chứa field chỉ đọc hoặc secret đã được che mà chưa hiểu cách xử lý.
- Không dùng PUT như PATCH mặc định nếu endpoint không có ngữ nghĩa đó.

Một cập nhật “nhỏ” bị xây từ snapshot cũ vẫn có thể ghi đè thay đổi hợp lệ của người khác nếu payload quá rộng.

Với nhiều worker, phân công theo ID hoặc phân vùng công việc ổn định, không để hai worker cùng xử lý một object theo hai desired state khác nhau. Giới hạn concurrency dựa trên sức tải thực tế, gồm cả database và federation backend.

## 11. Quan sát đủ để kiểm toán mà không làm lộ dữ liệu

Nhật ký job nên có run ID, realm, object ID, loại thao tác, status HTTP, số lần thử, độ trễ và kết quả đối chiếu. Có thể lưu diff đã giới hạn để giải thích thay đổi.

Không ghi bearer token, credential hoặc toàn bộ hồ sơ user theo mặc định. Response lỗi có thể chứa thông tin cần che; xử lý và giới hạn trước khi đưa vào log tập trung.

Báo cáo tổng kết có thể phân biệt:

```text
Số hàng nhận từ API
Số ID duy nhất trong inventory
Số đối tượng theo kế hoạch
Số đã đạt trạng thái mong muốn
Số vốn đã đúng
Số bỏ qua do điều kiện đã đổi
Số lỗi xác định
Số kết quả chưa xác định
Số chưa xử lý
```

Số hàng API và số ID duy nhất không nhất thiết bằng nhau nếu có dữ liệu trùng giữa các trang. Chênh lệch cần được giải thích, không chỉ bỏ qua bằng một bộ Set rồi báo tổng không rõ nguồn.

Mức độ hoàn tất phải dựa trên inventory và trạng thái từng mục, kèm giới hạn nhất quán của lần quét.

## 12. Các tình huống kiểm chứng trước khi vận hành rộng

| Tình huống | Điều cần quan sát |
|---|---|
| Ít hơn, bằng và nhiều hơn một page | Không bỏ trang cuối hoặc tạo vòng lặp vô hạn |
| Server trả page nhỏ hơn mong đợi | Adapter không suy diễn sai ngoài hợp đồng |
| Thêm/xóa hoặc đổi bộ lọc khi đang quét | Hiểu rõ trùng/bỏ sót và cơ chế đối chiếu |
| Hai object có tên tương tự | Không chọn nhầm mục đầu tiên |
| Caller quyền hẹp | Inventory phản ánh đúng phạm vi nhìn thấy và không báo quá mức |
| Token hết hạn giữa job | Làm mới có giới hạn, không bão token request |
| Timeout sau mutation | Giữ trạng thái uncertain và đối chiếu trước retry |
| Một object lỗi giữa batch | Những mục khác có trạng thái rõ, không mất checkpoint |
| Job khởi động lại | Không lặp mutation ngoài ý định hoặc bỏ quên mục chưa xác định |
| Cập nhật đồng thời từ nơi khác | Không ghi đè snapshot cũ một cách âm thầm |

Quản trị hàng loạt đáng tin cậy cần ba điều: chọn đúng đối tượng bằng định danh rõ ràng, duyệt dữ liệu với hiểu biết về giới hạn phân trang và ghi nhận kết quả từng thao tác có đối chiếu. Khi ba lớp này được giữ rõ, lỗi mạng hoặc một trang dữ liệu thay đổi không còn dễ biến thành bỏ sót hàng loạt hay thay đổi nhầm tài nguyên.