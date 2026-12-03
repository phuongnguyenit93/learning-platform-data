# Đưa bảo mật vào quyết định kiến trúc

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chuyển yêu cầu bảo mật thành các quyết định kiến trúc có thể kiểm chứng, thay vì chỉ bổ sung kiểm soát khi triển khai xong.
2. Đọc sơ đồ hệ thống để nhận diện tài sản cần bảo vệ, luồng dữ liệu, ranh giới tin cậy và những giả định có thể bị khai thác.
3. Áp dụng **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **giảm bề mặt tấn công** và **xử lý lỗi theo hướng an toàn** vào lựa chọn kiến trúc cụ thể.
4. Ghi lại lý do lựa chọn, phương án thay thế, rủi ro còn lại và bằng chứng cần kiểm tra trước khi triển khai.

## 1. Vì sao bảo mật phải tham gia từ lúc thiết kế?

**Security by design** là cách xây dựng hệ thống trong đó yêu cầu bảo mật ảnh hưởng trực tiếp đến cấu trúc, luồng dữ liệu, quyền hạn và cách các thành phần tương tác ngay từ đầu. Bảo mật trở thành một thuộc tính của kiến trúc, không phụ thuộc hoàn toàn vào việc thêm công cụ kiểm tra hay cấu hình ở cuối dự án.

Hãy xét hệ thống bán hàng cho nhiều doanh nghiệp (**multi-tenant**). Ở bản thiết kế ban đầu, API nhận `tenantId` từ URL rồi truy vấn đơn hàng tương ứng:

```http
GET /api/tenants/tenant-b/orders/order-123
Authorization: Bearer <access-token-of-tenant-a>
```

Nếu hệ thống chỉ kiểm tra người gọi đã đăng nhập, một người dùng của doanh nghiệp A có thể yêu cầu dữ liệu của doanh nghiệp B. Đây là lỗi **kiểm soát truy cập theo đối tượng** (Broken Object Level Authorization / IDOR), xuất phát từ giả định kiến trúc: “người gọi sẽ chỉ yêu cầu tenant của mình”. Một bộ quét lỗ hổng hoặc lớp xác thực đặt tại cổng API không tự sửa được giả định đó.

Thiết kế an toàn hơn phải trả lời ngay từ đầu:

- Tenant được xác định từ nguồn nào đáng tin cậy? Máy chủ xác minh tenant mà người dùng được phép truy cập ra sao?
- Thành phần nào quyết định quyền xem từng đơn hàng, kể cả khi lời gọi đến từ mạng nội bộ?
- Truy vấn cơ sở dữ liệu, bộ nhớ đệm, sự kiện và tệp xuất báo cáo có cùng thực thi ranh giới tenant không?
- Khi không lấy được thông tin quyền, hệ thống từ chối hay vẫn trả dữ liệu?
- Có cách nào kiểm tra được các quyết định trên trước khi hệ thống phục vụ dữ liệu thật?

Các câu hỏi này chi phối lựa chọn về API, mô hình định danh, thiết kế dữ liệu, hạ tầng chạy dịch vụ và xử lý lỗi. Sửa chúng sau khi đã hoàn thành toàn bộ ứng dụng thường khó hơn nhiều so với đưa ràng buộc vào kiến trúc từ đầu.

### Ba lớp cần phân biệt

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| **Mục tiêu bảo mật** | Cần bảo vệ điều gì? | Người dùng tenant A không được đọc đơn hàng tenant B. |
| **Quyết định kiến trúc** | Hệ thống sẽ bảo vệ bằng cấu trúc và ranh giới nào? | Xác thực danh tính, phân quyền theo tài nguyên tại dịch vụ; dùng chính sách cô lập tenant ở tầng dữ liệu. |
| **Cơ chế và bằng chứng** | Thi hành và xác nhận quyết định như thế nào? | Bộ kiểm tra quyền, chính sách RLS, kiểm thử truy cập chéo tenant, nhật ký truy cập. |

Một cơ chế như TLS, WAF hay quét mã nguồn có ích, nhưng không thay thế được mục tiêu và quyết định kiến trúc rõ ràng.

## 2. Bắt đầu từ tài sản, luồng dữ liệu và ranh giới tin cậy

Trước khi chọn công nghệ, cần phác họa **điều gì cần bảo vệ** và **dữ liệu đi qua đâu**. Một nhóm kiến trúc tối thiểu nên liệt kê:

