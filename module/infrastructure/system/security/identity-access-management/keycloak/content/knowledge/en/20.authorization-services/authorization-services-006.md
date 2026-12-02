# Resource-based permission và scope-based permission

Trong Keycloak Authorization Services, policy mô tả điều kiện để cấp hoặc từ chối quyền, còn permission gắn các điều kiện đó với đối tượng cần bảo vệ. Hai loại permission quan trọng là **resource-based permission**, lấy tài nguyên làm phạm vi chính, và **scope-based permission**, cho phép phân biệt các scope như xem, sửa hoặc duyệt trên tài nguyên.

Chọn đúng loại permission giúp mô hình phân quyền phản ánh yêu cầu nghiệp vụ. Một người được xem hợp đồng không nhất thiết được sửa hợp đồng; được sửa cũng không nhất thiết được duyệt. Nếu các hành động có điều kiện khác nhau, chỉ một quyết định chung cho tài nguyên thường chưa đủ thể hiện yêu cầu.

Bài học sử dụng một dịch vụ quản lý hợp đồng `contract-api`. Các ví dụ tập trung vào mô hình bảo mật và giao thức, áp dụng cho ứng dụng thuộc nhiều nền tảng, không phụ thuộc Java hoặc Spring.

## 1. Phân biệt resource, scope, policy và permission

Trước khi so sánh hai loại permission, cần giữ rõ bốn khái niệm:

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| Resource | Đang bảo vệ đối tượng nào? | Hợp đồng `271`, tài liệu hướng dẫn nội bộ |
| Authorization scope | Quyền hoặc hành động nào trên đối tượng? | `view`, `update`, `approve` |
| Policy | Điều kiện nào cần được đánh giá? | Chủ thể có role `contract-reader` |
| Permission | Policy nào áp dụng cho resource hoặc scope nào? | Quyền `view` hợp đồng `271` gắn với policy dành cho người đọc |

Một role không tự gắn với mọi scope có tên tương tự. Đặt role là `contract-reader` và scope là `view` chưa tạo ra mối liên hệ phân quyền. Cần permission nối policy kiểm tra role với resource hoặc scope được bảo vệ.

Tương tự, khai báo scope `approve` trên resource mới chỉ mô tả một khả năng cần bảo vệ. Nó chưa đồng nghĩa bất kỳ ai được truy cập resource đều có quyền duyệt theo ý định nghiệp vụ.

```mermaid
flowchart LR
    R[Resource: hợp đồng 271] --> P[Permission]
    S[Scope: view hoặc approve] --> P
    P --> C[Policy và chiến lược kết hợp]
    C --> D[Quyết định cho yêu cầu quyền]
    D --> E[API thực thi trên đúng hợp đồng và hành động]
```

Tên resource, ID resource và URL nghiệp vụ là các giá trị khác nhau. Trong ví dụ, hợp đồng nghiệp vụ có ID `271`; resource tương ứng trong Keycloak có thể có một ID nội bộ khác. API cần quản lý việc ánh xạ giữa chúng.

## 2. Resource-based permission: gắn điều kiện với tài nguyên

Resource-based permission xác định một hoặc nhiều resource được bảo vệ bằng các policy liên quan. Nó phù hợp khi cần một điều kiện chung ở mức tài nguyên, hoặc muốn áp dụng cùng tập quy tắc cho các resource thuộc một loại. Keycloak cho phép chọn resource cụ thể hoặc dùng **Apply To Resource Type** để áp dụng cho các resource có type tương ứng. [Tài liệu resource-based permission](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/permission-create-resource.adoc) mô tả các trường cấu hình này.

### 2.1. Ví dụ một quyền chung cho tài liệu nội bộ

Giả sử một resource `employee-handbook` đại diện cho tài liệu hướng dẫn nội bộ, với yêu cầu đơn giản: nhân viên đang có quyền truy cập nội bộ được truy cập tài liệu này.

Mô hình khái niệm:

```text
Resource: employee-handbook
Policy: is-employee
Permission: employee-handbook-access
    Loại: resource-based
    Resource: employee-handbook
    Policy: is-employee
```

Nếu tài liệu này chỉ có một mức truy cập cần kiểm soát, resource-based permission có thể biểu diễn yêu cầu rõ ràng. Không cần tạo hàng loạt scope nghiệp vụ nếu chúng không tạo ra khác biệt thực sự trong chính sách.

