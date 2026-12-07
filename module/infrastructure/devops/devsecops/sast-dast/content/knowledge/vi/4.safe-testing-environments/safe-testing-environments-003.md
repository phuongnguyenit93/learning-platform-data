# Chuẩn bị dữ liệu tổng hợp và loại bỏ dữ liệu cá nhân thực

## 1. Vì sao kiểm thử bảo mật cần dữ liệu an toàn?

Trong DevSecOps, **SAST** (Static Application Security Testing) phân tích mã mà không cần chạy ứng dụng, còn **DAST** (Dynamic Application Security Testing) gửi yêu cầu đến ứng dụng đang chạy để quan sát hành vi. Khi kiểm thử các chức năng đăng nhập, tìm kiếm đơn hàng, tải hóa đơn hoặc phân quyền nhiều người dùng, DAST và kiểm thử tích hợp thường cần một tập dữ liệu có cấu trúc tương tự hệ thống thật. Nhưng việc sao chép database production sang staging có thể đưa **thông tin cá nhân thật, thông tin thanh toán, token truy cập và dữ liệu kinh doanh nhạy cảm** vào môi trường có quyền truy cập rộng hơn.

Chủ đề **“Môi trường an toàn”** yêu cầu tách rõ hai mục tiêu: **đủ tính đại diện để kiểm chứng lỗ hổng** và **không dùng dữ liệu cá nhân thực**. Dữ liệu tổng hợp (*synthetic data*) giúp thực hiện cả hai nếu được thiết kế, kiểm soát nguồn và xác minh đúng cách. Nó có thể mô phỏng mối quan hệ giữa khách hàng, đơn hàng, vai trò, tenant, trạng thái và giới hạn đầu vào mà không lấy bản ghi của người thật.

Ví dụ, để xác minh lỗi **Broken Object Level Authorization (BOLA/IDOR)**, cần có hai tài khoản thử A và B cùng hai đơn hàng tương ứng. Nếu API cho tài khoản A đọc đơn của B, đó là lỗi kiểm soát quyền truy cập cần sửa, dù cả hai đơn chỉ là bản ghi giả. Không cần bất kỳ tên, email hoặc địa chỉ khách hàng thật nào để phát hiện lỗi này.

Sau bài này, người học có thể:

- Phân biệt dữ liệu tổng hợp, dữ liệu ẩn danh, dữ liệu giả danh (*pseudonymized*) và dữ liệu bị che một phần.
- Thiết kế dữ liệu thử thể hiện đúng quan hệ, vai trò và trường hợp biên nhưng không chứa dữ liệu cá nhân thật.
- Ngăn dữ liệu production và bí mật thật đi vào máy phát triển, staging, CI, công cụ SAST/DAST và báo cáo quét.
- Kiểm tra nguồn gốc, tính hợp lệ và rò rỉ của dữ liệu trong suốt vòng đời thử nghiệm.
- Gắn các phép kiểm dữ liệu an toàn với Semgrep, CodeQL, OWASP ZAP và chính sách CI/CD.

## 2. Nhận diện dữ liệu cần bảo vệ

**Dữ liệu cá nhân** không chỉ là tên đầy đủ hay số điện thoại. Tùy ngữ cảnh, một thuộc tính đơn lẻ hoặc tổ hợp các thuộc tính có thể liên hệ đến một cá nhân. Nhóm cần kiểm kê dữ liệu dựa trên sản phẩm, quy định áp dụng và khả năng liên kết giữa các hệ thống.

| Nhóm dữ liệu | Ví dụ cần chú ý | Rủi ro khi đưa vào môi trường kiểm thử |
|---|---|---|
| Định danh trực tiếp | Họ tên, email, số điện thoại, số giấy tờ, mã khách hàng gắn với người thật | Lộ danh tính hoặc cho phép liên hệ với người thật |
| Định danh gián tiếp | Ngày sinh, vùng cư trú, lịch sử đơn hàng, IP, device ID, tọa độ | Có thể tái nhận dạng khi kết hợp với nguồn dữ liệu khác |
| Dữ liệu nhạy cảm theo nghiệp vụ | Hồ sơ sức khỏe, tài chính, địa chỉ giao hàng, giao dịch | Mức tác động cao khi lộ hoặc bị chỉnh sửa |
| Thông tin xác thực | Password hash, session cookie, OAuth token, API key, khóa riêng | Có thể bị sử dụng để truy cập hệ thống hoặc tài khoản |
| Nội dung không cấu trúc | Ghi chú đơn hàng, tin nhắn, tệp đính kèm, log, stack trace | PII hoặc secret có thể nằm ngoài các cột dữ liệu chuẩn |
| Dữ liệu phục vụ kỹ thuật | Backup, dump, file export, trace HTTP, artifact DAST, screenshot | Dễ bị sao chép và lưu lại dù database chính đã được xóa |

Một trường `customer_id` tự tăng không nhất thiết tiết lộ danh tính khi đứng riêng lẻ, nhưng có thể trở thành dữ liệu cá nhân nếu liên kết được đến khách hàng thật. Tương tự, chỉ đổi tên thành `User 01` không bảo đảm an toàn nếu vẫn giữ email, số điện thoại, địa chỉ, chuỗi giao dịch hoặc ID production.

**Nguyên tắc mặc định:** phát triển và kiểm thử bằng dữ liệu sinh mới, không có nguồn gốc từ cá nhân thật. Nếu có dữ liệu production đi vào quy trình, xem đó là vấn đề cần xử lý và kiểm tra nguồn gốc, thay vì giả định đã an toàn chỉ vì tên trường trông vô hại.

