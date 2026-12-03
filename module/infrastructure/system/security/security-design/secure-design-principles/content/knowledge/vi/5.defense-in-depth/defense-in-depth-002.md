# Lớp bảo vệ ở edge, service và data

Một ứng dụng quản lý hóa đơn có ba bộ phận kỹ thuật chính: cổng tiếp nhận HTTP từ Internet, các dịch vụ xử lý nghiệp vụ và cơ sở dữ liệu chứa hóa đơn. Khi kẻ tấn công gửi yêu cầu lấy hóa đơn của doanh nghiệp khác, chỉ dựa vào một lớp bảo vệ sẽ đặt toàn bộ dữ liệu vào rủi ro. Cổng HTTP có thể xác minh token nhưng không biết đầy đủ quy tắc sở hữu hóa đơn; dịch vụ có thể kiểm tra quyền nhưng một endpoint mới quên gọi hàm phân quyền; truy vấn dữ liệu có thể đúng nhưng tài khoản kết nối cơ sở dữ liệu lại có quyền đọc mọi bảng.

**Defense in depth (phòng vệ chiều sâu)** là cách thiết kế nhiều cơ chế bảo vệ ở những vị trí khác nhau, sao cho một lỗi đơn lẻ khó dẫn ngay đến hậu quả nghiêm trọng. Với kiến trúc dịch vụ, ba vị trí quan trọng thường được gọi là **edge, service và data**:

- **Edge:** điểm tiếp nhận và điều phối lưu lượng qua ranh giới bên ngoài, chẳng hạn CDN, WAF, load balancer, API gateway hoặc reverse proxy.
- **Service:** nơi xác định hành động nghiệp vụ nào được phép và thực thi những bất biến bảo mật với danh tính, tài nguyên và ngữ cảnh cụ thể.
- **Data:** nơi lưu trữ và truy xuất dữ liệu, với giới hạn quyền, chính sách truy cập, mã hóa, bảo vệ bản sao và các quy tắc toàn vẹn.

Trong học phần *Secure Design Principles*, cách phân lớp này giúp vận dụng **đặc quyền tối thiểu, mặc định an toàn, xử lý lỗi theo hướng bảo vệ hệ thống và giảm bề mặt tấn công**, đồng thời xác định ranh giới tin cậy và kiểm tra các quyết định kiến trúc **trước khi triển khai**. Ba lớp là mô hình suy nghĩ, không đồng nghĩa mọi tổ chức phải dùng đúng ba sản phẩm hay ba hệ thống vật lý.

## 1. Hiểu đúng mục tiêu: nhiều lớp có trách nhiệm khác nhau

Không phải cứ cài thêm nhiều công cụ là có phòng vệ chiều sâu. Nếu gateway và service đều tin cùng một header `X-User-Role` do client gửi, hai nơi có thể cùng mắc **một sai sót về ranh giới tin cậy**. Hai kiểm tra như vậy không tạo ra sự độc lập thực chất.

Một thiết kế tốt cần trả lời ba câu hỏi:

1. **Lớp nào là nơi chịu trách nhiệm chính** cho một quyết định bảo mật, chẳng hạn kiểm tra quyền sửa hóa đơn?
2. **Lớp nào giới hạn hậu quả** nếu kiểm soát chính gặp lỗi, chẳng hạn tài khoản dịch vụ chỉ đọc được các bảng cần thiết?
3. **Có đường nào bỏ qua lớp kiểm soát** như internal API, worker đọc hàng đợi, script quản trị, kết nối DB trực tiếp hoặc URL từ object storage?

Phòng vệ chiều sâu hiệu quả khi các lớp có **điểm thực thi phù hợp với thông tin mà chúng nắm giữ**, tương đối độc lập khi có thể, được kiểm thử riêng và cùng bảo vệ một bất biến quan trọng.

### Sơ đồ luồng và ranh giới tin cậy

```mermaid
flowchart LR
    C[Client / Internet] -->|Yêu cầu chưa đáng tin| E[Edge: TLS, gateway, quota, WAF]
    E -->|Danh tính được chuyển tiếp có bảo vệ| S[Service: xác thực, phân quyền, nghiệp vụ]
    S -->|Truy vấn bằng danh tính dịch vụ giới hạn| D[(Data: DB / object storage)]
    S --> O[Service khác / queue]
    O -->|Đường không đi qua edge| D
    D --> B[Backup / replica]
```

Sơ đồ làm lộ hai điểm dễ bỏ quên:

- Lưu lượng đi qua gateway **không tự động trở nên đáng tin**. Service phải có cách xác minh danh tính và quyền phù hợp với từng thao tác.
- Worker, service khác, backup và replica tạo những **đường đi không nhất thiết qua edge**. Bất biến ở service và data phải tiếp tục có hiệu lực trên những đường đó.

Ranh giới tin cậy thực tế phụ thuộc vào hạ tầng. Chẳng hạn, edge có thể gồm CDN và gateway ở các mạng khác nhau; data có thể gồm SQL, object storage, cache và hệ thống tìm kiếm. Khi vẽ kiến trúc, hãy dùng các thành phần và luồng dữ liệu **thật của hệ thống** thay cho việc coi một hộp “edge” là lớp tin cậy tuyệt đối.

## 2. Edge: giảm khả năng yêu cầu nguy hiểm tiếp cận hệ thống

**Edge** là nơi có vị trí thuận lợi để điều khiển lưu lượng và chống các hình thức lạm dụng có thể nhận diện trước khi xử lý nghiệp vụ.

### Các kiểm soát phù hợp ở edge

