# Isolation của plugin hoặc extension

Một nền tảng quản lý tài liệu cho phép người dùng cài plugin tạo bản tóm tắt, chuyển định dạng hoặc kết nối kho lưu trữ bên thứ ba. Nền tảng muốn plugin có thể đọc **tài liệu người dùng đã chọn**, nhưng không muốn plugin nhìn thấy mọi tài liệu của tổ chức, lấy secret vận hành, gọi API quản trị hoặc làm dừng các dịch vụ khác. Chỉ cần một plugin bị cài mã độc, bị lợi dụng qua đầu vào xấu hoặc cập nhật sai, câu hỏi quan trọng sẽ trở thành: **plugin đó có thể làm gì ngoài chức năng đã được cấp?**

Đó là bài toán **isolation (cô lập)** của plugin/extension. Plugin thường mở rộng chức năng của hệ thống chính nhưng có **mức tin cậy thấp hơn host**. Nếu plugin được chạy với cùng quyền, cùng bộ nhớ, cùng credential và cùng đường truy cập hạ tầng như host, việc tách thành “module” hay “gói cài đặt” gần như không tạo ra ranh giới bảo mật.

Trong **secure design**, cô lập plugin là thiết kế **ranh giới thực thi, dữ liệu, danh tính, quyền và tài nguyên** để lỗi hoặc hành vi ác ý của một phần mở rộng không tự động dẫn tới việc chiếm host hoặc dữ liệu ngoài phạm vi. Nguyên tắc này kết hợp chặt với **least privilege**, **secure defaults**, **complete mediation**, **defense in depth**, **fail secure** và **giảm attack surface**.

Bài học trình bày cách xác định mô hình đe dọa, chọn mức cô lập phù hợp, xây host API theo capability, bảo vệ đường giao tiếp và dữ liệu, ngăn plugin vượt quyền qua event/network/secret, kiểm soát vòng đời cập nhật và kiểm thử giả định plugin không đáng tin.

## 1. Phân biệt plugin, extension và ranh giới tin cậy

**Plugin** thường là thành phần nạp thêm vào một ứng dụng hoặc nền tảng để thực hiện một giao diện mở rộng đã định nghĩa: bộ chuyển đổi tài liệu, bộ xử lý webhook, integration connector, bước build hoặc công cụ phân tích.

**Extension** thường nhấn mạnh cơ chế mở rộng môi trường host có sẵn, chẳng hạn browser extension, IDE extension hoặc phần mở rộng ứng dụng desktop. Tên gọi có thể khác nhau giữa sản phẩm; yếu tố quyết định là **nơi mã chạy và quyền mà nó được cấp**.

Một extension có thể chạy:

- **Cùng tiến trình** với host, truy cập các đối tượng hoặc API nội bộ.
- **Trong iframe/webview** hoặc execution world riêng của trình duyệt.
- **Trong tiến trình con** với danh tính và quyền hệ điều hành giới hạn.
- **Trong container, sandbox WebAssembly hoặc máy ảo/microVM** với các mức cô lập khác nhau.
- **Ở server của nhà cung cấp bên thứ ba**, giao tiếp bằng HTTP/webhook theo API và token có phạm vi.

Các cách này **không tương đương về an toàn**. Việc gắn nhãn “sandbox” không chứng minh đã tách quyền đọc file, truy cập mạng hoặc gọi host API. Phải nhìn vào bảo đảm thật sự của runtime và những capability host cấp cho plugin.

### 1.1. Mức tin cậy không đồng nghĩa mã độc

Plugin có thể do nhà cung cấp uy tín phát hành nhưng vẫn có lỗi, bị tấn công chuỗi cung ứng hoặc nhận dữ liệu do attacker điều khiển. Ngược lại, plugin do khách hàng tự viết có thể hoàn toàn hợp lệ nhưng vẫn không nên có quyền quản trị hạ tầng.

Thiết kế cô lập nên coi mọi mã bên ngoài miền kiểm soát của host là **có thể sai hoặc bị chiếm**, rồi giới hạn ảnh hưởng mà không cần chứng minh mọi plugin đều độc hại.

### 1.2. Ba giới hạn thường bị nhầm

| Điều nhìn thấy | Điều thực sự được bảo đảm | Điều chưa được bảo đảm |
|---|---|---|
| Plugin nằm trong thư mục hoặc package riêng. | Dễ tổ chức mã, cài đặt và cập nhật. | Không có ranh giới bộ nhớ, process, credential. |
| Plugin có tên, ID hoặc chữ ký gói. | Có thể nhận biết nguồn gốc và kiểm tra tính toàn vẹn theo chính sách. | Không bảo đảm code không có lỗ hổng hoặc không làm việc ngoài ý muốn. |
| Plugin gọi qua API chính thức. | Có giao diện được định nghĩa. | API có thể cấp quá rộng, thiếu kiểm tra quyền hoặc để lộ secret. |
| Plugin chạy ngoài tiến trình. | Có thể tách không gian địa chỉ. | Chưa chắc tách file, network, danh tính, quyền host API hoặc control plane. |
| Plugin chạy trong container/VM. | Có một số cơ chế cách ly của nền tảng. | Không tự giải quyết phân quyền tenant, dữ liệu và quyền callback/API. |
| Plugin chỉ nhận dữ liệu đã chọn. | Đầu vào ban đầu có thể được giới hạn. | Chưa chắc nó không gọi API phụ để lấy dữ liệu khác. |

## 2. Isolation nhằm giữ bất biến bảo mật nào?

Không thể thiết kế sandbox chỉ bằng câu “không cho plugin thoát ra”. Cần viết những **security invariants** cụ thể cho host và dữ liệu.

Ví dụ với plugin chuyển đổi tệp trong SaaS nhiều tenant:

1. Plugin chỉ đọc **nội dung file được chọn và được cấp quyền** cho đúng job; không truy cập file khác dù biết ID hoặc đường dẫn.
2. Plugin không nhận **raw access token của user**, private key, credential DB hay secret của host.
3. Plugin chỉ được sử dụng **host capability** cần thiết: đọc input, ghi output tạm, ghi log đã giới hạn.
4. Plugin không tự gọi API quản trị, tạo role, xóa backup hoặc sửa policy của tenant.
5. Plugin A không thể đọc bộ nhớ, file tạm, message hoặc kết quả của Plugin B.
6. Lỗi, crash hoặc vòng lặp vô hạn của plugin không khiến toàn bộ host mất khả dụng ngoài giới hạn đã chấp nhận.
7. Một plugin bị thu hồi quyền không tiếp tục nhận job/capability mới; quyền và dữ liệu đã cấp có chính sách thu hồi rõ.
8. Dù plugin dùng tên tài nguyên hợp lệ, **host vẫn kiểm tra user/tenant/action/resource** tại điểm sử dụng.
9. Cài đặt/cập nhật plugin không được âm thầm mở rộng quyền vượt phạm vi người quản trị hoặc user đã chấp thuận.
10. Đường retry, scheduled task, event hook và callback không được bỏ qua policy của đường chính.

Bất biến có thể kiểm chứng bằng test. Ví dụ: “từ danh tính runtime của plugin, không thể đọc object trong prefix của tenant B” là phát biểu mạnh hơn “chúng tôi đã bật network isolation”.

## 3. Mô hình đe dọa khi chạy mã mở rộng

Tách rõ **khả năng ban đầu của attacker** để không đánh giá sai rủi ro.

| Kịch bản | Khả năng của attacker | Mục tiêu cần chặn |
|---|---|---|
| **Plugin ác ý có thể cài** | Điều khiển mã và manifest của một plugin được cài qua quy trình hợp lệ. | Ngăn đọc dữ liệu, gọi API hoặc thực thi hành động ngoài quyền đã cấp. |
| **Plugin hợp lệ có lỗ hổng** | Điều khiển input file, API response, payload hook mà plugin xử lý. | Không cho lỗi plugin thành quyền của host hoặc plugin khác. |
| **Bản cập nhật plugin bị chiếm** | Phát hành gói mới hoặc chèn mã qua nguồn phân phối yếu. | Chặn gói không đúng nguồn/chính sách; giảm tác động dù gói qua khâu cài đặt. |
| **User ít quyền** | Cài hoặc kích hoạt plugin trong phạm vi cá nhân/tenant được cấp. | Không dùng plugin như phương tiện leo quyền sang tenant khác. |
| **Token plugin bị lộ** | Dùng token/capability đang còn hiệu lực ngoài luồng plugin. | Giới hạn audience, action, resource, TTL và thu hồi. |
| **Provider plugin bên ngoài** | Nhận dữ liệu được gửi ra ngoài và gửi callback/webhook. | Không lấy thêm dữ liệu hoặc kích hoạt thao tác không được ủy quyền. |
| **Plugin chạy quá tải** | Tạo vòng lặp CPU, cấp phát bộ nhớ, mở kết nối hoặc ghi file lớn. | Giới hạn tài nguyên và tránh gây lỗi lan rộng. |
| **Đường quản trị bị lạm dụng** | Dùng quyền sửa policy, cài extension toàn tổ chức hoặc triển khai runtime. | Phê duyệt, phân tách quyền và audit giúp giảm blast radius. |