- **Tài sản:** dữ liệu khách hàng, đơn hàng, thông tin đăng nhập, khóa ký, nhật ký kiểm toán, khả năng hoạt động của dịch vụ.
- **Chủ thể:** khách hàng, nhân viên hỗ trợ, dịch vụ nền, đối tác tích hợp, quản trị viên; mỗi chủ thể có quyền và mức độ tin cậy khác nhau.
- **Điểm vào:** API công khai, webhook, giao diện quản trị, hàng đợi, job chạy theo lịch, điểm tải tệp.
- **Luồng dữ liệu:** ai gửi dữ liệu gì, qua giao thức nào, đến thành phần nào, và bên nhận dựa vào những bảo đảm gì.
- **Ranh giới tin cậy (trust boundary):** nơi dữ liệu hoặc yêu cầu chuyển từ miền có giả định tin cậy này sang miền khác và cần được kiểm tra lại.

Ví dụ kiến trúc đơn giản:

```mermaid
flowchart LR
    C["Trình duyệt / ứng dụng khách"] -->|"HTTPS"| G["API Gateway"]
    P["Đối tác bên ngoài"] -->|"Webhook HTTPS"| G
    subgraph APP["Miền ứng dụng"]
        G --> A["Order API"]
        A --> DB[("CSDL đơn hàng")]
        A --> Q[("Hàng đợi")]
        Q --> W["Worker"]
        W --> O[("Kho tệp riêng tư")]
    end
    A -->|"Xác minh định danh / khóa công khai"| I["Identity Provider"]
```

Sơ đồ trên có một số ranh giới cần đặt câu hỏi:

1. **Internet → API Gateway:** dữ liệu và token đến từ bên ngoài đều phải được xem là đầu vào chưa tin cậy. Cần giới hạn giao thức, kích thước yêu cầu, tốc độ và điểm vào.
2. **Gateway → Order API:** việc yêu cầu đã đi qua gateway không tự chứng minh nó được phép thao tác trên *đơn hàng cụ thể*. Dịch vụ vẫn cần ràng buộc danh tính, hành động và tài nguyên.
3. **Order API → CSDL:** danh tính kết nối CSDL là danh tính dịch vụ; nó không đồng nghĩa với quyền truy cập dữ liệu của người dùng cuối. Phải có cơ chế gắn phạm vi tenant vào truy vấn hoặc chính sách dữ liệu.
4. **API → hàng đợi → Worker:** thông điệp có thể bị trễ, phát lại hoặc chứa trường do người gửi kiểm soát. Worker phải xác minh cấu trúc, ngữ cảnh quyền và tính hợp lệ của tác vụ trước khi gây tác động.
5. **Ứng dụng → nhà cung cấp định danh / kho tệp:** đó là những vùng tài nguyên có quyền riêng, đường truy cập riêng và cách thất bại riêng; quyền của từng thành phần phải được giới hạn.

**Ranh giới tin cậy không nhất thiết trùng với subnet, container hay VPC.** Hai dịch vụ trên cùng mạng nội bộ vẫn có quyền khác nhau. Một yêu cầu hợp lệ về cú pháp cũng không mặc nhiên hợp lệ về danh tính hoặc quyền.

### Biến sơ đồ thành câu hỏi về mối đe dọa

Không cần đợi một buổi threat modeling đầy đủ mới có thể rà soát thiết kế. Với mỗi luồng vượt ranh giới, hỏi:

| Câu hỏi | Ví dụ rủi ro | Hướng xử lý ở cấp kiến trúc |
|---|---|---|
| Có thể giả mạo người gửi không? | Đối tác gửi webhook giả. | Xác minh chữ ký hoặc cơ chế xác thực phù hợp ở điểm nhận. |
| Có thể đọc hoặc sửa dữ liệu khi truyền không? | Lộ token trên đường mạng. | TLS đúng cấu hình; xác thực danh tính đầu cuối khi cần. |
| Có thể vượt phạm vi quyền không? | Tenant A đọc tài nguyên tenant B. | Phân quyền trên tài nguyên và cô lập phạm vi dữ liệu. |
| Có thể phát lại yêu cầu không? | Webhook thanh toán được xử lý hai lần. | Kiểm tra thời hạn/chống phát lại và xử lý idempotent. |
| Một thành phần bị chiếm quyền sẽ ảnh hưởng đến đâu? | Worker truy cập mọi bí mật sản xuất. | Danh tính và quyền riêng cho từng workload; cô lập mạng và dữ liệu. |
| Thành phần phụ thuộc bị lỗi thì sao? | Hệ thống phân quyền không phản hồi. | Xác định chế độ lỗi an toàn và giới hạn những thao tác vẫn được phép. |

Phần quan trọng nhất là liên kết được **giả định → cách giả định có thể sai → quyết định kiểm soát → phép kiểm chứng**.

