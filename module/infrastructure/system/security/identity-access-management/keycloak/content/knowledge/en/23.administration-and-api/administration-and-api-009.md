# Tính lặp lại an toàn trong tạo hoặc cập nhật cấu hình

## 1. Chạy lại cùng một yêu cầu phải đưa hệ thống về cùng trạng thái

Một job tạo client có thể bị dừng sau khi Keycloak đã tạo tài nguyên nhưng trước khi job lưu ID. Khi chạy lại, nếu job tiếp tục tạo mới hoặc xóa đối tượng trùng tên để làm lại, nó có thể phá liên kết và tạo thay đổi ngoài mong muốn.

Tính lặp lại an toàn, hay idempotency, hướng tới hành vi: **áp dụng lại cùng trạng thái mong muốn không tạo thêm thay đổi có ý nghĩa sau khi hệ thống đã đạt trạng thái đó**.

Ký hiệu:

```text
reconcile(reconcile(current, desired), desired)
    có kết quả nghiệp vụ tương đương
reconcile(current, desired)
```

Điều này không chỉ có nghĩa một lệnh không báo lỗi. Cần giữ đúng ID, cấu hình, role mapping và những tác dụng phụ có liên quan.

Trong quản trị Keycloak, không có một quy tắc “thử create, lỗi thì update” phù hợp cho mọi tài nguyên. Automation cần hiểu định danh, quyền quản lý, schema và ngữ nghĩa của từng thao tác.

## 2. Phân biệt cấu hình với hành động tạo tác dụng phụ

Một số yêu cầu mô tả trạng thái; những yêu cầu khác là hành động xảy ra một lần.

| Yêu cầu | Cách tiếp cận |
| --- | --- |
| Client có redirect URI cụ thể | Hòa giải cấu hình hiện tại với cấu hình mong muốn |
| User có role nghiệp vụ được giao | Kiểm tra mapping hiện có rồi thêm hoặc gỡ đúng phạm vi |
| Group có thuộc tính được quản lý | So sánh field mà job sở hữu |
| Luân chuyển client secret | Quản lý như một hành động nhạy cảm, không lặp tùy tiện |
| Gửi email hành động | Có thể gửi nhiều lần nếu retry; cần chính sách riêng |
| Xóa tài nguyên | Có ảnh hưởng vòng đời và liên kết; không coi là cập nhật thông thường |

Không chạy lại lệnh sinh secret chỉ vì kết quả GET không cho phép so sánh secret ở dạng rõ. Tương tự, việc một job được chạy hai lần không nên làm người dùng nhận hai email ngoài chính sách.

HTTP method cũng chưa đủ để kết luận mọi chi tiết. Cần kiểm tra hợp đồng endpoint và hành vi của phiên bản, đặc biệt khi provider hoặc tích hợp mở rộng có thể tạo thêm tác dụng phụ.

## 3. Định danh tài nguyên phải có namespace

Một tên đơn lẻ thường chưa đủ để nhận diện đối tượng quản trị.

| Tài nguyên | Khóa nghiệp vụ cần xét |
| --- | --- |
| Client | Realm và `clientId` |
| Realm role | Realm và tên role |
| Client role | Realm, client chứa role và tên role |
| Group | Realm và vị trí trong cấu trúc group theo mô hình |
| Client scope | Realm và tên scope |
| Identity provider | Realm và alias theo cấu hình |
| User | Định danh phù hợp với mô hình user, nguồn dữ liệu và chính sách của realm |

Tên group giống nhau ở hai nhánh không tự là cùng một group. Role `reader` của hai client khác nhau cũng không phải một quyền.

Nhiều API dùng ID nội bộ trong path, trong khi người quản trị khai báo trạng thái mong muốn bằng tên nghiệp vụ. Automation cần phân giải và lưu ánh xạ đúng.

```text
Realm: training
Client ID: portal-web
Internal ID: <client-resource-id>
```

Nếu đối tượng bị xóa rồi tạo lại, ID có thể đổi dù tên vẫn giữ nguyên. Không coi delete-and-recreate là một cách update tương đương.

## 4. Resource ownership và field ownership

Trước khi sửa một tài nguyên, cần trả lời hai câu hỏi:

1. Job có quyền quản lý đối tượng này không?
2. Job sở hữu những field hoặc liên kết nào trên đối tượng đó?

Ví dụ, một job cấu hình redirect URI không nhất thiết được quản lý role, secret hoặc mọi mapper của client.