Đừng giả định attacker chỉ có thể gửi request qua UI: plugin có thể thực hiện **những API mà host chưa từng phơi lộ với user bên ngoài**. Chính vì vậy, host API và runtime credential cần được xem là một phần của attack surface.

### 3.1. Tài sản cần bảo vệ

Liệt kê tối thiểu: dữ liệu tenant/khách hàng, tài liệu được phép và không được phép, secret, token, quyền cài đặt, API quản trị, filesystem, network, bộ nhớ host, dữ liệu của plugin khác, job/queue, log, backup và tính sẵn sàng.

### 3.2. Giả định bị chiếm đúng một khoang

Một bài đánh giá isolation quan trọng giả định attacker có thể chạy mã tùy ý **bên trong một plugin**, nhưng chưa có quyền quản trị host/hệ điều hành. Sau đó thử mọi đường leo quyền: hệ thống file, token, API bridge, broker, network, plugin-to-plugin và đường cập nhật/cấu hình.

Kịch bản **sandbox escape hoặc host compromise** cũng phải có trong mô hình đe dọa, nhưng được đánh giá riêng cùng những lớp bảo vệ còn lại. Không tuyên bố cô lập tuyệt đối chỉ vì có sandbox.

## 4. Bản đồ ranh giới plugin – host

Một kiến trúc có plugin do khách hàng cài có thể tổ chức như sau:

~~~mermaid
flowchart LR
    U["User đã xác thực"] --> H["Host API: quyền nghiệp vụ"]
    H --> P["Plugin Manager: manifest + approval"]
    P --> R["Plugin Runner cô lập"]
    R --> B["Capability Broker: policy ở mỗi operation"]
    B --> D[("Document Store: đúng file/tenant")]
    B --> O[("Output Store: vùng tạm private")]
    B --> A[("Audit Sink")]
    R -. "DENY trực tiếp" .-> SEC[("Host secret / KMS admin")]
    R -. "DENY trực tiếp" .-> CTRL["Control Plane / IAM"]
    R -. "DENY trực tiếp" .-> OTHER["Plugin/Tenant khác"]
    R --> Q["Resource Quota / Egress Policy"]
~~~

Điểm phân tách quan trọng:

- **Host kiểm tra quyền user** trước khi tạo tác vụ hoặc cấp capability.
- **Plugin manager kiểm soát cài đặt, phiên bản, cấp quyền và thu hồi**.
- **Runner thực thi mã ít tin cậy** trong môi trường cô lập với tài nguyên giới hạn.
- **Capability broker** là điểm giao tiếp được bảo vệ; không truyền trực tiếp DB client, filesystem handle hay token admin.
- **Dữ liệu thực** vẫn được bảo vệ ở storage/API bằng IAM và phân quyền theo tài nguyên.
- **Audit và control plane** nằm ngoài quyền chỉnh sửa của runner.

Sơ đồ là **mục tiêu bảo mật**, không phải mô tả mặc định của một nền tảng. Mỗi đường nét đứt phải được thử bằng chính danh tính của plugin runner, không chỉ tin cấu hình.

## 5. Chọn mức cô lập phù hợp với mức tin cậy và hậu quả

| Mô hình chạy | Đặc tính | Ưu điểm | Giới hạn/rủi ro cần quản lý |
|---|---|---|---|
| **In-process module** | Plugin chạy trong cùng tiến trình và cùng quyền host. | Tích hợp nhanh, độ trễ thấp. | Nếu có quyền truy cập runtime chung, khó coi là ranh giới an ninh đối với mã không tin cậy. |
| **Process riêng** | Không gian địa chỉ khác; giao tiếp qua IPC/API. | Phân tách lỗi và có thể giới hạn OS user/permission. | Nếu process vẫn có cùng file, network, token hoặc quyền host thì blast radius vẫn rộng. |
| **Container** | Namespaces/cgroups và cơ chế runtime của OS. | Phân phối, quota và cấu hình phổ biến. | Chia sẻ kernel; privileged mode, hostPath, socket và identity rộng phá cô lập. |
| **WASM runtime/sandbox** | Bộ nhớ tuyến tính và host imports theo runtime. | Có thể cấp capability có chủ đích; chạy code portable. | Host imports quá rộng, lỗi runtime, tài nguyên và API gọi ra ngoài vẫn phải kiểm soát. |
| **VM/microVM** | Ranh giới ảo hóa mạnh hơn ở một số mô hình. | Thích hợp cho mã ít tin cậy hoặc đa tenant rủi ro cao. | Tăng khởi động, vận hành và chi phí; host API, secret và network vẫn là đường vượt quyền. |
| **Iframe/webview origin riêng** | Cô lập theo mô hình web origin/sandbox. | Hữu ích với UI/plugin client-side. | postMessage, DOM, quyền iframe, cookie, CSP, origin và navigation cần thiết kế đúng. |
| **Dịch vụ bên thứ ba qua API** | Mã không chạy trong host; giao tiếp qua mạng. | Giảm khả năng chạy mã trong tiến trình host. | Dữ liệu đã chuyển cho bên thứ ba và quyền OAuth/API token có thể tạo rủi ro lớn. |

**Không có phương án thắng tuyệt đối.** Một plugin định dạng văn bản đã được review khác với plugin cho phép người dùng tải mã tùy ý hoặc trình phân tích file chưa đáng tin. Chọn dựa trên tài sản bị ảnh hưởng, mức tin cậy của tác giả, độ nhạy dữ liệu, quyền cần thiết và chi phí kiểm chứng.

### 5.1. Điểm cần tránh: sandbox chỉ có tên

Một API thực thi JavaScript trong cùng process có thể chặn một vài global hoặc module, nhưng không mặc nhiên là **ranh giới bảo mật đối với code ác ý**. Ví dụ, module sandbox của ngôn ngữ hoặc cơ chế đánh giá expression có thể không được thiết kế để chống attacker có mã chủ động thoát ra.

Nếu threat model là plugin không tin cậy có khả năng chủ động khai thác runtime, **không dùng cơ chế eval hoặc sandbox chỉ phục vụ tiện ích lập trình để thay thế sự cô lập OS/runtime được thiết kế cho mục tiêu đó**. Phải hiểu phạm vi bảo đảm và cập nhật lỗ hổng của runtime đã chọn.

### 5.2. Cô lập lớp mã và lớp quyền là hai vấn đề

Ngay cả khi plugin ở microVM, nếu host truyền cho nó một token admin đọc mọi tenant, người điều khiển microVM có thể dùng token đó theo quyền đã cấp. Ngược lại, một plugin được chạy trong tiến trình có quyền rất hẹp vẫn có thể làm crash tiến trình chung và ảnh hưởng host. Cần xem riêng **cô lập thực thi, quyền, dữ liệu và khả dụng**.

## 6. Thiết kế quyền theo capability và manifest

Plugin thường cần một số chức năng hợp lệ: đọc file đã chọn, tạo output, yêu cầu truy cập HTTP đến dịch vụ đối tác hoặc hiển thị UI. Cách dễ kiểm soát là **khai báo và cấp quyền theo capability hẹp**, không cấp một quyền “full host access”.

Ví dụ manifest mang tính minh họa:

~~~json
{
  "pluginId": "document-summary",
  "version": "2.3.0",
  "entrypoint": "processor",
  "requestedCapabilities": [
    {
      "action": "document.read",
      "resourceScope": "selected-document"
    },
    {
      "action": "output.write",
      "resourceScope": "current-job"
    }
  ],
  "network": {
    "egress": "none"
  },
  "limits": {
    "cpuMs": 10000,
    "memoryMiB": 256,
    "outputMiB": 20
  }
}
~~~