## 3. Chuyển nguyên tắc bảo mật thành quyết định kiến trúc

Nguyên tắc tốt chỉ có giá trị khi thay đổi được thiết kế. Với từng nguyên tắc dưới đây, hãy chú ý quyết định thực tế, mức đánh đổi và dấu hiệu cho thấy việc áp dụng là chưa đủ.

### 3.1. Đặc quyền tối thiểu (least privilege)

Mỗi người dùng và thành phần chỉ nên có những quyền cần thiết, trong phạm vi và thời gian cần thiết.

**Quyết định:** Order API chỉ có quyền đọc/ghi những bảng cần cho nghiệp vụ; worker xuất báo cáo chỉ đọc dữ liệu được cấp và ghi vào một vùng lưu trữ xác định. Tài khoản ứng dụng không dùng vai trò quản trị CSDL; quyền sửa cấu hình production tách khỏi quyền đọc log.

**Đánh đổi:** nhiều danh tính dịch vụ và chính sách quyền hơn làm tăng chi phí quản trị. Đổi lại, khi một worker hoặc khóa truy cập bị lộ, phạm vi thiệt hại nhỏ hơn.

**Dấu hiệu thiết kế yếu:** mọi microservice dùng một tài khoản CSDL; mọi workload dùng chung một khóa cloud có quyền `*`; API nội bộ nhận `role=admin` do client truyền lên.

### 3.2. Mặc định an toàn (secure by default / deny by default)

Khi chưa có cấu hình, bằng chứng định danh hoặc quyền hợp lệ, hệ thống phải ở trạng thái hạn chế truy cập.

**Quyết định:** endpoint mới mặc định cần xác thực và phân quyền; kho tệp mới tạo ở chế độ private; network policy mặc định chặn kết nối không khai báo; không có tenant được xác minh thì truy vấn trả về không có dữ liệu hoặc bị từ chối.

**Đánh đổi:** lập trình viên phải khai báo ngoại lệ có chủ đích cho health check hoặc tài nguyên công khai. Điều này giúp kiểm soát những điểm mở mới.

**Dấu hiệu thiết kế yếu:** viết API theo kiểu “mở hết rồi thêm danh sách endpoint cần bảo vệ”, hoặc xem sự vắng mặt của quyền là “không có hạn chế”.

### 3.3. Phòng vệ chiều sâu (defense in depth)

Một rào chắn có thể sai cấu hình hoặc bị vượt qua. Các lớp kiểm soát độc lập phải hạn chế tác động khi điều đó xảy ra.

**Quyết định:** gateway giới hạn và xác thực yêu cầu; Order API phân quyền từng thao tác; CSDL có chính sách cô lập tenant; dữ liệu nhạy cảm được mã hóa phù hợp; nhật ký kiểm toán giúp phát hiện sai lệch. Các lớp cần kiểm soát những dạng lỗi khác nhau thay vì chỉ sao chép cùng một giả định.

**Đánh đổi:** nhiều lớp làm tăng độ phức tạp và chi phí vận hành. Phải quy định nguồn chân lý cho danh tính và chính sách để tránh các lớp mâu thuẫn.

**Dấu hiệu thiết kế yếu:** tin rằng WAF, VPN hoặc “chạy trong VPC” đủ để dịch vụ bỏ qua kiểm tra quyền.

### 3.4. Giảm bề mặt tấn công (minimize attack surface)

Mỗi cổng mạng, API, đặc quyền, dạng tệp đầu vào hoặc cơ chế tích hợp đều tạo ra điểm có thể bị lạm dụng.

**Quyết định:** chỉ public gateway; giao diện quản trị đi qua kênh truy cập riêng; tắt endpoint debug ở production; worker không nhận kết nối inbound; chỉ cho phép các đích egress cần thiết; giới hạn loại tệp, dung lượng và chức năng upload.

**Đánh đổi:** một số tiện ích vận hành trở nên kém thuận tiện. Cần cơ chế vận hành thay thế có kiểm soát và lưu dấu.

**Dấu hiệu thiết kế yếu:** database hoặc trang quản trị mở ra Internet chỉ để “dễ truy cập khi cần”, rồi trông chờ mật khẩu mạnh.

### 3.5. Xử lý lỗi theo hướng an toàn (fail securely)

Lỗi kết nối, thiếu thuộc tính quyền, timeout hay dữ liệu bất thường không được làm hệ thống vô tình cấp quyền hoặc làm lộ thông tin.