| Kiểm soát | Mục tiêu | Giới hạn cần nhận thức |
| --- | --- | --- |
| TLS và cấu hình kết nối an toàn | Bảo vệ lưu lượng trên đường truyền, hạn chế nghe lén hoặc sửa đổi | Không quyết định người dùng được phép đọc hóa đơn nào |
| API gateway / reverse proxy | Định tuyến, giới hạn endpoint, chuẩn hóa một số chính sách chung | Không thay thế logic quyền theo từng tài nguyên trong service |
| WAF và rule phát hiện mẫu nguy hiểm | Chặn một số request bất thường, mẫu khai thác đã biết | Có thể bỏ sót hoặc chặn nhầm; không chữa lỗi ứng dụng gốc |
| Rate limiting / quota | Giảm brute force, scraping và một số kiểu lạm dụng tài nguyên | Phải cân nhắc khóa theo IP, danh tính, tenant; không bảo đảm chống mọi DDoS |
| Giới hạn kích thước, phương thức, đường dẫn | Từ chối request vượt giới hạn hoặc đường không hỗ trợ | Service vẫn phải kiểm tra dữ liệu sau giải mã và giới hạn nghiệp vụ |
| Kiểm soát cổng/đích công khai | Giảm bề mặt tấn công từ mạng bên ngoài | Không kiểm soát được tất cả đường nội bộ hoặc kết nối trực tiếp bị cấu hình sai |
| Xác minh token tại gateway (nếu kiến trúc chọn) | Loại bỏ sớm nhiều request không xác thực | Service vẫn phải bảo vệ khỏi đường bypass và kiểm tra quyền nghiệp vụ |

Ví dụ, gateway có thể từ chối request upload lớn hơn giới hạn kỹ thuật trước khi service phải cấp tài nguyên xử lý. Nhưng service vẫn cần kiểm tra số lượng tệp mà người dùng có quyền tạo, loại tệp được phép và quyền ghi vào thư mục đích.

### Quy tắc về header, IP và danh tính

Client có thể tự gửi các header như `X-Forwarded-For`, `X-User-ID` hoặc `X-Role`. Nếu service tin trực tiếp các giá trị này, người dùng có thể giả mạo nguồn hoặc quyền.

Thiết kế đúng cần xác định:

- **Proxy nào đáng tin?** Gateway phải loại bỏ hoặc ghi đè các header nhạy cảm đến từ phía ngoài trước khi tạo metadata nội bộ.
- **Đường truyền nội bộ được bảo vệ ra sao?** Cần xác thực peer và hạn chế kết nối đến service theo nhu cầu; có thể dùng mTLS hoặc chứng thực request phù hợp.
- **Service xác minh thông tin gì?** Nếu dùng JWT, kiểm tra chữ ký, issuer, audience, thời hạn và các ràng buộc liên quan. Nếu dùng identity header do gateway ký hoặc truyền qua kênh đáng tin, service phải xác nhận nguồn gửi và phạm vi sử dụng.
- **Điều gì xảy ra khi gateway bị bỏ qua?** Trực tiếp gọi service từ mạng nội bộ không được đồng nghĩa được cấp quyền.

Một cách thiết kế tốt là **không công khai cổng service và database** nếu không cần. Edge quản lý lưu lượng vào, còn network policy và xác thực giữa dịch vụ hạn chế những kết nối tiếp theo.

### Edge không có đủ ngữ cảnh để quyết định mọi quyền

Gateway có thể biết request có token hợp lệ, nhưng thường không sở hữu dữ liệu “hóa đơn 123 thuộc tenant nào” hoặc “người này được duyệt khoản tiền tối đa bao nhiêu”. Nếu quyết định phân quyền phụ thuộc vào trạng thái nghiệp vụ, cần thực thi ở service hoặc thành phần chính sách được service gọi theo đúng ngữ cảnh.

**Nguyên tắc:** edge loại bỏ sớm lưu lượng không hợp lệ và bảo vệ tài nguyên chung; đừng coi edge là nơi duy nhất thực thi quyền truy cập tài nguyên.

## 3. Service: thực thi bất biến bảo mật của nghiệp vụ

Ở lớp **service**, hệ thống thường có đủ ngữ cảnh để biết **ai đang yêu cầu, làm hành động gì, với tài nguyên nào, trong tình huống nào**. Vì vậy, service là nơi trọng tâm của phân quyền theo đối tượng và các quy tắc nghiệp vụ.

### Trách nhiệm bảo mật tại service

1. **Xác thực danh tính đáng tin:** kiểm tra principal hoặc bằng chứng nhận từ thành phần đã được ủy quyền; không lấy vai trò, tenant hoặc user ID từ input chưa xác minh.
2. **Phân quyền theo từng thao tác và tài nguyên:** kiểm tra `can(actor, action, resource)` cho cả đọc, sửa, xóa, xuất dữ liệu và thao tác nhạy cảm.
3. **Kiểm tra dữ liệu tại ranh giới:** xác minh schema, kiểu, phạm vi giá trị và quan hệ giữa các trường. Tránh chỉ dựa vào validation phía client hoặc gateway.
4. **Ràng buộc trạng thái nghiệp vụ:** không thể chuyển hóa đơn từ `draft` sang `paid` nếu điều kiện quyền, trạng thái và đối soát không thỏa.
5. **Giới hạn dữ liệu trả về:** chọn trường được phép; không serialize nguyên object có trường bí mật hoặc dữ liệu nội bộ.
6. **Bảo vệ kết nối đi ra:** dùng đích được kiểm soát, secret đúng phạm vi, timeout, retry và giới hạn tài nguyên. Request đến service khác vẫn phải được xác thực và phân quyền.
7. **Xử lý lỗi theo hướng an toàn:** khi không xác minh được quyền hoặc thông tin cần thiết, không suy đoán “allow”; trả lỗi phù hợp và không vô tình thực hiện tác dụng phụ.
8. **Giữ log có ích nhưng không lộ bí mật:** ghi sự kiện từ chối, thay đổi quyền và bất thường với request ID/actor/resource cần thiết; không ghi token hay dữ liệu nhạy cảm vô tội vạ.