| Mô hình | Ý nghĩa | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Quản lý toàn bộ tài nguyên | Trạng thái mong muốn là nguồn chính cho tài nguyên | Có thể ghi đè thay đổi thủ công hoặc của hệ thống khác |
| Quản lý một tập field | Chỉ thay những field đã xác định | Cần merge đúng và giữ dữ liệu ngoài phạm vi |
| Quản lý một tập phần tử | Chỉ quản lý một số role mapping, scope hoặc thành viên | Cần phân biệt phần tử job sở hữu với phần tử do bên khác cấp |

Có thể dùng registry hoặc metadata được bảo vệ để ghi nhận quyền quản lý. Một attribute như `managed-by=automation` không đáng tin nếu chính người dùng hoặc caller có thể tự đặt nó để khiến job nhận đối tượng vào phạm vi.

Nếu tài nguyên trùng tên nhưng chưa xác định được ownership, dừng ở trạng thái xung đột. Việc tiếp quản phải là một thay đổi có chủ đích và có thể xem xét, không phải hệ quả mặc định của một lệnh search.

## 5. Khai báo trạng thái mong muốn rõ ràng

Ví dụ một đặc tả ở tầng automation:

```json
{
  "kind": "oidc-client",
  "key": {
    "realm": "training",
    "clientId": "portal-web"
  },
  "ownedFields": [
    "enabled",
    "publicClient",
    "standardFlowEnabled",
    "implicitFlowEnabled",
    "directAccessGrantsEnabled",
    "redirectUris",
    "/attributes/pkce.code.challenge.method"
  ],
  "desired": {
    "enabled": true,
    "publicClient": false,
    "standardFlowEnabled": true,
    "implicitFlowEnabled": false,
    "directAccessGrantsEnabled": false,
    "redirectUris": [
      "https://portal.example.com/oidc/callback"
    ],
    "attributes": {
      "pkce.code.challenge.method": "S256"
    }
  }
}
```

Đây là schema minh họa của automation, không phải một request gửi nguyên trạng tới Admin REST API. Cách biểu diễn đường field cần được triển khai nhất quán; khóa `pkce.code.challenge.method` trong attributes là một khóa dữ liệu, không phải ba object lồng nhau.

Ví dụ không chứa client secret. Cấp hoặc luân chuyển thông tin xác thực phải có quy trình riêng.

Không đưa vào trạng thái mong muốn những giá trị sinh mới mỗi lần chạy như timestamp ngẫu nhiên, UUID mới hoặc secret mới nếu không có nhu cầu thay đổi thật. Những giá trị đó sẽ khiến mỗi lần chạy đều có diff.

## 6. Omitted, null, rỗng và mặc định không có cùng ý nghĩa

Trong một đặc tả quản trị, cần định nghĩa rõ:

| Dạng dữ liệu | Ý nghĩa có thể có ở tầng automation |
| --- | --- |
| Không khai báo field | Không quản lý field đó |
| `false` | Chủ đích đặt boolean thành false |
| Danh sách rỗng | Chủ đích không có phần tử trong tập do job quản lý |
| `null` | Một ý nghĩa đã quy định, nếu có; không tự mặc định là reset |
| Giá trị cụ thể | Cấu hình cần đạt |

Đó là ý nghĩa của hợp đồng automation. Khi chuyển sang API, phải dùng ngữ nghĩa của endpoint thật. Không suy rằng bỏ field, gửi `null` và gửi danh sách rỗng đều cho cùng kết quả.

Ví dụ, gửi `redirectUris: []` có thể làm client không còn callback được chấp nhận, trong khi việc không quản lý field redirect URI phải giữ nguyên trạng thái hiện có.

Các giá trị mặc định có thể được server điền vào hoặc thay đổi theo phiên bản. Chỉ so sánh những field thuộc hợp đồng và chuẩn hóa chúng theo schema đã kiểm chứng, thay vì so byte toàn bộ JSON.

## 7. Canonical diff: so ý nghĩa thay vì thứ tự JSON

Response GET thường có ID, dữ liệu do server sinh, giá trị mặc định hoặc những field chỉ đọc. Nếu so nguyên response với file mong muốn, job có thể luôn thấy khác biệt và luôn gửi update.

Một quy trình so sánh:

```text
Observed representation
    -> loại field không thuộc phạm vi quản lý
    -> chuẩn hóa kiểu và mặc định theo hợp đồng
    -> chuẩn hóa những collection có ngữ nghĩa tập hợp
    -> so với desired đã chuẩn hóa
```

