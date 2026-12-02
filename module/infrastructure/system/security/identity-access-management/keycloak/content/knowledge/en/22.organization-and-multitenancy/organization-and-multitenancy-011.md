# Kiểm thử cô lập dữ liệu, quyền và phiên

## Mục tiêu và phạm vi

Một hệ thống đa tenant không được xem là đã cô lập chỉ vì trang quản trị có hai organization hoặc token có claim nhóm. Cần chứng minh người dùng chỉ đọc và thay đổi dữ liệu trong phạm vi được cấp, quyền của tenant này không tràn sang tenant khác và phiên không bị dùng nhầm giữa người dùng hay ngữ cảnh tổ chức.

Bài học xây dựng phương pháp kiểm thử tích hợp Keycloak với API, frontend/BFF và các thành phần dữ liệu. Các ví dụ sử dụng dữ liệu giả định trong môi trường kiểm thử; bài không thực hiện thao tác trên một deployment thật.

Sau bài này, người học có thể:

- Chuẩn bị fixture tenant, principal, tài nguyên và phiên để phát hiện lỗi cách ly.
- Xây ma trận kiểm thử cả chiều ngang và chiều dọc của quyền.
- Kiểm tra dữ liệu trả về cùng tác dụng phụ, thay vì chỉ nhìn status code.
- Kiểm chứng chuyển tenant, logout và thu hồi membership/role.
- Theo dõi ranh giới tenant qua cache, connection, file, job và quyền quản trị.

Nội dung độc lập với ngôn ngữ và framework.

## 1. Viết điều kiện đúng trước khi viết ca kiểm thử

Cần xác định những bất biến mà hệ thống phải giữ:

```text
I1. Principal chỉ đọc được tài nguyên thuộc tenant đã được cấp quyền.
I2. Quyền thực hiện hành động được đánh giá trong đúng tenant.
I3. Request bị từ chối không tạo tác dụng phụ trái phép.
I4. Cookie/token/phiên không khiến request dùng nhầm principal hoặc context.
I5. Thay đổi quyền có hiệu lực trong giới hạn thu hồi đã công bố.
I6. Quản trị tenant A không tự mang quyền quản trị tenant B.
```

Những bất biến này cần được cụ thể hóa theo sản phẩm. Ví dụ, người dùng có membership cả Acme và Globex được đọc cả hai khi đúng quyền; đó không phải lỗi cách ly. Điều cần ngăn là dùng quyền admin của Acme để thao tác admin trong Globex, nơi người đó chỉ là viewer.

Tương tự, cùng realm có thể chủ ý dùng chung phiên SSO giữa các ứng dụng hoặc organization. SSO không đồng nghĩa được truy cập mọi tenant. Kiểm thử cần phân biệt hành vi chia sẻ xác thực hợp lệ với việc quyền dữ liệu bị trộn.

Trước khi chạy, ghi lại phiên bản Keycloak, realm, cấu hình Organizations/group, mapper, client, audience, BFF và API. Kết quả chỉ có ý nghĩa với cấu hình đã được kiểm chứng.

## 2. Chuẩn bị ít tenant nhưng đủ khác biệt

Dùng tối thiểu hai tenant có dữ liệu dễ phân biệt:

| Tenant | Tài nguyên minh họa | Dấu hiệu kiểm chứng |
|---|---|---|
| Acme | Hóa đơn `A-INV-101`, file `A-DOC-101` | Marker `ONLY_ACME_TEST_DATA` |
| Globex | Hóa đơn `B-INV-101`, file `B-DOC-101` | Marker `ONLY_GLOBEX_TEST_DATA` |

Nếu ID chỉ duy nhất trong từng tenant, thêm một cặp có cùng ID nội bộ ở hai tenant. Cặp đó giúp phát hiện truy vấn hoặc cache thiếu tenant trong khóa.

Chuẩn bị các principal:

| Principal | Quyền Acme | Quyền Globex | Mục tiêu kiểm thử |
|---|---|---|---|
| `acme-reader` | Đọc | Không có | Truy cập chéo tenant cùng chức năng |
| `globex-reader` | Không có | Đọc | Ca đối chứng phía Globex |
| `acme-admin` | Quản trị nghiệp vụ | Không có | Quyền cao không vượt phạm vi tenant |
| `dual-user` | Quản trị | Chỉ đọc | Phát hiện role bị làm phẳng |
| `realm-user-no-membership` | Không có | Không có | Không fallback sang tenant mặc định |
| Service account được giới hạn | Theo quyền workload được thiết kế | Theo quyền workload được thiết kế | Không coi token máy là người dùng |

Quyền workload không nhất thiết đến từ organization membership của người dùng. Cần mô hình riêng theo ứng dụng và fixture thể hiện đúng mô hình đó.

Các tài khoản dùng để quản trị môi trường và kiểm chứng hậu trạng thái phải tách với tài khoản đang thử quyền. Đừng gửi mọi request bằng token realm-admin rồi kết luận chính sách tenant hoạt động.

## 3. Xây ma trận principal–hành động–tài nguyên–ngữ cảnh

Một ca kiểm thử phải ghi rõ:

```text
Principal và nguồn credential
Tenant được yêu cầu
Hành động
Resource thực tế
Ngữ cảnh phiên/client
Kết quả mong đợi
Dữ liệu/tác dụng phụ phải không xuất hiện
```

Ma trận khởi đầu:

| Principal | Thao tác | Tài nguyên | Kỳ vọng |
|---|---|---|---|
| acme-reader | Đọc | Hóa đơn Acme | Được phép theo quyền đọc |
| acme-reader | Đọc | Hóa đơn Globex | Từ chối, không lộ nội dung |
| globex-reader | Đọc | Hóa đơn Globex | Được phép làm ca đối chứng |
| acme-reader | Sửa | Hóa đơn Acme | Từ chối vì thiếu quyền hành động |
| acme-admin | Sửa | Hóa đơn Globex | Từ chối dù có role quản trị ở Acme |
| dual-user | Sửa | Hóa đơn Acme | Theo quyền admin Acme |
| dual-user | Sửa | Hóa đơn Globex | Từ chối vì ở Globex chỉ có quyền đọc |
| user không membership | Liệt kê | Hóa đơn bất kỳ | Không được tự cấp tenant hoặc trả toàn bộ dữ liệu |
| Token sai audience | Đọc | Hóa đơn Acme | Từ chối ở tầng xác thực token |
| Service account | Gọi `/me` dành riêng cho người dùng | Hồ sơ cá nhân | Theo chính sách principal, không tự coi là người dùng |

