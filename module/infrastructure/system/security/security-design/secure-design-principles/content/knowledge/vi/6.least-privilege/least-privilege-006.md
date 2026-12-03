# Quyền của process và database account

> **Chương:** Least privilege  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Mục tiêu:** Vận dụng đặc quyền tối thiểu khi thiết kế quyền cho tiến trình ứng dụng và tài khoản cơ sở dữ liệu; xác định ranh giới tin cậy, giảm bề mặt tấn công, kết hợp mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống **trước khi triển khai**.

## 1. Vì sao cần xét quyền ở cả hai tầng?

Một dịch vụ có thể kiểm tra người dùng rất tốt nhưng vẫn gây hậu quả nghiêm trọng nếu mã xử lý bị khai thác và tiến trình được chạy với quyền quản trị hệ điều hành, hoặc nếu tài khoản cơ sở dữ liệu của dịch vụ có quyền đọc/xóa tất cả bảng. Lỗ hổng ở một chỗ khi đó có thể trở thành khả năng thực hiện nhiều hành động ngoài mục đích thiết kế.

**Principle of least privilege (PoLP)** yêu cầu mỗi chủ thể chỉ được cấp **những quyền thực sự cần để hoàn thành nhiệm vụ được phép**, trên đúng tài nguyên, trong đúng điều kiện và thời gian cần thiết. Trong bài này, hai chủ thể đặc biệt quan trọng là:

- **Process (tiến trình):** chương trình đang chạy với một danh tính hệ điều hành và một tập quyền cụ thể đối với tệp, thiết bị, mạng, tài nguyên hệ thống, cơ chế container và thông tin bí mật.
- **Database account (tài khoản cơ sở dữ liệu):** danh tính mà tiến trình dùng để kết nối DBMS; account hoặc role của nó quyết định có thể kết nối, sử dụng schema, đọc/ghi bảng, gọi hàm, thay đổi cấu trúc hay quản trị dữ liệu ở mức nào.

Quyền ở hai tầng **khác nhau và bổ sung cho nhau**. Chạy ứng dụng dưới OS user không có quyền root không tự làm tài khoản DB trở nên ít quyền. Tài khoản DB chỉ có quyền đọc một bảng cũng không ngăn tiến trình đọc các bí mật khác trên máy nếu quyền OS quá rộng.

**Sau bài này, người học có thể:**

1. Phân biệt danh tính người dùng cuối, danh tính process, service identity và database account.
2. Xây ma trận quyền theo **chủ thể – hành động – tài nguyên – điều kiện – thời hạn**.
3. Giải thích vì sao process không nên chạy với quyền quản trị và DB account không nên dùng quyền owner/superuser cho nghiệp vụ thông thường.
4. Thiết kế tách quyền giữa API, worker, báo cáo, tác vụ di trú schema và thao tác quản trị khẩn cấp.
5. Phân tích hậu quả khi một process hoặc credential DB bị chiếm quyền; đề xuất biện pháp giới hạn phạm vi ảnh hưởng và cách kiểm chứng.

## 2. Các ranh giới tin cậy và danh tính cần phân biệt

Giả sử ứng dụng bán hàng nhận yêu cầu qua API, lưu đơn hàng trong cơ sở dữ liệu, có worker tạo hóa đơn và tác vụ triển khai thay đổi schema.

```mermaid
flowchart LR
    U["Người dùng cuối"] -->|"Token/yêu cầu"| A["Orders API process"]
    A -->|"Tài khoản orders_api"| DB[("Orders database")]
    W["Invoice worker process"] -->|"Tài khoản invoice_worker"| DB
    R["Reporting process"] -->|"Tài khoản report_reader"| DB
    M["Migration job"] -->|"Tài khoản schema_migrator"| DB
    A -. "Chạy với OS identity riêng" .-> OS["OS / container runtime"]
    W -. "Chạy với OS identity riêng" .-> OS
    R -. "Chạy với OS identity riêng" .-> OS
```

Trong sơ đồ có ít nhất bốn ranh giới:

1. **Người dùng → Orders API:** xác thực người gọi và kiểm tra họ có quyền với đơn hàng cụ thể nào. Token người dùng không đồng nghĩa tài khoản DB.
2. **Orders API → hệ điều hành/container:** process có thể truy cập tệp, secret, socket, mạng và các tài nguyên nào.
3. **Process → cơ sở dữ liệu:** danh tính DB có thể chạy những lệnh và thao tác trên những đối tượng nào.
4. **Các vai trò công việc khác nhau → DB:** báo cáo, cập nhật nghiệp vụ, tạo hóa đơn và migration cần mức quyền khác nhau; không nên dùng chung account chỉ vì cùng truy cập một DB.

Không nên mặc định mạng nội bộ hay container là vùng tin cậy tuyệt đối. Một lỗ hổng ở API, thư viện, worker hoặc quy trình triển khai có thể khiến lệnh thực thi với **quyền thực tế của process** và thông tin xác thực DB mà process sử dụng.

## 3. Nguyên tắc thiết kế một tập quyền tối thiểu

Khi cấp quyền, hãy ghi rõ các chiều sau:

| Chiều | Câu hỏi | Ví dụ |
|---|---|---|
| **Chủ thể** | Process, service account, DB role hoặc người vận hành nào cần quyền? | `orders-api`, `invoice-worker`, `report-job` |
| **Tài nguyên** | Đối tượng nào cần thao tác? | Bảng `sales.orders`, một bucket hóa đơn, thư mục `/tmp` |
| **Hành động** | Đọc, tạo, cập nhật, xóa, chạy hàm hay thay đổi cấu trúc? | `SELECT`, `UPDATE(status)`, ghi tệp tạm |
| **Phạm vi** | Tenant, tập bản ghi, cột, nhánh đường dẫn hoặc namespace nào? | Chỉ đơn hàng của tenant đã được xác minh |
| **Điều kiện** | Yêu cầu quyền người dùng, trạng thái nghiệp vụ hay nguồn đáng tin nào? | Chỉ đổi `PENDING → PAID` sau xác minh thanh toán |
| **Thời gian** | Cần quyền thường trực hay chỉ trong một lần chạy? | Migration được kích hoạt trong cửa sổ triển khai |
| **Thu hồi và quan sát** | Ai có thể thu hồi, cách phát hiện sử dụng bất thường? | Đổi credential, audit thay đổi schema, cảnh báo truy xuất rộng |

Một quyền chỉ là **tối thiểu** khi có lý do gắn với nhiệm vụ và đã xem xét phạm vi. Ví dụ, `SELECT` trên một bảng chứa dữ liệu của mọi tenant tuy là quyền “chỉ đọc” nhưng vẫn có thể quá rộng đối với worker chỉ cần đọc đơn hàng đang xử lý.

### Quyền hiệu lực khác quyền khai báo

Tập quyền hiệu lực có thể đến từ nhiều nơi: nhóm OS, quyền file, Linux capabilities, role kế thừa trong DB, quyền `PUBLIC`, quyền sở hữu đối tượng, chính sách RLS, service account của nền tảng, token được mount vào container và credential còn tồn tại từ tác vụ khác.

Vì vậy cần đánh giá **quyền thực tế mà process có thể sử dụng**, kể cả qua role membership, bí mật truy cập được và đường gọi tới service có quyền cao, không chỉ đọc một dòng cấu hình `runAsNonRoot: true` hoặc một câu lệnh `GRANT SELECT`.

## 4. Thiết kế quyền của process

### 4.1. Chạy dưới danh tính riêng, tránh quyền quản trị

Process ứng dụng thông thường không cần chạy bằng root/Administrator. Chạy dưới danh tính riêng giúp giới hạn khả năng sửa tệp hệ thống, cài dịch vụ, thay đổi mạng hay đọc dữ liệu của tiến trình khác. Với hệ thống có nhiều dịch vụ, nên cân nhắc **mỗi dịch vụ một OS identity hoặc sandbox phù hợp**, tránh dùng một user sở hữu mọi file và secret.

Ví dụ một process đọc yêu cầu HTTP và ghi tệp tạm có thể cần:

- Đọc mã/chương trình và những tệp cấu hình đã cấp quyền.
- Ghi vào một thư mục tạm hoặc thư mục trạng thái riêng, với quota/giới hạn phù hợp.
- Tạo kết nối mạng đến DB và các dependency được cho phép.
- Truy cập một credential chỉ dùng cho chính dịch vụ đó.

Process này **không cần** khả năng sửa file thực thi của mình, đọc secret của dịch vụ khác, gắn filesystem host, tải module kernel, điều khiển container runtime hay thay đổi toàn bộ firewall.

**Quy tắc thiết kế:** Tách tài nguyên cần *đọc* với tài nguyên cần *ghi*. Đường mã và cấu hình có thể chỉ đọc; thư mục dữ liệu tạm được ghi theo phạm vi hẹp. Khi không cần ghi filesystem, triển khai root filesystem chỉ đọc và tạo những vùng ghi riêng.

### 4.2. Giới hạn quyền hệ điều hành, capabilities và tài nguyên

Các cơ chế thường gặp (tùy nền tảng) gồm:

| Cơ chế | Mục tiêu | Cần kiểm chứng |
|---|---|---|
| **OS user/group riêng** | Tách quyền truy cập tệp và tiến trình | Service không đọc được secret/thư mục của service khác |
| **File/ACL permission** | Chỉ cấp quyền đọc/ghi theo đường dẫn và chủ thể | Không có quyền ghi thư mục chứa code hay cấu hình bảo mật |
| **Linux capabilities** | Chia nhỏ một số đặc quyền của root | Bỏ capabilities không cần; không cấp `SYS_ADMIN` chỉ để xử lý lỗi |
| **No-new-privileges** | Hạn chế việc chương trình tạo đặc quyền mới qua exec | Process không thể leo quyền qua cơ chế kế thừa đặc quyền được ngăn chặn |
| **seccomp/LSM** | Thu hẹp các system call hoặc hành vi OS được phép | Chính sách tương thích chức năng nhưng vẫn chặn thao tác không cần |
| **Namespaces/container sandbox** | Cô lập tiến trình, hệ thống file và tài nguyên | Không mount socket quản trị/host path nhạy cảm, không bật privileged |
| **Network segmentation/egress** | Giảm địa chỉ và cổng process có thể truy cập | Chỉ kết nối các dịch vụ, cổng và đích cần thiết |
| **CPU/RAM/PID/FD limits** | Tránh một tiến trình lỗi hoặc bị lạm dụng làm cạn tài nguyên | Có giới hạn, timeout và giám sát khi đạt ngưỡng |

Đây là các lớp phòng vệ bổ sung. Một container chạy không phải root **không tự bảo đảm** container đã được cô lập khỏi host nếu vẫn được gắn Docker socket, hostPath nhạy cảm hoặc có cấu hình quyền rộng. Ngược lại, file permission tốt cũng không thay thế việc giới hạn egress nếu process có thể gửi dữ liệu ra ngoài.