Cần thận trọng với collection:

- Nếu thứ tự không có ý nghĩa theo hợp đồng, có thể chuẩn hóa để tránh diff giả.
- Nếu thứ tự quyết định hành vi, phải giữ và so thứ tự.

Ví dụ, danh sách URI có thể được xử lý theo ngữ nghĩa tập hợp phù hợp với API, trong khi thứ tự hoặc độ ưu tiên của các bước authentication flow có thể mang ý nghĩa bảo mật. Không sắp xếp mọi mảng JSON một cách máy móc.

Không ép chuỗi `"false"` thành boolean `false` ở mọi nơi. Một số map cấu hình sử dụng giá trị chuỗi theo schema, trong khi field khác là boolean thật.

Secret, giá trị đã che và dữ liệu không đọc lại được không nên tham gia diff như một field thông thường. Không so `"********"` với secret mong muốn rồi kết luận cần tạo secret mới.

## 8. Thuật toán hòa giải tạo hoặc cập nhật

```text
function reconcile(spec):
    validate spec and target environment
    resolve resource using exact namespace and business key

    if resource does not exist:
        require creation is allowed by the ownership contract
        create with a validated writable representation
        resolve and record the actual resource ID
    else:
        require resource ownership is established

    observed = read current resource
    diff = compare owned projection of observed with desired

    if diff is empty:
        report NO_CHANGE
        return

    validate security impact and dependencies
    recheck required preconditions
    write a representation that preserves unmanaged data correctly
    read back resource
    require normalized owned projection matches desired
    report APPLIED
```

Nếu resource vừa được tạo đã có đúng cấu hình, không cần gửi update chỉ để tất cả nhánh đều chạy cùng một đoạn mã.

Một kết quả `NO_CHANGE` nên thực sự không có lời gọi ghi không cần thiết. Điều đó giảm tải, giảm nhiễu audit và giảm tác dụng phụ từ provider hoặc listener.

## 9. Create conflict và timeout không có nghĩa phải làm lại từ đầu

Ví dụ tìm client:

```http
GET /admin/realms/training/clients?clientId=portal-web HTTP/1.1
Host: sso.example.com
Authorization: Bearer <automation-token>
```

Automation phải kiểm tra kết quả chính xác, số lượng và ownership. Nếu không có, nó có thể gửi POST tạo client theo hợp đồng.

Một tình huống cạnh tranh:

```text
Job A đọc: chưa có client
Job B đọc: chưa có client
Job A tạo thành công
Job B tạo và nhận conflict
```

Job B cần đọc lại và xác định đối tượng hiện tại có phải đối tượng trong cùng quy trình quản lý hay không. Conflict không tự cho phép chiếm một đối tượng bất kỳ trùng clientId.

Một tình huống khác:

```text
POST đã được Keycloak xử lý
Phản hồi bị mất trên mạng
Job không biết tài nguyên đã được tạo
```

Trước khi retry, kiểm tra bằng khóa nghiệp vụ và dữ liệu quản lý đáng tin cậy. Không gửi create vô hạn, cũng không xóa đối tượng tìm được để tạo lại cho dễ.

Một số endpoint trả ID qua Location hoặc công cụ CLI có chế độ trả ID. Lưu và xác minh ID theo cách được hỗ trợ; không phân tích một câu thông báo giao diện bằng quy tắc dễ vỡ.

## 10. Update phải giữ field ngoài phạm vi và hiểu request thật

Khi API nhận một representation cập nhật, việc thiếu field có thể có ý nghĩa khác nhau theo endpoint. Automation phải biết liệu cần tạo một representation có merge hay có thể gửi một tập field hẹp.

Một cách tiếp cận khi hợp đồng yêu cầu read-modify-write:

1. Đọc trạng thái hiện tại.
2. Giữ những field ghi được cần bảo toàn theo schema.
3. Thay những field job sở hữu bằng giá trị mong muốn.
4. Loại field chỉ đọc và dữ liệu không được phép gửi lại.
5. Gửi update bằng request đúng endpoint.
6. Đọc lại và so phần được quản lý.

Không gửi toàn bộ JSON GET trở lại server mà chưa xem dữ liệu chỉ đọc, secret, metadata và những field có ngữ nghĩa đặc biệt.