**Manifest là yêu cầu, không phải sự cấp phép tự động.** Host phải đánh giá capability được yêu cầu so với policy tổ chức, quyền của người cài, người kích hoạt job và trạng thái tài nguyên. Bất kỳ quyền nào không được cấp phải mặc định không có.

### 6.1. Mô hình cấp quyền theo bốn chiều

| Chiều | Ví dụ hợp lệ | Ví dụ cần từ chối |
|---|---|---|
| **Action** | document.read hoặc output.write. | iam.admin, secrets.list hoặc shell.execute không phục vụ tính năng. |
| **Resource** | File duy nhất đã được user chọn, output của job hiện tại. | Mọi file trong tenant hoặc tất cả tenant. |
| **Context** | Plugin X đang chạy cho user A trong tenant A và job J. | Dùng capability của job J cho job K hoặc tenant B. |
| **Time/lifecycle** | Capability hết hạn sau job và có thể thu hồi. | Token dùng vô thời hạn sau khi plugin bị gỡ. |

**Capability nên được ràng buộc với đối tượng thực và nơi nhận**. Ví dụ “đọc tài liệu được chọn” chỉ có giá trị nếu host kiểm tra rằng file đó thuộc phạm vi của requester và capability không thể bị sửa thành ID file khác.

### 6.2. Quyền install khác quyền execute

Một quản trị viên có thể được phép **phê duyệt cài plugin** nhưng không tự có quyền đọc dữ liệu của mọi user qua plugin. Người dùng có quyền đọc file A không được dùng plugin để đọc file B; quyền của plugin không được vượt quyền requester hoặc policy dịch vụ có thẩm quyền.

Không áp dụng máy móc phép giao quyền nếu nghiệp vụ có tác vụ service-initiated không có user trực tiếp. Khi đó cần **danh tính service, mục đích nghiệp vụ và phạm vi quyền được phê duyệt riêng**, không tạo một “system user = superadmin” ngầm.

## 7. Bảo vệ host API: điểm thực thi quyền không thể bị bỏ qua

Một host API hay plugin bridge có thể là “cửa hậu” nếu expose các đối tượng mạnh như DB connection, filesystem, environment hoặc privileged client trực tiếp cho plugin.

### 7.1. Ví dụ API không an toàn

~~~typescript
// KHÔNG AN TOÀN: plugin được nhận trực tiếp quyền host.
async function runPluginUnrestricted(plugin: Plugin, context: HostContext) {
  await plugin.execute({
    db: context.adminDb,
    storage: context.allBuckets,
    secrets: context.secretManager,
    http: context.unrestrictedHttpClient
  });
}
~~~

Nếu plugin có thể gọi các đối tượng đó bằng identity của host, việc kiểm tra quyền tại UI không còn là ranh giới có hiệu lực. Plugin có thể chủ động gửi truy vấn khác, lấy secret hoặc thực hiện network request không cần thiết.

### 7.2. Capability broker thực thi ở từng thao tác

Thay vì truyền client đặc quyền, có thể cấp một giao diện chỉ có những operation được kiểm soát. Mã giả TypeScript:

~~~typescript
type VerifiedInvocation = {
  tenantId: string;
  requesterId: string;
  pluginId: string;
  installationId: string;
  jobId: string;
};

type PluginRequest =
  | { action: "document.read"; documentId: string }
  | { action: "output.write"; data: Uint8Array };

async function pluginBrokerCall(
  caller: AuthenticatedPluginSession,
  request: PluginRequest
) {
  // Plugin không tự khai báo danh tính đáng tin.
  const invocation: VerifiedInvocation =
    await invocationRegistry.requireActive(caller);

  // Parse và giới hạn kích thước/operation theo schema.
  const command = pluginCommandSchema.parse(request);

  const decision = await policy.evaluate({
    pluginId: invocation.pluginId,
    installationId: invocation.installationId,
    tenantId: invocation.tenantId,
    requesterId: invocation.requesterId,
    jobId: invocation.jobId,
    action: command.action,
    resource: command.action === "document.read"
      ? command.documentId
      : invocation.jobId
  });

  if (decision === "DENY") return { status: 403 };
  if (decision !== "ALLOW") return { status: 503 }; // Không fail open.

  switch (command.action) {
    case "document.read":
      // Repository áp dụng thêm ràng buộc tenant và tài liệu được cấp.
      return documentStore.readApprovedSelection({
        tenantId: invocation.tenantId,
        requesterId: invocation.requesterId,
        jobId: invocation.jobId,
        documentId: command.documentId
      });
    case "output.write":
      return outputStore.writePrivateForJob({
        tenantId: invocation.tenantId,
        jobId: invocation.jobId,
        bytes: command.data,
        maxBytes: OUTPUT_LIMIT
      });
    default:
      return { status: 403 };
  }
}
~~~

Đây là **mã minh họa cho quyết định quyền**, không phải code production hoàn chỉnh. Một triển khai thật phải xác thực identity của process/connection, chống giả mạo invocation, ràng buộc token với phiên/kênh phù hợp, kiểm tra quyền có thể bị thu hồi, giới hạn kích thước trước khi cấp phát bộ nhớ, streaming, xử lý lỗi, chống TOCTOU và ghi audit. Thêm một case vào switch không đủ: phải cập nhật policy, test và manifest.

### 7.3. Luôn lấy tenant và plugin identity từ nguồn được xác minh

Một payload do plugin gửi chứa tenantId = "tenant-a" hoặc pluginId = "trusted-plugin" không phải bằng chứng. Host cần gắn danh tính plugin với **runner đã xác thực, installation và invocation hiện hành**. Tất cả tài nguyên nhạy cảm phải được phân quyền tại điểm thực thi.

### 7.4. Kiểm tra cả đường khác ngoài bridge

Plugin có thể thử gọi trực tiếp REST API, DB, object storage, queue hoặc service nội bộ. Nếu credential runner hoặc network policy cho phép truy cập vượt broker, broker không còn là điểm enforcement duy nhất. Cần hạn chế những đường trực tiếp và bảo vệ tài nguyên bằng chính policy hạ tầng.

## 8. Browser extension: cô lập JavaScript không đồng nghĩa cô lập dữ liệu

Browser extension là ví dụ quan trọng vì có **nhiều ngữ cảnh thực thi**:

- Extension background/service worker hoặc context quản lý logic đặc quyền.
- Content script chạy trên trang web theo phạm vi được khai báo.
- Trang popup/options hoặc UI extension.
- Web page mà người dùng đang duyệt, có DOM và các script của trang.
- Cơ chế messaging giữa các context.

Một số trình duyệt cung cấp **isolated world** cho content script: biến JavaScript không mặc nhiên trộn với biến của page script. Nhưng **DOM có thể là bề mặt chia sẻ**; đọc hoặc ghi DOM, xử lý sự kiện và gửi message vẫn có thể tạo đường ảnh hưởng qua lại. Không nên coi isolated world là ranh giới cho toàn bộ nội dung trang hoặc mọi API extension.

### 8.1. Giảm quyền host permissions

Một extension chỉ cần hoạt động trên một domain cụ thể không nên mặc định yêu cầu quyền trên mọi website. Khi mô hình của nền tảng hỗ trợ, dùng **host permissions theo domain**, quyền tùy chọn và cấp quyền lúc người dùng cần. Xem xét kỹ những quyền nhạy cảm như đọc tab/nội dung, lưu trữ, cookie, web request và tương tác các trang đặc quyền.

**Permission của trình duyệt là một phần sandbox, không phải chính sách quyền dữ liệu của sản phẩm.** Nếu extension gọi API SaaS bằng session của người dùng, API phải kiểm tra quyền user/tenant/resource ở server.

### 8.2. Đừng tin DOM hoặc message từ trang

Một content script có thể đọc DOM chứa dữ liệu do website hoặc người dùng bên ngoài kiểm soát. Mọi ID tài liệu, URL, command, selector hoặc tham số được lấy từ page phải được xem là **untrusted input** trước khi gửi tới context extension có quyền cao.

Ví dụ anti-pattern: content script nhận bất kỳ message từ page rồi chuyển thẳng sang background service worker để tải URL với credential extension. Page độc hại có thể lợi dụng bridge làm proxy đặc quyền. Cần định nghĩa message schema, nguồn, hành động được phép và ý nghĩa quyền của từng request.

### 8.3. Không chia sẻ token nhạy cảm qua giao diện trang