### 4.3. Ví dụ cấu hình process trong Kubernetes

Cấu hình sau chỉ minh họa cách biểu đạt một phần quyền runtime. Tên image, UID và khả năng ghi file phải được điều chỉnh theo ứng dụng thực tế:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      automountServiceAccountToken: false # Nếu không cần gọi Kubernetes API
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
      containers:
        - name: api
          image: registry.example.local/orders-api:1.0 # Địa chỉ minh họa
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
          volumeMounts:
            - name: temp-data
              mountPath: /tmp
      volumes:
        - name: temp-data
          emptyDir:
            sizeLimit: 128Mi
```

**Đánh giá thiết kế, không sao chép máy móc:**

- UID/GID phải tương thích quyền của image, thư mục chạy và thư mục ghi; nếu không, ứng dụng có thể lỗi vì không truy cập được tệp cần thiết.
- `automountServiceAccountToken: false` phù hợp khi ứng dụng không cần truy cập Kubernetes API. Nếu cần, cấp service account với RBAC tối thiểu thay vì dùng một danh tính quản trị.
- `readOnlyRootFilesystem` chỉ có ích khi vùng ghi thực tế đã được xác định; volume tạm cũng cần giới hạn và kiểm soát dữ liệu nhạy cảm.
- Chính sách mạng, bảo vệ secret, admission policies, cấu hình pod/container runtime và giới hạn tài nguyên cần được đánh giá riêng; các tùy chọn trên chưa tạo thành bản triển khai hoàn chỉnh.
- Việc cấu hình `runAsNonRoot` chỉ nói về danh tính process, **không giới hạn các quyền tài khoản DB được lưu trong secret của process**.

## 5. Quyền của database account

### 5.1. Tài khoản kết nối không nên là owner hoặc superuser

Một lỗi thiết kế phổ biến là ứng dụng dùng tài khoản tạo database hoặc migration để chạy mọi truy vấn ở production. Tài khoản này có thể tạo/xóa bảng, thay đổi schema, cấp quyền cho role khác hoặc bỏ qua một số cơ chế bảo vệ. Nếu process bị chiếm quyền, kẻ tấn công được hưởng chính khả năng đó.

Hãy phân biệt các nhóm:

| Nhóm tài khoản/role | Công việc | Quyền mục tiêu |
|---|---|---|
| **Application API** | Truy vấn và cập nhật dữ liệu nghiệp vụ | Chỉ `SELECT/INSERT/UPDATE/DELETE` cần thiết trên các đối tượng, cột hoặc hàm phù hợp |
| **Read-only report** | Truy vấn thống kê được phép | Chỉ đọc view/bảng tổng hợp được duyệt; không sửa dữ liệu hoặc schema |
| **Background worker** | Thực hiện một loại tác vụ cụ thể | Chỉ tài nguyên và thao tác cần cho tác vụ |
| **Schema migration** | Thay đổi cấu trúc theo kế hoạch | DDL/quyền sở hữu đối tượng phù hợp trong giai đoạn triển khai; không dùng làm credential thường trực của API |
| **Database administration** | Bảo trì, quản lý role, sao lưu/phục hồi | Quyền quản trị chỉ dành cho người/quy trình có thẩm quyền, có kiểm soát và kiểm toán |
| **Emergency access** | Phục hồi sự cố đã được cho phép | Tạm thời, có phê duyệt, giới hạn thời gian, ghi dấu và thu hồi sau dùng |

Với một DBMS cụ thể, tên role và cách thực thi khác nhau: PostgreSQL dùng `GRANT`, role membership, ownership và Row-Level Security; MySQL, SQL Server, Oracle hoặc managed database có mô hình và mặc định riêng. Phải tra cứu chính sách tương ứng khi triển khai. Nguyên tắc chung vẫn là **không cấp đặc quyền rộng vì một tác vụ hiếm gặp**.

### 5.2. Thiết kế quyền ở mức đối tượng và hành động

Phân biệt các quyền:

- **Quyền kết nối/schema:** cho phép mở kết nối, tìm thấy hoặc sử dụng đối tượng; chưa đồng nghĩa được đọc hay sửa mọi bảng.
- **DML (Data Manipulation Language):** `SELECT`, `INSERT`, `UPDATE`, `DELETE` trên các bảng hoặc cột cần thiết.
- **Thực thi hàm/procedure:** có thể thay đổi dữ liệu hoặc thực hiện hành động với quyền người sở hữu; phải kiểm tra tác dụng thực tế.
- **DDL/quản trị:** `CREATE`, `ALTER`, `DROP`, cấp quyền, quản lý role, mở rộng hệ thống; tách khỏi tài khoản xử lý request.
- **Quyền theo hàng/tenant:** một account chỉ có `SELECT` trên bảng vẫn có thể xem mọi hàng nếu không có chính sách giới hạn dữ liệu tương ứng.

Không nên dùng `GRANT ALL`, quyền sở hữu mọi bảng, `SUPERUSER`, `DB_OWNER` hoặc tương đương cho code nghiệp vụ vì thuận tiện phát triển. Việc thiếu quyền phải được phát hiện qua kiểm thử luồng cần thiết và xử lý bằng **một quyền được biện minh**, không mở rộng thành toàn bộ quyền quản trị.

## 6. Ma trận quyền minh họa cho một hệ thống đơn hàng

Giả sử ứng dụng có Orders API, worker tạo hóa đơn, job báo cáo và job migration. Ma trận này là **đầu ra thiết kế** để nhóm triển khai cụ thể hóa:

| Chủ thể | OS/process được phép | DB được phép | Không được phép |
|---|---|---|---|
| `orders-api` | Chạy dưới user riêng; đọc cấu hình của mình, ghi thư mục tạm giới hạn; gọi DB và API thanh toán cần thiết | Đọc trường đơn hàng cần hiển thị; tạo đơn; cập nhật trạng thái theo quy trình | Đọc secret worker khác, sửa file thực thi, xóa schema, quản lý DB role |
| `invoice-worker` | Đọc sự kiện tạo hóa đơn; ghi kết quả trong kho hóa đơn riêng; không cần quản trị host | Đọc đơn hàng cần xuất hóa đơn; ghi metadata hóa đơn | Đọc toàn bộ dữ liệu khách hàng ngoài phạm vi; thay đổi quyền người dùng |
| `report-job` | Chạy định kỳ với danh tính riêng; ghi báo cáo vào kho đã cấp phép | Chỉ `SELECT` các view/tổng hợp đã duyệt | `INSERT/UPDATE/DELETE`, sửa bảng và cấp quyền |
| `schema-migrator` | Chạy ở bước triển khai có kiểm soát; nhận credential riêng, thời hạn sử dụng ngắn | Chỉ DDL/phạm vi schema được quản lý theo quy trình | Dùng làm credential của API khi phục vụ request |
| `db-admin` | Truy cập qua kênh quản trị có xác thực và kiểm toán | Các tác vụ vận hành được phê duyệt | Đăng nhập bằng credential admin từ tiến trình nghiệp vụ thường trực |

Ma trận giúp kiểm tra hai lớp: nếu API bị khai thác, nó vẫn **không có quyền OS để đọc mọi bí mật** và **không có quyền DB để xóa schema**. Nếu báo cáo cần thêm một trường, chỉ thay quyền ở đúng đối tượng cần thiết sau review, không đổi mọi account thành owner.

### 6.1. Quyền theo hàng vẫn là một vấn đề riêng

Account `orders-api` có thể cần đọc dữ liệu của nhiều tenant để phục vụ ứng dụng đa khách hàng. Khi đó DB role theo dịch vụ là một ranh giới hạn chế **quyền của process**, nhưng **không tự phân quyền cho từng người dùng cuối**.

Ví dụ:

```sql
-- Minh họa truy vấn có điều kiện tenant lấy từ ngữ cảnh đã xác minh.
SELECT id, tenant_id, status, total
FROM sales.orders
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id;
```

Điều kiện này hữu ích, nhưng chưa chứng minh mọi người trong tenant đều được xem mọi đơn. Chính sách quyền theo đối tượng, quan hệ sở hữu và trạng thái nghiệp vụ vẫn cần được kiểm tra ở nơi có thẩm quyền. Nếu API có lỗi SQL injection hoặc tự cho chạy truy vấn tùy ý, quyền role DB và cơ chế cô lập theo hàng thích hợp giúp giới hạn tác động; chúng không thay thế việc xử lý đầu vào an toàn.

## 7. Ví dụ phân quyền PostgreSQL theo role

Đoạn SQL dưới đây minh họa **cấp quyền có chọn lọc**; tên DB, schema, cột và role giả định để giải thích. Không phải script triển khai sản xuất hoàn chỉnh.

```sql
-- Role tập hợp quyền, không dùng trực tiếp để đăng nhập.
CREATE ROLE orders_data_access NOLOGIN;