Cũng không giả định thao tác PUT hoặc lệnh CLI update có kiểm tra phiên bản. Nếu API không hỗ trợ điều kiện cập nhật tương ứng, một lần GET rồi PUT không tự là compare-and-swap nguyên tử.

Thay đổi đồng thời từ Admin Console hoặc job khác có thể bị ghi đè. Cần chính sách một nguồn quản lý, điều phối writer hoặc khả năng kiểm tra cạnh tranh thực sự được endpoint hỗ trợ.

Có thể đọc lại và so fingerprint các field quan trọng ngay trước khi ghi để phát hiện một phần thay đổi, nhưng vẫn phải hiểu khoảng đua còn lại. Không mô tả cách này như một giao dịch nguyên tử.

## 11. Bộ field đầy đủ và tập phần tử được quản lý cần cách hòa giải khác nhau

Giả sử role mapping hiện tại có:

```text
reader    -> do job quản lý
auditor   -> do quy trình khác cấp
```

Nếu job chỉ quản lý `reader`, nó không được xóa `auditor` chỉ vì role đó không nằm trong input của job.

Với mô hình quản lý toàn bộ tập, thiếu một phần tử có thể mang nghĩa phải gỡ. Với mô hình quản lý một tập con, cần biết những phần tử nào job đã tạo hoặc được giao quản lý trước đó.

Không thể luôn phân biệt điều đó chỉ từ danh sách hiện tại. Có thể cần một registry quản lý hoặc hợp đồng ownership đủ rõ.

Tương tự, một job quản lý một mapper không được thay toàn bộ danh sách mapper bằng danh sách chỉ có mapper đó. Một job quản lý một client scope không tự có quyền thay mọi default scope của client.

Khi loại bỏ role hoặc scope, xem cả tác động tới quyền hiệu lực, composite và những bên đang tham chiếu. Một diff nhỏ về dữ liệu có thể là thay đổi lớn về quyền.

## 12. Phụ thuộc và trạng thái trung gian phải an toàn

Một cấu hình hoàn chỉnh có thể cần nhiều bước:

```text
Client
  -> role hoặc client scope
  -> mapper
  -> liên kết scope
  -> role mapping
  -> xác minh hành vi token và API
```

Hãy lập đồ thị phụ thuộc để không tham chiếu ID chưa tồn tại. Lưu checkpoint và đọc lại trạng thái khi chạy tiếp sau lỗi.

Một chuỗi Admin REST request không tự là một giao dịch. Nếu bước thứ ba lỗi, những bước trước có thể đã được áp dụng.

Ngoài trạng thái cuối, phải xem trạng thái trung gian. Không mở một redirect URI quá rộng hoặc cấp một role mạnh tạm thời chỉ để các bước tiếp theo chạy được rồi hy vọng sẽ thu hẹp sau.

Khi phù hợp và được cơ chế hỗ trợ, có thể chuẩn bị tài nguyên chưa được kích hoạt rồi chỉ bật sau khi đã kiểm tra cấu hình cần thiết. Tuy nhiên, phải xác định danh tính nào vẫn có thể quản trị tài nguyên trong trạng thái đó và cách xử lý nếu job dừng giữa chừng.

Rollback cũng cần ngữ nghĩa riêng. Xóa một client mới tạo có thể không an toàn nếu hệ thống khác đã sử dụng hoặc liên kết nó. Ưu tiên thiết kế khả năng hòa giải tiếp tục và chỉ bù trừ những bước có thể làm an toàn.

## 13. Xóa và luân chuyển secret cần workflow riêng

### Xóa tài nguyên

Một resource không xuất hiện trong desired state không tự là lệnh xóa. Nếu muốn hỗ trợ pruning, phải định nghĩa rõ:

- Những resource thuộc ownership nào được xét.
- Dữ liệu nguồn đã đầy đủ và đọc thành công chưa.
- Những tài nguyên được bảo vệ hoặc có tham chiếu không được xóa tự động.
- Cách lập kế hoạch và xác minh hậu quả.
- Cách báo cáo thao tác chưa hoàn tất.

Không xóa hàng loạt dựa trên một trang danh sách hoặc một file input bị tải thiếu.

### Luân chuyển secret

Rotation nên có một định danh hành động hoặc trạng thái workflow để biết lần luân chuyển nào đang được thực hiện. Kết quả cần được lưu vào hệ thống quản lý secret và phối hợp với bên sử dụng.

Nếu phản hồi bị mất sau khi server đã sinh secret, không lập tức sinh một secret khác rồi bỏ qua trạng thái của bên sử dụng. Xác minh và khôi phục theo API cùng quy trình được hỗ trợ.