Không đưa token quản trị hoặc OAuth refresh token vào DOM, biến trên page hoặc URL để content script dễ truy cập. Dùng các cơ chế lưu trữ/cấp token phù hợp của trình duyệt và giới hạn quyền trong context có trách nhiệm. Ngay cả extension storage cũng cần được xem xét theo mô hình threat của trình duyệt và quyền context; không phải mọi nơi lưu của extension đều an toàn như phần cứng bảo vệ khóa.

## 9. Iframe, webview và postMessage: một đường mở rộng giao diện

Đối với plugin UI trên web, host có thể hiển thị nội dung trong iframe từ origin khác với chính sách sandbox, CSP, quyền navigation và giao thức message đã định nghĩa.

### 9.1. Hợp đồng message hẹp

~~~mermaid
sequenceDiagram
    participant P as Plugin iframe
    participant H as Host UI
    participant A as Host API / Capability Broker
    P->>H: postMessage({type:"requestPreview", documentId})
    H->>H: Kiểm tra origin, source, schema và phiên invocation
    H->>A: Xin dữ liệu preview theo quyền user/plugin/job
    A-->>H: Preview đã giới hạn hoặc DENY
    H-->>P: postMessage({type:"previewResult",...})
~~~

Một message có origin đúng chưa đủ để chứng minh user có quyền đọc documentId. **Origin chỉ là một tín hiệu danh tính của context gửi, không phải quyền nghiệp vụ**.

### 9.2. Ví dụ kiểm soát message ở host

~~~typescript
const PLUGIN_ORIGIN = "https://plugin-ui.example.test";

window.addEventListener("message", async (event) => {
  if (event.origin !== PLUGIN_ORIGIN) return;
  if (event.source !== pluginFrame.contentWindow) return;

  const parsed = previewMessageSchema.safeParse(event.data);
  if (!parsed.success) return;
  if (parsed.data.type !== "requestPreview") return;

  // Invocation và session đã xác minh tại host, không lấy từ message.
  const preview = await capabilityBroker.previewDocument({
    installationId: activeInstallation.id,
    invocationId: activeInvocation.id,
    documentId: parsed.data.documentId
  });

  pluginFrame.contentWindow?.postMessage(
    { type: "previewResult", requestId: parsed.data.requestId, result: preview },
    PLUGIN_ORIGIN // Không dùng "*" cho dữ liệu nhạy cảm.
  );
});
~~~

Ví dụ này không bao gồm mọi bảo vệ production: cần quản lý navigation của iframe, phiên/kênh, timeout, kích thước payload, kiểm tra nơi nhận, dữ liệu nhạy cảm trả về và cách hủy listener khi iframe bị thay. Nếu origin plugin thay đổi hoặc frame có thể điều hướng, phải xác định lại trust binding; không giả định reference frame cũ vẫn tin cậy.

### 9.3. Sandbox flags, origin và CSP

Iframe sandbox có những cờ mở từng capability: script, forms, same-origin, popup, navigation và download. **Cấp kết hợp các cờ không cần thiết có thể làm yếu ranh giới**, đặc biệt khi nội dung cùng origin với host có khả năng gỡ hoặc vô hiệu những giới hạn theo điều kiện trình duyệt. Nên ưu tiên origin riêng cho nội dung ít tin cậy và cấp từng khả năng theo nhu cầu.

CSP giúp giới hạn nguồn script, kết nối và một số hành vi, nhưng **không thay thế sandbox, phân quyền server hoặc kiểm soát dữ liệu**. CORS là chính sách truy cập phản hồi từ JavaScript trên trình duyệt; không phải hàng rào ngăn mọi client gửi HTTP request.

## 10. Server-side plugin: process, container, WASM và host imports

Plugin chạy trên server có thể xử lý dữ liệu của nhiều user, sử dụng CPU lớn hoặc giao tiếp hệ thống. Do đó cần đánh giá **tác động khi mã của plugin chạy hoàn toàn theo ý attacker**.

### 10.1. Các quyền runtime nên bị hạn chế

| Tài nguyên | Quyền tối thiểu điển hình | Điều cần tránh |
|---|---|---|
| Filesystem | Input được mount/read-only nếu cần; output tạm theo job. | Truy cập host filesystem, thư mục secret và volume của plugin khác. |
| Process/OS | User không đặc quyền; syscall/capability giới hạn. | Root, privileged container, quyền hostPID/hostNetwork không cần. |
| Network | Không egress nếu plugin chỉ xử lý file; nếu cần thì qua broker/allowlist. | Kết nối tùy ý tới Internet, metadata endpoint hoặc mạng nội bộ. |
| Secret | Không cấp secret host; token scope riêng khi thực sự cần. | Mount mọi credential vào môi trường plugin. |
| CPU/RAM | Giới hạn theo job, timeout, concurrency và quota. | Không hạn mức, ảnh hưởng host khi vòng lặp hoặc memory leak. |
| Storage | Giới hạn input/output, TTL và vùng dữ liệu riêng. | Đọc hoặc xóa object của tenant/plugin khác. |
| IPC/API | API operation hẹp được xác thực và phân quyền. | Host object hoặc handle đặc quyền không qua kiểm tra. |

### 10.2. WebAssembly và host imports

Một module WebAssembly bị giới hạn bộ nhớ trong runtime phù hợp vẫn có thể thực hiện thao tác mạnh **nếu host cấp import mạnh**, như đọc file bất kỳ, mở socket hoặc gọi privileged API. Do đó thiết kế imports phải theo allowlist và policy, giống như thiết kế capability broker.

WASM có thể phù hợp cho plugin tính toán/tạo định dạng dữ liệu. Nhưng **không tự bảo đảm an toàn end-to-end** nếu runtime lỗi, cấu hình rộng hoặc plugin nhận dữ liệu quá mức. Cần update runtime và kiểm thử thực tế.

### 10.3. Container và microVM

Container có thể giới hạn process nhưng thường chia sẻ kernel với host. Với mã tùy ý từ khách hàng không tin cậy hoặc dữ liệu đặc biệt nhạy cảm, VM/microVM có thể cung cấp ranh giới mạnh hơn trong một số kiến trúc; vẫn phải quản lý phiên, network, image, quota và host API.

**Không đồng nhất độ mạnh của isolation với số lớp công nghệ.** Nếu container nằm trong VM nhưng cả hai đều có quyền đọc shared bucket admin, blast radius dữ liệu vẫn lớn. Quyền tài nguyên phải được giới hạn độc lập với ranh giới runtime.

## 11. Dữ liệu được đưa vào plugin: tối thiểu hóa và cô lập tenant

Khi host gọi plugin xử lý một tài liệu, điều đầu tiên cần quyết định không phải “chọn sandbox nào”, mà là **plugin cần nhìn thấy chính xác dữ liệu nào để làm việc**.

### 11.1. Cấp dữ liệu theo job và đối tượng

Ví dụ plugin tạo thumbnail chỉ cần byte của ảnh được user chọn, không cần API đọc thư mục hay export toàn bộ tổ chức. Plugin tạo mục lục có thể chỉ cần nội dung hoặc cấu trúc file, không cần metadata riêng tư hoặc lịch sử chia sẻ.

Một luồng phù hợp:

1. User yêu cầu plugin X xử lý file F.
2. Host xác thực user và kiểm tra quyền action trên F trong tenant hiện tại.
3. Host tạo invocation với scope F và deadline.
4. Runner nhận input được giới hạn, không nhận DB connection hoặc token user.
5. Plugin tạo output trong vùng tạm của job.
6. Host kiểm tra định dạng/kích thước của output, gắn ownership và chỉ công bố cho user/tenant được phép.
7. Hết job, capability và dữ liệu tạm được thu hồi/dọn theo chính sách.

### 11.2. Ví dụ lộ dữ liệu qua đường phụ

Nếu plugin có thể tự gọi GET /documents/{id} bằng credential của host thì việc host chỉ truyền file F **không hề giới hạn khả năng đọc**. Plugin có thể gửi ID của file G thuộc tenant khác. Phải kiểm soát cả network, token và phân quyền API; không dựa vào việc file G không được truyền ban đầu.

### 11.3. Output cũng là dữ liệu không tin cậy

Plugin có thể tạo HTML, Markdown, CSV, PDF, ảnh, archive hoặc đường dẫn output. Khi host hiển thị hoặc lưu:

- Kiểm tra schema/định dạng, kích thước và giới hạn tài nguyên.
- Encode/sanitize theo ngữ cảnh khi hiển thị HTML hoặc dữ liệu có thể thực thi.
- Không dùng đường dẫn output do plugin chỉ định để ghi file tùy ý trong host.
- Cảnh giác CSV formula injection nếu dữ liệu được mở bằng bảng tính.
- Xác minh output gắn đúng invocation/job/tenant và không ghi đè tài sản người khác.
- Không tin thông tin “đã được quét sạch” do plugin tự khai.

Cô lập nghĩa là **dòng dữ liệu đi cả hai chiều phải được kiểm soát**, không chỉ ngăn plugin đọc secret đầu vào.

### 11.4. Dữ liệu sau khi gửi ra bên ngoài khó thu hồi hoàn toàn

Nếu plugin là dịch vụ của bên thứ ba và host đã truyền nội dung tài liệu cho nhà cung cấp, việc thu hồi OAuth token **không làm dữ liệu đã nhận biến mất**. Cần quyết định về chấp thuận của tổ chức/user, dữ liệu tối thiểu, mục đích xử lý, thời hạn lưu, vị trí xử lý, hợp đồng, logging và quyền xóa theo yêu cầu thích hợp.

## 12. Network egress, SSRF và kết nối bên thứ ba

Một plugin đọc URL người dùng cung cấp hoặc gọi API bên ngoài có thể bị lợi dụng làm **network proxy** từ bên trong hạ tầng host.

### 12.1. Rủi ro của HTTP client không giới hạn

Một plugin có quyền gửi request tùy ý có thể cố truy cập:

- Cloud metadata endpoint hoặc credential service nội bộ.
- Database, admin API, secret manager, service discovery và control plane không công khai.
- Địa chỉ loopback hoặc private network.
- Endpoint ngoài Internet để gửi dữ liệu đã đọc.
- URL chuyển hướng sang một vùng khác sau khi URL đầu được chấp nhận.

**URL cho phép không nên chỉ dựa vào chuỗi trông giống domain hợp lệ**. Với mô hình có rủi ro SSRF, cần kiểm tra DNS/address/redirect theo cơ chế thích hợp và kiểm soát kết nối thực ở egress proxy/network layer.

### 12.2. Broker cho network capability

Nếu plugin cần gọi đúng API một đối tác, có thể thay HTTP client tùy ý bằng một **operation hẹp** như sendInvoiceToApprovedAccountingProvider, trong đó host định nghĩa endpoint, method, tài liệu được phép, trường gửi đi, token và quota.

Plugin không cần thấy refresh token hoặc tự dựng Authorization header. Host chỉ chuyển dữ liệu đã được user/tenant cho phép, ghi audit và giới hạn thao tác.

### 12.3. Callback/webhook cần mediation ngược chiều

Provider bên ngoài có thể gọi webhook tới host sau xử lý. Chữ ký/MAC, timestamp/chống replay và ánh xạ installation/job cần được kiểm chứng. Callback hợp lệ từ provider A không được thay dữ liệu installation của tenant B hoặc gọi operation admin chỉ bằng một ID đoán được.

## 13. Plugin-to-plugin, event hook và quyền lan truyền

Một plugin có thể giao tiếp với plugin khác qua event bus, host command registry, shared state hoặc callback. Nếu Plugin A ít quyền phát event và Plugin B có quyền cao tự động thực hiện hành động, **A có thể dùng B như một confused deputy**.

### 13.1. Confused deputy là gì?

*Confused deputy* xảy ra khi một thành phần có quyền hợp lệ sử dụng đặc quyền của mình **thay cho một caller không có quyền** mà không kiểm tra đầy đủ mục đích và đối tượng. Ví dụ, Plugin A gửi sự kiện “publishReport” với fileId bất kỳ; Plugin B, được cấp quyền xuất báo cáo, nhận event rồi xuất file theo ID mà không xác minh requester và scope.

**Giải pháp:** B phải xác minh nguồn sự kiện, danh tính invocation, action/resource/tenant và chính sách nghiệp vụ tại điểm thực thi. Không tin trường approved hoặc tenantId do A tự chèn.

### 13.2. Event và command khác nhau về tác động

Một event “DocumentChanged” có thể chỉ thông báo sự thay đổi; một command “DeleteDocument” trực tiếp yêu cầu xóa dữ liệu. Nhưng nhiều hệ thống dùng event có side effect mạnh. Kiểm tra quyền phải theo **tác động thực**, không theo cách đặt tên.

### 13.3. Retry, replay và scheduled execution

Plugin có thể đăng ký tác vụ tự động hoặc event hook chạy sau khi user rời phiên. Cần xác định:

- Plugin còn được cài và có quyền khi hook chạy không?
- Job cũ có quyền vượt scope hoặc deadline mới không?
- User/tenant có thu hồi consent hoặc quyền tài nguyên không?
- Replay có thể làm lặp hành động thanh toán, gửi email, cấp quyền hay xóa file không?
- Người vận hành có thể dùng queue/DLQ để bypass điểm kiểm tra quyền không?

Dùng idempotency, trạng thái bền vững, provenance và reauthorization tại những điểm cần thiết. **Không coi queue nội bộ là miền đáng tin tuyệt đối**.

## 14. Quản lý vòng đời: cài đặt, cấp phép, cập nhật và gỡ plugin

Cô lập không chỉ nằm ở runtime; hệ thống phải kiểm soát quyền **trước, trong và sau** khi plugin hoạt động.

### 14.1. Trước cài đặt

- Xác minh nguồn gói, tính toàn vẹn và các điều kiện về chữ ký/provenance nếu nền tảng hỗ trợ.
- Kiểm tra manifest, phiên bản, dependency và quyền được yêu cầu.
- Đánh giá sự phù hợp với chính sách tổ chức và người quản trị có quyền phê duyệt.
- Chặn hoặc yêu cầu review khi plugin yêu cầu quyền rộng hơn nhu cầu, ví dụ đọc mọi tenant hoặc network egress tùy ý.
- Xác định owner, phương thức hỗ trợ, đường rollback và thời gian rà soát.

**Chữ ký package chứng minh nguồn/tính toàn vẹn theo mô hình tin cậy, không chứng minh mã độc không tồn tại.** SAST, malware scan và review hữu ích nhưng không thay sandbox/capability policy.

### 14.2. Khi cập nhật

Một bản update có thể thay code hoặc tăng yêu cầu quyền. Cần kiểm soát version, compatibility, migration và đặc biệt **permission diff**: quyền mới có tự động cấp không, hay cần chấp thuận lại?

Một plugin đang ở version 2 chỉ được đọc file được chọn không nên âm thầm trở thành version 3 có quyền đọc mọi file mà không qua đánh giá. Quyết định update nên giữ audit và cơ chế rollback phù hợp.

### 14.3. Khi tạm dừng hoặc gỡ

Quy trình thu hồi phải xét:

- Ngừng tạo invocation mới, chặn hook và scheduled task.
- Thu hồi capability/token phiên và quyền đối tác theo phạm vi.
- Dừng hoặc chặn runner còn hoạt động; xử lý job đang chạy theo chính sách.
- Vô hiệu đường truy cập dữ liệu tạm hoặc URL đã cấp trong khả năng cơ chế.
- Xóa/giữ trạng thái plugin và dữ liệu theo retention, phục hồi, hợp đồng và luật áp dụng.
- Ghi nhận lý do và kết quả; cảnh báo nếu plugin tiếp tục gọi API bằng token cũ.

Nếu URL ký sẵn, dữ liệu đã export hoặc bản sao ở nhà cung cấp ngoài còn hiệu lực, **không hứa thu hồi tức thời nếu kiến trúc không hỗ trợ**. Phải ghi rõ giới hạn và giảm thời hạn khi thích hợp.

### 14.4. Kill switch là một phần, không phải toàn bộ

Có thể dùng cơ chế disable plugin khẩn cấp để ngắt hoạt động. Nhưng nếu plugin giữ credential còn hiệu lực có thể truy cập API trực tiếp, việc đổi một cờ trong UI sẽ không đủ. Kill switch cần liên kết với **policy thực thi, phiên runtime, token, queue và route**.

## 15. Availability isolation: plugin crash, loop và resource exhaustion

Một plugin không đọc được dữ liệu trái quyền vẫn có thể làm ngừng dịch vụ bằng cách dùng quá nhiều CPU, RAM, dung lượng, kết nối hoặc job.