## 3. Phân biệt synthetic data, masking, pseudonymization và anonymization

Các kỹ thuật xử lý dữ liệu tạo ra những mức rủi ro khác nhau. Không nên dùng các từ “dữ liệu giả” hoặc “đã ẩn danh” thay thế cho nhau.

| Kỹ thuật | Cách thực hiện | Có thể còn dữ liệu liên hệ tới người thật? | Phù hợp để làm gì? |
|---|---|---|---|
| **Dữ liệu tổng hợp hoàn toàn** (*fully synthetic*) | Sinh mới từ kịch bản, quy tắc nghiệp vụ và schema mà không dùng bản ghi người thật | Có thể giảm mạnh rủi ro liên hệ, nếu quá trình sinh không học thuộc hoặc chép dữ liệu gốc | Mặc định cho unit, integration, DAST staging và demo |
| **Masking / redaction** | Che một phần hoặc thay giá trị trong bản ghi có thật | **Có**: bản ghi khác vẫn có thể chứa định danh | Hạn chế hiển thị và log khi có quy trình kiểm soát riêng |
| **Pseudonymization** | Thay danh tính bằng mã khác, có thể dùng bảng ánh xạ hoặc khóa bí mật | **Có**: vẫn có khả năng tái liên kết | Giảm tiếp xúc dữ liệu trong quy trình được quản trị; không đồng nghĩa ẩn danh |
| **Anonymization** | Xử lý sao cho việc nhận dạng lại không còn khả thi ở mức rủi ro được chấp nhận | Không thể kết luận chỉ qua một phép biến đổi đơn giản | Sử dụng dữ liệu sau đánh giá rủi ro tái nhận dạng và quy định liên quan |
| **Sao chép rồi đổi tên** | Copy production, đổi tên/email vài trường | **Có, rủi ro cao** | Không nên coi là dữ liệu tổng hợp an toàn |

Ví dụ:

```text
Bản ghi có thật (không đưa vào tài liệu hay fixture):
  customer_id = <production-customer-id>
  email       = <real-customer-email>
  address     = <real-shipping-address>

Chỉ che một phần (vẫn có thể liên kết):
  customer_id = <unchanged-production-id>
  email       = ****@<unchanged-domain>
  address     = <unchanged-address>

Sinh mới hoàn toàn cho staging:
  customer_id = customer-a
  email       = customer-a@users.example.test
  address     = TEST-ONLY-NO-DELIVERY
```

`example.test` thuộc không gian tên dành cho thử nghiệm. Sử dụng các địa chỉ không thể dùng để giao tiếp thật giúp tránh gửi email ngoài ý muốn. Nếu hệ thống bắt buộc dùng số điện thoại hay thông tin thanh toán có định dạng hợp lệ, hãy dùng **giá trị sandbox chính thức của nhà cung cấp** và bảo đảm kết nối tới sandbox, không tự sinh các số trông giống thông tin thật rồi gửi vào dịch vụ production.

**Lưu ý:** `SHA-256(email)`, mã hóa email hay thay email bằng ID duy nhất không tự động biến bản ghi production thành dữ liệu ẩn danh. Các giá trị có không gian tìm kiếm nhỏ có thể bị đoán ngược, còn những trường khác có thể hỗ trợ tái nhận dạng. Với tài liệu và bài thực hành này, **không cần chuyển đổi bản ghi cá nhân thật**; hãy sinh dữ liệu từ thiết kế nghiệp vụ và kịch bản kiểm thử.

## 4. Xác định phạm vi trước khi tạo dữ liệu

Không nên tạo hàng triệu hàng dữ liệu rồi mới hỏi dữ liệu đó dùng để kiểm tra điều gì. Bắt đầu từ **yêu cầu bảo mật, luồng nghiệp vụ và các phép thử cần chạy**.

Ví dụ ứng dụng bán hàng có các tài nguyên:

| Thành phần | Dữ liệu cần mô phỏng | Bài kiểm thử bảo mật |
|---|---|---|
| Tài khoản khách hàng | User ID, tenant, role, trạng thái, email thử | Xác thực, tài khoản bị vô hiệu hóa, giới hạn đăng nhập |
| Đơn hàng | Order ID, owner ID, trạng thái, tổng tiền giả | BOLA/IDOR, phân quyền theo trạng thái, truy xuất chéo tenant |
| Giỏ hàng và sản phẩm | SKU giả, số lượng, tổng giá | Kiểm tra quyền sửa, validation và giá trị biên |
| Phiên đăng nhập | Session/token **chỉ dùng ở test**, có hạn sử dụng | Kiểm tra `401`, `403`, logout, token hết hạn |
| API quản trị | Role admin thử, thao tác duyệt/hủy đơn | Kiểm soát quyền theo vai trò, audit event |
| Log ứng dụng | Correlation ID, event giả, mã lỗi | Kiểm tra log không chứa token, email hoặc payload nhạy cảm |

Từ danh sách này, lập **ma trận vai trò × tài nguyên × hành động**. Một vài ca cốt lõi:

- Khách A đọc đơn A: **được phép**.
- Khách A đọc đơn B cùng tenant: **bị từ chối**.
- Khách A đọc đơn của khách C khác tenant: **bị từ chối**.
- Khách không đăng nhập đọc đơn A: **bị từ chối**.
- Người dùng thường gọi endpoint chỉ dành cho admin: **bị từ chối**.
- Admin thử truy cập đơn thuộc phạm vi quản lý: kết quả phụ thuộc chính sách của hệ thống.