Tuy nhiên, nếu sau này tài liệu có chức năng chỉnh sửa và xuất bản, quy tắc “nhân viên được truy cập tài liệu” không thể tự biểu diễn đầy đủ sự khác biệt giữa đọc, sửa và xuất bản. Khi đó cần thiết kế scope và permission phù hợp với các hành động mới.

### 2.2. Áp dụng theo resource type

Giả sử nhiều resource có type `urn:contract-api:resource:contract`. Một typed resource permission có thể dùng type này làm phạm vi áp dụng, thay vì liệt kê từng resource.

Type là nhãn phân loại của resource trong mô hình Authorization Services. Nó không tự là tenant, chủ sở hữu hoặc điều kiện cô lập dữ liệu. Hai hợp đồng thuộc hai khách hàng khác nhau có thể cùng type; policy vẫn cần những điều kiện phù hợp nếu quyền phải khác nhau giữa khách hàng.

Quyền theo type còn ảnh hưởng đến resource mới mang cùng type. Khi tạo thêm hợp đồng và đăng ký resource tương ứng, cần biết các permission theo type nào sẽ tham gia đánh giá. Sự kế thừa phạm vi này giúp giảm thao tác quản trị, nhưng cũng có thể mở rộng tác động của một policy quá rộng.

### 2.3. Giới hạn cần hiểu

Resource-based permission không cung cấp một danh sách scope để thiết kế riêng điều kiện `view`, `update` và `approve` ngay trong permission đó. Nếu các hành động có yêu cầu khác nhau, hãy mô hình hóa sự khác nhau bằng scope-based permissions thay vì kỳ vọng tên của resource permission tạo ra phân quyền theo hành động.

Không coi một grant ở mức tài nguyên như điều kiện nền luôn được AND với mọi quyền chi tiết khác. Khi có nhiều permission cùng tác động đến một yêu cầu, kết quả còn phụ thuộc cách kết hợp. Một quyền rộng và một quyền chi tiết không tự tạo thành cấu trúc cha-con có thứ tự ưu tiên.

## 3. Scope-based permission: phân biệt quyền trên cùng tài nguyên

Scope-based permission gắn policy với một hoặc nhiều authorization scope. Có thể chọn resource để giới hạn phạm vi vào các scope của resource đó. Nếu không chọn resource, phạm vi chọn scope không bị giới hạn vào một resource cụ thể; cần xem rõ các resource có thể bị tác động trong cùng resource server. [Tài liệu scope-based permission](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/permission-create-scope.adoc) mô tả sự khác biệt này.

### 3.1. Ví dụ hợp đồng có ba hành động

Resource của hợp đồng `271` được gắn các scope:

- `view`: xem nội dung.
- `update`: sửa nội dung theo giới hạn nghiệp vụ.
- `approve`: duyệt hợp đồng.

Tạo các policy độc lập cho từng nhóm được phép, rồi nối bằng permission:

| Permission | Resource | Scope | Policy minh họa |
|---|---|---|---|
| `contract-271-view` | Hợp đồng `271` | `view` | Có role `contract-reader` |
| `contract-271-update` | Hợp đồng `271` | `update` | Có role `contract-editor` |
| `contract-271-approve` | Hợp đồng `271` | `approve` | Có role `contract-approver` |

Đây là ví dụ tập trung vào sự khác nhau giữa các hành động, giả sử phạm vi truy cập đối tượng đã được xác định cho môi trường minh họa. Trong hệ thống nhiều tenant hoặc có điều kiện theo chủ sở hữu, kiểm tra role đơn lẻ thường chưa đủ; cần bổ sung điều kiện cấp đối tượng từ dữ liệu đáng tin.

Với mô hình trên, chủ thể chỉ có `contract-reader` không được tự động có quyền sửa hoặc duyệt. Nếu muốn một nhóm được hưởng nhiều quyền, phải biểu diễn điều đó bằng policy, role mapping hoặc các permission tương ứng; tên nhóm không tự tạo quan hệ bao hàm giữa các scope.

### 3.2. Một permission chứa nhiều scope

Có thể chọn nhiều scope cho cùng một scope-based permission khi chúng dùng chung điều kiện. Ví dụ `view` và `download` đều chỉ cần cùng một tập policy dành cho người đọc.

Điều đó không có nghĩa caller phải yêu cầu cả hai scope trong mọi lần gọi. Nó có nghĩa permission được thiết kế để quản lý các scope đã chọn theo cùng tập điều kiện. Nếu `download` sau này yêu cầu mức bảo vệ cao hơn, nên tách permission hoặc cấu trúc lại policy để mô hình phản ánh khác biệt đó.

