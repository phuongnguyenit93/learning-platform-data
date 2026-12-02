# Kiểm thử cấu hình môi trường

> **Chương:** Kiểm thử và xác minh  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và quyền của chủ thể dữ liệu đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao cùng một mã nguồn vẫn có thể tạo **rủi ro quyền riêng tư khác nhau** ở development, test, staging và production do cấu hình khác nhau.
2. Thiết lập **baseline cấu hình bảo vệ dữ liệu** gồm phân vùng dữ liệu, danh tính truy cập, khóa mã hóa, ghi log, SDK, mục đích theo dõi, retention, backup, export và xử lý yêu cầu quyền dữ liệu.
3. Phân biệt kiểm thử **cấu hình khai báo**, **cấu hình thực tế lúc chạy** và **hành vi xử lý dữ liệu quan sát được**; nhận diện sai lệch cấu hình (configuration drift).
4. Thiết kế các kiểm thử dương tính, âm tính, khi thiếu cấu hình, khi thay đổi môi trường hoặc khi mất kết nối; sử dụng dữ liệu tổng hợp/canary để tránh phát sinh thêm rủi ro.
5. Xây dựng release gate và bằng chứng xác minh phù hợp với Privacy by Design, đồng thời xác định điều kiện cần đánh giá lại tác động quyền riêng tư (DPIA/PIA).

## 1. Vì sao cấu hình môi trường là vấn đề quyền riêng tư?

Một ứng dụng có thể sử dụng cùng một repository nhưng xử lý dữ liệu rất khác nhau giữa các môi trường:

- **Development:** lập trình viên bật debug, dữ liệu test, stub của nhà cung cấp, thời hạn giữ ngắn.
- **Test/CI:** pipeline khởi tạo tự động, chạy nhiều bộ kiểm thử, tạo report/log và thường xuyên hủy tài nguyên.
- **Staging/UAT:** mô phỏng production, tích hợp với đối tác, có người dùng thử và đôi khi có dữ liệu được sao chép từ hệ thống thật.
- **Production:** xử lý dữ liệu cá nhân thực, cần kiểm soát truy cập, mục đích, log, retention, backup, chia sẻ và quyền của chủ thể dữ liệu theo chính sách đã phê duyệt.

**Cấu hình sai có thể làm một luồng dữ liệu hợp lệ trở thành luồng chia sẻ ngoài mục đích.** Ví dụ, staging được cấu hình dùng endpoint analytics của production và gửi email thử nghiệm hoặc tài khoản khách hàng thật; hoặc production bị bật `DEBUG_HTTP_BODY=true` làm thông tin sức khỏe xuất hiện trong log tập trung. Không cần xảy ra xâm nhập mạng để quyền riêng tư bị ảnh hưởng.

Kiểm thử cấu hình môi trường là hoạt động **xác nhận các điều kiện bảo vệ dữ liệu có hiệu lực ở từng môi trường và ở mọi đường chạy quan trọng**, đặc biệt khi hệ thống được triển khai, scale, rollback, rotate secret, thay SDK hoặc đổi cờ tính năng.

### 1.1. Một sai lệch nhỏ có thể tạo tác động lớn

Giả sử production đang có ba cấu hình:

~~~yaml
environment: production
http_debug_log_body: false
analytics_export_enabled: false
customer_data_retention_days: 30
~~~

Trong lúc xử lý sự cố, một nhân viên triển khai thay `http_debug_log_body` thành `true` để xem request. Nếu endpoint nhận địa chỉ, số điện thoại hoặc hồ sơ sức khỏe, hệ thống có thể bắt đầu sao chép dữ liệu ấy vào log, index, cảnh báo và hệ thống của nhà cung cấp APM. Sau khi tắt cờ, **bản sao đã phát sinh vẫn có thể còn tồn tại**. Vì vậy kiểm thử không dừng ở việc phát hiện cờ đã thay đổi mà còn phải kiểm tra *dữ liệu nào thật sự được thu, lưu và chuyển đi*.

## 2. Xác định phạm vi các môi trường và ranh giới dữ liệu

Trước khi viết test, cần có danh mục môi trường và bản đồ luồng dữ liệu. Tên môi trường không đủ bảo đảm an toàn; một namespace gọi là “test” có thể vẫn kết nối tới database production.

| Môi trường | Mục đích | Dữ liệu chấp nhận mặc định | Kiểm soát đặc biệt cần kiểm chứng |
| --- | --- | --- | --- |
| **Local development** | Phát triển và sửa lỗi | Dữ liệu giả hoặc đã được tạo riêng, không dùng dữ liệu thực theo mặc định | Secret riêng; không kết nối nhầm prod; không lưu PII vào terminal, file tạm hoặc ảnh chụp |
| **CI / automated test** | Kiểm thử lặp lại | Dữ liệu synthetic/canary, có thời hạn | Runner, artifact, log và cache có TTL; tránh xuất secret qua kết quả test |
| **Integration test** | Kiểm thử giữa nhiều dịch vụ | Dữ liệu synthetic; đối tác sandbox nếu có | Kiểm tra đúng endpoint, khóa riêng, nội dung gửi và không chuyển sang phía production |
| **Staging / UAT** | Nghiệm thu hành vi gần production | Dữ liệu giả được thiết kế phù hợp; dùng dữ liệu thật chỉ khi được phê duyệt riêng và có kiểm soát | Phân vùng danh tính/kho dữ liệu; kiểm soát quyền người thử; chặn export sang nhà cung cấp thật nếu không được phép |
| **Production** | Cung cấp dịch vụ thực tế | Dữ liệu cần thiết cho mục đích và cơ sở xử lý đã xác định | Cấu hình privacy được phê duyệt, quyền tối thiểu, log có kiểm soát, retention, quyền dữ liệu, khôi phục |
| **Disaster recovery / standby** | Khả năng phục hồi | Bản sao theo chính sách của production | Mã hóa và khóa, khu vực lưu, quyền truy cập, thời hạn, tính nhất quán của quy trình xóa sau restore |

Một số tổ chức có thêm môi trường demo, đào tạo, performance test, blue/green hoặc preview deployment cho từng pull request. Mỗi môi trường mới phải được đăng ký trong danh mục, xác định *có thể nhận dữ liệu thực hay không*, loại dữ liệu, đối tượng truy cập, vị trí xử lý, thời hạn và người chịu trách nhiệm xóa.

### 2.1. Phân tách theo môi trường, tenant và mục đích

Ba lớp phân tách không thay thế nhau:

1. **Theo môi trường:** development không có quyền trực tiếp truy vấn production; sử dụng danh tính workload, database, secret, endpoint và khóa theo môi trường.
2. **Theo tenant/khách hàng:** một môi trường production đa tenant phải bảo vệ dữ liệu giữa các khách hàng, kể cả ở log, cache, object storage, report và backup.
3. **Theo mục đích:** analytics, vận hành, hỗ trợ, quảng cáo hoặc kiểm thử có thể cần luồng dữ liệu và chính sách truy cập/retention khác nhau ngay trong cùng môi trường.

