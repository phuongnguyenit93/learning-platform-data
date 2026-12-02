# Claims tổ chức trong token và ràng buộc tài nguyên

## 1. Một claim tổ chức chưa tự tạo cách ly dữ liệu

Một access token có thể nói rằng người dùng thuộc tổ chức Acme. API vẫn phải xác định yêu cầu hiện tại đang thao tác tenant nào và tài nguyên được truy cập thực sự thuộc tenant nào.

Lỗi nguy hiểm là chỉ kiểm tra token có một organization rồi cho phép đọc đối tượng theo ID:

```text
Token có organization -> cho đọc mọi documentId
```

Cách kiểm tra đó bỏ mất mối quan hệ giữa chủ thể, tổ chức, hành động và tài nguyên.

Một quyết định đúng cần nối đủ các phần:

```text
Token hợp lệ
AND caller được phép trong tenant được chọn
AND caller có quyền cho hành động trong tenant đó
AND tài nguyên thuộc phạm vi tenant tương ứng
AND những điều kiện nghiệp vụ còn lại đều đạt
```

Trong Keycloak, Organizations giúp biểu diễn tổ chức và membership trong realm. Claim được đưa vào token là đầu vào của hợp đồng phân quyền; API vẫn là nơi thực thi ràng buộc dữ liệu.

## 2. Phân biệt organization, tenant và resource

Ba khái niệm có thể được ánh xạ với nhau nhưng không tự đồng nhất:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Organization | Đối tượng tổ chức trong mô hình danh tính | Acme trong Keycloak |
| Tenant | Ranh giới dữ liệu hoặc nghiệp vụ của ứng dụng | Không gian hóa đơn của Acme |
| Resource | Đối tượng cụ thể được truy cập | Hóa đơn `INV-1042` |

Một ứng dụng có thể ánh xạ một organization tới một tenant. Ứng dụng khác có thể cần nhiều workspace bên trong một organization. Phải định nghĩa quan hệ này rõ ràng, không suy từ tên hiển thị giống nhau.

Ví dụ hợp đồng:

```text
Keycloak organization ID: org-acme-id
Application tenant ID:   tenant-acme
Mapping:                 org-acme-id -> tenant-acme
```

Nếu ứng dụng dùng trực tiếp organization ID làm tenant key, cần lưu và kiểm tra nó một cách nhất quán. Nếu có bảng ánh xạ riêng, bảng đó là dữ liệu bảo mật cần được quản lý và audit.

Tên organization, alias và domain email phục vụ những mục đích khác nhau. Không dùng một tên hiển thị có thể đổi làm khóa duy nhất cho cách ly dữ liệu.

## 3. Đưa thông tin organization vào token

Việc có organization trong realm chưa bảo đảm mọi token tự có claim tổ chức.

Cần kiểm tra các thành phần liên quan trên phiên bản Keycloak đang dùng:

1. Khả năng Organizations và membership đã được cấu hình.
2. Client scope và protocol mapper tổ chức được gắn đúng client.
3. Yêu cầu đăng nhập hoặc xin token có scope phù hợp theo thiết kế.
4. Mapper có đưa claim vào access token mà API nhận hay chỉ vào ID token hoặc nơi khác.
5. Định dạng và độ chi tiết claim đáp ứng hợp đồng của API.

Ở các phiên bản hỗ trợ các lựa chọn organization scope tương ứng, có thể gặp:

| Dạng scope | Ý nghĩa cần xác minh trong triển khai |
| --- | --- |
| `organization` | Yêu cầu ngữ cảnh organization theo hành vi của flow |
| `organization:<alias>` | Yêu cầu ngữ cảnh một organization được chỉ định |
| `organization:*` | Yêu cầu thông tin về nhiều hoặc toàn bộ membership theo khả năng hỗ trợ |

Cú pháp và hành vi cụ thể phải được đối chiếu với phiên bản, mapper và luồng đang dùng. Không xem scope do caller yêu cầu là một lệnh tự cấp membership hoặc bỏ qua điều kiện truy cập organization.

Việc token có chuỗi `organization` trong claim `scope` cũng không thay thế việc kiểm tra claim tổ chức thật sự cần cho quyết định.

Đặc biệt, thông tin đã xuất hiện trong ID token của ứng dụng web không có nghĩa access token gửi tới API có cùng thông tin. Kiểm tra đúng loại token trên đường request thật.

## 4. Đọc claim theo một schema đã thống nhất

Một hình dạng claim có thể gặp khi cấu hình phù hợp là object theo alias organization, có dữ liệu như ID bên trong:

```json
{
  "iss": "https://sso.example.com/realms/b2b",
  "sub": "<user-id>",
  "aud": ["invoice-api"],
  "organization": {
    "acme": {
      "id": "org-acme-id"
    }
  }
}
```

Đây là trích đoạn minh họa, không phải cam kết mọi mapper hoặc phiên bản đều phát cùng schema. Việc có ID hoặc attribute bổ sung có thể phụ thuộc tùy chọn mapper.

API cần quy định:

- Tên claim chính xác.
- Kiểu dữ liệu và các field bắt buộc.
- Giá trị nào là định danh ổn định.
- Claim biểu diễn một organization đang hoạt động hay một tập membership.
- Cách xử lý claim thiếu, rỗng, sai kiểu hoặc có nhiều phần tử.
- Nguồn và ý nghĩa của các attribute bổ sung.

Không lấy phần tử đầu tiên trong object hoặc danh sách làm tenant đang hoạt động. Thứ tự dữ liệu không phải một quyết định bảo mật.

Nếu cùng API chấp nhận token từ nhiều client, phải bảo đảm các token đó tuân thủ profile claim được chấp nhận. Một claim cùng tên nhưng được tạo từ nguồn khác không tự có cùng ý nghĩa phân quyền.

## 5. Một organization đang hoạt động và một tập membership là hai hợp đồng khác nhau

### Hợp đồng một tenant cho mỗi ngữ cảnh token

Ứng dụng có thể thiết kế token hoặc phiên làm việc gắn với một organization đã chọn. API yêu cầu tenant của request khớp ngữ cảnh đó.

Ví dụ claim tùy biến về mặt thiết kế:

```json
{
  "active_tenant_id": "tenant-acme"
}
```

`active_tenant_id` là tên minh họa do ứng dụng thiết kế, không phải claim mặc định phải có của Keycloak. Nguồn cấp claim phải kiểm tra lựa chọn hợp lệ; không sao chép một tham số do caller tự gửi vào claim rồi coi là quyền.

Mô hình này làm rõ ngữ cảnh nhưng cần luồng chuyển tenant và cấp hoặc xác nhận ngữ cảnh mới phù hợp.

### Hợp đồng token mang nhiều membership

Token có thể biểu diễn người dùng thuộc cả Acme và Northwind. Khi đó request phải chọn một tenant, và API xác nhận tenant đó thuộc tập được phép.

```text
Membership trong token: Acme, Northwind
Request chọn: Acme
=> tiếp tục kiểm tra quyền của caller trong Acme

Request chọn: Contoso
=> từ chối vì ngoài tập được phép
```

Có nhiều membership không có nghĩa mọi hành động đều được phép trong mọi organization. Phải tiếp tục đánh giá role hoặc permission trong đúng phạm vi.

Nếu request thiếu tenant trong khi token có nhiều membership, yêu cầu chọn rõ hoặc xử lý theo một quy tắc đáng tin cậy đã được định nghĩa. Không tự đoán từ phần tử đầu tiên, email hoặc domain truy cập.

## 6. Chữ ký đúng chưa làm mọi nguồn dữ liệu trở thành nguồn cấp quyền

API phải xác minh chữ ký, issuer, audience, thời hạn và profile access token trước khi dùng claim. Tuy nhiên, cũng cần hiểu claim được tạo từ đâu.

Một mapper có thể đưa dữ liệu vào token từ những nguồn có mức tin cậy khác nhau. Nếu một attribute do người dùng tự sửa được dùng để tạo `tenant_id` hoặc role quản trị, chữ ký hợp lệ chỉ chứng minh Keycloak đã phát hành dữ liệu theo cấu hình đó; nó không sửa một nguồn cấp quyền đã thiết kế sai.

Với claim phục vụ phân quyền, cần xác định:

| Câu hỏi | Ý nghĩa |
| --- | --- |
| Ai được sửa nguồn dữ liệu? | Tránh người dùng tự tăng quyền bằng profile |
| Membership được xác lập bằng quy trình nào? | Phân biệt lời mời, quản trị và gợi ý email |
| Mapper áp dụng cho client nào? | Giữ hợp đồng nhất quán giữa các bên gọi |
| Attribute nào được đưa vào token? | Tránh lộ dữ liệu và claim không cần thiết |
| Khi nguồn dữ liệu đổi, token cũ còn dùng được bao lâu? | Xác định độ trễ thu hồi |

Không coi domain email hoặc organization ID do frontend gửi là bằng chứng membership. Chúng có thể là đầu vào lựa chọn, phải được đối chiếu với nguồn quyền đáng tin cậy.