Tránh gom `view`, `update`, `approve` vào một permission chỉ để giảm số dòng cấu hình nếu các hành động thực tế cần điều kiện khác nhau. Độ gọn của giao diện quản trị không nên làm mất ranh giới quyền.

### 3.3. Không chọn resource không có nghĩa tự động cấp mọi scope

Trong scope-based permission, bỏ trống Resource làm mất sự giới hạn vào một resource cụ thể. Vẫn phải chọn những scope mà permission quản lý; thao tác này không có nghĩa mọi scope được cấp vô điều kiện.

Điểm cần thận trọng là một scope như `view` có thể được dùng bởi nhiều resource trong cùng resource server. Permission chỉ giới hạn theo scope có thể tham gia đánh giá rộng hơn điều người cấu hình tưởng. Nếu yêu cầu là “được xem riêng hợp đồng 271”, cần giữ ràng buộc resource hoặc một thiết kế tương đương thể hiện đúng phạm vi.

## 4. So sánh để chọn đúng loại permission

| Tiêu chí | Resource-based | Scope-based |
|---|---|---|
| Phạm vi chính | Resource cụ thể hoặc resource type | Một hay nhiều scope, có thể gắn resource cụ thể |
| Mức chi tiết thể hiện trực tiếp | Quy tắc chung cho tài nguyên | Quy tắc riêng theo hành động hoặc phạm vi quyền |
| Tình huống phù hợp | Một mức truy cập chung; quy tắc dùng chung cho loại tài nguyên | Xem, sửa, duyệt có điều kiện khác nhau |
| Điều dễ bỏ sót | Quyền chung có thể quá rộng cho hành động nhạy cảm | Scope dùng chung có thể tác động đến nhiều resource |
| Điều vẫn phải có | Policy đúng, phạm vi đúng, điểm thực thi tại ứng dụng | Policy đúng, resource/scope đúng, điểm thực thi tại ứng dụng |

Hai loại permission cùng sử dụng policy để đánh giá điều kiện. Resource-based không đồng nghĩa chỉ dùng RBAC; scope-based cũng không mặc nhiên là ABAC. Có thể sử dụng những loại policy phù hợp cho cả hai, tùy khả năng của cấu hình và dữ liệu đánh giá.

Một cách lựa chọn thực tế:

1. Liệt kê đối tượng cần bảo vệ.
2. Liệt kê các hành động có ý nghĩa bảo mật khác nhau.
3. Viết điều kiện cho từng đối tượng và hành động.
4. Nếu chỉ cần một mức truy cập chung cho đối tượng, cân nhắc resource-based permission.
5. Nếu hành động cần điều kiện riêng, ưu tiên mô hình scope-based rõ ràng.
6. Nếu kết hợp cả hai, phải mô tả được phần giao nhau và cách tính kết quả.

## 5. Hai lớp decision strategy cần phân biệt

Một permission có thể gắn nhiều policy. Đồng thời, một yêu cầu quyền có thể chịu tác động của nhiều permission. Vì vậy có ít nhất hai lớp kết hợp cần xem xét.

### 5.1. Kết hợp policy trong một permission

Ví dụ quyền duyệt hợp đồng cần đồng thời:

- Có role `contract-approver`.
- Thỏa điều kiện nghiệp vụ hoặc ngữ cảnh đã được cung cấp đáng tin.

Nếu yêu cầu là cả hai điều kiện đều bắt buộc, chiến lược phải phản ánh AND này. Theo tài liệu Keycloak 26.2.5, các chiến lược ở permission gồm:

| Chiến lược | Cách kết hợp kết quả policy |
|---|---|
| `Unanimous` | Tất cả policy phải cho kết quả dương tính |
| `Affirmative` | Chỉ cần ít nhất một policy cho kết quả dương tính |
| `Consensus` | Số kết quả dương tính phải lớn hơn số kết quả âm tính; hòa thì không cấp |

Cách kết hợp được mô tả trong [Policy decision strategies](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/permission-decision-strategy.adoc).

Nếu cấu hình `Affirmative` cho hai điều kiện bắt buộc, người không thuộc nhóm duyệt vẫn có thể được cấp khi điều kiện còn lại cho kết quả dương tính. Vấn đề nằm ở logic kết hợp, không phải ở việc permission thuộc loại resource hay scope.

### 5.2. Kết hợp nhiều permission cho cùng yêu cầu