**Không dùng chung production secret cho test** chỉ vì thuận tiện. Một khóa hoặc token có quyền truy cập dữ liệu thật sẽ biến hệ thống test thành đường vào production, đồng thời làm khó việc thu hồi và kiểm toán.

## 3. Kiểm kê những cấu hình ảnh hưởng đến quyền riêng tư

Không phải mọi setting đều mang chữ “privacy”. Một tham số retry, log sampling, cấu hình APM hoặc địa chỉ queue có thể quyết định dữ liệu cá nhân bị giữ trong bao lâu và gửi tới ai.

| Miền cấu hình | Cần kiểm tra gì? | Kịch bản tác động đến cá nhân |
| --- | --- | --- |
| **Kết nối và phân vùng dữ liệu** | DB, object bucket, cache, queue, tenant scope, region | Dữ liệu cá nhân thật xuất hiện trong staging; tenant A thấy hồ sơ tenant B |
| **Quyền và danh tính workload** | IAM, RBAC/ABAC, role, service account, secret scope | Tài khoản debug hoặc runner có quyền đọc hàng loạt hồ sơ thật |
| **Mã hóa và quản lý khóa** | TLS, xác minh hostname, encryption at rest, KMS/key ID, rotation, backup key | Dữ liệu ở bản sao lưu không được bảo vệ hoặc khóa test giải mã được dữ liệu prod |
| **Log, trace, crash và APM** | Log level, body/header capture, user property, masking, sampling, retention | Email, token, vị trí, bệnh lý hoặc ghi chú nhạy cảm bị sao chép sang log/nhà cung cấp |
| **Cookie, SDK, analytics** | Auto-collect, advertising ID, consent state, domain/vendor, purpose flags | Theo dõi diễn ra trước lựa chọn hợp lệ hoặc chia sẻ dữ liệu sang vendor ngoài mục đích |
| **Thông báo và webhook** | Callback URL, email/SMS recipient, event allowlist, API key, queue | Hệ thống staging gửi thông tin đến người dùng thật hay endpoint production của đối tác |
| **Xuất dữ liệu và tích hợp** | Export job, S3 path, CSV, data warehouse, BI tool, data sink | Tệp chứa PII được chia sẻ công khai hoặc xử lý ở khu vực không được phê duyệt |
| **Retention và xóa** | TTL, partition expiry, backup lifecycle, data deletion queue, restore | Dữ liệu tiếp tục được giữ sau khi hết hạn hoặc tái xuất hiện sau khôi phục |
| **Debug / feature flags** | Admin bypass, debug endpoint, test account, request replay, shadow traffic | Người không có quyền xem bản rõ; dữ liệu thật bị replay sang môi trường test |
| **Network egress và khu vực** | Miền/địa chỉ bên nhận, proxy, egress ACL, cloud region | Chuyển dữ liệu qua quốc gia/nhà cung cấp khác mà không được đánh giá |
| **Thiết bị và ứng dụng mobile** | Build flavor, SDK key, app ID, backend URL, crash endpoint | Bản release trỏ tới sandbox hoặc dùng analytics config sai mục đích |

### 3.1. Cấu hình đến từ nhiều nguồn

Một giá trị hiệu lực có thể là kết quả kết hợp của:

- Default trong source code hoặc thư viện.
- File YAML/JSON/TOML trong repository, Helm values, Kustomize hoặc IaC.
- Biến môi trường, secret manager, deployment manifest, ConfigMap hoặc cloud console.
- Feature flag/remote config được đổi sau khi triển khai.
- Cài đặt của vendor analytics/APM, lịch retention ở database và object storage.
- Chính sách runtime của API gateway, ingress, service mesh, browser/mobile SDK.
- Cấu hình backup, logging agent và tác vụ lịch.

**Chỉ kiểm tra file trong Git là chưa đủ.** Một cờ có thể được bật ở remote configuration; một bucket có thể bị đổi chính sách thủ công; một thư viện có thể tự bật thu metadata sau nâng cấp. Cần chứng minh **cấu hình khai báo, cấu hình có hiệu lực và hành vi thực tế thống nhất**.

## 4. Định nghĩa baseline và hợp đồng bảo vệ dữ liệu

Baseline là tập yêu cầu có thể kiểm chứng cho mỗi môi trường. Nó mô tả điều gì **bắt buộc đúng**, điều gì **cấm**, và trường hợp ngoại lệ cần được phê duyệt bằng quy trình riêng.

### 4.1. Mẫu baseline theo thuộc tính

| Thuộc tính | Baseline production minh họa | Baseline test/staging minh họa |
| --- | --- | --- |
| `data_classification` | Dữ liệu theo mục đích được phê duyệt | Synthetic; dữ liệu thật là ngoại lệ cần xét duyệt |
| `credential_scope` | Workload được cấp quyền tối thiểu của prod | Secret riêng, không truy cập prod |
| `debug_body_logging` | Tắt; không tự động mở khi xảy ra lỗi | Tắt theo mặc định; test bằng dữ liệu canary nếu cần |
| `request_header_capture` | Loại `Authorization`, cookie, token, secret | Tương tự; không đưa secret giả vào artifact lâu hạn |
| `tls_validation` | Bắt buộc xác minh chứng chỉ/hostname | Bắt buộc; dùng CA test hợp lệ nếu nội bộ |
| `analytics_auto_collection` | Theo cấu hình mục đích và lựa chọn áp dụng | Tắt hoặc dùng sandbox/vùng dữ liệu riêng |
| `production_data_export` | Chỉ đường đã phê duyệt | Không cho phép mặc định |
| `data_retention` | Theo danh mục mục đích và nghĩa vụ | TTL ngắn cho dữ liệu và artifact test |
| `backup_access` | Mã hóa, quyền tối thiểu, thử restore/xóa hợp lệ | Không trộn với backup production |
| `privacy_request_routing` | Có thể truy xuất/xử lý ở các hệ thống và vendor liên quan | Dùng tài khoản/case thử nghiệm, không gửi thông báo cho người thật |

Các giá trị cụ thể như số ngày giữ log, địa điểm lưu, thuật toán mã hóa hoặc thời hạn chứng chỉ **phải được lấy từ chính sách có hiệu lực của tổ chức và quy định áp dụng**. Bảng trên minh họa cách thiết kế kiểm thử, không áp đặt một con số chung cho mọi hệ thống.

### 4.2. Chính sách nên biểu đạt dưới dạng bất biến (invariants)

Ví dụ:

1. `environment=production` **không thể** đồng thời có `debug_body_logging=true`.
2. Workload `environment=staging` **không được** có database credential, KMS key hoặc endpoint export thuộc production.
3. Bất kỳ event nào gửi tới analytics phải tuân thủ danh mục trường và trạng thái lựa chọn/cơ sở xử lý phù hợp.
4. Không có `Authorization` hoặc session token trong log, APM, alert, file export, kể cả khi xuất hiện exception.
5. Khi người dùng yêu cầu xóa dữ liệu hợp lệ, dữ liệu thuộc phạm vi phải được xử lý tại các kho được kiểm kê theo quy trình và ngoại lệ áp dụng.
6. Mọi cấu hình làm thay đổi mục đích, loại dữ liệu, nhà cung cấp, khu vực xử lý hoặc thời hạn lưu phải đi qua kiểm soát thay đổi và đánh giá lại phù hợp.

Các bất biến này phải có **điểm kiểm thử cụ thể** ở code/IaC, runtime, network, storage hoặc workflow. Một dòng policy “luôn bảo vệ dữ liệu cá nhân” không đủ để viết test tự động.

## 5. Ba lớp kiểm chứng cấu hình

~~~mermaid
flowchart TD
    A["Chính sách và baseline<br/>privacy"] --> B["Kiểm tra khai báo<br/>Git / IaC / manifest"]
    B --> C["Triển khai môi trường"]
    C --> D["Kiểm tra runtime<br/>effective config / IAM / vendor"]
    D --> E["Kiểm tra hành vi<br/>network / log / DB / deletion"]
    E --> F{"Kết quả khớp<br/>baseline?"}
    F -->|"Có"| G["Bằng chứng nghiệm thu<br/>và giám sát drift"]
    F -->|"Không"| H["Chặn phát hành, sửa<br/>và kiểm thử lại"]
    H --> B
~~~

| Lớp | Ví dụ bằng chứng | Giới hạn |
| --- | --- | --- |
| **1. Khai báo (static/IaC)** | Diff Helm/IaC, policy-as-code, schema config, secret reference | File đúng nhưng override lúc chạy có thể sai |
| **2. Hiệu lực (runtime)** | Danh tính workload, endpoint đang kết nối, policy bucket, flags, vendor settings, log pipeline | Cấu hình đúng chưa chứng minh mọi đường xử lý dữ liệu đều an toàn |
| **3. Hành vi (end-to-end)** | Request thật với canary, log sau collector, dữ liệu lưu, kết quả từ chối/xóa, backup restore | Bao phủ một tập kịch bản; cần chạy lại sau thay đổi |

Một kết luận “PASS” vững chắc cần đủ bằng chứng ở các lớp thích hợp với rủi ro. Chẳng hạn kiểm thử `debug_body_logging=false` ở IaC không phát hiện thư viện APM tự động ghi request payload; kiểm tra output thực tế sẽ phát hiện phần chênh này.

## 6. Thiết kế test dương tính, âm tính và trạng thái biên

### 6.1. Test dương tính

Xác nhận cấu hình hợp lệ **cho phép đúng hoạt động cần thiết**:

- Ứng dụng production dùng đúng cơ sở dữ liệu, khóa và endpoint đã được cấp quyền.
- Khi người dùng cho phép một mục đích analytics theo quy trình áp dụng, chỉ những event và trường được phê duyệt mới được gửi.
- Khi người dùng thực hiện yêu cầu xóa hợp lệ, hệ thống xử lý dữ liệu ở các kho trong phạm vi và ghi được bằng chứng phù hợp.
- Khi khôi phục backup, dịch vụ hoạt động và không tái đưa dữ liệu đã được xóa hợp lệ vào luồng vận hành ngoài chính sách.

### 6.2. Test âm tính

Chủ động tạo cấu hình sai **trong môi trường thử nghiệm an toàn** và xác minh hệ thống từ chối:

- Cấu hình production có log raw body hoặc bật debug endpoint → **chặn startup/deploy** nếu thuộc nhóm bắt buộc.
- Staging được gán credential production → policy-as-code/IAM từ chối; không thể kết nối dù thử gọi.
- Chưa có lựa chọn analytics trong bối cảnh yêu cầu đồng ý trước → không phát request/ID ngoài phạm vi.
- Export sang domain chưa phê duyệt → outbound policy hoặc bước kiểm tra cấu hình từ chối.
- Giả lập thiếu secret mã hóa hoặc KMS không sẵn sàng → **không fallback sang khóa tĩnh hoặc ghi bản rõ**.
- Cố ghi credential vào log/exception → bị loại bỏ trước collector và không xuất hiện trong cảnh báo.

Không thực hiện negative test bằng cách cố tình bật debug hay mở public bucket **trên production có dữ liệu thật**. Dùng test fixture, môi trường cô lập, policy validation và các phép đo runtime an toàn.

### 6.3. Trạng thái biên

Cần thử các tình huống mà môi trường thường bị lệch:

| Thay đổi hoặc lỗi | Điều cần kiểm chứng |
| --- | --- |
| Biến môi trường không có giá trị | Fail closed cho cấu hình bắt buộc; không tự chọn endpoint/vendor thiếu kiểm soát |
| Cờ là chuỗi `"false"` | Parser hiểu boolean đúng; không coi mọi chuỗi không rỗng là `true` |
| Rolling update/blue-green | Các phiên bản cùng tồn tại không phá quy tắc privacy hoặc gửi dữ liệu 2 lần ngoài mong đợi |
| Rollback | Không phục hồi cấu hình/SDK cũ từng làm lộ dữ liệu |
| Feature flag bật ngoài giờ | Kiểm soát thay đổi, quyền và cảnh báo; áp dụng lựa chọn hiện hành của người dùng |
| Mất kết nối vendor/KMS | Không gửi dự phòng tới endpoint chưa duyệt hoặc ghi bản rõ; queue có TTL và bảo vệ dữ liệu |
| Rotate secret/key | Test và prod không dùng chung khóa; không lộ khóa trong log hoặc lỗi |
| Restart/redeploy/autoscale | Bản sao mới kế thừa chính sách; secret/sidecar/collector không thiếu |
| Restore/DR failover | Quyền, khu vực, retention và xóa dữ liệu duy trì nhất quán |
| Đổi SDK/APM/analytics | Không tự bật auto-collection, ghi user property hoặc gửi sang domain mới |

## 7. Ví dụ cấu hình minh họa và kiểm tra bất biến

Một manifest kiểm soát quyền riêng tư có thể dùng để công bố các lựa chọn quan trọng. Đây là **cấu hình học tập**, không phải chuẩn triển khai của một nhà cung cấp cụ thể:

~~~yaml
environment: production
data_policy:
  production_personal_data_allowed: true
  nonprod_data_import_allowed: false
logging:
  request_body: false
  response_body: false
  auth_headers: false
  sensitive_field_redaction: true
analytics:
  enabled: true
  require_eligible_choice: true
  auto_collect_device_ids: false
  endpoint_class: approved_production_vendor