## 7. Role toàn realm không tự là role trong mọi tenant

Giả sử token có:

```json
{
  "organization": {
    "acme": {"id": "org-acme-id"},
    "northwind": {"id": "org-northwind-id"}
  },
  "resource_access": {
    "invoice-api": {
      "roles": ["invoice-admin"]
    }
  }
}
```

Không thể tự suy rằng người dùng là `invoice-admin` trong cả hai organization. Claim role có thể chỉ mô tả quyền ở cấp ứng dụng hoặc một nguồn cấp không có chiều tenant.

Ứng dụng cần chọn mô hình:

- Role đó thật sự có phạm vi toàn ứng dụng, được quản trị như quyền xuyên tenant.
- Quyền theo tenant nằm trong một nguồn authorization riêng, được kiểm tra với organization đang chọn.
- Token có một cấu trúc quyền theo tenant đã được thiết kế và phát hành từ nguồn tin cậy.

Ví dụ một claim tùy biến cho phương án thứ ba:

```json
{
  "tenant_roles": {
    "tenant-acme": ["invoice-admin"],
    "tenant-northwind": ["invoice-reader"]
  }
}
```

`tenant_roles` chỉ là mô hình minh họa, không phải cấu trúc mặc định của Organizations. Nếu sử dụng, phải xây dựng hợp đồng mapper, nguồn dữ liệu và cách xác minh phù hợp.

Lỗi cần tránh là nhân mọi role với mọi membership. Quyền quản trị ở Acme không tự mở quyền quản trị tại Northwind.

## 8. Đối chiếu tenant của request với tenant của tài nguyên

Ví dụ endpoint:

```http
GET /tenants/tenant-acme/invoices/INV-1042 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
```

API không chỉ kiểm tra token cho phép `tenant-acme`; nó còn phải xác định `INV-1042` thật sự nằm trong tenant đó.

Luồng xử lý:

```text
1. Xác thực access token.
2. Đọc và kiểm tra schema claim organization theo hợp đồng.
3. Xác định tenant được yêu cầu từ route hoặc ngữ cảnh ứng dụng.
4. Đối chiếu tenant với membership hoặc tenant đang hoạt động.
5. Kiểm tra quyền hành động trong tenant đó.
6. Tra tài nguyên với cả tenant và ID.
7. Kiểm tra điều kiện nghiệp vụ còn lại.
8. Trả dữ liệu hoặc cập nhật.
```

Ví dụ truy vấn:

```sql
SELECT id, tenant_id, status, version
FROM invoices
WHERE tenant_id = :authorized_tenant_id
  AND id = :invoice_id;
```

`:authorized_tenant_id` phải là kết quả kiểm tra, không chỉ sao chép tham số URL.

Nếu token gắn với Acme nhưng request trỏ Northwind, API phải từ chối hoặc yêu cầu chuyển ngữ cảnh theo thiết kế. Không âm thầm chọn tenant từ một nguồn trong khi các phần khác của thao tác vẫn dùng tenant khác.

Khi tài nguyên không có tenant trong mô hình dữ liệu, phải có một quan hệ sở hữu hoặc ánh xạ đủ tin cậy để thực hiện kiểm tra tương đương. Không xem một ID khó đoán là ranh giới tenant.

## 9. Ràng buộc trong cơ sở dữ liệu và thao tác ghi

Kiểm tra ở tầng ứng dụng cần được hỗ trợ bởi thiết kế dữ liệu nhất quán.

Các lựa chọn có ích gồm:

| Thiết kế | Lợi ích |
| --- | --- |
| Khóa hoặc chỉ mục theo `(tenant_id, id)` khi phù hợp | Tránh đọc nhầm đối tượng cùng ID nghiệp vụ |
| Quan hệ tham chiếu giữ chiều tenant | Ngăn một bản ghi tenant A tham chiếu nhầm dữ liệu tenant B |
| Truy vấn có điều kiện tenant | Giữ phạm vi trên mọi thao tác đọc và ghi |
| Kiểm tra phiên bản hoặc khóa phù hợp | Giữ nhất quán khi trạng thái thay đổi đồng thời |
| Tenant không được sửa trong endpoint thường | Tránh chuyển chủ sở hữu bằng mass assignment |

Ví dụ, endpoint cập nhật mô tả hóa đơn không nên cho caller đồng thời thay `tenant_id` hoặc organization ID trong body. Nếu có nghiệp vụ chuyển tài nguyên giữa tenant, đó là thao tác đặc biệt, cần quyền và kiểm tra ở cả phía nguồn lẫn phía đích theo chính sách.