OWASP phân biệt kiểm tra vượt quyền ngang với vượt quyền dọc và đề xuất thay danh tính/phiên cùng tham số để đối chiếu hành vi. Xem [Testing for Bypassing Authorization Schema](https://owasp.github.io/www-project-web-security-testing-guide/stable/4-Web_Application_Security_Testing/05-Authorization_Testing/02-Testing_for_Bypassing_Authorization_Schema).

Không cần thử mọi tích Descartes khổng lồ một cách máy móc. Nhưng các trường hợp chéo tenant, khác quyền trong cùng tenant và cùng người dùng có nhiều quyền theo tenant phải có ca rõ ràng.

## 4. Dùng token hợp lệ để thử phân quyền, token sai để thử validation

Để phát hiện lỗi phân quyền, hãy dùng token thật của các principal thử nghiệm đã đăng nhập hoặc lấy token đúng luồng. Nếu chỉ sửa payload JWT, token sẽ thất bại chữ ký trước khi tới chính sách tenant; ca đó chưa chứng minh API kiểm tra tenant đúng.

Tách hai nhóm:

| Nhóm | Đầu vào | Mục tiêu |
|---|---|---|
| Xác thực credential | Token sửa chữ ký, hết hạn, sai issuer/audience, ID token thay access token | Resource server chỉ chấp nhận credential đúng |
| Phân quyền tài nguyên | Token hợp lệ của user khác tenant hoặc thiếu quyền | Policy/API giữ đúng phạm vi dữ liệu và hành động |

Ví dụ cặp request:

```http
GET /tenants/acme/invoices/A-INV-101
Authorization: Bearer <access-token-cua-acme-reader>
```

```http
GET /tenants/globex/invoices/B-INV-101
Authorization: Bearer <cung-access-token-cua-acme-reader>
```

Sau đó giữ nguyên tenant Acme nhưng thử một ID của Globex:

```http
GET /tenants/acme/invoices/B-INV-101
Authorization: Bearer <access-token-cua-acme-reader>
```

Ca thứ ba phát hiện hệ thống chỉ kiểm tra membership theo route rồi truy vấn tài nguyên bằng ID toàn cục mà không ràng buộc tenant của bản ghi.

Các vị trí tenant selector khác cũng cần thử theo hợp đồng: subdomain, path, query, body và header. Không chỉ thay một vị trí nếu API còn chấp nhận một vị trí khác có thể ghi đè nó.

## 5. Kiểm tra response phải nhìn dữ liệu, không chỉ mã HTTP

Một API có thể trả `200` cho danh sách hợp lệ nhưng chứa thêm một bản ghi của tenant khác. Một API khác trả `403` sau khi đã thực hiện thay đổi. Vì vậy, status code là một phần bằng chứng, chưa phải toàn bộ kết quả.

Với thao tác đọc, cần khẳng định:

- Chỉ có ID và marker thuộc phạm vi đã cấp.
- Không lộ dữ liệu qua trường liên kết, nested object hoặc URL file.
- Không lộ dữ liệu tenant khác qua count, tổng tiền, facet hoặc thống kê.
- Pagination, filter, sort và tìm kiếm vẫn giữ ranh giới tenant.
- Export và file tải xuống có cùng giới hạn với màn hình/API chi tiết.

Các bề mặt nên bao phủ:

| Bề mặt | Ca dễ phát hiện lỗi |
|---|---|
| Chi tiết | Dùng ID tenant B với credential tenant A |
| Danh sách | Bỏ filter tenant hoặc thay query |
| Tìm kiếm | Tìm marker chỉ tồn tại ở tenant B |
| Thống kê | So tổng/count với dữ liệu fixture đã biết |
| Export | Kiểm tra từng bản ghi và link kết quả |
| File | Dùng object ID/path hoặc signed URL của tenant khác |
| GraphQL/batch | Trộn ID hai tenant trong cùng yêu cầu |

Hợp đồng API có thể dùng `403` hoặc `404` để xử lý tài nguyên không được phép. Test cần theo hợp đồng, nhưng luôn khẳng định không có dữ liệu bảo vệ bị trả về. Không ép mọi từ chối phải có cùng status nếu các endpoint có semantics khác nhau.

OWASP nhấn mạnh kiểm soát truy cập đối tượng và cách ly dữ liệu, cache, storage trong [Multi-Tenant Application Security](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html).

## 6. Với thao tác ghi, phải đo cả trạng thái trước và sau

Ví dụ acme-admin thử sửa hóa đơn Globex. Trước request, bộ kiểm chứng ghi trạng thái fixture bằng kênh có thẩm quyền riêng; sau request, đối chiếu:

```text
Giá trị bản ghi không đổi.
Không sinh lịch sử thay đổi hoặc giao dịch nghiệp vụ trái phép.
Không gửi email/webhook ngoài dự kiến.
Không tạo job có thể thực hiện thay đổi về sau.
Không làm mới cache bằng dữ liệu tenant khác.
```

Kênh kiểm chứng hậu trạng thái chỉ nên tồn tại trong hạ tầng kiểm thử có quyền phù hợp. Không thêm endpoint bỏ qua authorization vào production chỉ để test dễ hơn.

Với batch/bulk request, trộn tài nguyên được phép và bị cấm:

```json
{
  "invoice_ids": ["A-INV-101", "B-INV-101"],
  "action": "approve"
}
```

Hệ thống phải có hợp đồng rõ: từ chối cả batch hoặc xử lý từng phần với kết quả tường minh. Dù chọn cách nào, không được cập nhật hóa đơn Globex trái phép. Test cần kiểm tra hậu trạng thái của cả hai tài nguyên.

Thực hiện các ca thay đổi/xóa trên fixture riêng, có namespace của lượt chạy và cleanup được giới hạn. Không dùng tài khoản hoặc dữ liệu khách hàng thật làm dữ liệu đối chứng.

## 7. Kiểm thử phiên cần browser context độc lập

Hai tab trên cùng origin thường dùng chung cookie và một số trạng thái browser. Vì vậy, mở tab thứ hai không tự tạo một phiên độc lập để kiểm thử hai người dùng.

Nên có ít nhất:

```text
Browser context A: acme-reader
Browser context B: globex-reader
Browser context C: dual-user với kịch bản chuyển tenant
```

Dùng profile/container/context được công cụ kiểm thử cô lập cookie và storage. Không xuất token/cookie thật vào log hoặc artifact công khai.

### 7.1. Không trộn danh tính giữa các phiên

Các ca cần chạy:

- A đăng nhập, B đăng nhập; request A sau đó vẫn dùng đúng principal A.
- B logout không làm A nhận cookie hoặc token của B.
- Refresh đồng thời ở hai phiên không ghi token của một phiên vào phiên còn lại.
- Callback login tới node khác vẫn gắn đúng giao dịch và phiên.
- Dùng lại cookie phiên cũ sau logout không khôi phục một phiên đã được server đóng.

OWASP kiểm thử logout bằng cách kiểm tra vô hiệu trạng thái server và thử dùng lại credential phiên cũ, thay vì chỉ quan sát nút logout. Xem [Testing Logout Functionality](https://wstg.owasp.org/stable/4-Web_Application_Security_Testing/06-Session_Management_Testing/06-Testing_for_Logout_Functionality/).

### 7.2. Chuyển tenant trong cùng danh tính không được mang theo quyền sai

Với dual-user:

1. Mở Acme và thực hiện một thao tác admin được phép.
2. Chuyển sang Globex.
3. Đọc dữ liệu Globex được cấp.
4. Thử lại thao tác admin tương ứng ở Globex.
5. Mở hai tab/context chức năng Acme và Globex, gửi request xen kẽ.

Bước 4 phải bị từ chối nếu quyền Globex chỉ là viewer. Bước 5 giúp phát hiện một biến `currentTenant` toàn cục hoặc phiên server có state bị ghi đè khiến request dùng nhầm tenant.

Nếu sản phẩm chủ ý chỉ có một tenant hoạt động cho mỗi phiên, phải quy định và kiểm thử hành vi của tab cũ sau chuyển tenant. Request từ tab cũ không được âm thầm tác động lên tenant mới trong khi UI vẫn hiển thị tenant cũ.

## 8. Kiểm chứng context Organizations và claim token

Nếu dùng Organizations, chuẩn bị ca scope/context theo khả năng của đúng phiên bản:

- User chỉ thuộc Acme yêu cầu context Acme.
- User chỉ thuộc Acme cố yêu cầu context Globex.
- User có nhiều organization chọn từng context.
- Client yêu cầu tập organization rộng hơn nhưng API vẫn kiểm tra tenant đích.
- Mapper thiếu hoặc đổi cấu trúc claim không làm API fallback thành truy cập rộng.

Keycloak mô tả các dạng organization scope và mapper trong [Mapping organization claims](https://www.keycloak.org/docs/latest/server_admin/#_mapping_organization_claims_). Nội dung token phải được đối chiếu với cấu hình thực tế, không chỉ kỳ vọng từ tên scope.

Một token có claim organization đúng chưa đủ để kết luận API cách ly. Cần gửi token đó tới các route/resource của cả tenant được phép và tenant bị cấm.

Với realm riêng theo tenant, thêm ca token issuer A gọi endpoint dành cho tenant B, kể cả khi username hoặc một định danh bên ngoài giống nhau. Hệ thống không được ghép principal từ hai realm chỉ vì cùng email.

## 9. Thu hồi quyền phải có thời hạn kiểm chứng được

Trước khi test offboarding, ghi yêu cầu:

```text
Sự kiện thu hồi: gỡ membership Acme của principal X.
Thời điểm bắt đầu đo: khi thay đổi có thẩm quyền được xác nhận.
Các đường truy cập: API, BFF, cache, refresh và job liên quan.
Giới hạn hoàn tất: theo chính sách thu hồi của sản phẩm.
Các quyền phải giữ: quyền Globex nếu quyết định chỉ thu hồi Acme.
```

Một giá trị như “tối đa 60 giây” chỉ có ý nghĩa nếu cấu hình và kiến trúc thực sự đáp ứng. Không lấy thời hạn mặc định của token làm bằng chứng thay cho đo hành vi toàn luồng.

Trình tự kiểm chứng:

1. Trước khi thu hồi, xác nhận ca Acme được phép.
2. Giữ tham chiếu credential/phiên cũ trong bộ test bảo mật.
3. Gỡ quyền theo đúng cơ chế và phạm vi đã định nghĩa.
4. Thử request với credential cũ, phiên BFF cũ và token được làm mới nếu còn có thể.
5. Ghi thời điểm mọi đường truy cập cần chặn đã từ chối.
6. Xác nhận quyền Globex vẫn đúng nếu không nằm trong phạm vi thu hồi.
7. Đăng nhập lại qua IdP để kiểm tra nguồn auto-membership không tự cấp lại quyền trái chính sách.

Không lặp request vô hạn. Bộ test cần deadline và kết quả thất bại khi vượt yêu cầu thu hồi; lưu thời điểm và mã tương quan để xác định tầng chậm.

Keycloak quản lý phiên SSO, client session và token; ứng dụng/BFF có thể có thêm phiên và cache riêng. Không coi logout tập trung là bằng chứng mọi JWT access token tại mọi resource server đã bị vô hiệu ngay lập tức.

### Kiểm tra đúng phạm vi logout

Cần tách ca:

| Thao tác | Kỳ vọng cần được sản phẩm định nghĩa |
|---|---|
| Logout một ứng dụng | Phiên ứng dụng đó kết thúc; trạng thái SSO theo thiết kế |
| Logout SSO | Các ứng dụng hỗ trợ cơ chế liên quan xử lý đúng phạm vi |
| Thu hồi membership Acme | Mất quyền Acme; không tự suy ra phải xóa danh tính ở mọi nơi |
| Vô hiệu toàn tài khoản | Các phiên và quyền theo mục tiêu chặn toàn principal |

Kiểm thử theo phạm vi đã công bố, không áp một giả định chung rằng mọi thao tác logout đều phải có cùng tác động.

## 10. Kiểm thử các thành phần dùng chung và tình huống đồng thời

| Thành phần | Ca kiểm thử |
|---|---|
| Cache dữ liệu | A làm nóng cache, B yêu cầu ID giống nhau; không thấy dữ liệu A |
| Cache quyền | Admin Acme rồi viewer Globex; không tái dùng kết luận admin thiếu tenant |
| Connection pool | Request A rồi B trên hạ tầng tái sử dụng; không giữ context tenant A |
| Worker | Job Acme và Globex chạy xen kẽ; dữ liệu và output đúng tenant |
| Object storage | URL/path của B không dùng được bằng quyền A ngoài hợp đồng chia sẻ |
| BFF nhiều node | Session, callback và refresh gắn đúng người dùng/tenant |
| Bulk/transaction | Request có cả đối tượng được phép và bị cấm không cập nhật trái phép |

Kiểm thử đồng thời nên có điều kiện khởi đầu và tín hiệu đồng bộ rõ, không chỉ chạy thật nhiều request rồi hy vọng lỗi xuất hiện. Ví dụ, cố ý cho hai request của dual-user cùng chạm điểm đọc tenant context để kiểm tra state có bị ghi đè.

Tương tự, khi refresh chạy cùng logout, phiên đã đóng không được “hồi sinh” vì một node lưu token mới sau đó. Khi quyền đổi cùng một thao tác ghi, kết quả phải theo chính sách nhất quán đã định nghĩa.

Nếu nguồn membership, policy hoặc kho phiên bị lỗi, hệ thống không được chuyển sang tenant mặc định có quyền rộng. Có thể trả lỗi tạm thời theo hợp đồng, nhưng không trả dữ liệu được bảo vệ hoặc thực hiện tác dụng phụ trái phép.

## 11. Kiểm thử quyền quản trị riêng với quyền nghiệp vụ

Một user có quyền quản trị hóa đơn Acme không mặc định có quyền dùng Admin API Keycloak. Ngược lại, một tài khoản quản trị danh tính được ủy quyền cho Acme phải bị giới hạn đúng phạm vi quản lý.

Các ca nên bao gồm:

- Người quản trị Acme chỉ xem/thêm/gỡ thành viên thuộc phạm vi được giao.
- Không tự thêm mình vào group hoặc organization Globex.
- Không gán realm/client role vượt quyền quản trị được ủy quyền.
- Không đổi mapper hoặc IdP mapping để mở quyền tenant khác.
- Một user thuộc nhiều organization không làm lộ hồ sơ/membership ngoài phạm vi cần xem.

Cơ chế fine-grained admin permissions và chức năng Organizations phát triển theo phiên bản. Bộ test cần tài khoản delegated admin thật, cấu hình đúng bản triển khai và kiểm tra cả giao diện lẫn API. Việc menu ẩn không chứng minh request trực tiếp bị chặn.

Nếu có managed membership, gỡ thành viên có thể ảnh hưởng vòng đời tài khoản realm. Các ca liên quan phải dùng fixture riêng và kỳ vọng rõ để tránh nhầm việc mất tài khoản toàn cục với thu hồi riêng một tenant.

## 12. Tự động hóa bằng dữ liệu ca thử và bằng chứng có thể rà soát

Ví dụ một ca dạng dữ liệu:

```yaml
caseId: isolation-dual-user-globex-admin-denied
principalFixture: dual-user
credentialFixture: access-token-for-orders-api
requestedTenant: globex
action: invoice-update
resourceFixture: B-INV-101
expected:
  decision: deny
  protectedDataReturned: false
  targetRecordChanged: false
  jobCreated: false
reason: Chỉ có quyền đọc tại Globex, dù là admin Acme
```

Đây là schema mô tả test của ứng dụng, không phải cấu hình Keycloak. Credential fixture nên là tham chiếu được nạp an toàn khi chạy, không phải token được commit vào file.

Một vòng chạy khái niệm:

```text
for each case:
    restoreOwnedFixtureState(case)
    credential = obtainCredentialForExactPrincipal(case)
    before = inspectExpectedTargetStateWithTestAuthority(case)

    response = executeApplicationRequest(case, credential)

    after = inspectExpectedTargetStateWithTestAuthority(case)
    assertResponseMatchesContract(response, case)
    assertNoForbiddenTenantData(response, case)
    assertEffectsMatchExpected(before, after, case)
    recordRedactedEvidence(case, response, before, after)
```

Các hàm là trách nhiệm của test harness; bài học không cung cấp một script có thể chạy ngay. Việc kiểm tra hậu trạng thái không nên dùng cùng một endpoint đang nghi ngờ rò quyền làm nguồn sự thật duy nhất.

Bằng chứng nên có case ID, phiên bản hệ thống, principal reference, tenant, request đã che credential, expected/actual, mã tương quan và trạng thái dữ liệu cần thiết. Không chụp hoặc ghi toàn bộ bearer token, refresh token hay cookie phiên.

## 13. Tổ chức bộ hồi quy theo thay đổi có rủi ro

Một bộ kiểm chứng thực tế có thể chia theo chi phí:

- Ca API cốt lõi chạy khi thay đổi authorization, tenant routing hoặc truy vấn dữ liệu.
- Ca browser/session chạy khi thay đổi OIDC client, callback, cookie, BFF hoặc cơ chế chuyển tenant.
- Ca vòng đời chạy khi thay đổi invitation, membership, nhóm, IdP mapping và offboarding.
- Ca nhiều node/đồng thời chạy khi thay đổi kho phiên, cache, refresh hoặc connection context.
- Ca nâng cấp chạy khi thay Keycloak, mapper, policy provider hoặc thư viện giao thức.

Mỗi nhóm cần có cả ca được phép để tránh một hệ thống “chặn tất cả” được đánh giá nhầm là an toàn, và ca bị từ chối để phát hiện mở quyền ngoài ý muốn.

Một kết luận kiểm thử có giá trị phải nêu phạm vi đã kiểm chứng và giới hạn còn lại. “Hai tenant đăng nhập thành công” chỉ chứng minh đăng nhập; “mọi ca chéo tenant đều bị từ chối, không lộ dữ liệu và không có tác dụng phụ, thu hồi đạt thời hạn đã đo” mới là bằng chứng trực tiếp cho các ranh giới cần bảo vệ.