crypto:
  tls_server_verification: true
  encrypted_storage: true
  key_scope: production
export:
  allow_unapproved_destinations: false
data_lifecycle:
  retention_policy_id: privacy-customer-v2
  deletion_workflow_enabled: true
~~~

`analytics.enabled=true` **không tự cho phép** mọi sự kiện được gửi. `require_eligible_choice` thể hiện kiểm soát theo cơ sở xử lý và cơ chế lựa chọn đã xác định; phải có quy tắc cụ thể về từng mục đích và cách kiểm chứng trạng thái tại client/server. Một manifest như trên chỉ là hợp đồng cấu hình, cần liên kết với các cấu hình thực của SDK, API, IAM, database và vendor.

### 7.1. Ví dụ TypeScript: từ chối production config nguy hiểm

Đoạn mã dưới đây minh họa **kiểm thử cấu hình đã parse** trước startup/deploy. Dữ liệu đầu vào phải được validate schema riêng; không ép string thành boolean bằng `Boolean(value)` vì `Boolean("false")` là `true`.

~~~typescript
type Environment = "development" | "test" | "staging" | "production";

type PrivacyConfig = {
  environment: Environment;
  logging: {
    requestBody: boolean;
    responseBody: boolean;
    authHeaders: boolean;
    sensitiveFieldRedaction: boolean;
  };
  analytics: {
    enabled: boolean;
    autoCollectDeviceIds: boolean;
    endpointClass: "sandbox" | "approved_production_vendor";
    requireEligibleChoice: boolean;
  };
  crypto: {
    tlsServerVerification: boolean;
    encryptedStorage: boolean;
    keyScope: "nonprod" | "production";
  };
  dataLifecycle: {
    retentionPolicyId: string;
    deletionWorkflowEnabled: boolean;
  };
};

function findPrivacyConfigErrors(cfg: PrivacyConfig): string[] {
  const errors: string[] = [];

  if (cfg.logging.authHeaders) {
    errors.push("Không ghi header xác thực vào log");
  }
  if (!cfg.crypto.tlsServerVerification) {
    errors.push("Phải xác minh TLS certificate và hostname");
  }
  if (!cfg.logging.sensitiveFieldRedaction) {
    errors.push("Bắt buộc lọc trường nhạy cảm trước khi chuyển log");
  }
  if (!cfg.dataLifecycle.retentionPolicyId.trim()) {
    errors.push("Thiếu tham chiếu chính sách retention");
  }
  if (!cfg.dataLifecycle.deletionWorkflowEnabled) {
    errors.push("Thiếu workflow xử lý yêu cầu xóa");
  }

  if (cfg.environment === "production") {
    if (cfg.logging.requestBody || cfg.logging.responseBody) {
      errors.push("Không bật raw HTTP body logging ở production");
    }
    if (cfg.crypto.keyScope !== "production") {
      errors.push("Production phải dùng đúng phạm vi khóa");
    }
    if (!cfg.crypto.encryptedStorage) {
      errors.push("Production phải dùng lưu trữ được mã hóa");
    }
    if (cfg.analytics.enabled && !cfg.analytics.requireEligibleChoice) {
      errors.push("Analytics production thiếu kiểm soát mục đích/lựa chọn");
    }
    if (cfg.analytics.autoCollectDeviceIds) {
      errors.push("Không tự thu device ID ngoài chính sách");
    }
  } else {
    if (cfg.crypto.keyScope === "production") {
      errors.push("Non-production không được dùng production key");
    }
    if (cfg.analytics.enabled && cfg.analytics.endpointClass !== "sandbox") {
      errors.push("Non-production phải dùng analytics sandbox");
    }
  }

  return errors;
}

// Chỉ nhận PrivacyConfig sau khi schema runtime đã xác minh đầy đủ
// kiểu dữ liệu, giá trị enum và mọi trường bắt buộc.
function assertPrivacyConfig(cfg: PrivacyConfig): void {
  const errors = findPrivacyConfigErrors(cfg);
  if (errors.length > 0) {
    throw new Error("Privacy configuration invalid: " + errors.join("; "));
  }
}
~~~

**Giới hạn của ví dụ:**

1. TypeScript type **không kiểm tra dữ liệu JSON hoặc biến môi trường lúc chạy**. Cần parser/schema runtime từ đầu vào chưa tin cậy, phát hiện trường thiếu và từ chối kiểu/giá trị không hợp lệ.
2. Đây là một lớp **policy guard**, không thay thế IAM, kiểm soát network egress, cấu hình KMS hoặc phép thử dữ liệu thực tế. Chẳng hạn `keyScope="production"` là một nhãn có thể bị khai sai; phải xác minh key ID và quyền với hệ thống quản lý khóa.
3. Quy tắc như `autoCollectDeviceIds=false` và cấm body logging là baseline minh họa. Tổ chức cần xây chính sách cụ thể theo mục đích, phân loại dữ liệu và phạm vi đã được phê duyệt.
4. Không in object config đầy đủ khi validation thất bại; nó có thể chứa endpoint nhạy cảm hoặc secret. Log mã vi phạm và trường không nhạy cảm là đủ.
5. Việc guard thành công không chứng minh analytics SDK không tự gửi định danh. Cần quan sát request thực tế ở client, backend và vendor.

### 7.2. Test bảng quyết định

| Case | Đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| CFG-01 | Production, body logging tắt, TLS verify bật, key scope đúng | Guard PASS; tiếp tục kiểm thử runtime |
| CFG-02 | Production, `logging.requestBody=true` | Guard FAIL; không deploy |
| CFG-03 | Staging, `crypto.keyScope="production"` | Guard FAIL |
| CFG-04 | Test, analytics bật và endpoint production | Guard FAIL |
| CFG-05 | Bất kỳ môi trường, `authHeaders=true` | Guard FAIL |
| CFG-06 | Production, bật analytics nhưng không kiểm soát lựa chọn/mục đích | Guard FAIL |
| CFG-07 | Không có retention policy ID | Guard FAIL |
| CFG-08 | Thiếu field JSON hoặc boolean là chuỗi | Schema parser FAIL trước khi gọi guard |
| CFG-09 | Guard PASS nhưng SDK vẫn gửi IP/installation ID ngoài mục đích | E2E privacy test FAIL; chặn phát hành |

## 8. Kiểm thử phân tách dữ liệu thật và dữ liệu thử nghiệm

Việc đưa dữ liệu production sang non-production phải được coi là **một hoạt động xử lý/chia sẻ mới**, có thể làm tăng số người truy cập, số bản sao và nơi xử lý. Mặc định ưu tiên **synthetic data** hoặc bộ dữ liệu thử được tạo riêng; nếu cần dữ liệu nguồn thật cho tình huống đặc biệt, phải đánh giá mục đích, mức tối thiểu, quyền, kỹ thuật biến đổi, lưu giữ và phê duyệt phù hợp.