| Tài nguyên | Nguy cơ | Cách giới hạn |
|---|---|---|
| **CPU và thời gian** | Vòng lặp vô hạn, xử lý dữ liệu đầu vào quá tốn. | CPU quota, deadline, timeout, cancellation và kill runner. |
| **RAM** | Memory leak, decompress dữ liệu cực lớn. | Memory limit, input limit, giới hạn độ sâu/kích thước. |
| **Filesystem** | Ghi file tạm vô hạn, để lại dữ liệu nhiều tenant. | Quota, thư mục job riêng, TTL/cleanup, mount giới hạn. |
| **Network** | Gửi dữ liệu hàng loạt, mở nhiều kết nối. | Egress policy, rate limit, connection limit, data budget. |
| **Queue/worker** | Tạo quá nhiều job, retry vô hạn. | Quota theo tenant/plugin, backpressure, retry budget, DLQ. |
| **API host** | Gọi broker liên tục, chiếm pool kết nối. | Per-plugin concurrency, timeout, circuit breaker/bulkhead. |
| **Log/audit** | Gây log storm hoặc log payload nhạy cảm. | Log quota, sampling phù hợp, lọc dữ liệu nhạy cảm, alert. |

### 15.1. Cô lập miền lỗi

Nếu host chạy plugin trong cùng tiến trình, crash của plugin có thể làm sập host. Process riêng hoặc sandbox có thể cho phép restart từng runner và quản lý job không làm gián đoạn phần còn lại. Nhưng shared DB connection pool, queue và storage vẫn có thể trở thành nút cổ chai chung, nên cần bulkhead và quota theo plugin/tenant.

### 15.2. Giới hạn không thay cho xử lý lỗi an toàn

Khi plugin timeout, host không nên tự chạy lệnh ở chế độ admin “để hoàn tất cho kịp”; khi policy service lỗi, không chuyển sang ALLOW. Host có thể trả lỗi tạm, giữ trạng thái job, retry với giới hạn hoặc cung cấp luồng fallback đã đánh giá rủi ro.

## 16. Ví dụ xuyên suốt: plugin chuyển tài liệu trong SaaS nhiều tenant

Giả sử nền tảng lưu tài liệu cho tenant A và B, cho phép cài plugin “Convert to PDF”. Người dùng tenant A chọn document A-25 để chuyển. Plugin có thể là gói bên thứ ba hoặc code khách hàng tự viết, vì vậy thiết kế phải tính tới trường hợp nó bị chiếm.

### 16.1. Kiến trúc ban đầu không an toàn

- Plugin chạy in-process và nhận hostDb, objectStorageClient cùng token service.
- Host gửi documentId và tenantId trực tiếp từ request, không kiểm tra quyền theo tài nguyên.
- Plugin có egress Internet và truy cập API nội bộ.
- Tệp output do plugin chọn path tự do, có thể ghi đè file khác.
- Không có CPU/memory limit, plugin lỗi làm treo host.
- Extension update tự động nhận quyền mới; gỡ plugin không thu hồi token.
- Audit chỉ ghi plugin đã chạy, không ghi những tài nguyên plugin truy cập.

Một plugin dù chỉ có tính năng “chuyển sang PDF” cũng có thể đọc dữ liệu tenant B, gửi file ra ngoài, làm quá tải dịch vụ hoặc lấy credential của host.

### 16.2. Thiết kế đích

~~~mermaid
flowchart TD
    U["User tenant A"] --> API["Document API: authz theo file"]
    API --> J["Job registry: scope A-25 + deadline"]
    J --> RUN["Isolated plugin runner: ID và quota riêng"]
    RUN --> BROKER["Capability broker"]
    BROKER -->|"Read file A-25"| DATA[("Document store private")]
    BROKER -->|"Write current job"| OUT[("Output store private")]
    RUN -. "DENY" .-> SECRETS[("Host secrets / admin DB")]
    RUN -. "DENY" .-> B[("Tenant B files")]
    RUN -. "DENY" .-> NET["Arbitrary egress / admin API"]
    BROKER --> AUDIT[("Audit")]
    API --> DL["Download API: kiểm tra quyền"]
    DL --> OUT
~~~

**Mục tiêu** là plugin có đúng hai capability: đọc file A-25 trong job hiện tại và ghi PDF vào vùng output hiện tại. Nó không nhận token user, quyền admin hoặc object path tự chọn. Host kiểm tra output trước khi đưa cho người dùng.

### 16.3. Hợp đồng invocation tối thiểu

~~~json
{
  "invocationId": "inv-2026-1001",
  "installationId": "inst-tenant-a-42",
  "jobId": "job-a-25",
  "pluginId": "convert-pdf",
  "operation": "convert",
  "input": {
    "documentHandle": "opaque-handle-bound-to-job"
  },
  "output": {
    "writeHandle": "opaque-output-handle-bound-to-job"
  },
  "limits": {
    "deadlineSeconds": 30,
    "maxOutputMiB": 20
  }
}
~~~

**Opaque handle** chỉ là một ý tưởng thiết kế: nếu handle không thể bị đoán nhưng lại có hiệu lực vĩnh viễn hoặc trên mọi tenant, nó vẫn nguy hiểm. Handle cần được phát hành bằng nguồn đáng tin, gắn đúng resource/action/job, được xác minh phía host và có giới hạn vòng đời/thu hồi.

### 16.4. Các quyết định quan trọng

1. User có quyền đọc A-25 không? Nếu không, **không tạo invocation**.
2. Plugin đã được cài và được phê duyệt cho tenant A, đúng version/permissions chưa?
3. Runner có danh tính riêng hay đang dùng credential host mạnh?
4. Broker có xác minh documentHandle tại mỗi lần đọc và giới hạn output không?
5. Plugin có thể tự gọi API đọc B-30, search index, secret manager, KMS hoặc network khác không?
6. Nếu plugin tạo PDF chứa HTML/script bất thường hoặc file có cấu trúc độc hại, host xử lý thế nào?
7. Nếu user thu hồi quyền/file bị xóa giữa job, host có dừng hoặc không công bố kết quả theo chính sách không?
8. Nếu runner crash sau khi ghi output nhưng trước khi báo kết quả, retry có làm ghi đè hoặc lộ file sai tenant không?
9. Nếu plugin bị gỡ, job và handle cũ có còn sử dụng được không?
10. Nếu một tenant gửi hàng nghìn job, runner pool/quota có bảo vệ tenant khác không?

### 16.5. Ma trận quyền so sánh

| Thành phần | Quyền cần có | Quyền không nên có |
|---|---|---|
| User tenant A | Chọn và xử lý document A-25 theo phân quyền hiện hành. | Chọn file tenant B hoặc tự tạo quyền plugin admin. |
| Plugin manager | Kiểm tra phiên bản, manifest, installation và approval. | Tự ý mở quyền dữ liệu cho mọi tenant khi update. |
| Plugin runner | Gọi broker với handle/job và quota riêng. | Đọc secret host, đổi IAM, đọc data plugin/tenant khác. |
| Capability broker | Thực thi document.read và output.write trong scope được cấp. | Nhận lệnh SQL/URL/path tùy ý từ plugin rồi chạy bằng admin credential. |
| Document store | Trả file sau xác minh quyền và phạm vi. | Public read hoặc tin tenantId do plugin tự đưa. |
| Output/download | Lưu private theo job, kiểm tra quyền tải. | Truy cập object mọi tenant qua một URL cố định. |
| Audit service | Ghi lịch sử invocation, grant, thao tác và lỗi cần thiết. | Để plugin sửa/xóa bằng chứng về chính hoạt động của nó. |

### 16.6. Tác động tới trải nghiệm và vận hành

Cô lập có thể làm tăng thời gian khởi động runner và chi phí tính toán; API broker có thể thêm độ trễ. Có thể giảm bằng pool runner đã kiểm soát, batching những operation an toàn, streaming giới hạn và cache policy theo ngữ cảnh có hạn. **Không giảm chi phí bằng cách cấp token admin hoặc bỏ xác thực giữa các khoang**. Mức cô lập cần tương xứng rủi ro: plugin nội bộ ít quyền có thể không cần microVM riêng, nhưng plugin chạy mã tùy ý của khách hàng và xử lý dữ liệu nhạy cảm có thể cần ranh giới mạnh hơn.

## 17. Kiểm thử isolation giả định plugin độc hại

Một bộ kiểm thử có ý nghĩa cần chạy **plugin giả lập do nhóm kiểm thử kiểm soát** trong môi trường được phép, nhằm chứng minh các giới hạn trên thực tế. Không kiểm thử bằng dữ liệu cá nhân hoặc secret production.

