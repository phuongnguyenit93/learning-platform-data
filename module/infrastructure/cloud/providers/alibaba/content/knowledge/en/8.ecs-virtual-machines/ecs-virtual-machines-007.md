# Instance metadata và bảo vệ truy cập metadata

## 1. Bối cảnh và mục tiêu

Khi khởi chạy một máy chủ **Elastic Compute Service (ECS)** trên Alibaba Cloud, hệ điều hành và ứng dụng thường cần instance ID, region, zone, VPC, private IP, image và thông tin RAM role. Nếu ghi sẵn những giá trị này vào image, mỗi lần scale, tạo máy mới hoặc chuyển vùng đều có nguy cơ sai cấu hình. **Instance Metadata Service (IMDS)** cho phép process bên trong ECS đọc thuộc tính của chính máy đang chạy qua một endpoint đặc biệt.

IMDS còn có một chức năng bảo mật quan trọng: cung cấp **STS credentials tạm thời** cho RAM role gắn với ECS để workload có thể gọi OSS hay API Alibaba Cloud mà không nhúng AccessKey dài hạn. Nhưng nếu attacker tận dụng lỗi **Server-Side Request Forgery (SSRF)** hoặc quyền truy cập container để đọc metadata nhạy cảm, các quyền cloud của role có thể bị lạm dụng.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS và cơ sở dữ liệu tới container, serverless, sự kiện, giám sát và chi phí. Bài thuộc chương **Máy chủ ảo ECS** này tập trung vào **Instance metadata và bảo vệ truy cập metadata**: nhận diện, khai thác đúng chức năng, dùng IMDSv2, least privilege và phòng vệ nhiều lớp.

Sau bài học, người học có thể:

- Mô tả endpoint IMDS, loại thông tin được trả và phạm vi truy cập.
- Phân biệt normal mode **IMDSv1**, security hardening mode **IMDSv2**, `HttpEndpoint` và `HttpTokens`.
- Thực hiện đúng luồng **PUT để lấy token → GET metadata với token**.
- Phân biệt **metadata access token** với **STS credentials** của instance RAM role.
- Tích hợp SDK Credentials tool cho Java/Spring Boot, quản lý refresh và quyền tối thiểu.
- Giảm nguy cơ SSRF, lộ user-data, truy cập metadata host từ container hoặc agent không đáng tin.
- Lập kế hoạch ép IMDSv2 trên ECS Linux tương thích, giám sát, chẩn đoán lỗi và ứng cứu sự cố.

## 2. Vị trí IMDS trong ECS

Alibaba Cloud ECS sử dụng endpoint sau:

```text
Metadata root:
  http://100.100.100.200/latest/meta-data/

Đọc instance ID:
  http://100.100.100.200/latest/meta-data/instance-id

Lấy token IMDSv2:
  http://100.100.100.200/latest/api/token

Instance user-data:
  http://100.100.100.200/latest/user-data
```

Địa chỉ `100.100.100.200` là **địa chỉ nội bộ cho ECS truy vấn metadata của nó**, không phải API công khai để máy ngoài Internet truy vấn ECS bất kỳ. Điều này không có nghĩa mọi process trên instance đều đáng tin: một web server bị SSRF, agent bên thứ ba hoặc container có network path phù hợp đều cần được xem xét.

```mermaid
flowchart LR
    subgraph VM["ECS trong VPC"]
       OS["Cloud-init / hệ điều hành"]
       APP["Ứng dụng Spring Boot"]
       SDK["Credentials provider"]
       IMDS["IMDS 100.100.100.200"]
       OS -->|"ID, network, user-data"| IMDS
       APP -->|"Metadata cần thiết"| IMDS
       SDK -->|"IMDSv2 + role credentials"| IMDS
    end
    ROLE["RAM role gắn ECS"]
    OSS["OSS / API Alibaba Cloud"]
    ROLE -. "Permission của role" .-> IMDS
    SDK -->|"Ký API bằng STS credential"| OSS
```

| Thành phần | Chức năng | Không nên nhầm với |
|---|---|---|
ECS/OS/VPC | Compute, network và process | Identity của người dùng cuối |
IMDS | Thuộc tính instance và role credentials | Kho secrets nghiệp vụ |
IMDSv2 token | Xác thực **request đọc metadata** | STS credentials/API credentials |
RAM role | Identity và quyền cloud của ECS | RAM user AccessKey dài hạn |
STS credentials | Ký API dịch vụ theo role, có Expiration | Metadata access token |
Cloud-init | Khởi tạo máy, có thể đọc user-data | Secret manager |
CloudMonitor/ActionTrail | Telemetry và audit thay đổi | Tường lửa bảo vệ metadata |

## 3. Các nhóm instance metadata

Đường dẫn sau là tương đối từ `/latest/meta-data/`, trừ user-data. Không phải mục nào cũng có trên mọi máy hoặc image.

| Nhóm | Đường dẫn | Giá trị sử dụng | Rủi ro cần nhớ |
|---|---|---|---|
Định danh | `instance-id`, `hostname`, `instance/instance-name` | Inventory, log correlation | Lộ cấu trúc hạ tầng |
Vị trí | `region-id`, `zone-id` | Chọn endpoint, logging | Không thay IAM authorization |
Network | `vpc-id`, `vswitch-id`, `private-ipv4`, `mac` | Debug địa chỉ và routing | Tiết lộ topology |
Compute | `instance/instance-type`, `image-id` | Quản trị fleet | Cho biết image và cấu hình |
Owner | `owner-account-id` | Phân biệt account đang chạy | Không phải credential |
Tags | `tags/instance/<tagKey>` | Environment/owner nếu đã bật | Không đặt secret vào tag |
RAM role | `ram/security-credentials/<role-name>` | STS credential tạm thời | **Rất nhạy cảm** |
User-data | `/latest/user-data` | Bootstrap/cloud-init | Có thể chứa secret nếu thiết kế sai |