**Quyết định:** thao tác đọc dữ liệu nhạy cảm hoặc thay đổi trạng thái chỉ thực hiện khi kiểm tra quyền thành công; nếu hệ thống quyền không phản hồi, trả lỗi phù hợp và không thực hiện thao tác. Thông báo lỗi đối ngoại không chứa SQL, token hay chi tiết hạ tầng.

**Đánh đổi:** từ chối khi không xác minh được quyền có thể giảm tính sẵn sàng. Có thể thiết kế bộ nhớ đệm quyết định quyền với thời hạn ngắn và chính sách thu hồi rõ ràng, hoặc cho phép một số chức năng công khai hoạt động suy giảm; không tự động cho phép thao tác nhạy cảm chỉ để giữ tỷ lệ thành công.

**Dấu hiệu thiết kế yếu:** `catch (error) { return true; }` trong hàm kiểm tra quyền, hoặc service dùng vai trò quản trị khi không tạo được kết nối bằng vai trò hạn chế.

## 4. Một quyết định xuyên suốt: cô lập dữ liệu giữa các tenant

Xét yêu cầu: **“Người dùng chỉ được đọc, sửa và xuất dữ liệu thuộc tenant mà họ được cấp quyền.”** Đây là ràng buộc quan trọng vì cùng một hệ thống phục vụ nhiều khách hàng.

### 4.1. Xác định nguồn tin cậy

Giả sử người dùng đăng nhập bằng OIDC. Dịch vụ cần xác thực token hợp lệ theo các điều kiện liên quan như chữ ký, nhà phát hành (`iss`), đối tượng sử dụng (`aud`), thời hạn (`exp`) và chính sách phiên áp dụng. Danh sách tenant hoặc vai trò phải đến từ nguồn có thẩm quyền, được đối chiếu theo chính sách hiện hành; không nhận nguyên trạng `tenantId` do người dùng tự khai làm bằng chứng cấp quyền.

Ví dụ, client có thể gửi `/tenants/123/orders/456` để định tuyến yêu cầu, nhưng server vẫn phải kiểm tra chủ thể có quyền với tenant `123` và tài nguyên `456`. Không được suy ra quyền chỉ vì URL hoặc token có định dạng đúng.

Luồng quyết định ở mức dịch vụ:

```mermaid
flowchart TD
    R["Yêu cầu đọc đơn hàng"] --> T{"Danh tính và phiên hợp lệ?"}
    T -- "Không" --> D["Từ chối"]
    T -- "Có" --> S{"Được phép truy cập tenant?"}
    S -- "Không / không xác định" --> D
    S -- "Có" --> O{"Được phép đọc đơn hàng cụ thể?"}
    O -- "Không / không xác định" --> D
    O -- "Có" --> Q["Truy vấn trong phạm vi tenant"]
    Q --> Z["Trả dữ liệu được phép"]
```

Việc “không tìm thấy” và “không được phép” có thể được ánh xạ thành phản hồi thống nhất như `404` để tránh xác nhận sự tồn tại của tài nguyên, tùy chính sách API. Nhưng hệ thống vẫn phải ghi nhận nguyên nhân nội bộ với log được kiểm soát truy cập.

### 4.2. So sánh phương án kiến trúc

| Phương án | Lợi ích | Rủi ro và chi phí | Khi nào cân nhắc |
|---|---|---|---|
| **A. Lọc tenant tại tầng ứng dụng** | Đơn giản, ít phụ thuộc tính năng CSDL. | Dễ bỏ sót điều kiện trong một truy vấn, job hoặc đường export. | Hệ thống nhỏ; có lớp truy vấn thống nhất và kiểm thử bắt buộc. |
| **B. Lọc ở ứng dụng + chính sách tại CSDL (ví dụ PostgreSQL RLS)** | Hai lớp độc lập hơn; hạn chế tác động nếu một truy vấn bỏ lọc. | Phải quản lý ngữ cảnh tenant theo transaction và tránh tài khoản có thể vượt RLS. | Ứng dụng nhiều tenant dùng chung bảng, mức độ rủi ro đáng kể. |
| **C. Tách CSDL theo tenant** | Tăng mức cô lập tài nguyên và quản trị theo tenant. | Tốn công provisioning, migration, backup, giám sát và chi phí vận hành. | Cần cô lập mạnh hoặc có ràng buộc pháp lý, vận hành riêng. |

Không có phương án đúng cho mọi hệ thống. Chọn dựa trên phân loại dữ liệu, mức ảnh hưởng nếu truy cập chéo tenant, nhu cầu mở rộng và khả năng vận hành.

### 4.3. Ví dụ minh họa: ứng dụng + Row-Level Security

Với PostgreSQL, một cơ chế bổ trợ là chính sách hàng (**Row-Level Security, RLS**) dựa trên ngữ cảnh tenant được ứng dụng xác minh:

```sql
-- Minh họa: bảng chứa nhiều tenant
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_orders ON orders
  USING (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
  )
  WITH CHECK (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
  );
```

Ứng dụng chỉ gán `app.tenant_id` từ ngữ cảnh đã **xác thực và phân quyền**, sau đó chạy truy vấn trong cùng transaction:

```sql
BEGIN;
-- $1 là tenant ID đã được server kiểm tra quyền trước đó.
SELECT set_config('app.tenant_id', $1, true);
SELECT id, amount_cents FROM orders WHERE id = $2;
COMMIT;
```

Đây là **mẫu minh họa**, chưa phải cấu hình triển khai đầy đủ. Các điều kiện kiến trúc bắt buộc gồm:

- Dùng vai trò CSDL ứng dụng bị giới hạn quyền, không có `BYPASSRLS`; tránh dùng superuser. Chủ sở hữu bảng và một số vai trò đặc quyền có thể có hành vi khác nếu không cấu hình đúng.
- `set_config(..., true)` đặt giá trị trong phạm vi transaction; quản lý connection pool để không vô tình dùng lại ngữ cảnh tenant giữa các yêu cầu.
- Nếu thiếu ngữ cảnh tenant, chính sách phải không trả dữ liệu; mọi đường truy cập như API, worker, export, job và migration phải được xem xét riêng.
- RLS bảo vệ phạm vi hàng theo chính sách đã khai báo; ứng dụng vẫn cần **phân quyền hành động và tài nguyên**, ví dụ ai được sửa, ai chỉ được xem. RLS không thay thế kiểm tra nghiệp vụ.
- Kiểm thử tài khoản ứng dụng thực tế, đặc biệt đường đọc/ghi nhiều tenant, câu truy vấn join, truy vấn chạy nền và trường hợp tenant không hợp lệ.

Điểm đáng học ở đây là quyết định kiến trúc tạo ra **hai điểm cưỡng chế quyền có mục đích khác nhau**: dịch vụ chịu trách nhiệm quyền nghiệp vụ, CSDL là lớp chặn bổ sung cho phạm vi dữ liệu.

## 5. Ghi nhận quyết định bằng Security Architecture Decision Record (ADR)

Một quyết định bảo mật cần được ghi lại để người triển khai và người rà soát biết **vì sao lựa chọn này tồn tại**, thay vì coi nó là chi tiết khó hiểu có thể đơn giản hóa sau này.

Ví dụ một ADR ngắn:

> **ADR-SEC-007 — Cô lập dữ liệu đơn hàng theo tenant**
>
> **Trạng thái:** Chấp thuận có điều kiện, rà soát trước release.
>
> **Bối cảnh:** Nhiều khách hàng dùng chung Order API và bảng `orders`. Truy cập chéo tenant có thể làm lộ dữ liệu kinh doanh.
>
> **Yêu cầu bảo mật:** Chỉ chủ thể được cấp quyền với tenant và đơn hàng tương ứng mới được đọc/sửa dữ liệu; lỗi xác minh quyền phải từ chối.
>
> **Phương án xét:** A — chỉ lọc ở ứng dụng; B — lọc ở ứng dụng kết hợp PostgreSQL RLS; C — tách CSDL theo tenant.
>
> **Quyết định:** Chọn B cho hệ thống hiện tại. Nguồn tenant phải được xác thực/phân quyền tại dịch vụ. Tài khoản CSDL không có quyền vượt RLS. Worker và tác vụ export dùng cơ chế cô lập tương đương.
>
> **Lý do và đánh đổi:** B thêm lớp ngăn chặn lỗi truy vấn với chi phí triển khai/vận hành thấp hơn C. Phải kiểm soát transaction, connection pool và kiểm thử chính sách.
>
> **Rủi ro còn lại:** Lỗi gán sai tenant ở lớp danh tính vẫn có thể dẫn đến truy cập sai; người có quyền CSDL đặc biệt cần quy trình riêng; dữ liệu đã đưa vào cache hoặc tệp xuất có thể nằm ngoài RLS.
>
> **Bằng chứng chấp nhận:** Kiểm thử API truy cập chéo tenant bị từ chối; truy vấn trực tiếp bằng vai trò ứng dụng không đọc/ghi được tenant khác; kiểm thử worker/export/cache; xác minh cấu hình vai trò và log kiểm toán.
>
> **Chủ sở hữu / thời điểm xem lại:** Nhóm sở hữu Order API; xem lại khi thêm kho dữ liệu, job xuất mới, thay đổi nền tảng CSDL hoặc mô hình tenant.