Không đưa secret thật vào plan, diff, audit hoặc source code. Một trạng thái cấu hình có thể chỉ tham chiếu phiên bản hoặc định danh secret, thay vì giá trị bí mật.

## 14. Retry có giới hạn và kiểm tra kết quả sau ghi

Phân biệt các nhóm lỗi:

| Tình huống | Hướng xử lý |
| --- | --- |
| Dữ liệu không hợp lệ | Dừng và sửa input, không retry vô hạn |
| Không đủ quyền | Dừng, xác định đúng phạm vi quyền |
| Conflict hoặc thay đổi đồng thời | Đọc lại và hòa giải theo ownership |
| Timeout hoặc lỗi hạ tầng | Kiểm tra tính bất định rồi retry có giới hạn khi phù hợp |
| Server chuẩn hóa dữ liệu khác desired | Kiểm tra schema và canonicalization, không tạo vòng update liên tục |
| Readback không đạt | Báo trạng thái chưa hội tụ; không ghi nhận thành công |

Backoff, jitter, số lần thử và tổng deadline cần phù hợp với tác vụ. Không để nhiều tầng retry nhân số request ngoài ý muốn.

Sau ghi, so dữ liệu đọc lại theo hợp đồng. Một response thành công chưa chứng minh mapper, scope và token có hành vi bảo mật đúng; với thay đổi liên quan xác thực hoặc quyền, cần thêm kiểm thử chức năng phù hợp trên token và API.

Không cố sửa mọi khác biệt server trả về nếu khác biệt nằm ngoài ownership hoặc là giá trị do server quản lý.

## 15. Kiểm thử tính lặp lại an toàn

| Ca thử | Kết quả mong muốn |
| --- | --- |
| Lần đầu trên trạng thái chưa có resource | Tạo đúng resource và ghi nhận ID |
| Chạy lại cùng desired state | `NO_CHANGE`, không phát sinh ghi không cần thiết |
| Server đổi thứ tự một tập không có ý nghĩa thứ tự | Không tạo diff giả |
| Thứ tự authentication flow thay đổi | Phát hiện khi thứ tự thuộc hợp đồng |
| Field ngoài ownership được thêm | Được giữ nguyên |
| Resource trùng tên ngoài ownership | Dừng với xung đột, không tiếp quản ngầm |
| Hai job cùng create | Hòa giải conflict đúng, không tạo hoặc xóa nhầm |
| Mất phản hồi sau create | Tìm đúng trạng thái đã tồn tại, không làm lại mù quáng |
| Dừng giữa các bước phụ thuộc | Chạy tiếp từ trạng thái quan sát được |
| Admin sửa cấu hình cùng lúc | Phát hiện hoặc xử lý theo chính sách cạnh tranh đã chọn |
| Desired thiếu resource hoặc input không đầy đủ | Không tự xóa ngoài chính sách pruning |
| Response chứa secret bị che | Không tự rotation vì diff không thể so sánh |
| Readback sai hoặc thiếu | Không báo hoàn thành |
| Nâng cấp server làm thay schema hoặc mặc định | Phát hiện và cập nhật hợp đồng có kiểm thử |

Một chỉ số hữu ích là số lời gọi ghi ở lần chạy thứ hai với cùng input: khi hệ thống đã hội tụ, giá trị nên bằng không đối với phần cấu hình không cần hành động lặp lại.

## 16. Báo cáo trạng thái hội tụ

Một báo cáo có thể gồm:

```text
Target server và realm
Khóa nghiệp vụ và ID resource đã xác minh
Ownership áp dụng
Số resource tạo, cập nhật, không đổi và xung đột
Các field thay đổi được phép công bố
Kết quả readback
Các bước phụ thuộc chưa hoàn tất
Trạng thái cuối: converged, partial hoặc failed
```

Giữ mã liên kết để nối với sự kiện quản trị, nhưng không ghi token hoặc secret. Tách lỗi kỹ thuật với khác biệt cần quyết định ownership hoặc phạm vi quản lý.

Tính lặp lại an toàn hình thành từ một hợp đồng trạng thái rõ ràng, quyền quản lý chính xác và khả năng đọc lại để hòa giải. Một automation đáng tin cậy biết khi nào cần thay đổi, khi nào phải giữ nguyên và khi nào cần dừng vì không đủ cơ sở để tiếp tục.