Metadata tags cần cấu hình `InstanceMetadataTags=enabled` khi được hỗ trợ; không tự xuất hiện trên mọi ECS. Role credentials chỉ khả dụng khi có role phù hợp được attach; **không in** response chứa AccessKeySecret/SecurityToken vào terminal hoặc log dùng chung.

## 4. Normal mode và security hardening mode

Hai tham số quan trọng là `HttpEndpoint` và `HttpTokens`:

| `HttpEndpoint` | `HttpTokens` | Hành vi | Khuyến nghị |
|---|---|---|---|
`enabled` | `optional` | Cho cả **GET không token** (IMDSv1) và **GET có token** (IMDSv2) | Chỉ tạm thời khi chuyển đổi legacy |
`enabled` | `required` | **Bắt buộc** dùng IMDSv2 token cho request metadata | Ưu tiên trên ECS Linux tương thích |
`disabled` | Không còn tác dụng truy cập | Tắt metadata endpoint | Chỉ khi không agent/script/SDK nào cần |

Tài liệu API `ModifyInstanceMetadataOptions` cập nhật năm 2026 mô tả default `HttpEndpoint=enabled`, `HttpTokens=optional`. Việc một SDK đã dùng token **không chứng minh** máy chặn IMDSv1; phải thiết lập chế độ `required` tại ECS.

**IMDSv1 / normal mode** cho phép GET metadata không cần bước token:

```text
GET http://100.100.100.200/latest/meta-data/instance-id
  -> dữ liệu nếu HttpTokens=optional
```

Đây là mô tả hành vi cũ, **không phải cấu hình khuyến nghị**. Nếu ứng dụng có SSRF và role mạnh, attacker có thể khiến backend truy vấn metadata nhạy cảm.

**IMDSv2 / security hardening mode** yêu cầu token từ một HTTP PUT, rồi gửi token trong header ở mỗi GET. Khi `HttpTokens=required`, lối IMDSv1 bị chặn. Bước này ngăn nhiều dạng SSRF chỉ làm GET, nhưng **không ngăn mọi trường hợp** như RCE, SSRF tùy ý method/header hoặc token bị đánh cắp.

Tắt hẳn endpoint (`HttpEndpoint=disabled`) có thể làm hỏng credential provider, Cloud-init hoặc bootstrap scripts. Chỉ dùng sau kiểm kê và thử cả khởi động lẫn credential refresh.

## 5. IMDSv2: hai lượt HTTP và hai loại token

```mermaid
sequenceDiagram
    autonumber
    participant A as Process/SDK trên ECS
    participant M as IMDS 100.100.100.200
    participant O as OSS API
    A->>M: PUT /latest/api/token + TTL header
    M-->>A: Metadata access token
    A->>M: GET /latest/meta-data/instance-id + token
    M-->>A: instance-id
    A->>M: GET /latest/meta-data/ram/security-credentials/role + token
    M-->>A: STS AK/SK/SecurityToken/Expiration
    A->>O: Gọi API ký bởi STS credentials
    O-->>A: Kết quả theo RAM permission
```

| Loại | Được cấp từ đâu? | Dùng để làm gì? | Thời hạn |
|---|---|---|---|
**IMDS access token** | `PUT /latest/api/token` | Xác thực request **đọc metadata** | TTL 1–21.600 giây |
**STS credentials** | `ram/security-credentials/<role>` | Ký API Alibaba Cloud theo role | Theo `Expiration` trả về |

Metadata token **không** dùng ký API OSS, và STS SecurityToken **không** thay thế header IMDS. Hạn dùng IMDS token và STS credential độc lập; không kéo dài credential STS cũ bằng một token IMDS mới.

### 5.1. Linux: đọc instance ID, không xuất bí mật

Chạy bên trong **ECS Linux thử nghiệm**, không phải laptop. Script không đọc hay in STS credentials:

```bash
#!/usr/bin/env bash
set -euo pipefail
base="http://100.100.100.200"

# Chỉ lấy token metadata, TTL 180 giây.
token="$(curl --silent --show-error --fail --noproxy '*' \
  --connect-timeout 2 --max-time 5 \
  -X PUT "${base}/latest/api/token" \
  -H 'X-aliyun-ecs-metadata-token-ttl-seconds: 180')"

instance_id="$(curl --silent --show-error --fail --noproxy '*' \
  --connect-timeout 2 --max-time 5 \
  -H "X-aliyun-ecs-metadata-token: ${token}" \
  "${base}/latest/meta-data/instance-id")"

printf 'Instance ID: %s\n' "${instance_id}"
unset token
```

Đây chỉ là lab: token xuất hiện trong header của tiến trình `curl` và đối số dòng lệnh có thể bị quan sát trên hệ thống nhiều người dùng tùy quyền. **Production nên dùng SDK provider** và không bật `set -x`, debug HTTP headers hay log token.

### 5.2. Header, TTL và lỗi

| Request | Header bắt buộc | Ghi chú |
|---|---|---|
`PUT /latest/api/token` | `X-aliyun-ecs-metadata-token-ttl-seconds: 180` | TTL hợp lệ từ 1 đến 21.600 giây |
`GET /latest/meta-data/instance-id` | `X-aliyun-ecs-metadata-token: <TOKEN>` | Metadata token còn hạn |
`GET /latest/meta-data/ram/security-credentials/<ROLE>` | `X-aliyun-ecs-metadata-token: <TOKEN>` | Không log response chứa STS secrets |