ADR không phải đơn xin miễn trừ trách nhiệm. Nó liên kết điều kiện chấp nhận, chủ sở hữu và những gì còn phải xác minh.

### Ma trận đánh giá nhanh khi có nhiều phương án

Có thể chấm mỗi phương án trên các tiêu chí dưới đây bằng nhận định định tính `Tốt / Trung bình / Yếu` và ghi lý do. Không nên cộng điểm máy móc rồi bỏ qua rủi ro nghiêm trọng.

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Giảm rủi ro | Phương án chặn được cách tấn công nào? Có đường đi vòng không? |
| Phạm vi thiệt hại | Nếu một thành phần bị chiếm quyền, dữ liệu và tác vụ nào có thể bị ảnh hưởng? |
| Hành vi khi lỗi | Khi token, hệ thống quyền, cache hoặc kết nối hỏng, hành động nào vẫn được phép? |
| Khả năng chứng minh | Có test, cấu hình, log hay phép quan sát nào xác minh ràng buộc? |
| Độ phức tạp vận hành | Ai cấp quyền, thu hồi, xoay khóa, nâng cấp và xử lý sự cố? |
| Hiệu năng và sẵn sàng | Thêm bao nhiêu độ trễ, điểm phụ thuộc và khả năng gây nghẽn? |
| Khả năng thay đổi | Thiết kế có dễ duy trì quy tắc khi thêm API, tenant, worker hoặc tích hợp không? |

Ví dụ: lựa chọn “dịch vụ tin hoàn toàn vào header `X-Tenant-Id`” có vẻ nhanh hơn, nhưng yếu ở khả năng chống giả mạo và phạm vi thiệt hại. Có thể chỉ xem xét header này nếu nguồn phát và đường truyền được xác thực, gateway loại bỏ header từ client, và dịch vụ có chính sách tin cậy rõ ràng. Ngay cả vậy, quyền trên tài nguyên vẫn phải được thực thi.

## 6. Quyết định về lỗi, tính sẵn sàng và phục hồi

“Fail secure” cần được mô tả theo **loại thao tác**, không phải khẩu hiệu “mọi lỗi đều dừng toàn hệ thống”.

| Tình huống | Hành vi cần thiết kế | Lý do |
|---|---|---|
| Không xác thực được token hoặc không xác định được quyền | Từ chối thao tác yêu cầu quyền; không thử quyền mặc định cao hơn. | Không biến thiếu thông tin thành cấp quyền. |
| Dịch vụ phân quyền bị timeout | Không thực hiện ghi/đọc dữ liệu nhạy cảm khi chưa có quyết định hợp lệ. Cân nhắc cache quyền có thời hạn nếu mô hình thu hồi cho phép. | Bảo toàn ranh giới quyền; đánh đổi có kiểm soát với tính sẵn sàng. |
| CSDL lỗi trong lúc tạo đơn | Transaction phải rollback; trả lỗi không chứa chi tiết nội bộ; retry phải tránh tạo hai đơn. | Không để trạng thái nửa chừng hoặc phát tán dữ liệu. |
| Hàng đợi không nhận được thông điệp | Xác định rõ giao dịch có thành công chưa; dùng outbox/biện pháp bảo đảm gửi lại nếu nghiệp vụ yêu cầu. | Tránh công bố thành công khi các bước quan trọng bị mất. |
| Hệ thống log kiểm toán lỗi | Định nghĩa trước thao tác nào phải dừng hoặc lưu đệm bền vững, theo yêu cầu kiểm toán và mức rủi ro. | Tránh mất bằng chứng ở thao tác bắt buộc kiểm toán; không áp một chính sách cho mọi log. |
| API gặp exception bất ngờ | Trả lỗi chung, theo dõi mã tương quan; giữ stack trace và dữ liệu nhạy cảm trong hệ thống quan sát có phân quyền. | Giảm lộ thông tin nhưng vẫn hỗ trợ điều tra. |

Ví dụ API phân quyền theo nguyên tắc từ chối mặc định:

```typescript
type Principal = {
  userId: string;
  allowedTenantIds: ReadonlySet<string>;
  permissions: ReadonlySet<string>;
};

function mayReadTenantOrders(
  principal: Principal | null,
  tenantId: string
): boolean {
  if (!principal || !tenantId) return false;

  return (
    principal.allowedTenantIds.has(tenantId) &&
    principal.permissions.has("orders:read")
  );
}
```