### Ví dụ logic phân quyền đúng cấp

Giả sử có API `GET /invoices/:id`. Kiểm tra token hợp lệ tại gateway chỉ chứng minh request có một danh tính chấp nhận được, **không chứng minh danh tính ấy được đọc hóa đơn cụ thể**.

```ts
// Pseudocode: các hàm xác thực, policy và repository cần hiện thực thật.
async function getInvoice(req, res) {
  const actor = requireVerifiedPrincipal(req);

  const invoiceId = parseInvoiceId(req.params.id);
  if (!invoiceId) return res.sendStatus(400);

  // Tenant phải được xác minh từ quyền thành viên của actor.
  const tenant = await tenantScope.resolveAuthorized(
    actor, req.query.tenantId
  );
  if (!tenant) return res.sendStatus(403);

  const invoice = await invoiceRepository.findByIdInTenant(
    invoiceId, tenant.id
  );
  if (!invoice) return res.sendStatus(404);

  const allowed = await authorization.can(actor, "read", invoice);
  if (allowed !== true) {
    return res.sendStatus(404); // Policy có thể chọn không lộ tồn tại.
  }

  return res.json(invoicePresenter.allowedFields(invoice, actor));
}
```

Quyết định quan trọng của design nằm ở **bất biến**: mọi đường đọc hóa đơn phải kiểm tra quyền trên đúng tenant và tài nguyên. Implementation còn cần xử lý nhất quán cho export, batch job, truy cập GraphQL hoặc event handler. Nếu một đường bỏ qua kiểm tra, lỗi vẫn còn dù API trên đã đúng.

Trả `404` thay `403` cho tài nguyên không thuộc quyền là lựa chọn chính sách nhằm hạn chế tiết lộ sự tồn tại; phải áp dụng nhất quán. Việc kiểm tra quyền cần phản ánh trạng thái hiện tại của tài nguyên và quy tắc nghiệp vụ.

### Giao tiếp service-to-service cũng là ranh giới tin cậy

Một tiến trình có mặt trong mạng nội bộ không đồng nghĩa có quyền gọi mọi endpoint. Dịch vụ thanh toán có thể cần đọc trạng thái đơn hàng nhưng không cần sửa quyền quản trị người dùng. Nên dùng danh tính dịch vụ riêng và giới hạn quyền theo API hoặc tài nguyên.

Với service mesh hoặc mTLS, có thể xác minh danh tính thành phần kết nối, nhưng **mTLS chủ yếu chứng minh peer và bảo vệ kênh**; service vẫn cần kiểm tra quyền nghiệp vụ khi cần. Đừng mặc định một caller hợp lệ ở tầng mạng được phép làm mọi hành động.

## 4. Data: giữ giới hạn cuối cùng khi ứng dụng gặp lỗi

Lớp **data** bao gồm database, object storage, cache, search index, analytics store, backup và các bản sao dữ liệu khác. Đây là vị trí trực tiếp liên quan đến tính bí mật, toàn vẹn và khả năng phục hồi.

### Cơ chế bảo vệ ở data

| Cơ chế | Vai trò | Lưu ý |
| --- | --- | --- |
| Quyền DB/IAM tối thiểu | Giới hạn bảng, thao tác, bucket mà một danh tính dịch vụ có thể truy cập | Đừng dùng một tài khoản admin chung cho mọi service |
| Ràng buộc tenant ở truy vấn | Ngăn truy xuất ngoài phạm vi trong đường xử lý thông thường | Tenant ID phải được xác định từ ngữ cảnh đáng tin |
| Row-Level Security (RLS), khi phù hợp | Thêm chính sách lọc hoặc kiểm tra hàng ngay ở DB | Phụ thuộc vai trò DB, chính sách, phiên/kết nối và cách truyền ngữ cảnh |
| Truy vấn tham số hóa | Tránh dữ liệu đầu vào trở thành một phần cú pháp SQL | Không thay thế phân quyền và giới hạn các tên cột động |
| Ràng buộc schema / transaction | Duy trì quan hệ và tính toàn vẹn ngay cả khi service thao tác sai | Không tự thay thế điều kiện nghiệp vụ phức tạp |
| Mã hóa trên đường truyền và khi lưu | Giảm rủi ro lộ dữ liệu trên kênh, đĩa hoặc bản sao | Cần quản lý khóa và quyền truy cập; không bảo vệ khỏi truy vấn đã được cấp quyền |
| Phân tách dữ liệu, khóa và môi trường | Hạn chế phạm vi thiệt hại nếu một thành phần bị chiếm quyền | Phải kiểm tra đường kết nối, bản sao, khóa và thao tác vận hành |
| Sao lưu, khôi phục, kiểm soát xóa | Bảo vệ tính sẵn sàng và khả năng phục hồi | Backup cũng phải được giới hạn quyền, mã hóa và kiểm tra khôi phục |
| Audit truy cập và thay đổi nhạy cảm | Hỗ trợ phát hiện và điều tra hành vi bất thường | Log không được trở thành một kho dữ liệu nhạy cảm không bảo vệ |

**Không dùng encryption at rest như lý do bỏ qua phân quyền.** Khi ứng dụng có credential hợp lệ để giải mã và đọc, kẻ tấn công lợi dụng quyền quá rộng vẫn có thể lấy dữ liệu ở dạng rõ. Phải bảo vệ cả **khả năng truy xuất, khóa mã hóa, bản sao và đường xuất dữ liệu**.

### Ví dụ: chính sách theo tenant ở PostgreSQL