Mỗi ca phải có oracle rõ ràng: HTTP status theo hợp đồng API, dữ liệu được/không được trả, dữ liệu có bị sửa hay không, và sự kiện audit có được ghi đúng. Dữ liệu tổng hợp cần **đúng quan hệ** để kích hoạt lỗi; không cần sao chép phân bố người mua hoặc thông tin riêng tư từ production.

## 5. Thiết kế tập dữ liệu tổng hợp có ý nghĩa

### 5.1. Giữ cấu trúc nghiệp vụ, loại bỏ định danh thật

Tập dữ liệu phải thỏa các ràng buộc khóa ngoại, trạng thái và vai trò. Chẳng hạn, `orders.customer_id` trỏ tới `customers.id`; giá trị `tenant_id` của đơn phải phù hợp quy tắc hệ thống; các trường thời gian, tổng tiền, trạng thái có dạng hợp lệ.

```mermaid
erDiagram
    TENANT ||--o{ CUSTOMER : contains
    CUSTOMER ||--o{ ORDER : owns
    TENANT ||--o{ ORDER : scopes
    ORDER ||--|{ ORDER_ITEM : includes

    TENANT {
      string id
      string name
    }
    CUSTOMER {
      string id
      string tenant_id
      string role
      string email
    }
    ORDER {
      string id
      string tenant_id
      string customer_id
      string status
      int total_minor
    }
    ORDER_ITEM {
      string id
      string order_id
      string sku
      int quantity
    }
```

### 5.2. Phủ các trường hợp hợp lệ, không hợp lệ và ranh giới

| Loại fixture | Ví dụ thuần tổng hợp | Mục đích |
|---|---|---|
| **Happy path** | `customer-a` có `order-a-001`, trạng thái `created` | Xác minh luồng hợp lệ |
| **Khác chủ sở hữu** | `customer-b` có `order-b-001` | Thử truy xuất đơn của người khác |
| **Khác tenant** | `customer-c` ở `tenant-red` | Kiểm tra phân vùng dữ liệu |
| **Sai định dạng** | ID không đúng schema, chuỗi dài, trường thiếu | Kiểm tra validation và phản hồi lỗi |
| **Giá trị biên** | Số lượng `0`, `1`, mức tối đa cho phép theo hợp đồng | Kiểm tra logic ở ngưỡng |
| **Trạng thái nghiệp vụ** | Đơn `created`, `paid`, `cancelled` | Kiểm tra quyền và chuyển trạng thái |
| **Không tồn tại** | `order-does-not-exist` | Kiểm tra hành vi khi không tìm thấy tài nguyên |
| **Phiên hết hạn** | Token test có TTL ngắn trong môi trường thử | Kiểm tra từ chối và cleanup session |

Không cần dùng bản ghi cá nhân thật để có lỗi nghiệp vụ. Khi dữ liệu phải có hình thức hợp lệ cho bộ kiểm tra định dạng, ưu tiên **fixture dành riêng cho môi trường thử, đường vận chuyển giả lập và namespace được dành cho test**. Với các trường không cần thiết cho bài test, **bỏ trường hoặc đặt null hợp lệ** thay vì tạo dữ liệu trông giống danh tính thật.

### 5.3. Chọn dữ liệu xác định thay vì ngẫu nhiên hoàn toàn

Dữ liệu **deterministic** (chạy lại cho cùng kết quả) thường phù hợp cho regression test và triage kết quả SAST/DAST. Nhờ ID ổn định, người kiểm thử dễ phân biệt một lỗi logic với việc tập dữ liệu thay đổi.

Ngược lại, dữ liệu sinh ngẫu nhiên với seed cố định có thể hữu ích để phủ nhiều cấu trúc, nhưng vẫn phải giữ được tính tái hiện: lưu seed, phiên bản generator và cấu hình. Không ghi giá trị bí mật sinh trong phiên test vào Git hoặc báo cáo.

## 6. Thực hành: tạo fixture khách hàng và đơn hàng bằng Python

Ví dụ bên dưới sử dụng **thư viện chuẩn Python** để tạo một file JSON thuần tổng hợp. Các ID và email đều do bài thực hành định nghĩa; không đọc CSV, dump hay database production. Lệnh chạy cần được thực hiện trong môi trường dự án đã được phép, với thư mục đầu ra dành riêng cho fixture thử nghiệm.

```python
import json
from pathlib import Path


customers = [
    {
        "id": "customer-a",
        "tenant_id": "tenant-blue",
        "role": "customer",
        "email": "customer-a@users.example.test",
    },
    {
        "id": "customer-b",
        "tenant_id": "tenant-blue",
        "role": "customer",
        "email": "customer-b@users.example.test",
    },
    {
        "id": "customer-c",
        "tenant_id": "tenant-red",
        "role": "customer",
        "email": "customer-c@users.example.test",
    },
]

orders = [
    {"id": "order-a-001", "customer_id": "customer-a",
     "tenant_id": "tenant-blue", "status": "created", "total_minor": 120000},
    {"id": "order-b-001", "customer_id": "customer-b",
     "tenant_id": "tenant-blue", "status": "paid", "total_minor": 250000},
    {"id": "order-c-001", "customer_id": "customer-c",
     "tenant_id": "tenant-red", "status": "cancelled", "total_minor": 60000},
]

data = {"fixture_kind": "SYNTHETIC_ONLY", "customers": customers, "orders": orders}

# Kiểm tra quan hệ trước khi ghi fixture.
by_id = {customer["id"]: customer for customer in customers}
assert len(by_id) == len(customers)
assert all(customer["email"].endswith("@users.example.test")
           for customer in customers)
assert all(order["customer_id"] in by_id for order in orders)
assert all(order["tenant_id"] == by_id[order["customer_id"]]["tenant_id"]
           for order in orders)

destination = Path("fixtures/synthetic-orders.json")
destination.parent.mkdir(parents=True, exist_ok=True)
destination.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                       encoding="utf-8")
```