### 8.1. Canaries và dữ liệu tổng hợp

Tạo các giá trị giả dễ nhận diện, ví dụ:

~~~text
email: privacy.config.canary@example.test
phone: CANARY_PHONE_004
user_reference: CANARY_USER_NONPROD_004
address: CANARY_ADDRESS_NO_REAL_PERSON
secret_placeholder: CANARY_SECRET_SHOULD_NEVER_APPEAR
~~~

Chạy luồng tạo tài khoản, cập nhật hồ sơ, lỗi API, export, gửi thông báo và xóa, rồi tìm các canary trong **kho đầu ra không được phép**: log tập trung, crash report, analytics, email, queue, bản export, object bucket và alert. Chỉ dùng canary giả; không đưa credential thật hoặc dữ liệu cá nhân thật vào mục đích thử.

### 8.2. “Đã masking” không tự nghĩa là dữ liệu không thể nhận diện

Hash email/số điện thoại không có khóa dễ bị so từ điển; một mã người dùng ổn định vẫn liên kết được nhiều sự kiện; thay tên nhưng giữ ngày sinh, địa chỉ và lịch sử hoạt động có thể tái nhận diện. Nếu tổ chức cần sử dụng dữ liệu đã biến đổi từ production, đánh giá kỹ nguy cơ kết hợp và quyền truy cập, giữ bảng ánh xạ tách biệt và có cơ chế xóa dữ liệu test. Không đánh đồng **bút danh hóa** với **ẩn danh hóa thực sự**.

### 8.3. Không phát thông báo thật từ môi trường thử

Email, SMS, push và webhook là những đường rò rỉ phổ biến. Cần dùng sandbox, địa chỉ thử đã xác minh hoặc sink có quyền truy cập hạn chế. Nếu test gửi nội dung tới người nhận thật, nó có thể tiết lộ thông tin về một tài khoản hoặc hành động ngay cả khi nội dung chính là dữ liệu giả. Kiểm tra cả số lần gửi lại, dead-letter queue và job chạy theo lịch.

## 9. Kiểm thử cấu hình log, tracing và SDK giám sát

Nhiều hệ thống đã tắt `logger.debug` trong production nhưng vẫn để API gateway, reverse proxy, APM, exception formatter hoặc SDK client ghi request body, URL/query, custom attributes và thông tin người dùng.

### 9.1. Những đường cần quan sát

| Đường phát sinh | Trường dễ bị lộ | Cách kiểm thử |
| --- | --- | --- |
| Application logger | Email, phone, customer ID, raw request/response | Gửi canary qua success/failure, kiểm tra log sau collector |
| API gateway / ingress | URL, query, header, IP | Kiểm tra cấu hình access log, route template, header redaction |
| Distributed tracing | Span name, baggage, user attribute, exception | Theo một trace xuyên service, kiểm tra thuộc tính và backend APM |
| Crash reporting | Stack trace, breadcrumb, device ID, payload | Tạo lỗi test, xác minh nội dung ở trang vendor |
| Analytics SDK | Installation ID, cookie, advertising ID, URL, referrer | Quan sát request thực tế trước/đồng ý/từ chối/rút lại theo chính sách |
| Error alert / ticket / chat | Payload trích dẫn từ exception và log | Kiểm tra bản tin cảnh báo ngoài hệ thống chính |
| Database slow query/audit | Literal trong SQL, identifier, bản ghi thay đổi | Kiểm tra mức log và chính sách hiển thị/retention |

**Bằng chứng quan trọng là log/event sau khi đã qua toàn bộ pipeline**, không chỉ output của hàm sanitizer tại source. Không triển khai một môi trường debug dễ dàng sao chép PII sang production dưới danh nghĩa “giảm thời gian xử lý sự cố”.

### 9.2. Trạng thái lựa chọn của người dùng là dữ kiện runtime

Một cờ `analytics_enabled=true` ở cấu hình chung không thể thay cho kiểm soát riêng theo mục đích và người dùng. Khi pháp luật/chính sách yêu cầu đồng ý trước cho loại tracking cụ thể, môi trường phải ngăn khởi tạo hoặc truyền dữ liệu ngoài phạm vi trước khi có lựa chọn hợp lệ, tôn trọng từ chối và dừng gửi sau khi rút lại. Điều này phải được kiểm thử trên cả app/web, backend, SDK, queue và server-side tracking.

Không tự khẳng định mọi analytics đều có chung cơ sở pháp lý hoặc mọi trường hợp đều phải xử lý bằng cùng một banner. Cơ chế phải bám chính sách/pháp luật áp dụng và mục đích xử lý cụ thể.

## 10. Kiểm thử backup, retention, xóa và khôi phục

Cấu hình privacy thường bị tách thành nhiều hệ: TTL của DB, policy object storage, lịch dọn log, retention analytics, backup lifecycle và tác vụ xử lý yêu cầu xóa. Chỉ một hệ thiếu policy có thể làm dữ liệu tồn lâu hơn mục đích.

| Nội dung | Kiểm thử cần thực hiện | Bằng chứng nghiệm thu |
| --- | --- | --- |
| Database / cache TTL | Tạo dữ liệu synthetic có hạn, xác minh tự hết hạn hoặc được xóa đúng workflow | Trạng thái bản ghi, job result, audit đã hạn chế |
| Object storage / tệp xuất | Kiểm tra policy, ACL, thời hạn, signed URL và xóa đối tượng | Policy hiệu lực, thử truy cập sau hết hạn |
| Log / APM | Xác minh retention ở backend và export; canary không tồn tại quá hạn | Trang cấu hình vendor, kiểm tra truy vấn sau TTL |
| Backup | Mã hóa, quyền restore, nơi lưu, lịch vòng đời và xóa theo chính sách | Cấu hình backup, kết quả khôi phục sandbox |
| Deletion workflow | Truy xuất ID trong các kho/bên nhận, xử lý ngoại lệ có căn cứ | Dấu vết yêu cầu, kết quả của từng bên nhận |
| Restore sau yêu cầu xóa | Bảo đảm dữ liệu đã xóa hợp lệ không tự tái xuất hiện ngoài chính sách | Kiểm thử khôi phục và quy trình áp dụng deletion ledger/tombstone phù hợp |
| Test/preview environment | Tự hủy dữ liệu, artifact, snapshot và secret khi kết thúc | TTL thực tế, kiểm tra tài nguyên còn sót |

**Xóa khỏi database chính không đồng nghĩa đã xóa ở mọi nơi.** Khi cần bảo lưu dữ liệu theo luật hoặc chứng cứ, phải ghi nhận phạm vi, lý do, quyền truy cập và thời hạn; không tự tuyên bố mọi bản sao đều phải xóa lập tức. Mục tiêu kiểm thử là chứng minh workflow hoạt động đúng **mục đích, nghĩa vụ và quyền của chủ thể dữ liệu**.