TTL ngoài phạm vi có thể trả **400**; request PUT có `X-Forwarded-For` có thể trả **403**; token thiếu/sai/hết hạn có thể gây **401**. GET không token trong chế độ required bị từ chối. Không tự động retry mọi lỗi như thể đều là lỗi mạng.

### 5.3. Windows: giới hạn quan trọng

Tài liệu ECS về IMDS cập nhật **17/07/2026** ghi **Windows ECS không hỗ trợ ép hardened-only mode**; việc buộc có thể gây lỗi khởi tạo, hostname và KMS activation. Tài liệu có ví dụ truy vấn metadata bằng PowerShell nhưng **không suy ra** `HttpTokens=required` đã được hỗ trợ cho Windows. Cần tuân thủ ma trận OS/image khi cấu hình; các bước migration dưới đây dành cho ECS Linux đủ điều kiện.

## 6. RAM role và credentials qua metadata

Với backend trên ECS cần đọc file OSS, đừng lưu RAM user AccessKey dài hạn trong `application.yml` hoặc image. Thay bằng:

1. Tạo **RAM role tin cậy dịch vụ ECS** và attach permission policy ít quyền.
2. Attach role đó vào ECS đúng account/môi trường. Alibaba Cloud hiện chỉ hỗ trợ **một RAM role trên một ECS**.
3. Dùng Credentials tool loại `ecs_ram_role` để nhận và tự làm mới STS từ IMDS.
4. SDK gọi OSS hoặc API được phép, không log key/token.

Ví dụ trust policy:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {"Service": ["ecs.aliyuncs.com"]},
      "Action": "sts:AssumeRole"
    }
  ]
}
```

Permission policy minh họa chỉ đọc một prefix OSS:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:GetObject"],
      "Resource": ["acs:oss:*:*:commerce-media/public/*"]
    }
  ]
}
```

Policy cần đối chiếu syntax/resource và bucket policy trước khi dùng thật. Quyền **attach role** của người quản trị (có thể bao gồm `ram:PassRole`) khác với quyền workload trong role. Không gắn `AdministratorAccess` chỉ để “chữa” lỗi OSS `AccessDenied`.

Response metadata role là bộ STS credentials, ví dụ đã **redact toàn bộ secret**:

```json
{
  "AccessKeyId": "<TEMP_AK_REDACTED>",
  "AccessKeySecret": "<TEMP_SECRET_REDACTED>",
  "SecurityToken": "<STS_TOKEN_REDACTED>",
  "Expiration": "<UTC_EXPIRATION>",
  "Code": "Success"
}
```

Bộ STS này có Expiration riêng. Không đưa nó qua API web, log, trace, issue tracker; không ghép key/token từ các phiên khác nhau.

## 7. Java/Spring Boot: dùng Credentials tool hỗ trợ IMDSv2

Theo tài liệu ECS ngày **23/10/2026**, Credentials tool Java cần `credentials-java` **0.3.10 trở lên** cho security hardening mode. Bản tối thiểu này không nhất thiết là bản mới nhất; trên production chọn release ổn định đã được kiểm chứng cùng SDK.

```xml
<!-- Maven, version tối thiểu được tài liệu hóa -->
<dependency>
  <groupId>com.aliyun</groupId>
  <artifactId>credentials-java</artifactId>
  <version>0.3.10</version>
</dependency>
```

Ví dụ tạo Credentials Client **vô hiệu hóa fallback IMDSv1**:

```java
import com.aliyun.credentials.Client;
import com.aliyun.credentials.models.Config;

public final class EcsCredentialsFactory {
    private EcsCredentialsFactory() {}

    public static Client create(String roleName) throws Exception {
        Config cfg = new Config();
        cfg.setType("ecs_ram_role");
        cfg.setRoleName(roleName);
        cfg.setDisableIMDSv1(true);
        return new Client(cfg);
    }
}
```

Mặc định `disableIMDSv1=false` có thể cho phép thư viện thử IMDSv2 rồi fallback IMDSv1. `setDisableIMDSv1(true)` giúp client không fallback, nhưng **vẫn phải bật `HttpTokens=required` tại instance** để chặn các process khác. Trong Spring Boot, khởi tạo provider một lần và truyền vào SDK phù hợp; không lấy credential từ IMDS trong mỗi HTTP controller/request, không export ra Actuator.

```text
Spring Boot -> OSS SDK -> ECS RAM role credentials provider
                         -> IMDSv2 token
                         -> STS credentials và auto refresh
            -> OSS API theo quyền RAM
```

## 8. User-data, tags và bootstrap

ECS **user-data** thường dùng cho script Cloud-init và cấu hình ban đầu, và có thể được đọc qua metadata trong các điều kiện được phép. Đừng coi user-data là secret manager. Ví dụ **không an toàn**:

```yaml
# Ví dụ phản diện: đừng lưu password thật trong user-data.
#cloud-config
write_files:
  - path: /etc/shop/secret.yml
    content: |
      database_password: "hardcoded-production-password"
```

Thay bằng RAM role ít quyền và một hệ thống secret được quản trị; bảo vệ file, log, backup và environment trong runtime. Với `tags/instance/<tagKey>`, tính năng cần `InstanceMetadataTags=enabled` khi hỗ trợ. Tag không phải secret, cũng không thể thay thế authorization: `environment=prod` không chứng minh process được đọc dữ liệu production.

## 9. Threat model: SSRF dẫn tới metadata

Một endpoint “nhập URL ảnh” nhận chuỗi từ client rồi backend tải URL có thể bị lợi dụng để gọi nội bộ:

```text
POST /api/import-image
  { "url": "<UNTRUSTED_URL>" }

Backend lỗi:
  httpClient.get(userUrl)
  returnOrUploadResponse()
```

```mermaid
flowchart LR
    U["Attacker"]
    WEB["Ứng dụng SSRF"]
    M["IMDS"]
    S["STS credentials của RAM role"]
    O["OSS / API Cloud"]
    U -->|"Điều khiển URL/redirect"| WEB
    WEB -->|"Request trái phép"| M
    M -->|"Nếu lấy/tiết lộ credential"| S
    S -->|"Lạm dụng quyền role"| O
```

IMDSv2 là một lớp chống nhiều SSRF chỉ cho phép GET đơn giản, **không chống mọi SSRF linh hoạt hoặc RCE**. Bảo vệ metadata không chỉ là đổi một HTTP header: cần sửa SSRF, giới hạn egress, RAM ít quyền, giám sát và vận hành an toàn.

## 10. Defense in depth: bảo vệ IMDS từ nhiều phía

| Lớp | Kiểm soát | Vì sao cần thiết |
|---|---|---|
Instance metadata options | `HttpTokens=required` trên Linux đủ điều kiện | Ngăn đường GET metadata không token |
IAM/RAM | Role theo workload, quyền tối thiểu đến đúng resource | Hạn chế thiệt hại nếu credential bị lộ |
Application security | Kiểm soát URL nhập vào, redirect, DNS, host/IP | Giảm xác suất SSRF |
Host OS | User không đặc quyền, patch, egress firewall theo process nếu phù hợp | Giảm quyền nội bộ của tiến trình bị khai thác |
Container/ACK | Workload identity, namespace/egress isolation, node role ít quyền | Tránh pod không tin cậy lấy quyền của ECS host |
Secret hygiene | Không ghi token vào log, dump, user-data hoặc tag | Giảm khả năng lộ credential qua công cụ vận hành |
Monitoring | Metric IMDSv1, audit thay đổi mode và role | Nhận ra cấu hình yếu hoặc bất thường |
Incident response | Phương án hạn quyền, thay secret, điều tra API | Hạn chế hậu quả sau sự cố |

### 10.1. Chặn SSRF tại ứng dụng

Nếu bắt buộc phải tải nội dung từ URL người dùng cung cấp:

1. **Allowlist** domain, scheme `https` và loại tài nguyên hợp lệ khi nghiệp vụ cho phép. Không nhận URL nội bộ tùy ý.
2. Phân giải và kiểm tra **mọi IP đích**; từ chối loopback, private, link-local, multicast, reserved và endpoint metadata; xử lý cả IPv4 và IPv6.
3. Không chỉ kiểm regex ở chuỗi URL: địa chỉ có thể xuất hiện dưới dạng mã hóa, IPv4 biểu diễn khác, hostname có CNAME, hoặc DNS rebinding.
4. Nếu follow redirect, kiểm tra **lại đích sau từng redirect**. Không được kiểm tra URL đầu rồi tự động cho phép redirect sang mạng nội bộ.
5. Không forward cookie, header xác thực, `X-aliyun-ecs-metadata-token` hoặc secret của người dùng sang URL bên ngoài.
6. Giới hạn phương thức HTTP, kết nối, timeout, số byte và loại MIME; không gửi trả response nội bộ chưa kiểm duyệt.
7. Với nội dung không đáng tin cậy, dùng **worker sandbox riêng** có network egress giới hạn và role cloud rất ít quyền.

Một allowlist ở ứng dụng là lớp quan trọng nhưng không thay thế cấu hình IMDSv2. Ngược lại, IMDSv2 cũng không bảo vệ cơ sở dữ liệu/private HTTP endpoint khác khỏi SSRF nếu chúng không có kiểm soát riêng.

### 10.2. Kiểm soát trên host Linux

Không chạy ứng dụng bằng `root` nếu không cần; cập nhật OS, kernel, Cloud-init và agent. Có thể cân nhắc rule host firewall hạn chế traffic tới `100.100.100.200` của một nhóm process/UID/container không được phép. **Không áp một rule chặn toàn host một cách máy móc**, vì Cloud-init, CLI/SDK provider hoặc các agent được phép có thể cần truy cập IMDS. Khi cần phân đoạn, thiết kế rõ process nào được truy cập và kiểm thử sau reboot, scale/auto-healing.

VPC security group không nên được coi là biện pháp duy nhất để ngăn một process trên cùng ECS đọc địa chỉ metadata đặc biệt. Cần đặt bảo vệ ở đúng **metadata access mode + host/runtime + application**.

## 11. ECS chạy container và ACK: identity của host khác pod

Trong Docker hoặc ACK, một ECS có thể chạy nhiều container với các mức tin cậy khác nhau. **Instance RAM role** áp dụng cho ECS, không tự phân chia quyền theo từng ứng dụng/pod chạy trên đó.

| Nơi chạy | Cách cấp quyền nên đánh giá | Điểm yếu nếu không bảo vệ |
|---|---|---|
Ứng dụng chạy trực tiếp trên ECS | Instance RAM role + IMDSv2 | SSRF/RCE trong process có thể đọc metadata |
Docker container trên ECS | Isolation và egress theo container, quyền host tối thiểu | Container có thể tới IMDS host trong một số cấu hình mạng |
ACK worker node | Node RAM role cho thành phần node; workload identity riêng (như RRSA khi hỗ trợ) | Pod không đáng tin dùng quyền rộng của node |
Job tải URL do user gửi | Worker ít quyền, chặn mạng nội bộ và metadata | URL fetcher thành kênh lộ STS |
Agent vận hành | Quyền đúng nhu cầu, giám sát metadata access | Agent được cấp role rộng và tạo đường đi không kiểm soát |