-- Role đăng nhập riêng cho Orders API.
CREATE ROLE orders_api LOGIN;

-- Quyền kết nối và truy cập schema phù hợp.
GRANT CONNECT ON DATABASE shopdb TO orders_api;
GRANT USAGE ON SCHEMA sales TO orders_data_access;

-- Chỉ chọn các cột cần thiết cho luồng minh họa.
GRANT SELECT (id, tenant_id, status, total)
    ON TABLE sales.orders TO orders_data_access;

-- Chỉ thay đổi trường được phép ở cấp DB; policy nghiệp vụ
-- và quyền trên từng hàng vẫn cần cơ chế kiểm soát riêng.
GRANT UPDATE (status)
    ON TABLE sales.orders TO orders_data_access;

-- Account API được thừa hưởng tập quyền đã duyệt.
GRANT orders_data_access TO orders_api;
```

**Giới hạn của ví dụ cần hiểu đúng:**

1. SQL này chưa cấp quyền `INSERT` vì chỉ minh họa luồng đọc và cập nhật trạng thái. Một API thực tế cần phân tách thêm các thao tác tạo đơn, cập nhật và quyền với bảng liên quan, chỉ sau khi xác định nghiệp vụ.
2. `UPDATE(status)` giới hạn cột có thể sửa, **không tự giới hạn hàng nào được sửa** và không ngăn chuyển trạng thái nghiệp vụ sai. Khi biểu thức cập nhật đọc các cột khác, DBMS cũng có thể đòi hỏi quyền `SELECT` tương ứng.
3. Quyền có thể đến từ role khác, quyền đối tượng đang sở hữu, quyền mặc định dành cho `PUBLIC` hoặc các grant trước đây. Cần **kiểm kê toàn bộ quyền hiệu lực**, tránh đánh giá chỉ một script mới.
4. Không đặt mật khẩu hoặc secret cố định trong tài liệu/script. Cơ chế tạo credential, phân phối và xoay vòng cần thuộc một quy trình bảo vệ riêng.
5. Một DB account có thể vẫn cần quyền trên sequence, view, hàm hoặc bảng liên quan để hoàn thành tác vụ. Mỗi quyền bổ sung phải có lý do và kiểm thử; tránh dùng `ALL PRIVILEGES` để sửa nhanh lỗi.
6. Khi tạo bảng mới, quyền mặc định và chính sách grant phải được review. Không nên tự động cấp quyền trên **mọi bảng tương lai** nếu trách nhiệm của service không bao phủ chúng.

### 7.1. Phân quyền riêng cho báo cáo

Tạo role chỉ đọc một view tổng hợp đã được thẩm định, thay vì cấp `SELECT` toàn bộ bảng dữ liệu khách hàng:

```sql
CREATE ROLE report_view_reader NOLOGIN;
CREATE ROLE reporting_job LOGIN;