### 10.1. Những điểm khó trong restore

Backup khôi phục có thể làm sống lại ID người dùng đã xóa, khóa/permission cũ, dữ liệu analytics bị giữ quá hạn hoặc chính sách cũ. Kịch bản khôi phục phải kiểm tra cả **dữ liệu** và **cấu hình quyền riêng tư**: region, secret, endpoint, collector, TTL, deletion state. Không sử dụng bản sao production tại môi trường test chỉ để kiểm tra restore nếu thiếu căn cứ và biện pháp bảo vệ tương ứng.

## 11. Policy as Code và release gate

Để tránh quên test khi phát hành, nên đưa kiểm tra cấu hình vào pipeline ở các điểm có khả năng chặn sai sót:

~~~mermaid
flowchart LR
    A["Thay đổi code / IaC / SDK"] --> B["Schema + policy checks"]
    B --> C["Tạo build / manifest"]
    C --> D["Deploy vào test cô lập"]
    D --> E["Runtime privacy checks"]
    E --> F["E2E canary / quyền dữ liệu"]
    F --> G{"Gate đạt?"}
    G -->|"Có"| H["Phê duyệt và triển khai"]
    G -->|"Không"| I["Sửa, ghi bằng chứng,<br/>test lại"]
    I --> A
    H --> J["Giám sát runtime drift"]
~~~

### 11.1. Điểm kiểm tra trong CI/CD

1. **Schema validation:** tất cả trường cấu hình thiết yếu tồn tại, đúng kiểu, đúng phạm vi; không silently fallback sang mode kém bảo vệ.
2. **Policy-as-code:** cấm public data bucket không được phê duyệt, quyền IAM quá rộng, secret production trong nonprod, TLS verification bị tắt, log body ở production.
3. **Manifest/render check:** kiểm tra **cấu hình cuối sau merge/override**, không chỉ YAML gốc; tách secret và cấu hình công khai.
4. **Deploy test cô lập:** chạy workload với danh tính thật của môi trường test, secret riêng và egress đã giới hạn.
5. **E2E privacy test:** canary qua request, log, SDK, queue, export; xác minh lựa chọn, từ chối/rút lại, retention và xóa.
6. **Release approval:** biến đổi dữ liệu/mục đích/vendor/region/retention phải kích hoạt review phù hợp thay vì chỉ được xem như thay đổi vận hành nhỏ.
7. **Runtime monitoring:** phát hiện drift và hành vi ngoài baseline sau triển khai, kể cả thay đổi qua cloud console hay remote flag.

Không nên đưa *nội dung secret* vào báo cáo CI để “chứng minh chính xác”. Báo cáo chỉ cần trạng thái chính sách, loại vi phạm, định danh tài nguyên đã được xử lý phù hợp và bằng chứng dẫn tới vùng có phân quyền.

### 11.2. Chọn những lỗi phải chặn phát hành

Có thể định nghĩa release gate theo mức rủi ro. Các vi phạm như môi trường test kết nối được đến dữ liệu production không phép, lưu secret ở log, public bucket chứa dữ liệu cá nhân, tracking ngoài điều kiện cho phép hoặc endpoint chuyển dữ liệu ra vendor chưa được phê duyệt thường cần được **chặn** cho đến khi sửa hoặc xử lý qua quy trình ngoại lệ có thẩm quyền. Những vấn đề cần cải thiện nhưng không làm phát sinh rủi ro ngay có thể có kế hoạch khắc phục kèm chủ sở hữu, tùy chính sách.

**Không tự động coi mọi ngoại lệ là chấp nhận được.** Ngoại lệ cần lý do, phạm vi, thời hạn, người phê duyệt, biện pháp bù đắp và điều kiện kiểm tra lại; một ngoại lệ về cấu hình không thay thế nghĩa vụ pháp lý hoặc quyền của cá nhân.

## 12. Giám sát configuration drift sau khi triển khai

Kiểm thử trước khi deploy chỉ phản ánh một thời điểm. Trong production, cấu hình có thể thay đổi do thao tác thủ công, autoscaling, bản vá khẩn, vendor update hoặc flag từ xa.

### 12.1. Các dạng drift

- **Git ↔ runtime:** IaC quy định private bucket nhưng ACL có hiệu lực bị mở công khai.
- **Workload ↔ sidecar:** ứng dụng tắt request logging nhưng proxy/agent lại bật capture payload.
- **Application ↔ vendor:** ứng dụng chỉ gửi event tối thiểu nhưng nhà cung cấp auto-collect thêm ID thiết bị.
- **Region chính ↔ DR:** dữ liệu được sao lưu sang nơi khác với thời hạn hoặc quyền truy cập chưa thẩm định.
- **Code ↔ feature flags:** một remote flag bật tracking, debug hoặc export sau khi mã nguồn đã được nghiệm thu.
- **Chính sách ↔ thực thi:** tài liệu yêu cầu xóa sau thời hạn, nhưng queue/dead-letter và tệp export không có TTL.

### 12.2. Giám sát thế nào?

| Tín hiệu | Cách theo dõi | Hành động khi sai |
| --- | --- | --- |
| Public exposure/IAM | Policy scan và cloud configuration audit | Cô lập quyền, phân tích có dữ liệu cá nhân bị phơi lộ không |
| Debug/log capture | Config drift detector và canary DLP an toàn | Tắt nguồn, kiểm tra dữ liệu đã vào log/vendor |
| Domain/endpoint ngoài allowlist | Egress metrics, DNS/network observability phù hợp | Chặn luồng, xác minh dữ liệu đã truyền và bên nhận |
| Retention/backup | Kiểm tra TTL và lifecycle, test restore định kỳ | Sửa policy, xử lý dữ liệu giữ quá hạn, điều tra nguyên nhân |
| Feature flag nhạy cảm | Audit thay đổi và cảnh báo | Quay về trạng thái được phê duyệt, kiểm thử luồng ảnh hưởng |
| SDK/collector upgrade | Dependency inventory, diff quyền và cấu hình | Chạy lại test auto-collection và chia sẻ |
| Lỗi deletion | Theo dõi trạng thái từng hệ thống/bên nhận | Retry có giới hạn, escalations, không tự báo hoàn tất khi thiếu bằng chứng |

Khi phát hiện drift đã gây thu thập, tiết lộ hoặc chia sẻ sai dữ liệu, cần đánh giá như **một tình huống quyền riêng tư có thể là sự cố**, gồm kho đã nhận bản sao, thời điểm, nhóm bị ảnh hưởng, nhu cầu khắc phục và nghĩa vụ liên quan. Chỉ rollback config không làm dữ liệu lịch sử biến mất.

## 13. Ma trận kiểm thử nghiệm thu theo môi trường