Giả sử bảng `invoices` có cột `tenant_id` và mỗi request chỉ được truy xuất một tenant đã được service xác minh. Ngoài điều kiện `WHERE tenant_id = ...` tại repository, hệ thống có thể cân nhắc RLS như lớp giảm tác động khi một truy vấn quên giới hạn tenant:

```sql
-- Ví dụ minh họa; phải thử trên schema, role và migration thực tế.
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices FORCE ROW LEVEL SECURITY;

CREATE POLICY invoices_tenant_select
ON invoices
FOR SELECT
USING (
  tenant_id::text = current_setting('app.tenant_id', true)
);
```

Để chính sách có hiệu lực trong đường gọi này, ứng dụng phải **xác minh tenant của chủ thể**, sau đó thiết lập ngữ cảnh tenant đáng tin vào *cùng transaction* truy vấn, ví dụ bằng `set_config('app.tenant_id', tenantId, true)` với giá trị tham số được truyền an toàn. Phạm vi `true` của `set_config` nghĩa là thiết lập cục bộ transaction; điều này hữu ích khi dùng connection pool để tránh rò ngữ cảnh sang request khác. Khi thiếu `app.tenant_id`, điều kiện so sánh với `NULL` không cho phép hàng nào theo policy trên.

Các giới hạn bắt buộc phải xem xét:

- Tài khoản DB dùng cho ứng dụng không được có `BYPASSRLS` và không nên là superuser. RLS có ngoại lệ cho một số vai trò; phải hiểu cách chủ sở hữu bảng và `FORCE ROW LEVEL SECURITY` ảnh hưởng đến áp dụng chính sách.
- Policy chỉ nêu quyền `SELECT`. Những đường `INSERT`, `UPDATE`, `DELETE` cần policy riêng với `USING` và/hoặc `WITH CHECK` thích hợp, nếu nghiệp vụ cho phép.
- Việc thiết lập tenant không được dựa trực tiếp vào header hoặc query param chưa xác minh; nếu service bị chiếm quyền và có thể tự đặt tenant tùy ý, chính sách dựa trên context do service cung cấp có thể bị vượt qua.
- Migration, background job, kết nối analytics và tài khoản quản trị cần quyền riêng, phạm vi truy cập được kiểm soát và kiểm thử.
- Nếu thay DB/ORM hoặc dùng connection pool, phải kiểm tra ngữ nghĩa transaction, session context và tác động thực tế trước khi dựa vào cơ chế này.

RLS là **một lớp hỗ trợ**. Nó không thay cho phân quyền theo vai trò và hành động tại service; nó cũng không bảo vệ những bản sao dữ liệu đã được xuất ra cache, báo cáo hoặc object storage ngoài DB.

## 5. Ba lớp phối hợp trong một yêu cầu thực tế

Xem xét tình huống: người dùng A thuộc tenant A cố truy cập hóa đơn của tenant B bằng cách thay `invoiceId` trong URL.

```mermaid
sequenceDiagram
    participant U as Client A
    participant E as Edge
    participant S as Invoice Service
    participant D as Database
    U->>E: GET /invoices/ID-B + token A
    E->>E: TLS, quota, kiểm tra định dạng/token theo cấu hình
    E->>S: Chuyển request và danh tính qua kênh đáng tin
    S->>S: Xác minh actor, tenant và quyền trên hóa đơn
    S->>D: Truy vấn có phạm vi tenant A
    D->>D: Quyền DB, truy vấn tham số, policy dữ liệu
    D-->>S: Không có hàng của tenant B
    S-->>E: 404 hoặc phản hồi từ chối theo chính sách
    E-->>U: Không trả hóa đơn B
```

**Nếu edge thất bại:** ví dụ một rule WAF không nhận ra mẫu request lạ, service vẫn phải kiểm tra ngữ cảnh tenant và quyền. Rate limiting thất bại không có nghĩa mọi request được xem dữ liệu.

**Nếu service mắc lỗi:** ví dụ một handler truy vấn thiếu điều kiện tenant, giới hạn quyền DB hoặc RLS *được cấu hình đúng* có thể hạn chế tác động. Tuy nhiên, nếu DB credential có quyền vượt policy thì lớp dữ liệu không còn là rào cản hữu hiệu.

**Nếu data bị sai cấu hình:** ví dụ DB role đọc được quá nhiều hàng, các kiểm tra quyền ở service vẫn chặn phần lớn luồng truy cập bình thường. Nhưng một lỗ hổng service hoặc kết nối DB trực tiếp có thể làm lộ dữ liệu; cần sửa quyền ở data thay vì coi kiểm tra ứng dụng đã đủ.

**Nếu cùng một giả định sai đi qua mọi lớp:** ví dụ cả edge, service và RLS tin cùng một `tenantId` do client gửi, toàn bộ cấu trúc có thể sụp đổ. Phòng vệ chiều sâu đòi hỏi kiểm soát **nguồn của quyết định**, chứ không chỉ kiểm tra lặp lại một chuỗi giá trị.

## 6. Lập ma trận đe dọa và kiểm soát

Ma trận sau giúp nhóm xác định nơi chặn trước, nơi thực thi chính sách và nơi giới hạn thiệt hại:

| Đe dọa hoặc sai sót | Edge | Service | Data |
| --- | --- | --- | --- |
| Brute force và request dồn dập | Quota, rate limit, WAF/CDN phù hợp | Khóa theo ngữ cảnh, giới hạn công việc, bảo vệ thao tác nhạy cảm | Giới hạn kết nối/tài nguyên; chống quá tải và phục hồi |
| Token giả, hết hạn hoặc sai audience | Xác minh theo thiết kế gateway, loại bỏ sớm request không hợp lệ | Xác thực nguồn danh tính và token/claims khi cần | Không cấp quyền DB chỉ vì request có token |
| Truy cập chéo tenant | Hạn chế request bất thường; thường không đủ ngữ cảnh quyết định | Phân quyền theo actor, tài nguyên và tenant | Phạm vi truy vấn, role tối thiểu, RLS nếu phù hợp |
| SQL injection | WAF phát hiện một số mẫu đã biết | Validation và API truy vấn tham số hóa | Quyền DB tối thiểu, phân tách dữ liệu và kiểm toán |
| Lạm dụng endpoint quản trị | Chỉ mở endpoint/mạng khi cần | Kiểm tra vai trò và quyền chính xác từng hành động | Tài khoản dịch vụ không có quyền quản trị dư thừa |
| Lộ dữ liệu nhạy cảm qua response | Giới hạn kích thước, cache policy tại edge | Chọn field được phép, ẩn bí mật, kiểm tra quyền | Phân quyền hàng/cột phù hợp, bảo vệ dữ liệu gốc và bản sao |
| Một service bị chiếm quyền | Network policy và giới hạn đường vào | Danh tính dịch vụ riêng, quyền gọi API giới hạn | Credential và quyền storage/DB theo chức năng |
| Xóa nhầm hoặc mã độc phá hủy dữ liệu | Giới hạn lưu lượng, khóa một số thao tác bất thường | Quyền xóa, workflow phê duyệt, xác nhận phạm vi | Backup bất biến theo nhu cầu, audit, kiểm tra khôi phục |

Một ô trống không có nghĩa không có bảo vệ; nó có thể cho biết lớp đó **không phù hợp** để ra quyết định cụ thể. Chẳng hạn, edge khó xác định quy tắc phê duyệt hóa đơn dựa trên số tiền và vai trò của người duyệt. Đặt trách nhiệm đúng lớp giúp hệ thống dễ hiểu và ít cấu hình “có vẻ an toàn” nhưng thực tế không hiệu quả.

## 7. Ranh giới dễ bị quên: cache, queue, storage và tác vụ nền

Trong nhiều hệ thống hiện đại, dữ liệu không chỉ đi theo đường `client → gateway → API → database`.

### Cache và CDN

Nếu API trả hóa đơn riêng tư nhưng cấu hình HTTP cache hoặc CDN công khai, nội dung có thể bị phục vụ lại cho người không có quyền, kể cả khi service kiểm tra phân quyền đúng ở request ban đầu. Cần quy định chính sách cache theo độ nhạy dữ liệu; với dữ liệu cá nhân, thường cần `Cache-Control: private` hoặc `no-store` tùy mục tiêu và khả năng cache an toàn. Phải kiểm tra cache key có chứa ngữ cảnh phân quyền cần thiết nếu cho phép cache có kiểm soát.

### Queue và background worker

Worker xử lý thông điệp không đi qua gateway, nên phải tự xác định nguồn và quyền thực hiện thao tác. Không tin `tenantId` hoặc `isAdmin` lấy trực tiếp từ payload hàng đợi nếu không có nguồn đáng tin và quy tắc ủy quyền phù hợp. Quyền database của worker cần giới hạn theo nhiệm vụ; trường hợp xử lý lại thông điệp cũng cần bảo vệ khỏi tác dụng phụ lặp ngoài ý muốn.

### Object storage và URL tải tạm

Một API có thể kiểm tra quyền đúng trước khi tạo URL tải object, nhưng nếu bucket công khai hoặc URL quá dài hạn, dữ liệu vẫn có thể lộ sau khi người dùng bị thu hồi quyền. Cần quyết định phạm vi token, thời hạn, quyền bucket và điều kiện thu hồi. URL có chữ ký dạng bearer cần được bảo vệ khỏi log, referrer hoặc chia sẻ ngoài ý muốn.

### Bản sao, backup và hệ thống phân tích

Một bản sao dữ liệu không được bảo vệ đúng sẽ khiến quyền ở DB nguồn mất ý nghĩa thực tế. Khi thiết kế luồng xuất dữ liệu, cần xác định quyền truy cập ở kho nhận, thời gian lưu, mã hóa, chủ sở hữu và quy trình xóa. Các khóa, secret và tài khoản phục vụ backup/restore cũng là bề mặt tấn công đáng quan tâm.

## 8. Thiết kế phản ứng khi lỗi: không tự động nới quyền

Một lớp bảo vệ bị lỗi tạo ra quyết định quan trọng: **tiếp tục xử lý để giữ tính sẵn sàng hay từ chối để bảo vệ tài sản?** Câu trả lời không giống nhau cho mọi chức năng, nhưng các thao tác phụ thuộc vào việc xác minh quyền phải giữ bất biến: **không xác minh được thì không cấp quyền**.

| Tình huống lỗi | Hành vi cần thiết kế | Điều cần tránh |
| --- | --- | --- |
| Gateway không đọc được policy phân luồng bắt buộc | Từ chối hoặc trả lỗi theo chính sách; cảnh báo vận hành | Đưa mọi request đi thẳng vào service không bảo vệ |
| Service không liên hệ được thành phần phân quyền | Không thực hiện thao tác được bảo vệ khi không xác minh được quyền | `catch { return true; }` |
| Thiếu tenant context tại truy vấn | Từ chối / trả rỗng an toàn; ghi nhận lỗi đúng mức | Dùng truy vấn không giới hạn tenant |
| DB không kết nối được | Trả lỗi, giới hạn retry, bảo vệ tài nguyên | Bỏ bước kiểm tra quyền vì “DB đang chậm” |
| Hệ thống audit bắt buộc không ghi được | Nếu audit là điều kiện của hành động, từ chối hoặc dùng cơ chế bền vững đã thiết kế | Thực hiện thao tác nhạy cảm mà không còn khả năng truy vết bắt buộc |
| Một lớp lọc mạng/WAF lỗi | Dùng phương án dự phòng theo chính sách và đánh giá tác động sẵn có | Coi tất cả các lớp khác cũng có thể bỏ qua |