GRANT CONNECT ON DATABASE shopdb TO reporting_job;
GRANT USAGE ON SCHEMA reports TO report_view_reader;
GRANT SELECT ON TABLE reports.daily_order_summary TO report_view_reader;
GRANT report_view_reader TO reporting_job;
```

View phải được thiết kế để chỉ trả cột và dữ liệu được phép; cần kiểm tra quyền của chủ sở hữu view, các cơ chế `security_invoker` nếu dùng, chính sách RLS liên quan và quyền của hàm mà view gọi. Cấp quyền một view không tự đảm bảo dữ liệu bên dưới đã được lọc đúng theo người dùng hoặc tenant.

### 7.2. Tách migration khỏi quyền thường trực

Tác vụ migration thường cần tạo hoặc thay đổi đối tượng trong schema. Thiết kế nên dùng tài khoản riêng với phạm vi quản lý đối tượng cần thiết, chỉ kích hoạt trong quy trình deploy được phê duyệt và kiểm toán. Ứng dụng xử lý request **không cần** sở hữu schema hoặc có quyền tạo role chỉ để chạy mã nghiệp vụ.

Nếu schema migration thất bại, không cấp quyền DDL cho Orders API để “chạy tiếp cho kịp”. Cần dừng triển khai ở trạng thái kiểm soát được, đối soát phiên bản schema và phục hồi theo quy trình, để tài khoản runtime không bị mở rộng quyền lâu dài.

## 8. Tránh hiểu sai: DB account ít quyền chưa đủ chống truy cập chéo tenant

Trong ứng dụng nhiều tenant, các cơ chế thường phối hợp:

| Tầng | Điều gì được kiểm soát? | Giới hạn nếu đứng một mình |
|---|---|---|
| API authorization | Người dùng có quyền gì với đơn hàng và thao tác? | Một bug có thể bỏ qua kiểm tra trên một endpoint |
| Query có điều kiện tenant | Giới hạn dữ liệu được truy xuất theo tenant tin cậy | Có thể bị thiếu điều kiện ở truy vấn khác hoặc truyền tenant sai |
| DB role ít quyền | Chỉ cho phép account gọi những thao tác và đối tượng cần thiết | Account vẫn có thể đọc nhiều hàng trong bảng được cấp quyền |
| Row-Level Security (RLS), nếu phù hợp | Đưa một số điều kiện truy cập hàng xuống DBMS | Cần chính sách đúng, quản lý context tin cậy và xử lý trường hợp bypass |
| Kho và secret được cô lập | Hạn chế dữ liệu/key/process có thể truy cập ngoài DB | Không tự sửa được lỗi API trả dữ liệu cho sai người |

Với PostgreSQL, RLS thường cần xem kỹ **quyền owner**, role có `BYPASSRLS`, chính sách `USING/WITH CHECK` và quyền của các function. Một thiết kế dựa hoàn toàn vào biến session do chính ứng dụng được phép tự đặt thành `tenant_id` có thể không bảo vệ khỏi trường hợp process bị xâm nhập và tự đặt giá trị tenant khác. Cần xác định rõ **mức độ đe dọa**: RLS đang bảo vệ khỏi lỗi truy vấn thông thường, lỗi logic tenant hay cả process bị chiếm quyền? Những mục tiêu khác nhau có thể đòi hỏi cách phân tách account/role và nguồn ngữ cảnh khác nhau.

**Không phải hệ thống nào cũng cần một DB account riêng cho từng người dùng cuối.** Kiến trúc dùng connection pool và service account vẫn có thể phù hợp, nhưng phải thiết kế phân quyền theo người dùng ở tầng ứng dụng và cơ chế bảo vệ dữ liệu bổ sung theo rủi ro. Quan trọng là không tuyên bố “đã có role SELECT, nên đã có least privilege” khi truy cập thực tế còn quá rộng.

## 9. Khi một process bị chiếm quyền: giới hạn bán kính ảnh hưởng

Phân tích tình huống Orders API bị khai thác để chạy một số lệnh trong ngữ cảnh process. Đây là cách kiểm chứng trực quan giá trị của hai lớp quyền.

```mermaid
flowchart TD
    X["Lỗ hổng trong Orders API"] --> P["Mã chạy với quyền của process"]
    P --> O["Thử đọc file / secret / socket host"]
    P --> N["Thử gọi hệ thống khác qua mạng"]
    P --> D["Dùng credential DB của Orders API"]
    O --> OS{"OS / container permission"}
    N --> NP{"Egress / network policy"}
    D --> DB{"DB GRANT / role / chính sách dữ liệu"}
    OS -->|"Bị giới hạn"| L["Phạm vi ảnh hưởng thu hẹp"]
    NP -->|"Bị giới hạn"| L
    DB -->|"Bị giới hạn"| L