Điểm mấu chốt là `principal` phải được tạo từ cơ chế xác thực/phân quyền tin cậy; dữ liệu truyền từ client không được tự dựng thành `allowedTenantIds`. Hàm này mới kiểm tra quyền ở phạm vi tenant, **chưa đủ** cho trường hợp đơn hàng có thêm ràng buộc theo chủ sở hữu, trạng thái hoặc vai trò. Truy vấn và phản hồi vẫn cần cưỡng chế đúng phạm vi tài nguyên.

## 7. Đưa thiết kế bảo mật vào quy trình phát triển

### Trước khi chốt kiến trúc

1. **Ghi mục tiêu và giả định:** dữ liệu nào nhạy cảm, ai có quyền, ranh giới pháp lý/vận hành nào áp dụng, tác động khi bị lộ hoặc gián đoạn.
2. **Vẽ luồng dữ liệu và ranh giới tin cậy:** bao gồm công việc nền, đường quản trị, tích hợp ngoài, cache, object storage và đường export; không chỉ luồng API chính.
3. **Xác định kịch bản lạm dụng:** giả mạo danh tính, truy cập chéo tenant, nâng quyền, phát lại sự kiện, rò rỉ secret, gây cạn tài nguyên.
4. **Chọn điểm cưỡng chế kiểm soát:** ai xác thực, ai phân quyền, ai mã hóa, ai giới hạn tốc độ, ai ghi audit; phân định rõ trách nhiệm khi qua từng ranh giới.
5. **Đánh giá phương án và ghi ADR:** nêu lựa chọn, phương án bị loại, đánh đổi, rủi ro còn lại, chủ sở hữu và điều kiện chấp nhận.

### Trước khi triển khai

Đổi những điều kiện chấp nhận thành bằng chứng quan sát được:

| Yêu cầu | Cách kiểm chứng thiết kế và triển khai |
|---|---|
| Cấm truy cập chéo tenant | Test dùng hai danh tính tenant khác nhau, kiểm tra API, job, cache, báo cáo và RLS. |
| Quyền dịch vụ tối thiểu | Xem lại service account, quyền CSDL/cloud và thử thao tác ngoài phạm vi để xác nhận bị từ chối. |
| Không mở điểm vào không cần thiết | Kiểm tra route, ingress/egress policy, endpoint quản trị/debug và cấu hình kho tệp. |
| Lỗi quyền phải an toàn | Mô phỏng token sai, thiếu tenant, timeout hệ thống quyền và quyền bị thu hồi. |
| Dữ liệu và khóa được bảo vệ | Kiểm tra đường truyền, nơi lưu secret, quyền đọc secret, xoay khóa và chính sách lưu giữ. |
| Có thể điều tra sự cố | Xác minh sự kiện kiểm toán đủ ngữ cảnh, không ghi token/secret, có chính sách truy cập và lưu giữ. |

Những kiểm tra này có thể gồm review kiến trúc, kiểm thử tự động, thử nghiệm lỗi có kiểm soát và kiểm tra cấu hình thực tế. Một sơ đồ đúng trên giấy chưa chứng minh hệ thống đã thực thi đúng.

### Khi kiến trúc thay đổi

Phải xem lại ADR và ranh giới liên quan khi thêm endpoint public, dịch vụ nền, tích hợp bên thứ ba, quyền cloud, kho dữ liệu, chức năng xuất hoặc một mô hình tenant mới. Đặc biệt, **bản sao dữ liệu** trong cache, search index, sự kiện và tệp xuất có thể phá vỡ giả định an toàn ban đầu nếu không mang theo quy tắc truy cập tương ứng.

## 8. Những sai lầm thiết kế thường gặp

| Lối nghĩ dễ gặp | Vấn đề thực tế | Quyết định tốt hơn |
|---|---|---|
| “Đã có authentication nên API an toàn.” | Đăng nhập không quyết định quyền với tài nguyên cụ thể. | Thiết kế phân quyền theo hành động và đối tượng. |
| “Dịch vụ nội bộ tin nhau hoàn toàn.” | Một workload bị chiếm quyền có thể di chuyển ngang. | Danh tính, kết nối và quyền riêng cho từng dịch vụ. |
| “Dữ liệu đã mã hóa thì không thể bị lộ.” | Ứng dụng có quyền giải mã vẫn có thể trả dữ liệu sai người. | Kết hợp mã hóa, phân quyền và giới hạn dữ liệu. |
| “Cho phép tạm khi hệ thống quyền chập chờn.” | Sự cố phụ thuộc biến thành lỗ hổng cấp quyền. | Quy định chế độ lỗi an toàn cho từng thao tác. |
| “Chỉ cần kiểm soát ở API chính.” | Worker, export, batch, cache và webhook có thể tạo đường đi vòng. | Rà soát toàn bộ luồng dữ liệu và điểm vào. |
| “Thêm nhiều lớp kiểm soát luôn tốt hơn.” | Lớp chồng chéo, mâu thuẫn khó vận hành có thể gây cấu hình sai. | Mỗi lớp có mục tiêu rõ, trách nhiệm rõ, phép kiểm chứng rõ. |