**IMDSv2 không phải cơ chế per-container authentication.** Một process có quyền gọi IMDS phù hợp có thể tự lấy metadata token; không giả định chỉ vì service chạy trong Docker thì token của host không đến được. Thiết kế egress/identity theo khả năng thực tế của CNI, network namespace, hostNetwork, node pool và runtime; thử trong non-production trước khi đưa vào production.

Khi dùng workload identity cho pod, vẫn cần kiểm tra **hai hệ phân quyền**: Kubernetes RBAC kiểm soát hoạt động trên cluster; RAM kiểm soát API cloud. Không đưa cùng AccessKey dài hạn vào Secret của mọi namespace để “đơn giản hóa”.

## 12. Chuyển đổi ECS Linux đang chạy sang IMDSv2 bắt buộc

Đây là thay đổi có nguy cơ gây sự cố khởi tạo hoặc ứng dụng. Tài liệu Alibaba Cloud ECS cập nhật **17/07/2026** mô tả:

- ECS Linux hỗ trợ hardening-only với điều kiện tương thích, nhưng khi nâng cấp instance đang chạy cần **Cloud-init 23.2.2 trở lên**.
- Mọi script, app, SDK và agent dùng metadata cần hỗ trợ token PUT/GET. Việc một ứng dụng chính đã nâng cấp không bảo đảm bootstrap script đã tương thích.
- ECS Windows **không hỗ trợ ép security hardening mode** theo tài liệu đó; không áp lệnh Linux cho Windows.
- Custom Linux image có thể cần nâng Cloud-init, ứng dụng và xác nhận `Features.ImdsSupport=v2` qua `ModifyImageAttribute` theo quy trình chính thức.
- Credentials tool cần version hỗ trợ; Java tối thiểu `credentials-java 0.3.10` theo tài liệu instance RAM role.

### 12.1. Kế hoạch migration theo pha

```mermaid
flowchart TD
    INV["Kiểm kê OS, image, agent và metadata callers"]
    FIND["Tìm process vẫn dùng normal mode"]
    UP["Nâng Cloud-init, SDK và script"]
    LAB["Kiểm thử IMDSv2 trên dev/test"]
    CANARY["Bật HttpTokens=required ở canary Linux"]
    OK{"Boot, API, refresh đều hoạt động?"}
    PROD["Mở rộng production theo nhóm"]
    RB["Rollback tạm thời và sửa dependency"]
    INV --> FIND --> UP --> LAB --> CANARY --> OK
    OK -- "Đạt" --> PROD
    OK -- "Không" --> RB --> UP
```

**Bước 1 — Inventory:** ghi ECS ID, region, image, OS, phiên bản Cloud-init, SDK/agent, role, các ứng dụng dùng metadata và dependency vào STS token. Kiểm tra đường user-data, monitoring agent và scripts chạy lúc boot.

**Bước 2 — Tìm legacy:** trong CloudMonitor, trang **ECS Metadata monitoring**, xem metric **Successful Normal Mode Accesses**. Nếu vẫn khác 0, tìm thủ phạm trước khi bật required. Alibaba Cloud còn mô tả Cloud Assistant plugin `ACS-ECS-ImdsPacketAnalyzer` để xác định PID/process trên OS được hỗ trợ; plugin tiêu thụ tài nguyên và phải kiểm tra điều kiện áp dụng.

**Bước 3 — Nâng cấp:** cập nhật Cloud-init, SDK Credentials tool và tất cả script GET metadata không token. Dùng `setDisableIMDSv1(true)` hoặc cấu hình tương đương khi SDK hỗ trợ để tránh âm thầm fallback.

**Bước 4 — Test:** trên dev/test Linux, xác minh PUT/GET, instance ID, role credentials provider, startup/reboot, background agent, refresh và API thực tế tới OSS.

**Bước 5 — Canary production:** bật required theo nhóm ECS nhỏ, theo dõi CloudMonitor và lỗi ứng dụng qua ít nhất một chu kỳ credential refresh. Có kế hoạch rollback cấu hình nếu dependency quan trọng chưa được nâng.

**Bước 6 — Mở rộng:** đưa metadata mode vào IaC và quy định tạo ECS, giám sát drift và hạn quyền thay đổi `ModifyInstanceMetadataOptions`.

### 12.2. CLI/API để bật hardened-only

Ví dụ **mẫu lệnh cho ECS Linux đã được kiểm tra tương thích**; phải thay placeholder và được phê duyệt trước khi chạy production:

```bash
aliyun ecs ModifyInstanceMetadataOptions \
  --region <REGION_ID> \
  --RegionId <REGION_ID> \
  --InstanceId <INSTANCE_ID> \
  --HttpEndpoint enabled \
  --HttpTokens required
```

API `ModifyInstanceMetadataOptions` còn hỗ trợ `HttpEndpoint=disabled` và `HttpTokens=optional`. Nếu chuyển sang required khiến ứng dụng legacy lỗi, tài liệu mô tả có thể **tạm thời** phục hồi chế độ normal + hardening để sửa dependency; đừng coi `optional` là đích lâu dài. Không áp cấu hình ép hardened-only cho ECS Windows trong phạm vi tài liệu hiện hành chưa hỗ trợ.

### 12.3. Guardrail cấp tổ chức