Chẳng hạn, một website công khai có thể có trang tĩnh đã cache để duy trì khả dụng khi backend lỗi, nhưng API quản trị thay đổi quyền người dùng không nên tự cho phép chỉ để tránh lỗi `503`. **Fail securely** cần được mô tả theo từng thao tác và tài sản trước khi vận hành, để người xử lý sự cố không phải tự đoán.

## 9. Đánh giá quyết định kiến trúc: chi phí, trùng lặp và tính độc lập

Thêm một biện pháp luôn có chi phí về độ trễ, vận hành, cấu hình, kiểm thử hoặc trải nghiệm người dùng. Mục tiêu không phải áp dụng mọi kiểm soát có thể có, mà là chọn các lớp có **đóng góp khác biệt** và bảo vệ đúng rủi ro quan trọng.

### Ví dụ so sánh hai thiết kế

**Phương án A — dồn trách nhiệm vào gateway:**

- Gateway xác thực token và gắn `X-Tenant-ID` vào request.
- Service tin mọi header và truy vấn DB bằng tài khoản toàn quyền.
- Không có kiểm tra quyền theo hóa đơn hay giới hạn tenant ở dữ liệu.

Phương án này có ít bước xử lý trong service, nhưng chỉ cần header bị giả mạo hoặc một đường gọi service bỏ qua gateway thì khả năng truy cập chéo tenant tăng mạnh.

**Phương án B — phân tách trách nhiệm theo lớp:**

- Edge xác thực/giới hạn lưu lượng, bảo vệ đường truyền và ngăn truy cập trực tiếp không cần thiết.
- Service chỉ chấp nhận danh tính từ cơ chế đáng tin, kiểm tra quyền theo hành động/tài nguyên và chọn phạm vi truy vấn.
- Data giới hạn quyền của tài khoản service, áp dụng chính sách theo tenant khi phù hợp, bảo vệ bản sao/backup.

Phương án B tăng số kiểm soát và việc kiểm thử nhưng giảm phụ thuộc vào một nơi ra quyết định. Phần kiểm tra nghiệp vụ vẫn cần làm đúng; lớp data giúp giảm hậu quả cho một số lỗi triển khai.

### Các câu hỏi khi lập ADR (Architecture Decision Record)

1. **Tài sản và rủi ro:** dữ liệu nào cần bảo vệ; tình huống tấn công hoặc sai sót nào đáng quan tâm?
2. **Biên tin cậy:** dữ liệu/danh tính đi qua edge, service, data ở đâu; có đường nào bỏ qua từng lớp?
3. **Trách nhiệm chính:** lớp nào sở hữu quyết định cho phép/từ chối; lớp khác giới hạn hậu quả bằng cách nào?
4. **Tính độc lập:** lớp bảo vệ thứ hai có dựa vào cùng giả định, cùng credential quá rộng hoặc cùng nguồn dữ liệu không đáng tin?
5. **Đặc quyền tối thiểu và mặc định:** khi tạo mới, bị lỗi, thiếu cấu hình hoặc triển khai ở môi trường khác, trạng thái được bảo vệ ra sao?
6. **Chi phí và tác động:** độ trễ, khó khăn vận hành, khả năng quan sát, false positive, cập nhật chính sách và trải nghiệm người dùng thay đổi thế nào?
7. **Bằng chứng:** kiểm thử nào chứng minh lớp chính hoạt động và lớp khác vẫn giới hạn rủi ro khi lớp chính mắc lỗi?

Những câu hỏi này nên được trả lời khi thiết kế chức năng mới, kết nối dịch vụ mới hoặc thay đổi quyền DB, thay vì đợi tới khi kiểm toán tìm thấy lỗ hổng.

## 10. Kiểm thử từng lớp và kiểm thử khả năng chịu lỗi chéo lớp

Chỉ thử tuyến request “hợp lệ và trả `200`” chưa chứng minh phòng vệ chiều sâu. Cần thử cả trường hợp **một lớp bảo vệ mất hiệu lực có kiểm soát** trong môi trường thử nghiệm an toàn.

### Ma trận kiểm thử tối thiểu cho API hóa đơn

| Phép thử | Edge | Service | Data | Kết quả kỳ vọng |
| --- | --- | --- | --- | --- |
| Request thiếu token | Loại bỏ sớm nếu gateway chịu trách nhiệm xác thực | Không cho thao tác khi thiếu danh tính | Không phát sinh truy vấn có quyền rộng | Không trả hóa đơn |
| Token đúng, hóa đơn tenant khác | Có thể cho vào tuyến xử lý | Từ chối quyền theo tài nguyên | Truy vấn bị ràng buộc tenant | Không trả nội dung hóa đơn khác tenant |
| Header `X-Tenant-ID` bị giả mạo | Gỡ/ghi đè header không đáng tin | Bỏ qua header hoặc xác minh lại từ danh tính | Không dùng context tùy ý | Không vượt phạm vi tenant |
| Service truy vấn thiếu điều kiện tenant trong test riêng | Không liên quan trực tiếp | Test phát hiện đường lỗi | RLS/role nếu được thiết kế có thể hạn chế hàng trả về | Không đọc dữ liệu tenant khác trong phạm vi policy |
| Gọi trực tiếp service bỏ qua gateway | Network policy ngăn nếu không cần | Yêu cầu xác thực peer và quyền | Quyền DB giới hạn | Không coi caller nội bộ là toàn quyền |
| Dịch vụ phân quyền timeout | Request đến service | Từ chối thao tác cần quyền | Không phát sinh ghi hoặc truy vấn vượt quyền | Không tự allow |
| Token/link tải tệp hết hạn | Có thể chặn tại edge nếu có metadata | Kiểm tra hiệu lực/scope khi cần | Storage không phục vụ tài nguyên công khai trái phép | Từ chối tải |
| Tài khoản service chỉ cần `SELECT` thử xóa dữ liệu | Không liên quan | Handler có thể bị lỗi | DB từ chối `DELETE` | Không xóa được dữ liệu |
| Cache/CDN bị cấu hình sai phạm vi | Test policy cache | Không tạo nội dung được cache công khai sai cách | Bản gốc vẫn bảo vệ | Dữ liệu riêng tư không bị trả chéo người dùng |