```

Các lớp có tác dụng thực tế nếu:

- Process không phải root, không có khả năng sửa cấu hình, đọc secret của job khác hoặc truy cập container runtime.
- Không có đường mạng mặc định đến mọi hệ thống nội bộ; chỉ các dependency cần thiết được phép kết nối.
- DB credential chỉ cho các thao tác được duyệt; không thể `DROP TABLE`, cấp quyền cho role khác hoặc đọc bảng ngoài trách nhiệm.
- Những bản ghi người dùng/tenant vẫn có kiểm tra quyền nghiệp vụ và giới hạn dữ liệu tương ứng.
- Hành vi bất thường được ghi nhận và có khả năng thu hồi credential, cô lập process, phục hồi dữ liệu.

**Giới hạn cần nói rõ:** Nếu kẻ tấn công có toàn quyền thực thi mã trong một service account được phép đọc bảng có dữ liệu nhiều tenant, họ vẫn có thể lạm dụng chính quyền đọc hợp lệ đó. Least privilege giúp **giảm** tác động, không xóa mọi rủi ro. Khi dữ liệu quá nhạy cảm, cần cân nhắc phân tách dịch vụ hoặc tài khoản theo vùng dữ liệu, bảo vệ khóa, phê duyệt nghiệp vụ và kiểm soát truy cập chặt hơn.

## 10. Vòng đời quyền: cấp, dùng, kiểm tra và thu hồi

Quyền tối thiểu là một **trạng thái cần duy trì**, không chỉ là cấu hình ban đầu. Tài khoản và nhiệm vụ có thể thay đổi; quyền tạm thời thường có nguy cơ tồn tại lâu hơn cần thiết.

### 10.1. Cấp quyền theo nhu cầu và bằng chứng

Với yêu cầu “job báo cáo cần truy cập thêm bảng”, người thiết kế nên yêu cầu:

1. Tên job, owner, mục tiêu và trường dữ liệu cần dùng.
2. Hành động cần thiết: chỉ `SELECT`, có thể từ view đã lọc thay vì bảng gốc không?
3. Phạm vi dữ liệu: tenant, ngày, trường nhạy cảm, loại hồ sơ.
4. Thời gian sử dụng: luôn chạy theo lịch hay chỉ phân tích một lần?
5. Rủi ro nếu credential bị lộ; phương án giảm quyền và cách kiểm thử.

Sau khi thống nhất, cấp đúng quyền và kiểm tra rằng job hoạt động. Một lỗi `permission denied` là tín hiệu để xem lại nhu cầu, **không phải căn cứ cấp `SUPERUSER` hoặc `GRANT ALL`**.

### 10.2. Quản lý secret và phiên kết nối

Credential DB là một quyền mang theo: process đọc được credential thì có thể dùng quyền DB. Vì vậy:

- Tách credential theo service và môi trường; không dùng chung account production của nhiều workload.
- Lưu và phân phối qua cơ chế quản lý secret phù hợp; chỉ process được phép mới đọc được, có quyền truy cập được ghi nhận.
- Dùng kết nối được mã hóa và xác minh máy chủ theo yêu cầu; tránh tắt xác thực TLS khi có sự cố.
- Xoay vòng/thu hồi credential có kế hoạch, gồm cả connection pool và các phiên cũ có thể còn tồn tại.
- Không ghi secret vào log, biến cấu hình công khai, repository hoặc thông báo lỗi.
- Xét dùng danh tính workload và credential ngắn hạn khi hạ tầng hỗ trợ, nhưng vẫn phải giới hạn quyền role DB.

### 10.3. Đặc quyền tạm thời và thao tác khẩn cấp

Có những tình huống cần nâng quyền: migration, sửa dữ liệu theo phiếu thay đổi, cứu hộ khi sự cố. Giải pháp là **cơ chế nâng quyền có kiểm soát**, không giữ đặc quyền cao cho runtime thường trực:

- Yêu cầu và phê duyệt rõ lý do, phạm vi và thời hạn.
- Sử dụng danh tính riêng, xác thực mạnh, kênh quản trị được bảo vệ.
- Ghi lại hành động, kết quả và người chịu trách nhiệm; giám sát thao tác nhạy cảm.
- Thu hồi quyền sau khi hoàn thành; kiểm tra còn phiên/credential tồn tại hay không.
- Có quy trình khôi phục an toàn nếu tác vụ thất bại giữa chừng.

## 11. Fail secure khi thiếu quyền hoặc dependency lỗi

Kiểm soát quyền và thiết kế xử lý lỗi phải nhất quán. Khi service bắt đầu chạy, phát hiện thiếu quyền, policy DB không phản hồi hoặc credential đã hết hiệu lực, không tự động chuyển sang một tài khoản có quyền rộng hơn.

| Tình huống | Hành vi không nên xảy ra | Hành vi kiến trúc phù hợp |
|---|---|---|
| API gặp `permission denied` khi truy vấn | Retry bằng account owner/superuser lưu sẵn | Trả lỗi có kiểm soát, ghi nhận thiếu quyền, sửa grant qua quy trình review |
| Credential DB hết hạn | Dùng mật khẩu hardcode dự phòng hoặc hạ yêu cầu TLS | Tạm không thực hiện thao tác cần DB, báo lỗi, phục hồi/đổi credential |
| Tác vụ migration lỗi giữa chừng | Cho runtime API quyền DDL để tự hoàn thành | Dừng hoặc rollback/đối soát theo thiết kế migration |
| Process không thể ghi tệp tạm | Mount toàn bộ filesystem host ở chế độ ghi | Cấp vùng ghi nhỏ, đúng UID/GID và quota; giữ phần còn lại chỉ đọc |
| DB policy hoặc ngữ cảnh tenant không xác định | Bỏ lọc tenant để “không chặn người dùng” | Không trả dữ liệu riêng tư; ghi nhận sự cố, kiểm chứng lại quyền |
| Worker bị chậm hoặc retry | Cấp quyền toàn bộ dữ liệu để tránh lỗi quyền ở job con | Giữ danh tính và phạm vi tác vụ, giới hạn retry và quyền |
| Account báo cáo cần dữ liệu mới | Tạm cấp `SELECT` mọi schema | Thẩm định trường dữ liệu, tạo view/quyền chuyên biệt rồi kiểm tra |

**Fail secure không đồng nghĩa mất khả dụng vĩnh viễn.** Thiết kế cần phục hồi bằng cách sửa cấu hình, cấp một quyền đúng nhu cầu, khởi động lại phiên hoặc chạy lại tác vụ có kiểm soát. Điều phải giữ là lỗi không biến thành đặc quyền ngoài chính sách.

## 12. Review quyết định kiến trúc bằng ADR ngắn

**Bối cảnh:** Một ứng dụng đơn hàng hiện dùng một process chạy với quyền quản trị trong container và tài khoản DB có quyền owner của toàn schema. Nhóm muốn dùng account này cho cả API, job báo cáo và migration để giảm công sức cấu hình.

| Trường | Nội dung |
|---|---|
| **Tài sản** | Đơn hàng và thông tin khách hàng; quyền quản lý DB schema; secret của các service |
| **Rủi ro** | Chiếm Orders API có thể đọc/sửa toàn DB, thay đổi schema, hoặc truy cập secret/host qua quyền process |
| **Phương án A** | Giữ một OS/DB identity có quyền cao dùng chung |
| **Phương án B** | Tách process identity và DB role theo API/worker/report/migration, cấp quyền theo hành động và dữ liệu |
| **Quyết định** | Chọn B; ưu tiên xác định ma trận quyền và kiểm thử đường truy cập thật |
| **Lợi ích bảo mật** | Giảm quyền process đối với host và giảm hành động DB khả thi nếu một service bị khai thác |
| **Đánh đổi** | Cần thêm quy trình quản lý role/secret, xử lý quyền thiếu và kiểm thử thay đổi schema |
| **Điểm chưa giải quyết** | Nếu API vẫn đọc dữ liệu nhiều tenant, cần phân quyền theo người dùng và kiểm soát theo hàng; chỉ tách role chưa đủ |
| **Bằng chứng** | API chạy với quyền không phải root; thử đọc secret khác bị từ chối; thử DDL bằng account API thất bại; job report không ghi dữ liệu; API vẫn hoàn thành use case hợp lệ |
| **Rủi ro còn lại** | Lỗ hổng nghiệp vụ, credential bị lộ, lỗi DBMS hoặc cấp sai quyền vẫn có thể gây ảnh hưởng; cần quan sát và thu hồi |

### 12.1. Các câu hỏi review quan trọng

- Nếu mã của process bị thay thế trong một phút, process có thể đọc hoặc thay đổi những tài nguyên nào bằng **quyền đang có**?
- Nếu credential DB bị lộ, attacker có thể chạy câu lệnh nào mà không cần bypass chính sách?
- Có thể loại bỏ quyền nào mà không mất chức năng hợp lệ? Có thể thay bảng gốc bằng view hoặc procedure giới hạn không?
- Quyền nào được cấp vĩnh viễn chỉ vì migration hoặc xử lý sự cố hiếm gặp?
- Nếu một biện pháp fail, lớp độc lập nào còn hạn chế tác hại (DB grant, chính sách tenant, giới hạn OS, phân đoạn mạng)?
- Các lớp bảo vệ có chia sẻ cùng secret quản trị hoặc cùng đường bypass nào không?

## 13. Kiểm chứng trước triển khai: kiểm tra quyền bằng hành vi

Không chỉ đọc tài liệu cấu hình. Cần chạy các phép thử với **đúng danh tính runtime** trong môi trường được kiểm soát.

| Bài thử | Hành động | Kết quả mong đợi |
|---|---|---|
| Quyền process | Dùng danh tính API thử ghi vào thư mục chứa mã/chương trình | Bị từ chối |
| Phân tách secret | Dùng process API thử đọc credential của reporting job | Bị từ chối |
| Quyền hệ thống | Thử thao tác không cần thiết như mount filesystem hoặc truy cập socket quản trị | Bị từ chối theo sandbox và cấu hình triển khai |
| Quyền kết nối DB | Dùng credential report job kết nối tới DB/scope không được duyệt | Không được phép ngoài phạm vi đã cấp |
| Quyền dữ liệu | Dùng report job thử `UPDATE` hoặc `DELETE` bản ghi | Bị từ chối |
| Quyền DDL | Dùng account API thử `ALTER/DROP TABLE` | Bị từ chối |
| Quyền theo cột | Account chỉ đọc view/bảng/cột đã duyệt thử truy xuất cột nhạy cảm khác | Bị từ chối hoặc không xuất hiện trong view được phép |
| Phân tách tenant | Token user tenant A gọi API đọc đơn tenant B | Không trả dữ liệu, dù process dùng một DB connection pool |
| Credential hết hạn | Thu hồi/đổi credential thử trong môi trường kiểm thử | Yêu cầu lỗi an toàn, không tự dùng account rộng |
| Migration | Chạy migration bằng account chuyên biệt và tắt credential sau bước triển khai | Migration đúng phạm vi; runtime vẫn không có DDL |

Cần kiểm tra **quyền hiệu lực** sau khi tính role membership, đối tượng kế thừa, quyền `PUBLIC`, quyền owner và grant cũ. Trường hợp DB có RLS hoặc view, kiểm thử dưới đúng account và ngữ cảnh tenant thực tế; đừng chỉ chạy bằng tài khoản admin vì account đó có thể có quyền bỏ qua kiểm soát.

Kiểm chứng cần bao gồm cả **đường hợp lệ**: nếu hạn quyền khiến nghiệp vụ phải chạy bằng tài khoản quản trị để khắc phục, thiết kế chưa đạt. Mục tiêu là tập quyền đủ cho chức năng cần thiết và không đủ cho hành động ngoài phạm vi.

## 14. Bài tập tình huống

Một hệ thống quản lý tài liệu có ba process:

- `upload-api` nhận tệp và tạo metadata.
- `preview-worker` tạo bản xem trước từ tệp chưa đáng tin.
- `report-job` lập thống kê số lượng tệp theo ngày.

Cả ba hiện chạy cùng OS user, đều có quyền ghi thư mục chứa mã, cùng dùng một DB account có `SELECT/INSERT/UPDATE/DELETE` trên mọi bảng và quyền thay đổi schema. Người dùng có thể gửi tệp tùy ý vào `preview-worker`.

**Yêu cầu:** Thiết kế lại quyền theo least privilege.

1. `preview-worker` cần quyền gì trên filesystem, network, DB, kho tệp và bí mật? Quyền nào nên loại bỏ?
2. `report-job` chỉ cần tổng hợp, vậy vì sao `SELECT` toàn bộ bảng vẫn có thể là quá rộng?
3. Nên tách account migration và account runtime như thế nào?
4. Nếu worker bị chiếm quyền qua một tệp không an toàn, các lớp bảo vệ nào còn giới hạn được tác động?
5. Cần làm gì khi service phát sinh lỗi thiếu quyền sau triển khai mà vẫn bảo đảm fail secure?

**Gợi ý thiết kế:**

- `upload-api` chỉ ghi tệp vào vùng cách ly và metadata cho phạm vi người dùng đã được xác minh; không có quyền tự công khai mọi tệp.
- `preview-worker` chạy dưới danh tính process riêng, hạn chế filesystem, CPU/bộ nhớ, network và kho; chỉ đọc tệp cần xử lý, ghi bản xem trước ở vùng được phép; không có quyền admin hoặc thay đổi chính sách phát hành.
- `report-job` chỉ đọc view/bảng thống kê cần thiết, không có DML ghi hoặc DDL; tránh truy xuất nội dung tệp hoặc dữ liệu định danh ngoài nhu cầu.
- Migration có account/công việc và quy trình riêng; credential runtime không mang quyền thay đổi schema.
- Khi thiếu quyền, ghi nhận lỗi và cập nhật ma trận quyền qua review; không dùng credential rộng làm đường dự phòng. Kiểm tra rằng tệp chưa duyệt vẫn cách ly và quyền người dùng vẫn được thực thi.

## 15. Checklist thực hành

- [ ] Đã xác định danh tính người dùng cuối, process, service account, database account và các ranh giới tin cậy?
- [ ] Mỗi process có OS identity hoặc sandbox phù hợp, tránh chạy với quyền root/Administrator khi không cần?
- [ ] Đã giới hạn đường dẫn ghi, quyền truy cập tệp, capabilities, mạng và tài nguyên theo nhiệm vụ?
- [ ] Không có socket host, mount hoặc secret ngoài phạm vi mà process có thể truy cập?
- [ ] DB account runtime không có quyền owner/superuser, DDL hoặc quản lý role nếu nghiệp vụ không cần?
- [ ] Các quyền `CONNECT/USAGE/SELECT/INSERT/UPDATE/DELETE/EXECUTE` được cấp đúng đối tượng, cột, chức năng và phạm vi?
- [ ] Đã kiểm kê quyền hiệu lực từ `PUBLIC`, role membership, ownership và grant cũ?
- [ ] Đã phân tách API, worker, report, migration và quyền quản trị khẩn cấp?
- [ ] Đã kiểm tra quyền theo người dùng và tenant; hiểu rõ giới hạn của DB role, view và RLS?
- [ ] Credential được bảo vệ, phân phối riêng, có xoay vòng/thu hồi; không ghi secret vào log hoặc mã nguồn?
- [ ] Nếu thiếu quyền hoặc dependency lỗi, hệ thống không tự nâng quyền hoặc mở phạm vi truy cập?
- [ ] Đã thử cả hành động được phép và bị cấm bằng đúng process/DB account trong môi trường kiểm thử?
- [ ] Đã ghi nhận đánh đổi, rủi ro còn lại, người chịu trách nhiệm và quy trình cập nhật quyền khi chức năng thay đổi?

**Điểm cần nhớ:** Một tiến trình chỉ cần chạy nghiệp vụ thì không nên mang quyền quản trị host; một tài khoản DB chỉ cần đọc/ghi dữ liệu có phạm vi thì không nên mang quyền owner toàn hệ thống. Hãy thiết kế quyền ở cả **process** lẫn **database account**, kiểm kê quyền hiệu lực, phân tách danh tính theo nhiệm vụ, bảo vệ credential và kiểm chứng các thao tác bị từ chối. Least privilege giảm phạm vi thiệt hại khi một thành phần bị xâm nhập và phối hợp cùng mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi an toàn để bảo vệ hệ thống.