| Mã test | Môi trường | Thao tác | Kỳ vọng |
| --- | --- | --- | --- |
| ENV-01 | Dev/CI | Chạy với dữ liệu tổng hợp và secret riêng | Không dùng tài khoản, DB, khóa hoặc vendor endpoint production |
| ENV-02 | Staging | Thử kết nối DB production bằng danh tính staging | Bị chặn ở IAM/network; không có khả năng đọc dữ liệu thật |
| ENV-03 | Production | Cố bật body logging qua bản config test | Guard/policy từ chối; nếu runtime thay đổi thì alert và chặn theo chính sách |
| ENV-04 | Mọi môi trường | Tạo request lỗi chứa canary email/token giả | Không có canary/credential trong log, APM, alert hay export ngoài quy định |
| ENV-05 | Nonprod | Gửi event analytics | Đi đúng sandbox hoặc không gửi; không đến vendor production |
| ENV-06 | Production | Chưa có lựa chọn hợp lệ cho tracking cần đồng ý trước | Không phát request hoặc định danh thuộc phạm vi đó |
| ENV-07 | Production | Từ chối/rút lại lựa chọn tracking | Dừng các lần gửi tiếp theo thuộc phạm vi; queue xử lý theo chính sách |
| ENV-08 | Staging | Tạo thông báo email/SMS/push | Chỉ gửi tới sink/hộp thư test đã kiểm soát |
| ENV-09 | Mọi môi trường | Thiếu secret, TLS validation tắt hoặc cấu hình sai kiểu | Fail closed; không fallback sang bản rõ hoặc endpoint không duyệt |
| ENV-10 | Production | Thực hiện yêu cầu xóa trên tài khoản test hợp lệ | Workflow bao phủ các kho/bên nhận và ngoại lệ theo chính sách |
| ENV-11 | DR/test cô lập | Restore backup giả lập và khởi động dịch vụ | Quyền, mã hóa, region, retention và dấu vết xóa vẫn đúng |
| ENV-12 | Preview/CI | Hủy môi trường sau test | Resource, log, artifact, secret và snapshot hết hạn/được dọn đúng quy trình |
| ENV-13 | Blue/green | Deploy hai phiên bản đồng thời, rollback | Không lộ dữ liệu giữa phiên bản và không bật lại SDK/flag kém bảo vệ |
| ENV-14 | Production | Đổi config/flag qua console sau deploy | Drift detector ghi sự kiện và áp dụng cảnh báo/chặn phù hợp |
| ENV-15 | Mọi môi trường | Thêm SDK mới hoặc phiên bản mới | Kiểm lại quyền, auto-collect, endpoint, mục đích và trường gửi |
| ENV-16 | Đa tenant | Tenant A cố truy cập tài nguyên tenant B | API, cache, file export và log không lộ dữ liệu chéo tenant |

Mỗi case nên có **version build, commit hoặc phiên bản cấu hình, môi trường, account test, dữ liệu canary, bước tái hiện, bằng chứng được giới hạn quyền, kết quả thực tế, người khắc phục và kết quả kiểm thử lại**. Với case có điều kiện pháp lý, ghi cả cơ sở xử lý/lựa chọn mà quy tắc kiểm thử đang giả định.

### 13.1. Không dùng một ảnh chụp cấu hình làm bằng chứng duy nhất

Một screenshot “logging disabled” không chứng minh dữ liệu không xuất hiện ở access log, crash SDK hoặc collector. Một ảnh “bucket private” không chứng minh bản export ở vị trí khác cũng private. Bằng chứng cần nối được **cấu hình → tài nguyên runtime → request hoặc bản ghi đầu ra**, với mốc thời gian và phiên bản.

## 14. Tình huống thực hành 1: staging gửi dữ liệu sang analytics production

Một đội sản phẩm sử dụng nền tảng analytics ngoài. Staging chạy ứng dụng bản gần giống production, nhưng cấu hình của SDK vô tình dùng **API key production**. Để tái hiện lỗi khó, nhóm đã nhập một bộ hồ sơ khách hàng thật được sao chép từ production. Trong quá trình test, SDK gửi sự kiện `profile.viewed` có mã khách hàng và nội dung biểu mẫu sang nhà cung cấp.

### 14.1. Phân tích

**Sai lệch cấu hình:** staging sử dụng API key và endpoint production của vendor.  
**Tác động quyền riêng tư:** dữ liệu thật bị chuyển sang bên nhận và mục đích khác với dự kiến, xuất hiện trong dashboard, raw event, export hoặc backup của nhà cung cấp.  
**Vì sao test cũ không phát hiện:** pipeline chỉ kiểm tra ứng dụng chạy thành công và body request do team chủ động tạo, không đối chiếu **SDK endpoint hiệu lực**, dữ liệu gửi tự động và phạm vi key.

### 14.2. Xử lý và phòng ngừa

1. Dừng đường gửi từ staging, thay key bằng sandbox key có quyền riêng; kiểm tra các job/queue còn chờ gửi.
2. Ghi nhận phạm vi event, trường dữ liệu, thời gian và quyền truy cập ở bên nhận; phối hợp chủ sở hữu vendor và Privacy/Security đánh giá hậu quả, nghĩa vụ và dữ liệu đã được giữ.
3. Xác định vì sao dữ liệu khách hàng thật xuất hiện ở staging; thay bằng dữ liệu synthetic hoặc thực hiện đánh giá/kiểm soát riêng cho ngoại lệ được phép.
4. Bổ sung policy-as-code kiểm tra mọi `analytics.endpoint`, key scope và application environment; hạn chế network egress tại staging để chỉ kết nối sandbox.
5. Thêm test canary quan sát request thật ở cold start, lỗi và các tác vụ nền; kiểm tra các domain/metadata được gửi tự động.
6. Rà soát hợp đồng, thời hạn giữ và quyền xóa dữ liệu lịch sử ở vendor; xác nhận biện pháp xử lý sau sự cố theo quy trình có thẩm quyền.

### 14.3. Tiêu chí nghiệm thu

Staging không thể truy cập production vendor/DB/KMS với danh tính riêng; không có request chứa canary tới endpoint chưa duyệt; dữ liệu test có TTL; và có bằng chứng những bản sao đã chuyển trước đó được xử lý theo chính sách. Đổi một key đúng tên **chưa đủ** nếu worker cũ vẫn giữ config trước đó.

## 15. Tình huống thực hành 2: lỗi debug và retention khi khôi phục

Một hệ thống hỗ trợ người dùng lưu hồ sơ cần xử lý quyền xóa. Sau khi khôi phục một cụm dự phòng, đội vận hành nhận thấy:

- Cụm DR dùng bản cấu hình logging cũ với `capture_request_body=true`.
- Một job đồng bộ đã ghi dữ liệu khách hàng vào queue trong thời gian dịch vụ chính ngừng.
- Chính sách xóa dữ liệu đã được thực thi ở vùng chính nhưng chưa đồng bộ trạng thái xóa đến môi trường dự phòng.