Tùy hệ thống, một lớp có thể không tồn tại hoặc không hỗ trợ kiểm soát được liệt kê; cần thay bằng kiểm tra tương ứng. Mục tiêu của ma trận là chứng minh **bất biến từ đầu vào đến nơi lưu dữ liệu**, không phải cố gắn mọi biện pháp cho mọi ô.

### Kiểm thử sai sót có kiểm soát

Trong môi trường thử nghiệm cô lập, có thể mô phỏng:

- Tắt một rule WAF để xác minh service vẫn xử lý an toàn một request nguy hiểm đã được định nghĩa.
- Cho một test handler bỏ bộ lọc tenant ở repository; xác minh chính sách data vẫn giới hạn hàng theo tenant như thiết kế.
- Thử request phát ra từ internal worker không đi qua edge; xác minh danh tính và quyền ở service.
- Cho thành phần policy timeout; xác minh không có trạng thái, bản ghi hoặc quyền mới được cấp.
- Gửi tải đột biến phù hợp phạm vi thử nghiệm để đánh giá rate limit, giới hạn công việc và cách hệ thống suy giảm an toàn.

Không nên cố tình tắt lớp bảo vệ trên production chỉ để chứng minh cơ chế dự phòng. Những thử nghiệm có thể ảnh hưởng dữ liệu hoặc dịch vụ thật phải được giới hạn và lên kế hoạch theo quy trình vận hành.

## 11. Quan sát bảo mật và trách nhiệm vận hành

Các lớp bảo vệ cần phát ra tín hiệu đủ để phát hiện lỗi và điều tra sự cố mà không tiết lộ dữ liệu nhạy cảm.

- **Edge:** số request bị chặn, thay đổi tỉ lệ `4xx`/`5xx`, bị giới hạn quota, dấu hiệu lạm dụng và health của gateway.
- **Service:** sự kiện truy cập bị từ chối theo chính sách, hành động nhạy cảm, kết quả kiểm tra quyền, lỗi xác minh danh tính, request ID và latency.
- **Data:** truy vấn bị từ chối vì quyền, lỗi policy, truy cập bất thường, thay đổi quyền DB/IAM, truy cập backup và kết quả kiểm tra khôi phục.

Cần thống nhất cách **tương quan sự kiện** qua request ID hoặc trace ID an toàn, có thể liên hệ một request tại edge với quyết định quyền ở service và lỗi query ở data. Không ghi access token, session secret, mật khẩu hay toàn bộ nội dung hóa đơn vào log để “dễ debug”.

Một kiến trúc nhiều lớp cũng cần chủ sở hữu rõ ràng: đội nền tảng chịu trách nhiệm gateway và network policy; đội sản phẩm chịu trách nhiệm bất biến nghiệp vụ; đội dữ liệu hoặc nền tảng chịu trách nhiệm role, policy và backup. Trách nhiệm phối hợp không làm mất yêu cầu kiểm tra xuyên lớp.

## 12. Các ngộ nhận thường gặp

**“Có WAF nên API không cần kiểm tra input.”** WAF nhận diện được một số mẫu khai thác nhưng không hiểu hết ngữ nghĩa và logic của ứng dụng. Service cần validation, truy vấn tham số và kiểm soát quyền phù hợp.

**“Đã xác thực ở edge thì service có thể tin request.”** Xác thực danh tính khác với phân quyền theo tài nguyên. Đường nội bộ hoặc header bị giả mạo có thể bỏ qua giả định này.

**“Mạng nội bộ là vùng đáng tin.”** Service khác, job nền và công cụ quản trị có thể bị lỗi hoặc bị chiếm quyền. Thiết kế phải xác thực caller và cấp đúng quyền cần thiết.

**“Dữ liệu được mã hóa nên không thể bị lộ.”** Một truy vấn hợp lệ với credential quá rộng vẫn đọc được dữ liệu đã giải mã. Mã hóa và phân quyền bảo vệ những rủi ro khác nhau.

**“Có ba lần kiểm tra giống nhau là ba lớp độc lập.”** Nếu cả ba đều tin cùng một claim sai hoặc một credential chung, một điểm lỗi có thể phá vỡ tất cả. Cần phân biệt nguồn tin cậy và loại rủi ro mỗi lớp xử lý.

**“RLS là đủ để khỏi cần authorization tại service.”** RLS có thể giới hạn hàng theo ngữ cảnh được cung cấp, nhưng không tự biểu diễn mọi quyền nghiệp vụ; việc dùng role bypass, quản trị hoặc truyền sai context cũng có thể làm vô hiệu kiểm soát.

**“Fail securely nghĩa là tắt mọi dịch vụ khi có lỗi.”** Hệ thống cần phân biệt chức năng công khai, thao tác đọc nhạy cảm và thao tác thay đổi quyền. Đối với bước bắt buộc xác minh quyền, không thể tự cấp phép khi lỗi; những chức năng khác có thể thiết kế suy giảm an toàn phù hợp.