File sinh ra có thể dùng cho **seed database staging** nếu ứng dụng hỗ trợ schema tương ứng. Trong một ứng dụng thật, cần bổ sung các trường bắt buộc, ràng buộc và script nhập dữ liệu thích hợp. Đoạn mã cố ý **không tạo mật khẩu, token, số thẻ, số điện thoại hay địa chỉ giao hàng**, vì chúng không cần thiết để kiểm thử quyền sở hữu đơn hàng ở ví dụ này.

Kiểm tra kiểu dữ liệu và quan hệ trong đoạn mã **không thay thế một phép quét PII đầy đủ**. Nó bảo đảm những trường đã xác định có giá trị mong đợi; trường dữ liệu bổ sung có thể mang thông tin thật nếu generator bị mở rộng không kiểm soát. Hãy duy trì **schema allowlist**, review thay đổi fixture và một bước kiểm tra dữ liệu nhạy cảm riêng trong CI.

### 6.1. Tạo tài khoản test và session thế nào?

Tài khoản thử cần **được hệ thống xác thực tạo đúng quy trình** hoặc được cung cấp qua cơ chế seed/test identity provider, kèm vai trò dự kiến. Mật khẩu test và session phải là **credential riêng cho môi trường**, có quyền tối thiểu, được cấp qua secrets manager của CI và thu hồi sau khi hoàn tất. Dù là “test credential”, không nên lưu password hoặc token có thể dùng được trong repository.

Ví dụ test phân quyền:

```python
# Pseudocode: client và identity_fixture do hệ thống thử cung cấp.
token_a = identity_fixture.token_for("customer-a")
order_b = "order-b-001"

response = api_client.get(
    f"/api/orders/{order_b}",
    headers={"Authorization": f"Bearer {token_a}"},
)

assert response.status_code == 404  # Hợp đồng API minh họa
assert "order-b-001" not in response.text
```

Trong môi trường triển khai thực tế, cần kiểm tra **không có trường dữ liệu nào của B bị rò rỉ** và **trạng thái đơn không thay đổi**. `404` chỉ là ví dụ nếu API dùng chính sách không tiết lộ sự tồn tại; hệ thống có thể chọn `403` theo hợp đồng khác. Fixture tạo ra hai tài khoản đủ để xác minh lỗi BOLA/IDOR mà không cần bất kỳ tài khoản khách hàng thật nào.

## 7. Loại bỏ dữ liệu cá nhân thực khỏi quy trình thử nghiệm

### 7.1. Tìm và chặn nguồn có nguy cơ mang dữ liệu thật

Trong workflow DevSecOps, PII có thể đi vào hệ thống qua nhiều đường ngoài database:

| Điểm vào | Tình huống rủi ro | Kiểm soát đề xuất |
|---|---|---|
| Dữ liệu seed | Copy bảng khách hàng từ production | Chỉ dùng generator hoặc fixture được quản lý, kiểm tra nguồn |
| Tệp trong Git | Commit nhầm CSV khách hàng, file `.env`, log | Secret scanning, kiểm tra PII, review PR, quy tắc chặn upload |
| CI artifacts | Xuất JSON báo cáo kèm request/response có cookie | Redaction, phân quyền tải artifact, giới hạn thời gian lưu |
| Công cụ SAST | Quét repository chứa sample payload thật | Dọn dữ liệu trước khi quét; kiểm soát quyền truy cập report |
| Công cụ DAST | Gửi request vào API production hoặc tài khoản thật | Chỉ định allowlist host staging, synthetic account, egress control |
| Log và APM | Ghi `Authorization`, cookie, body chứa PII | Log schema tối thiểu, filter/redact ở nơi phát sinh và nơi lưu |
| Dịch vụ bên ngoài | Email/SMS/payment thật từ dữ liệu thử | Sandbox hoặc fake adapter, chặn kết nối tới đích production |
| Backup/snapshot | Snapshot staging chứa dữ liệu thử lẫn thật | Đánh dấu nguồn, kiểm tra trước khi khôi phục, vòng đời xóa rõ ràng |

**Không import bản sao production vào staging rồi chỉ che thông tin trên giao diện.** Dữ liệu gốc vẫn có thể tồn tại trong database, snapshot, cache, log và artifact. Việc che hiển thị không loại bỏ dữ liệu thật khỏi môi trường kiểm thử.

### 7.2. Quy trình ngăn và xử lý dữ liệu thật ngoài ý muốn