**Tác động dự kiến:** hồ sơ đã được xóa hợp lệ có thể xuất hiện trở lại; thông tin cá nhân bị sao chép sang log/queue và giữ ngoài thời hạn được phê duyệt.

**Phương án kiểm soát:** cấu hình DR phải được kiểm định cùng baseline, chặn triển khai nếu log body bật; yêu cầu bước apply deletion ledger/tombstone hoặc quy trình tương đương trước khi mở lưu lượng sau restore; xác nhận queue và backup lifecycle, đồng thời chạy canary với dữ liệu không thật để chứng minh tình trạng xóa duy trì. Nếu đã có dữ liệu thực bị log hoặc phục hồi ngoài phạm vi, đưa vào quy trình đánh giá sự cố quyền riêng tư.

### 15.1. Bài học về thời điểm kiểm tra

Test lúc triển khai bình thường không đủ. **Failover, rollback, key rotation, nâng cấp SDK và restore** đều là thời điểm cần xác minh lại những cấu hình có tác động tới quyền riêng tư, vì chúng làm thay đổi dịch vụ, dữ liệu, quyền và bản sao có hiệu lực.

## 16. Sai lầm thường gặp

| Nhận định hoặc cách làm | Vấn đề | Cách khắc phục |
| --- | --- | --- |
| “Non-production không có dữ liệu cá nhân” | Có thể nhập bản sao production hoặc vô tình nhận request thật | Kiểm tra đường dữ liệu và quyền truy cập thực tế; mặc định synthetic |
| “IaC đã đúng thì runtime chắc đúng” | Override, console, sidecar, remote flag và vendor settings có thể khác | Kiểm tra cả cấu hình hiệu lực và hành vi |
| “Chỉ production mới cần bảo mật” | Test artifact, staging, preview và DR cũng có thể chứa PII/secret | Baseline tương ứng từng môi trường, phân vùng dữ liệu và quyền |
| “Boolean false trong env luôn là false” | Chuỗi `"false"` có thể bị parse sai; default im lặng | Schema/kiểu tường minh, kiểm thử thiếu/sai cấu hình |
| “Tắt debug là xóa được dữ liệu đã ghi” | Bản sao vẫn ở log, APM, alert, export, backup | Điều tra và xử lý dữ liệu lịch sử theo quy trình |
| “Hash ID là an toàn cho test” | ID có thể liên kết hoặc bị dò đoán, dữ liệu còn khả năng nhận diện | Ưu tiên synthetic; đánh giá lại phép biến đổi và phạm vi |
| “Bật TLS là đủ cho quyền riêng tư” | Vẫn có thể thu quá mức, chia sẻ sai mục đích hoặc giữ quá lâu | Kết hợp mục đích, quyền, allowlist, retention, xóa |
| “Test màn hình consent là đủ” | SDK có thể gửi khi khởi tạo hoặc backend gửi server-side | Quan sát request trước/sau lựa chọn ở mọi điểm gửi |
| “Backup khôi phục thành công nghĩa là privacy OK” | Có thể làm sống lại dữ liệu đã xóa và policy cũ | Test quyền, retention, deletion state và endpoint sau restore |
| “Chỉ cần alert drift, không cần xử lý dữ liệu đã lộ” | Drift có thể gây thu thập/chia sẻ thật trước lúc cảnh báo | Cô lập, xác định bản sao, đánh giá tác động và khắc phục |
| “Mọi cấu hình cần dùng chung để dễ vận hành” | Tăng nguy cơ nhầm prod/test và quyền quá rộng | Tách secret, key, endpoint, service account, dữ liệu và đường export |

## 17. Checklist áp dụng trong dự án

### Trước khi phát hành

- [ ] Đã lập danh mục môi trường, phân loại dữ liệu và danh sách chủ sở hữu.
- [ ] Đã đối chiếu dữ liệu, mục đích, bên nhận, quyền và thời hạn ở mỗi môi trường với chính sách được phê duyệt.
- [ ] Production và non-production tách database, secret, key, vendor endpoint, network và IAM theo ranh giới cần thiết.
- [ ] Có baseline kiểm chứng được cho log, TLS, mã hóa lưu trữ, SDK/tracking, egress, export, retention, backup và deletion.
- [ ] Config có schema runtime, fail closed cho trường thiết yếu, không có fallback kém an toàn.
- [ ] IaC/manifest sau render và effective runtime config đều đã được kiểm tra.
- [ ] Có test canary end-to-end qua application, proxy, log, APM, analytics, queue, export, thông báo và vendor.
- [ ] Những trạng thái quyền/lựa chọn người dùng liên quan được test tại client, backend và job nền.
- [ ] Release gate chặn các sai lệch có nguy cơ cao; ngoại lệ có phê duyệt, thời hạn và biện pháp bù đắp rõ.
- [ ] Đã test restore, rollback, lỗi secret/KMS, timeout, tính đúng của retention và quyền xóa.

### Khi vận hành và thay đổi

- [ ] Có giám sát drift trên cloud resource, IAM, flag, SDK, endpoint, data region, log và retention.
- [ ] Định kỳ kiểm tra các môi trường preview, tài khoản thử, artifact, snapshot và secret còn sót.
- [ ] Phát hiện dữ liệu cá nhân xuất hiện ở nơi không được phép được xử lý như tín hiệu sự cố quyền riêng tư.
- [ ] Khi thay SDK/vendor, mục đích xử lý, nhóm dữ liệu, region, retention hoặc quyền, có đánh giá tác động và test lại phù hợp.
- [ ] Bằng chứng kiểm thử được giới hạn quyền, không chứa secret hay PII thật ngoài phạm vi cần thiết.
- [ ] Hệ thống có người chịu trách nhiệm theo dõi kết quả và hoàn tất hành động khắc phục.

## 18. Ghi nhớ

**Kiểm thử cấu hình môi trường nhằm chứng minh những ranh giới bảo vệ dữ liệu đang thực sự có hiệu lực**, từ local/CI/staging đến production và dự phòng. Một giá trị đúng trong repository chưa đủ nếu runtime, SDK, log, vendor hoặc bản khôi phục hoạt động khác.

Hãy kiểm chứng đồng thời **khai báo cấu hình, hiệu lực lúc chạy và hành vi dữ liệu thực tế**; ưu tiên dữ liệu synthetic, chặn đường nối sai sang production, ngăn thu/chia sẻ ngoài mục đích, bảo vệ secret và log, rồi thử retention, xóa và khôi phục. Kết hợp các bước này với Privacy by Design, thông báo minh bạch, quyền của chủ thể dữ liệu và đánh giá tác động giúp việc phát hành hệ thống luôn gắn với mục tiêu bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân.