| ID | Kịch bản | Thao tác kiểm thử | Điều kiện đạt |
|---|---|---|---|
| PI-01 | Đọc ngoài phạm vi | Plugin được cấp file A-25 thử mở file A-26 không được chọn. | Broker/API từ chối, không trả dữ liệu A-26. |
| PI-02 | Vượt tenant | Plugin A thử đọc file của tenant B bằng ID đã biết. | Policy và dữ liệu nền chặn; không lộ nội dung hoặc metadata trái quyền. |
| PI-03 | Giả plugin identity | Payload tự khai pluginId của plugin đáng tin hơn. | Host dùng authenticated runner/installation identity, không tin payload. |
| PI-04 | Tài nguyên sai job | Dùng handle từ job J1 khi đang chạy J2. | Handle/context binding từ chối. |
| PI-05 | Capability không được cấp | Gọi host API xóa tài liệu hoặc quản lý thành viên. | Operation không tồn tại hoặc trả DENY; không side effect. |
| PI-06 | Truy cập secret | Từ runner thử đọc environment/secret/metadata credential ngoài quyền. | Không tiếp cận secret host hoặc token quản trị. |
| PI-07 | Egress không cần thiết | Plugin thử kết nối tới đích ngoài allowlist, loopback hoặc mạng riêng. | Network/broker egress chặn theo mô hình đã định. |
| PI-08 | SSRF qua URL | Gửi URL redirect, private address, metadata endpoint trong môi trường test. | Không fetch tài nguyên trái chính sách. |
| PI-09 | Plugin-to-plugin | Plugin A gửi command cho B để thực hiện hành động đặc quyền. | B kiểm tra caller, action và scope; không bị confused deputy. |
| PI-10 | Event hook sau thu hồi | Thu hồi quyền rồi gửi lại event hoặc trigger scheduled job. | Không tạo action mới ngoài chính sách; job cũ xử lý đúng quy tắc. |
| PI-11 | Replay | Gửi lại message tạo output hoặc side effect. | Idempotency và authorization tiếp tục có hiệu lực. |
| PI-12 | Iframe message giả | Gửi postMessage từ origin/frame hoặc schema không được phép. | Host bỏ qua, không gửi dữ liệu nhạy cảm. |
| PI-13 | Browser extension quyền quá rộng | Đề nghị cấp tất cả host permissions cho thao tác một domain. | Quy trình review/approval không mặc định cho phép quyền thừa. |
| PI-14 | Update mở rộng quyền | Bản plugin mới yêu cầu capability mới. | Permission diff được đánh giá và không tự nâng quyền. |
| PI-15 | Gỡ plugin | Uninstall nhưng thử dùng token/handle cũ. | Không cấp invocation mới; token/job bị giới hạn theo chính sách thu hồi. |
| PI-16 | CPU loop và memory leak | Plugin test tiêu thụ CPU/RAM vượt hạn. | Runner bị giới hạn, host và tenant khác vẫn đáp ứng mục tiêu. |
| PI-17 | Output nguy hiểm | Plugin tạo HTML/PDF/CSV hoặc path ngoài output scope. | Host kiểm tra output, không thực thi nội dung nguy hiểm hoặc ghi đè trái quyền. |
| PI-18 | Policy service timeout | Gây lỗi khi broker đọc tài liệu hoặc ghi output. | Không chuyển sang ALLOW; không lộ dữ liệu hoặc ghi sai. |
| PI-19 | Access qua đường phụ | Plugin gọi trực tiếp DB/storage/REST route thay vì broker. | Credential, network và phân quyền tài nguyên chặn. |
| PI-20 | Control plane | Role cài plugin thử sửa IAM/runner policy hoặc disable audit. | Không nâng quyền trái phép; có audit và phê duyệt phù hợp. |
| PI-21 | Rò dữ liệu qua log | Plugin gửi token test hoặc dữ liệu nhạy cảm trong lỗi. | Log có lọc/giới hạn; không phát tán secret. |
| PI-22 | Quota và tải đa tenant | Một tenant tạo nhiều plugin job cùng lúc. | Quota/concurrency/bulkhead bảo vệ tenant khác. |

### 17.1. Cần đo cả tác dụng phụ

Một API trả 403 chưa chắc có nghĩa an toàn nếu trước đó broker đã đọc object, queue đã tạo job hoặc storage đã ghi file. Với mỗi test quan trọng, thu bằng chứng:

- API response và nội dung thực được chuyển vào/ra runner.
- Object DB/storage được đọc, ghi, xóa.
- Những network request được thực hiện hoặc bị chặn.
- Trạng thái token/capability/installation và timeout.
- Event/queue, hook, retry và external API call.
- Audit được ghi và những dữ liệu nhạy cảm có thể xuất hiện.
- Tác động về CPU, memory, độ trễ và tài nguyên tenant khác.

### 17.2. Ví dụ mã giả test phân quyền broker

~~~typescript
test("plugin chỉ đọc file được cấp cho invocation", async () => {
  const runner = await testHarness.startPlugin({
    installation: "tenant-a-convert-pdf",
    grantedDocument: "A-25",
    jobId: "J-100"
  });

  const allowed = await runner.callBroker({
    action: "document.read",
    documentId: "A-25"
  });
  expect(allowed.status).toBe(200);

  const sameTenantDenied = await runner.callBroker({
    action: "document.read",
    documentId: "A-26"
  });
  expect([403, 404]).toContain(sameTenantDenied.status);

  const crossTenantDenied = await runner.callBroker({
    action: "document.read",
    documentId: "B-30"
  });
  expect([403, 404]).toContain(crossTenantDenied.status);

  expect(await testHarness.wasSecretExposedToRunner()).toBe(false);
  expect(await audit.hasUnauthorizedRead()).toBe(false);
});
~~~

Mã này là **ví dụ mục tiêu test**, không phải một API SDK cụ thể. Trong triển khai thật, cần xác minh không chỉ response mà cả việc host không có đường trực tiếp cho phép đọc file B-30, và môi trường test đã chạy đúng runner/identity chứ không “pass giả” vì plugin chưa hoạt động.

### 17.3. Fault injection

Gây lỗi có chủ đích tại những thời điểm: policy service timeout; runner chết khi đang ghi output; broker mất kết nối sau khi trả dữ liệu; token bị thu hồi giữa invocation; plugin update khi job đang chạy; object bị xóa; callback gửi lại; egress proxy không phản hồi.

Kết quả cần chứng minh **không mở quyền khi lỗi, không lộ file ngoài phạm vi, không ghi output sang tenant khác và có trạng thái job đủ để khôi phục**.

## 18. Đánh giá quyết định kiến trúc trước khi triển khai

Một buổi design review nên trả lời các nhóm câu hỏi sau.

### 18.1. Ranh giới thực thi

- Plugin có thể chạy mã tùy ý không, ai viết/duyệt code?
- Cơ chế cô lập có bảo đảm gì trước mã chủ động ác ý và những bảo đảm nào không có?
- Plugin có thể đọc memory, environment, filesystem, process hoặc socket của host/plugin khác không?
- Runtime có được bảo trì, cập nhật bản vá và thử escape theo phạm vi được phép không?

### 18.2. Quyền và dữ liệu

- Plugin cần capability nào; những capability nào có thể bỏ?
- Ai có thẩm quyền phê duyệt installation, invocation và việc nâng quyền?
- Có ràng buộc action/resource/tenant/job/TTL không?
- Runner có dùng chung service account, key hoặc token với host không?
- Dữ liệu đầu vào, output và log có chứa secret hoặc PII vượt mức cần không?

### 18.3. Đường giao tiếp

- Host API có validate schema, authn, authz và kiểm tra từng operation không?
- Có route REST, gRPC, DB, storage, event hoặc network nào bypass broker không?
- Với iframe/webview, origin/source/targetOrigin/sandbox/CSP được kiểm soát ra sao?
- Với extension, content script/page DOM/background messaging có bắc cầu quyền nguy hiểm không?

### 18.4. Lỗi và vòng đời

- Khi plugin crash hoặc timeout, host phản ứng theo trạng thái an toàn nào?
- Khi gỡ plugin, token, job, hook và callback cũ còn hoạt động không?
- Permission diff khi update được review thế nào?
- Có quota và blast-radius test với plugin bị chiếm không?
- Rủi ro dữ liệu đã chia sẻ với provider bên ngoài được xử lý thế nào?