1. **Kiểm tra nguồn gốc:** dữ liệu có được sinh từ schema và fixture thuần tổng hợp không, hay xuất phát từ production/khách hàng/thông tin thật?
2. **Phân loại và cách ly:** nếu phát hiện dữ liệu thật hoặc không rõ nguồn, dừng sử dụng bộ dữ liệu và job liên quan; hạn chế quyền xem và không tiếp tục phát tán qua báo cáo hay log.
3. **Tạo lại dữ liệu an toàn:** ưu tiên xóa môi trường kiểm thử bị ảnh hưởng theo quy trình được phép và dựng lại từ generator tổng hợp, thay vì sửa thủ công từng bản ghi thật.
4. **Kiểm tra bản sao:** rà soát file export, snapshot, cache, object storage, CI artifact, log và bản sao máy phát triển; áp dụng quy trình xóa/lưu giữ phù hợp với chính sách tổ chức.
5. **Xử lý secret:** nếu có token hoặc khóa thật bị lộ, thu hồi/xoay vòng theo quy trình quản lý credential; chỉ xóa file không làm credential cũ hết hiệu lực.
6. **Ghi nhận và phòng tái diễn:** báo cho người phụ trách bảo mật/dữ liệu theo quy trình của tổ chức, xác định đường vào và thêm bước kiểm tra tự động.

Nếu hoàn cảnh đặc biệt buộc phải xử lý bản ghi thực vì lý do pháp lý hay nghiệp vụ, đó là **quy trình quản trị dữ liệu riêng**: xác định cơ sở hợp lệ, phạm vi tối thiểu, quyền truy cập, biện pháp bảo vệ và đánh giá khả năng tái nhận dạng. Nó không được tự động coi là đáp ứng mục tiêu **“loại bỏ dữ liệu cá nhân thực khỏi môi trường kiểm thử”** của bài học này.

## 8. Kiểm tra fixture và báo cáo có lộ PII hay không

### 8.1. Kiểm tra theo schema và allowlist

Không đủ chỉ tìm regex cho email. Những bản ghi có email giả vẫn có thể chứa tên/địa chỉ hoặc ghi chú thật ở cột khác. Nên **định nghĩa schema được phép cho từng loại fixture** và từ chối các thuộc tính bất ngờ.

Ví dụ kiểm tra bổ sung cho fixture đã tạo ở phần 6:

```python
import json
from pathlib import Path

payload = json.loads(Path("fixtures/synthetic-orders.json").read_text(
    encoding="utf-8"
))

assert set(payload) == {"fixture_kind", "customers", "orders"}
assert payload["fixture_kind"] == "SYNTHETIC_ONLY"

allowed_customer_fields = {"id", "tenant_id", "role", "email"}
allowed_order_fields = {"id", "customer_id", "tenant_id", "status", "total_minor"}

for customer in payload["customers"]:
    assert set(customer) == allowed_customer_fields
    assert customer["email"].endswith("@users.example.test")

for order in payload["orders"]:
    assert set(order) == allowed_order_fields
    assert isinstance(order["total_minor"], int)
    assert order["total_minor"] >= 0
```

Đây là **kiểm tra ranh giới dữ liệu**, không phải chứng nhận toàn bộ fixture không chứa PII. Khi schema có trường tự do như `notes`, `address` hay `attachment`, cần quy tắc cụ thể, giá trị mẫu giới hạn và kiểm tra bổ sung. Nhãn `SYNTHETIC_ONLY` là **tín hiệu để kiểm tra**, không phải bằng chứng nguồn gốc đáng tin nếu bất kỳ người nào cũng có thể gắn nhãn đó.

### 8.2. Phát hiện mẫu dữ liệu nhạy cảm một cách thận trọng

Công cụ **PII scanning / secret scanning** có thể tìm dấu hiệu đáng ngờ trong fixture, commit và artifact: email ngoài domain thử, cấu trúc giấy tờ hoặc thông tin thanh toán, chuỗi giống token, khóa riêng và password. Tuy nhiên:

- **False positive:** một chuỗi giả dùng kiểm thử validation có thể khớp regex số giấy tờ hoặc email; cần xem bối cảnh và nguồn gốc.
- **False negative:** thông tin thật nằm trong văn bản tự do, tệp đính kèm, ảnh hoặc các trường đã mã hóa/biến đổi có thể bị bỏ sót.
- **Không in giá trị nhạy cảm khi báo lỗi:** report nên nêu tên trường, rule và vị trí an toàn; hạn chế log toàn bộ giá trị phát hiện.
- **Không tự động xác nhận “đã ẩn danh”:** một bộ regex sạch không chứng minh không thể tái nhận dạng.

Kết hợp **ngăn nguồn thật từ đầu**, schema allowlist, quét có chủ đích, kiểm tra nguồn gốc và review là cách đáng tin cậy hơn một regex đơn lẻ.

### 8.3. Dùng canary thử nghiệm để phát hiện đường rò

Một **synthetic canary** là chuỗi đánh dấu giả, ví dụ `TEST-ONLY-NO-PII-CANARY-001`, đặt vào trường thử có thể dự đoán. Nếu ứng dụng đưa chuỗi này vào log, error response hoặc báo cáo DAST ngoài phạm vi dự kiến, nhóm biết có **luồng xuất dữ liệu cần xem xét**. Vì chuỗi canary không phải bí mật, nó phù hợp để kiểm tra redaction và luồng xuất dữ liệu. Nhưng **không được suy ra** rằng việc chặn canary đồng nghĩa tất cả loại PII đã được lọc; cần phép kiểm riêng theo từng loại dữ liệu và từng kênh xuất.

## 9. Bảo vệ môi trường DAST có dữ liệu tổng hợp

DAST như **OWASP ZAP** tương tác với ứng dụng đang chạy. Khi kiểm tra login, tìm kiếm, thêm/xóa đơn hoặc các form, một số phép quét có thể tạo hoặc chỉnh sửa dữ liệu. Cần thiết kế **staging/preview cô lập**, giới hạn hệ thống liên quan và xác định cách reset dữ liệu.