Khi đối tượng có thể đổi tenant, token hoặc cache quyền theo resource ID cũ có thể không còn biểu diễn đúng ngữ cảnh. API phải kiểm tra tenant hiện tại, đồng thời xử lý liên kết, quyền chia sẻ và cache theo quy trình chuyển.

Việc đánh giá permission từ dịch vụ bên ngoài và cập nhật cơ sở dữ liệu không tự là một giao dịch nguyên tử. Những điều kiện bắt buộc tại thời điểm ghi, như tenant hiện tại và trạng thái đối tượng, cần được giữ nhất quán bằng cơ chế phù hợp.

## 10. Permission theo resource/scope cần gắn với ranh giới dữ liệu

Khi dùng Authorization Services, token có thể mang quyền như:

```json
{
  "authorization": {
    "permissions": [
      {
        "rsid": "<invoice-resource-id>",
        "scopes": ["read"]
      }
    ]
  }
}
```

Permission này phải được đối chiếu với tài nguyên thật mà endpoint phục vụ. API cần duy trì ánh xạ giữa resource ID trong hệ thống phân quyền và ID nghiệp vụ cùng tenant của đối tượng.

Không lấy một `rsid` do caller gửi trong body để kiểm tra rồi đọc một hóa đơn khác từ URL. Không coi mọi resource có scope `read` là tương đương.

Nếu permission không chứa chiều tenant một cách trực tiếp, phải bảo đảm ánh xạ resource đủ rõ và kiểm tra dữ liệu hiện tại. Một resource từng thuộc Acme không nên tiếp tục mở dữ liệu của Northwind sau một lần chuyển tenant chỉ vì ID không đổi.

Attribute như `tenant_id` trên resource cũng chưa tự là một policy so sánh tenant. Phải biết nơi nào thực sự đánh giá ràng buộc đó và kiểm thử đường thực thi API.

## 11. Token cũ, membership mới và thu hồi quyền

Claim trong một token thường là ảnh chụp thông tin tại thời điểm cấp. Sau khi người dùng rời organization hoặc bị đổi role, một JWT đã phát hành không tự thay đổi nội dung.

Ví dụ:

```text
09:00 -> Token có membership Acme được cấp
09:05 -> Người dùng bị gỡ khỏi Acme
09:06 -> API nhận lại token cũ còn hạn
```

Hiệu lực lúc 09:06 phụ thuộc thiết kế xác minh, thu hồi, cache và thời hạn. Không mặc định sửa membership sẽ lập tức chặn mọi request tại API tự xác minh JWT.

Cần xác định:

- Mức trễ thu hồi chấp nhận được.
- Thời hạn access token và cache quyết định.
- Khi nào cần đánh giá membership hoặc quyền mới nhất.
- Cách xử lý các thao tác rủi ro cao ngay trước thời điểm ghi.
- Cách kết thúc phiên và chặn khẩn cấp khi cần.

Introspection hoặc kiểm tra trực tuyến chỉ có giá trị đúng với thông tin và cơ chế mà nó thật sự đánh giá. Không suy rằng `active=true` tự chứng minh membership hiện tại và mọi điều kiện nghiệp vụ đều còn đúng.

## 12. Cache, danh sách và công việc nền

### Cache phải giữ ngữ cảnh phân quyền

Một cache chỉ dùng `resourceId` làm key có thể trả dữ liệu tenant A cho caller tenant B nếu hai request vô tình dùng cùng khóa.

Cache dữ liệu hoặc quyết định cần xét những chiều liên quan như issuer, tenant, tài nguyên, hành động, danh tính hoặc tập quyền và phiên bản chính sách theo thiết kế. Không phải cache nào cũng cần toàn bộ các chiều, nhưng phải chứng minh việc bỏ một chiều không làm trộn phạm vi.

Không dùng raw token làm nhãn log hoặc chỉ số. Với phản hồi đã xác thực, cấu hình cache chia sẻ và CDN phù hợp; chỉ thêm một header không thay thế việc hiểu đúng cache key và chính sách lưu.

### Danh sách không được rò rỉ qua số đếm

Endpoint danh sách, tìm kiếm, thống kê và export phải áp dụng cùng ranh giới tenant. Không lọc bản ghi trả về nhưng vẫn đưa tổng số hoặc dữ liệu tổng hợp của tenant khác.

### Job nền phải mang ngữ cảnh rõ ràng

Một job tạo bởi người dùng cần ghi nhận tenant và chủ thể hoặc mô hình ủy quyền phù hợp. Khi chạy và khi tải kết quả, kiểm tra quyền theo chính sách đã xác định.