Ở mức resource server, decision strategy quyết định cách kết hợp kết quả các permission liên quan. Với `Affirmative`, một permission cho phép có thể khiến yêu cầu được cấp dù có permission khác từ chối; với `Unanimous`, các permission liên quan phải cùng cho phép. [Cấu hình resource server](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/resource-server-enable-authorization.adoc) nêu rõ trường hợp xung đột này.

Ví dụ hệ thống đồng thời có:

```text
P1: Resource-based permission rộng cho hợp đồng
    Kết quả: cho phép

P2: Scope-based permission cho approve
    Kết quả: từ chối
```

Không được kết luận P2 tự động thắng vì nó “cụ thể hơn”. Cũng không mặc định mọi kết quả từ chối luôn có ưu tiên cao nhất. Phải xem những permission nào thực sự được đánh giá và strategy ở đúng lớp.

Một thiết kế dễ giải thích thường tránh tạo quyền rộng chồng lấn không cần thiết với các quyền nhạy cảm. Nếu một điều kiện bắt buộc phải áp dụng cho mọi thao tác, hãy đưa nó vào cấu trúc policy và permission có ngữ nghĩa rõ ràng, rồi kiểm chứng các trường hợp giao nhau. Không dựa vào trực giác về thứ tự các dòng trong giao diện.

## 6. Thiết lập ví dụ trên Admin Console

Tên tab hoặc nút có thể thay đổi theo phiên bản. Quy trình khái niệm cho `contract-api` gồm các bước sau.

### 6.1. Chuẩn bị mô hình

Trong client được dùng làm resource server, bật Authorization Services và chọn chế độ đánh giá phù hợp. Tạo các authorization scope `view`, `update`, `approve`, rồi gắn chúng vào resource của hợp đồng `271`.

Tạo các policy kiểm tra role dùng trong ví dụ. Đặt tên policy theo điều kiện thực tế, chẳng hạn `has-contract-reader-role`, để người quản trị phân biệt điều kiện với permission gắn vào tài nguyên.

Ghi rõ tên hiển thị và ID thật của resource. Không mặc định URL `/contracts/271` tự trở thành ID resource hoặc được Keycloak ánh xạ tự động trong mọi cách tích hợp.

### 6.2. Tạo resource-based permission khi yêu cầu ở mức resource

Trong Permissions, chọn loại resource-based, chọn resource cần bảo vệ, chọn policy và decision strategy. Nếu dùng resource type, chọn type đúng và rà phạm vi những resource cùng type.

Đối với bài học, có thể dùng resource tài liệu `employee-handbook` ở phần trước như ví dụ riêng. Tránh bật thêm một resource permission rộng cho hợp đồng trong khi đang kiểm chứng mô hình scope nếu không có mục đích rõ ràng cho phần giao nhau.

### 6.3. Tạo các scope-based permission cho hợp đồng

Trong Permissions, chọn loại scope-based. Với từng quyền:

1. Đặt tên thể hiện resource hoặc phạm vi áp dụng và hành động.
2. Chọn resource hợp đồng `271`.
3. Chọn scope tương ứng, chẳng hạn `view`.
4. Chọn policy kiểm tra điều kiện dành cho quyền này.
5. Chọn decision strategy phù hợp nếu có nhiều policy.

Lặp lại cho `update` và `approve`. Kiểm tra lại các permission đã tồn tại, đặc biệt quyền theo type hoặc các cấu hình rộng được tạo ban đầu, để biết chúng có cùng tác động vào yêu cầu hay không.

### 6.4. Dùng Evaluate để xem đúng câu hỏi phân quyền

Trong Evaluate, cung cấp chủ thể và những dữ liệu ngữ cảnh cần thiết, rồi chọn resource cùng scope cụ thể. Không chỉ đánh giá resource chung nếu API thật sẽ hỏi `resource#approve`.

Xem các policy và permission đã tham gia, thay vì chỉ nhìn kết luận cuối. Nếu nhận kết quả ngoài dự kiến, danh sách này giúp tìm quyền rộng hoặc strategy không phù hợp.

Evaluate hỗ trợ hiểu cấu hình trung tâm. Nó chưa chứng minh API đã gửi đúng câu hỏi, xác minh đúng token và chặn được thao tác thực tế.

## 7. Yêu cầu quyền bằng giao thức: resource đi cùng scope

Keycloak Authorization Services cho phép yêu cầu quyền qua token endpoint với UMA grant. Ví dụ sau hỏi quyền `view` cho một resource đã xác định:

```bash
curl --silent --show-error --fail-with-body \
  'https://identity.example.org/realms/platform-prod/protocol/openid-connect/token' \
  --header "Authorization: Bearer ${SUBJECT_ACCESS_TOKEN}" \
  --data-urlencode 'grant_type=urn:ietf:params:oauth:grant-type:uma-ticket' \
  --data-urlencode 'audience=contract-api' \
  --data-urlencode "permission=${KC_CONTRACT_RESOURCE_ID}#view" \
  --data-urlencode 'response_mode=permissions'
```

`SUBJECT_ACCESS_TOKEN` đại diện chủ thể cần được đánh giá. `KC_CONTRACT_RESOURCE_ID` là ID resource đã xác định theo ánh xạ phía máy chủ. `audience` chọn resource server có cấu hình quyền cần đánh giá.

Chế độ `permissions` trả các quyền được cấp, chẳng hạn:

```json
[
  {
    "rsid": "resource-id-of-contract-271",
    "scopes": ["view"]
  }
]
```

Ví dụ minh họa định dạng; giá trị ID thực tế phụ thuộc resource đã đăng ký. Cú pháp `permission`, UMA grant và các chế độ phản hồi được mô tả trong [Obtaining permissions](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/service-authorization-obtaining-permission.adoc).

Không suy ra `approve` từ kết quả có `view`. Khi hỏi nhiều quyền, cần kiểm tra đủ những resource và scope mà thao tác yêu cầu; một phản hồi HTTP thành công hoặc một danh sách không rỗng không chứng minh tất cả quyền được hỏi đều được cấp.

Việc caller tự xin được một quyền cũng chưa thực hiện hành động nghiệp vụ. Điểm thực thi tại API phải xác minh và áp dụng quyền tương ứng cho request thật.

## 8. Mapping ở API quyết định ý nghĩa của scope

Scope chỉ có tác dụng khi ứng dụng kiểm tra đúng nó. Một mapping minh họa:

| Request nghiệp vụ | Resource cần kiểm tra | Scope bắt buộc |
|---|---|---|
| `GET /contracts/271` | Resource của hợp đồng `271` | `view` |
| `PATCH /contracts/271` | Resource của hợp đồng `271` | `update` |
| `POST /contracts/271/approve` | Resource của hợp đồng `271` | `approve` |

Đây là quy ước của ứng dụng, không phải mapping HTTP mặc định cho mọi tích hợp Keycloak. Cùng một method `POST` có thể đại diện tạo mới, tìm kiếm phức tạp, duyệt hoặc xuất bản; không nên gán mọi `POST` vào cùng một scope mà bỏ qua ý nghĩa nghiệp vụ.

PEP tại API hoặc thành phần máy chủ đáng tin cần bảo đảm:

- Danh tính được lấy từ token đã xác minh, không từ một header caller tự khai.
- Resource được giải từ đúng đối tượng sẽ bị đọc hoặc sửa.
- Scope bắt buộc được chọn bởi chức năng máy chủ, không nhận nguyên từ caller.
- Quyết định được kiểm tra trước tác động nghiệp vụ.
- Trường hợp thiếu mapping, thiếu dữ liệu hoặc lỗi đánh giá không tự trở thành cho phép.

Nếu API chỉ kiểm tra quyền trên một resource chung cho mọi hợp đồng, quyền `view` đó không tự ngăn truy cập sang hợp đồng khác tenant. Bảo vệ theo scope và bảo vệ theo đối tượng là hai chiều cần kết hợp.

## 9. Không nhầm authorization scope với các khái niệm gần tên

| Khái niệm | Ý nghĩa trong ngữ cảnh Keycloak | Điều không nên suy ra |
|---|---|---|
| Authorization scope của resource server | Phạm vi quyền như `view`, `approve` dùng trong Authorization Services | Chỉ cần tên scope tồn tại là caller đã có quyền |
| OAuth/OIDC scope trong yêu cầu token | Phạm vi giao thức hoặc quyền được yêu cầu theo cấu hình, như `openid` | Mọi chuỗi trong claim `scope` đều là quyền trên resource cụ thể |
| Client scope | Nhóm cấu hình mapper và cơ chế scope liên quan đến client | Nó tự thay thế scope-based permission |
| Role | Vai trò hoặc thuộc tính quyền có thể làm đầu vào policy | Role và authorization scope cùng tên sẽ tự được nối |
| Permission được cấp | Kết quả cho một phạm vi tài nguyên/quyền theo mô hình đánh giá | Được cấp một permission là được làm mọi hành động |