```mermaid
flowchart TD
    A[Source code và schema đã review] --> B[Generator: synthetic fixtures]
    B --> C[Kiểm tra schema, PII và secret]
    C --> D{Dữ liệu an toàn?}
    D -- Không --> E[Chặn pipeline và xử lý nguồn dữ liệu]
    D -- Có --> F[Seed môi trường staging cô lập]
    F --> G[Integration test và DAST được phép]
    G --> H[Báo cáo đã redact + kết quả triage]
    H --> I[Reset fixture, xóa môi trường và artifact theo chính sách]
```

### 9.1. Checklist môi trường trước khi quét

| Điều kiện | Cách kiểm tra | Hệ quả nếu không đạt |
|---|---|---|
| **Đúng mục tiêu** | URL/DNS xác nhận thuộc staging, không trỏ production | Dừng job, không gửi request |
| **Dữ liệu thuần tổng hợp** | Có manifest nguồn, seed, kiểm tra schema và chính sách PII | Chặn seed và DAST |
| **Tài khoản riêng** | Role và token chỉ có hiệu lực trên test environment | Không dùng tài khoản người thật |
| **Dịch vụ phụ trợ sandbox** | Email/SMS/payment/storage trỏ mock hoặc test endpoint | Không chạy nếu có nguy cơ gửi hành động ra ngoài |
| **Quyền mạng giới hạn** | Allowlist egress và host mà công cụ DAST được phép gọi | Chặn truy cập ngoài phạm vi |
| **Quản lý tải và thay đổi trạng thái** | Giới hạn tốc độ, timeout, lịch, endpoint loại trừ | Không chạy active scan ngoài giới hạn |
| **Có khả năng reset** | Seed idempotent, dữ liệu tách riêng, cleanup sau job | Không bảo đảm test lặp lại an toàn |
| **Bảo vệ kết quả** | Báo cáo redacted, lưu trong artifact store hạn chế quyền | Nguy cơ lộ dữ liệu qua log/report |

Một lệnh ZAP Baseline **minh họa** cho ứng dụng staging được phép, chạy từ Docker host có kết nối đúng mục tiêu:

```bash
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test -r zap-report.html
```

`staging.example.test` chỉ là URL minh họa. Baseline thiên về khám phá và phân tích thụ động, không thay thế kiểm thử phân quyền cần nhiều role. Với **active scan**, cần có phạm vi được chủ sở hữu phê duyệt, timeout/rate limit, tài khoản thử và quy trình dọn dữ liệu; không nên dùng nó trực tiếp trên production vì yêu cầu có thể làm thay đổi trạng thái hoặc tạo tải.

### 9.2. Bảo vệ request, response và log

Ngay cả khi database hoàn toàn tổng hợp, trace có thể vô tình chứa **token, cookie, header `Authorization`, URL có secret, stack trace, cấu hình nội bộ**. Trước khi lưu hoặc chia sẻ báo cáo:

1. Bỏ hoặc che các trường credential và session ID ở cả request lẫn response.
2. Ưu tiên correlation ID và trạng thái kiểm thử thay cho toàn bộ body nếu body không cần cho triage.
3. Hạn chế quyền truy cập artifact, mã hóa lưu trữ theo hạ tầng tổ chức và đặt thời hạn lưu.
4. Với cảnh báo cần bằng chứng HTTP, lưu phiên bản **đã làm sạch**, kèm ID bài kiểm thử, endpoint và bản build.
5. Kiểm tra cả log sidecar, reverse proxy, tracing system và output CI; không chỉ file báo cáo ZAP.

Nếu cần giữ raw HTTP trace cho triage trong trường hợp đặc biệt, phải dùng khu vực lưu giữ có kiểm soát quyền và quy trình xóa được phê duyệt. Không tự động đăng nguyên trace lên issue hoặc gửi qua kênh chat công cộng.

## 10. Vai trò của SAST với dữ liệu thử và mã xử lý PII

SAST từ **Semgrep** và **CodeQL** chủ yếu phân tích mã, nhưng vẫn hữu ích trong bảo vệ dữ liệu kiểm thử. Các loại phát hiện cần cấu hình phù hợp gồm:

- Mã ghi trực tiếp password, token, cookie hoặc nội dung request nhạy cảm vào log.
- Code chứa secret hard-code, URL production hoặc credential không phù hợp cho staging.
- Luồng dữ liệu từ input không tin cậy tới SQL, log, file hoặc HTTP client mà thiếu xử lý phù hợp.
- Tắt xác thực hoặc dùng tài khoản đặc quyền giả định “chỉ để test” nhưng không giới hạn theo môi trường.
- Mã generator lấy đầu vào từ bản dump production hoặc file dữ liệu không rõ nguồn gốc.

Ví dụ lệnh Semgrep khi đã cài CLI và có bộ quy tắc phù hợp:

```bash
semgrep scan --config auto --json --output semgrep-report.json .
```

Lệnh này **không bảo đảm** phát hiện mọi PII hoặc credential. Cần bổ sung **secret scanning, kiểm soát tệp nhạy cảm, quy tắc riêng cho framework và test fixture**. CodeQL có thể hỗ trợ truy vấn về luồng dữ liệu theo ngôn ngữ được hỗ trợ; độ bao phủ phụ thuộc bộ query, phiên bản và thư viện. SAST không quan sát toàn bộ dữ liệu runtime, vì thế vẫn phải quét dữ liệu seed và báo cáo DAST riêng.

### 10.1. Ví dụ anti-pattern cần review