Không gửi một `tenantId` không được kiểm tra vào hàng đợi rồi để worker có đặc quyền thực hiện mọi yêu cầu. Token hoặc thông tin xác thực của worker không tự thay thế quyền của người tạo job.

## 13. Service account trong hệ thống nhiều tenant

Một token `client_credentials` không nhất thiết có membership tổ chức theo cách của người dùng. API phải có hợp đồng riêng cho workload.

Ví dụ, dịch vụ đồng bộ của Acme có thể được cấu hình chỉ được xử lý `tenant-acme`. Phạm vi đó cần đến từ registry, claim hoặc cơ chế quyền được quản trị đáng tin cậy.

Không áp dụng quy tắc:

```text
Không có claim organization -> đây là tài khoản máy -> cho tất cả tenant
```

Đó là một đường mở quyền ngoài dự kiến. Thiếu claim bắt buộc phải bị xử lý theo profile; workload xuyên tenant cần được cấp rõ, có chủ sở hữu và audit riêng.

Khi dịch vụ gọi tiếp dịch vụ khác thay người dùng, cần giữ mô hình delegation hoặc ngữ cảnh tin cậy phù hợp. Một header `X-Tenant-Id` hoặc `X-User-Id` từ caller không được tự trở thành bằng chứng quyền. Dịch vụ nhận vẫn phải kiểm tra nguồn và ý nghĩa của ngữ cảnh đó.

## 14. Tối thiểu hóa claim và giảm nhầm lẫn profile

Không phải API nào cũng cần toàn bộ organization, domain và attribute của người dùng.

Token mang mọi membership có thể làm tăng kích thước header và tiết lộ những quan hệ tổ chức mà API không cần biết. Chọn phạm vi organization phù hợp với tác vụ và dữ liệu tối thiểu phục vụ quyết định.

Rà soát:

- API cần một tenant đang hoạt động hay một tập membership?
- Có cần tên hiển thị, domain và attribute hay chỉ cần ID?
- Cùng claim có được phát cho những client không cần nó không?
- Token có vượt giới hạn header của proxy hoặc server không?
- Phiên bản schema thay đổi được triển khai như thế nào?

Thay mapper hoặc client scope là thay đổi hợp đồng bảo mật. Kiểm tra token mới và API trước khi áp dụng rộng, không chỉ kiểm tra giao diện đăng nhập vẫn hoạt động.

## 15. Ma trận kiểm thử claim và ràng buộc tài nguyên

| Ca thử | Kết quả mong muốn |
| --- | --- |
| Token hợp lệ, đúng tenant và đúng quyền | Truy cập thành công trong phạm vi |
| Token thiếu claim organization bắt buộc | Bị từ chối theo profile |
| Claim rỗng, sai kiểu hoặc thiếu ID bắt buộc | Không tự suy tenant mặc định |
| Nhiều membership nhưng request không xác định ngữ cảnh cần thiết | Yêu cầu chọn rõ hoặc từ chối theo hợp đồng |
| Caller sửa tenant trong route hoặc header | Không vượt membership và quyền |
| Caller có role quản trị tại A, chỉ là reader tại B | Không được dùng role A để ghi dữ liệu B |
| Token của issuer khác có organization ID giống | Không được coi là cùng tenant nếu ngoài ánh xạ tin cậy |
| Permission cho resource A dùng với resource B | Bị từ chối |
| Tài nguyên chuyển tenant sau khi token được cấp | Không mở dữ liệu tenant mới trái phép |
| Membership bị thu hồi | Hiệu lực quan sát được khớp chính sách thời hạn |
| Cache đã có dữ liệu của tenant khác | Không trả dữ liệu chéo tenant |
| Danh sách, count và export | Cùng ranh giới dữ liệu được áp dụng |
| Service account không có claim người dùng | Chỉ được phép theo profile workload rõ ràng |
| Người dùng tự sửa attribute nguồn claim | Không thể tự tăng membership hoặc role |
| Job nền và tải kết quả | Ngữ cảnh tenant và quyền vẫn được kiểm tra |

Kiểm tra nội dung phản hồi và trạng thái dữ liệu, không chỉ mã HTTP. Một `200` trả nhầm tenant là thất bại nghiêm trọng dù token hoàn toàn hợp lệ về mật mã.

Claim organization là một phần của chuỗi bằng chứng. Cách ly tenant chỉ hình thành khi nguồn claim được quản trị đúng, API chọn đúng ngữ cảnh, quyền được đánh giá trong đúng phạm vi và tài nguyên được ràng buộc với tenant ở mọi đường đọc hoặc ghi.