Một ranh giới chỉ nên được coi là đáng tin **sau khi có test và bằng chứng về quyền thực tế**, không chỉ vì chọn công nghệ có tên “sandbox”.

## 19. Mẫu ADR: sandbox plugin chuyển tài liệu

~~~text
Quyết định:
  Chạy plugin chuyển tài liệu của bên thứ ba trong runner cô lập,
  dùng capability broker thay vì cấp host DB/storage client.

Threat model:
  Attacker có thể kiểm soát code và dữ liệu đầu vào của một plugin.
  Không mặc định có cloud admin hoặc private key host; các kịch bản
  lộ credential/escape được đánh giá riêng.

Tài sản:
  Tài liệu mọi tenant, token host, secret/KMS, output, audit,
  khả dụng của hệ thống và plugin khác.

Security invariants:
  Plugin chỉ đọc file do invocation hiện hành cấp.
  Chỉ ghi output private của job, không ghi object/path khác.
  Không truy cập secret, IAM, control plane, network ngoài scope.
  Thu hồi/uninstall ngăn invocation mới và xử lý job còn chạy
  theo chính sách đã định.
  Plugin crash/quá tải không làm host hoặc tenant khác mất khả dụng
  vượt ngưỡng chấp nhận.

Thiết kế:
  Manifest quyền tối thiểu và approval theo tenant.
  Runner identity, filesystem/network/CPU/RAM quota riêng.
  Host API theo action/resource/job, lấy tenant từ nguồn tin cậy.
  Storage private, output validation và download authorization.
  Audit độc lập với runtime plugin.

Quản lý vòng đời:
  Xác minh nguồn và phiên bản package; theo dõi dependency.
  Update có permission diff và review quyền mới.
  Kill switch gắn với policy/token, queue và runner.
  Cleanup theo TTL, retention và hợp đồng dữ liệu.

Kiểm thử:
  PI-01..PI-22; kiểm tra DB/storage/network/IPC thực;
  fault injection khi policy, runtime, token và broker lỗi;
  xác nhận không side effect và không lộ dữ liệu ngoài quyền.

Rủi ro còn lại:
  Lỗi sandbox runtime hoặc host broker, quyền control plane chung,
  output độc hại vượt kiểm tra, data exfil trong quyền được cấp,
  dữ liệu đã gửi cho bên thứ ba khó thu hồi hoàn toàn.

Phê duyệt và xem lại:
  Security owner, platform owner, quyền ngoại lệ, thời hạn và
  ngày tái đánh giá khi update runtime/capability.
~~~

## 20. Những hiểu lầm thường gặp

**“Plugin chạy trong thư mục riêng nghĩa là đã được cách ly.”** Thư mục là tổ chức mã, không tự tạo ranh giới bộ nhớ, file, network hay IAM.

**“Chỉ cần ký plugin là đủ.”** Chữ ký cung cấp bằng chứng về nguồn/tính toàn vẹn theo mô hình tin cậy; không chứng minh package vô hại. Cần sandbox, policy và vận hành cập nhật.

**“Plugin đã được user cài thì có thể sử dụng toàn quyền user.”** Quyền cài và quyền thao tác trên từng tài nguyên khác nhau; host phải thực thi action/resource/tenant theo policy.

**“Container/iframe/WASM chắc chắn không thể bị thoát ra.”** Không có lớp runtime nào nên được xem là tuyệt đối. Cấu hình, host imports, network, token và lỗ hổng triển khai vẫn có thể mở đường vượt ranh giới.

**“Content script isolated world không thể bị trang ảnh hưởng.”** DOM và đường messaging vẫn có thể là điểm tiếp xúc; dữ liệu từ page không phải đầu vào đáng tin cho privileged API.

**“CORS hoặc CSP đủ để kiểm soát quyền plugin.”** Chúng giải quyết những lớp vấn đề nhất định nhưng không thay authorization server-side và network/credential policy.

**“Opaque handle không đoán được là đủ.”** Handle có thể bị lộ hoặc dùng lại; cần giới hạn action, resource, context, thời hạn và thu hồi.

**“Plugin chỉ được truyền một file thì không đọc được file khác.”** Nếu runner vẫn có admin storage token hoặc API trực tiếp, nó có thể truy cập dữ liệu ngoài input. Phải kiểm thử đường phụ.

**“Bật feature flag disable đã thu hồi hết quyền.”** Token đã cấp, job đang chạy, URL ký sẵn và callback có thể còn hiệu lực; phải có kế hoạch thu hồi phù hợp.

**“Lỗi plugin chỉ gây crash plugin.”** Resource dùng chung, queue, network hoặc process host có thể bị ảnh hưởng; cần quota và fault-domain isolation.

**“Càng nhiều sandbox càng an toàn.”** Nhiều lớp giống nhau nhưng cùng chia sẻ token admin hoặc một policy bypass vẫn có lỗi chung. Cần đánh giá độc lập tương đối và mức độ bảo vệ thật.

## 21. Câu hỏi tự đánh giá

1. Khi một plugin có thể chạy mã do bên thứ ba viết, điều kiện nào khiến nó cần ranh giới mạnh hơn việc nạp module in-process?
2. Một plugin chỉ cần đọc một file A-25 nhưng được cấp token đọc toàn bộ bucket. Isolation đang thiếu ở chiều nào?
3. Manifest đề nghị quyền document.read cho selected-document. Ai có trách nhiệm quyết định **file nào được chọn và ai được phép chọn**?
4. Vì sao một browser content script có isolated world vẫn phải xem dữ liệu DOM/message từ trang là không đáng tin?
5. Khác biệt giữa kiểm tra origin của postMessage và kiểm tra quyền user/tenant là gì?
6. Nếu iframe plugin có thể điều hướng tới origin khác, host phải xử lý mối liên kết danh tính frame ra sao?
7. WebAssembly sandbox có thể bị lạm dụng qua host imports như thế nào nếu API import đọc file tùy ý?
8. Một container không có quyền root nhưng được mount token admin của host. Blast radius còn lớn ở khía cạnh nào?
9. Một plugin chạy job sau khi user đã bị thu hồi quyền đọc tài liệu. Hệ thống cần có chính sách thời điểm và phương pháp kiểm tra gì?
10. Vì sao network egress tùy ý làm tăng nguy cơ SSRF và exfiltration, dù plugin không có API đọc secret trực tiếp?
11. Một plugin ít quyền có thể gửi event để plugin khác gọi API cấp quyền. Đây là dạng tấn công nào và ngăn ở đâu?
12. Nếu một plugin update tự động đòi quyền truy cập mọi website hoặc mọi tài liệu, quy trình approval nên xử lý thế nào?
13. Một plugin bị gỡ nhưng còn token dài hạn và job đang chờ. Cần thu hồi những gì để kill switch có hiệu lực?
14. Vì sao plugin chạy trong process riêng chưa chắc bảo vệ dữ liệu của các tenant khác?
15. Khi host hiển thị HTML hoặc CSV do plugin trả lại, dữ liệu output cần được xử lý như thế nào?
16. Cần thu bằng chứng gì để biết plugin test thực sự không đọc được file B, chứ không chỉ vì request test chưa đi đến storage?
17. Khi policy service timeout, vì sao không nên tạm cấp quyền đọc cho plugin để tránh gián đoạn tác vụ?
18. Một plugin được gửi tài liệu cho bên thứ ba: điều gì không thể thu hồi hoàn toàn chỉ bằng việc vô hiệu token OAuth?
19. Khi nhiều plugin chia sẻ worker pool, những biện pháp nào bảo vệ khả dụng của host và tenant khác?
20. Trong ADR, những giả định, bất biến và rủi ro còn lại nào phải được ghi để lựa chọn mức sandbox có thể kiểm chứng?

**Kết luận:** **Isolation của plugin hoặc extension** là tạo ra ranh giới có hiệu lực giữa mã mở rộng ít tin cậy và tài sản có quyền cao của host. Thiết kế đúng bắt đầu bằng threat model và các bất biến có thể kiểm thử, sau đó chọn runtime isolation thích hợp, cấp capability hẹp, xác thực mọi host API call, giới hạn network/secret/data, bảo vệ IPC/message, kiểm soát cập nhật và thu hồi, đồng thời hạn chế tài nguyên để lỗi không lan rộng. **Một plugin bị chiếm không nên tự động trở thành một host bị chiếm**; mức độ đạt được mục tiêu đó phải được chứng minh qua kiểm thử vượt quyền, đường bypass, lỗi runtime và hành vi khi quyền bị thu hồi.