```js
// Không an toàn: ghi toàn bộ dữ liệu request vào log.
app.post('/api/orders', (req, res) => {
  console.log('Incoming request', req.headers, req.body);
  // ...
});
```

Đoạn code có thể ghi lại `Authorization`, cookie và payload chứa dữ liệu khách hàng. Một cách tiếp cận an toàn hơn là **chỉ ghi trường được duyệt**:

```js
app.post('/api/orders', (req, res) => {
  logger.info('orders.request', {
    requestId: req.id,
    route: '/api/orders',
    method: req.method,
    event: 'order_create_attempt',
  });
  // ... xác thực, kiểm tra quyền và xử lý nghiệp vụ.
});
```

Ví dụ thứ hai giả định `req.id` đã được tạo dưới dạng correlation ID không chứa dữ liệu cá nhân, và `logger` đã được cấu hình an toàn. Ngoài việc chọn trường log, cần kiểm tra middleware, error handler và telemetry có ghi lại raw request hoặc exception chứa secret hay không.

## 11. Đưa kiểm soát dữ liệu an toàn vào CI/CD

CI/CD có thể **chặn sớm** một bộ fixture không hợp lệ trước khi triển khai staging và chạy DAST. Không cần tập trung tất cả phép kiểm vào bước cuối cùng.

| Giai đoạn | Phép kiểm | Kết quả kỳ vọng |
|---|---|---|
| Pull request | Review thay đổi schema/generator; secret scanning; SAST trên mã và cấu hình | Không có dữ liệu cá nhân thật hoặc secret mới được đưa vào repository |
| Generate fixture | Sinh từ nguồn tổng hợp, ghi manifest phiên bản/seed | Có tập dữ liệu deterministic với quan hệ hợp lệ |
| Validate fixture | Schema allowlist, kiểm tra email domain test, quy tắc PII/secret và dữ liệu không mong đợi | Từ chối dữ liệu không rõ nguồn hoặc có trường nhạy cảm |
| Deploy staging | Tạo database test mới, seed synthetic, kiểm tra đúng URL và dịch vụ sandbox | Không thể nhầm môi trường production hoặc dùng credential thật |
| Integration test | Test BOLA/IDOR, role, tenant, session và validation với nhiều tài khoản giả | Hành vi API đáp ứng tiêu chí bảo mật |
| DAST | ZAP và kịch bản HTTP trong phạm vi được phép, giới hạn tải | Có báo cáo, không thay đổi dữ liệu ngoài sandbox |
| Publish results | Redact credential/PII, giới hạn quyền truy cập và retention | Artifacts an toàn, truy vết theo commit và bản build |
| Cleanup | Revoke test credential, xóa dữ liệu theo chính sách, hủy preview environment | Không để lại endpoint hoặc tài khoản test mở vô thời hạn |

Sơ đồ bước ở mức khái niệm:

```text
PR / commit
  → SAST + secret scan
  → generate synthetic fixtures
  → validate schema + PII/secret policy
  → deploy isolated staging + seed data
  → auth/authz integration tests
  → approved DAST scan
  → redact + evaluate findings
  → cleanup data, tokens, artifacts
```

Các tiêu chí chặn có thể được viết dưới dạng **security acceptance criteria**:

| ID | Điều kiện kiểm chứng | Nếu không đạt |
|---|---|---|
| `DATA-01` | Tất cả fixture của test env được sinh từ nguồn đã review và có nhãn/manifest, không nhập bản ghi production | Chặn seed/deploy, điều tra nguồn |
| `DATA-02` | Schema chỉ chứa các trường cho phép; email giả dùng domain test; không có secret/PII ngoài danh sách | Chặn job và ghi vị trí/rule đã làm sạch |
| `DATA-03` | Staging không kết nối tới database, email, SMS hoặc thanh toán production | Chặn DAST, sửa hạ tầng/route |
| `DATA-04` | Token test chỉ dùng được trong môi trường thử, có TTL và được thu hồi sau job | Chặn kết luận PASS và xử lý credential |
| `DATA-05` | Báo cáo SAST/DAST/HTTP không ghi raw password, cookie, token hay dữ liệu nhạy cảm | Chặn publish, sửa redaction |
| `DATA-06` | Mỗi lần kiểm thử có thể reset về trạng thái fixture đã định và thu dọn artifact theo chính sách | Chặn kiểm thử phá trạng thái hoặc phục hồi môi trường |

Một kết quả kiểm chứng nên được gắn với `criterion_id`, `commit`, `environment`, `fixture_version`, `tool_version`, trạng thái `PASS/FAIL/BLOCKED/NEEDS_REVIEW` và đường dẫn artifact được bảo vệ. Nếu chưa chạy được bước kiểm tra nguồn dữ liệu vì thiếu công cụ/quyền, trạng thái phải là **BLOCKED**, không coi là PASS. Một cảnh báo regex khớp chuỗi test giả có thể là **false positive**, nhưng phải giữ bằng chứng về nguồn gốc và lý do đóng cảnh báo.

## 12. Tình huống tổng hợp: môi trường staging của dịch vụ đơn hàng

Một nhóm đang phát triển API đơn hàng. Ban đầu, nhóm muốn khôi phục một bản dump production vào staging vì có đủ mối quan hệ khách hàng–đơn hàng. Cùng lúc, họ cần chạy SAST trên pull request, kiểm thử phân quyền hai tài khoản và quét DAST định kỳ.

Một kế hoạch an toàn hơn là:

1. **Mô tả schema và rủi ro**: liệt kê tài nguyên customer, order, tenant, session, API quản trị và các trường nhạy cảm.
2. **Sinh fixture mới hoàn toàn**: tạo `customer-a`, `customer-b`, `customer-c` và ba đơn hàng có quan hệ rõ ràng; không sử dụng CSV hay dump production.
3. **Dùng test identity provider**: tạo role/session chỉ có hiệu lực trên staging, không hard-code password hoặc token vào source code.
4. **Cô lập dịch vụ**: API và database staging độc lập; email/SMS/payment dùng mock/sandbox, các endpoint production không nằm trong phạm vi egress.
5. **Chạy SAST + secret scan**: tìm lỗi mã và rò rỉ credential trong repository trước khi triển khai.
6. **Chạy integration test và DAST**: kiểm tra A không xem được đơn B, thiếu token bị từ chối, đầu vào lỗi không lộ SQL/stack trace, và quét các URL đã được phép.
7. **Bảo vệ bằng chứng**: redact token/cookie, lưu phiên bản build và kiểm soát quyền tải báo cáo.
8. **Dọn trạng thái**: thu hồi credential, reset hoặc hủy môi trường test, xóa artifact hết hạn và giữ kết quả triage cần thiết.

Nếu phát hiện một log DAST chứa email của khách hàng thật, dù chỉ **một** bản ghi, không nên tiếp tục dùng môi trường đó như thể vẫn “đủ an toàn vì đa số dữ liệu là giả”. Hãy đánh dấu bằng chứng bị ảnh hưởng, ngừng xuất báo cáo mới, giới hạn truy cập, xác định nguồn, xử lý các bản sao và tạo lại môi trường bằng fixture tổng hợp đã kiểm chứng.

### 12.1. Bài tập tự kiểm tra

Hãy xác định phương án nào **đủ để bắt đầu** một đợt kiểm thử DAST có xác thực:

| Phương án | Đánh giá | Lý do |
|---|---|---|
| Copy production sang staging rồi đổi tên khách hàng | Không phù hợp | ID, địa chỉ, lịch sử, token và bản sao có thể vẫn liên hệ tới người thật |
| Dùng dữ liệu synthetic nhưng cho phép email thật được gửi từ staging | Không phù hợp | Môi trường kiểm thử vẫn có thể tác động tới người thật hoặc rò dữ liệu |
| Sinh dữ liệu synthetic, dùng test account, kiểm tra host, cô lập dịch vụ ngoài và giới hạn báo cáo | Phù hợp để tiếp tục các bước preflight | Vẫn phải xác nhận health, phạm vi DAST, permission và khả năng cleanup |
| Có báo cáo SAST “0 findings” nên bỏ qua kiểm tra PII | Không phù hợp | SAST không chứng minh tính tổng hợp của toàn bộ dataset hoặc log |
| Dùng email giả nhưng ghi session cookie đầy đủ trong artifact CI | Không phù hợp | Credential dù ở môi trường thử vẫn có thể bị sử dụng và lộ thông tin |

## 13. Checklist bàn giao một môi trường kiểm thử an toàn

- [ ] Dữ liệu được **sinh mới từ schema và kịch bản**, không lấy khách hàng thật làm nguồn.
- [ ] Có manifest generator, phiên bản fixture và trường dữ liệu được phép.
- [ ] Có account và role thử để kiểm tra **chủ sở hữu, quyền, tenant và trạng thái**.
- [ ] Dùng domain/địa chỉ thử nghiệm an toàn; thông tin liên hệ và thanh toán đi qua sandbox hoặc mock.
- [ ] Staging/preview tách khỏi production về database, credential và dịch vụ phụ trợ.
- [ ] Không đưa password, API key, token hay cookie hoạt động vào repository và fixture tĩnh.
- [ ] Secret scan, kiểm tra PII và schema allowlist chạy trước bước deploy/DAST.
- [ ] DAST chỉ gọi các host được phép, có giới hạn tải, thời gian và phạm vi dữ liệu có thể thay đổi.
- [ ] Báo cáo SAST/DAST, log, trace và screenshot được làm sạch và giới hạn quyền truy cập.
- [ ] Có kịch bản reset, cleanup tài khoản và retention artifact.
- [ ] Khi thấy dữ liệu thật, quy trình xử lý nguồn và bản sao được kích hoạt; không đóng cảnh báo chỉ dựa trên masking.
- [ ] Kết quả pipeline có `PASS/FAIL/BLOCKED/NEEDS_REVIEW`, gắn với tiêu chí và bản build cụ thể.

## 14. Kết luận

**Dữ liệu tổng hợp** không làm giảm giá trị của kiểm thử bảo mật nếu phản ánh đúng quan hệ nghiệp vụ, vai trò và các trường hợp ranh giới. Ngược lại, dữ liệu được thiết kế tốt giúp tái hiện các lỗ hổng phân quyền, validation và luồng trạng thái mà không phải đưa cá nhân thật vào môi trường có công cụ quét, tài khoản dùng chung hoặc báo cáo HTTP.

Trong mô-đun **DEVSECOPS_SAST_DAST**, **Semgrep/CodeQL** hỗ trợ tìm vấn đề trong mã và cấu hình, **ZAP** quan sát hành vi ứng dụng trong môi trường được phép, còn **kiểm tra nguồn dữ liệu, schema, PII/secret và cleanup** bảo vệ quá trình kiểm thử. Chỉ khi các lớp đó cùng được kiểm chứng, đội phát triển mới có cơ sở tin cậy để mở rộng SAST/DAST trong CI/CD mà không tạo thêm rủi ro cho dữ liệu cá nhân thực.