Để giảm việc tạo ECS mới với normal mode, doanh nghiệp có thể dùng RAM/Resource Directory control policy với condition `ecs:SecurityHardeningMode` khi tính năng hỗ trợ:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Deny",
      "Action": [
        "ecs:RunInstances",
        "ecs:CreateInstance",
        "ecs:ModifyInstanceMetadataOptions"
      ],
      "Resource": "*",
      "Condition": {
        "StringEquals": {
          "ecs:SecurityHardeningMode": ["false"]
        }
      }
    }
  ]
}
```

Đây là mẫu chính sách từ hướng dẫn bảo mật cần **kiểm thử và điều chỉnh**: có thể ảnh hưởng OS/image chưa tương thích, ECS Windows và các yêu cầu chưa khai báo tham số. Chỉ áp vào tổ chức khi đã thiết kế phạm vi/ngoại lệ và xác minh hiệu lực bằng role test. Control policy chặn thao tác **không tự cấp quyền** thực hiện thao tác khác.

## 13. Quan sát và kiểm toán metadata

Cần phân biệt **request đọc metadata nội bộ**, **API thay đổi cấu hình ECS** và **API gọi bằng STS credential**. ActionTrail có thể cho thấy thay đổi RAM role, metadata options hoặc tài nguyên cloud, nhưng **không được suy ra mỗi GET nội bộ tới IMDS đều có một event ActionTrail**.

| Nguồn | Dữ liệu nên xem | Mục tiêu |
|---|---|---|
CloudMonitor ECS Metadata | **Successful Normal Mode Accesses** và metric được hỗ trợ | Xác định ECS còn dùng IMDSv1 |
Cloud Assistant IMDS Packet Analyzer | PID/process legacy trên OS tương thích | Nâng script/agent trước migration |
ActionTrail | Thay đổi ECS, attach/detach role, metadata options | Truy trách nhiệm thay đổi cấu hình |
App/OS logs | Cloud-init, SDK errors, timeout, 401/403/429 | Tìm nguyên nhân ứng dụng lỗi |
OSS/API audit | STS role thực hiện thao tác cloud | Điều tra phạm vi lạm dụng quyền |
Application metrics | Credential refresh success/failure, expiry margin, latency | Phát hiện sớm vấn đề availability |

**Cảnh báo hữu ích:** máy dự kiến đã hardened mà có IMDSv1 success; `HttpTokens` bị đổi về optional ngoài change window; SDK lấy credential liên tục lỗi; refresh đang thất bại sát Expiration; role bị mở quyền bất thường. Không đưa AccessKeySecret, IMDS token hoặc SecurityToken vào label metric, trace, log hoặc alert payload.

## 14. Chẩn đoán vấn đề IMDS và quyền

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh |
|---|---|---|
PUT token trả **400** | TTL ngoài 1–21.600 hoặc header sai | Kiểm tra TTL, method và cú pháp |
PUT token trả **403** | Header `X-Forwarded-For` hoặc rule chặn | Kiểm tra proxy/client tự thêm header |
GET metadata trả **401** | IMDS token sai/hết hạn/thiếu | Xin token mới, gửi đúng header |
GET không token trả **403** | `HttpTokens=required` | Nâng client lên IMDSv2, không fallback |
Không tới `100.100.100.200` | Chạy ngoài ECS, endpoint disabled, proxy/firewall | Xác định host, no-proxy, HTTP endpoint |
Role metadata trả rỗng/404 | Role chưa attach, sai path/tên, không hỗ trợ | Kiểm tra RAM role và ECS settings |
Ứng dụng sau đổi mode lỗi | Legacy script, Cloud-init, Credentials tool cũ | Xem normal mode callers và dependency |
Metadata request bị throttling | Gọi metadata mỗi HTTP request | Cache thuộc tính ít đổi và dùng provider |
Lấy STS được, OSS `AccessDenied` | RAM/bucket policy thiếu quyền | Debug role action/resource, không đổi HttpTokens |
Container đọc được IMDS host | Egress isolation/role node chưa chặt | Kiểm tra network và workload identity |
Windows instance lỗi khi ép required | Chế độ không tương thích OS | Khôi phục theo hướng dẫn và rà soát thiết kế |

Một phương pháp chẩn đoán ngắn:

```text
Không gọi được API OSS
    |
    +-- IMDSv2 PUT lấy token thành công?
    |     +-- Không: HTTP status, TTL, proxy, endpoint
    |
    +-- Đọc được STS credentials từ role?
    |     +-- Không: role attach, tên role, provider, IMDS GET
    |
    +-- STS credentials còn hạn, đủ ba trường?
    |     +-- Không: refresh và Expiration
    |
    +-- OSS AccessDenied?
          +-- Có: RAM permission, bucket policy, action/resource