## 13. Tự luyện qua quyết định kiến trúc

### Tình huống A — Gateway đã kiểm tra JWT

API `POST /invoices/:id/approve` đi qua gateway xác minh token. Developer đề xuất bỏ kiểm tra quyền trong service vì “gateway đã xác thực”.

*Định hướng:* giải thích sự khác biệt giữa xác thực và phân quyền. Gateway thường không biết quyền duyệt hóa đơn cụ thể, giới hạn số tiền hoặc trạng thái hóa đơn. Service cần kiểm tra actor, hành động và tài nguyên; database dùng credential giới hạn.

### Tình huống B — Truy vấn thiếu tenant

Trong một thử nghiệm, API đọc hóa đơn có bug tạo truy vấn `SELECT * FROM invoices WHERE id = $1`. DB dùng role toàn quyền và không có policy tenant.

*Định hướng:* service cần sửa truy vấn và kiểm thử quyền theo tenant. Ở cấp data, xem xét role riêng, RLS đúng với transaction context nếu phù hợp, và đảm bảo không có đường bypass; thử từ nhiều tenant và cả tài khoản vận hành.

### Tình huống C — Service nội bộ được xem là an toàn

Một worker gửi sự kiện `export_all_invoices` vào queue. Dịch vụ xử lý nhận tenant ID trong message và xuất toàn bộ bản ghi mà không xác minh nguồn, quyền hay phạm vi.

*Định hướng:* đây là đường không qua edge; cần danh tính và quyền cho producer/worker, schema thông điệp, chính sách tenant và giới hạn quyền dữ liệu. Kết quả xuất phải có storage và vòng đời bảo vệ tương ứng.

### Tình huống D — Phân quyền đúng nhưng CDN trả dữ liệu chéo

API riêng tư đã kiểm tra quyền nhưng CDN cache response với cache key chỉ gồm URL `/reports/summary`, không chứa ngữ cảnh quyền.

*Định hướng:* dữ liệu đã vượt một ranh giới tin cậy khác tại cache; cần chọn chính sách cache phù hợp với dữ liệu riêng tư và xác minh rằng không người dùng nào nhận lại dữ liệu của người khác. Kiểm thử full path từ edge đến response thực tế.

### Tình huống E — DB mất kết nối khi duyệt giao dịch

Để giảm lỗi vận hành, developer thêm fallback bỏ qua bước kiểm tra quyền khi policy store không phản hồi.

*Định hướng:* với hành động nhạy cảm, thiếu khả năng xác minh quyền phải dẫn đến từ chối; cần xử lý `503`/retry hợp lý, đảm bảo không có tác dụng phụ và thiết kế độ sẵn sàng của policy store phù hợp.

## 14. Checklist trước khi triển khai

1. Đã nhận diện tài sản, chủ thể, luồng dữ liệu và **từng ranh giới tin cậy** giữa Internet, edge, service, data và các đường phụ chưa?
2. Edge có kiểm soát kênh truyền, endpoint công khai, tài nguyên, quota và header đáng tin theo đúng nhu cầu không?
3. Service có kiểm tra danh tính, hành động, tài nguyên, tenant và trạng thái nghiệp vụ tại đúng điểm thực thi không?
4. Danh tính service-to-service, worker và công cụ vận hành có quyền tối thiểu và được xác minh độc lập không?
5. Data có giới hạn role/IAM, truy vấn, phạm vi tenant, quyền object storage, backup và đường truy cập của bản sao không?
6. Nếu edge, policy service hoặc data layer gặp lỗi, các chức năng cần xác minh quyền có **từ chối an toàn** không?
7. Có kết nối trực tiếp nào có thể **bỏ qua** gateway, middleware, policy, DB role hoặc cache policy không?
8. Các lớp có tránh phụ thuộc cùng một nguồn dữ liệu không đáng tin hoặc cùng tài khoản quá rộng không?
9. Đã có test cho sai token, sai tenant, quyền khác nhau, lỗi phụ thuộc, cache, queue và giới hạn quyền DB chưa?
10. Có đủ log, chỉ số và chủ sở hữu để phát hiện sai cấu hình và khôi phục an toàn mà không ghi lộ dữ liệu nhạy cảm không?

## Ghi nhớ

- **Edge** là nơi giảm tải và lọc lưu lượng từ bên ngoài; **service** quyết định tính hợp lệ của hành động nghiệp vụ; **data** giới hạn truy xuất và bảo vệ nội dung ở nguồn và các bản sao.
- **Defense in depth** là các lớp có chức năng bổ sung và kiểm soát độc lập ở mức hợp lý; không phải số lượng công cụ hoặc số lần kiểm tra cùng một header.
- Quyền theo tài nguyên phải được kiểm tra tại nơi có đủ ngữ cảnh; đừng nhầm **xác thực** với **phân quyền**, hoặc **mã hóa** với **giới hạn quyền đọc**.
- Một lớp bảo vệ bị bỏ qua hoặc lỗi vẫn không được dẫn đến cấp quyền ngoài ý muốn; áp dụng **mặc định an toàn, đặc quyền tối thiểu và fail securely** trên cả ba lớp.
- Luôn xét **cache, queue, background job, object storage, backup, replica và đường quản trị**, vì chúng có thể tạo lối đi ngoài mô hình HTTP thông thường.

Khi review một API mới, hãy hỏi: **“Nếu một request vượt qua edge, nếu một handler mắc lỗi phân quyền, và nếu một tài khoản dịch vụ bị lạm dụng, những giới hạn nào vẫn ngăn dữ liệu vượt khỏi phạm vi được phép?”** Trả lời được bằng thiết kế và bằng chứng kiểm thử cụ thể là bước quan trọng để xây dựng phòng vệ chiều sâu thực chất.