## 9. Bài tập tình huống

**Tình huống:** Nhóm phát triển thêm chức năng “Xuất tất cả đơn hàng thành CSV”. Người dùng nhấn nút trong giao diện, Order API đưa một thông điệp gồm `tenantId`, `userId` và `exportAll=true` vào hàng đợi. Worker dùng tài khoản CSDL có quyền đọc tất cả tenant, tạo tệp CSV trên object storage và gửi một URL công khai qua email.

Hãy chỉ ra ít nhất bốn quyết định kiến trúc cần thay đổi trước khi phát hành. Đối chiếu với gợi ý sau:

1. **Xác định quyền tại điểm nhận yêu cầu:** API phải kiểm tra chủ thể có quyền xuất dữ liệu của tenant và phạm vi cụ thể; không tin `tenantId`/`exportAll` từ client như bằng chứng quyền.
2. **Ràng buộc quyền của job:** thông điệp lưu định danh job và ngữ cảnh được server cấp, có nguồn phát tin cậy và được worker xác minh. Nếu quyền có thể thay đổi trong lúc chờ, xác định khi nào cần kiểm tra lại trước khi xuất.
3. **Giới hạn truy vấn và quyền worker:** worker dùng tài khoản hạn chế; dữ liệu được truy vấn trong phạm vi tenant đã kiểm chứng. Tránh tài khoản đọc toàn hệ thống nếu không có nhu cầu chính đáng.
4. **Bảo vệ tệp xuất:** object storage ở chế độ private, giới hạn tenant/người nhận, thời hạn truy cập ngắn và cơ chế thu hồi/xóa theo chính sách; không gửi URL công khai tồn tại vô hạn.
5. **Kiểm toán và chống lạm dụng:** ghi ai yêu cầu, phạm vi, thời điểm và kết quả; đặt giới hạn số job, kích thước và thời gian lưu; tránh ghi dữ liệu nhạy cảm trong log.
6. **Quy định hành vi khi lỗi:** quyền không xác minh được thì không xuất; job thất bại không trả nhầm tệp cũ hoặc tệp của tenant khác; retry không tạo nhiều bản xuất không kiểm soát.

Một bài kiểm thử hữu ích là tạo job xuất của tenant A rồi cố thay `tenantId` sang B tại mỗi điểm có thể can thiệp. Kết quả chấp nhận phải là **không có dữ liệu B xuất hiện** và mọi đường truy cập ngoài quyền đều bị từ chối.

## 10. Checklist khi review một quyết định kiến trúc

Trước khi chấp thuận thiết kế, người review có thể hỏi lần lượt:

- [ ] Tài sản và mục tiêu bảo mật đã được nêu đủ cụ thể để kiểm thử chưa?
- [ ] Các nguồn đầu vào, luồng dữ liệu, đặc quyền và ranh giới tin cậy đã được thể hiện chưa?
- [ ] Quyền truy cập được quyết định tại đâu, từ nguồn danh tính và chính sách nào?
- [ ] Có quyền hoặc kết nối nào rộng hơn nhu cầu vận hành thực tế không?
- [ ] Thiếu cấu hình, thiếu quyền hay lỗi phụ thuộc có dẫn đến cho phép ngoài ý muốn không?
- [ ] Có nhiều lớp bảo vệ phù hợp cho rủi ro quan trọng, với vai trò rõ ràng cho từng lớp không?
- [ ] Các endpoint, luồng quản trị, tích hợp và đường dữ liệu không cần thiết đã được hạn chế chưa?
- [ ] Worker, cache, hàng đợi, object storage và công việc nền có cùng giữ được ranh giới bảo mật không?
- [ ] Phương án thay thế, đánh đổi, rủi ro còn lại và chủ sở hữu đã có trong ADR chưa?
- [ ] Có thể chỉ ra test, cấu hình hoặc phép quan sát cụ thể để xác nhận từng cam kết không?

**Ghi nhớ:** Security by design biến nguyên tắc bảo mật thành những quyết định có thể giải thích và kiểm chứng. Một kiến trúc tốt nói rõ **ai được làm gì với tài nguyên nào, dựa trên bằng chứng nào, qua ranh giới nào, và điều gì xảy ra khi kiểm soát đó thất bại**. Đây là cách giảm lỗi hệ thống trước khi chúng trở thành lỗ hổng trong production.