```

Không “sửa” lỗi role thiếu `oss:GetObject` bằng cách chuyển `HttpTokens` từ required về optional: đây là **hai lớp hoàn toàn khác nhau**.

## 15. Hiệu năng và vòng đời truy cập metadata

Metadata service có rate limit và không phải database được thiết kế để đọc trên mỗi request nghiệp vụ. Ví dụ:

| Thông tin | Lúc lấy thích hợp | Refresh/cache |
|---|---|---|
Instance ID, region, zone | Startup/khởi tạo agent | Cache trong memory |
ENI/network details | Bootstrap hoặc khi thay network | Cập nhật theo nhu cầu |
Metadata access token | Provider cần gọi IMDSv2 | Reuse tới trước TTL, không log |
STS role credentials | SDK cần gọi API cloud | SDK tự refresh theo Expiration |
User-data | Bootstrap | Không gọi lặp, không chứa secret |
Tags nếu bật | Inventory/config phân loại | Cache theo freshness nghiệp vụ |

Token metadata và STS có **hai thời gian hết hạn riêng**. Một provider tốt tránh nhiều thread đồng thời refresh gây stampede; có retry/backoff hợp lý khi IMDS lỗi tạm thời. Khi STS đã hết hạn, không được tiếp tục ký API bằng credential cũ hoặc âm thầm chuyển sang AccessKey admin dài hạn. Dùng SDK tự refresh làm giảm nguy cơ race condition và token expiry giữa các request.

## 16. Ứng cứu khi nghi rò rỉ metadata hoặc STS

Tình huống: phát hiện endpoint web có SSRF với yêu cầu tới `100.100.100.200`.

1. **Khoanh vùng** ECS, account, region, thời điểm, process, URL, loại dữ liệu có thể bị đọc; hạn chế endpoint lỗi để chặn tiếp tục khai thác.
2. **Phân loại** dữ liệu lộ: thông tin instance/network, user-data, IMDS access token hay STS AccessKey/Secret/SecurityToken.
3. **Giảm quyền** role và chặn đường lạm dụng trong phạm vi được phê duyệt; sửa SSRF và cô lập egress của workload không tin cậy.
4. **Kiểm tra phiên đã cấp:** STS credentials có thể còn dùng được tới expiry hoặc theo cơ chế hiệu lực policy. Đừng giả định việc đổi trust policy, tắt IMDS hay detach role lập tức vô hiệu hóa mọi credential hiện hữu.
5. **Tra audit** ActionTrail và log của dịch vụ đích, thay đổi RAM, access logs của ứng dụng, cloud metrics.
6. **Khôi phục** ứng dụng đã vá, hardening mode, RAM least privilege, refresh và smoke tests.
7. **Hậu kiểm** với bộ test SSRF, policy guardrail, alert và runbook rõ owner.

Nếu user-data từng chứa password/token nghiệp vụ, còn phải **rotate các secret đó**; bật IMDSv2 không tự đổi password đã lộ.

## 17. Bài thực hành: bảo vệ ECS dùng RAM role đọc OSS

### 17.1. Bối cảnh

Một backend Spring Boot chạy trên ECS Linux trong account **test** của cửa hàng; cần đọc ảnh từ OSS prefix `public/`. Không được dùng credential môi trường production hoặc chép AccessKey vào repository. Mục tiêu: instance ID đọc bằng IMDSv2, RAM role tối thiểu, credential provider tự refresh, normal mode bị chặn sau migration.

### 17.2. Các nhiệm vụ

1. Ghi lại ECS region/instance ID, OS, image, Cloud-init version, service/agent có dùng IMDS.
2. Tạo RAM role trust ECS với `oss:GetObject` theo bucket/prefix test, attach role và ghi lại policy đã phê duyệt.
3. Thử PUT token TTL 180 giây và GET `instance-id` trên ECS Linux. Không log token hay STS.
4. Nâng SDK/script/Cloud-init nếu cần. Kiểm tra **Successful Normal Mode Accesses** trước khi ép mode.
5. Bật `HttpEndpoint=enabled` và `HttpTokens=required` trên **ECS Linux đã xác minh hỗ trợ**.
6. Thử GET metadata không token (phải từ chối); PUT TTL `21700` (phải lỗi); GET có token hợp lệ (phải thành công).
7. Tạo provider Java với `setDisableIMDSv1(true)`; thử đọc object OSS đúng prefix và thử thao tác nằm ngoài quyền.
8. Đo refresh sau thời gian sử dụng dài thích hợp; không cần chờ credential hết hạn trong production để chứng minh bằng cách in secrets.
9. Kiểm tra URL fetcher của ứng dụng không cho gọi loopback/link-local/private và không follow redirect vào metadata.
10. Ghi bằng chứng metric, logs đã redact, cảnh báo, rollback và kế hoạch dọn tài nguyên test.

### 17.3. Kết quả mong đợi

| Phép thử | Kỳ vọng |
|---|---|
IMDSv2 PUT TTL hợp lệ | Lấy token, không ghi lại token |
GET instance ID có token | Trả đúng ID của ECS |
GET metadata không token ở required mode | Bị từ chối |
PUT TTL vượt giới hạn | Trả lỗi |
Credentials tool Java dùng role ECS | Nhận credentials và tự refresh theo hỗ trợ |
Đọc OSS object được cho phép | Thành công |
Đọc prefix khác/xóa object | Bị từ chối nếu không có permission |
Process SSRF cố gọi metadata | Không trả thông tin metadata ra response ứng dụng |
Khởi động ECS test sau migration | Cloud-init và agent chạy đúng |
Metric normal mode | Không còn truy cập normal mode thành công từ thành phần đã sửa |

### 17.4. Checklist nộp bài

- [ ] Sơ đồ luồng ECS → IMDSv2 → STS RAM role → OSS.
- [ ] Bảng phân biệt IMDS token và STS credentials.
- [ ] RAM trust/permission policy đã giới hạn API/resource.
- [ ] Metadata options trước và sau, không lộ secret.
- [ ] Bằng chứng phép thử có token/không token và TTL đúng/sai.
- [ ] Cloud-init và SDK tương thích, không còn caller IMDSv1.
- [ ] App gọi OSS đúng quyền và có kiểm thử refresh.
- [ ] Phòng vệ SSRF, metric/alert và runbook rollback.

## 18. Sai lầm phổ biến

| Nhầm lẫn | Điều đúng |
|---|---|
“IMDS là một website công khai.” | Đây là endpoint nội bộ của instance; rủi ro thường từ process/SSRF bên trong. |
“IMDSv2 token chính là STS token.” | Token IMDS để **đọc metadata**; STS để **ký API cloud**. |
“SDK hỗ trợ IMDSv2 thì IMDSv1 đã bị khóa.” | `HttpTokens=optional` vẫn có normal mode; phải đặt `required` khi tương thích. |
“IMDSv2 chống được mọi SSRF.” | Không chặn tất cả SSRF linh hoạt hoặc thực thi mã; cần defense in depth. |
“Tắt IMDS hoàn toàn luôn tốt nhất.” | Có thể phá Cloud-init, agent và RAM role provider. |
“Windows và Linux đều ép IMDSv2 như nhau.” | Tài liệu ECS 2026 nêu Windows không hỗ trợ ép hardened-only. |
“Chỉ đổi flag, không cần nâng Cloud-init.” | Linux đang chạy cần Cloud-init tương thích và mọi script/SDK dùng token. |
“Gắn role là có quyền admin.” | Quyền xác định bởi role permission policy; cần ít quyền nhất. |
“Security group chặn mọi truy cập IMDS nội bộ.” | Cần kiểm soát IMDS mode, host/runtime và ứng dụng. |
“Container luôn không thấy metadata node.” | Phụ thuộc runtime và network; cần cô lập workload và identity. |
“In STS JSON để debug không sao vì tạm thời.” | AccessKeySecret và SecurityToken tạm thời vẫn là bí mật có giá trị. |
“Gọi IMDS trên mọi HTTP request sẽ ổn định.” | Có rate limit; cache thuộc tính và dùng SDK refresh. |
“Đổi trust là mọi phiên STS cũ bị hủy ngay.” | Cần xác minh expiry và cơ chế thu hồi/hiệu lực riêng. |
“Tag metadata là một secret store.” | Tag không phải nơi lưu mật khẩu hoặc dữ liệu nhạy cảm. |

## 19. Câu hỏi ôn tập

1. IMDS trả những nhóm dữ liệu nào, và tại sao role credentials nhạy cảm hơn instance ID?
2. `HttpEndpoint` và `HttpTokens` khác nhau về chức năng ra sao?
3. IMDSv1 và IMDSv2 khác nhau ở method/header và mức bảo vệ trước SSRF như thế nào?
4. Vì sao IMDS token TTL và STS Expiration phải được quản lý riêng?
5. Chỉ bật `setDisableIMDSv1(true)` trong Java đã đủ chặn process khác dùng IMDSv1 chưa?
6. Vì sao trước migration Linux phải kiểm tra Cloud-init 23.2.2 và SDK?
7. Một ECS chỉ cần đọc ảnh trong OSS, tại sao gắn role quản trị account là sai?
8. URL fetcher của ứng dụng cần kiểm tra redirect, DNS và các họ địa chỉ thế nào để chống SSRF?
9. Khi ECS chạy nhiều Docker container/ACK Pod, node RAM role cần được bảo vệ ra sao?
10. Dùng CloudMonitor, ActionTrail và application logs khác nhau thế nào trong điều tra sự cố metadata?
11. GET metadata lỗi 401 và OSS API trả AccessDenied có cùng nguyên nhân không?
12. Khi nghi ngờ STS credential bị lộ qua SSRF, quy trình ứng cứu nên tiến hành thế nào?

## 20. Tài liệu tham khảo và giới hạn áp dụng

Các nguồn chính thức Alibaba Cloud đối chiếu tính năng và giới hạn cập nhật trong năm 2026:

- [ECS — Instance metadata: endpoint, mode, trường dữ liệu và FAQ](https://www.alibabacloud.com/help/en/ecs/user-guide/view-instance-metadata/)
- [ECS — Enforce security hardening mode for instance metadata](https://www.alibabacloud.com/help/en/ecs/user-guide/access-instance-metadata-using-hardened-only-mode)
- [ECS — Instance RAM roles và Credentials tool](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-an-instance-ram-role-to-an-ecs-instance)
- [ECS API — ModifyInstanceMetadataOptions](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-modifyinstancemetadataoptions)
- [ECS — User-data và Cloud-init initialization](https://www.alibabacloud.com/help/en/ecs/user-guide/customize-the-initialization-configuration-for-an-instance)
- [ECS — Bảo vệ thông tin xác thực tài khoản](https://www.alibabacloud.com/help/en/ecs/user-guide/protect-alibaba-cloud-accounts-and-prevent-credential-leakage)
- [Alibaba Cloud CLI — ECS RAM role credentials](https://www.alibabacloud.com/help/en/cli/ecs-ram-role)
- [RAM — RAM role overview](https://www.alibabacloud.com/help/en/ram/user-guide/ram-role-overview)

**Thời điểm đối chiếu:** tháng 11/2026. Các ví dụ dùng cho học tập; production phải kiểm tra lại region, image/OS, SDK version, API limits và điều kiện hỗ trợ hiện hành. Đặc biệt, không áp đặt hardening-only cho Windows khi tài liệu sản phẩm chưa hỗ trợ và không dùng policy guardrail mà chưa kiểm tra ảnh hưởng tới workload legacy.

**Thông điệp thực hành:** Instance metadata giúp ECS tự nhận diện và sử dụng RAM role mà không cần nhúng AccessKey dài hạn, nhưng endpoint này phải được bảo vệ như một thành phần hạ tầng có thể cung cấp quyền cloud. Một thiết kế an toàn cần phối hợp **IMDSv2 bắt buộc trên Linux tương thích, provider tự refresh, RAM ít quyền, kiểm soát SSRF/container egress, theo dõi normal mode và quy trình chuyển đổi có rollback**. Các lớp này bổ sung cho nhau chứ không thay thế nhau.