Đặc biệt, thêm `approve` vào một chuỗi request scope tùy ý không đủ tạo quyền duyệt hợp đồng. Hệ thống phải có mô hình permission đúng và điểm thực thi đọc kết quả theo hợp đồng đã thiết kế.

## 10. Thiết kế trường hợp kiểm chứng có ý nghĩa

Một ma trận hành vi giúp nhận diện sự khác biệt giữa hai loại permission. Với mô hình scope-based cho hợp đồng `271`, giả sử các policy chỉ dựa trên các role độc lập đã nêu và không có grant chồng lấn:

| Chủ thể | `view` | `update` | `approve` |
|---|---|---|---|
| Chỉ có role người đọc | Cho phép | Từ chối | Từ chối |
| Chỉ có role người sửa | Từ chối | Cho phép | Từ chối |
| Chỉ có role người duyệt | Từ chối | Từ chối | Cho phép |
| Có cả ba role | Cho phép | Cho phép | Cho phép |
| Không có role liên quan | Từ chối | Từ chối | Từ chối |

Ma trận này không giả định role người duyệt tự bao hàm role người đọc. Nếu nghiệp vụ cần quan hệ đó, phải cấu hình và mô tả rõ rồi cập nhật kết quả kỳ vọng.

Ngoài các trường hợp thuận lợi, cần thiết kế kiểm chứng cho:

- Cùng chủ thể và cùng scope nhưng đổi sang resource khác.
- Cùng resource nhưng đổi từ `view` sang `approve`.
- Resource mới mang type đã có typed permission.
- Permission scope không chọn Resource trong khi nhiều resource dùng chung scope.
- Resource-based permission cho phép trong lúc scope-based permission từ chối.
- Chủ thể hoặc tài nguyên khác tenant khi hệ thống có đa tenant.
- API nhận token hợp lệ nhưng không có permission phù hợp.
- Policy đã thay đổi trong khi token hoặc cache vẫn chứa quyết định trước đó.

Đây là kế hoạch kiểm chứng mô hình khi triển khai. Việc một màn hình cấu hình lưu thành công không chứng minh toàn bộ các hành vi này đúng.

## 11. Cách tổ chức cấu hình khi số lượng tài nguyên tăng

Tạo một bộ permission thủ công cho từng hợp đồng dễ hiểu ở quy mô nhỏ, nhưng có thể khó quản lý khi có hàng triệu đối tượng. Cần chọn độ hạt resource và cơ chế quản lý phù hợp với số lượng đối tượng, mức biến động và yêu cầu quyền riêng.

Có thể cân nhắc permission theo type cho điều kiện dùng chung, scope-based permission cho sự khác biệt hành động và cơ chế quản lý resource tự động khi cần mức chi tiết từng đối tượng. Mỗi lựa chọn đều phải giữ được điều kiện tenant, chủ sở hữu hoặc quan hệ nghiệp vụ thực tế.

Không dùng typed resource permission như cách xóa bỏ mọi ràng buộc cấp đối tượng. Type giúp tái sử dụng quy tắc; dữ liệu đáng tin và policy đúng mới quyết định quy tắc có phân biệt từng đối tượng hay không.

Đặt tên scope ổn định theo hành động nghiệp vụ. Tên `approve` dễ giải thích hơn việc dùng chung `write` cho sửa, duyệt và hủy khi ba thao tác có yêu cầu khác nhau. Khi thêm scope mới hoặc thay đổi resource type, cần xem đó là thay đổi mô hình bảo mật và đánh giá lại các permission có phạm vi rộng.

Giữ lịch sử thay đổi policy, permission, scope và mapping tại API. Một sự cố cấp quyền quá mức có thể bắt nguồn từ cấu hình trung tâm hoặc từ việc API chuyển một endpoint sang kiểm tra sai scope.

## 12. Nguyên tắc lựa chọn và thực thi

Resource-based permission phù hợp để biểu diễn điều kiện chung cho tài nguyên hoặc một nhóm resource theo type. Scope-based permission phù hợp khi quyền cần phân biệt theo hành động trên tài nguyên. Cả hai đều cần policy đúng, cách kết hợp rõ ràng và một điểm thực thi ở đường xử lý thật.

Thiết kế tốt cho phép giải thích một quyết định bằng bốn thông tin cụ thể: chủ thể nào, resource nào, scope nào và policy/permission nào đã tạo ra kết quả. Khi bốn yếu tố đó khớp với thao tác API thực tế, mô hình Authorization Services mới bảo vệ đúng phạm vi nghiệp vụ dự kiến.